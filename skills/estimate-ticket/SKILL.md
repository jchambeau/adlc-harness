---
name: estimate-ticket
description: Route a ready ticket to the agent track (low risk, built by a coding agent with no grooming) or the developer track, estimate developer time from its risk class at grooming, check a sprint fits developer and reviewer capacity, and recalibrate from done tickets. Use at ticket creation, grooming and sprint planning, when asked "how long will this take?", "does this fit in the sprint?", or to compare estimates with actuals.
---

# Route and estimate a ticket

Why: with coding agents, typing the code is no longer what takes the time. An atomic, low-risk ticket is small and easy to test, so it should be fast, and it can be built by an agent alone. Bigger tickets need a developer's judgement and a review. So the **risk class sets both who builds the ticket and how long it should take**. Gut estimates made before agents don't apply, and people's feeling of speed with AI is unreliable (in METR's 2025 trial, experienced developers were slower with AI while believing they were faster), so actual time is measured and the numbers recalibrated.

## Two tracks, decided at ticket creation

| Predicted class | Merge path | Track | Who builds it | Grooming |
| --- | --- | --- | --- | --- |
| Low, no driver, familiar code | Auto-merge (Show) | **Agent** | A coding agent (headless Claude Code or opencode), as soon as the Definition of Ready passes (`agent-build`) | None: the DoR is the go signal |
| Low with a driver, medium, high | Ask | **Developer** | A developer with their coding agent | Yes: confirm the need is understood, estimate, fit it in the sprint |

The gates don't change with the track: DoR, plan, tests, AI review and `adlc risk` decide the merge, whoever wrote the code. If the PR comes out above low, or the agent runs out of budget, the ticket goes back to the developer track (re-split or re-classified at the next grooming).

## Developer time by class (review excluded)

Defaults in `adlc estimate`, tuned per squad in `adlc.yaml` under `estimate:`.

| Human hours, In Progress to PR ready | Low | Medium | High |
| --- | --- | --- | --- |
| Plan: read the ticket, write and approve the plan | 0.5 | 1 | 2 |
| Build: steer the agent, check its output, tests green | 1.5 | 3 | 5 |
| **P50** (P85 = P50 x 1.5 / 1.8 / 2.2) | **2** | **4** | **7** |
| **Budget**: over it, the ticket is not atomic, split it | 3 | 6 | 10 |
| Review, counted apart (human hours) | 0 | 1.5 | 3 |

Plus a fixed add-on per **driver**: `evals` +3h (prompt, tool or agent change), `data` +2h (new datapoint or test data to prepare), `integration` +2h (external system, access), `migration` +2h, `ui` +1.5h (show it to a user). **Unfamiliar** code multiplies build by 1.5. A ticket must also finish inside the 10-day sprint, review wait included.

An agent-track ticket costs a developer only 0.25h (check the plan and the post-merge sample) plus the expected hand-back: 30% x its developer time by default, recalibrated from real hand-backs.

## At ticket creation (refine-ticket)

1. Make the ticket ready (`refine-ticket`), including the predicted risk class.
2. Name the drivers and whether the code is unfamiliar, then run `adlc estimate --ticket KEY --drivers data`. It prints the **track** first.
3. Agent track: write it (`--write` sets the executor field) and stop here. Once `adlc dor` passes and the DoR is confirmed by a human, the agent picks it up (`agent-build`).
4. Developer track: the ticket goes to grooming.

## At grooming (developer track only)

1. Confirm the need is understood: the user need, acceptance criteria and test plan make sense to the people who'll build it. If the discussion stays on "it depends", the ticket isn't ready.
2. **Ask for the team's gut estimate in hours before showing the model's number**, so the model doesn't anchor it.
3. Run `adlc estimate --ticket KEY --drivers ... --team-hours 6`.
4. Read the result:
   - **WARNING** about the risk class: the drivers contradict it (e.g. `evals` on a low ticket): fix the class, not the estimate.
   - **WARNING** over budget or over the sprint: split the ticket (`refine-ticket` step 7).
   - **CHALLENGE**: the team's number is far from the model's range. Don't average the two. Ask what the model misses: a driver nobody named, unfamiliar code, a hidden dependency. Add it and re-run. If nobody can say, the ticket is not understood yet. If the team is much lower, check they counted the plan, tests, evals and data, not only the coding.
5. `--write` sets the Jira original estimate (developer P50), the drivers and the executor. Use the P85 for commitments.

## Sprint planning

```
adlc estimate sprint --jql "sprint in openSprints()" --dev-hours 120 --review-hours 16
```

It sums developer time (developer tickets at P50, agent tickets at their check and expected hand-back) against developer capacity, and the review load of medium and high tickets against reviewer capacity (tech lead, lead data scientist). With agents, **review is usually the bottleneck**: when review load is over capacity, swap a medium or high ticket for low-risk ones or free reviewer time.

## Calibration (each sprint review)

```
adlc estimate calibrate                       # done tickets of the last 90 days
```

Per class: actual developer time (logged time if the squad logs work, else working time from the first "In Progress" to the first review status, at 5 focus hours per 9-hour day), share of tickets over budget, actual/estimate ratio, and the agent hand-back rate (agent tickets whose assignee at resolution is not in `roles.agents`). It lists over-budget tickets and suggests `dev_hours`, `spread` and `agent.fallback_rate` values. Look at the over-budget tickets before pasting: they are usually framing or splitting problems to fix, not numbers to average in.

Run it once before the first sprint, on tickets done with agents, so the squad starts from its own numbers.

## Rules

- Estimate developer hours, never story points: points can't be checked against actuals.
- Never set a developer-track estimate without the team: the model challenges the discussion, it doesn't replace it.
- Bugs are triaged with `triage-bug`, not groomed here.
