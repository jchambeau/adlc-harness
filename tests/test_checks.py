from pathlib import Path

import yaml

from harness import dictionary, dor, overlap, page
from harness.globs import match

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {"acceptance_criteria": "cf1", "test_plan": "cf2", "data_points": "cf3", "code_areas": "cf4",
          "overlap_check": "cf5", "risk_class": "cf6", "dor_confirmed_by": "cf7",
          "repro_steps": "cf8", "expected_behaviour": "cf9"}


# ---------- globs ----------

def test_globs():
    assert match(".claude/skills/x/SKILL.md", ".claude/**")
    assert match("agent.py", "**/agent.py") and match("src/a/agent.py", "**/agent.py")
    assert match("docs/a/b.md", "docs") and not match("src/docs.py", "docs")


# ---------- dictionary ----------

def test_example_dictionary_is_valid():
    text = (ROOT / "harness/templates/data-dictionary.example.yaml").read_text()
    assert dictionary.validate_entries(dictionary.parse(text)) == []


def test_dictionary_errors():
    errs = dictionary.validate_entries([{"name": "x", "type": "weird", "status": "hypothesis"}])
    joined = " ".join(errs)
    assert "missing 'definition'" in joined and "unknown type" in joined
    assert "hypothesis_id" in joined and "admissible values" in joined


def test_dictionary_diff():
    base = yaml.safe_dump([{"name": "a", "type": "string", "owner": "x"}, {"name": "b", "type": "integer"}])
    head = yaml.safe_dump([{"name": "a", "type": "string", "owner": "y"}, {"name": "c", "type": "date"}])
    d = dictionary.diff(base, head)
    assert d.added == ["c"] and d.removed == ["b"] and d.metadata_changed == ["a"]
    assert d.breaks_contract
    d2 = dictionary.diff(base, yaml.safe_dump([{"name": "a", "type": "integer"}, {"name": "b", "type": "integer"}]))
    assert d2.contract_changed == ["a"]


# ---------- Definition of Ready ----------

def _story(**over):
    f = {"summary": "Score loan applications", "issuetype": {"name": "Story"},
         "description": "As a credit analyst, I want a score, so that I triage faster.",
         "cf1": "Given an application, when scored, then a value in [0,1] is returned.",
         "cf2": "Unit tests on scorer; eval cases in evals/scoring.", "cf3": "loan_amount",
         "cf4": "src/app/scoring/**\ntests/scoring/**", "cf5": "No overlap (checked 2026-12-06)",
         "cf6": {"value": "Low"}, "cf7": {"displayName": "Jane Doe"}}
    f.update(over)
    return {"key": "ABC-1", "fields": f}


def test_ready_story():
    assert dor.check(_story(), FIELDS) == []
    assert dor.code_areas(_story(), FIELDS) == ["src/app/scoring/**", "tests/scoring/**"]


def test_story_missing_fields_and_gwt():
    problems = dor.check(_story(cf1="It should work", cf7=None, description="Do the thing"), FIELDS)
    text = " ".join(problems)
    assert "Given / When / Then" in text and "DoR confirmed" in text and "user need" in text


def test_bug_lighter_dor():
    bug = {"key": "ABC-2", "fields": {"summary": "Crash on empty input", "issuetype": {"name": "Bug"},
                                      "cf8": "Send empty body", "cf9": "400 error", "cf4": "src/app/api.py",
                                      "cf5": "ABC-7 touches same file: sequenced"}}
    assert dor.check(bug, FIELDS) == []
    bug["fields"]["cf4"] = ""
    assert "Code areas is empty" in dor.check(bug, FIELDS)


# ---------- overlap and claims ----------

def test_overlap_by_code_location():
    tickets = {"ABC-7": {"areas": ["src/app/api.py"], "owner": "bob"},
               "ABC-8": {"areas": ["src/other/**"], "owner": "eve"},
               "ABC-9": {"areas": ["src/app/**"], "owner": "kim"}}
    prs = {"PR-3": {"files": ["src/app/api.py", "README.md"], "owner": "bob", "ticket": "ABC-7"}}
    found = overlap.find_overlaps(["src/app/api.py"], tickets, prs, me="ABC-1")
    assert {o.other for o in found} == {"ABC-7", "ABC-9", "PR-3"}


def test_claims_roundtrip(tmp_path):
    overlap.write_claims(tmp_path, {"ABC-7": {"areas": ["src/app/api.py"], "owner": "bob"},
                                    "ABC-1": {"areas": ["src/app/**"], "owner": "me"}})
    hits = overlap.claimed_by_others(tmp_path, str(tmp_path / "src/app/api.py"), me="ABC-1")
    assert hits == [("ABC-7", "bob", "src/app/api.py")]
    assert overlap.claimed_by_others(tmp_path, "src/app/other.py", me="ABC-1") == []
    assert (tmp_path / ".adlc/.gitignore").read_text() == "*\n"


def test_ticket_from_branch():
    assert overlap.current_ticket("bugfix/ABC-123-null-check") == "ABC-123"
    assert overlap.current_ticket("main") is None


# ---------- project page ----------

def test_blank_template_fails_every_gate():
    p = page.parse((ROOT / "harness/templates/confluence-project-page.md").read_text())
    g0 = page.check(p, "g0")
    assert len(g0) == 5 and all(x.startswith("empty section") for x in g0), g0
    g1 = page.check(p, "g1")
    assert any("sign-off" in x for x in g1) and any("metrics table is empty" in x for x in g1)
    assert page.check(p, "g4")


def test_open_rows_fail_g4():
    p = page.parse(FILLED.replace("| Confirmed |", "| Open |"))
    assert page.check(p, "g4") == ["hypothesis H-01 still open: xls on S3"]


FILLED = """
## Definition of done
| Metric | Baseline | Target | How measured |
| --- | --- | --- | --- |
| Triage time | 3 days | 4 hours | Jira timestamps |
## Risks and dependencies log
| ID | Type | Description | Impact | Owner | Mitigation | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-01 | Dependency | CRM API access | High | TL | Granted | Closed |
## Hypotheses log
| ID | Assumption made to move forward | Prod reality to confirm | Owner | Confirm by | Status |
| --- | --- | --- | --- | --- | --- |
| H-01 | xls on S3 | Loan system feed | DC | G4 | Confirmed |
## Target production setup
Prod on the bank's GCP landing zone.
"""


def test_filled_page_passes_g4():
    assert page.check(page.parse(FILLED), "g4") == []


def test_confluence_storage_format():
    html = ("<h2>Hypotheses log</h2><table><tr><th>ID</th><th>Assumption made to move forward</th>"
            "<th>Status</th></tr><tr><td>H-02</td><td>Mock API</td><td>Open</td></tr></table>")
    assert page.open_hypotheses(page.parse(html)) == ["hypothesis H-02 still open: Mock API"]


# ---------- templates and CLI ----------

def test_risk_map_template_matches_defaults():
    from harness.config import DEFAULT_RISK_MAP
    loaded = yaml.safe_load((ROOT / "harness/templates/risk-map.example.yaml").read_text())
    assert loaded == DEFAULT_RISK_MAP


def test_every_skill_has_frontmatter():
    import re
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) == 11
    for s in skills:
        head = s.read_text().split("---")[1]
        meta = yaml.safe_load(head)
        assert meta["name"] == s.parent.name
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", meta["name"])
        assert 50 < len(meta["description"]) < 1024
