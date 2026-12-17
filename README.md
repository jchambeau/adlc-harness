# ADLC harness

Guardrails for squads that ship agentic solutions with Claude Code or opencode. **Skills help people pass each gate; the same Python checks run in Jenkins and Jira to enforce it.** Skipping a skill never skips a gate.

It addresses three problems:

1. **Poorly framed work.** No project starts without users, value and a validated mock-up. No ticket starts without testable acceptance criteria, a test plan and known data.
2. **Review overload.** Every ticket gets a short plan, committed before the code. Every PR gets an AI review against `REVIEW.md` and a deterministic risk class. Low-risk PRs with a clean review merge automatically and are sampled afterwards (Show); the rest wait for the right reviewer (Ask).
3. **Collisions.** Tickets declare the code they touch. Overlaps are flagged when a ticket is written, when a bug is triaged, while an agent edits a file, and when a PR is opened.

Design: see the framework spec (v0.1) in the project. v0.2 aligns the harness with Anthropic's *AI-Native SDLC Playbook* (September 2026): plan before code, AI review, separation of duties, protected tests, managed settings.

## Lifecycle

| Gate | When | Skill | Check |
| --- | --- | --- | --- |
| G0 Intake accepted | New initiative | `intake` | `adlc page check --gate g0` |
| Discovery | Before any build | `mockup`, `feedback-round` | SME sign-off on the page |
| G1 Project ready | Before tickets | `epic-breakdown` | `adlc page check --gate g1` |
| G2 Ticket ready | Before In Progress | `refine-ticket`, `triage-bug` (bugs), `data-dictionary`, `estimate-ticket` | `adlc dor`, `adlc overlap`, `adlc estimate` |
| Agent track | Low risk, no driver: as soon as G2 passes | `agent-build` | same gates |
| Grooming, sprint planning | Developer track | `estimate-ticket` | `adlc estimate`, `adlc estimate sprint` |
| Build | Before the first code commit | `plan-ticket` | `adlc plan check` |
| G3 PR merge | Every PR | `review-pr`, `classify-pr` | `adlc risk`, `adlc gate` |
| G4 Go-live | Before production | `go-live-check` | `adlc page check --gate g4` |
| Any time | | `risk-log`, `status-report` | |

### Risk classes (rubric v1)

| Class | Merge path | Triggered by (any one) |
| --- | --- | --- |
| High | Ask: tech lead + one other; lead data scientist for prompt, agent or eval changes | prompts, ADK agent / tool / model config, data contract changes, auth, secrets, migrations, infra, CI, harness files, files outside the ticket's declared areas, more than 400 counted lines |
| Medium | Ask: one approval (lead data scientist if evals are involved) | 101 to 400 counted lines, more than 8 files, source changed without tests, dependency changes, eval cases, capability eval drop |
| Low | Show: auto-merge when green and the AI review has no Important finding, sampled review after merge | everything else: small, tested, inside declared areas |

Counted lines exclude tests, generated files and plans. Prompt, agent or eval changes also need an eval report (regression evals at 98% or more). Thresholds and paths are configurable per repo.

Also raised to medium: an Important AI review finding; a bug fix that changes a test or eval case that existed before it. Medium and high PRs fail without a committed plan (`plans/KEY.md`); changed files the plan does not list are reported.

**Separation of duties.** An agent never approves. Approvals from agent accounts (`roles.agents`) and from the PR author don't count. A PR opened by an agent account needs one human approval even when it is low risk.

Auto-merge applies only to solutions that are not yet live: go-live (G4) is the human-approved change into production. Once a solution is live, set its repo to Ask for every PR unless compliance agrees otherwise.

### Tracks and time estimates

The risk class also decides who builds a ticket and how long it should take. A low-risk ticket with no driver (no evals, data, integration, migration or UI work) is atomic: a coding agent builds it as soon as its Definition of Ready passes, with no grooming (`agent-build`). Everything else goes to grooming, where the team confirms the need, estimates developer time and fits it into a sprint (`estimate-ticket`).

| Developer hours, review excluded | Low | Medium | High |
| --- | --- | --- | --- |
| P50 (plan + build) | 2 | 4 | 7 |
| Budget: over it, split the ticket | 3 | 6 | 10 |
| Review, counted apart | 0 (auto-merge) | 1.5 | 3 |

Drivers add fixed hours (evals +3, data +2, integration +2, migration +2, UI +1.5) and unfamiliar code multiplies the build phase by 1.5. A team gut estimate far from the model's range is challenged, not averaged. `adlc estimate calibrate` measures actual developer time per class from Jira (logged time, or In Progress to review), lists tickets over budget, measures how often agent tickets are handed back, and suggests new values. These defaults are starting points: calibrate them on the squad's own tickets before relying on them.

## Install

### `adlc` CLI (everyone, and Jenkins)

```sh
pipx install git+https://github.com/jchambeau/adlc-harness   # or: pip install .
adlc --help
```

Tokens come from the environment: `JIRA_TOKEN`, `BITBUCKET_TOKEN`, `CONFLUENCE_TOKEN` (Data Center personal access tokens).

### Claude Code

```sh
claude plugin marketplace add jchambeau/adlc-harness
claude plugin install adlc-harness@adlc-harness-marketplace
```

This installs the fifteen skills (as `/adlc-harness:<skill>`) and the hooks: a file-claim warning and a test guard before every edit, and a claims refresh at session start.

### opencode

```sh
git clone https://github.com/jchambeau/adlc-harness && cd adlc-harness && ./install.sh
```

This installs the CLI, copies the skills to `~/.config/opencode/skills/` and the claim and test-guard plugins to `~/.config/opencode/plugins/`. Skills use the same SKILL.md format in both tools.

### Managed settings (support teams)

