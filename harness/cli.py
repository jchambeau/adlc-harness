"""`adlc` command line: the same checks for agents (locally) and Jenkins (in CI).

Exit codes: 0 = pass, 1 = gate fails, 2 = usage or setup error.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from . import config as config_mod
from . import dictionary, dor, estimate, gitdiff, globs, overlap, page, risk, testguard


def _emit(obj, fmt: str, text: str) -> None:
    print(json.dumps(obj, indent=2, default=str) if fmt == "json" else text)


def _load_json(path: str):
    return json.loads(Path(path).read_text())


def _branch(root: Path) -> str:
    try:
        return subprocess.run(["git", "-C", str(root), "symbolic-ref", "--short", "-q", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


# ---------- risk ----------

def cmd_risk(a, cfg) -> int:
    changes = gitdiff.changed_files(cfg.root, a.base, a.head)
    declared, predicted, issue_type = (a.declared or None), a.predicted, None
    if a.issue_file or a.ticket:
        issue = _load_json(a.issue_file) if a.issue_file else _jira(cfg).issue(a.ticket)
        declared = declared or dor.code_areas(issue, cfg.jira_fields) or []
        predicted = predicted or dor.field(issue, "risk_class", cfg.jira_fields) or None
        issue_type = ((issue.get("fields") or {}).get("issuetype") or {}).get("name")

    base_ref = gitdiff.merge_base(cfg.root, a.base, a.head)
    dict_globs = cfg.risk_map.get("dictionary", [])
    diffs = [
        dictionary.diff(gitdiff.show(cfg.root, base_ref, c.path), gitdiff.show(cfg.root, a.head, c.path))
        for c in changes if globs.match_any(c.path, dict_globs) and c.path.endswith((".yaml", ".yml"))
    ]
    eval_report = _load_json(a.eval_report) if a.eval_report and Path(a.eval_report).exists() else None
    review_report = _load_json(a.review_report) if a.review_report and Path(a.review_report).exists() else None

    branch = a.branch or os.environ.get("CHANGE_BRANCH") or _branch(cfg.root)
    key = a.ticket or overlap.current_ticket(branch)
    plan = _plan(cfg, a.plan, key, a.head)
    bugfix = testguard.is_bugfix_branch(branch) or (issue_type or "").lower() == "bug"
    added = gitdiff.added_files(cfg.root, a.base, a.head) if bugfix else None

    res = risk.classify(changes, cfg, declared, dictionary.merge(diffs) if diffs else None,
                        eval_report, predicted, plan=plan, review_report=review_report,
                        bugfix=bugfix, added=added)

    if a.format == "insights":
        print(json.dumps(insights_report(res), indent=2))
    else:
        _emit(res.to_dict(), a.format, risk.summary(res))
    if a.out:
        Path(a.out).write_text(json.dumps(res.to_dict(), indent=2, default=str))
    return 1 if res.failures else 0


def _plan(cfg, explicit: str | None, key: str | None, head: str) -> risk.Plan | None:
    """The ticket's plan as committed on the branch (plans/KEY.md), or an explicit file."""
    if explicit:
        return risk.parse_plan(explicit, Path(explicit).read_text()) if Path(explicit).exists() else None
    if not key:
        return None
    path = f"{cfg.plans_dir}/{key}.md"
    text = gitdiff.show(cfg.root, head, path)
    return risk.parse_plan(path, text) if text is not None else None


def insights_report(res: risk.RiskResult, gate_missing: list[str] | None = None) -> dict:
    """Bitbucket Data Center Code Insights report body (merge check: must PASS)."""
    missing = gate_missing if gate_missing is not None else res.failures
    need = res.required_approvals()
    details = "; ".join(missing) if missing else (
        "Low risk: merges automatically when green (Show). A sample is reviewed after merge."
        if res.level == "low" else "Approvals match the risk class.")
    return {
        "title": "ADLC harness gate",
        "reporter": "adlc-harness",
        "result": "FAIL" if missing else "PASS",
        "details": details[:2000],
        "data": [
            {"title": "Risk class", "type": "TEXT", "value": res.level.upper()},
            {"title": "Merge mode", "type": "TEXT", "value": res.merge_mode},
            {"title": "Lines counted", "type": "NUMBER", "value": res.lines_counted},
            {"title": "Files counted", "type": "NUMBER", "value": res.files_counted},
            {"title": "Approvals needed", "type": "NUMBER", "value": need["count"]},
            {"title": "Must include", "type": "TEXT",
             "value": ", ".join(need["roles"]).replace("_", " ") or "-"},
            {"title": "AI review", "type": "TEXT",
             "value": (f"{res.review['important']} Important, {res.review['nit']} nit"
                       if res.review is not None else "not run")},
            {"title": "Plan", "type": "TEXT",
             "value": (res.plan + (f" ({len(res.unplanned)} unplanned file(s))" if res.unplanned else ""))
             if res.plan else "none"},
        ],
    }


