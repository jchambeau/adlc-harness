"""Definition of Ready (G2) on a Jira issue, as returned by the Jira REST API.

Logical field names are mapped to Jira field ids in adlc.yaml (jira.fields).
"""

from __future__ import annotations

import re
from typing import Any

STORY_FIELDS = (
    "acceptance_criteria", "test_plan", "data_points", "code_areas",
    "overlap_check", "risk_class", "dor_confirmed_by",
)
BUG_FIELDS = ("repro_steps", "expected_behaviour", "code_areas", "overlap_check")
LABELS = {
    "acceptance_criteria": "Acceptance criteria",
    "test_plan": "Test plan",
    "data_points": "Data points",
    "code_areas": "Code areas",
    "overlap_check": "Overlap check",
    "risk_class": "Predicted risk class",
    "dor_confirmed_by": "DoR confirmed by (human)",
    "repro_steps": "Steps to reproduce",
    "expected_behaviour": "Expected behaviour",
    "epic_link": "Epic link",
}


def text_of(value: Any) -> str:
    """Flatten Jira field values (string, option, user, list, ADF) to text."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return "\n".join(text_of(v) for v in value)
    if isinstance(value, dict):
        for k in ("value", "name", "displayName", "key", "text"):
            if k in value and isinstance(value[k], str):
                return value[k]
        if "content" in value:  # Atlassian document format
            return " ".join(text_of(c) for c in value["content"])
    return str(value)


def field(issue: dict[str, Any], name: str, field_map: dict[str, str]) -> str:
    fields = issue.get("fields", {})
    fid = field_map.get(name, name)
    return text_of(fields.get(fid)).strip()


def code_areas(issue: dict[str, Any], field_map: dict[str, str]) -> list[str]:
    raw = field(issue, "code_areas", field_map)
    items = (re.sub(r"^\s*[-*•]\s+", "", p).strip(" `\t") for p in re.split(r"[\n,;]+", raw))
    return [p for p in items if p and not p.startswith("```")]


def issue_type(issue: dict[str, Any]) -> str:
    return text_of(issue.get("fields", {}).get("issuetype")).lower()


def check(issue: dict[str, Any], field_map: dict[str, str], require_estimate: bool = False) -> list[str]:
    """Return what keeps this issue from moving to In Progress (empty = ready).

    require_estimate: stories and tasks also need a time estimate (Jira original
    estimate, written by `adlc estimate --write`).
    """
    kind = issue_type(issue)
    problems = []
    if not field(issue, "summary", field_map):
        problems.append("Summary is empty")

    if kind == "bug":
        for name in BUG_FIELDS:
            if not field(issue, name, field_map):
                problems.append(f"{LABELS[name]} is empty")
        return problems

    desc = field(issue, "description", field_map).lower()
    if not ("as a" in desc and "so that" in desc):
        problems.append("Description lacks a user need ('As a ..., I want ..., so that ...')")
    if "epic_link" in field_map and not field(issue, "epic_link", field_map):
        problems.append("Epic link is empty")
    for name in STORY_FIELDS:
        if not field(issue, name, field_map):
            problems.append(f"{LABELS[name]} is empty")

    ac = field(issue, "acceptance_criteria", field_map).lower()
    if ac and not all(re.search(rf"\b{w}\b", ac) for w in ("given", "when", "then")):
        problems.append("Acceptance criteria are not written as Given / When / Then")
    if require_estimate:
        f = issue.get("fields", {})
        if not (f.get("timeoriginalestimate") or (f.get("timetracking") or {}).get("originalEstimateSeconds")):
            problems.append("Time estimate is empty (use `adlc estimate --ticket KEY --write`)")
    risk = field(issue, "risk_class", field_map).lower()
    if risk and risk not in ("low", "medium", "high"):
        problems.append(f"Predicted risk class '{risk}' is not low, medium or high")
    return problems
