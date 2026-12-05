"""Matter intake flow - the same steps as the Power Automate cloud flow in the build guide, runnable locally.

Trigger: intake form submitted -> validate -> conflict check -> route approval -> (NDA) generate draft -> notify.
Each run writes a step-by-step run history like Power Automate's, so failures can be investigated and replayed.
"""
import difflib
import json
import random
import re
import sqlite3
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from docgen import engine as E

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "intake.db"
SUFFIX = re.compile(r"\b(ltd|limited|llc|plc|inc|gmbh|dac|uc|group|holdings|the)\b")
HIGH_RISK_COUNTRIES = {"Russia", "Iran", "North Korea", "Belarus"}
APPROVAL_RULES = [   # first match wins; mirrors the 'Switch' in the cloud flow
    ("conflict", "Risk & Conflicts team", "possible conflict with an existing adverse or related party"),
    ("high_risk_country", "Risk & Conflicts team", "counterparty in a high-risk jurisdiction"),
    ("value_over_250k", "Supervising partner", "estimated value over EUR 250,000"),
    ("non_standard", "Supervising partner", "matter type needs partner sign-off"),
    ("standard_nda", "Auto-approved", "standard NDA on approved template (10% sampled by Knowledge Lawyer)"),
]


def normalise(name: str) -> str:
    n = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    return re.sub(r"\s+", " ", SUFFIX.sub(" ", n)).strip()


def connect(fresh: bool = False) -> sqlite3.Connection:
    DB.parent.mkdir(exist_ok=True)
    if fresh and DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    if fresh:
        con.executescript((ROOT / "intake" / "schema.sql").read_text())
    return con


CLIENTS = [("Corrib Foods Holdings Ltd", "Food & drink"), ("Lagan Robotics Ltd", "Technology"), ("Mourne Health Ltd", "Healthcare"),
           ("Foyle Data Ltd", "Technology"), ("Shannon Air Leasing DAC", "Aviation"), ("Barrow Energy plc", "Energy"),
           ("Liffey Retail Group", "Retail"), ("Erne Insurance DAC", "Financial services"), ("Boyne Logistics Ltd", "Logistics"),
           ("Slaney Pharma Ltd", "Life sciences")]
COUNTERPARTIES = ["Brightwater Capital LLC", "Northgate Systems Ltd", "Atlantic Freight UC", "Kestrel Analytics Ltd", "Harbourview Properties Ltd",
                  "Greenfield Biotech GmbH", "Quayside Media Ltd", "Pinnacle Payments Ltd", "Ironbridge Engineering plc", "Silverline Software Inc",
                  "Meridian Foods Ltd", "Clearwater Consulting Ltd", "Redwood Ventures LLC", "Blackrock Leisure Ltd", "Volga Trading LLC"]
ADVERSE = ["Kestrel Analytics Ltd", "Harbourview Properties Ltd", "Redline Construction Ltd", "Tamar Shipping Ltd", "Volga Trading LLC"]
PARTNERS = ["S. O'Neill", "R. Patel", "M. Quinn", "E. Walsh"]


