# NDA template changelog

Versioning: MAJOR = clause meaning changes (needs Knowledge Lawyer sign-off), MINOR = new optional clause or question, PATCH = wording/typo with no change in meaning.
Every release runs the golden-file regression (`tests/test_docgen.py`); a changed output without a version bump fails the build.

## 1.3.0 - 2026-11-20
- Added standstill clause and questions, shown only when the purpose is an M&A transaction.
- Validation: New York law with personal data now blocks and refers to Data Protection.

## 1.2.0 - 2026-10-02
- Added non-solicitation clause (companies only) with 6-24 month period.

## 1.1.1 - 2026-09-15
- Wording: "employees and advisers" (was "staff and advisors").

## 1.1.0 - 2026-08-28
- Governing law now defaults from the counterparty's jurisdiction.

## 1.0.0 - 2026-08-01
- First release: mutual and one-way NDA, personal data clause, Irish / E&W / NI / NY law.
