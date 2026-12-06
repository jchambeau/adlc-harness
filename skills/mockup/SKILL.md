---
name: mockup
description: Build a quick throwaway mock-up so users and SMEs can react before any real build (discovery, after G0). Use when asked for a mock-up, prototype, demo or "something to show users". Never for production code.
---

# Mock-up (discovery)

Goal: let users see something within days, so framing gets fixed with them rather than guessed. The mock-up is **throwaway**: it never enters the product repo, and everything it fakes is logged so it gets replaced before go-live.

## Rules

- Build in a separate sandbox repo or folder named `<project>-mockup`, never in the product repo.
- Fake data only. Never production or personal data, even "just to make it realistic".
- Pick the cheapest form that answers the users' question:
  - **Clickable UI** (static HTML or a small Streamlit or Gradio app) when the question is "what will I see and do?".
  - **Stubbed ADK agent** (`adk web`, tools returning canned responses) when the question is "how will the agent behave?".
- Keep it under a day or two of work. If it grows, the scope is not clear: go back to the Confluence page.

## Steps

1. Read the project Confluence page: problem, users, expected value, as-is or target.
2. List the 3 to 5 user questions the mock-up must answer, and confirm them with the proxy PO.
3. Build it. Label the screen or the agent's first message: "Mock-up: fake data, not the real system".
4. For every shortcut (fake data source, stubbed integration, missing auth, hard-coded rule), add a row to the **Hypotheses log** with the prod reality to confirm. Use the `risk-log` skill.
5. Link the mock-up in **Mock-up and feedback** on the project page.

Next step: run feedback sessions with SMEs using the `feedback-round` skill.
