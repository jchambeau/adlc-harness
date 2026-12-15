---
name: refine-ticket
description: Write or refine a Jira story or task until it meets the Definition of Ready (gate G2), including the overlap check and predicted risk class. Use before any work starts on a ticket, when asked to write, split, refine or "get ready" a ticket. For bugs use triage-bug instead.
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
10. **Hypotheses**: any new shortcut goes to the project log (`risk-log`).
11. **Human confirmation**: ask the person you are working with to read the ticket and put their name in "DoR confirmed by". Never fill it yourself: this field exists to stop agents ticking boxes.

## Gate

Run `adlc dor --ticket KEY` and fix what it reports. Jira blocks the move to In Progress until the fields are filled.

When work starts: branch `feature/KEY-123-short-title`, then use `plan-ticket` to commit the plan before any code, and open a draft PR on the first commit.
