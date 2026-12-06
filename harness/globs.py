"""Path glob matching with `**` support, independent of the Python version."""

from __future__ import annotations

import re
from functools import lru_cache


def _norm(p: str) -> str:
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


@lru_cache(maxsize=1024)
def _compile(pattern: str) -> re.Pattern[str]:
    pattern = _norm(pattern.strip())
    i, out = 0, []
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif c == "*":
            out.append("[^/]*")
            i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(c))
            i += 1
    body = "".join(out)
    # A pattern that names a directory also matches everything below it.
    return re.compile(f"^{body}(?:/.*)?$")


def match(path: str, pattern: str) -> bool:
    """True if a repo-relative path matches a glob (`*`, `?`, `**`)."""
    return bool(_compile(pattern).match(_norm(path)))


def match_any(path: str, patterns: list[str] | tuple[str, ...]) -> str | None:
    """Return the first pattern that matches, or None."""
    for p in patterns:
        if match(path, p):
            return p
    return None
