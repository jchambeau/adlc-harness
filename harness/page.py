"""Parse the project Confluence page and check it at G0, G1 and G4.

Accepts Confluence storage format (XHTML, as the REST API or MCP returns it)
or a Markdown export. The page must follow templates/confluence-project-page.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

# Section headings as they appear in the template, matched case-insensitively by prefix.
SECTIONS = {
    "problem": "problem and users",
    "prior_art": "prior art",
    "as_is": "as-is or target",
    "value": "expected value",
    "stakeholders": "stakeholders",
    "mockup": "mock-up and feedback",
    "dod": "definition of done",
    "epics": "epics",
    "data": "data",
    "risks": "risks and dependencies",
    "hypotheses": "hypotheses",
    "prod": "target production setup",
}
GATE_SECTIONS = {
    "g0": ["problem", "prior_art", "as_is", "value", "stakeholders"],
    "g1": ["problem", "prior_art", "as_is", "value", "stakeholders", "mockup", "dod", "epics",
           "data", "risks", "hypotheses", "prod"],
    "g4": ["dod", "risks", "hypotheses", "prod"],
}
PLACEHOLDER = re.compile(r"^\s*(tbd|todo|n/?a|\?|-|…|\.\.\.)?\s*$", re.I)
HYPOTHESIS_DONE = {"confirmed", "closed", "replaced"}
RISK_DONE = {"closed", "mitigated", "accepted"}


@dataclass
class Section:
    title: str
    text: str = ""
    tables: list[list[dict[str, str]]] = field(default_factory=list)


@dataclass
class Page:
    sections: list[Section]

    def find(self, key: str) -> Section | None:
        prefix = SECTIONS[key]
        for s in self.sections:
            if s.title.lower().strip(" :").startswith(prefix):
                return s
        return None


# ---------- parsing ----------

def parse(text: str) -> Page:
    return _parse_html(text) if re.search(r"<(h[1-6]|table|p)\b", text, re.I) else _parse_markdown(text)


def _parse_markdown(text: str) -> Page:
    sections, cur, buf = [], Section("(top)"), []

    def flush_table() -> None:
        rows = [r for r in buf if not re.match(r"^\|?\s*:?-{3,}", r.strip())]
        if rows:
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            header = [h.lower() for h in cells[0]]
            cur.tables.append([dict(zip(header, r)) for r in cells[1:]])
        buf.clear()

    for line in text.splitlines():
        if line.strip().startswith("|"):
            buf.append(line)
            continue
        if buf:
            flush_table()
        m = re.match(r"^\s*#{1,6}\s+(.*)$", line) or re.match(r"^\s*\d+\.\s+\*\*(.+?)\*\*", line)
        if m:
            sections.append(cur)
            cur = Section(re.sub(r"[*_`]", "", m.group(1)).strip())
            rest = line[m.end():].strip()
            if rest:
                cur.text += rest + "\n"
        elif not line.lstrip().startswith(">"):  # blockquotes are template guidance
            cur.text += line + "\n"
    if buf:
        flush_table()
    sections.append(cur)
    return Page(sections)


class _HTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.sections = [Section("(top)")]
        self.in_heading = False
        self.heading = ""
        self.table: list[list[str]] | None = None
        self.row: list[str] | None = None
        self.cell: str | None = None
        self.quote = 0

    def handle_starttag(self, tag, attrs):
        if tag == "blockquote":
            self.quote += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self.in_heading, self.heading = True, ""
        elif tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = ""

    def handle_endtag(self, tag):
        if tag == "blockquote":
            self.quote = max(0, self.quote - 1)
        elif re.fullmatch(r"h[1-6]", tag) and self.in_heading:
            self.in_heading = False
            self.sections.append(Section(self.heading.strip()))
        elif tag in ("td", "th") and self.row is not None and self.cell is not None:
            self.row.append(self.cell.strip())
            self.cell = None
        elif tag == "tr" and self.table is not None and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            if self.table:
                header = [h.lower() for h in self.table[0]]
                self.sections[-1].tables.append([dict(zip(header, r)) for r in self.table[1:]])
            self.table = None
        elif tag in ("p", "li", "br"):
            self._text("\n")

    def handle_data(self, data):
        if self.in_heading:
            self.heading += data
        elif self.cell is not None:
            self.cell += data
        else:
            self._text(data)

    def _text(self, s):
        if self.table is None and not self.quote:
            self.sections[-1].text += s


def _parse_html(text: str) -> Page:
    p = _HTML()
    p.feed(text)
    return Page(p.sections)


# ---------- checks ----------

def _col(row: dict[str, str], *names: str) -> str:
    for k, v in row.items():
        if any(k.startswith(n) for n in names):
            return v or ""
    return ""


def _filled(s: str) -> bool:
    return not PLACEHOLDER.match(s or "")


def _row_filled(row: dict[str, str]) -> bool:
    return sum(_filled(v) for v in row.values()) >= 2


def _table_filled(sec: Section) -> bool:
    return any(_row_filled(r) for t in sec.tables for r in t)


def check(page: Page, gate: str) -> list[str]:
    gate = gate.lower()
    problems = []
    for key in GATE_SECTIONS[gate]:
        sec = page.find(key)
        if sec is None:
            problems.append(f"missing section: {SECTIONS[key]}")
        elif not _table_filled(sec) and not _filled(sec.text.strip()):
            problems.append(f"empty section: {SECTIONS[key]}")

    if gate == "g1":
        mock = page.find("mockup")
        if mock and "sign-off" not in mock.text.lower() and "signed off" not in mock.text.lower():
            problems.append("mock-up section has no recorded SME sign-off")
        problems += _check_metrics(page)
    if gate == "g4":
        problems += _check_metrics(page, need_actual=False)
        problems += open_hypotheses(page)
        problems += open_risks(page)
    return problems


def _check_metrics(page: Page, need_actual: bool = False) -> list[str]:
    dod = page.find("dod")
    if dod is None:
        return []
    tables = [t for t in dod.tables if t and any(k.startswith("metric") for k in t[0])]
    if not tables:
        return ["definition of done has no metrics table (metric, baseline, target, how measured)"]
    out = []
    rows = [r for r in tables[0] if any(_filled(v) for v in r.values())]
    if not rows:
        return ["definition of done metrics table is empty"]
    for row in rows:
        name = _col(row, "metric") or "(unnamed metric)"
        for col in ("baseline", "target", "how measured"):
            if not _filled(_col(row, col)):
                out.append(f"metric '{name}': '{col}' is empty")
    return out


def open_hypotheses(page: Page) -> list[str]:
    sec = page.find("hypotheses")
    rows = [r for t in (sec.tables if sec else []) for r in t]
    return [
        f"hypothesis {_col(r, 'id') or '?'} still {(_col(r, 'status') or 'open').lower()}: {_col(r, 'assumption')}"
        for r in rows
        if _row_filled(r) and _col(r, "status").strip().lower() not in HYPOTHESIS_DONE
    ]


def open_risks(page: Page) -> list[str]:
    sec = page.find("risks")
    rows = [r for t in (sec.tables if sec else []) for r in t]
    return [
        f"{(_col(r, 'type') or 'risk').lower()} {_col(r, 'id') or '?'} still "
        f"{(_col(r, 'status') or 'open').lower()} (close it or have the sponsor accept it): {_col(r, 'description')}"
        for r in rows
        if _row_filled(r) and _col(r, "status").strip().lower() not in RISK_DONE
    ]
