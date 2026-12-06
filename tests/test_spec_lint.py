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
