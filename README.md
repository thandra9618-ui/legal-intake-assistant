# Matter intake & contract assistant

Legal technology solutions for a fictional law firm's innovation team:
- **document automation** (an NDA with question logic, a clause library and versioned templates);
- **matter intake** with conflict checking and approval routing;
- a **contract Q&A agent** and **playbook review**;
- a **usage and value dashboard**;
- the **support** side: mailbox triage, Know How articles and root-cause analyses.

Each piece is runnable here. `docs/power_platform_build_guide.md` shows how to build the same thing in Power Apps, Dataverse, Power Automate, Copilot Studio and Power BI.

![NDA Builder](docs/nda_builder.png)

## Run

```bash
pip install -r requirements.txt
python run_all.py            # builds every output below
python -m pytest -q          # 14 tests (includes the JavaScript parity test; needs Node 18+)
python -m docgen.release check
```

## What's in it

| Area | Files | What it shows |
|---|---|---|
| **Document automation** | `templates/nda/template.yaml`, `docgen/` | 21 questions with show-if logic, defaults from other answers, validations that block bad combinations, computed fields, 10 clauses with variants and include rules |
| Safe expression language | `docgen/expr.py`, `web/logic.js` | Whitelisted grammar for all question and clause logic; the same rules in Python and JavaScript, checked to agree on 400 random interviews |
| Interview UI | `outputs/nda_builder.html` | Questions appear as answers change and the draft updates live; vanilla JS, no install |
| Word output | `docgen/word.py` | Assembled NDA (.docx) with template version and answers hash in the footer, plus a cover-letter template with content controls for Power Automate's *Populate a Microsoft Word template* |
| Template version control | `templates/nda/CHANGELOG.md`, `docgen/release.py`, `tests/golden/` | Semantic versioning; golden-file regression fails if output changes without a version bump |
| **Matter intake** | `intake/schema.sql`, `intake/flow.py` | Dataverse-style relational model; flow: validate → fuzzy conflict check → approval routing → NDA draft → notify, with a run history for every run |
| **Contract review** | `agent/extract.py`, `agent/playbook.yaml` | Extracts governing law, term, renewal, notice, payment, liability cap and confidentiality from 36 contracts; RAG-rates them against the firm playbook |
| **Contract Q&A agent** | `agent/qa.py` | Retrieval with clause citation and a fallback topic that declines rather than guesses; tested on standard and paraphrased question sets |
| **Usage and value** | `analytics/usage.py`, `outputs/powerbi/` | Star schema CSVs and DAX measures (uses, active users, hours saved, value, tickets per 100 uses); `outputs/solutions_dashboard.html` |
| **Support (BAU)** | `support/triage.py`, `docs/know_how/` | Mailbox triage (category, priority, owner, response target, Know How article); 7 KB articles; 2 RCAs |
| Delivery documents | `docs/` | Requirements with acceptance criteria, solution design (with the Mendix equivalent), Power Platform build guide, change and release process, user guide, 10-minute demo script, pilot evaluation scorecard |

## Results from the synthetic run

- **Intake:** 40 requests: 17 auto-approved standard NDAs, 10 routed to a partner, 8 to Risk & Conflicts on fuzzy conflict hits, 5 returned for a missing or unknown client.
- **RCA-001:** 4 of 17 auto-approved NDAs failed to draft (New York law + personal data). The rule fires after approval. The fix moves the check onto the intake form.
- **Contract review:** 7 terms extracted from all 36 contracts. A governing-law regex bug ("England and Wales" read as "England") was caught by the ground-truth check and fixed. 5 red and 31 amber playbook findings.
- **Agent:** 51/51 standard questions answered with the right clause citation, and 8/8 unanswerable questions declined. **0/8 paraphrased questions answered.** The keyword gate fails safe (no wrong answers) but is too literal. That is the case for semantic retrieval or generative answers, with this test set as the release gate.
- **Usage (Mar-Nov):** 4,256 uses by 120 users, about 1,980 hours saved, 1.2 tickets per 100 uses.
- **Support triage:** v1 rules routed 82% correctly; reordered v2 rules route 100% of the same sample (optimistic: tuned on it, see RCA-002).

## Notes

- The firm, clients, people, contracts and usage are synthetic. The NDA wording is sample text, not legal advice.
- Contract Express, HighQ, Harvey and ContractMatrix are commercial tools and are not used here. The repo implements the same patterns (question logic, clause assembly, review tables, cited answers) so they map directly onto those tools.
- Contracts are generated from clause templates, so extraction is easier than on real documents. The paraphrased set shows where the simple approach stops working.
