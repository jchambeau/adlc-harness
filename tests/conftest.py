import subprocess
from pathlib import Path

import pytest


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


class Repo:
    def __init__(self, root: Path):
        self.root = root

    def write(self, path: str, text: str) -> None:
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg: str = "change") -> None:
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-qm", msg)

    def branch(self, name: str) -> None:
        _git(self.root, "checkout", "-qb", name)


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    r = Repo(tmp_path)
    r.write("README.md", "base\n")
    r.write("src/app/core.py", "def f():\n    return 1\n")
    r.commit("base")
    r.branch("feature/ABC-1-test")
    return r
