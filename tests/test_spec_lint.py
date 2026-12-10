from pathlib import Path

from agentspec.spec import load_specs, parse_spec
from agentspec.lint import lint_all, lint_spec

FIX = Path(__file__).parent / "fixtures"


def test_parse_real_spec():
    spec = parse_spec(FIX / "engineering-rag-pipeline-engineer.md")
    assert spec.name == "RAG Pipeline Engineer"
    assert len(spec.description.split()) > 8
    assert spec.word_count > 300
    assert spec.parse_error is None
    assert any("Rules" in h for h in spec.headings)


def test_real_spec_has_no_error_findings():
    findings = lint_spec(parse_spec(FIX / "engineering-rag-pipeline-engineer.md"))
    assert [f for f in findings if f.severity == "error"] == []


def test_broken_specs_flagged():
    specs = load_specs(FIX)
    findings = lint_all(specs)
    codes = {f.code for fs in findings.values() for f in fs}
    assert "PARSE" in codes          # no frontmatter
    assert "NAME_MISSING" in codes
    assert "DESC_SHORT" in codes     # "Too short"
    assert "BODY_THIN" in codes
    assert "PLACEHOLDER" in codes    # TODO
    assert "NO_RULES" in codes
    assert "NO_DELIVERABLES" in codes


def test_duplicate_names_detected():
    a = parse_spec(FIX / "engineering-rag-pipeline-engineer.md")
    b = parse_spec(FIX / "engineering-rag-pipeline-engineer.md")
    b.path = FIX / "copy-of-rag.md"  # same name, different file
    findings = lint_all([a, b])
    assert any(f.code == "DUP_NAME" for fs in findings.values() for f in fs)


# --- loader: any spec layout, not just one library's division/spec.md tree ---
import shutil

SPEC = FIX / "engineering-rag-pipeline-engineer.md"


def test_flat_directory_loads(tmp_path):
    shutil.copy(SPEC, tmp_path / "rag.md")
    specs = load_specs(tmp_path)
    assert [s.path.name for s in specs] == ["rag.md"]


def test_nested_layout_loads(tmp_path):
    deep = tmp_path / "agents" / "engineering" / "backend"
    deep.mkdir(parents=True)
    shutil.copy(SPEC, deep / "rag.md")
    assert [s.rel_id for s in load_specs(tmp_path)] == ["backend/rag.md"]


def test_readme_next_to_specs_is_skipped(tmp_path):
    shutil.copy(SPEC, tmp_path / "a.md")
    (tmp_path / "README.md").write_text("# not a spec\n")
    assert [s.path.name for s in load_specs(tmp_path)] == ["a.md"]


def test_exclude_glob(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    shutil.copy(SPEC, docs / "x.md")
    shutil.copy(SPEC, tmp_path / "keep.md")
    assert [s.path.name for s in load_specs(tmp_path, exclude=("docs/*.md",))] == ["keep.md"]


def test_missing_directory_raises(tmp_path):
    import pytest

    with pytest.raises(FileNotFoundError):
        load_specs(tmp_path / "nope")


def test_hyphenated_frontmatter_key(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("---\nname: X\nallowed-tools: Read, Grep\n---\n# Rules\nbody\n", encoding="utf-8")
    spec = parse_spec(p)
    assert spec.parse_error is None
    assert spec.frontmatter["allowed-tools"] == "Read, Grep"


def test_bom_and_crlf_frontmatter(tmp_path):
    p = tmp_path / "a.md"
    p.write_bytes("\ufeff---\r\nname: X\r\ndescription: y\r\n---\r\nbody\r\n".encode("utf-8"))
    spec = parse_spec(p)
    assert spec.parse_error is None
    assert spec.name == "X"


# --- frontmatter: real libraries use nested lists and folded multi-line strings ---
def test_nested_list_frontmatter_parses(tmp_path):
    p = tmp_path / "a.md"
    p.write_text(
        "---\nname: Carousel Engine\ndescription: Generates carousels.\ncolor: \"#FF0050\"\n"
        "services:\n  - name: Gemini API\n    url: https://example.com\n    tier: free\n---\n# Rules\nbody\n",
        encoding="utf-8",
    )
    spec = parse_spec(p)
    assert spec.parse_error is None
    assert spec.name == "Carousel Engine"
    assert spec.frontmatter["services"][0]["tier"] == "free"


def test_folded_multiline_description_parses(tmp_path):
    p = tmp_path / "a.md"
    p.write_text(
        "---\nname:        Clinical Evidence Agent\ndescription: Evidence standards for agents\n"
        "             operating in healthcare contexts, spanning many words here.\nvibe: Evidence first.\n---\n# Rules\nbody\n",
        encoding="utf-8",
    )
    spec = parse_spec(p)
    assert spec.parse_error is None
    assert len(spec.description.split()) > 8
    assert "healthcare" in spec.description


def test_invalid_yaml_with_recoverable_name_does_not_raise(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("---\nname: Broken: colon\ndescription: [unclosed\n---\nbody\n", encoding="utf-8")
    spec = parse_spec(p)  # must not raise; lenient fallback recovers the name
    assert spec.name


def test_invalid_yaml_without_recoverable_fields_reports_parse(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("---\n- just\n- a list\n---\nbody\n", encoding="utf-8")
    assert "invalid YAML frontmatter" in (parse_spec(p).parse_error or "")


# --- PLACEHOLDER must mean a marker, not the word appearing in prose ---
import pytest


@pytest.mark.parametrize(
    "line,flagged",
    [
        ("TODO: write this later.", True),
        ("- TBD", True),
        ("| TBD | Guest endorsement |", True),
        ("lorem ipsum dolor sit amet", True),
        ("<!-- TODO add examples -->", True),
        ("No debug output, no TODO in production code paths", False),
        ("Mark values `[PLACEHOLDER]` until playtested", False),
        ("TMS quirks: placeholder mangling and ICU gaps", False),
    ],
)
def test_placeholder_rule_matches_markers_not_prose(tmp_path, line, flagged):
    p = tmp_path / "a.md"
    p.write_text(
        "---\nname: X\ndescription: a description long enough to pass the word check\n---\n"
        f"# Rules\n{line}\n" + "word " * 320,
        encoding="utf-8",
    )
    codes = {f.code for f in lint_spec(parse_spec(p))}
    assert ("PLACEHOLDER" in codes) is flagged
