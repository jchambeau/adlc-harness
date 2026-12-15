"""Read changes between two git refs."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class FileChange:
    path: str
    added: int
    deleted: int
    binary: bool = False

    @property
    def lines(self) -> int:
        return self.added + self.deleted


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout


def changed_files(root: Path, base: str, head: str = "HEAD") -> list[FileChange]:
    """Files changed on `head` since it forked from `base` (three-dot diff)."""
    out = _git(root, "diff", "--numstat", "-M", f"{base}...{head}")
    changes = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        a, d, path = parts[0], parts[1], parts[-1]
        if " => " in path:  # rename shown as {old => new}
            path = _rename_target(path)
        binary = a == "-"
        changes.append(FileChange(path, 0 if binary else int(a), 0 if binary else int(d), binary))
    return changes


def _rename_target(path: str) -> str:
    if "{" in path:
        pre, rest = path.split("{", 1)
        mid, post = rest.split("}", 1)
        return (pre + mid.split(" => ")[1] + post).replace("//", "/")
    return path.split(" => ")[1]


def show(root: Path, ref: str, path: str) -> str | None:
    """File content at a ref, or None if it does not exist there."""
    try:
        return _git(root, "show", f"{ref}:{path}")
    except subprocess.CalledProcessError:
        return None


def merge_base(root: Path, base: str, head: str = "HEAD") -> str:
    return _git(root, "merge-base", base, head).strip()


def added_files(root: Path, base: str, head: str = "HEAD") -> set[str]:
    """Paths the branch adds (they did not exist where it forked from `base`)."""
    out = _git(root, "diff", "--name-only", "--diff-filter=A", "-M", f"{base}...{head}")
    return {line.strip() for line in out.splitlines() if line.strip()}
