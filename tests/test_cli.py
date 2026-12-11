"""CLI behaviour: exit-code gate, report formats, and a lint run with no retrieval deps."""
import json
import subprocess
import sys
from pathlib import Path

from agentspec.cli import main

FIX = Path(__file__).parent / "fixtures"


def test_lint_fails_on_errors_by_default(capsys):
    assert main(["lint", str(FIX)]) == 1
    capsys.readouterr()


def test_fail_on_never_always_passes(capsys):
    assert main(["lint", str(FIX), "--fail-on", "never"]) == 0
    capsys.readouterr()


def test_fail_on_warn_catches_warning_only_libraries(tmp_path, capsys):
    # A spec with no frontmatter-name defects but a missing rules section: warnings only.
    (tmp_path / "s.md").write_text(
        "---\nname: S\ndescription: a description long enough to pass the word check here\n---\n"
        + "word " * 320,
        encoding="utf-8",
    )
    assert main(["lint", str(tmp_path), "--fail-on", "error"]) == 0
    assert main(["lint", str(tmp_path), "--fail-on", "warn"]) == 1
    capsys.readouterr()


def test_json_report_shape(capsys):
    assert main(["lint", str(FIX), "--format", "json", "--fail-on", "never"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["specs"] == 3
    assert report["errors"] > 0 and report["warnings"] > 0
    assert report["passed"] is True
    assert any("broken-no-frontmatter.md" in path for path in report["findings"])


def test_github_annotation_format(capsys):
    main(["lint", str(FIX), "--format", "github", "--fail-on", "never"])
    out = capsys.readouterr().out
    assert out.startswith("::error file=")
    assert "title=PARSE::missing frontmatter block" in out
    assert "::warning file=" in out


def test_out_writes_json_report(tmp_path, capsys):
    out = tmp_path / "lint.json"
    main(["lint", str(FIX), "--out", str(out), "--fail-on", "never"])
    assert json.loads(out.read_text())["specs"] == 3
    capsys.readouterr()


def test_version_flag(capsys):
    import pytest

    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "agentspec" in capsys.readouterr().out


def test_lint_imports_no_retrieval_or_llm_modules():
    """`pipx install agent-spec-toolkit` must not pull numpy/fastembed for lint."""
    script = (
        "import sys; from agentspec.cli import main;"
        f"main(['lint', {str(FIX)!r}, '--fail-on', 'never']);"
        "print(sorted(m for m in sys.modules if m.split('.')[0] in "
        "{'numpy', 'fastembed', 'rank_bm25', 'openai', 'langchain_openai'}))"
    )
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True)
    assert proc.stdout.strip().splitlines()[-1] == "[]"
