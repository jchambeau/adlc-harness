"""Development time estimate for a ready ticket, calibrated for agent-assisted delivery.

The question this answers: once a ticket is atomic (small, tested, inside declared
code areas), how long should a developer with a coding agent need to get it from
"In Progress" to a PR ready to merge? Review is counted apart, because a low-risk
ticket merges without a human review (Show).

    dev time (human hours) = plan + build, by predicted risk class
                           + add-ons for the drivers that apply (evals, data, ...)
                           x a multiplier on build for unfamiliar code
    range                  = dev P50 .. dev P85 (P50 x spread)
    budget                 = the most dev time a ticket of that class may take;
                             over it, the ticket is not atomic: split it
    review (apart)         = human review hours by class (0 for low: Show)

Actual dev time is measured from Jira: logged time, or working time from the first
move to "In Progress" to the first move to a review status (PR opened).
`adlc estimate calibrate` compares both per class, lists tickets over budget, and
suggests new values. All numbers are defaults in DEFAULT_ESTIMATE, overridable in
adlc.yaml under `estimate:`.
"""

from __future__ import annotations

import copy
import math
import statistics
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from .dor import field as jira_field
from .dor import text_of

CLASSES = ("low", "medium", "high")
DEV_PHASES = ("plan", "build")
PHASE_LABELS = {
    "plan": "read the ticket, write and approve the plan with plan-ticket",
    "build": "steer the agent, check its output, tests green, PR opened",
}

# Starting values for a squad where everyone codes with an agent. Calibrate them.
DEFAULT_ESTIMATE: dict[str, Any] = {
    # Development: human hours from "In Progress" to a PR ready to merge, review excluded.
    "dev_hours": {
        "low":    {"plan": 0.5, "build": 1.5},
        "medium": {"plan": 1.0, "build": 3.0},
        "high":   {"plan": 2.0, "build": 5.0},
    },
    # Most dev time (P50) a ticket of this class may take. Over it: not atomic, split it.
    "dev_budget_hours": {"low": 3.0, "medium": 6.0, "high": 10.0},
    # Extra dev hours when a driver applies (named on the ticket at grooming).
    "drivers": {
        "evals":       {"hours": 3.0, "label": "prompt, tool or agent change: run evals, read failing transcripts, iterate"},
        "data":        {"hours": 2.0, "label": "new or changed datapoint, or test data to prepare"},
        "integration": {"hours": 2.0, "label": "external system or API to call, access to obtain"},
        "migration":   {"hours": 2.0, "label": "schema or data migration, backfill"},
        "ui":          {"hours": 1.5, "label": "user-facing change to show and validate with a user"},
    },
    # Multiplies the build phase only: code the squad (or the agent's context) doesn't know well.
    "unfamiliar_multiplier": 1.5,
    # Dev P85 = dev P50 x spread. Wider for riskier work.
    "spread": {"low": 1.5, "medium": 1.8, "high": 2.2},
    # Review, counted apart: human hours (author fixes + reviewers) and working days of wait.
    # Low risk merges by itself when green with a clean AI review (Show): no human review.
    "review_hours": {"low": 0.0, "medium": 1.5, "high": 3.0},
    "review_wait_days": {"low": 0.0, "medium": 0.5, "high": 1.0},
    # Hours of focused work in a working day, and the working day itself (for measured actuals).
    "focus_hours_per_day": 5.0,
    "workday": [9, 18],
    # A ticket must finish well inside a sprint (working days, review wait included).
    "sprint_days": 10,
    # Grooming: a team estimate outside [P50 / ratio, P85 x ratio] must be justified.
    "challenge_ratio": 2.0,
    # Definition of Ready requires an estimate on stories and tasks.
    "required_for_dor": True,
    # Measuring actuals: dev starts at the first move to an active status and ends at the
    # first move to a review status (PR opened), else at resolution.
    "active_statuses": ["In Progress"],
    "review_statuses": ["In Review", "Code Review", "Review"],
    "min_samples": 5,
    # Who builds the ticket. Low-risk, atomic tickets with no driver go to a coding agent
    # (headless Claude Code or opencode); developers take the rest. The gates don't change:
    # DoR, plan, tests, AI review and `adlc risk` decide the merge, whoever wrote the code.
    "agent": {
        "enabled": True,
        "classes": ["low"],          # risk classes an agent may take
        "allow_drivers": [],         # drivers that still allow it (none by default)
        "allow_unfamiliar": False,
        "human_hours": 0.25,         # someone checks the plan and the post-merge sample
        "budget_minutes": 60,        # agent wall-clock time before it gives up
        "fallback_rate": 0.3,        # share of agent tickets handed back to a developer
    },
}


