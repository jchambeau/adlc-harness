#!/usr/bin/env python3
"""Claude Code PreToolUse hook: warn before editing a file another ticket has claimed.

Reads the local claims cache (.adlc/claims.json, written by `adlc claims refresh`),
so it makes no network call and adds no noticeable delay.

ADLC_CLAIMS_MODE: ask (default: the user confirms), warn (note to the agent only), block, off.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # plugin root, for `harness`

from harness import overlap  # noqa: E402  (stdlib only)


def find_root(start: Path) -> Path:
    for p in (start, *start.parents):
        if (p / "adlc.yaml").exists() or (p / ".adlc").exists():
            return p
    for p in (start, *start.parents):
        if (p / ".git").exists():
            return p
    return start


def branch(root: Path) -> str:
    try:
        return subprocess.run(["git", "-C", str(root), "symbolic-ref", "--short", "-q", "HEAD"],
                              capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def main() -> int:
    mode = os.environ.get("ADLC_CLAIMS_MODE", "ask").lower()
    if mode == "off":
        return 0
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool_input = event.get("tool_input", {}) or {}
    file_path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not file_path:
        return 0

    root = find_root(Path(event.get("cwd") or os.getcwd()).resolve())
    me = overlap.current_ticket(branch(root))
    hits = overlap.claimed_by_others(root, file_path, me)
    if not hits:
        return 0

    who = "; ".join(f"{t} ({o or 'unassigned'}, area '{a}')" for t, o, a in hits)
    reason = (f"{file_path} is claimed by another ticket in progress: {who}. "
              "Two fixes on the same code cause messy merges: coordinate with the owner "
              "(merge the fixes or sequence them) before editing.")
    if mode == "warn":
        out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": reason}}
    else:
        out = {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                      "permissionDecision": "deny" if mode == "block" else "ask",
                                      "permissionDecisionReason": reason}}
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
