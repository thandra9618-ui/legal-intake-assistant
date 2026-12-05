# RCA-002: support tickets misrouted by triage rules (v1)

**Symptom:** feature requests and dashboard questions landed in the template queue.

**Measurement:** on the 90-ticket labelled sample, v1 rules routed 82% correctly. Misroutes were "Add Spanish NDA" (contains "NDA"), "Report not refreshing" and "How do I add a related party?".

**Root cause:** first-match rules were ordered by expected volume, not specificity.

**Fix (v2):** specific intents first (How-to, Feature request, Access, Dashboard), then the broad ones. 100% on the same sample. That is an optimistic figure because it is the sample used to tune the rules. Next month's tickets will be labelled to re-measure.