def review_annotations(review_report: dict) -> list[dict]:
    """AI review findings as Code Insights annotations (Important = HIGH, nit = LOW)."""
    out = []
    for f in review_report.get("findings", [])[:1000]:
        if not f.get("path"):
            continue
        sev = str(f.get("severity", "")).lower()
        note = {"path": f["path"], "message": f"[{f.get('pass', 'review')}] {f.get('text', '')}"[:2000],
                "severity": "HIGH" if sev == "important" else "LOW", "type": "CODE_SMELL"}
        if f.get("line"):
            note["line"] = int(f["line"])
        out.append(note)
    return out


def cmd_gate(a, cfg) -> int:
    data = _load_json(a.risk_json)
    res = risk.RiskResult(
        level=data["level"],
        reasons=[risk.Reason(**r) for r in data.get("reasons", [])],
        failures=data.get("failures", []),
        lines_counted=data.get("lines_counted", 0),
        files_counted=data.get("files_counted", 0),
        review=data.get("review"),
        plan=data.get("plan"),
        unplanned=data.get("unplanned", []),
    )
    approvers = [x for x in (a.approvers or "").split(",") if x]
    author = a.author
    bb = None
    if a.pr:
        bb = _bitbucket(cfg)
        pr = bb.pr(a.pr)
        approvers = bb.approvers(pr)
        author = author or bb.author(pr)
    ok, missing = risk.gate(res, approvers, cfg.roles, author=author,
                            require_review_for_show=cfg.require_review_for_show)
    report = insights_report(res, missing)
    if a.format == "insights":
        print(json.dumps(report, indent=2))
    else:
        _emit({"passes": ok, "missing": missing, "approvers": approvers}, a.format,
              ("PASS" if ok else "FAIL") + "".join(f"\n  - {m}" for m in missing))
    if bb and a.publish_commit:
        bb.put_insights_report(a.publish_commit, "adlc-harness-gate", report)
        if a.review_report and Path(a.review_report).exists():
            notes = review_annotations(_load_json(a.review_report))
            if notes:
                bb.put_insights_annotations(a.publish_commit, "adlc-harness-gate", notes)
    if bb and ok and a.merge_if_low and res.level == "low":
        bb.merge(a.pr, pr["version"])
        print(f"Merged PR {a.pr} (low risk, Show).")
    return 0 if ok else 1


# ---------- plan ----------

def cmd_plan(a, cfg) -> int:
    key = a.ticket or overlap.current_ticket(_branch(cfg.root))
    plan = _plan(cfg, a.file, key, "HEAD") if (a.file or key) else None
    if plan is None and key and not a.file:  # not committed yet: read the working tree
        path = cfg.root / cfg.plans_dir / f"{key}.md"
        plan = risk.parse_plan(str(path.relative_to(cfg.root)), path.read_text()) if path.exists() else None
    if plan is None:
        print(f"No plan found ({cfg.plans_dir}/{key or '<TICKET>'}.md). Use the plan-ticket skill.",
              file=sys.stderr)
        return 1
    _emit({"plan": plan.path, "files": plan.files, "problems": plan.problems}, a.format,
          f"{plan.path}: OK ({len(plan.files)} file entries)" if not plan.problems
          else f"{plan.path}: INCOMPLETE" + "".join(f"\n  - {p}" for p in plan.problems))
    return 0 if not plan.problems else 1


# ---------- hooks ----------

