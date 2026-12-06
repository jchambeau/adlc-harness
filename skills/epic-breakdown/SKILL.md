---
name: epic-breakdown
description: Split a validated initiative into epics and write the definition of done (gate G1, project ready). Use once the mock-up has SME sign-off, or when asked to plan epics, milestones, deliverables, success metrics or gates for a project.
---

# Epic breakdown and definition of done (G1: project ready)

Goal: the project has an agreed set of epics, a measurable definition of done, and everything G1 needs before tickets are written.

## Steps

1. Read the project Confluence page and confirm the mock-up has an SME sign-off. If not, stop and say so.
2. Propose epics: each one a user-visible slice that can be demoed on its own, sized for weeks, not months. Prefer slices that reuse what the **Prior art** table marked as reusable.
3. Write the **Definition of done**:
   - Deliverables (what is handed over: agent, API, dashboard, runbook).
   - Success metrics table: metric, baseline, target, how measured. Every metric needs all four. A metric with no baseline gets a hypothesis H-xx to measure it.
   - Gates table with the criteria for G0, G1, G4.
4. Check **Data**: every datapoint the epics need is listed with its source and golden source. Missing ones go to the `data-dictionary` skill.
5. Check **Target production setup**: environments, integrations, security and compliance constraints known. Gaps go to the risk log.
6. Review the risk and hypotheses logs with the tech lead (use `risk-log`).
7. Create the epics in Jira under the Initiative and list them in the **Epics** table.

## Gate

Run `adlc page check --gate g1 --page-id <id>`. Report what is missing. G1 is signed off by the product owner; the proxy PO and the tech lead do the work, the sponsor is consulted on the definition of done.

Next step: write tickets with the `refine-ticket` skill.
