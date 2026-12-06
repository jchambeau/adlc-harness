# Agent instructions

Read `CONSTITUTION.md` first. Keep this file short: reusable guidance lives in the ADLC harness skills.

- Work only on a Jira ticket that passed the Definition of Ready (`adlc dor --ticket KEY`). The branch name carries the key: `feature/KEY-123-short-title` or `bugfix/KEY-123-short-title`.
- Stay inside the ticket's declared code areas. If you need to go outside them, stop and update the ticket first.
- Bugs: use the `triage-bug` skill before changing any code.
- Open a draft PR on the first commit. Before asking for review, run `adlc risk --ticket KEY` and paste the result in the PR description.
- Prompt, tool or agent changes need eval cases and a passing eval report.
- Never put production or personal data in code, fixtures, prompts or your own context.
