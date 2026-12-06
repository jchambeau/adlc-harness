---
name: intake
description: Start a new project or initiative (gate G0). Use when someone brings a new use case, asks to "start", "frame" or "kick off" a project, or creates an Initiative. Compares with live projects first, then interviews the requester and drafts the Jira Initiative and the project Confluence page.
---

# Intake (G0: intake accepted)

Goal: nothing gets built until the problem, the users and the value are clear, and we know what already exists. You produce a Jira Initiative and a project Confluence page from `adlc template confluence-project-page`. Unknowns are written down as gaps, never guessed.

## 1. Prior-art scan (always first)

Ask the requester for links to similar live projects (Jira, Bitbucket, Confluence). Also search yourself:
- Jira: Initiatives and Epics with similar keywords (Jira MCP).
- Confluence: project pages with similar titles or terms (Confluence MCP).
- Bitbucket: repos with similar names (Bitbucket MCP).

For each similar project, fill a row of the **Prior art** table: what can be reused (code, prompts, tools, data pipelines, dictionary entries, eval cases) and what differs. Past projects were built with uneven quality: mark every reuse candidate as "to review", never "reuse as is".

## 2. As-is or target

Ask explicitly: "Are we automating today's process as it is, or designing a new target process that assumes agents?" Record the answer and the reason in **As-is or target**. If the requester has not thought about it, say so plainly and note it as a gap. Do not decide for them.

## 3. Interview

Ask one question at a time, in this order, and stop when you have a usable answer:
1. Who suffers today, how often, and what do they do instead? (**Problem and users**)
2. What changes for the business if this works, and how would we measure it? (**Expected value**)
3. Who is the sponsor? Which SMEs can give feedback on a mock-up? (**Stakeholders**)
4. What data does it need, and where does it come from today? (**Data**, first draft)
5. Known constraints: deadlines, compliance, systems it must integrate with. (**Target production setup**, first draft)

Default assumption: this goes to production, it is not a POC. If the requester says "just a POC", record it as hypothesis H-xx with a date to revisit.

## 4. Write it down

- Create the project Confluence page from the template, keeping every heading (the gate checks read them). Put gaps as `TBD: <question> (owner)`.
- Create the Jira Initiative (or Epic if the Initiative level is not set up), linking the page.
- Add any shortcut or assumption to the **Hypotheses log** and any known risk or dependency to the **Risks and dependencies log** (use the `risk-log` skill).

## 5. Check the gate

Run `adlc page check --gate g0 --page-id <id>` (or `--file` on an export). Report what passes and what is missing. G0 is signed off by the product owner (accountable), with the proxy PO and a data consultant doing the work.

Next step once G0 passes: the `mockup` skill.
