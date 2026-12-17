---
name: agent-build
description: Build an agent-track ticket (low risk, no driver) end to end without a developer, from plan to PR, inside a time budget, and hand it back to a developer when it doesn't fit. Use when running headless on a ready agent-track ticket, or when asked to "let the agent do it" for a low-risk ticket.
---

# Build an agent-track ticket (no developer)

Agent-track tickets are atomic, low risk, with no driver: an agent builds them as soon as the Definition of Ready passes. They go through every gate a developer's PR goes through; only who writes the code changes.

Run it headless (Claude Code `claude -p`, or `opencode run`) under an agent account listed in `roles.agents`, with the managed settings (`adlc template managed-settings.example`). Budget: `estimate.agent.budget_minutes` in `adlc.yaml` (60 by default).

## Steps

1. **Check it is yours**: `adlc dor --ticket KEY` says READY on the agent track. If not, stop and hand back.
2. **Claim**: assign the ticket to the agent account, move it to In Progress, branch `feature/KEY-123-short-title`.
3. **Plan** (`plan-ticket`): commit `plans/KEY-123.md`. Approval is the human who confirmed the DoR; an agent never approves its own plan, so if the plan strays from the ticket's code areas, hand back.
4. **Build test-first** inside the declared code areas only. Run the tests.
5. **Review and classify**: `review-pr`, then `adlc risk --ticket KEY`. Open the PR with the `classify-pr` description.
6. **Merge path**: a low, green PR with a clean AI review merges through the usual gate (Show); one human approval is still needed for PRs opened by an agent account (`classify-pr`).

## Hand back to a developer when

- the budget runs out, or tests still fail after two attempts at a fix;
- `adlc risk` computes medium or high, or the plan needs files outside the code areas;
- the ticket turns out to be ambiguous (a question only a person can answer).

To hand back: push the branch as is, comment on the ticket what was done and why it stopped, unassign the agent account, set the executor to Developer, and move the ticket back to To Do for the next grooming (re-split or re-classify). Never widen the code areas or lower the bar to finish.

Hand-backs feed the calibration: `adlc estimate calibrate` measures the hand-back rate and adjusts the sprint reserve.