def seed(con: sqlite3.Connection, seed_: int = 4) -> None:
    rng = random.Random(seed_)
    for i, (n, s) in enumerate(CLIENTS):
        con.execute("insert into hr_client values (?,?,?,?)", (f"CL{i:03d}", n, s, rng.choice(PARTNERS)))
    parties = {}

    def party(name, country="Ireland"):
        if name not in parties:
            pid = f"PA{len(parties):04d}"
            parties[name] = pid
            con.execute("insert into hr_party values (?,?,?,?)", (pid, name, normalise(name), country))
        return parties[name]
    for n, _ in CLIENTS:
        party(n)
    d0 = date(2026, 1, 5)
    for k in range(180):
        cl = rng.randrange(len(CLIENTS))
        mt = rng.choices(["NDA", "Commercial contract", "M&A", "Employment", "Data protection", "Disputes"], [35, 25, 8, 12, 10, 10])[0]
        sub = d0 + timedelta(days=int(k * 1.8))
        mid = f"MT{k:05d}"
        con.execute("insert into hr_matter values (?,?,?,?,?,?,?,?,?,?)",
                    (mid, f"HR-26-{1000 + k}", f"CL{cl:03d}", mt, rng.choice(["Open", "Closed"]), round(rng.lognormvariate(11, 1.1), -3),
                     rng.choice(["Low", "Medium", "High"]), "intake form", sub.isoformat(), (sub + timedelta(days=rng.randint(0, 4))).isoformat()))
        con.execute("insert into hr_matterparty values (?,?,?)", (mid, party(CLIENTS[cl][0]), "Client"))
        cp = rng.choice(ADVERSE) if mt == "Disputes" else rng.choice([c for c in COUNTERPARTIES if c not in ADVERSE])
        role = "Adverse party" if mt == "Disputes" else "Counterparty"
        con.execute("insert or ignore into hr_matterparty values (?,?,?)", (mid, party(cp, "Russia" if cp.startswith("Volga") else "Ireland"), role))
    con.commit()


def conflict_hits(con, names: list[str], client_name: str, threshold: float = 0.86) -> list[dict]:
    """Fuzzy search new parties against parties already on matters as adverse/related, and against other clients' disputes."""
    rows = con.execute("""select p.hr_name, p.hr_normalised, mp.hr_role, m.hr_matternumber, c.hr_name client
                          from hr_party p join hr_matterparty mp using (hr_partyid) join hr_matter m using (hr_matterid)
                          join hr_client c using (hr_clientid) where mp.hr_role in ('Adverse party','Related party')""").fetchall()
    hits = []
    for n in names:
        nn = normalise(n)
        for r in rows:
            score = difflib.SequenceMatcher(None, nn, r["hr_normalised"]).ratio()
            if score >= threshold and r["client"] != client_name:
                hits.append({"searched": n, "matched": r["hr_name"], "score": round(score, 3), "role": r["hr_role"],
                             "matter": r["hr_matternumber"], "for_client": r["client"]})
    return hits


def run(con, req: dict, now: datetime) -> dict:
    """One flow run. Returns the run history (steps with status and duration) and the outcome."""
    steps, t0 = [], time.perf_counter()

    def step(name, status, **out):
        steps.append({"step": name, "status": status, "ms": round((time.perf_counter() - t0) * 1000, 2), **out})

    step("When an intake form is submitted", "Succeeded", request_id=req["request_id"])
    missing = [k for k in ("client_name", "matter_type", "counterparty", "requested_by") if not req.get(k)]
    client = con.execute("select * from hr_client where hr_name = ?", (req.get("client_name"),)).fetchone()
    if missing or client is None:
        step("Validate request", "Failed", error=f"missing {missing}" if missing else f"unknown client '{req.get('client_name')}'")
        step("Send rejection email to requester", "Succeeded")
        return {"request_id": req["request_id"], "outcome": "Returned to requester", "steps": steps}
    step("Validate request", "Succeeded")
    hits = conflict_hits(con, [req["counterparty"]] + req.get("related_parties", []), client["hr_name"])
    step("Conflict check", "Succeeded", hits=hits)
    flags = {"conflict": bool(hits), "high_risk_country": req.get("counterparty_country") in HIGH_RISK_COUNTRIES,
             "value_over_250k": (req.get("estimated_value_eur") or 0) > 250_000,
             "non_standard": req["matter_type"] not in ("NDA",), "standard_nda": req["matter_type"] == "NDA"}
    rule = next(r for r in APPROVAL_RULES if flags[r[0]])
    n = con.execute("select count(*) from hr_matter").fetchone()[0]
    mid, number = f"MT{n:05d}", f"HR-26-{1000 + n}"
    status = "Approved" if rule[1] == "Auto-approved" else "Awaiting approval"
    con.execute("insert into hr_matter values (?,?,?,?,?,?,?,?,?,?)",
                (mid, number, client["hr_clientid"], req["matter_type"], status, req.get("estimated_value_eur"), req.get("risk", "Low"),
                 req["requested_by"], now.date().isoformat(), now.date().isoformat() if status == "Approved" else None))
    con.execute("insert into hr_approval values (?,?,?,?,?,?,?)", (f"AP{n:05d}", mid, rule[1], rule[2], "Approved" if status == "Approved" else "Pending",
                                                                   now.isoformat(timespec="minutes"), now.isoformat(timespec="minutes") if status == "Approved" else None))
    step("Create matter row (Dataverse)", "Succeeded", matter_number=number)
    step("Route approval", "Succeeded", approver=rule[1], reason=rule[2])
    doc = None
    if req["matter_type"] == "NDA" and status == "Approved":
        t = E.load_template()
        answers = {**req.get("nda_answers", {}), "client_name": client["hr_name"], "party_name": req["counterparty"]}
        d = E.assemble(t, answers)
        if d["ok"]:
            con.execute("insert into hr_generateddocument values (?,?,?,?,?,?)",
                        (f"DOC{n:05d}", mid, "NDA", d["version"], d["answers_hash"], now.isoformat(timespec="minutes")))
            doc = {"template_version": d["version"], "clauses": len(d["clauses"])}
            step("Generate NDA draft", "Succeeded", **doc)
        else:
            step("Generate NDA draft", "Failed", error="; ".join(d["errors"]))
            step("Post to MIG support channel", "Succeeded")
    else:
        step("Generate NDA draft", "Skipped")
    step("Notify requester (Outlook)", "Succeeded")
    con.commit()
    return {"request_id": req["request_id"], "outcome": status, "matter_number": number, "approver": rule[1], "reason": rule[2],
            "conflict_hits": len(hits), "document": doc, "steps": steps}


