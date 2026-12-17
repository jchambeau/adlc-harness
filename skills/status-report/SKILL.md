---
name: status-report
description: Produce a project status report (squad view or management view) from the project Confluence page, Jira and Bitbucket. Use when asked for a status, a weekly update, steering KPIs or a report for management.
---

# Status report

Goal: nobody re-types progress. Everything comes from the project page, Jira and Bitbucket.

## Management view

1. **Project KPIs**: from the Definition of done metrics table: each metric's baseline, target and latest value.
2. **Gates**: G0, G1, G4 status, and the next one with its date if known.
3. **Top three risks** (Open, by impact) and **open hypotheses** with their confirm-by dates.
4. **Epics**: done / in progress / not started (Jira).

Keep it to one screen. No delivery-health detail.

## Squad view

The management view, plus delivery health:

| KPI | Source |
| --- | --- |
| Tickets blocked at G2, by missing field | Jira |
| Share of PRs by risk class (low / medium / high) | `adlc risk` results in Jenkins |
| Auto-merge escapes (low-risk PRs later reverted or linked to an incident) | Bitbucket, Jira |
| Median review wait by risk class | Bitbucket |
| Overlap alerts raised and acknowledged | Jira, Jenkins |
| Predicted vs computed risk class mismatches | Jira, Jenkins |
| Developer time by risk class (median, share over budget, actual/estimate) | `adlc estimate calibrate` |
| Agent-track tickets and hand-back rate | `adlc estimate calibrate` |
| Review load vs reviewer capacity per sprint | `adlc estimate sprint` |
| Change failure rate and rework rate | Jenkins, Jira |
| Open hypotheses and risks by age | Confluence |

## Rules

- State the as-of date and the sources.
- When a number cannot be computed (missing data or access), say so; never estimate it silently.
- Write the report as a Confluence child page of the project page, or paste it where asked.
