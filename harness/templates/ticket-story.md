# Story or task: Definition of Ready (G2)

A ticket moves to In Progress only when every field is filled in. `adlc dor` checks it; Jira enforces it.

**Summary:** <verb + outcome, one line>

**Description (user need):**
As a <user>, I want <capability>, so that <benefit>.

**Epic link:** <EPIC-KEY>

**Acceptance criteria** (each one testable):
- Given <context>, when <action>, then <observable result>.

**Test plan:**
- Unit: <what>
- Integration: <what>
- Agent evals (if prompts, tools or agent config change): <eval cases added or updated>
- Test data: <where it lives>

**Data points:** <dictionary names used, or "none">. New or changed datapoints are part of this ticket.

**Code areas** (one glob per line, used for overlap checks, file claims and the PR scope check):
```
src/<package>/<module>/**
tests/<module>/**
```

**Overlap check:** <result of `adlc overlap`, linked tickets, who acknowledged>

**Size:** one PR. Expected under 100 changed lines for low risk, never over 400 (split instead).

**Predicted risk class:** low | medium | high

**Drivers:** <evals, data, integration, migration, ui, unfamiliar code, or none>

**Track** (from `adlc estimate`): agent | developer
- Agent: low risk, no driver. A coding agent builds it as soon as this DoR passes; no grooming, no estimate needed.
- Developer: groomed. Developer time (Jira original estimate): <P50>h, up to <P85>h, within the <budget>h budget for its class. Team gut estimate: <h>; challenge resolved: <what was added, or why the team differs>.

**Hypotheses:** <new shortcuts, added to the project log as H-xx>

**DoR confirmed by:** <the human who read the above, not the agent that wrote it>