def settings(overrides: dict[str, Any] | None) -> dict[str, Any]:
    """DEFAULT_ESTIMATE deep-merged with adlc.yaml's `estimate:` section."""
    out = copy.deepcopy(DEFAULT_ESTIMATE)

    def merge(dst: dict, src: dict) -> None:
        for k, v in (src or {}).items():
            if isinstance(v, dict) and isinstance(dst.get(k), dict):
                merge(dst[k], v)
            else:
                dst[k] = v

    merge(out, overrides or {})
    return out


def _r(x: float) -> float:
    return round(x + 1e-9, 1)


def jira_duration(hours: float) -> str:
    """Jira time-tracking format, rounded up to the half hour (e.g. '2h 30m')."""
    h, m = divmod(math.ceil(hours * 2 - 1e-9) * 30, 60)
    return f"{h}h" + (f" {m}m" if m else "")


@dataclass
class Estimate:
    risk_class: str
    drivers: list[str]
    unfamiliar: bool
    phases: dict[str, float]          # dev hours per phase and per driver
    dev_hours_p50: float
    dev_hours_p85: float
    dev_budget_hours: float
    review_hours: float               # apart from dev: 0 for low (Show)
    lead_time_days_p50: float         # dev + review wait, in working days
    lead_time_days_p85: float
    executor: str = "developer"       # "agent" or "developer"
    human_hours: float = 0.0          # developer capacity this ticket takes in a sprint
    warnings: list[str] = field(default_factory=list)
    challenge: str | None = None      # set when a team estimate is outside the expected range

    @property
    def jira_original_estimate(self) -> str:
        return jira_duration(self.dev_hours_p50)

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "jira_original_estimate": self.jira_original_estimate}


def compute(risk_class: str, drivers: list[str] | None = None, unfamiliar: bool = False,
            external_wait_days: float = 0.0, team_hours: float | None = None,
            cfg: dict[str, Any] | None = None) -> Estimate:
    s = cfg or settings(None)
    rc = (risk_class or "").strip().lower()
    if rc not in CLASSES:
        raise ValueError(f"risk class '{risk_class}' is not low, medium or high")
    drivers = sorted({d.strip().lower() for d in (drivers or []) if d.strip()})
    unknown = [d for d in drivers if d not in s["drivers"]]
    if unknown:
        raise ValueError(f"unknown driver(s) {', '.join(unknown)}; known: {', '.join(s['drivers'])}")

    phases = {k: float(v) for k, v in s["dev_hours"][rc].items()}
    if unfamiliar:
        phases["build"] *= float(s["unfamiliar_multiplier"])
    for d in drivers:
        phases[d] = float(s["drivers"][d]["hours"])
    phases = {k: _r(v) for k, v in phases.items()}

    p50 = sum(phases.values())
    p85 = p50 * float(s["spread"][rc])
    per_day = float(s["focus_hours_per_day"])
    wait = float(s["review_wait_days"][rc]) + float(external_wait_days or 0)
    budget = float(s["dev_budget_hours"][rc])
    est = Estimate(
        risk_class=rc, drivers=drivers, unfamiliar=unfamiliar, phases=phases,
        dev_hours_p50=_r(p50), dev_hours_p85=_r(p85), dev_budget_hours=budget,
        review_hours=float(s["review_hours"][rc]),
        lead_time_days_p50=_r(p50 / per_day + wait), lead_time_days_p85=_r(p85 / per_day + wait),
    )

    est.executor = executor(rc, drivers, unfamiliar, s)
    est.human_hours = human_hours(est.executor, est.dev_hours_p50, s)

    if p50 > budget:
        est.warnings.append(
            f"Dev time {est.dev_hours_p50}h is over the {rc}-risk budget of {budget:g}h: "
            "the ticket is not atomic, split it.")
    if est.lead_time_days_p85 > float(s["sprint_days"]):
        est.warnings.append(
            f"Lead time up to {est.lead_time_days_p85} working days does not fit a {s['sprint_days']:g}-day "
            "sprint: split the ticket.")
    if rc == "low" and drivers:
        est.warnings.append(
            f"Predicted low risk but drivers apply ({', '.join(drivers)}): check the risk class "
            "(prompt, agent, tool, migration or data contract changes are high).")
    if "evals" in drivers and rc != "high":
        est.warnings.append("Prompt, tool or agent changes are classed high by `adlc risk`: "
                            "predict high, or drop the evals driver.")

    if team_hours is not None:
        ratio = float(s["challenge_ratio"])
        if team_hours > est.dev_hours_p85 * ratio:
            est.challenge = (
                f"Team estimate {team_hours:g}h is over {ratio:g}x the dev P85 ({est.dev_hours_p85}h). "
                "Name what the model misses (a driver, unfamiliar code, a hidden dependency) and add it; "
                "if nobody can, the ticket is not well understood yet: refine or split it. "
                "Review time is counted apart: leave it out of the team's number.")
        elif team_hours < est.dev_hours_p50 / ratio:
            est.challenge = (
                f"Team estimate {team_hours:g}h is under half the dev P50 ({est.dev_hours_p50}h). "
                "Check that the plan, tests, evals and data preparation are counted, not only the coding.")
    return est


