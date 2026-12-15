"""v0.2 checks from the AI-native SDLC playbook: plan, AI review, separation of duties, protected tests."""

import json
import subprocess

from harness import config, gitdiff, hooks, risk, testguard

PLAN = """# Plan: ABC-1

## Files that change
- `src/app/core.py`
- tests/**

## Order of work
1. Change f.

## Risks
None.

## Proof
tests/test_core.py passes.
"""


def _classify(repo, base="main", **kw):
    return risk.classify(gitdiff.changed_files(repo.root, base), config.load(repo.root), **kw)


# ---------- plan.md ----------

def test_medium_without_plan_fails_low_does_not(repo):
    repo.write("src/app/core.py", "def f():\n    return 3\n")  # no tests: medium
    repo.commit()
    res = _classify(repo, declared_areas=["src/**"])
    assert res.level == "medium"
    assert any("needs a committed plan" in f for f in res.failures)

    repo.write("tests/test_core.py", "def test_f():\n    pass\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/**", "tests/**"])
    assert res.level == "low" and not res.failures


def test_plan_can_be_optional(repo):
    repo.write("adlc.yaml", "risk:\n  require_plan_above_low: false\n")
    repo.write("src/app/core.py", "def f():\n    return 3\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/**", "adlc.yaml"])
    assert not any("plan" in f for f in res.failures)


def test_parse_plan_and_unplanned_files(repo):
    plan = risk.parse_plan("plans/ABC-1.md", PLAN)
    assert plan.files == ["src/app/core.py", "tests/**"] and not plan.problems
    repo.write("src/app/core.py", "def f():\n    return 2\n")
    repo.write("src/app/extra.py", "x = 1\n")
    repo.write("tests/test_core.py", "pass\n")
    repo.write("plans/ABC-1.md", "x\n" * 500)  # plans are never counted
    repo.commit()
    res = _classify(repo, declared_areas=["src/**", "tests/**"], plan=plan)
    assert res.unplanned == ["src/app/extra.py"]
    assert res.lines_counted < 10
    assert any("not in plans/ABC-1.md" in w for w in res.warnings)


def test_incomplete_plan_is_reported():
    plan = risk.parse_plan("plans/X-1.md", "# Plan\n\n## Files that change\n\n## Risks\nnone\n")
    assert "no files listed under '## Files that change'" in plan.problems
    assert "missing section '## Proof'" in plan.problems


# ---------- AI review and Show ----------

def _low(repo):
    repo.write("src/app/core.py", "def f():\n    return 2\n")
    repo.write("tests/test_core.py", "pass\n")
    repo.commit()


def test_important_finding_raises_low_to_medium(repo):
    _low(repo)
    review = {"findings": [{"pass": "security", "severity": "Important", "path": "src/app/core.py",
                            "line": 2, "text": "PII logged"}, {"severity": "nit", "text": "naming"}]}
    res = _classify(repo, declared_areas=["src/**", "tests/**"], review_report=review)
    assert res.review == {"important": 1, "nit": 1}
    assert res.level == "medium"


def test_show_needs_a_clean_ai_review(repo):
    _low(repo)
    res = _classify(repo, declared_areas=["src/**", "tests/**"])
    ok, missing = risk.gate(res, [], {})
    assert not ok and "no AI review report" in missing[0]
    ok, _ = risk.gate(res, ["dev2"], {})  # a human approval also does it
    assert ok
    res = _classify(repo, declared_areas=["src/**", "tests/**"], review_report={"important": 0, "nit": 2})
    assert res.level == "low"
    ok, missing = risk.gate(res, [], {})
    assert ok, missing
    assert risk.gate(_classify(repo, declared_areas=["src/**", "tests/**"]), [], {},
                     require_review_for_show=False)[0]


def test_agents_never_count_as_approvers(repo):
    _low(repo)
    res = _classify(repo, declared_areas=["src/**", "tests/**"], review_report={"important": 0})
    roles = {"agents": ["svc-claude"], "tech_lead": ["tl"]}
    ok, missing = risk.gate(res, [], roles, author="svc-claude")
    assert not ok and "agent account" in missing[0]
    assert not risk.gate(res, ["svc-claude"], roles, author="svc-claude")[0]
    assert risk.gate(res, ["dev2"], roles, author="svc-claude")[0]

    repo.write("Jenkinsfile", "pipeline {}\n")
    repo.commit()
    high = _classify(repo, declared_areas=["src/**", "tests/**", "Jenkinsfile"],
                     plan=risk.Plan("p", ["**"]))
    ok, missing = risk.gate(high, ["tl", "svc-claude"], roles)
    assert not ok and "2 approval(s) needed, 1 present" in missing


