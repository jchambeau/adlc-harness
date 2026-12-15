# Repo constitution: <project name>

The ground truth every agent and person starts from. Keep it under one page; the tech lead owns it.
Changes to this file are high risk.

## Scope

What this repo delivers, and what it does not.

## Domain context

Key business terms (link the data dictionary), users, and the process this solution supports.
As-is or target: <automates today's process | new agent-native process>.

## Where each record lives

One source of truth per record; everything else links to it.

| Record | Source of truth | Linked from |
| --- | --- | --- |
| Project framing, definition of done, risks, hypotheses | Confluence project page | Jira Initiative, `CONSTITUTION.md` |
| Ticket, Definition of Ready, code areas | Jira | Branch name, PR title, plan |
| How the ticket is built (plan) | `plans/KEY-123.md` in this repo | Jira ticket (commit link) |
| Review findings and approvals | Bitbucket PR (Code Insights report) | Jira ticket (PR link) |
| Datapoints (definition, values, golden source) | `data/dictionary/` in this repo | Ticket "Data points" field |
| Eval cases and results | `evals/` in this repo, eval report on the PR | PR description |

## Environment tiers

- Development: the agent may run, deploy and reset freely.
- Test or staging: the agent prepares and deploys through the pipeline only.
- Production: the agent never deploys. A named release manager authorizes each release at G4.

## Tech versions

- Python <3.x>
- Google ADK <version>
- Model(s): <ids and where configured>

## Coding standards

- Small PRs: under 100 changed lines is low risk, never over 400.
- Every source change comes with a test; every prompt, tool or agent change comes with eval cases.
- No production or personal data in code, fixtures, mock-ups or agent context.

## Repo structure

```
src/<package>/agent.py     # ADK root agent (high risk)
src/<package>/prompts/     # prompts (high risk, lead data scientist reviews)
src/<package>/tools/       # agent tools (high risk)
evals/                     # eval cases and runner
data/dictionary/           # data dictionary (YAML, one file per domain)
tests/
```
