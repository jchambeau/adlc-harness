"""Read a hook event from stdin, run one check, print its decision. Never fails the tool call."""

from __future__ import annotations

import json
import sys

from .hooks import HOOKS


def run(name: str) -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    try:
        out = HOOKS[name](event)
    except Exception as exc:  # a broken check must not block editing
        print(f"adlc hook {name} skipped: {exc}", file=sys.stderr)
        return 0
    if out:
        print(json.dumps(out))
    return 0
