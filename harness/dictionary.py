"""Data dictionary: one YAML file per domain, validated in CI.

Each file holds a list of datapoints (or a mapping with a `datapoints` list).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REQUIRED = ("name", "definition", "type", "input_source", "golden_source", "owner", "pii", "status")
VALUE_RULES = ("admissible_values", "range", "pattern")
TYPES = {"string", "integer", "float", "decimal", "boolean", "date", "datetime", "enum", "json", "array"}
STATUSES = {"confirmed", "hypothesis"}
# Keys whose change alters the contract with producers or consumers.
CONTRACT_KEYS = ("type", "admissible_values", "range", "pattern", "nullable", "unit")


@dataclass
class DictDiff:
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    contract_changed: list[str] = field(default_factory=list)
    metadata_changed: list[str] = field(default_factory=list)

    @property
    def breaks_contract(self) -> bool:
        return bool(self.removed or self.contract_changed)


def parse(text: str | None) -> list[dict[str, Any]]:
    if not text:
        return []
    data = yaml.safe_load(text) or []
    if isinstance(data, dict):
        data = data.get("datapoints", [])
    if not isinstance(data, list):
        raise ValueError("dictionary file must hold a list of datapoints")
    return [d for d in data if isinstance(d, dict)]


def validate_entries(entries: list[dict[str, Any]], source: str = "") -> list[str]:
    errors, seen = [], set()
    where = f"{source}: " if source else ""
    for i, e in enumerate(entries):
        name = e.get("name") or f"entry #{i + 1}"
        for key in REQUIRED:
            if key not in e or e[key] in (None, ""):
                errors.append(f"{where}{name}: missing '{key}'")
        if not any(k in e for k in VALUE_RULES):
            errors.append(f"{where}{name}: needs one of {', '.join(VALUE_RULES)} (admissible values)")
        if e.get("type") and e["type"] not in TYPES:
            errors.append(f"{where}{name}: unknown type '{e['type']}'")
        if e.get("status") and e["status"] not in STATUSES:
            errors.append(f"{where}{name}: status must be confirmed or hypothesis")
        if e.get("status") == "hypothesis" and not e.get("hypothesis_id"):
            errors.append(f"{where}{name}: status hypothesis needs a hypothesis_id (H-xx in the project log)")
        if "pii" in e and not isinstance(e["pii"], bool):
            errors.append(f"{where}{name}: pii must be true or false")
        if name in seen:
            errors.append(f"{where}{name}: duplicate datapoint name")
        seen.add(name)
    return errors


def validate_dir(root: Path, rel_dir: str) -> list[str]:
    folder = root / rel_dir
    if not folder.exists():
        return []
    errors = []
    for f in sorted(folder.rglob("*.y*ml")):
        try:
            errors += validate_entries(parse(f.read_text()), str(f.relative_to(root)))
        except (ValueError, yaml.YAMLError) as exc:
            errors.append(f"{f.relative_to(root)}: {exc}")
    return errors


def diff(base_text: str | None, head_text: str | None) -> DictDiff:
    base = {e.get("name"): e for e in parse(base_text)}
    head = {e.get("name"): e for e in parse(head_text)}
    d = DictDiff()
    for name in head.keys() - base.keys():
        d.added.append(name)
    for name in base.keys() - head.keys():
        d.removed.append(name)
    for name in head.keys() & base.keys():
        b, h = base[name], head[name]
        if any(b.get(k) != h.get(k) for k in CONTRACT_KEYS):
            d.contract_changed.append(name)
        elif b != h:
            d.metadata_changed.append(name)
    for lst in (d.added, d.removed, d.contract_changed, d.metadata_changed):
        lst.sort()
    return d


def merge(diffs: list[DictDiff]) -> DictDiff:
    out = DictDiff()
    for d in diffs:
        out.added += d.added
        out.removed += d.removed
        out.contract_changed += d.contract_changed
        out.metadata_changed += d.metadata_changed
    return out
