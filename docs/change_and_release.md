# Change and release process

1. **Request:** ticket in the MIG backlog with the business owner and acceptance criteria.
2. **Build in Dev:** unmanaged solution, or a template branch for document automation.
3. **Automated checks:**
   - `python -m docgen.release check` (golden files vs template version);
   - template lint (unknown fields, forward dependencies);
   - JS/Python parity tests;
   - agent test sets.
4. **Test environment:** UAT script signed off by a Knowledge Lawyer and one practice-group user.
5. **Release note:** version, change summary, test results, rollback plan.
6. **Prod:** deploy the managed solution via pipeline, then announce in the MIG Teams channel and update Know How.
7. **Rollback:** re-import the previous managed solution, or restore the previous template version (each generated document records its version).

## Template release checklist (document automation)
- [ ] Version bumped per CHANGELOG rules (MAJOR / MINOR / PATCH)
- [ ] CHANGELOG entry written
- [ ] Lint clean
- [ ] Golden outputs reviewed and re-accepted (`python -m docgen.release accept`)
- [ ] Knowledge Lawyer sign-off for MAJOR changes
- [ ] Training note added to KB-02
