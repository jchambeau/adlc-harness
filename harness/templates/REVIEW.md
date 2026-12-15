# Review instructions

The AI review (`review-pr` skill) runs these passes on every PR and writes `review-report.json`.
Findings never approve or block on their own: Important findings raise the PR's risk class,
so a low-risk PR with one no longer merges by itself. Humans approve through Bitbucket.
The tech lead owns this file; changes to it are high risk.

## Inputs

- The diff against the target branch.
- The ticket's plan: `plans/<TICKET>.md`.
- The Jira ticket: acceptance criteria, test plan, data points, declared code areas.
- `CONSTITUTION.md`, `AGENTS.md`, and the data dictionary for any datapoint the diff touches.

## Passes

Run three passes and tag each finding with its pass:

- **bugs**: logic errors, broken edge cases, subtle regressions, error handling that hides failures.
- **security**: injection, authentication or permission gaps, secrets, personal or production data in code, logs, fixtures, prompts or error messages.
- **compliance**: the diff does what the plan and acceptance criteria say, no more; it stays inside the declared code areas; datapoints match the dictionary; tests prove each acceptance criterion; prompt or agent changes come with eval cases.

## What Important means here

Important = would break behaviour, leak data, breach a policy, or ship something the ticket did not ask for.
Everything else (style, naming, small refactors) is a nit.

## Cap the nits

Report at most five nits per review; give the rest as a count.

## Do not report

- Generated files and lock files.
- Anything CI already enforces (formatting, lint, types).
- Files under `plans/` (they are the reference, not the change).

## When a finding repeats

If the same kind of finding appears in a second PR, propose the rule for `AGENTS.md` ("Things agents get wrong") in the review summary.
