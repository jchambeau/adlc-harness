"""Overlap detection and file claims.

Two people fixing different bugs in the same files is the collision this
module exists for, so everything is compared by code location.
Stdlib only: the editing hooks import it and must start fast.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

from . import globs

CLAIMS_FILE = ".adlc/claims.json"


@dataclass
class Overlap:
    other: str             # ticket key or PR id
    kind: str              # "ticket" or "pr"
    shared: list[str]      # files or patterns in common
    owner: str = ""


def _areas_overlap(a: str, b: str) -> bool:
    """Two globs or paths overlap if either matches the other, or they share a directory prefix."""
    if globs.match(a, b) or globs.match(b, a):
        return True
    pa = a.split("*", 1)[0].rstrip("/")
    pb = b.split("*", 1)[0].rstrip("/")
    return bool(pa and pb) and (pa.startswith(pb + "/") or pb.startswith(pa + "/") or pa == pb)


def find_overlaps(
    mine: list[str],
    tickets: dict[str, dict],
    prs: dict[str, dict] | None = None,
    me: str | None = None,
) -> list[Overlap]:
    """`tickets`: key -> {"areas": [...], "owner": ...}; `prs`: id -> {"files": [...], "owner": ..., "ticket": ...}."""
    out = []
    for key, t in tickets.items():
        if key == me:
            continue
        shared = sorted({b for a in mine for b in t.get("areas", []) if _areas_overlap(a, b)})
        if shared:
            out.append(Overlap(key, "ticket", shared, t.get("owner", "")))
    for pid, pr in (prs or {}).items():
        if me and pr.get("ticket") == me:
            continue
        shared = sorted({f for f in pr.get("files", []) for a in mine if globs.match(f, a) or f == a})
        if shared:
            out.append(Overlap(pid, "pr", shared, pr.get("owner", "")))
    return out


# ---------- claims (cache refreshed from Jira, read by editing hooks) ----------

def write_claims(root: Path, tickets: dict[str, dict]) -> Path:
    path = root / CLAIMS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"refreshed_at": int(time.time()), "tickets": tickets}, indent=2))
    gitignore = path.parent / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("*\n")
    return path


def read_claims(root: Path) -> dict:
    path = root / CLAIMS_FILE
    if not path.exists():
        return {"refreshed_at": 0, "tickets": {}}
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return {"refreshed_at": 0, "tickets": {}}


def claimed_by_others(root: Path, file_path: str, me: str | None = None) -> list[tuple[str, str, str]]:
    """[(ticket, owner, matching area)] for In Progress tickets that claim this file."""
    rel = _relative(root, file_path)
    hits = []
    for key, t in read_claims(root).get("tickets", {}).items():
        if me and key == me:
            continue
        area = globs.match_any(rel, t.get("areas", []))
        if area:
            hits.append((key, t.get("owner", ""), area))
    return hits


def _relative(root: Path, file_path: str) -> str:
    p = Path(file_path)
    if p.is_absolute():
        try:
            return str(p.resolve().relative_to(root.resolve()))
        except ValueError:
            return str(p)
    return str(p)


def current_ticket(branch: str) -> str | None:
    """Jira key from a branch name such as feature/ABC-123-short-title."""
    import re

    m = re.search(r"\b([A-Z][A-Z0-9]+-\d+)\b", branch or "")
    return m.group(1) if m else None
