# Agent instructions

Read `CONSTITUTION.md` first. Keep this file under a page: reusable guidance lives in the ADLC harness skills.

## Rules

- Work only on a Jira ticket that passed the Definition of Ready (`adlc dor --ticket KEY`). The branch name carries the key: `feature/KEY-123-short-title` or `bugfix/KEY-123-short-title`.
- Plan before code: use the `plan-ticket` skill (plan mode) and commit `plans/KEY-123.md` before the first code commit. If the work departs from the plan, update the plan in the same commit.
- Stay inside the ticket's declared code areas. If you need to go outside them, stop and update the ticket first.
- Bugs: use the `triage-bug` skill before changing any code. Write the failing test, commit it, then fix the code without editing that test.
- Open a draft PR on the first commit. Before asking for review, run the `review-pr` skill, then `adlc risk --ticket KEY --review-report review-report.json` and paste the result in the PR description.
- Prompt, tool or agent changes need eval cases and a passing eval report.
- Never put production or personal data in code, fixtures, prompts or your own context.
- To run several tasks in parallel, give each its own git worktree and ticket. Tasks that touch the same files run one after another.

## Commands

<!-- One command each, with what a healthy result looks like. -->
- Test: `<make test | pytest>` → ends with `N passed`, no failures or errors
- Lint: `<make lint | ruff check .>` → `All checks passed!`
- Types: `<mypy src>` → `Success: no issues found`
- Evals: `<command>` → writes `eval-report.json`, regression pass rate ≥ 98%
- Harness: `adlc risk --ticket KEY` → prints the risk class and no `FAIL` line

## Verifying your work

Run test, lint and types before you say a task is done, and paste the output.
If a test fails, fix the code, not the test. Never skip or delete a failing test.

## Things agents get wrong here

<!-- When an agent or the AI review makes the same mistake twice, add the rule here (one line each). -->
- <example: never bump dependency versions; the tech lead owns them>
