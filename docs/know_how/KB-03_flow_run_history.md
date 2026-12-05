# KB-03 Reading a flow run history
1. Power Automate → My flows → *Matter intake* → 28-day run history, or `data/flow_runs.json` locally.
2. Open the run and find the first step with status **Failed**. Its error explains the cause.
3. Common causes:
   - unknown client: the client isn't in Dataverse (add via the client onboarding process);
   - missing client name;
   - NDA validation (see KB-02).
4. If an approval is "stuck", check the approver group in the environment variable and whether the approver has the Approvals app notification.
