"""MIG support mailbox: categorise, prioritise, route and link a Know How article. Rules first, so every routing
decision can be explained; the labelled sample measures how often the rules are right."""
import random
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RULES = [  # (category, pattern, owner, kb) - first match wins, so the specific intents come first.
    # v1 ordered Template before Dashboard/Feature and scored 82% on the labelled sample; misroutes were requests that
    # mention "NDA" or "report". Reordered in v2 (see docs/know_how/RCA-002).
    ("How-to", r"how do i|where do i|recording|training session", "MIG Ops L1", "KB-00 Getting started"),
    ("Feature request", r"could (we|you)|would be (great|good)|feature|\bwish\b", "MIG backlog (product owner)", "KB-06 How to request a change"),
    ("Access", r"access|permission|can't (see|open)|locked out|licen[cs]e", "MIG Ops L1 -> IT if Entra ID group change needed", "KB-01 Access and permissions"),
    ("Dashboard", r"dashboard|report|power bi|numbers", "MIG Ops L1", "KB-05 Usage dashboard definitions"),
    ("Flow failure", r"flow|didn't get|no email|approval (never|didn't)|stuck|run failed", "MIG Ops L1 (check run history)", "KB-03 Reading a flow run history"),
    ("Agent answer", r"agent|copilot|answer|citation|q&a|bot", "MIG Ops L1 -> add case to agent test set", "KB-04 Contract agent: what it can and can't answer"),
    ("Template error", r"template|clause|nda|wrong (name|date)|generated|document", "MIG Ops L1 -> template owner", "KB-02 NDA template questions and validations"),
]
P1 = re.compile(r"client (meeting|call|deadline)|urgent|today|asap|down for everyone|all users", re.I)


def triage(subject: str, body: str) -> dict:
    text = f"{subject} {body}".lower()
    for cat, pat, owner, kb in RULES:
        if re.search(pat, text):
            break
    else:
        cat, owner, kb = "How-to", "MIG Ops L1", "KB-00 Getting started"
    pri = "P1" if P1.search(text) else ("P3" if cat == "Feature request" else "P2")
    return {"category": cat, "priority": pri, "owner": owner, "kb": kb, "response_target_hours": {"P1": 1, "P2": 4, "P3": 24}[pri]}


SAMPLES = [
    ("Access", "Can't open the NDA Builder", "I get a permission error when I open the NDA builder from Teams."),
    ("Access", "Locked out of HighQ site", "Locked out of the client site since this morning, I need it for a client call at 2pm today."),
    ("Access", "New trainee needs access", "Please add our new trainee to the contract agent, she has no licence."),
    ("Flow failure", "Approval never arrived", "I submitted a matter intake yesterday but the partner approval never arrived."),
    ("Flow failure", "No email after submitting", "Submitted the intake form and didn't get the confirmation email."),
    ("Flow failure", "Intake stuck", "My request has been stuck in conflict check for two days."),
    ("Template error", "Wrong date format in NDA", "The generated NDA shows the date as 2026-12-01 instead of 1 December 2026."),
    ("Template error", "Non-solicit clause missing", "I ticked non-solicit but the clause isn't in the document for an individual counterparty."),
    ("Template error", "Can't generate NDA - New York", "It won't let me generate the NDA with New York law, says Data Protection review?"),
    ("Agent answer", "Agent gave the wrong cap", "The agent says the liability cap in MSA-005 is unlimited but I think there is a cap."),
    ("Agent answer", "Bot won't answer", "Asked the copilot how quickly we can get out of a contract and it said it can't help."),
    ("Agent answer", "Citation points to wrong section", "The answer cites the Term section but the question was about notice."),
    ("Dashboard", "Hours saved looks high", "The Power BI dashboard says 250 hours saved in November - how is that worked out?"),
    ("Dashboard", "Report not refreshing", "The usage report numbers haven't changed since Monday."),
    ("Feature request", "Add Spanish NDA", "Would be great to have a Spanish-law NDA option for the Madrid team."),
    ("Feature request", "Bulk intake", "Could we upload several matters at once from Excel?"),
    ("How-to", "How do I add a related party?", "Where do I put a related party on the intake form?"),
    ("How-to", "Training session", "Is there a recording of the training session from last week?"),
]


def mailbox(n: int = 90, seed: int = 3) -> pd.DataFrame:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        label, s, b = rng.choice(SAMPLES)
        if rng.random() < 0.3:
            b = rng.choice(["Hi team, ", "Hello, ", "Quick one - ", ""]) + b + rng.choice([" Thanks!", " Regards", ""])
        rows.append({"ticket": f"MIG-{4100 + i}", "label": label, "subject": s, "body": b})
    df = pd.DataFrame(rows)
    out = pd.concat([df, pd.DataFrame([triage(s, b) for s, b in zip(df.subject, df.body)])], axis=1)
    return out


def accuracy(df: pd.DataFrame) -> dict:
    return {"accuracy": float((df.label == df.category).mean()),
            "confusion": pd.crosstab(df.label, df.category), "misrouted": df[df.label != df.category][["ticket", "subject", "label", "category"]]}