def executor(rc: str, drivers: list[str], unfamiliar: bool, s: dict[str, Any]) -> str:
    """'agent' when an autonomous coding agent should build the ticket, else 'developer'."""
    a = s["agent"]
    ok = (a.get("enabled") and rc in a.get("classes", [])
          and all(d in a.get("allow_drivers", []) for d in drivers)
          and (a.get("allow_unfamiliar") or not unfamiliar))
    return "agent" if ok else "developer"


def human_hours(who: str, dev_p50: float, s: dict[str, Any]) -> float:
    """Developer capacity a ticket takes: its dev time, or for an agent ticket the human
    check plus the expected cost of handing it back (fallback rate x dev time)."""
    if who != "agent":
        return dev_p50
    a = s["agent"]
    return _r(float(a["human_hours"]) + float(a["fallback_rate"]) * dev_p50)


def summary(est: Estimate, s: dict[str, Any] | None = None) -> str:
    s = s or settings(None)
    review = ("none before merge (Show: auto-merge when green, clean AI review)" if est.review_hours == 0
              else f"{est.review_hours:g}h of human review, counted apart")
    lines = []
    if est.executor == "agent":
        a = s["agent"]
        lines.append(
            f"Executor: AGENT. Atomic {est.risk_class}-risk ticket with no driver: a coding agent builds it "
            f"(budget {a['budget_minutes']} min) and it merges through the usual gates. Developer capacity: "
            f"{est.human_hours}h ({a['human_hours']:g}h check + {int(float(a['fallback_rate']) * 100)}% "
            "chance of hand-back). If the agent fails, a developer takes it with the dev time below.")
    else:
        lines.append("Executor: DEVELOPER (with their coding agent).")
    lines += [
        f"Dev time ({est.risk_class} risk{', unfamiliar code' if est.unfamiliar else ''}): "
        f"{est.dev_hours_p50}h (P50), up to {est.dev_hours_p85}h (P85). "
        f"Budget for a {est.risk_class} ticket: {est.dev_budget_hours:g}h.",
        f"Review: {review}.",
        f"Lead time to merge: {est.lead_time_days_p50} to {est.lead_time_days_p85} working days.",
        "Dev breakdown:",
    ]
    for k, v in est.phases.items():
        label = s["drivers"][k]["label"] if k in s["drivers"] else PHASE_LABELS.get(k, k)
        lines.append(f"  - {k}: {v}h ({label})")
    lines.append(f"Jira original estimate: {est.jira_original_estimate}")
    lines += [f"WARNING: {w}" for w in est.warnings]
    if est.challenge:
        lines.append(f"CHALLENGE: {est.challenge}")
    return "\n".join(lines)