def cmd_hook(a, cfg) -> int:
    from .hookrun import run
    return run(a.name)


def cmd_testguard(a, cfg) -> int:
    reason = testguard.check(cfg.root, a.path, a.branch or _branch(cfg.root))
    _emit({"allowed": reason is None, "reason": reason, "mode": testguard.mode()}, a.format,
          "Allowed." if reason is None else reason)
    return 0


# ---------- Definition of Ready ----------

def cmd_dor(a, cfg) -> int:
    issue = _load_json(a.issue_file) if a.issue_file else _jira(cfg).issue(a.ticket)
    est = estimate.settings(cfg.estimate)
    bug = dor.issue_type(issue) == "bug"
    who = "developer" if bug else estimate.executor_of(issue, cfg.jira_fields, est)
    # Agent-track tickets skip grooming, so they need no estimate: the DoR is the go signal.
    problems = dor.check(issue, cfg.jira_fields,
                         require_estimate=bool(est["required_for_dor"]) and who == "developer")
    key = issue.get("key", a.ticket or "issue")
    track = ("agent track: an agent picks it up now, no grooming" if who == "agent"
             else "developer track: groom, estimate, plan into a sprint")
    _emit({"key": key, "ready": not problems, "problems": problems, "executor": who}, a.format,
          f"{key}: READY ({track})" if not problems
          else f"{key}: NOT READY ({track})" + "".join(f"\n  - {p}" for p in problems))
    return 0 if not problems else 1


# ---------- estimate ----------

ESTIMATE_FIELDS = ["summary", "status", "issuetype", "timeoriginalestimate", "timespent",
                   "aggregatetimespent", "resolutiondate", "timetracking"]


def _issues(a, cfg, jql: str, fields: list[str], expand: str | None = None) -> list[dict]:
    if a.issues_file:
        data = _load_json(a.issues_file)
        return data.get("issues", data) if isinstance(data, dict) else data
    if cfg.jira.get("project") and "project" not in jql.lower():
        jql = f"project = {cfg.jira['project']} AND ({jql})"
    return _jira(cfg).search(jql, fields, limit=a.limit, expand=expand)


def cmd_estimate(a, cfg) -> int:
    s = estimate.settings(cfg.estimate)
    fm = cfg.jira_fields
    jira_fields = ESTIMATE_FIELDS + ["assignee"] + [fm.get(n, n) for n in ("risk_class", "estimate_drivers", "executor")]

    if a.action == "calibrate":
        issues = _issues(a, cfg, a.jql or "statusCategory = Done AND resolved >= -90d", jira_fields, "changelog")
        res = estimate.calibrate(estimate.samples(issues, fm, s, cfg.roles.get("agents", [])), s)
        _emit(res, a.format, estimate.calibration_summary(res))
        return 0

    if a.action == "sprint":
        if not (a.issues_file or a.jql):
            print("sprint needs --jql (e.g. 'sprint in openSprints()') or --issues-file", file=sys.stderr)
            return 2
        res = estimate.sprint_load(_issues(a, cfg, a.jql or "", jira_fields), fm, s,
                                   a.dev_hours, a.review_hours)
        _emit(res, a.format, estimate.sprint_summary(res))
        return 1 if res["warnings"] else 0

    # ticket estimate
    issue = None
    if a.issue_file or a.ticket:
        issue = _load_json(a.issue_file) if a.issue_file else _jira(cfg).issue(a.ticket)
    risk_class = a.risk_class or (dor.field(issue, "risk_class", fm) if issue else "")
    drivers = a.drivers if a.drivers is not None else (estimate.drivers_of(issue, fm) if issue else [])
    if not risk_class:
        print("No risk class: pass --risk-class or set the ticket's predicted risk class first.", file=sys.stderr)
        return 2
    try:
        est = estimate.compute(risk_class, drivers, a.unfamiliar, a.external_wait_days, a.team_hours, s)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    _emit(est.to_dict(), a.format,
          estimate.summary(est, s))
    if a.write:
        if not a.ticket:
            print("--write needs --ticket", file=sys.stderr)
            return 2
        extra = {}
        if "estimate_drivers" in fm:
            extra[fm["estimate_drivers"]] = ", ".join(est.drivers)
        if "executor" in fm:
            extra[fm["executor"]] = {"value": est.executor.title()}
        _jira(cfg).set_original_estimate(a.ticket, est.jira_original_estimate, extra)
        print(f"Wrote original estimate {est.jira_original_estimate} on {a.ticket}.")
    return 0


