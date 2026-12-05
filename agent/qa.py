"""Document Q&A agent over the contract library: retrieve the best clause, answer extractively with a citation,
and decline when the evidence is weak. Same shape as a Copilot Studio agent with a SharePoint knowledge source:
retrieval -> grounded answer -> citation -> fallback topic ("I couldn't find that - escalate to the matter team").
"""
import re
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from agent.extract import sections

ROOT = Path(__file__).resolve().parent.parent
DOC_ID = re.compile(r"\b(MSA|NDA|DPA|SOW)-(\d{1,3})\b", re.I)
SYN = {"law": "governed laws", "jurisdiction": "governed laws courts", "cap": "liability exceed", "liability": "liability exceed",
       "pay": "invoice payment", "payment": "invoice payment", "renew": "renews automatically non-renewal", "renewal": "renews automatically",
       "terminate": "terminate convenience notice", "termination": "terminate convenience notice", "notice": "notice days",
       "confidential": "confidential information", "confidentiality": "confidential information years", "breach": "personal data breach notify hours",
       "sub-processor": "sub-processor authorisation", "subprocessor": "sub-processor authorisation", "long": "years term", "term": "continues years"}


class ContractQA:
    def __init__(self, threshold: float = 0.18):
        self.chunks = []
        for p in sorted((ROOT / "data" / "contracts").glob("*.txt")):
            for h, b in sections(p.read_text()):
                self.chunks.append({"doc": p.stem, "section": h, "text": b})
        self.vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        self.m = self.vec.fit_transform([f"{c['section']} {c['text']}" for c in self.chunks])
        self.threshold = threshold

    def ask(self, question: str) -> dict:
        q = question.lower()
        expanded = q + " " + " ".join(v for k, v in SYN.items() if k in q)
        ids = {f"{a.upper()}-{int(b):03d}" for a, b in DOC_ID.findall(question)}
        if not any(k in q for k in SYN):           # no contract topic recognised -> fallback topic, don't guess
            return {"answer": "That isn't something I can answer from the contract library. I've flagged it for the matter team.",
                    "citation": None, "score": 0.0, "declined": True}
        scores = (self.m @ self.vec.transform([expanded]).T).toarray().ravel()
        if ids:
            mask = np.array([c["doc"] in ids for c in self.chunks])
            if not mask.any():
                return {"answer": f"I can't find {', '.join(sorted(ids))} in the contract library.", "citation": None, "score": 0.0, "declined": True}
            scores = np.where(mask, scores, -1)
        best = int(scores.argmax())
        if scores[best] < self.threshold:
            return {"answer": "I couldn't find that in the contract library. I've flagged it for the matter team.", "citation": None,
                    "score": float(scores[best]), "declined": True}
        c = self.chunks[best]
        return {"answer": c["text"], "citation": f"{c['doc']} - {c['section']}", "doc": c["doc"], "section": c["section"],
                "score": float(scores[best]), "declined": False}


def eval_set(truth: list[dict], seed: int = 2) -> list[dict]:
    """Questions with expected source clause and expected value; includes unanswerable ones."""
    import random
    rng = random.Random(seed)
    qs = []
    templ = [("governing_law", "7. Governing Law", ["What law governs {id}?", "Which jurisdiction applies to {id}?"]),
             ("notice_days", "6. Termination", ["How much notice do we need to terminate {id}?", "What is the termination notice period in {id}?"]),
             ("payment_days", "3. Fees and Payment", ["What are the payment terms in {id}?"]),
             ("liability_cap", "4. Limitation of Liability", ["What is the liability cap in {id}?"]),
             ("confidentiality_years", "5. Confidentiality", ["How long do confidentiality obligations last under {id}?"]),
             ("auto_renewal", "2. Term", ["Does {id} renew automatically?"])]
    for t in truth:
        for field, sec, phr in templ:
            if t.get(field) is None and field != "auto_renewal":
                continue
            if rng.random() < 0.3:
                qs.append({"q": rng.choice(phr).format(id=t["id"]), "doc": t["id"], "section": sec, "field": field, "value": t[field], "answerable": True})
    for u in ["What is the insurance requirement in MSA-001?", "Who is the relationship partner for Foyle Data?", "What is the VAT rate on our invoices?",
              "Summarise the indemnity in NDA-002", "What is the governing law of MSA-099?", "What did the client say on yesterday's call?",
              "What are the service levels in MSA-005?", "How many staff does the Supplier have?"]:
        qs.append({"q": u, "doc": None, "section": None, "field": None, "value": None, "answerable": False})
    return qs


def value_in(answer: str, field: str, value) -> bool:
    a = answer.lower()
    if field == "auto_renewal":
        return ("renews automatically" in a) == bool(value) and ("not renew" in a) == (not value)
    if field in ("notice_days", "payment_days"):
        return f"({value})" in a
    if field in ("confidentiality_years",):
        return f"{value} year" in a
    if field == "liability_cap":
        return {"12 months' fees": "twelve (12) months", "unlimited": "unlimited", "200% of annual fees": "200%"}.get(value, str(value).replace("EUR ", "").lower()) in a
    return str(value).lower() in a


def evaluate(qa: ContractQA, qs: list[dict]) -> dict:
    rows = []
    for q in qs:
        r = qa.ask(q["q"])
        if q["answerable"]:
            ok_cite = (not r["declined"]) and r.get("doc") == q["doc"] and r.get("section") == q["section"]
            ok_val = (not r["declined"]) and value_in(r["answer"], q["field"], q["value"])
            rows.append({**q, "declined": r["declined"], "citation_ok": ok_cite, "answer_ok": ok_val, "pass": ok_cite and ok_val, "got": r.get("citation")})
        else:
            rows.append({**q, "declined": r["declined"], "citation_ok": None, "answer_ok": None, "pass": r["declined"], "got": r.get("citation")})
    import pandas as pd
    df = pd.DataFrame(rows)
    a, u = df[df.answerable], df[~df.answerable]
    return {"rows": df, "answerable_pass": float(a["pass"].mean()), "citation_accuracy": float(a.citation_ok.mean()),
            "correct_refusals": float(u["pass"].mean()), "false_refusals": float(a.declined.mean()), "n": len(df)}


def hard_set(truth: list[dict]) -> list[dict]:
    """Paraphrased questions written the way lawyers actually ask - expected to expose the limits of keyword retrieval."""
    t = {x["id"]: x for x in truth}
    msa = [k for k, v in t.items() if v["type"] == "MSA"]
    a, b, c, d = msa[0], msa[1], msa[2], msa[3]
    rows = [
        (f"If we want out of {a} early, how quickly can we get out?", a, "6. Termination", "notice_days"),
        (f"When do we have to tell the supplier we don't want {b} to roll over?", b, "2. Term", "auto_renewal"),
        (f"How exposed are we financially if things go wrong under {c}?", c, "4. Limitation of Liability", "liability_cap"),
        (f"Whose courts would hear a dispute on {d}?", d, "7. Governing Law", "governing_law"),
        (f"How long until we must settle bills under {a}?", a, "3. Fees and Payment", "payment_days"),
        (f"What happens if {b} isn't renewed - does it just end?", b, "2. Term", "auto_renewal"),
        (f"Is there a ceiling on damages in {d}?", d, "4. Limitation of Liability", "liability_cap"),
        (f"How long must we keep {c}'s secrets after it ends?", c, "5. Confidentiality", "confidentiality_years"),
    ]
    return [{"q": q, "doc": doc, "section": s, "field": f, "value": t[doc][f], "answerable": True} for q, doc, s, f in rows]
