"""Synthetic contract library (the SharePoint document library the agent answers over) with ground truth."""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "data" / "contracts"
LAWS = ["Ireland", "England and Wales", "Northern Ireland", "New York", "Delaware"]
CAPS = [("12 months' fees", "the total fees paid or payable in the twelve (12) months before the claim"),
        ("EUR 1,000,000", "one million euro (EUR 1,000,000)"), ("EUR 250,000", "two hundred and fifty thousand euro (EUR 250,000)"),
        ("200% of annual fees", "two hundred per cent (200%) of the annual fees"), ("unlimited", None)]
PARTIES = ["Corrib Foods Holdings Ltd", "Lagan Robotics Ltd", "Mourne Health Ltd", "Foyle Data Ltd", "Barrow Energy plc", "Slaney Pharma Ltd"]
SUPPLIERS = ["Northgate Systems Ltd", "Silverline Software Inc", "Quayside Media Ltd", "Pinnacle Payments Ltd", "Clearwater Consulting Ltd", "Greenfield Biotech GmbH"]
WORDS = {30: "thirty (30)", 45: "forty-five (45)", 60: "sixty (60)", 90: "ninety (90)", 14: "fourteen (14)"}


def make(seed: int = 21) -> list[dict]:
    rng = random.Random(seed)
    docs = []
    for i in range(36):
        kind = ["MSA", "NDA", "SOW", "DPA"][i % 4] if i % 4 != 2 else "MSA"
        cid = f"{kind}-{i + 1:03d}"
        law = rng.choices(LAWS, [40, 25, 15, 12, 8])[0]
        cap_label, cap_text = rng.choice(CAPS)
        pay = rng.choice([30, 30, 45, 60, 90])
        renew = rng.random() < 0.5
        notice = rng.choice([14, 30, 60, 90])
        conf = rng.choice([1, 2, 3, 5])
        term = rng.choice([1, 2, 3])
        client, supplier = rng.choice(PARTIES), rng.choice(SUPPLIERS)
        sec = []
        sec.append(("1. Parties", f"This {'Master Services Agreement' if kind == 'MSA' else 'Non-Disclosure Agreement' if kind == 'NDA' else 'Data Processing Agreement'} is between {client} (the \"Customer\") and {supplier} (the \"Supplier\")."))
        sec.append(("2. Term", f"This Agreement starts on the Effective Date and continues for {term} year(s)." +
                    (f" It renews automatically for successive one-year periods unless either party gives at least {WORDS[notice]} days' written notice of non-renewal." if renew else " It does not renew automatically.")))
        if kind == "MSA":
            sec.append(("3. Fees and Payment", f"The Customer shall pay each undisputed invoice within {WORDS[pay]} days of receipt."))
            sec.append(("4. Limitation of Liability", (f"Each party's total aggregate liability under this Agreement shall not exceed {cap_text}." if cap_text
                                                         else "Nothing in this Agreement limits either party's liability. Liability is unlimited.") +
                        " Neither party excludes liability for death or personal injury caused by negligence or for fraud."))
        if kind in ("NDA", "MSA"):
            sec.append(("5. Confidentiality", f"Each party shall keep the other's Confidential Information confidential for {conf} year(s) after termination."))
        if kind == "DPA":
            sec.append(("3. Processing", f"The Supplier processes personal data only on the Customer's documented instructions and shall notify the Customer of a personal data breach within {rng.choice([24, 48, 72])} hours."))
            sec.append(("4. Sub-processors", "The Supplier shall not engage a sub-processor without the Customer's prior written authorisation."))
        sec.append(("6. Termination", f"Either party may terminate this Agreement for convenience on {WORDS[notice]} days' written notice."))
        sec.append(("7. Governing Law", f"This Agreement is governed by the laws of {law}, and the parties submit to the exclusive jurisdiction of its courts."))
        truth = {"id": cid, "type": kind, "client": client, "supplier": supplier, "governing_law": law, "term_years": term,
                 "auto_renewal": renew, "notice_days": notice, "confidentiality_years": conf if kind in ("NDA", "MSA") else None,
                 "payment_days": pay if kind == "MSA" else None, "liability_cap": cap_label if kind == "MSA" else None}
        docs.append({"truth": truth, "sections": sec})
    return docs


def write() -> list[dict]:
    LIB.mkdir(parents=True, exist_ok=True)
    docs = make()
    for d in docs:
        (LIB / f"{d['truth']['id']}.txt").write_text("\n\n".join(f"{h}\n{b}" for h, b in d["sections"]))
    (ROOT / "data" / "contracts_truth.json").write_text(json.dumps([d["truth"] for d in docs], indent=1))
    return docs
