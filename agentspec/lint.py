"""Deterministic quality checks for agent specs. Each rule has a code and a reason."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .spec import AgentSpec

MIN_DESCRIPTION_WORDS = 8
MIN_BODY_WORDS = 300
RULES_HEADING = re.compile(r"rule|must follow|boundar|constraint|never", re.I)
DELIVERABLE_HEADING = re.compile(r"deliverable|success metric|output|what you (ship|produce)|results", re.I)
PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|lorem ipsum|placeholder)\b", re.I)


@dataclass
class Finding:
    code: str
    severity: str  # "error" | "warn"
    message: str


def lint_spec(spec: AgentSpec) -> list[Finding]:
    f: list[Finding] = []
    if spec.parse_error:
        f.append(Finding("PARSE", "error", spec.parse_error))
    if not spec.name:
        f.append(Finding("NAME_MISSING", "error", "frontmatter has no name"))
    if not spec.description:
        f.append(Finding("DESC_MISSING", "error", "frontmatter has no description"))
    elif len(spec.description.split()) < MIN_DESCRIPTION_WORDS:
        f.append(Finding("DESC_SHORT", "warn", f"description has {len(spec.description.split())} words (< {MIN_DESCRIPTION_WORDS}); routing and UIs depend on it"))
    if spec.word_count < MIN_BODY_WORDS:
        f.append(Finding("BODY_THIN", "warn", f"body has {spec.word_count} words (< {MIN_BODY_WORDS}); thin specs give the model little to follow"))
    heads = " | ".join(spec.headings)
    if not RULES_HEADING.search(heads):
        f.append(Finding("NO_RULES", "warn", "no rules/boundaries section; nothing tells the agent what it must refuse"))
    if not DELIVERABLE_HEADING.search(heads):
        f.append(Finding("NO_DELIVERABLES", "warn", "no deliverables/success-metrics section; 'production-ready' claims stay uncheckable"))
    if PLACEHOLDER.search(spec.body):
        f.append(Finding("PLACEHOLDER", "error", "placeholder text left in the spec body"))
    unknown = set(spec.frontmatter) - {"name", "description", "tools", "color", "emoji", "vibe", "model", "author"}
    if unknown:
        f.append(Finding("FM_UNKNOWN_KEYS", "warn", f"unknown frontmatter keys: {', '.join(sorted(unknown))}"))
    return f


def lint_all(specs: list[AgentSpec]) -> dict:
    """Lint every spec; also catch duplicate names across the library."""
    per_spec = {str(s.path): lint_spec(s) for s in specs}
    seen: dict[str, str] = {}
    for s in specs:
        key = s.name.strip().lower()
        if key and key in seen and seen[key] != str(s.path):
            per_spec[str(s.path)].append(Finding("DUP_NAME", "warn", f"name also used by {seen[key]}"))
        elif key:
            seen[key] = str(s.path)
    return per_spec
