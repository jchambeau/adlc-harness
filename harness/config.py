"""Load `adlc.yaml` (per product repo) and the risk map, with safe defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULT_THRESHOLDS = {
    "low_max_lines": 100,      # Google eng-practices: ~100 lines is a reasonable change
    "medium_max_lines": 400,   # above this, split the ticket
    "medium_max_files": 8,
}

# Used when a repo has no risk-map.yaml. Mirrors `adlc template risk-map.example`.
DEFAULT_RISK_MAP: dict[str, Any] = {
    "high": [
        {"pattern": "**/prompts/**", "reason": "prompt change", "reviewer": "lead_data_scientist"},
        {"pattern": "**/*.prompt", "reason": "prompt change", "reviewer": "lead_data_scientist"},
        {"pattern": "**/*.prompt.*", "reason": "prompt change", "reviewer": "lead_data_scientist"},
        {"pattern": "**/agent.py", "reason": "ADK agent definition", "reviewer": "lead_data_scientist"},
        {"pattern": "**/agents/**", "reason": "ADK agent definition", "reviewer": "lead_data_scientist"},
        {"pattern": "**/tools/**", "reason": "agent tool definition", "reviewer": "lead_data_scientist"},
        {"pattern": "**/model_config*", "reason": "model or parameters", "reviewer": "lead_data_scientist"},
        {"pattern": "**/auth/**", "reason": "authentication or permissions"},
        {"pattern": "**/secrets/**", "reason": "secrets handling"},
        {"pattern": "**/migrations/**", "reason": "schema migration (data contract)"},
        {"pattern": "Jenkinsfile", "reason": "CI pipeline"},
        {"pattern": "**/Jenkinsfile*", "reason": "CI pipeline"},
        {"pattern": "infra/**", "reason": "infrastructure"},
        {"pattern": "deploy/**", "reason": "deployment config"},
        {"pattern": "**/Dockerfile*", "reason": "deployment config"},
        {"pattern": ".claude/**", "reason": "harness or agent config"},
        {"pattern": ".opencode/**", "reason": "harness or agent config"},
        {"pattern": "AGENTS.md", "reason": "harness or agent config"},
        {"pattern": "CLAUDE.md", "reason": "harness or agent config"},
        {"pattern": "CONSTITUTION.md", "reason": "repo constitution"},
        {"pattern": "risk-map.yaml", "reason": "harness config"},
        {"pattern": "adlc.yaml", "reason": "harness config"},
        {"pattern": "CODEOWNERS", "reason": "harness config"},
        {"pattern": "REVIEW.md", "reason": "AI review policy"},
    ],
    "medium": [
        {"pattern": "pyproject.toml", "reason": "dependency change (check for major upgrades)"},
        {"pattern": "requirements*.txt", "reason": "dependency change (check for major upgrades)"},
        {"pattern": "evals/**", "reason": "eval cases", "reviewer": "lead_data_scientist"},
        {"pattern": "**/evals/**", "reason": "eval cases", "reviewer": "lead_data_scientist"},
    ],
    "low": [
        "docs/**",
        "**/*.md",
        "tests/**",
        "**/test_*.py",
        "**/*_test.py",
        "config/dev/**",
    ],
    "tests": ["tests/**", "**/test_*.py", "**/*_test.py", "**/conftest.py"],
    "generated": ["**/*.lock", "uv.lock", "poetry.lock", "**/__snapshots__/**", "**/*.min.js"],
    "dictionary": ["data/dictionary/**"],
    "plans": ["plans/**"],
}


@dataclass
class Config:
    root: Path
    jira: dict[str, Any] = field(default_factory=dict)
    bitbucket: dict[str, Any] = field(default_factory=dict)
    confluence: dict[str, Any] = field(default_factory=dict)
    roles: dict[str, list[str]] = field(default_factory=dict)
    thresholds: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_THRESHOLDS))
    risk_map: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_RISK_MAP))
    dictionary_dir: str = "data/dictionary"
    plans_dir: str = "plans"
    require_plan_above_low: bool = True
    require_review_for_show: bool = True
    estimate: dict[str, Any] = field(default_factory=dict)  # raw `estimate:` section, see estimate.settings

    @property
    def jira_fields(self) -> dict[str, str]:
        return self.jira.get("fields", {})


def find_root(start: Path | None = None) -> Path:
    """Closest parent with adlc.yaml, else the git root, else cwd."""
    here = (start or Path.cwd()).resolve()
    for p in (here, *here.parents):
        if (p / "adlc.yaml").exists():
            return p
    for p in (here, *here.parents):
        if (p / ".git").exists():
            return p
    return here


def _normalise_rules(rules: list[Any]) -> list[dict[str, str]]:
    out = []
    for r in rules or []:
        out.append({"pattern": r} if isinstance(r, str) else dict(r))
    return out


def load(start: Path | None = None) -> Config:
    root = find_root(start)
    raw: dict[str, Any] = {}
    cfg_file = root / "adlc.yaml"
    if cfg_file.exists():
        raw = yaml.safe_load(cfg_file.read_text()) or {}

    cfg = Config(root=root)
    cfg.jira = raw.get("jira", {})
    cfg.bitbucket = raw.get("bitbucket", {})
    cfg.confluence = raw.get("confluence", {})
    cfg.roles = {k: list(v or []) for k, v in (raw.get("roles") or {}).items()}
    risk = raw.get("risk", {}) or {}
    cfg.thresholds.update(risk.get("thresholds", {}) or {})
    cfg.dictionary_dir = raw.get("dictionary_dir", cfg.dictionary_dir)
    cfg.plans_dir = raw.get("plans_dir", cfg.plans_dir)
    cfg.require_plan_above_low = bool(risk.get("require_plan_above_low", cfg.require_plan_above_low))
    cfg.require_review_for_show = bool(risk.get("require_review_for_show", cfg.require_review_for_show))

    cfg.estimate = raw.get("estimate", {}) or {}

    map_file = root / risk.get("map", "risk-map.yaml")
    if map_file.exists():
        loaded = yaml.safe_load(map_file.read_text()) or {}
        merged = dict(DEFAULT_RISK_MAP)
        merged.update(loaded)
        cfg.risk_map = merged
    for level in ("high", "medium"):
        cfg.risk_map[level] = _normalise_rules(cfg.risk_map.get(level, []))
    return cfg


def env(name: str, required: bool = True) -> str | None:
    val = os.environ.get(name)
    if required and not val:
        raise SystemExit(f"Environment variable {name} is not set.")
    return val
