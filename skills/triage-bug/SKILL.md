---
name: triage-bug
description: Triage a bug before anyone fixes it. Locate the likely files, record them on a Jira bug ticket, claim them, and check for other bugs or PRs on the same code. Use whenever a bug, error, failing behaviour or stack trace is reported and someone wants to fix it, even "quickly".
---

# Triage a bug (before fixing)

Why this exists: with coding agents, a bug can be fixed minutes after it is found. The old backlog step (log, analyse, prioritise) made people coordinate without noticing; without it, two people fix different bugs in the same code and the merge is a mess. This skill brings the coordination back in minutes. Template: `adlc template ticket-bug`.

## Steps

1. **Ticket first.** Find or create the Jira bug: summary, steps to reproduce, expected behaviour, actual behaviour with the error. No fix without a ticket: Jenkins rejects PRs without a Jira key.
2. **Locate, don't fix.** From the stack trace or symptom, find the likely files: search the code, read the trace, use `git log -p` and `git blame` on suspects. Do not change code yet.
3. **Record code areas** on the ticket: the specific files (not whole folders unless needed).
4. **Check collisions**: run `adlc overlap --ticket KEY` (other open tickets and open PRs touching those files). Also run `adlc claims refresh` then `adlc claims check <file>` for each file.
5. **Decide with the people involved** when there is a match:
   - Same root cause or same function: one person fixes both; link the tickets.
   - Different fixes in the same file: sequence them; the second rebases after the first merges.
   - No real conflict: say why.
   Write the decision in the Overlap check field.
6. **Claim**: move the ticket to In Progress (this claims its code areas for everyone's editing hooks), branch `bugfix/KEY-123-short-title`.
7. **Failing test first.** Write a test that reproduces the bug, run it, and check it fails for the reason you expect. Commit it on its own. Open a draft PR on that commit so the Jenkins overlap scan runs from the start.
8. **Fix without touching that test.** On `bugfix/` branches the test-guard hook blocks edits to committed tests and eval cases, and `adlc risk` raises a bug PR that changes an existing test to medium. If the test itself is wrong, stop and ask the person you work with.

If many bugs arrive at once (after a demo or UAT), suggest naming a bug captain who triages and assigns them by code area.
