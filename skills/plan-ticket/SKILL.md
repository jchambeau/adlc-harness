---
name: plan-ticket
description: Write the implementation plan for a ready Jira ticket and commit it as plans/KEY.md before any code. Use when work starts on a story, task or bug, when asked to "plan", "start building" or "implement" a ticket, or when the build has drifted from its plan.
---

# Plan a ticket (before the first code commit)

Why: reviewers can't keep up with agent-written diffs. A short plan, approved before any code, is cheap to correct and gives the review something to check the diff against. `adlc risk` fails a medium or high PR without one and lists changed files the plan does not name. Template: `adlc template ticket-plan`.

## Steps

1. **Start in plan mode** (Claude Code: plan mode; opencode: the `plan` agent). Don't edit files until the plan is approved.
2. **Read the ticket**: acceptance criteria, test plan, data points, declared code areas, overlap check. If the ticket fails `adlc dor`, stop and use `refine-ticket` (or `triage-bug` for a bug).
3. **Read the code** inside the declared code areas, and `CONSTITUTION.md`.
4. **Draft the plan** with the four sections of the template:
   - *Files that change*: one path or glob per bullet, inside the declared code areas. Tests included.
   - *Order of work*: numbered steps. For a bug, step 1 is always "write the failing test and commit it".
   - *Risks*: what this could break, the riskiest step, options you considered and dropped.
   - *Proof*: each acceptance criterion and the test or eval case that proves it.
5. **Interrogate it with the developer**: what could this break, which step is riskiest, what did you choose not to do? Iterate until someone who never saw the conversation could build it from the plan alone.
6. **Approval**: the developer approves; for a ticket predicted high risk, the tech lead does. Write their name and the date in the plan. Never approve it yourself.
7. **Commit** the plan as `plans/KEY-123.md` on the ticket's branch, before the first code commit. Add the commit link to the Jira ticket.
8. **Check** it: `adlc plan check --ticket KEY-123`.

## While building

- If you need a file the plan doesn't list, or a different order, update the plan in the same commit as the code. Say why in one line.
- If the change no longer fits one small PR (over 400 counted lines), stop and split the ticket.
