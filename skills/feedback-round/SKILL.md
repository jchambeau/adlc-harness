---
name: feedback-round
description: Turn user or SME feedback on a mock-up into changes to the framing and the mock-up, and record sign-off. Use after a demo, review session or user test during discovery, or when someone pastes feedback notes.
---

# Feedback round (discovery loop)

Goal: each round of feedback visibly changes the framing or the mock-up, until an SME signs off. The sign-off is required for G1.

## Steps

1. Collect the feedback as given (notes, transcript, email). Ask who gave it and when.
2. Sort each point into one of:
   - **Framing change**: problem, users, value or scope is different from what the page says.
   - **Mock-up change**: the behaviour or screen should be different.
   - **New data need**: a datapoint or source not yet listed.
   - **Risk, dependency or hypothesis**: send to the `risk-log` skill.
   - **Out of scope**: write it down with the reason, so it is not lost.
3. Show the sorted list to the proxy PO before changing anything.
4. Update the project Confluence page: add a row to the **Mock-up and feedback** table (round, date, who, feedback, change made) and edit the affected sections.
5. Update the mock-up (with the `mockup` skill rules: sandbox only, fake data).
6. When an SME says the mock-up shows what they need, record **SME sign-off: <name>, <date>** in the section, in their words if possible. Do not record sign-off on someone's behalf.

Next step after sign-off: the `epic-breakdown` skill.
