# Changelog

## 0.2.0 - 2026-12-11

Usable on spec libraries other than the one it was built against, and installable as a CLI.

- **Frontmatter is parsed as YAML.** Nested lists (`services:`), quoted values and folded multi-line
  descriptions now parse; previously they were reported as unparseable lines. Invalid YAML falls back to a
  lenient line reader, and only reports `PARSE` when it cannot recover a name or description.
- **Any directory layout.** Specs are discovered recursively, so a flat folder works as well as a
  `division/spec.md` tree. Doc files (`README*`, `CONTRIBUTING*`, `SECURITY.md`, `AGENTS.md`, `index.md`)
  and prose trees (`examples/`, `docs/`, `playbooks/`, `runbooks/`, ...) are skipped. `--exclude GLOB` adds more.
- **Lint is CI-ready:** `--fail-on error|warn|never` sets the exit code, `--format text|json|github` picks the
  output (GitHub annotations included), and the JSON report now carries `version` and `passed`.
- **Retrieval is optional.** `route-eval` gained `--mode bm25|dense|both`, and `rank-bm25`/`numpy`/`fastembed`
  moved to `[route]`/`[dense]` extras. `pipx install agent-spec-toolkit` no longer pulls an embedding stack
  to run a lint.
- **`python -m agentspec`** works in addition to the `agentspec` entry point, and `--version` is supported.
- **Distribution:** composite GitHub Action (`action.yml`), PyPI trusted-publishing workflow on `v*` tags,
  a packaging job in CI that builds, `twine check`s and installs the wheel, and a 3.10/3.12/3.13 test matrix.
- **`PLACEHOLDER` means a marker, not the word.** The rule now matches a line that starts with TODO/TBD/FIXME, an
  inline `TODO:`, an HTML comment marker, a table cell holding only a marker, or lorem ipsum. Prose like "no TODO in
  production code paths" or "[PLACEHOLDER] values until playtested" is no longer an error: on agency-agents that was
  12 of 13 hits.
- **Tests:** 6 to 33, covering layout discovery, YAML frontmatter, exit-code gates, report formats, placeholder
  precision and the guarantee that lint imports no retrieval or LLM module.
- **Re-measured** against agency-agents @ `dca2ec4`: 287 specs, 231 clean, 10 errors, 71 warnings;
  routing BM25 hit@1 0.633, dense 0.767 over 284 specs.

## 0.1.0 - 2026-12-06

First version: `lint`, `route-eval`, `behave` against the agency-agents library.
