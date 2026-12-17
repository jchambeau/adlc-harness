# ADLC harness: handover

Status as of 15 December 2026: **v0.2 built and tested in isolation; not yet connected to Jira, Bitbucket, Confluence or Jenkins.** v0.2 aligns v0.1 with Anthropic's *AI-Native SDLC Playbook* (September 2026); the gap review is the Claude doc "ADLC harness vs AI-native SDLC playbook: gap list" (batch 1 = items 1 to 4, 6, 7 and 11). This file lists what was decided, what exists, and what to do next in the work environment.

17 December 2026, v0.3: tracks and time estimates. Low-risk tickets with no driver go to an agent as soon as G2 passes (`agent-build`); the rest are groomed with a developer-time estimate by risk class (`estimate-ticket`, `adlc estimate`). Default numbers are uncalibrated starting points: run `adlc estimate calibrate` on the pilot squad's done tickets first.

Design reference: the framework spec v0.1 (Claude project doc "ADLC Harness: framework spec"). The rules below summarise it.

---

## 1. Why this exists

Squads ship agentic solutions (Python, Google ADK) with Claude Code or opencode. Three problems:

1. **Poorly framed work**: little end-user involvement, weak specs.
2. **Review overload**: many more PRs, often large and vibe-coded.
3. **Collisions**: several people changing the same code, especially bug fixes. Before coding agents, the backlog step (log, analyse, prioritise) made people coordinate without noticing; agents removed it.

Principle: **skills help, gates enforce.** Each gate check is a Python script the agent runs locally and Jenkins or Jira runs again.

## 2. Decisions taken

| Topic | Decision |
| --- | --- |
| Enforcement | Hard gates (Jira, Bitbucket, Jenkins), configured by support teams. Rolled out in warning mode first. |
| Lifecycle | G0 intake → discovery (throwaway mock-up + SME feedback) → G1 project ready → G2 ticket ready → G3 PR merge → G4 go-live |
| Default | Every project is assumed to go to production, not a POC. Shortcuts are logged as hypotheses and confirmed before G4. |
| Prior art | First intake step: compare with live projects (Jira, Bitbucket, Confluence links); reuse only after review. |
| As-is or target | G0 asks whether the project automates today's process or designs a new agent-native one. Possibly its own framework later. |
| Project artifacts | One Confluence page per project (fixed headings, parsed by the checks). |
| Data dictionary | YAML in each repo (`data/dictionary/`), validated in CI. Collibra sync later. |
| PR size | Low ≤ 100 counted lines; medium 101 to 400 or > 8 files; > 400 = high, split the ticket. Tests and generated files are not counted. Source: Google eng-practices "Small CLs". |
| Merge paths | Ship / Show / Ask: low = Show (auto-merge when green, sampled review within 3 working days: all in month 1, then 1 in 5); medium and high = Ask; nothing is Ship. |
| Banking compliance | Auto-merge only on solutions not yet live; go-live is the human-approved change. Live repos switch to Ask. **Compliance to confirm in writing.** |
| Roles | Tech lead owns code and pipelines. Data scientists work as FDEs (write prompts and evals, commit only eval-proven changes). **Lead data scientist = eval owner**: final say on AI quality, approves prompt, agent and eval PRs. |
| Prompt and agent changes | Always high until a squad has an eval suite; always need an eval report (regression ≥ 98%). |
| Overlaps | v1 alerts, does not block. Checked at ticket refinement, bug triage, while editing (file claims), and at PR time. |
| Development skills | Superpowers plugin: pinned mirror in Bitbucket; TDD, systematic debugging, verification, code review by default; brainstorming and plans must start from the Jira ticket. |
| Plan before code (v0.2) | Each ticket's plan is committed as `plans/KEY.md` before the code (`plan-ticket`). Required for medium and high PRs; `adlc risk` lists changed files the plan does not name. Plans live in the repo, linked from Jira. |
| AI review (v0.2) | `review-pr` runs `REVIEW.md` passes (bugs, security, compliance with plan and ticket). Findings never approve; an Important finding raises the class to at least medium. |
| Show conditions (v0.2) | Low-risk auto-merge also needs an AI review report with zero Important findings (or one human approval). Approvals from agent accounts and the author never count; a PR opened by an agent account needs a human approval. |
| Protected tests (v0.2) | On bug-fix branches, committed tests and eval cases can't be edited by the agent (hook in Claude Code, plugin in opencode); a bug PR that changes an existing test is medium. |
| Managed settings (v0.2) | Non-negotiable hooks and permissions go in managed settings deployed by support (templates for Claude Code and opencode). Plugin hooks stay for convenience. |
| Operating practices | Track stability (change failure rate, rework rate) next to speed; short agent instruction files; one `CONSTITUTION.md` per repo; one team owns the harness; human confirms each ticket's DoR; short-lived branches; least-privilege MCPs; no prod or personal data in agent context. |

## 3. What is in this repo

