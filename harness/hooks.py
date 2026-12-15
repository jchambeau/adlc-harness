"""Claude Code PreToolUse hook logic, shared by the plugin's hook scripts and `adlc hook`.

Each function takes the hook event (JSON from stdin) and returns the JSON to print,
or None to let the action through. Stdlib only: no network call, no noticeable delay.

`adlc hook claims` and `adlc hook tests` let managed settings call the same checks
from PATH when plugin hooks are disabled (allowManagedHooksOnly).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

from . import overlap, testguard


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


def _file_and_root(event: dict[str, Any]) -> tuple[str | None, Path]:
    tool_input = event.get("tool_input", {}) or {}
    file_path = tool_input.get("file_path") or tool_input.get("notebook_path")
    root = find_root(Path(event.get("cwd") or os.getcwd()).resolve())
    return file_path, root


def _decide(mode: str, reason: str) -> dict[str, Any]:
    if mode == "warn":
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": reason}}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny" if mode == "block" else "ask",
                                   "permissionDecisionReason": reason}}


def claims(event: dict[str, Any]) -> dict[str, Any] | None:
    """Warn before editing a file another ticket in progress has claimed.

    ADLC_CLAIMS_MODE: ask (default: the user confirms), warn (note to the agent only), block, off.
    """
    mode = os.environ.get("ADLC_CLAIMS_MODE", "ask").lower()
    if mode == "off":
        return None
    file_path, root = _file_and_root(event)
    if not file_path:
        return None
    me = overlap.current_ticket(branch(root))
    hits = overlap.claimed_by_others(root, file_path, me)
    if not hits:
        return None
    who = "; ".join(f"{t} ({o or 'unassigned'}, area '{a}')" for t, o, a in hits)
    reason = (f"{file_path} is claimed by another ticket in progress: {who}. "
              "Two fixes on the same code cause messy merges: coordinate with the owner "
              "(merge the fixes or sequence them) before editing.")
    return _decide(mode, reason)


def tests(event: dict[str, Any]) -> dict[str, Any] | None:
    """Block edits to committed tests and eval cases on bug-fix branches."""
    mode = testguard.mode()
    if mode == "off":
        return None
    file_path, root = _file_and_root(event)
    if not file_path:
        return None
    reason = testguard.check(root, file_path, branch(root))
    return _decide(mode, reason) if reason else None


HOOKS = {"claims": claims, "tests": tests}
