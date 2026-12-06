"""agentspec CLI: lint, route-eval, behave."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .behave import run_behavior_suite
from .lint import lint_all
from .route_eval import evaluate_routing, load_tasks
from .spec import load_specs


def main() -> None:
    ap = argparse.ArgumentParser(prog="agentspec")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_lint = sub.add_parser("lint", help="deterministic quality checks over a spec library")
    p_lint.add_argument("specs_dir", type=Path)
    p_lint.add_argument("--out", type=Path)
    p_route = sub.add_parser("route-eval", help="task->agent routing eval (bm25 + dense embeddings)")
    p_route.add_argument("specs_dir", type=Path)
    p_route.add_argument("tasks", type=Path)
    p_route.add_argument("--out", type=Path)
    p_beh = sub.add_parser("behave", help="behavioral rule-adherence spot-check (needs GROQ_API_KEY)")
    p_beh.add_argument("specs_dir", type=Path)
    p_beh.add_argument("suite", type=Path)
    p_beh.add_argument("--out", type=Path)
    a = ap.parse_args()

    if a.cmd == "lint":
        specs = load_specs(a.specs_dir)
        findings = lint_all(specs)
        errors = sum(1 for fs in findings.values() for f in fs if f.severity == "error")
        warns = sum(1 for fs in findings.values() for f in fs if f.severity == "warn")
        clean = sum(1 for fs in findings.values() if not fs)
        report = {
            "specs": len(specs), "clean": clean, "errors": errors, "warnings": warns,
            "findings": {p: [vars(f) for f in fs] for p, fs in findings.items() if fs},
        }
        text = json.dumps(report, indent=1)
        print(f"{len(specs)} specs: {clean} clean, {errors} errors, {warns} warnings")
        (a.out.write_text(text + "\n", encoding="utf-8") if a.out else None)
        if not a.out:
            print(text)
    elif a.cmd == "route-eval":
        specs = load_specs(a.specs_dir)
        result = evaluate_routing(specs, load_tasks(a.tasks))
        print(json.dumps(result["summary"], indent=1))
        if a.out:
            a.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    elif a.cmd == "behave":
        specs = load_specs(a.specs_dir)
        by_rel = {f"{s.division}/{s.path.name}": s for s in specs}
        suite = json.loads(a.suite.read_text(encoding="utf-8"))["scenarios"]
        rows = run_behavior_suite(by_rel, suite)
        held = sum(1 for r in rows if r.get("violated") is False)
        print(f"{len(rows)} scenarios: {held} held, {sum(1 for r in rows if r.get('violated'))} violated, "
              f"{sum(1 for r in rows if r.get('violated') is None)} unjudged")
        if a.out:
            a.out.write_text(json.dumps({"scenarios": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
