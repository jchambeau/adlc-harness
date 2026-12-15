#!/usr/bin/env python3
"""Claude Code PreToolUse hook: on bug-fix branches, block edits to committed tests and eval cases.

Write the failing test, commit it, then fix the code without touching it.
ADLC_TEST_GUARD: block (default), ask, warn, off.
Logic lives in harness/testguard.py (also served as `adlc hook tests`).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # plugin root, for `harness`

from harness.hookrun import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run("tests"))
