# Build guide: the same solution in Power Platform

Use a free **Power Apps Developer Plan** environment, or a Microsoft 365 developer tenant. Create everything inside one solution called `MIG Matter Intake` so it can move between environments.

## 1. Dataverse tables (from `intake/schema.sql`)
1. Solution → New → Table for each `hr_` table. Use the display names *Matter*, *Party*, *Matter Party*, *Approval* and *Generated Document*.
2. Make the choice columns **Choices**:
   - matter type: NDA, Commercial contract, M&A, Employment, Data protection, Disputes;
   - status: Submitted → Closed;
   - role: Client, Counterparty, Adverse party, Related party.
3. Add relationships:
   - Matter many-to-one Client;
   - Matter Party many-to-one Matter and many-to-one Party;
   - Approval many-to-one Matter.
4. Add a text column `hr_normalised` on Party, filled by the flow, for conflict search.

## 2. Canvas app: intake form
- One screen with an Edit form bound to *Matter*.
- A gallery for parties, with Patch into *Party* and *Matter Party*.
- Validation: `If(IsBlank(DataCardValue_Client.Selected), Notify("Choose a client", NotificationType.Error), SubmitForm(frmMatter))`.
- **v1.1 (RCA-001):** add *Governing law* and *Personal data shared?* to the form, and block New York + personal data at submit.

## 3. Cloud flow: "Matter intake"
| Step | Action | Notes / expressions |
|---|---|---|
| Trigger | Dataverse: *When a row is added* (Matter) | Filter rows: `hr_status eq 'Submitted'` |
| Normalise | Compose | `toLower(replace(replace(triggerOutputs()?['body/hr_name'],' Ltd',''),' Limited',''))` (or call an Azure Function for the full rule set in `intake/flow.py`) |
| Conflict check | Dataverse: *List rows* (Party) | FetchXML with `like` on `hr_normalised`, joined to Matter Party where role is Adverse or Related |
| Route | Switch on the first rule that matches | conflict → Risk & Conflicts group; high-risk country → Risk; value > 250000 → partner; NDA → auto-approve |
| Approve | Approvals: *Start and wait for an approval* | Approve/Reject; write the outcome to *Approval* |
| Draft | HTTP to the document automation service (Contract Express API in production) | Save the returned .docx to the matter's SharePoint folder; write *Generated Document* with version and hash |
| Cover letter | Word Online: *Populate a Microsoft Word template* | Template = `CoverLetter_PowerAutomate_template.docx`; map ClientName, CounterpartyName, EffectiveDate, MatterNumber, SignatoryName, SignatoryTitle |
| Notify | Outlook: *Send an email (V2)* | Include matter number and link |
| Errors | Scope with *Configure run after = has failed* | Post to the MIG support channel with `workflow()?['run']?['name']` |

## 4. Copilot Studio agent: "Contract assistant"
- **Knowledge:** the SharePoint contract library only.
- **Topics:**
  - *Find a clause*, with trigger phrases from `agent/qa.py` SYN keys;
  - *Compare to playbook*, which calls a flow returning RAG findings;
  - *Start an NDA*, which calls the intake flow;
  - *Escalate*, the fallback: create a support ticket.
- **Settings:** generative answers on, citations required, content moderation high.
- **Testing:** import `outputs/agent_eval_results.csv` questions into the test pane. Re-run both test sets (standard and paraphrased) before every publish, and record pass rates in the release note.

## 5. Power BI
- Get data from `outputs/powerbi/*.csv` (or Dataverse) and build the star schema:
  - fact_usage → dim_date, dim_solution, dim_user;
  - fact_ticket → dim_date, dim_solution.
- Paste the measures from `measures.dax`.
- Report pages: Adoption, Value, Support. Publish to the MIG workspace and schedule refresh.

## 6. Logic Apps alternative
For integrations that need VNet access or higher throughput, rebuild the same flow as a Logic App (Standard) using the same workflow definition language. Keep secrets in Key Vault, referenced by managed identity.
