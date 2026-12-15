---
name: review-pr
description: Run the AI review on a branch or pull request against the repo's REVIEW.md (bugs, security, compliance with the plan and ticket) and write review-report.json. Use before asking for human review, before marking a PR ready, when Jenkins runs the review headless, or when asked to "review this PR".
---

# AI review (G3, before human review)

Why: every PR gets the same review passes in minutes, so human reviewers can judge intent and risk instead of reading every line. Findings never approve anything. Important findings raise the PR's risk class, so a low-risk PR with one does not auto-merge. You are not the author's reviewer of record: an agent never approves a PR.

## Steps

1. **Collect the inputs**: `REVIEW.md` at the repo root (if missing: `adlc template REVIEW`), the diff (`git diff origin/<target>...HEAD`), the plan (`plans/<KEY>.md`), the Jira ticket (acceptance criteria, data points, declared code areas), `CONSTITUTION.md`, `AGENTS.md`.
2. **Read the whole diff** before writing any finding. Read surrounding code where a change depends on it.
3. **Run each pass in `REVIEW.md`** (bugs, security, compliance) separately. For compliance, compare the diff with the plan: files it doesn't list, steps it skipped, acceptance criteria without a proving test.
4. **Grade each finding**: Important or nit, as `REVIEW.md` defines them. Keep at most five nits; count the rest.
5. **Check each Important finding** once more against the code. Drop it if you can't point to the line and say what breaks.
6. **Write `review-report.json`** (shape: `adlc template review-report.example`): `important` and `nit` counts, and `findings` with pass, severity, path, line, text. Do not commit it.
7. **Report**: post the summary in the PR (or print it when run in Jenkins). If a kind of finding has appeared before, propose a one-line rule for `AGENTS.md` under "Things agents get wrong here".

## Fixing findings on your own PR

When you are the author's agent: fix Important findings, rerun the tests, then run this review again from step 1 with a fresh context. Don't edit `REVIEW.md` to make a finding go away; that file is high risk and the tech lead owns it.

## Headless (Jenkins)

The pipeline runs this skill non-interactively (`claude -p` or `opencode run`) with read-only tools, writes `review-report.json`, and passes it to `adlc risk --review-report` and `adlc gate --review-report` (findings become Code Insights annotations).
