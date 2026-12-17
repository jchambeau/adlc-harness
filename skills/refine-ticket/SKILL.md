---
name: refine-ticket
description: Write or refine a Jira story or task until it meets the Definition of Ready (gate G2), including the overlap check, predicted risk class, track (agent or developer) and time estimate. Use before any work starts on a ticket, when asked to write, split, refine or "get ready" a ticket. For bugs use triage-bug instead.
---

# Refine a ticket (G2: ticket ready)

Goal: a ticket that one person can finish in one small PR, with testable acceptance criteria, a test plan, known data, declared code areas, and no unnoticed collision with other work. Template: `adlc template ticket-story`.

## Steps

1. **Read context**: the epic, the project Confluence page (definition of done, data, hypotheses), and the repo's `CONSTITUTION.md`.
2. **User need**: "As a ..., I want ..., so that ...". If you cannot write it, the ticket is not understood: ask.
3. **Acceptance criteria**: Given / When / Then, each one testable by a test or an eval case.
4. **Test plan**: unit, integration, and eval cases if prompts, tools or agent config change. Say where test data lives.
5. **Data points**: list every datapoint by its dictionary name. If one is missing or changes, include the dictionary change in this ticket (use `data-dictionary`).
6. **Code areas**: look at the code and list the paths or globs this ticket will touch, as narrowly as you can (`src/app/scoring/**`, not `src/**`). The PR will be high risk if it strays outside them.
7. **Size**: aim for under 100 changed lines (low risk), never over 400. If bigger, split into several tickets and say how.
8. **Overlap check**: run `adlc overlap --areas <globs>` (or `--ticket KEY` once saved). For each match, name the other ticket or PR and its owner, and propose: merge the tickets, sequence them with a "blocks" link, or confirm no conflict. Write the result in the Overlap check field.
9. **Predicted risk class**: apply the rubric. High if it touches prompts, agent or tool definitions, model config, data contracts, auth, infra, CI or harness files. Medium for business logic or more than 100 lines. Low otherwise.
10. **Track and estimate** (`estimate-ticket`): name the drivers (evals, data, integration, migration, ui) and whether the code is unfamiliar, then run `adlc estimate --ticket KEY --drivers ...` and tell the person which track the ticket is on:
    - **Agent track** (low risk, no driver, familiar code): a coding agent builds it as soon as the DoR passes, with no grooming (`agent-build`). Write it with `--write`.
    - **Developer track** (everything else): it goes to grooming to confirm the need, estimate the time with the team and fit it into a sprint. Over budget for its class or longer than a sprint: split it.
11. **Hypotheses**: any new shortcut goes to the project log (`risk-log`).
12. **Human confirmation**: ask the person you are working with to read the ticket and put their name in "DoR confirmed by". Never fill it yourself: this field exists to stop agents ticking boxes.

## Gate

Run `adlc dor --ticket KEY` and fix what it reports. Jira blocks the move to In Progress until the fields are filled, including the original estimate on developer-track tickets (agent-track tickets need none: they skip grooming).

When work starts on a developer-track ticket: branch `feature/KEY-123-short-title`, then use `plan-ticket` to commit the plan before any code, and open a draft PR on the first commit.

Agent-track tickets start by themselves once `adlc dor` says READY: see `agent-build`.