# ---------- data dictionary ----------

def cmd_dict(a, cfg) -> int:
    if a.action == "validate":
        errors = dictionary.validate_dir(cfg.root, cfg.dictionary_dir)
        _emit({"valid": not errors, "errors": errors}, a.format,
              "Dictionary valid." if not errors else "Dictionary errors:" + "".join(f"\n  - {e}" for e in errors))
        return 0 if not errors else 1
    changes = gitdiff.changed_files(cfg.root, a.base, "HEAD")
    base_ref = gitdiff.merge_base(cfg.root, a.base, "HEAD")
    diffs = {
        c.path: dictionary.diff(gitdiff.show(cfg.root, base_ref, c.path), gitdiff.show(cfg.root, "HEAD", c.path))
        for c in changes if globs.match_any(c.path, cfg.risk_map.get("dictionary", []))
    }
    merged = dictionary.merge(list(diffs.values()))
    text = (f"added: {merged.added}\nremoved: {merged.removed}\n"
            f"contract changed: {merged.contract_changed}\nmetadata changed: {merged.metadata_changed}")
    _emit(merged.__dict__, a.format, text)
    return 0


# ---------- overlap and claims ----------

def cmd_overlap(a, cfg) -> int:
    me = a.ticket or overlap.current_ticket(_branch(cfg.root))
    mine = a.areas
    tickets = _load_json(a.tickets_file) if a.tickets_file else None
    if not mine:
        issue = _load_json(a.issue_file) if a.issue_file else _jira(cfg).issue(me)
        mine = dor.code_areas(issue, cfg.jira_fields)
    if not mine:
        print("No code areas declared: declare them on the ticket first.", file=sys.stderr)
        return 2
    if tickets is None:
        tickets = _jira(cfg).in_progress_with_areas()
    prs = _load_json(a.prs_file) if a.prs_file else (None if a.no_prs else _open_prs(cfg))
    found = overlap.find_overlaps(mine, tickets, prs, me)
    lines = [f"{o.kind} {o.other} ({o.owner or 'unassigned'}): {', '.join(o.shared)}" for o in found]
    _emit([o.__dict__ for o in found], a.format,
          "No overlap found." if not found else "Possible overlaps:\n  " + "\n  ".join(lines))
    return 0  # v1 alerts, it does not block


def _open_prs(cfg) -> dict[str, dict]:
    bb = _bitbucket(cfg)
    out = {}
    for pr in bb.open_prs():
        out[f"PR-{pr['id']}"] = {
            "files": bb.pr_files(pr["id"]),
            "owner": pr.get("author", {}).get("user", {}).get("name", ""),
            "ticket": overlap.current_ticket(pr.get("fromRef", {}).get("displayId", "") + " " + pr.get("title", "")),
        }
    return out


def cmd_claims(a, cfg) -> int:
    if a.action == "refresh":
        tickets = _load_json(a.tickets_file) if a.tickets_file else _jira(cfg).in_progress_with_areas()
        if not a.include_todo:
            todo = {"to do", "open", "backlog", "selected for development", "ready"}
            tickets = {k: v for k, v in tickets.items() if v.get("status", "").lower() not in todo}
        path = overlap.write_claims(cfg.root, tickets)
        print(f"{len(tickets)} claims written to {path.relative_to(cfg.root)}")
        return 0
    me = a.me or overlap.current_ticket(_branch(cfg.root))
    hits = overlap.claimed_by_others(cfg.root, a.path, me)
    out = [{"ticket": t, "owner": o, "area": ar} for t, o, ar in hits]
    _emit(out, a.format, "No claim." if not hits else "\n".join(
        f"{a.path} is claimed by {t} ({o or 'unassigned'}) via '{ar}'" for t, o, ar in hits))
    return 0


# ---------- project page ----------

