import json

import pytest

from harness import cli, dor, estimate

FIELDS = {"risk_class": "cf6", "estimate_drivers": "cf10"}


def test_low_risk_ticket():
    e = estimate.compute("low")
    assert e.dev_hours_p50 == 2.0 and e.dev_hours_p85 == 3.0 and e.dev_budget_hours == 3.0
    assert e.review_hours == 0 and e.lead_time_days_p50 == 0.4 and not e.warnings
    assert e.jira_original_estimate == "2h"
    assert "Show" in estimate.summary(e)


def test_high_risk_with_drivers_and_unfamiliar_code():
    e = estimate.compute("high", ["evals", "data"], unfamiliar=True)
    assert e.phases == {"plan": 2.0, "build": 7.5, "data": 2.0, "evals": 3.0}
    assert e.dev_hours_p50 == 14.5 and e.review_hours == 3.0
    assert any("not atomic" in w for w in e.warnings)
    assert e.lead_time_days_p50 == round(14.5 / 5 + 1.0, 1)


def test_class_sets_the_range():
    lo, med, hi = (estimate.compute(c) for c in ("low", "medium", "high"))
    assert lo.dev_hours_p85 <= lo.dev_budget_hours < med.dev_hours_p50 * 2 <= hi.dev_budget_hours
    assert lo.dev_hours_p50 < med.dev_hours_p50 < hi.dev_hours_p50


def test_warnings_on_inconsistent_risk_class():
    e = estimate.compute("low", ["evals"])
    joined = " ".join(e.warnings)
    assert "check the risk class" in joined and "predict high" in joined


def test_team_estimate_is_challenged():
    assert "over 2x" in estimate.compute("low", team_hours=16).challenge
    assert "under half" in estimate.compute("high", team_hours=2).challenge
    assert estimate.compute("medium", team_hours=8).challenge is None


def test_config_overrides_and_unknown_driver():
    s = estimate.settings({"dev_hours": {"low": {"build": 1.0}}, "focus_hours_per_day": 4})
    e = estimate.compute("low", cfg=s)
    assert e.dev_hours_p50 == 1.5 and s["dev_hours"]["low"]["plan"] == 0.5
    with pytest.raises(ValueError):
        estimate.compute("low", ["magic"])
    with pytest.raises(ValueError):
        estimate.compute("huge")


def _done(key, rc, est_h, spent_h=None, start="2026-12-07T09:00:00.000+0100",
          review="2026-12-07T13:30:00.000+0100", end="2026-12-08T09:00:00.000+0100"):
    f = {"cf6": {"value": rc}, "timeoriginalestimate": int(est_h * 3600), "resolutiondate": end}
    if spent_h:
        f["timespent"] = int(spent_h * 3600)
    hist = [{"created": start, "items": [{"field": "status", "toString": "In Progress"}]}]
    if review:
        hist.append({"created": review, "items": [{"field": "status", "toString": "In Review"}]})
    return {"key": key, "fields": f, "changelog": {"histories": hist}}


def test_working_hours_skip_nights_and_weekends():
    start = estimate._parse_ts("2026-12-11T16:00:00.000+0000")   # Friday
    end = estimate._parse_ts("2026-12-14T11:00:00.000+0000")     # Monday
    assert estimate.working_hours(start, end) == pytest.approx(4.0)


def test_actual_dev_time_until_review():
    s = estimate.settings(None)
    # 4.5 working hours to In Review = 2.5 focus hours (5 of 9)
    hours, basis = estimate.actual_dev_hours(_done("A-1", "low", 2), s)
    assert basis == "elapsed" and hours == pytest.approx(2.5)
    # no review status: until resolution (a full 9h day = 5h)
    hours, _ = estimate.actual_dev_hours(_done("A-2", "low", 2, review=None), s)
    assert hours == pytest.approx(5.0)
    assert estimate.actual_dev_hours(_done("A-3", "low", 2, spent_h=1.5), s) == (1.5, "logged")


def test_calibrate_lists_over_budget_and_suggests_values():
    s = estimate.settings(None)
    issues = [_done(f"A-{i}", "low", 2.0, spent_h=4.0) for i in range(6)]
    issues.append(_done("B-1", "medium", 4.0, spent_h=4.0))
    res = estimate.calibrate(estimate.samples(issues, FIELDS, s), s)
    low = res["classes"]["low"]
    assert low["actual_dev_hours_median"] == 4.0 and low["over_budget"] == 1.0 and low["median_ratio"] == 2.0
    assert len(res["over_budget"]) == 6
    assert res["suggested"]["dev_hours"]["low"] == {"plan": 1.0, "build": 3.0}
    assert "medium" not in res["suggested"]["dev_hours"]
    text = estimate.calibration_summary(res)
    assert "Over budget" in text and "Suggested adlc.yaml values" in text


