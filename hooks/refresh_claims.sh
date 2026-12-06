#!/bin/sh
# Refresh the local claims cache in the background when the harness CLI and a
# Jira token are available. Never blocks or fails the session.
if command -v adlc >/dev/null 2>&1 && [ -n "$JIRA_TOKEN" ] && [ -f adlc.yaml ]; then
  (adlc claims refresh >/dev/null 2>&1 &)
fi
exit 0