def cmd_page(a, cfg) -> int:
    text = Path(a.file).read_text() if a.file else _confluence(cfg).page_storage(a.page_id)
    problems = page.check(page.parse(text), a.gate)
    _emit({"gate": a.gate, "passes": not problems, "problems": problems}, a.format,
          f"{a.gate.upper()}: PASS" if not problems else f"{a.gate.upper()}: FAIL" + "".join(f"\n  - {p}" for p in problems))
    return 0 if not problems else 1


# ---------- templates ----------

TEMPLATES = Path(__file__).resolve().parent / "templates"


def cmd_template(a, cfg) -> int:
    names = sorted(p.stem if not p.name.endswith(".example.yaml") else p.name[:-5] for p in TEMPLATES.iterdir())
    if not a.name:
        print("Templates (print one with `adlc template NAME`, or copy with --to PATH):")
        for n in names:
            print(f"  {n}")
        return 0
    matches = [p for p in TEMPLATES.iterdir() if p.name == a.name or p.name.rsplit(".", 1)[0] == a.name]
    if not matches:
        print(f"No template '{a.name}'. Available: {', '.join(names)}", file=sys.stderr)
        return 2
    text = matches[0].read_text()
    if a.to:
        dest = Path(a.to)
        if dest.exists() and not a.force:
            print(f"{dest} exists; use --force to overwrite.", file=sys.stderr)
            return 2
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)
        print(f"Wrote {dest}")
    else:
        print(text, end="")
    return 0


# ---------- clients ----------

def _jira(cfg):
    from .clients import Jira
    return Jira(cfg)


def _bitbucket(cfg):
    from .clients import Bitbucket
    return Bitbucket(cfg)


def _confluence(cfg):
    from .clients import Confluence
    return Confluence(cfg)


