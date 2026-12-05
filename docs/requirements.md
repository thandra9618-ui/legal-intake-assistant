# Requirements: matter intake and contract assistant

**Sponsor:** Head of Markets Innovation (fictional) | **Users:** associates, trainees, paralegals, Risk & Conflicts, Knowledge Lawyers | **Status:** v1 delivered

## Problem
Fee earners email intake requests in free text, conflicts are checked by hand, NDAs are drafted from an old Word precedent (about 75 minutes each), and nobody can show how much time the tools save.

## User stories and acceptance criteria

| # | As a... | I want... | Acceptance criteria |
|---|---|---|---|
| US1 | Associate | to open a matter through a form | Required fields enforced; unknown clients rejected with a reason; matter number returned in the confirmation email |
| US2 | Risk & Conflicts | new parties checked against adverse and related parties automatically | Fuzzy match on normalised names (suffixes and punctuation ignored); any hit routes to Risk & Conflicts with the matched matter |
| US3 | Supervising partner | to approve non-standard or high-value matters only | Routing rules in priority order (conflict > high-risk country > value > €250k > matter type); standard NDAs auto-approve with 10% sampled review |
| US4 | Associate | a first-draft NDA in minutes | Interview shows only relevant questions; clauses included by rule; invalid combinations blocked with a clear message; Word output with template version and answers hash in the footer |
| US5 | Knowledge Lawyer | to control template changes | Semantic versioning, changelog, golden-file regression; a changed output without a version bump fails the release |
| US6 | Associate | to ask questions about signed contracts | Answers quote the clause and cite contract and section; declines when the evidence is weak; never invents terms |
| US7 | MIG lead | to see usage and value | Monthly uses, active users, hours saved, value (agreed rate), tickets per 100 uses, by solution and practice group |
| US8 | MIG Ops | a support process | Mailbox triage by category and priority with response targets, Know How articles, RCA for repeat issues |

## Non-functional requirements
- **Confidentiality:** client data stays in the firm's tenant (Dataverse / SharePoint). No client data in prompts sent to external tools without approval.
- **Auditability:** every flow run keeps a step history. Every generated document records template version and answers hash.
- **Change control:** dev → test → prod through managed solutions. UAT sign-off before prod.
- **Accessibility:** forms work by keyboard and at phone width.

## Out of scope (v1)
E-signature, billing system integration, non-English templates (a Spanish-law NDA is in the backlog).
