# Plan: <TICKET-KEY> <short title>

Committed as `plans/<TICKET-KEY>.md` on the ticket's branch, before the code. Written in plan mode
from the ticket's Definition of Ready; approved by the developer (tech lead for high risk).
`adlc risk` requires it above low risk and lists changed files that it does not name.
When the build departs from the plan, update this file in the same commit.

Ticket: <Jira link> · Approved by: <name> · Date: <YYYY-MM-DD>

## Files that change
<!-- One path or glob per bullet. `adlc risk` reads this list. -->
- `src/<package>/<module>/<file>.py`
- `tests/<module>/test_<file>.py`

## Order of work
1. <first step>
2. <second step>

## Risks
<!-- What this could break, the riskiest step, options considered and not taken. -->
- <risk and how the plan handles it>

## Proof
<!-- How each acceptance criterion is shown to hold: tests, eval cases, a screenshot. -->
- <acceptance criterion> → <test or eval that proves it>
