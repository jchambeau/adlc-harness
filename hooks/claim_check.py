#!/usr/bin/env python3
"""Claude Code PreToolUse hook: warn before editing a file another ticket has claimed.

Reads the local claims cache (.adlc/claims.json, written by `adlc claims refresh`).
ADLC_CLAIMS_MODE: ask (default: the user confirms), warn (note to the agent only), block, off.
Logic lives in harness/hooks.py (also served as `adlc hook claims`).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # plugin root, for `harness`

from harness.hookrun import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run("claims"))
