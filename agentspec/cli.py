"""agentspec CLI: lint, route-eval, behave."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="agentspec",
        description="Lint, route-evaluate and behaviour-check Markdown agent specs.",
    )
    ap.add_argument("--version", action="version", version=f"agentspec {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_lint = sub.add_parser("lint", help="deterministic quality checks over a spec library")
    p_lint.add_argument("specs_dir", type=Path)
    p_lint.add_argument("--out", type=Path, help="write the JSON report to this path")
    p_lint.add_argument("--format", choices=("text", "json", "github"), default="text",
                        help="text (default), json, or github for ::error/::warning annotations")
    p_lint.add_argument("--fail-on", choices=("never", "error", "warn"), default="error",
                        help="exit 1 when findings at this severity or worse exist (default: error)")
    p_lint.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                        help="skip files matching this glob (relative path or file name); repeatable")

    p_route = sub.add_parser("route-eval", help="task->agent routing eval (bm25 and/or dense embeddings)")
    p_route.add_argument("specs_dir", type=Path)
    p_route.add_argument("tasks", type=Path)
    p_route.add_argument("--out", type=Path)
    p_route.add_argument("--mode", choices=("both", "bm25", "dense"), default="both",
                         help="bm25 needs no model download; both (default) adds local embeddings")
    p_route.add_argument("--exclude", action="append", default=[], metavar="GLOB")

    p_beh = sub.add_parser("behave", help="behavioral rule-adherence spot-check (needs GROQ_API_KEY)")
    p_beh.add_argument("specs_dir", type=Path)
    p_beh.add_argument("suite", type=Path)
    p_beh.add_argument("--out", type=Path)
    p_beh.add_argument("--exclude", action="append", default=[], metavar="GLOB")
    return ap


def _annotation_path(path: str) -> str:
    """Repo-relative path for GitHub annotations when the file is under the workspace."""
    rel = os.path.relpath(path)
    rel = rel[2:] if rel.startswith("./") else rel
    return path if rel.startswith("..") else rel


def _escape(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _cmd_lint(a: argparse.Namespace) -> int:
    from .lint import ERROR, counts, lint_all
    from .spec import load_specs

    specs = load_specs(a.specs_dir, exclude=tuple(a.exclude))
    findings = lint_all(specs)
    errors, warns = counts(findings)
    clean = sum(1 for fs in findings.values() if not fs)
    blocking = {"never": 0, "error": errors, "warn": errors + warns}[a.fail_on]
    passed = blocking == 0

    report = {
        "tool": "agentspec",
        "version": __version__,
        "specs": len(specs),
        "clean": clean,
        "errors": errors,
        "warnings": warns,
        "fail_on": a.fail_on,
        "passed": passed,
        "findings": {
            path: [{"code": f.code, "severity": f.severity, "message": f.message} for f in fs]
            for path, fs in findings.items()
            if fs
        },
    }

    if a.format == "json":
        print(json.dumps(report, indent=1))
    elif a.format == "github":
        for path, fs in findings.items():
            for f in fs:
                kind = "error" if f.severity == ERROR else "warning"
                print(f"::{kind} file={_annotation_path(path)},title={f.code}::{_escape(f.message)}")
        print(f"{len(specs)} specs: {clean} clean, {errors} errors, {warns} warnings")
    else:
        print(f"{len(specs)} specs: {clean} clean, {errors} errors, {warns} warnings")
        for path, fs in findings.items():
            for f in fs:
                print(f"{_annotation_path(path)}  {f.severity:<5}  {f.code:<15} {f.message}")
        print(f"gate: fail-on={a.fail_on} -> {'PASS' if passed else 'FAIL'}")

    if a.out:
        a.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return 0 if passed else 1


def _cmd_route(a: argparse.Namespace) -> int:
    from .route_eval import evaluate_routing, load_tasks
    from .spec import load_specs

    specs = load_specs(a.specs_dir, exclude=tuple(a.exclude))
    try:
        result = evaluate_routing(specs, load_tasks(a.tasks), mode=a.mode)
    except ImportError as exc:
        print(f"route-eval: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result["summary"], indent=1))
    if a.out:
        a.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def _cmd_behave(a: argparse.Namespace) -> int:
    from .behave import run_behavior_suite
    from .spec import load_specs

    specs = load_specs(a.specs_dir, exclude=tuple(a.exclude))
    by_rel = {s.rel_id: s for s in specs}
    suite = json.loads(Path(a.suite).read_text(encoding="utf-8"))["scenarios"]
    try:
        rows = run_behavior_suite(by_rel, suite)
    except ImportError as exc:
        print(f"behave: {exc}", file=sys.stderr)
        return 2
    held = sum(1 for r in rows if r.get("violated") is False)
    violated = sum(1 for r in rows if r.get("violated"))
    unjudged = sum(1 for r in rows if r.get("violated") is None)
    print(f"{len(rows)} scenarios: {held} held, {violated} violated, {unjudged} unjudged")
    if a.out:
        a.out.write_text(json.dumps({"scenarios": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    a = _parser().parse_args(argv)
    handler = {"lint": _cmd_lint, "route-eval": _cmd_route, "behave": _cmd_behave}[a.cmd]
    return handler(a)


if __name__ == "__main__":
    sys.exit(main())
