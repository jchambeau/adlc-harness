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
    review: dict[str, Any] | None = None    # AI review tally: {"important": n, "nit": n}
    plan: str | None = None                 # path of the ticket's plan.md, if found
    unplanned: list[str] = field(default_factory=list)  # changed files the plan does not list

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
    plan: Plan | None = None,
    review_report: dict[str, Any] | None = None,
    bugfix: bool = False,
    added: set[str] | None = None,
) -> RiskResult:
    """Classify a change.

    plan: the ticket's committed plan (None if there is none).
    review_report: the AI review's JSON (REVIEW.md passes); Important findings raise the class.
    bugfix: the branch fixes a bug, so tests that existed before it are protected.
    added: paths the branch adds (not modified); needed for the bugfix rule.
    """
    rm, th = cfg.risk_map, cfg.thresholds
    res = RiskResult(predicted=predicted.lower() if predicted else None)

    tests = rm.get("tests", [])
    generated = rm.get("generated", []) + rm.get("plans", [])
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

    # Protect the check: a bug fix must not weaken the tests that prove it.
    if bugfix and added is not None:
        evals = [r["pattern"] for r in rm.get("medium", []) if r.get("reason") == "eval cases"]
        for c in changes:
            if c.path in added:
                continue
            if globs.match_any(c.path, tests) or globs.match_any(c.path, evals):
                res.raise_to("medium", "bug fix changes a test or eval case that existed before it: "
                                       "check the test was not weakened", c.path)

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

    # The ticket's plan (plan.md): required above low risk, and the diff should match it.
    if plan is not None:
        res.plan = plan.path
        res.unplanned = [c.path for c in counted if not plan.covers(c.path)]
        for path in res.unplanned:
            res.warnings.append(f"not in {plan.path}: update the plan in the same PR, or revert [{path}]")
        if plan.problems:
            res.warnings.extend(f"{plan.path}: {p}" for p in plan.problems)

    # AI review (REVIEW.md). It may raise the class, never lower it.
    if review_report is not None:
        res.review = tally(review_report)
        if res.review["important"]:
            res.raise_to("medium", f"AI review: {res.review['important']} Important finding(s) "
                                   "(fix them, or a human reviewer accepts them)")

    if cfg.require_plan_above_low and plan is None and res.level != "low":
        res.failures.append(f"{res.level} risk needs a committed plan ({cfg.plans_dir}/<TICKET>.md): "
                            "use the plan-ticket skill")

    if res.predicted and res.predicted not in LEVELS:
        res.warnings.append(f"Predicted class '{predicted}' is not one of {LEVELS}.")
    return res


@dataclass
class Plan:
    """A ticket's committed plan.md: what the review checks the diff against."""

    path: str
    files: list[str]
    problems: list[str] = field(default_factory=list)

    def covers(self, path: str) -> bool:
        return globs.match_any(path, self.files) is not None


PLAN_SECTIONS = ("Files that change", "Order of work", "Risks", "Proof")


def parse_plan(path: str, text: str) -> Plan:
    """Read the `## Files that change` list (one path or glob per bullet; backticks optional)."""
    import re

    sections: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            current = m.group(1).strip().lower()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    files = []
    for line in sections.get("files that change", []):
        m = re.match(r"^\s*[-*]\s+`?([^`\s]+)`?", line)
        if m:
            files.append(m.group(1))
    problems = [f"missing section '## {s}'" for s in PLAN_SECTIONS if s.lower() not in sections]
    if not files and "files that change" in sections:
        problems.append("no files listed under '## Files that change'")
    return Plan(path, files, problems)


def tally(review_report: dict[str, Any]) -> dict[str, int]:
    """Count findings by severity; accepts precomputed counts or a findings list."""
    findings = review_report.get("findings", [])
    important = review_report.get("important")
    nit = review_report.get("nit")
    if important is None:
        important = sum(1 for f in findings if str(f.get("severity", "")).lower() == "important")
    if nit is None:
        nit = sum(1 for f in findings if str(f.get("severity", "")).lower() == "nit")
    return {"important": int(important), "nit": int(nit)}


def _first_rule(path: str, rules: list[dict[str, str]]) -> dict[str, str] | None:
    for r in rules:
        if globs.match(path, r["pattern"]):
            return r
    return None


def gate(
    result: RiskResult,
    approvers: list[str],
    roles: dict[str, list[str]],
    author: str | None = None,
    require_review_for_show: bool = True,
) -> tuple[bool, list[str]]:
    """Does the set of approvers satisfy the class? Returns (passes, what is missing).

    Separation of duties: approvals from agent accounts (roles.agents) and from the
    author never count. A PR authored by an agent account needs a human approval even
    when it is low risk, and Show (auto-merge) also needs a clean AI review.
    """
    missing = list(result.failures)
    agents = set(roles.get("agents", []))
    humans = {a for a in approvers if a not in agents and a != author}
    need = result.required_approvals()
    count = need["count"]
    if result.level == "low":
        if author and author in agents and not humans:
            missing.append("PR written by an agent account: one human approval needed")
        elif require_review_for_show and result.review is None and not humans:
            missing.append("no AI review report: auto-merge (Show) needs a REVIEW.md pass with zero "
                           "Important findings, or one human approval")
    elif len(humans) < count:
        missing.append(f"{count} approval(s) needed, {len(humans)} present")
    for role in need["roles"]:
        if not humans & set(roles.get(role, [])):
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
    if result.review is not None:
        lines.append(f"AI review: {result.review['important']} Important, {result.review['nit']} nit(s)")
    if result.plan:
        lines.append(f"Plan: {result.plan}" + (f" ({len(result.unplanned)} file(s) not in it)"
                                                 if result.unplanned else " (diff matches)"))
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