| Path | Content |
| --- | --- |
| `skills/` | 15 skills (SKILL.md, same format for Claude Code and opencode): intake, mockup, feedback-round, epic-breakdown, refine-ticket, estimate-ticket, agent-build, triage-bug, data-dictionary, plan-ticket, review-pr, classify-pr, risk-log, go-live-check, status-report |
| `harness/` | Python package and `adlc` CLI (stdlib + PyYAML): `risk`, `gate`, `plan check`, `dor`, `estimate` (ticket, sprint, calibrate), `overlap`, `claims`, `dict`, `page check`, `testguard`, `hook`, `template` |
| `harness/templates/` | Confluence project page, story and bug tickets, ticket plan, REVIEW.md, review report, data dictionary example, CONSTITUTION, AGENTS.md, CLAUDE.md, `adlc.yaml`, risk map, eval report, managed settings (Claude Code and opencode) |
| `hooks/` | Claude Code hooks: claim warning and test guard before Edit/Write, claims refresh at session start |
| `opencode/plugins/` | Same claim warning and test guard for opencode |
| `.claude-plugin/` | Claude Code plugin and marketplace manifests (passed `claude plugin validate`) |
| `install.sh` | CLI + opencode install |
| `tests/` | 57 pytest tests (all pass) |

See `README.md` for install and usage.

### Tested vs not tested

