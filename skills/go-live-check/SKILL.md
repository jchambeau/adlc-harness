---
name: go-live-check
description: Check whether a project is ready to go live (gate G4). Lists open hypotheses, open risks, missing definition-of-done metrics and missing production setup. Use before a release or go-live decision, or when asked "are we ready for prod?".
---

# Go-live check (G4)

Goal: a clear yes or no, with the exact list of what blocks go-live. The go-live is the human-approved change into production; for not-yet-live solutions this is where segregation of duties is enforced.

## Steps

1. Run `adlc page check --gate g4 --page-id <id>`. It fails on:
   - any hypothesis not Confirmed, Replaced or Closed;
   - any risk or dependency not Closed, Mitigated or sponsor-Accepted;
   - definition-of-done metrics without baseline, target or measurement method;
   - an empty Target production setup section.
2. Check the data dictionary: `adlc dict validate`, and list datapoints still in `status: hypothesis`.
3. Check in Jira that all epics in the definition of done are Done, and that no bug of the project is open with high priority.
4. Check a runbook and monitoring are linked in Target production setup.
5. Report: **Ready** or **Not ready**, then the blocking items grouped by owner, each with the action that would close it.

G4 is signed off by the product owner; the proxy PO and tech lead do the work; the sponsor must have accepted any risk still open.