# ---------- protect the check ----------

def test_bugfix_changing_existing_test_is_medium(repo):
    repo.write("tests/test_core.py", "def test_f():\n    assert f() == 1\n")
    repo.commit("existing test")
    subprocess.run(["git", "-C", str(repo.root), "branch", "-f", "main", "HEAD"], check=True)
    repo.branch("bugfix/ABC-2-fix")
    repo.write("src/app/core.py", "def f():\n    return 2\n")
    repo.write("tests/test_core.py", "def test_f():\n    assert f() == 2\n")
    repo.write("tests/test_new.py", "def test_bug():\n    pass\n")
    repo.commit()
    added = gitdiff.added_files(repo.root, "main")
    assert added == {"tests/test_new.py"}
    res = _classify(repo, declared_areas=["src/**", "tests/**"], bugfix=True, added=added)
    assert res.level == "medium"
    assert [r.path for r in res.reasons] == ["tests/test_core.py"]


def test_testguard_blocks_committed_tests_on_bugfix_branches(repo):
    repo.write("tests/test_core.py", "def test_f():\n    pass\n")
    repo.commit()
    root = repo.root
    assert testguard.check(root, "tests/test_core.py", "feature/ABC-1-test") is None
    assert "Fix the code, not the test" in testguard.check(root, str(root / "tests/test_core.py"),
                                                           "bugfix/ABC-2-x")
    assert testguard.check(root, "tests/test_brand_new.py", "bugfix/ABC-2-x") is None
    assert testguard.check(root, "src/app/core.py", "bugfix/ABC-2-x") is None


def test_hook_output_for_test_guard(repo, monkeypatch):
    repo.write("tests/test_core.py", "def test_f():\n    pass\n")
    repo.commit()
    repo.branch("bugfix/ABC-3-y")
    event = {"cwd": str(repo.root), "tool_name": "Edit",
             "tool_input": {"file_path": str(repo.root / "tests/test_core.py")}}
    out = hooks.tests(event)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    monkeypatch.setenv("ADLC_TEST_GUARD", "ask")
    assert hooks.tests(event)["hookSpecificOutput"]["permissionDecision"] == "ask"
    monkeypatch.setenv("ADLC_TEST_GUARD", "off")
    assert hooks.tests(event) is None


def test_plugin_hook_script_runs_standalone(repo):
    from pathlib import Path
    script = Path(__file__).resolve().parents[1] / "hooks/test_guard.py"
    repo.write("tests/test_core.py", "pass\n")
    repo.commit()
    repo.branch("bugfix/ABC-4-z")
    event = {"cwd": str(repo.root), "tool_input": {"file_path": "tests/test_core.py"}}
    out = subprocess.run(["python3", str(script)], input=json.dumps(event), capture_output=True,
                         text=True, cwd=repo.root, check=True).stdout
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


# ---------- CLI ----------

def test_cli_plan_check_and_risk_with_review(repo, tmp_path, capsys):
    from harness.cli import main

    repo.write("plans/ABC-1.md", PLAN)
    repo.write("src/app/core.py", "def f():\n    return 2\n")
    repo.write("tests/test_core.py", "pass\n")
    repo.commit()
    assert main(["--root", str(repo.root), "plan", "check"]) == 0
    review = tmp_path / "review.json"
    review.write_text(json.dumps({"findings": [{"severity": "important", "path": "src/app/core.py",
                                                "line": 1, "pass": "bugs", "text": "off by one"}]}))
    out = tmp_path / "risk.json"
    rc = main(["--root", str(repo.root), "risk", "--base", "main", "--declared", "src/**",
               "--declared", "tests/**", "--review-report", str(review), "--out", str(out)])
    assert rc == 0
    data = json.loads(out.read_text())
    assert data["level"] == "medium" and data["plan"] == "plans/ABC-1.md" and data["unplanned"] == []
    capsys.readouterr()
    assert main(["--root", str(repo.root), "gate", "--risk-json", str(out), "--approvers", "dev2",
                 "--format", "insights"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert {"title": "AI review", "type": "TEXT", "value": "1 Important, 0 nit"} in report["data"]

    from harness.cli import review_annotations
    notes = review_annotations(json.loads(review.read_text()))
    assert notes[0]["severity"] == "HIGH" and notes[0]["line"] == 1
