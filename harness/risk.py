"""Risk classification of a pull request (rubric v1).

Same input, same class: the agent runs this before opening a PR and Jenkins
runs it again. An LLM may raise the class afterwards, never lower it.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from . import globs
from .config import Config
from .dictionary import DictDiff
from .gitdiff import FileChange

LEVELS = ("low", "medium", "high")
REGRESSION_MIN_PASS = 0.98


def _rank(level: str) -> int:
    return LEVELS.index(level)


@dataclass
class Reason:
    level: str
    text: str
    path: str | None = None
    reviewer: str | None = None


@dataclass
class RiskResult:
    level: str = "low"
    reasons: list[Reason] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)   # block the build outright
    warnings: list[str] = field(default_factory=list)
    lines_counted: int = 0
    files_counted: int = 0
    predicted: str | None = None

    @property
    def predicted_mismatch(self) -> bool:
        return bool(self.predicted) and self.predicted != self.level

    @property
    def merge_mode(self) -> str:
        return "show" if self.level == "low" else "ask"

    def raise_to(self, level: str, text: str, path: str | None = None, reviewer: str | None = None) -> None:
        self.reasons.append(Reason(level, text, path, reviewer))
        if _rank(level) > _rank(self.level):
            self.level = level

    def required_approvals(self) -> dict[str, Any]:
        """How many approvals, and which roles must be among them."""
        if self.level == "low":
            return {"count": 0, "roles": []}
        # Prompt, agent and eval changes always need the eval owner, whatever level raised them.
        lds = any(r.reviewer == "lead_data_scientist" for r in self.reasons)
        other = any(r.reviewer != "lead_data_scientist" for r in self.reasons if r.level == self.level)
        if self.level == "medium":
            return {"count": 1, "roles": ["lead_data_scientist"] if lds else []}
        roles = []
        if other or not lds:
            roles.append("tech_lead")
        if lds:
            roles.append("lead_data_scientist")
        return {"count": max(2, len(roles)), "roles": roles}

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["merge_mode"] = self.merge_mode
        d["predicted_mismatch"] = self.predicted_mismatch
        d["required_approvals"] = self.required_approvals()
        return d


def classify(
    changes: list[FileChange],
    cfg: Config,
    declared_areas: list[str] | None = None,
    dict_diff: DictDiff | None = None,
    eval_report: dict[str, Any] | None = None,
    predicted: str | None = None,
) -> RiskResult:
    rm, th = cfg.risk_map, cfg.thresholds
    res = RiskResult(predicted=predicted.lower() if predicted else None)

    tests = rm.get("tests", [])
    generated = rm.get("generated", [])
    dictionary = rm.get("dictionary", [])
    low = rm.get("low", [])

    counted, source_changed, tests_changed = [], False, False
    for c in changes:
        is_test = globs.match_any(c.path, tests) is not None
        tests_changed |= is_test
        if globs.match_any(c.path, generated):
            continue
        if not is_test:
            counted.append(c)

        if globs.match_any(c.path, dictionary):
            continue  # judged by the dictionary diff below
        hit = _first_rule(c.path, rm.get("high", []))
        if hit:
            res.raise_to("high", hit.get("reason", "high-risk path"), c.path, hit.get("reviewer"))
            continue
        hit = _first_rule(c.path, rm.get("medium", []))
        if hit:
            res.raise_to("medium", hit.get("reason", "medium-risk path"), c.path, hit.get("reviewer"))
            continue
        if is_test or globs.match_any(c.path, low):
            continue
        source_changed = True

    res.lines_counted = sum(c.lines for c in counted)
    res.files_counted = len(counted)

    # Declared code areas (from the ticket's Definition of Ready).
    if declared_areas is None:
        res.warnings.append("No declared code areas supplied: scope check skipped.")
    else:
        for c in counted:
            if not globs.match_any(c.path, declared_areas):
                res.raise_to("high", "outside the ticket's declared code areas", c.path)

    # Size (tests and generated files excluded).
    if res.lines_counted > th["medium_max_lines"]:
        res.raise_to("high", f"{res.lines_counted} changed lines > {th['medium_max_lines']}: split the ticket")
    elif res.lines_counted > th["low_max_lines"]:
        res.raise_to("medium", f"{res.lines_counted} changed lines > {th['low_max_lines']}")
    if res.files_counted > th["medium_max_files"]:
        res.raise_to("medium", f"{res.files_counted} files changed > {th['medium_max_files']}")

    if source_changed and not tests_changed:
        res.raise_to("medium", "source code changed without any test change")

    # Data dictionary: additions are fine, contract changes are not.
    if dict_diff:
        for name in dict_diff.removed:
            res.raise_to("high", f"datapoint removed: {name} (data contract)")
        for name in dict_diff.contract_changed:
            res.raise_to("high", f"datapoint contract changed: {name}")

    # Agent evals.
    if eval_report:
        rate = eval_report.get("regression_pass_rate")
        if rate is not None and rate < REGRESSION_MIN_PASS:
            res.failures.append(f"regression evals pass rate {rate:.0%} < {REGRESSION_MIN_PASS:.0%}")
        delta = eval_report.get("capability_delta")
        if delta is not None and delta < 0:
            res.raise_to("medium", f"capability eval score dropped by {abs(delta):.1%}",
                         reviewer="lead_data_scientist")
    elif any(r.reviewer == "lead_data_scientist" for r in res.reasons):
        res.failures.append("prompt, agent or eval change without an eval report")

    if res.predicted and res.predicted not in LEVELS:
        res.warnings.append(f"Predicted class '{predicted}' is not one of {LEVELS}.")
    return res


def _first_rule(path: str, rules: list[dict[str, str]]) -> dict[str, str] | None:
    for r in rules:
        if globs.match(path, r["pattern"]):
            return r
    return None


def gate(result: RiskResult, approvers: list[str], roles: dict[str, list[str]]) -> tuple[bool, list[str]]:
    """Does the set of approvers satisfy the class? Returns (passes, what is missing)."""
    missing = list(result.failures)
    need = result.required_approvals()
    if len(set(approvers)) < need["count"]:
        missing.append(f"{need['count']} approval(s) needed, {len(set(approvers))} present")
    for role in need["roles"]:
        if not set(approvers) & set(roles.get(role, [])):
            missing.append(f"approval from a {role.replace('_', ' ')} needed")
    return (not missing, missing)


def summary(result: RiskResult) -> str:
    lines = [
        f"Risk class: {result.level.upper()} ({result.merge_mode}: "
        + ("auto-merge when green, sampled review after merge)" if result.level == "low" else "review before merge)"),
        f"Counted: {result.lines_counted} lines in {result.files_counted} files (tests and generated files excluded)",
    ]
    need = result.required_approvals()
    if need["count"]:
        roles = ", ".join(r.replace("_", " ") for r in need["roles"]) or "anyone"
        lines.append(f"Approvals: {need['count']} (must include: {roles})")
    for r in result.reasons:
        where = f" [{r.path}]" if r.path else ""
        lines.append(f"  {r.level:<6} {r.text}{where}")
    for f in result.failures:
        lines.append(f"  FAIL   {f}")
    for w in result.warnings:
        lines.append(f"  note   {w}")
    if result.predicted_mismatch:
        lines.append(f"  note   ticket predicted '{result.predicted}', computed '{result.level}'")
    return "\n".join(lines)