# ---------- from a Jira issue ----------

def drivers_of(issue: dict[str, Any], field_map: dict[str, str]) -> list[str]:
    """Drivers stored on the ticket (labels, multi-select or comma-separated text)."""
    raw = text_of(issue.get("fields", {}).get(field_map.get("estimate_drivers", "estimate_drivers")))
    return [d.strip().lower() for d in raw.replace(";", ",").replace("\n", ",").split(",") if d.strip()]


def executor_of(issue: dict[str, Any], field_map: dict[str, str], s: dict[str, Any]) -> str:
    """The ticket's executor field if set, else what its risk class and drivers imply."""
    raw = text_of(issue.get("fields", {}).get(field_map.get("executor", "executor"))).strip().lower()
    if raw in ("agent", "developer"):
        return raw
    rc = jira_field(issue, "risk_class", field_map).lower()
    return executor(rc, drivers_of(issue, field_map), False, s) if rc in CLASSES else "developer"


def original_estimate_hours(issue: dict[str, Any]) -> float | None:
    f = issue.get("fields", {})
    secs = f.get("timeoriginalestimate")
    if secs is None:
        secs = (f.get("timetracking") or {}).get("originalEstimateSeconds")
    return secs / 3600 if secs else None


def time_spent_hours(issue: dict[str, Any]) -> float | None:
    f = issue.get("fields", {})
    secs = f.get("timespent") or f.get("aggregatetimespent")
    return secs / 3600 if secs else None


# ---------- measuring actuals ----------

def _parse_ts(value: str) -> datetime:
    # Jira: 2026-12-01T09:30:00.000+0100
    v = value.replace("Z", "+0000")
    if len(v) > 5 and v[-5] in "+-" and v[-3] != ":":
        v = v[:-2] + ":" + v[-2:]
    return datetime.fromisoformat(v)


def working_hours(start: datetime, end: datetime, workday: tuple[int, int] = (9, 18)) -> float:
    """Hours between two timestamps that fall inside working hours on weekdays."""
    if end <= start:
        return 0.0
    end = end.astimezone(start.tzinfo)
    total = 0.0
    day = start.date()
    while day <= end.date():
        if day.weekday() < 5:
            lo = max(start, datetime.combine(day, datetime.min.time(), start.tzinfo) + timedelta(hours=workday[0]))
            hi = min(end, datetime.combine(day, datetime.min.time(), start.tzinfo) + timedelta(hours=workday[1]))
            total += max((hi - lo).total_seconds(), 0) / 3600
        day += timedelta(days=1)
    return total


def _first_move(issue: dict[str, Any], statuses: list[str]) -> datetime | None:
    wanted = {x.lower() for x in statuses}
    hits = [_parse_ts(h["created"]) for h in (issue.get("changelog") or {}).get("histories", [])
            for item in h.get("items", [])
            if item.get("field") == "status" and str(item.get("toString", "")).lower() in wanted]
    return min(hits) if hits else None


def dev_window(issue: dict[str, Any], s: dict[str, Any]) -> tuple[datetime, datetime] | None:
    """From the first move to In Progress to the first move to review (else resolution)."""
    start = _first_move(issue, s["active_statuses"])
    if not start:
        return None
    end = _first_move(issue, s["review_statuses"])
    if end is None or end < start:
        resolved = issue.get("fields", {}).get("resolutiondate")
        end = _parse_ts(resolved) if resolved else None
    return (start, end) if end else None


def actual_dev_hours(issue: dict[str, Any], s: dict[str, Any]) -> tuple[float, str] | None:
    """Dev effort in hours and how it was measured: logged time, else elapsed working
    time scaled to focus hours (5 focused hours in a 9-hour day by default)."""
    logged = time_spent_hours(issue)
    if logged:
        return logged, "logged"
    win = dev_window(issue, s)
    if not win:
        return None
    day = float(s["workday"][1] - s["workday"][0])
    elapsed = working_hours(win[0], win[1], tuple(s["workday"]))
    return elapsed * float(s["focus_hours_per_day"]) / day, "elapsed"


# ---------- calibration ----------

