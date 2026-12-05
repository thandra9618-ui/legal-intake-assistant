"""Clause extraction and playbook review (the ContractMatrix-style 'review table')."""
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NUM_WORDS = {"fourteen": 14, "thirty": 30, "forty-five": 45, "sixty": 60, "ninety": 90}


def sections(text: str) -> list[tuple[str, str]]:
    out = []
    for block in text.strip().split("\n\n"):
        head, _, body = block.partition("\n")
        out.append((head.strip(), body.strip()))
    return out


def extract(doc_id: str, text: str) -> dict:
    t = text
    f = {"id": doc_id, "type": doc_id.split("-")[0]}
    m = re.search(r"governed by the laws? of (.+?), and the parties", t)
    f["governing_law"] = m.group(1).strip() if m else None
    m = re.search(r"continues for (\d+) year", t)
    f["term_years"] = int(m.group(1)) if m else None
    f["auto_renewal"] = bool(re.search(r"renews automatically", t))
    m = re.search(r"terminate this Agreement for convenience on [a-z-]+ \((\d+)\) days", t)
    f["notice_days"] = int(m.group(1)) if m else None
    m = re.search(r"confidential for (\d+) year", t)
    f["confidentiality_years"] = int(m.group(1)) if m else None
    m = re.search(r"invoice within [a-z-]+ \((\d+)\) days", t)
    f["payment_days"] = int(m.group(1)) if m else None
    cap = None
    if re.search(r"Liability is unlimited", t):
        cap = "unlimited"
    elif re.search(r"twelve \(12\) months", t):
        cap = "12 months' fees"
    elif m := re.search(r"\(EUR ([\d,]+)\)", t):
        cap = f"EUR {m.group(1)}"
    elif re.search(r"\(200%\) of the annual fees", t):
        cap = "200% of annual fees"
    f["liability_cap"] = cap if f["type"] == "MSA" else None
    return f


def review(fields: dict, playbook: dict) -> list[dict]:
    """Compare extracted terms with the firm's playbook positions; each finding has a RAG and the fallback position."""
    out = []
    for rule in playbook["rules"]:
        if fields["type"] not in rule["applies_to"]:
            continue
        v = fields.get(rule["field"])
        if v is None:
            out.append({"rule": rule["name"], "value": None, "rag": "Amber", "note": "not found - check manually"})
            continue
        ok = {"in": lambda: v in rule["allowed"], "max": lambda: v <= rule["max"], "min": lambda: v >= rule["min"],
              "not_in": lambda: v not in rule["blocked"]}[rule["test"]]()
        out.append({"rule": rule["name"], "value": v, "rag": "Green" if ok else rule.get("severity", "Red"),
                    "note": "" if ok else rule["fallback"]})
    return out


def run() -> dict:
    pb = yaml.safe_load((ROOT / "agent" / "playbook.yaml").read_text())
    truth = {t["id"]: t for t in json.loads((ROOT / "data" / "contracts_truth.json").read_text())}
    rows, findings = [], []
    for p in sorted((ROOT / "data" / "contracts").glob("*.txt")):
        f = extract(p.stem, p.read_text())
        rows.append(f)
        for r in review(f, pb):
            findings.append({"contract": p.stem, **r})
    fields = ["governing_law", "term_years", "auto_renewal", "notice_days", "confidentiality_years", "payment_days", "liability_cap"]
    acc = {k: sum(r[k] == truth[r["id"]][k] for r in rows) / len(rows) for k in fields}
    return {"extracted": rows, "findings": findings, "accuracy": acc}
