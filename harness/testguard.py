"""Protect the check: during a bug fix, the agent may not edit tests that are already committed.

Playbook rule (Stage 4, Test): write the failing test first and commit it, then make it
pass without touching it. A test that existed before the fix, and that the agent could
not rewrite, is the proof the bug is gone.

Stdlib only: called from the Claude Code hook and from the opencode plugin (via the CLI).
ADLC_TEST_GUARD: block (default), ask, warn, off.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from . import globs

DEFAULT_TEST_GLOBS = ["tests/**", "**/test_*.py", "**/*_test.py", "**/conftest.py"]
DEFAULT_EVAL_GLOBS = ["evals/**", "**/evals/**"]
BUGFIX_PREFIXES = ("bugfix/", "hotfix/", "fix/")


def is_bugfix_branch(branch: str) -> bool:
    return (branch or "").startswith(BUGFIX_PREFIXES)


def _tracked_at_head(root: Path, rel: str) -> bool:
    try:
        r = subprocess.run(["git", "-C", str(root), "cat-file", "-e", f"HEAD:{rel}"],
                           capture_output=True, timeout=3)
        return r.returncode == 0
    except Exception:
        return False


def protected_globs(root: Path) -> list[str]:
    """Test and eval globs from the repo's risk map when PyYAML is available, else defaults."""
    try:
        from . import config
        cfg = config.load(root)
        evals = [r["pattern"] for r in cfg.risk_map.get("medium", []) if r.get("reason") == "eval cases"]
        return list(cfg.risk_map.get("tests", DEFAULT_TEST_GLOBS)) + (evals or DEFAULT_EVAL_GLOBS)
    except Exception:
        return DEFAULT_TEST_GLOBS + DEFAULT_EVAL_GLOBS


def check(root: Path, file_path: str, branch: str) -> str | None:
    """Reason to stop the edit, or None when it is allowed."""
    if not is_bugfix_branch(branch):
        return None
    p = Path(file_path)
    try:
        rel = str((p if p.is_absolute() else root / p).resolve().relative_to(root.resolve()))
    except ValueError:
        return None  # outside the repo
    if not globs.match_any(rel, protected_globs(root)):
        return None
    if not _tracked_at_head(root, rel):
        return None  # a new test: write it, run it, see it fail, commit it
    return (f"{rel} is a committed test or eval case and this branch fixes a bug. "
            "Fix the code, not the test: the committed failing test is the proof the bug is gone. "
            "If the test itself is wrong, stop and ask the person you work with; they can change it "
            "by hand or set ADLC_TEST_GUARD=off for that edit.")


def mode() -> str:
    return os.environ.get("ADLC_TEST_GUARD", "block").lower()