@dataclass
class Sample:
    key: str
    risk_class: str
    est_hours: float
    actual_hours: float | None
    basis: str | None                 # "logged" or "elapsed"
    executor: str = "developer"
    done_by_agent: bool = False       # assignee at resolution is an agent account


def samples(issues: list[dict[str, Any]], field_map: dict[str, str], s: dict[str, Any],
            agents: list[str] | None = None) -> list[Sample]:
    agents_l = {a.lower() for a in agents or []}
    out = []
    for issue in issues:
        rc = jira_field(issue, "risk_class", field_map).lower()
        est_h = original_estimate_hours(issue)
        if rc not in CLASSES or not est_h:
            continue
        act = actual_dev_hours(issue, s)
        who = (issue.get("fields", {}).get("assignee") or {})
        names = {str(who.get(k, "")).lower() for k in ("name", "key", "displayName", "accountId")} - {""}
        out.append(Sample(key=issue.get("key", "?"), risk_class=rc, est_hours=est_h,
                          actual_hours=_r(act[0]) if act else None, basis=act[1] if act else None,
                          executor=executor_of(issue, field_map, s),
                          done_by_agent=bool(names & agents_l)))
    return out


def _pct(values: list[float], q: float) -> float:
    v = sorted(values)
    return v[min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))]


def calibrate(sams: list[Sample], s: dict[str, Any]) -> dict[str, Any]:
    """Per class: actual dev time, share over budget, actual/estimate ratio, suggested values."""
    out: dict[str, Any] = {"classes": {}, "over_budget": [], "suggested": {}, "notes": []}
    dev_hours: dict[str, Any] = {}
    spread: dict[str, float] = {}
    agent_rows = [x for x in sams if x.executor == "agent"]
    if agent_rows:
        back = [x for x in agent_rows if not x.done_by_agent]
        rate = len(back) / len(agent_rows)
        out["agent"] = {"tickets": len(agent_rows), "handed_back": len(back), "fallback_rate": round(rate, 2),
                        "handed_back_keys": [x.key for x in back]}
        if len(agent_rows) >= int(s["min_samples"]):
            out["suggested"]["agent"] = {"fallback_rate": round(rate, 2)}
    # Dev-time calibration counts tickets a human built (agent wall-clock is not human time).
    sams = [x for x in sams if not (x.executor == "agent" and x.done_by_agent)]
    for rc in CLASSES:
        rows = [x for x in sams if x.risk_class == rc and x.actual_hours]
        budget = float(s["dev_budget_hours"][rc])
        info: dict[str, Any] = {"tickets": len([x for x in sams if x.risk_class == rc]),
                                "measured": len(rows),
                                "logged": sum(1 for x in rows if x.basis == "logged")}
        if rows:
            actual = [x.actual_hours for x in rows]
            ratios = [x.actual_hours / x.est_hours for x in rows]
            over = [x for x in rows if x.actual_hours > budget]
            info.update({
                "actual_dev_hours_median": _r(statistics.median(actual)),
                "actual_dev_hours_p85": _r(_pct(actual, 0.85)),
                "budget_hours": budget,
                "over_budget": round(len(over) / len(rows), 2),
                "median_ratio": round(statistics.median(ratios), 2),
                "within_p85": round(sum(1 for r in ratios if r <= float(s["spread"][rc])) / len(ratios), 2),
            })
            out["over_budget"] += [{"key": x.key, "class": rc, "actual_hours": x.actual_hours,
                                    "estimate_hours": _r(x.est_hours), "budget_hours": budget} for x in over]
        out["classes"][rc] = info
        if len(rows) < int(s["min_samples"]):
            out["notes"].append(f"{rc}: {len(rows)} measured ticket(s), need {s['min_samples']}: "
                                "keep the current values.")
            continue
        med = statistics.median(ratios)
        dev_hours[rc] = {k: _r(v * med) for k, v in s["dev_hours"][rc].items()}
        spread[rc] = _r(max(1.2, _pct(ratios, 0.85) / med))
    if dev_hours:
        out["suggested"].update({"dev_hours": dev_hours, "spread": spread})
    return out