def test_sprint_review_bottleneck():
    s = estimate.settings(None)
    issues = [_done("A-1", "high", 10), _done("A-2", "medium", 5.5), _done("A-3", "low", 2.5),
              {"key": "A-4", "fields": {}}]
    res = estimate.sprint_load(issues, FIELDS, s, dev_hours=40, review_hours=3)
    # the low ticket goes to the agent: 0.25h check + 30% x 2.5h hand-back = 1.0h
    assert res["dev_hours"] == 16.5 and res["review_hours"] == 4.5
    assert res["by_executor"] == {"agent": 1, "developer": 2}
    assert res["unestimated"] == ["A-4"]
    assert any("reviewer capacity" in w for w in res["warnings"])


def test_dor_requires_estimate_when_asked():
    issue = {"fields": {"summary": "x", "issuetype": {"name": "Bug"}}}
    assert not any("estimate" in p for p in dor.check(issue, {}, require_estimate=True))  # bugs exempt
    story = {"fields": {"summary": "x", "issuetype": {"name": "Story"}}}
    assert any("Time estimate" in p for p in dor.check(story, {}, require_estimate=True))
    story["fields"]["timeoriginalestimate"] = 3600
    assert not any("Time estimate" in p for p in dor.check(story, {}, require_estimate=True))


def test_cli_ticket_from_issue_file(tmp_path, capsys):
    (tmp_path / "adlc.yaml").write_text("jira:\n  fields:\n    risk_class: cf6\n    estimate_drivers: cf10\n")
    f = tmp_path / "issue.json"
    f.write_text(json.dumps({"key": "A-1", "fields": {"cf6": {"value": "Medium"}, "cf10": "data, ui"}}))
    rc = cli.main(["--root", str(tmp_path), "estimate", "--issue-file", str(f), "--format", "json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["drivers"] == ["data", "ui"] and out["dev_hours_p50"] == 7.5


def test_executor_routing():
    assert estimate.compute("low").executor == "agent"
    assert estimate.compute("low").human_hours == 0.9  # 0.25h check + 30% x 2h hand-back
    assert estimate.compute("low", ["data"]).executor == "developer"
    assert estimate.compute("low", unfamiliar=True).executor == "developer"
    assert estimate.compute("medium").executor == "developer"
    off = estimate.settings({"agent": {"enabled": False}})
    assert estimate.compute("low", cfg=off).executor == "developer"
    assert "AGENT" in estimate.summary(estimate.compute("low"))


def test_too_long_for_a_sprint():
    s = estimate.settings({"sprint_days": 2})
    e = estimate.compute("high", ["data"], external_wait_days=1, cfg=s)
    assert any("sprint" in w for w in e.warnings)


def test_calibrate_agent_fallback_rate():
    s = estimate.settings(None)
    issues = []
    for i in range(5):
        x = _done(f"A-{i}", "low", 2.0)
        x["fields"]["assignee"] = {"name": "svc-claude" if i < 4 else "jdoe"}
        issues.append(x)
    res = estimate.calibrate(estimate.samples(issues, FIELDS, s, ["svc-claude"]), s)
    assert res["agent"] == {"tickets": 5, "handed_back": 1, "fallback_rate": 0.2, "handed_back_keys": ["A-4"]}
    assert res["suggested"]["agent"] == {"fallback_rate": 0.2}
    assert res["classes"]["low"]["measured"] == 1   # only the human-built one counts for dev time


def test_cli_dor_agent_ticket_needs_no_estimate(tmp_path, capsys):
    (tmp_path / "adlc.yaml").write_text("jira:\n  fields:\n    risk_class: cf6\n")
    story = {"key": "A-1", "fields": {
        "summary": "x", "issuetype": {"name": "Story"},
        "description": "As a user, I want x, so that y.", "acceptance_criteria": "Given a, when b, then c.",
        "test_plan": "unit", "data_points": "none", "code_areas": "src/x/**", "overlap_check": "none",
        "cf6": {"value": "Low"}, "dor_confirmed_by": "Jane"}}
    f = tmp_path / "i.json"
    f.write_text(json.dumps(story))
    assert cli.main(["--root", str(tmp_path), "dor", "--issue-file", str(f)]) == 0
    assert "agent track" in capsys.readouterr().out
    story["fields"]["cf6"] = {"value": "Medium"}
    f.write_text(json.dumps(story))
    assert cli.main(["--root", str(tmp_path), "dor", "--issue-file", str(f)]) == 1
    out = capsys.readouterr().out
    assert "Time estimate is empty" in out
