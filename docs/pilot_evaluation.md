# Pilot evaluation: new legal AI tool (template plus worked example)

Use this to decide whether a tool on trial (for example a contract review or drafting assistant) should go beyond pilot.

| Criterion | Weight | How measured | Pass mark |
|---|---:|---|---|
| Accuracy on our documents | 30 | Firm test set: questions with known answers and citations (the format of `outputs/agent_eval_results.csv`) | ≥ 90% correct with right citation; 0 invented terms |
| Safe failure | 15 | Unanswerable questions: share correctly declined | ≥ 95% |
| Time saved | 20 | Timed walkthrough, 5 users × 3 tasks, before and after | ≥ 40% |
| Adoption | 10 | Weekly active users / invited users in weeks 3-4 | ≥ 50% |
| Security and confidentiality | 15 | InfoSec questionnaire, data residency, retention, training-on-data terms | All must-haves met |
| Integration effort | 10 | Fits HighQ / SharePoint / Power Platform; SSO; API | Documented path |

**Decision rule:** a weighted score of at least 75 with no failed must-have moves to a production business case. Anything else is extended or stopped, with the reasons recorded.

## Worked example: the contract assistant in this repo

| Criterion | Result | Score |
|---|---|---:|
| Accuracy (standard questions) | 51/51 correct with citation | 30 |
| Accuracy (paraphrased questions) | 0/8: declined every one | counted as a gap |
| Safe failure | 8/8 unanswerable declined; 0 wrong answers | 15 |
| Time saved | 10 minutes per answered question (assumed, not yet timed) | 10 |
| Verdict | **Extend pilot.** Safe but too literal. Re-test with semantic retrieval before go-live. | |