def calibration_summary(res: dict[str, Any]) -> str:
    lines = ["Actual dev time (In Progress to PR ready, review excluded), by predicted risk class:"]
    for rc, c in res["classes"].items():
        if "actual_dev_hours_median" in c:
            lines.append(
                f"  - {rc}: {c['measured']} tickets ({c['logged']} with logged time): "
                f"median {c['actual_dev_hours_median']}h, P85 {c['actual_dev_hours_p85']}h; "
                f"{int(c['over_budget'] * 100)}% over the {c['budget_hours']:g}h budget; "
                f"actual = {c['median_ratio']}x estimate (median), {int(c['within_p85'] * 100)}% within the P85.")
        else:
            lines.append(f"  - {rc}: {c['tickets']} estimated tickets, none measured.")
    if res["over_budget"]:
        lines.append("Over budget (not atomic enough? look at how they were framed and split):")
        lines += [f"  - {o['key']} ({o['class']}): {o['actual_hours']}h for a {o['budget_hours']:g}h budget, "
                  f"estimated {o['estimate_hours']}h" for o in res["over_budget"]]
    if res.get("agent"):
        a = res["agent"]
        lines.append(f"Agent tickets: {a['tickets']}, handed back to a developer: {a['handed_back']} "
                     f"({int(a['fallback_rate'] * 100)}%)" + (f": {', '.join(a['handed_back_keys'])}"
                                                              if a["handed_back_keys"] else "") + ".")
    lines += [f"  {n}" for n in res["notes"]]
    if res["suggested"]:
        import yaml
        lines.append("Suggested adlc.yaml values (review the outliers before you paste them under `estimate:`):")
        lines.append(yaml.safe_dump(res["suggested"], sort_keys=False).rstrip())
    return "\n".join(lines)


# ---------- sprint load ----------

def sprint_load(issues: list[dict[str, Any]], field_map: dict[str, str], s: dict[str, Any],
                dev_hours: float | None = None, review_hours: float | None = None) -> dict[str, Any]:
    """Does the sprint fit? Developer time against developer capacity (agent tickets cost
    only their check and expected hand-back), and review load against reviewer capacity:
    with agents, review is usually the bottleneck, not coding."""
    total, review, missing = 0.0, 0.0, []
    by_class = {rc: 0 for rc in CLASSES}
    by_executor = {"agent": 0, "developer": 0}
    for issue in issues:
        key = issue.get("key", "?")
        rc = jira_field(issue, "risk_class", field_map).lower()
        est_h = original_estimate_hours(issue)
        if rc not in CLASSES or not est_h:
            missing.append(key)
            continue
        who = executor_of(issue, field_map, s)
        by_class[rc] += 1
        by_executor[who] += 1
        total += human_hours(who, est_h, s)
        review += float(s["review_hours"][rc])
    res: dict[str, Any] = {
        "tickets": len(issues), "by_class": by_class, "by_executor": by_executor,
        "dev_hours": _r(total), "review_hours": _r(review), "unestimated": missing, "warnings": [],
    }
    if dev_hours is not None and total > dev_hours:
        res["warnings"].append(f"Developer time {res['dev_hours']}h is over developer capacity {dev_hours:g}h.")
    if review_hours is not None and review > review_hours:
        res["warnings"].append(
            f"Review load {res['review_hours']}h is over reviewer capacity {review_hours:g}h: "
            "reviews will queue. Swap medium/high tickets for low-risk ones or free reviewer time.")
    if missing:
        res["warnings"].append(f"{len(missing)} ticket(s) without estimate or risk class: {', '.join(missing)}")
    return res


def sprint_summary(res: dict[str, Any]) -> str:
    c, e = res["by_class"], res["by_executor"]
    lines = [f"{res['tickets']} tickets (low {c['low']}, medium {c['medium']}, high {c['high']}); "
             f"{e['agent']} built by an agent, {e['developer']} by developers.",
             f"Developer time: {res['dev_hours']}h (P50 of developer tickets, plus check and expected "
             "hand-back of agent tickets; review excluded).",
             f"Review load before merge: {res['review_hours']}h (low risk merges without one)."]
    lines += [f"WARNING: {w}" for w in res["warnings"]]
    return "\n".join(lines)