- **Tested** (unit and end-to-end on local git repos): risk classification and approval gate, plan parsing and plan check, AI review tally and Show conditions, agent-account rules, protected tests (risk rule, hook logic and the plugin hook script), Code Insights report body and annotations, Definition of Ready logic on Jira-shaped JSON, dictionary validation and diff, overlap and claims, project page parsing (Markdown and Confluence storage XHTML), Claude Code hook output.
- **Not tested against real systems**: everything in `harness/clients.py` (Jira, Bitbucket, Confluence REST calls, including the Code Insights annotations call), the JQL used for claims, the opencode plugins at runtime (syntax-checked only), the plugin install from a Bitbucket-hosted marketplace, the managed-settings templates (keys taken from the playbook's worked example and the opencode docs; check them against the versions you pin), the `review-pr` skill run headless.

### Not built yet

- Jenkins stage, Bitbucket merge-check configuration, Jira workflow rules (step 3 below).
- Evals for the harness itself (gap item 5): scenarios per skill, run on changes to skills, hooks and templates.
- Maintain stage (gap item 8): incidents back into tickets and eval cases; rollback and monitoring at G4.
- Production-gate hook, policy skills, metrics mapping (gap items 9, 10, 12).
- Automated KPI collection (the `status-report` skill compiles them by hand through MCPs).
- Collibra export of the dictionary.
- Agent-track pickup automation: a Jenkins job (or Jira automation webhook) that starts `agent-build` headless under the agent account when an agent-track ticket passes `adlc dor`. The skill, routing, estimate and calibration are in v0.3; the trigger needs support (Jira automation, Jenkins credentials for the agent account).

## 4. Next steps

### Step A: bring it into the work environment

1. Create a Bitbucket repo (e.g. `ADLC/adlc-harness`) and push this repo there; make it the source of truth.
2. Install the CLI from it: `pipx install git+https://<bitbucket>/scm/adlc/adlc-harness.git` (or an internal package index).
3. Claude Code: `claude plugin marketplace add https://<bitbucket>/scm/adlc/adlc-harness.git`, then `claude plugin install adlc-harness@adlc-harness-marketplace`. Check that Claude Code can clone from your Bitbucket (credentials helper). opencode: `./install.sh`.
4. Create Data Center personal access tokens for Jira, Bitbucket and Confluence; set `JIRA_TOKEN`, `BITBUCKET_TOKEN`, `CONFLUENCE_TOKEN`.
5. Mirror a pinned Superpowers version in Bitbucket and install only the agreed skills.

### Step B: configure one pilot repo

1. `adlc template adlc.example --to adlc.yaml`; fill in base URLs, Jira project, Bitbucket project and repo, roles (Bitbucket usernames of the tech lead and lead data scientist).
2. Get the Jira field ids (`GET /rest/api/2/field`) once support has created the fields in step C, and put them under `jira.fields`.
3. Add `CONSTITUTION.md`, `AGENTS.md`, `CLAUDE.md` from the templates; adapt `risk-map.yaml` to the repo layout (where prompts, agents, tools, evals live).
4. Smoke-test each client call: `adlc dor --ticket KEY`, `adlc overlap --ticket KEY`, `adlc claims refresh`, `adlc page check --gate g0 --page-id ID`, `adlc risk --ticket KEY`. Fix anything in `harness/clients.py` that your instances answer differently.

### Step C: request pack for support teams

**Jira**
- Custom fields on Story, Task and Bug: Acceptance criteria, Test plan, Data points, Code areas, Overlap check, Predicted risk class (select: Low, Medium, High), DoR confirmed by (user picker), Steps to reproduce, Expected behaviour, Estimate drivers (labels or multi-select: evals, data, integration, migration, ui), Executor (select: Agent, Developer).
- Time tracking enabled on the project (original estimate and logged time), and an "In Review" status between In Progress and Done so `adlc estimate calibrate` can measure developer time up to the PR.
- Workflow: "To Do → In Progress" requires the DoR fields (Story/Task) or the bug fields (Bug). Native field configuration plus transition screens may be enough; richer conditions need ScriptRunner, JSU or similar. Ask which is installed.
- Initiative level above Epics (Plans / Advanced Roadmaps) if not already set up; Initiative transitions require the Confluence page link and sponsor.

**Jenkins**
- Bitbucket Server Integration plugin (posts build status; needed for the "required builds" merge check).
- A shared pipeline stage `harness-gate` on every PR. Sketch (untested):

```groovy
stage('harness-gate') {
  steps {
    withCredentials([string(credentialsId: 'jira-pat', variable: 'JIRA_TOKEN'),
                     string(credentialsId: 'bitbucket-pat', variable: 'BITBUCKET_TOKEN')]) {
      sh '''
        pipx install --force git+https://<bitbucket>/scm/adlc/adlc-harness.git@v0.1.0
        TICKET=$(echo "$CHANGE_BRANCH $CHANGE_TITLE" | grep -oE '[A-Z][A-Z0-9]+-[0-9]+' | head -1)
        [ -n "$TICKET" ] || { echo "No Jira key in branch or PR title"; exit 1; }
        adlc dict validate
        # run tests, lint, types and the squad's evals here; evals write eval-report.json
        # AI review (read-only tools, runs as the agent service account, no production credentials)
        claude -p "Run the review-pr skill on this branch against origin/$CHANGE_TARGET for ticket $TICKET. Write review-report.json." \
          --allowedTools "Read,Grep,Glob,Bash(git diff *),Bash(git log *),Write(review-report.json)" || true
        adlc risk --base origin/$CHANGE_TARGET --ticket "$TICKET" --eval-report eval-report.json \
          --review-report review-report.json --out risk.json
        adlc overlap --ticket "$TICKET" || true
        adlc gate --risk-json risk.json --pr "$CHANGE_ID" --publish-commit "$GIT_COMMIT" \
          --review-report review-report.json --merge-if-low
      '''
    }
  }
}
```

- Re-run the gate when a PR is approved (Bitbucket webhook on reviewer status change), so medium and high PRs pass once the right people approve.
- A service account allowed to merge PRs through the REST API (for `--merge-if-low`).
- A separate agent service account for the AI review (listed under `roles.agents` in `adlc.yaml`), a model API key or cloud model access with a budget, and the Claude Code (or opencode) CLI on the agents. If the review step fails, the gate falls back to Ask for low-risk PRs.

**Claude Code and opencode managed settings** (desktop support / MDM)
- Deploy `adlc template managed-settings.example` (Claude Code) and `adlc template opencode-managed.example` (opencode) after tailoring them with security: hosts, approved MCP servers, marketplace URL, version floor. They need the `adlc` CLI installed on developer machines (hooks call `adlc hook claims` and `adlc hook tests`).

**Bitbucket Data Center 10.2** (per pilot repo or project)
- Merge checks: required build (Jenkins), Code Insights report `adlc-harness-gate` must pass, no "changes requested". Minimum approvals: 0 (the Code Insights report enforces approvals by risk class).
- Atlassian's 10.2 merge-checks page doesn't mention native auto-merge; v1 merges from Jenkins. Check whether your version has it.

**Compliance**
- Written confirmation that auto-merge (Show) is acceptable on solutions not yet live, with human approval at go-live (reference: EU DORA regulation, internal segregation-of-duties rules). v0.2 strengthens the case: Show also needs an AI review with zero Important findings, agents never count as approvers, and the playbook itself reserves human review for regulated and critical code while keeping humans at the production gate.

### Step D: pilot with one squad

1. Run every gate in **warning mode** first (Jira validators off or advisory, Bitbucket merge checks not required, `ADLC_CLAIMS_MODE=warn`).
2. Take one real initiative from intake to go-live with the skills.
3. Run the risk classifier in **shadow mode**: label every PR, auto-merge nothing. Reviewers record whether they agree.
4. Track: tickets blocked at G2 and why, share of PRs per class, escapes (low-risk PRs reverted or linked to an incident), review wait by class, overlap alerts, predicted vs computed class, change failure and rework rate, friction (time blocked per gate, overrides).
5. Tune `risk-map.yaml` and thresholds; turn auto-merge on when escapes stay at zero over an agreed number of PRs; switch gates to blocking one at a time.

## 5. Open questions

- [ ] Is a Jira workflow app (ScriptRunner, JSU or similar) installed, and is the Initiative level set up?
- [ ] Is the Bitbucket Server Integration plugin installed in Jenkins?
- [ ] Can a Jenkins service account merge PRs through the Bitbucket REST API?
- [ ] Does any squad already have an eval suite for its ADK agents?
- [ ] Is Collibra REST API access possible later?
- [ ] Does compliance accept auto-merge (Show) on solutions not yet live, with approval at go-live?
- [ ] Which team owns the harness (versions, changelog, review of change proposals)?
- [ ] Can we get an agent service account and model access in Jenkins for the AI review?
- [ ] Can support make the opencode harness plugins mandatory (policies can deny but not require a plugin)?
- [ ] Do managed settings for Claude Code and opencode fit the bank's desktop management (MDM / Group Policy)?
