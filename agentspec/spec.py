"""Parse Markdown agent specs (YAML-ish frontmatter + prompt body).

Works on any directory of Markdown agent specs, not only one library's layout:
files are discovered recursively, and frontmatter keys may contain hyphens.
"""
from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# Fields the agent-spec ecosystem actually uses; anything else is worth a look.
KNOWN_KEYS = {
    "name", "description", "tools", "color", "emoji", "vibe", "model", "author",
    "services", "tags", "category", "division", "version", "temperature", "max_tokens",
    "allowed-tools", "permissions", "enabled",
}

# File names that sit next to specs in real repositories but are not specs.
# Matched on the stem plus "_"/"-" suffixes (README_zh.md, CONTRIBUTING_zh-CN.md),
# never as a plain prefix: "security-architect.md" is a spec, not a doc.
DOC_STEMS_PREFIX = ("readme", "contributing", "changelog", "license", "code_of_conduct")
DOC_STEMS_EXACT = ("security", "support", "index", "agents")

# Documentation trees that sit inside agent repositories but hold no specs.
# A repository whose own specs live in one of these can be pointed at directly.
DEFAULT_EXCLUDE_DIRS = (
    "examples",
    "docs",
    "playbooks",
    "runbooks",
    "coordination",
    "templates",
    "scripts",
    "assets",
    "node_modules",
)

FRONTMATTER_KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$")


def _text(value) -> str:
    return "" if value is None else str(value).strip()


def _parse_frontmatter(raw: str) -> tuple[dict, str | None]:
    """Parse frontmatter as YAML.

    Real spec libraries use nested lists and folded multi-line descriptions, which a
    line-based reader mangles. When the YAML is invalid, a lenient one-key-per-line
    fallback keeps the rest of the library lintable, and the file still reports a
    PARSE finding unless that fallback recovered a name or description.
    """
    try:
        data = yaml.safe_load(raw) or {}
        if not isinstance(data, dict):
            raise ValueError("frontmatter is not a key/value mapping")
        return {str(k): v for k, v in data.items()}, None
    except Exception as exc:  # noqa: BLE001 - any YAML error means "try the fallback"
        first_line = str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__
        fallback: dict = {}
        for line in raw.splitlines():
            m = FRONTMATTER_KEY.match(line)
            if m:
                fallback[m.group(1)] = m.group(2).strip().strip('"').strip("'")
        recovered = bool(fallback.get("name") or fallback.get("description"))
        return fallback, None if recovered else f"invalid YAML frontmatter: {first_line}"


@dataclass
class AgentSpec:
    path: Path
    name: str = ""
    description: str = ""
    frontmatter: dict = field(default_factory=dict)
    body: str = ""
    headings: list = field(default_factory=list)
    word_count: int = 0
    parse_error: str | None = None

    @property
    def division(self) -> str:
        return self.path.parent.name

    @property
    def rel_id(self) -> str:
        """Stable label for reports and task files: <parent dir>/<file name>."""
        return f"{self.division}/{self.path.name}"

    def search_text(self) -> str:
        """Text used for retrieval: identity fields + the first body paragraphs."""
        first = "\n".join(self.body.split("\n\n")[1:4])[:600]
        return f"{self.name}. {self.description} {_text(self.frontmatter.get('vibe'))} {first}".strip()


def parse_spec(path: Path) -> AgentSpec:
    spec = AgentSpec(path=path)
    text = path.read_text(encoding="utf-8-sig")  # tolerate a UTF-8 BOM
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.startswith("---"):
        spec.parse_error = "missing frontmatter block"
        spec.body = text
        return spec
    end = text.find("\n---", 3)
    if end == -1:
        spec.parse_error = "unterminated frontmatter block"
        spec.body = text
        return spec
    fm_raw = text[3:end].strip()
    spec.body = text[end + 4 :].strip()
    spec.frontmatter, spec.parse_error = _parse_frontmatter(fm_raw)
    spec.name = _text(spec.frontmatter.get("name"))
    spec.description = _text(spec.frontmatter.get("description"))
    spec.headings = [l.strip("# ").strip() for l in spec.body.splitlines() if l.startswith("#")]
    spec.word_count = len(re.findall(r"\w+", spec.body))
    return spec


def is_doc_file(path: Path) -> bool:
    stem = path.stem.lower()
    if stem in DOC_STEMS_EXACT:
        return True
    return any(stem == n or stem.startswith(n + "_") or stem.startswith(n + "-") for n in DOC_STEMS_PREFIX)


def load_specs(root: Path, exclude: tuple[str, ...] = ()) -> list[AgentSpec]:
    """Load every Markdown file under root (any depth), minus docs and excluded globs.

    A flat directory of specs works as well as a division/spec.md tree. Hidden
    directories (.github, .venv, ...) are skipped. `exclude` entries match either
    the path relative to root ("docs/*.md") or the bare file name ("README.md").
    """
    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(f"specs directory not found: {root}")
    patterns = tuple(p.lower() for p in exclude)
    specs: list[AgentSpec] = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        dirs = [part.lower() for part in rel.parts[:-1]]
        if any(part.startswith(".") or part in DEFAULT_EXCLUDE_DIRS for part in dirs):
            continue
        if is_doc_file(path):
            continue
        rel_lower = rel.as_posix().lower()
        if any(fnmatch.fnmatch(rel_lower, pat) or fnmatch.fnmatch(path.name.lower(), pat) for pat in patterns):
            continue
        specs.append(parse_spec(path))
    return specs
