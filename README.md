# ADLC harness

Guardrails for squads that ship agentic solutions with Claude Code or opencode. **Skills help people pass each gate; the same Python checks run in Jenkins and Jira to enforce it.** Skipping a skill never skips a gate.

It addresses three problems:

1. **Poorly framed work.** No project starts without users, value and a validated mock-up. No ticket starts without testable acceptance criteria, a test plan and known data.
2. **Review overload.** Every PR gets a deterministic risk class. Low-risk PRs merge automatically and are sampled afterwards (Show); the rest wait for the right reviewer (Ask).
3. **Collisions.** Tickets declare the code they touch. Overlaps are flagged when a ticket is written, when a bug is triaged, while an agent edits a file, and when a PR is opened.

Design: see the framework spec (v0.1) in the project.

## Lifecycle

| Gate | When | Skill | Check |
| --- | --- | --- | --- |
| G0 Intake accepted | New initiative | `intake` | `adlc page check --gate g0` |
| Discovery | Before any build | `mockup`, `feedback-round` | SME sign-off on the page |
| G1 Project ready | Before tickets | `epic-breakdown` | `adlc page check --gate g1` |
| G2 Ticket ready | Before In Progress | `refine-ticket`, `triage-bug` (bugs), `data-dictionary` | `adlc dor`, `adlc overlap` |
| G3 PR merge | Every PR | `classify-pr` | `adlc risk`, `adlc gate` |
| G4 Go-live | Before production | `go-live-check` | `adlc page check --gate g4` |
| Any time | | `risk-log`, `status-report` | |

### Risk classes (rubric v1)

| Class | Merge path | Triggered by (any one) |
| --- | --- | --- |
| High | Ask: tech lead + one other; lead data scientist for prompt, agent or eval changes | prompts, ADK agent / tool / model config, data contract changes, auth, secrets, migrations, infra, CI, harness files, files outside the ticket's declared areas, more than 400 counted lines |
| Medium | Ask: one approval (lead data scientist if evals are involved) | 101 to 400 counted lines, more than 8 files, source changed without tests, dependency changes, eval cases, capability eval drop |
| Low | Show: auto-merge when green, sampled review after merge | everything else: small, tested, inside declared areas |

Counted lines exclude tests and generated files. Prompt, agent or eval changes also need an eval report (regression evals at 98% or more). Thresholds and paths are configurable per repo.

Auto-merge applies only to solutions that are not yet live: go-live (G4) is the human-approved change into production. Once a solution is live, set its repo to Ask for every PR unless compliance agrees otherwise.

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

This installs the eleven skills (as `/adlc-harness:<skill>`) and the hooks: a file-claim warning before every edit and a claims refresh at session start.

### opencode

```sh
git clone https://github.com/jchambeau/adlc-harness && cd adlc-harness && ./install.sh
```

This installs the CLI, copies the skills to `~/.config/opencode/skills/` and the claim plugin to `~/.config/opencode/plugins/`. Skills use the same SKILL.md format in both tools.

## Set up a product repo

```sh
adlc template adlc.example --to adlc.yaml          # Jira field ids, Bitbucket repo, roles
adlc template CONSTITUTION --to CONSTITUTION.md    # scope, domain, versions, standards, structure
adlc template AGENTS --to AGENTS.md
adlc template CLAUDE --to CLAUDE.md                # imports AGENTS.md
mkdir -p data/dictionary && adlc template data-dictionary.example --to data/dictionary/example.yaml
```

Optional: `adlc template risk-map.example --to risk-map.yaml` to adapt high and medium paths to the repo's layout.

Keep `AGENTS.md` and `CONSTITUTION.md` short: long instruction files degrade agent output. Reusable guidance belongs in skills.

## CLI

| Command | What it does |
| --- | --- |
| `adlc risk --ticket KEY [--eval-report f]` | Classify the branch against `origin/main`. `--format json\|insights`, `--out f` for the gate |
| `adlc gate --risk-json f --pr ID` | Do the PR's approvals match its class? `--publish-commit SHA` posts a Code Insights report; `--merge-if-low` merges a passing low-risk PR |
| `adlc dor --ticket KEY` | Definition of Ready on a story, task or bug |
| `adlc overlap --ticket KEY` | Other open tickets and PRs touching the same code (alerts, does not block) |
| `adlc claims refresh` / `check PATH` | Cache In Progress tickets' code areas; check a file against them |
| `adlc dict validate` / `diff` | Validate the data dictionary; show added, removed and contract-changed datapoints |
| `adlc page check --gate g0\|g1\|g4` | Check the project Confluence page (by `--page-id` or `--file`) |
| `adlc template [NAME]` | Print or copy templates |

Exit codes: 0 pass, 1 gate fails, 2 setup error.

## Editing-time claim warnings

When a ticket moves to In Progress, its declared code areas become claims. Before an agent edits a file claimed by someone else's ticket, the hook stops and explains who holds it. `ADLC_CLAIMS_MODE`:

- `ask` (default): Claude Code asks the user to confirm; opencode stops the first edit and lets a retry through.
- `warn`: a note to the agent only.
- `block`: refuse the edit.
- `off`.

## Development skills (Superpowers subset)

Install a **pinned** mirror of [Superpowers](https://github.com/obra/superpowers) from your Bitbucket rather than the latest version. Use its test-driven development, systematic debugging, verification-before-completion and code-review skills by default (check the exact skill names in the version you pin). Its brainstorming and plan-writing skills stay available but must start from the Jira ticket's Definition of Ready and stay inside its declared code areas. Add this line to each repo's `AGENTS.md` when you enable it:

> Plans and brainstorming start from the Jira ticket and its Definition of Ready; they never replace it.

## Status

v0.1, built from the framework spec. Next: the Jenkins `harness-gate` stage, Bitbucket merge checks, Jira workflow validators, and the request pack for support teams.

## Develop

```sh
pip install -e '.[dev]' && pytest
```
