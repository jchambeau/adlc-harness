# Repo constitution: <project name>

The ground truth every agent and person starts from. Keep it under one page; the tech lead owns it.
Changes to this file are high risk.

## Scope

What this repo delivers, and what it does not.

## Domain context

Key business terms (link the data dictionary), users, and the process this solution supports.
As-is or target: <automates today's process | new agent-native process>.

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
