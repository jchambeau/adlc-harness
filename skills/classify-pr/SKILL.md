---
name: classify-pr
description: Classify a branch or pull request as low, medium or high risk before asking for review, and write the PR description. Use before opening or marking a PR ready, when asked "can this auto-merge?", or when asked to explain a PR's risk class.
---

# Classify a PR (G3: merge)

Goal: the author sees the risk class before Jenkins does, and the PR description gives reviewers what they need. The class decides the merge path (Ship / Show / Ask):

| Class | Merge path |
| --- | --- |
| Low | **Show**: merges automatically when the build is green and the AI review has no Important finding; a sample is reviewed after merge |
| Medium | **Ask**: one approval (the lead data scientist if prompts or evals are involved) |
| High | **Ask**: tech lead plus one other; the lead data scientist for prompt, agent or eval changes |

## Steps

1. Make sure the branch name carries the Jira key and the plan is committed (`plans/KEY.md`; `plan-ticket` writes it). Medium and high PRs fail without it.
2. If prompts, tools, agent config or eval cases changed, run the squad's eval suite and save the report as JSON (see `adlc template eval-report.example`). Read the transcripts of failing cases before going further.
3. Run the `review-pr` skill. It writes `review-report.json`.
4. Run:
   ```
   adlc risk --ticket KEY --eval-report eval-report.json --review-report review-report.json
   ```
   (`--declared <glob>` instead of `--ticket` when Jira is not reachable.)
5. If the class is higher than you expected, look at the reasons. Common fixes:
   - Over 400 lines: split the work into several tickets and PRs.
   - Outside declared code areas: either revert those files or update the ticket's code areas and re-run the overlap check.
   - Source changed without tests: add the tests.
   - Important AI review findings: fix them and run `review-pr` again, or leave them for a human reviewer to accept.
   - Files not in the plan: update the plan in the same PR, or revert them.
6. Write the PR description:
   - What changed and why (link the ticket and the plan).
   - **How I tested it**: tests added, eval results, manual checks.
   - The `adlc risk` summary, pasted as is.
   - Anything the reviewer should look at first.

## Separation of duties

An agent never approves a PR, and approvals from agent accounts (`roles.agents` in `adlc.yaml`) don't count. A PR opened by an agent account needs one human approval even when it is low risk. Low risk merges by itself (Show) only with a clean AI review: zero Important findings.