# ---------- parser ----------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="adlc", description=__doc__)
    p.add_argument("--root", help="product repo root (default: nearest adlc.yaml or git root)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def fmt(sp, extra=()):
        sp.add_argument("--format", choices=("text", "json", *extra), default="text")

    s = sub.add_parser("risk", help="classify the current branch's changes (G3)")
    s.add_argument("--base", default=os.environ.get("ADLC_BASE", "origin/main"))
    s.add_argument("--head", default="HEAD")
    s.add_argument("--ticket", help="Jira key: read declared code areas and predicted class")
    s.add_argument("--issue-file", help="Jira issue JSON instead of --ticket")
    s.add_argument("--declared", action="append", help="declared code area glob (repeatable)")
    s.add_argument("--predicted", choices=risk.LEVELS)
    s.add_argument("--eval-report", help="JSON with regression_pass_rate and capability_delta")
    s.add_argument("--review-report", help="AI review JSON (REVIEW.md passes); Important findings raise the class")
    s.add_argument("--plan", help="plan file (default: plans/<TICKET>.md as committed on --head)")
    s.add_argument("--branch", help="branch name (default: CHANGE_BRANCH or the current branch)")
    s.add_argument("--out", help="also write the JSON result here (for `adlc gate`)")
    fmt(s, ("insights",))
    s.set_defaults(fn=cmd_risk)

    s = sub.add_parser("gate", help="do the approvals match the risk class? (G3 merge check)")
    s.add_argument("--risk-json", required=True)
    s.add_argument("--approvers", help="comma-separated usernames (or use --pr)")
    s.add_argument("--pr", type=int, help="Bitbucket PR id: read approvers and author from it")
    s.add_argument("--author", help="PR author (default: read from --pr); agent accounts need a human approval")
    s.add_argument("--review-report", help="AI review JSON: findings posted as Code Insights annotations")
    s.add_argument("--publish-commit", help="post the Code Insights report on this commit")
    s.add_argument("--merge-if-low", action="store_true", help="merge the PR when low risk and passing")
    fmt(s, ("insights",))
    s.set_defaults(fn=cmd_gate)

    s = sub.add_parser("plan", help="check the ticket's plan (plans/<TICKET>.md) has the required sections")
    s.add_argument("action", choices=("check",))
    s.add_argument("--ticket")
    s.add_argument("--file")
    fmt(s)
    s.set_defaults(fn=cmd_plan)

    s = sub.add_parser("hook", help="run a Claude Code PreToolUse check on the event read from stdin")
    s.add_argument("name", choices=("claims", "tests"))
    s.set_defaults(fn=cmd_hook)

    s = sub.add_parser("testguard", help="may this file be edited on this branch? (bug fixes protect tests)")
    s.add_argument("action", choices=("check",))
    s.add_argument("path")
    s.add_argument("--branch")
    fmt(s)
    s.set_defaults(fn=cmd_testguard)

    s = sub.add_parser("dor", help="Definition of Ready on a Jira ticket (G2)")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--ticket")
    g.add_argument("--issue-file")
    fmt(s)
    s.set_defaults(fn=cmd_dor)

    s = sub.add_parser("estimate", help="time estimate for a ticket, sprint load, calibration from done tickets")
    s.add_argument("action", nargs="?", choices=("ticket", "sprint", "calibrate"), default="ticket")
    s.add_argument("--ticket")
    s.add_argument("--issue-file", help="offline: one Jira issue as JSON")
    s.add_argument("--risk-class", choices=("low", "medium", "high"), help="default: the ticket's predicted class")
    s.add_argument("--drivers", nargs="*", help="evals, data, integration, migration, ui (default: from the ticket)")
    s.add_argument("--unfamiliar", action="store_true", help="code the squad or the agent's context does not know well")
    s.add_argument("--external-wait-days", type=float, default=0.0, help="waiting on another team (access, API)")
    s.add_argument("--team-hours", type=float, help="the team's gut estimate, challenged against the model")
    s.add_argument("--write", action="store_true", help="write the P50 as the Jira original estimate")
    s.add_argument("--jql", help="sprint / calibrate: which tickets")
    s.add_argument("--issues-file", help="offline: Jira search result (or a list of issues) as JSON")
    s.add_argument("--limit", type=int, default=500)
    s.add_argument("--dev-hours", type=float, help="sprint: developer capacity in hours")
    s.add_argument("--review-hours", type=float, help="sprint: reviewer capacity in hours")
    fmt(s)
    s.set_defaults(fn=cmd_estimate)

    s = sub.add_parser("dict", help="data dictionary: validate, or diff against a base")
    s.add_argument("action", choices=("validate", "diff"))
    s.add_argument("--base", default=os.environ.get("ADLC_BASE", "origin/main"))
    fmt(s)
    s.set_defaults(fn=cmd_dict)

    s = sub.add_parser("overlap", help="other tickets and open PRs touching the same code")
    s.add_argument("--ticket")
    s.add_argument("--issue-file")
    s.add_argument("--areas", nargs="*", help="code areas to check instead of the ticket's")
    s.add_argument("--tickets-file", help="offline: JSON key -> {areas, owner}")
    s.add_argument("--prs-file", help="offline: JSON id -> {files, owner, ticket}")
    s.add_argument("--no-prs", action="store_true")
    fmt(s)
    s.set_defaults(fn=cmd_overlap)

    s = sub.add_parser("claims", help="file claims of In Progress tickets (read by editing hooks)")
    s.add_argument("action", choices=("refresh", "check"))
    s.add_argument("path", nargs="?")
    s.add_argument("--me", help="your ticket key (default: from the branch name)")
    s.add_argument("--tickets-file")
    s.add_argument("--include-todo", action="store_true")
    fmt(s)
    s.set_defaults(fn=cmd_claims)

    s = sub.add_parser("page", help="check the project Confluence page at G0, G1 or G4")
    s.add_argument("action", choices=("check",))
    s.add_argument("--gate", choices=("g0", "g1", "g4"), required=True)
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--page-id")
    g.add_argument("--file")
    fmt(s)
    s.set_defaults(fn=cmd_page)

    s = sub.add_parser("template", help="print or copy a template (Confluence page, tickets, dictionary, config)")
    s.add_argument("name", nargs="?")
    s.add_argument("--to", help="write it to this path instead of printing")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_template)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "claims" and args.action == "check" and not args.path:
        print("claims check needs a file path", file=sys.stderr)
        return 2
    cfg = config_mod.load(Path(args.root) if args.root else None)
    try:
        return args.fn(args, cfg)
    except subprocess.CalledProcessError as exc:
        print(f"git failed: {exc.stderr.strip()}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
