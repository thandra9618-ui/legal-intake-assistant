# Solution design

```
 Teams / browser
      │
 Power Apps intake form ──► Dataverse (hr_matter, hr_party, hr_matterparty, hr_approval, hr_generateddocument)
      │                              ▲
      ▼                              │
 Power Automate cloud flow ─ conflict check ─ approval routing (Approvals) ─ Outlook notifications
      │
      ├─► Document automation (Contract Express in production; docgen/ in this repo): NDA assembled from question set + clause library
      │      └─► SharePoint matter library (Word, versioned)
      └─► Word "Populate a Microsoft Word template" for simple merges (cover letter)

 Copilot Studio agent ── knowledge: SharePoint contract library ── action: "Start matter intake" flow
 Power BI ── Dataverse + usage log ── MIG usage & value report
```

## Where each piece lives in this repo

| Production component | This repo (runnable stand-in) |
|---|---|
| Contract Express template + question logic | `templates/nda/template.yaml`, `docgen/engine.py`, `docgen/expr.py` |
| Interview UI | `web/logic.js` + `outputs/nda_builder.html` (same logic as Python, parity-tested) |
| Word template for Power Automate | `outputs/CoverLetter_PowerAutomate_template.docx` (plain-text content controls) |
| Dataverse tables | `intake/schema.sql` (same table and column names) |
| Cloud flow | `intake/flow.py` (same steps; writes a run history) |
| Copilot Studio agent | `agent/qa.py` (retrieval, citation, fallback) + `agent/playbook.yaml` review rules |
| Power BI model | `outputs/powerbi/*.csv` + `measures.dax` |

## Key design decisions
1. **Conditional drafting stays in document automation.** Power Automate's Word action fills fields but can't include or drop clauses. Clause logic in a flow would be untestable.
2. **One expression language for all logic** (show_if, include_if, validations, computed fields). It's whitelisted so a template author can't run code, and the JS port is checked against Python on 400 random interviews.
3. **Validate early.** The New York law + personal data rule fires in the intake flow after approval (RCA-001). v1.1 moves the question onto the intake form.
4. **The agent declines rather than guesses.** It quotes clauses verbatim with a citation. A fallback topic escalates to the matter team.
5. **Rules before AI for triage and routing.** Every decision can be explained to Risk and audited.

## Environments and ALM
| Environment | Purpose | Promotion |
|---|---|---|
| Dev | build, unmanaged solution | export managed solution |
| Test | UAT with Knowledge Lawyers and two practice groups | sign-off recorded in the release note |
| Prod | live | Power Platform pipeline; environment variables for SharePoint site and approver groups; connection references per environment |

## Security
Dataverse security roles:
- **Requester:** create and read own matters.
- **Risk:** read all, update approval.
- **MIG Admin:** full access.

SharePoint libraries inherit from the matter. The agent's knowledge source is scoped to the contract library only.

## The same app in Mendix (for comparison)
| Power Platform | Mendix |
|---|---|
| Dataverse tables and relationships | Domain model entities and associations |
| Power Apps screens | Pages with data views and list views |
| Cloud flow steps | Microflows (validate → conflict check → route) |
| Security roles | Module roles and entity access rules |
| Managed solutions and pipelines | Mendix deployment pipeline (team server → test → acceptance → prod) |
