---
name: risk-log
description: Add or update risks, dependencies, bottlenecks and hypotheses (temporary assumptions such as a test file standing in for the real prod source) on the project Confluence page. Use whenever a shortcut is taken, a dependency or blocker appears, or someone asks what is still open before go-live.
---

# Risk and hypotheses log

Goal: nothing that could stop go-live lives only in someone's head. Two tables on the project Confluence page hold it, and G4 fails while any row is still Open.

## Risks and dependencies log

Columns: ID (R-xx), Type (risk, dependency, bottleneck), Description, Impact, Owner, Mitigation, Status (Open, Mitigated, Accepted, Closed).
- **Accepted** means the sponsor has explicitly accepted the risk. Record who and when in the Mitigation cell. Never mark a risk Accepted on the sponsor's behalf.

## Hypotheses log

Columns: ID (H-xx), Assumption made to move forward, Prod reality to confirm, Owner, Confirm by, Status (Open, Confirmed, Replaced, Closed).
- Typical hypotheses: test data on S3 instead of the prod feed, a stubbed API, a manual step to automate later, a "POC only" claim, a metric baseline not yet measured.
- When a datapoint depends on a hypothesis, set `status: hypothesis` and `hypothesis_id` in the data dictionary.

## Steps

1. Read both tables on the project page (Confluence MCP).
2. Check whether the item already exists. Update it rather than adding a duplicate.
3. Add or update the row with the next free ID. Ask for the owner and the confirm-by date if you do not know them.
4. Tell the person what you added, and who should be told (the owner at least).
5. When asked "what's still open?", list Open rows of both tables, oldest first, with owners and dates.
