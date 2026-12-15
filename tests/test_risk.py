from harness import config, gitdiff, risk
from harness.dictionary import DictDiff


ANY_PLAN = risk.Plan("plans/ABC-1.md", ["**"])


def _classify(repo, **kw):
    cfg = config.load(repo.root)
    kw.setdefault("plan", ANY_PLAN)
    return risk.classify(gitdiff.changed_files(repo.root, "main"), cfg, **kw)


def test_small_tested_fix_is_low(repo):
    repo.write("src/app/core.py", "def f():\n    return 2\n")
    repo.write("tests/test_core.py", "def test_f():\n    assert True\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/app/**", "tests/**"])
    assert res.level == "low", risk.summary(res)
    assert res.merge_mode == "show"
    assert res.required_approvals() == {"count": 0, "roles": []}


def test_docs_only_is_low(repo):
    repo.write("docs/guide.md", "hello\n" * 50)
    repo.commit()
    assert _classify(repo, declared_areas=["docs/**"]).level == "low"


def test_source_without_tests_is_medium(repo):
    repo.write("src/app/core.py", "def f():\n    return 3\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/**"])
    assert res.level == "medium"
    assert any("without any test" in r.text for r in res.reasons)


def test_size_thresholds_exclude_tests_and_generated(repo):
    repo.write("src/app/big.py", "x = 1\n" * 150)
    repo.write("tests/test_big.py", "y = 1\n" * 1000)
    repo.write("uv.lock", "z\n" * 5000)
    repo.commit()
    res = _classify(repo, declared_areas=["src/**", "tests/**", "uv.lock"])
    assert res.lines_counted == 150
    assert res.level == "medium"


def test_over_400_lines_is_high(repo):
    repo.write("src/app/huge.py", "x = 1\n" * 401)
    repo.write("tests/test_huge.py", "pass\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/**", "tests/**"])
    assert res.level == "high"
    assert any("split the ticket" in r.text for r in res.reasons)


def test_outside_declared_areas_is_high(repo):
    repo.write("src/other/thing.py", "x = 1\n")
    repo.write("tests/test_thing.py", "pass\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/app/**"])
    assert res.level == "high"
    assert any("declared code areas" in r.text for r in res.reasons)


def test_prompt_change_needs_eval_owner_and_eval_report(repo):
    repo.write("src/app/prompts/system.md", "You are a helpful agent.\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/app/**"])
    assert res.level == "high"
    assert "prompt, agent or eval change without an eval report" in res.failures
    need = res.required_approvals()
    assert need["roles"] == ["lead_data_scientist"] and need["count"] == 2

    ok = _classify(repo, declared_areas=["src/app/**"],
                   eval_report={"regression_pass_rate": 1.0, "capability_delta": 0.0})
    assert not ok.failures


def test_eval_regression_fails_build(repo):
    repo.write("src/app/agent.py", "root_agent = None\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/app/**"],
                    eval_report={"regression_pass_rate": 0.9, "capability_delta": -0.05})
    assert any("regression evals" in f for f in res.failures)


def test_mixed_code_and_prompt_needs_both_roles(repo):
    repo.write("src/app/prompts/p.md", "x\n")
    repo.write("Jenkinsfile", "pipeline {}\n")
    repo.commit()
    res = _classify(repo, declared_areas=["src/**", "Jenkinsfile"], eval_report={"regression_pass_rate": 1})
    assert set(res.required_approvals()["roles"]) == {"tech_lead", "lead_data_scientist"}


def test_dictionary_contract_change_is_high(repo):
    repo.write("docs/x.md", "x\n")
    repo.commit()
    res = _classify(repo, declared_areas=["docs/**"],
                    dict_diff=DictDiff(contract_changed=["customer_segment"]))
    assert res.level == "high"


def test_predicted_mismatch_flagged(repo):
    repo.write("Jenkinsfile", "pipeline {}\n")
    repo.commit()
    res = _classify(repo, declared_areas=["Jenkinsfile"], predicted="low")
    assert res.predicted_mismatch


def test_gate_checks_approvals_by_role(repo):
    repo.write("Jenkinsfile", "pipeline {}\n")
    repo.commit()
    res = _classify(repo, declared_areas=["Jenkinsfile"])
    roles = {"tech_lead": ["tl"], "lead_data_scientist": ["lds"]}
    ok, missing = risk.gate(res, ["dev1"], roles)
    assert not ok and len(missing) == 2
    ok, missing = risk.gate(res, ["dev1", "tl"], roles)
    assert ok, missing


PLAN = """# Plan: ABC-1

## Files that change
- `Jenkinsfile`
- src/app/core.py

## Order of work
1. Pipeline.

## Risks
None.

## Proof
CI runs.
"""


def test_cli_risk_and_gate_end_to_end(repo, tmp_path, capsys):
    import json
    from harness.cli import main

    repo.write("Jenkinsfile", "pipeline {}\n")
    repo.write("plans/ABC-1.md", PLAN)
    repo.commit()
    repo.write("adlc.yaml", "roles:\n  tech_lead: [tl]\n")
    out = tmp_path / "risk.json"
    rc = main(["--root", str(repo.root), "risk", "--base", "main", "--declared", "Jenkinsfile",
               "--out", str(out), "--format", "json"])
    assert rc == 0
    assert json.loads(out.read_text())["level"] == "high"
    capsys.readouterr()
    assert main(["--root", str(repo.root), "gate", "--risk-json", str(out), "--approvers", "dev1"]) == 1
    capsys.readouterr()
    assert main(["--root", str(repo.root), "gate", "--risk-json", str(out), "--approvers", "dev1,tl",
                 "--format", "insights"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["result"] == "PASS" and report["data"][0]["value"] == "HIGH"
