---
name: classify-pr
description: Classify a branch or pull request as low, medium or high risk before asking for review, and write the PR description. Use before opening or marking a PR ready, when asked "can this auto-merge?", or when asked to explain a PR's risk class.
---

# Classify a PR (G3: merge)

Goal: the author sees the risk class before Jenkins does, and the PR description gives reviewers what they need. The class decides the merge path (Ship / Show / Ask):

| Class | Merge path |
| --- | --- |
| Low | **Show**: merges automatically when the build is green; a sample is reviewed after merge |
| Medium | **Ask**: one approval (the lead data scientist if prompts or evals are involved) |
| High | **Ask**: tech lead plus one other; the lead data scientist for prompt, agent or eval changes |

## Steps

1. Make sure the branch name carries the Jira key.
2. If prompts, tools, agent config or eval cases changed, run the squad's eval suite and save the report as JSON (see `adlc template eval-report.example`). Read the transcripts of failing cases before going further.
3. Run:
   ```
   adlc risk --ticket KEY --eval-report eval-report.json
   ```
   (`--declared <glob>` instead of `--ticket` when Jira is not reachable.)
4. If the class is higher than you expected, look at the reasons. Common fixes:
   - Over 400 lines: split the work into several tickets and PRs.
   - Outside declared code areas: either revert those files or update the ticket's code areas and re-run the overlap check.
   - Source changed without tests: add the tests.
5. Write the PR description:
   - What changed and why (link the ticket).
   - **How I tested it**: tests added, eval results, manual checks.
   - The `adlc risk` summary, pasted as is.
   - Anything the reviewer should look at first.
6. An LLM review may raise the class if it spots something the rules missed; it never lowers it.