def sample_requests(n: int = 40, seed_: int = 8) -> list[dict]:
    rng = random.Random(seed_)
    out = []
    for i in range(n):
        mt = rng.choices(["NDA", "Commercial contract", "M&A", "Employment"], [55, 25, 10, 10])[0]
        cp = rng.choice(COUNTERPARTIES + ["Brightwater Capital", "Volga Trading", "Kestrel Analytics Limited", "Nova Ceramics Ltd", "Tern Labs Ltd"])
        req = {"request_id": f"REQ-{2600 + i}", "client_name": rng.choice([c for c, _ in CLIENTS] + ["Unknown Client Ltd"]) if rng.random() > 0.05 else "",
               "matter_type": mt, "counterparty": cp, "counterparty_country": "Russia" if cp.startswith("Volga") else rng.choice(["Ireland", "United Kingdom", "United States"]),
               "estimated_value_eur": round(rng.lognormvariate(11.2, 1.2), -3), "requested_by": rng.choice(["a.kelly", "j.murphy", "p.nair", "d.ruiz"])}
        if mt == "NDA":
            req["nda_answers"] = {"effective_date": "2026-12-07", "signatory_name": "Authorised Signatory", "signatory_title": "Director",
                                  "nda_type": rng.choice(["mutual", "one-way"]), "party_jurisdiction": rng.choice(["Ireland", "New York"]), "direction": rng.choice(["client discloses", "client receives"]),
                                  "personal_data": rng.random() < 0.35}
        out.append(req)
    return out


def main() -> dict:
    con = connect(fresh=True)
    seed(con)
    runs, now = [], datetime(2026, 12, 7, 9, 0)
    for i, r in enumerate(sample_requests()):
        runs.append(run(con, r, now + timedelta(minutes=17 * i)))
    (ROOT / "data" / "flow_runs.json").write_text(json.dumps(runs, indent=1))
    return {"runs": runs}


if __name__ == "__main__":
    from collections import Counter
    r = main()["runs"]
    print(Counter(x["outcome"] for x in r), Counter(x.get("approver") for x in r))
    print([(x["request_id"], x["conflict_hits"]) for x in r if x.get("conflict_hits")])
    print([s for x in r for s in x["steps"] if s["status"] == "Failed"])
