# RCA-001: NDA drafts failing after auto-approval

**Symptom:** 4 of 17 auto-approved NDA requests (REQ-2609, REQ-2611, REQ-2619, REQ-2635) were approved but no draft was created. Requesters emailed asking where their NDA was.

**Investigation:** in each run history, *Generate NDA draft* failed with "New York law with personal data needs the Data Protection team's review". In all four, the counterparty was in New York (so governing law defaulted to New York) and personal data was ticked.

**Root cause:** the validation sits in the template, which runs **after** approval. The intake form doesn't ask about governing law or personal data, so the conflict is found too late and the requester only hears via a support ticket.

**Fix:**
1. **Short term:** the flow posts the failure to the MIG channel; L1 contacts the requester the same day.
2. **v1.1:** add governing law and personal data to the intake form and block the combination at submit, with the same message as the template.
3. Add a test case for this combination to the flow test pack.

**Prevention:** any template validation that can block a draft must also be checked on the intake form. This is added to the release checklist.