Plugin hooks can be switched off by any user. For hooks and permissions that must hold, support deploys managed settings: `adlc template managed-settings.example` (Claude Code) and `adlc template opencode-managed.example` (opencode). They deny reads of secrets, block network tools and production deploys, sandbox shell commands, allow only approved MCP servers and plugins, and run the harness checks through `adlc hook claims` and `adlc hook tests`. Treat them as a starting point to tailor with security.

## Set up a product repo

```sh
adlc template adlc.example --to adlc.yaml          # Jira field ids, Bitbucket repo, roles
adlc template CONSTITUTION --to CONSTITUTION.md    # scope, domain, versions, standards, structure
adlc template AGENTS --to AGENTS.md
adlc template CLAUDE --to CLAUDE.md                # imports AGENTS.md
adlc template REVIEW --to REVIEW.md                # AI review policy (tech lead owns it)
mkdir -p plans                                     # plan-ticket commits plans/KEY-123.md here
mkdir -p data/dictionary && adlc template data-dictionary.example --to data/dictionary/example.yaml
```

Optional: `adlc template risk-map.example --to risk-map.yaml` to adapt high and medium paths to the repo's layout.

Keep `AGENTS.md` and `CONSTITUTION.md` short: long instruction files degrade agent output. Reusable guidance belongs in skills. When an agent or the AI review makes the same mistake twice, add a one-line rule to `AGENTS.md` under "Things agents get wrong here".

### Where each record lives

| Record | Source of truth | Linked from |
| --- | --- | --- |
| Project framing, definition of done, risks, hypotheses | Confluence project page | Jira Initiative |
| Ticket, Definition of Ready, code areas | Jira | Branch name, PR title, plan |
| How the ticket is built | `plans/KEY-123.md` in the product repo | Jira ticket (commit link) |
| Review findings and approvals | Bitbucket PR (Code Insights report) | Jira ticket (PR link) |
| Datapoints | `data/dictionary/` in the product repo | Ticket "Data points" field |
| Eval cases and results | `evals/` in the product repo, eval report on the PR | PR description |

## CLI

| Command | What it does |
| --- | --- |
| `adlc risk --ticket KEY [--eval-report f] [--review-report f]` | Classify the branch against `origin/main`, checking it against `plans/KEY.md`. `--format json\|insights`, `--out f` for the gate |
| `adlc gate --risk-json f --pr ID` | Do the PR's approvals match its class? `--publish-commit SHA` posts a Code Insights report (and the review findings as annotations with `--review-report`); `--merge-if-low` merges a passing low-risk PR |
| `adlc plan check [--ticket KEY]` | The ticket's plan has its four sections and lists the files that change |
| `adlc dor --ticket KEY` | Definition of Ready on a story, task or bug |
| `adlc estimate --ticket KEY [--drivers ...] [--team-hours H] [--write]` | Track (agent or developer), developer time P50/P85 against the class budget, challenge of the team's estimate; `--write` sets the Jira original estimate, drivers and executor |
| `adlc estimate sprint --jql JQL --dev-hours H --review-hours H` | Does the sprint fit developer and reviewer capacity? |
| `adlc estimate calibrate [--jql JQL]` | Estimate vs actual developer time per class, over-budget tickets, agent hand-back rate, suggested values |
| `adlc overlap --ticket KEY` | Other open tickets and PRs touching the same code (alerts, does not block) |
| `adlc claims refresh` / `check PATH` | Cache In Progress tickets' code areas; check a file against them |
| `adlc dict validate` / `diff` | Validate the data dictionary; show added, removed and contract-changed datapoints |
| `adlc page check --gate g0\|g1\|g4` | Check the project Confluence page (by `--page-id` or `--file`) |
| `adlc testguard check PATH` | May this file be edited on this branch? (bug fixes protect committed tests) |
| `adlc hook claims\|tests` | Run an editing check on a Claude Code hook event from stdin (for managed settings) |
| `adlc template [NAME]` | Print or copy templates |

Exit codes: 0 pass, 1 gate fails, 2 setup error.

## Editing-time claim warnings

When a ticket moves to In Progress, its declared code areas become claims. Before an agent edits a file claimed by someone else's ticket, the hook stops and explains who holds it. `ADLC_CLAIMS_MODE`:

- `ask` (default): Claude Code asks the user to confirm; opencode stops the first edit and lets a retry through.
- `warn`: a note to the agent only.
- `block`: refuse the edit.
- `off`.

## Protected tests on bug fixes

On `bugfix/`, `hotfix/` and `fix/` branches, the agent may write new tests but not edit tests or eval cases already committed. The flow: reproduce the bug as a test, see it fail, commit it, then fix the code. A test the agent could not rewrite is the proof the bug is gone. `ADLC_TEST_GUARD`: `block` (default), `ask`, `warn`, `off`. Edits through shell commands are not caught here; `adlc risk` catches them at PR time (medium, reviewer checks the test).

## Development skills (Superpowers subset)

Install a **pinned** mirror of [Superpowers](https://github.com/obra/superpowers) from your Bitbucket rather than the latest version. Use its test-driven development, systematic debugging, verification-before-completion and code-review skills by default (check the exact skill names in the version you pin). Its brainstorming and plan-writing skills stay available but must start from the Jira ticket's Definition of Ready and stay inside its declared code areas. Add this line to each repo's `AGENTS.md` when you enable it:

> Plans and brainstorming start from the Jira ticket and its Definition of Ready; they never replace it.

## Status

v0.3: v0.2 plus tracks and time estimates (agent track for low-risk tickets, developer time by risk class, sprint load, calibration from Jira). See [HANDOVER.md](HANDOVER.md) for decisions, what is tested, and next steps.

## Develop

```sh
pip install -e '.[dev]' && pytest
```
