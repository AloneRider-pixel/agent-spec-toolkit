"""Parse agency-agents style Markdown agent specs (YAML-ish frontmatter + prompt body)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

KNOWN_KEYS = {"name", "description", "tools", "color", "emoji", "vibe", "model", "author"}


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

    def search_text(self) -> str:
        """Text used for retrieval: identity fields + the first body paragraphs."""
        first = "\n".join(self.body.split("\n\n")[1:4])[:600]
        return f"{self.name}. {self.description} {self.frontmatter.get('vibe', '')} {first}".strip()


def parse_spec(path: Path) -> AgentSpec:
    spec = AgentSpec(path=path)
    text = path.read_text(encoding="utf-8")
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
    for line in fm_raw.splitlines():
        m = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
        if not m:
            if line.strip():
                spec.parse_error = f"unparseable frontmatter line: {line.strip()[:40]}"
            continue
        spec.frontmatter[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    spec.name = spec.frontmatter.get("name", "")
    spec.description = spec.frontmatter.get("description", "")
    spec.headings = [l.strip("# ").strip() for l in spec.body.splitlines() if l.startswith("#")]
    spec.word_count = len(re.findall(r"\w+", spec.body))
    return spec


def load_specs(root: Path) -> list[AgentSpec]:
    return [parse_spec(p) for p in sorted(root.glob("*/*.md"))]
