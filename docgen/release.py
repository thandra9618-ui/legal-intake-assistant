"""Template release check: golden-file regression tied to the template version.

  python -m docgen.release check     # fails if any golden output changed without a version bump
  python -m docgen.release accept    # after bumping the version: re-record goldens for the new version
"""
import json
import sys
from pathlib import Path

from docgen import engine as E

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "golden"
CASES = {
    "mutual_basic": {"client_name": "Corrib Foods Holdings Ltd", "party_name": "Lagan Robotics Ltd", "effective_date": "2026-12-01",
                     "signatory_name": "Aoife Kelly", "signatory_title": "COO"},
    "oneway_mna_standstill": {"client_name": "Corrib Foods Holdings Ltd", "party_name": "Brightwater Capital LLC", "party_jurisdiction": "New York",
                              "nda_type": "one-way", "direction": "client discloses", "purpose": "evaluating a potential M&A transaction",
                              "standstill": True, "standstill_months": 9, "effective_date": "2026-11-15", "signatory_name": "Dan Ruiz", "signatory_title": "Partner"},
    "mutual_personal_data_nonsolicit": {"client_name": "Mourne Health Ltd", "party_name": "Foyle Data Ltd", "party_jurisdiction": "Northern Ireland",
                                        "personal_data": True, "include_non_solicit": True, "non_solicit_months": 6, "term_years": 3,
                                        "confidentiality_years": 5, "effective_date": "2026-10-01", "signatory_name": "Ciaran Doyle", "signatory_title": "CEO"},
    "individual_oneway": {"client_name": "Corrib Foods Holdings Ltd", "party_name": "Priya Nair", "party_type": "individual", "nda_type": "one-way",
                          "direction": "client receives", "purpose": "Other", "purpose_other": "reviewing a recipe consultancy proposal",
                          "effective_date": "2026-09-09", "signatory_name": "Priya Nair"},
}


def check() -> list[str]:
    t = E.load_template()
    problems = []
    for name, answers in CASES.items():
        f = GOLDEN / f"{name}.json"
        if not f.exists():
            problems.append(f"{name}: no golden file (run accept)")
            continue
        g = json.loads(f.read_text())
        text = E.as_text(E.assemble(t, answers))
        if text != g["text"] and g["version"] == t["version"]:
            problems.append(f"{name}: output changed but template version is still {t['version']} - bump it and update the CHANGELOG")
        elif text != g["text"]:
            problems.append(f"{name}: output changed for new version {t['version']} - review the diff, then run accept")
    return problems


def accept():
    t = E.load_template()
    GOLDEN.mkdir(parents=True, exist_ok=True)
    for name, answers in CASES.items():
        (GOLDEN / f"{name}.json").write_text(json.dumps({"version": t["version"], "answers": answers,
                                                         "text": E.as_text(E.assemble(t, answers))}, indent=1))


if __name__ == "__main__":
    if sys.argv[1:] == ["accept"]:
        accept()
        print("goldens recorded")
    else:
        p = check()
        print("\n".join(p) or "all golden outputs match")
        sys.exit(1 if p else 0)
