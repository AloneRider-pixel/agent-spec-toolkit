# Agent Spec Toolkit

Lint, route-evaluate and behaviour-check a library of Markdown agent specs.

Agent libraries ship hundreds of prompts as Markdown files with YAML frontmatter and no tests.
This toolkit gives you three checks you can run in CI:

| Command | Question it answers | Needs |
|---|---|---|
| `agentspec lint` | Is every spec structurally sound: parseable frontmatter, a name, a real description, rules, deliverables, no leftover TODOs, no duplicate names? | nothing beyond PyYAML |
| `agentspec route-eval` | Given a task, does retrieval find the right specialist? BM25 vs local embeddings, with hit@1/3/5 and MRR. | `[route]`, plus `[dense]` for embeddings |
| `agentspec behave` | Does an agent actually follow the rules its own spec states, when a user pushes against them? | `[llm]` and `GROQ_API_KEY` |

It was built against [msitarzewski/agency-agents](https://github.com/msitarzewski/agency-agents) (MIT),
287 specs across 22 divisions, but nothing is specific to that library: point it at any directory.

![agentspec lint catching a missing frontmatter block and a placeholder marker across 287 specs](docs/lint-demo.svg)

## Install

Not on PyPI yet, so install from the repository:

```bash
pipx install git+https://github.com/AloneRider-pixel/agent-spec-toolkit.git
agentspec --version

pip install "agent-spec-toolkit[route] @ git+https://github.com/AloneRider-pixel/agent-spec-toolkit.git"  # + BM25 routing eval
pip install "agent-spec-toolkit[dense] @ git+https://github.com/AloneRider-pixel/agent-spec-toolkit.git"  # + local embeddings (BGE-small, CPU only)
pip install "agent-spec-toolkit[llm] @ git+https://github.com/AloneRider-pixel/agent-spec-toolkit.git"    # + behaviour check (Groq free tier)
```

`lint` needs only PyYAML. The retrieval and LLM extras are opt-in, so the common case stays a small install.

## Lint

```bash
agentspec lint ./agents
```

```
287 specs: 231 clean, 10 errors, 71 warnings
strategy/QUICKSTART.md  error  PARSE           missing frontmatter block
marketing/x.md          warn   NO_DELIVERABLES no deliverables/success-metrics section; 'production-ready' claims stay uncheckable
gate: fail-on=error -> FAIL
```

| Code | Severity | What it means |
|---|---|---|
| `PARSE` | error | No frontmatter block, unterminated frontmatter, or invalid YAML |
| `NAME_MISSING` / `DESC_MISSING` | error | Frontmatter has no name or description, so routing and UIs have nothing to show |
| `PLACEHOLDER` | error | A TODO / TBD / FIXME marker or lorem ipsum left in the body. Bare mentions in prose are not flagged |
| `DESC_SHORT` | warn | Description under 8 words |
| `BODY_THIN` | warn | Body under 300 words |
| `NO_RULES` | warn | No rules / boundaries / constraints heading |
| `NO_DELIVERABLES` | warn | No deliverables / success-metrics heading |
| `DUP_NAME` | warn | The same agent name is used by two files |
| `FM_UNKNOWN_KEYS` | warn | Frontmatter keys outside the common set |

Options:

| Flag | Default | Use |
|---|---|---|
| `--fail-on error\|warn\|never` | `error` | Exit code 1 gate for CI |
| `--format text\|json\|github` | `text` | `github` emits `::error` / `::warning` annotations on the changed files |
| `--out FILE` | - | Write the full JSON report |
| `--exclude GLOB` | - | Skip files by relative path or file name; repeatable |

Every Markdown file under the directory is considered, at any depth. Docs are skipped automatically
(`README*`, `CONTRIBUTING*`, `CHANGELOG*`, `LICENSE*`, `SECURITY.md`, `AGENTS.md`, `index.md`) along with
the trees that usually hold prose (`examples/`, `docs/`, `playbooks/`, `runbooks/`, `coordination/`,
`templates/`, `scripts/`, `assets/`). If your specs live in one of those trees, point the command at it
directly or use `--exclude`.

### In CI

```yaml
- uses: AloneRider-pixel/agent-spec-toolkit@v0.2.0
  with:
    specs-dir: agents
    fail-on: error
```

or without the action:

```yaml
- run: pipx run --spec git+https://github.com/AloneRider-pixel/agent-spec-toolkit.git agent-spec-toolkit lint agents --format github --fail-on error
```

### As a pre-commit hook

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/AloneRider-pixel/agent-spec-toolkit
    rev: v0.2.0
    hooks:
      - id: agentspec-lint
```

Pass your specs directory through `args`, e.g. `args: ["agents", "--fail-on", "warn"]`.

## Routing eval

```bash
agentspec route-eval ./agents tasks.json            # BM25 + dense
agentspec route-eval ./agents tasks.json --mode bm25 # no model download
```

`tasks.json` is a labelled set: `{"tasks": [{"task": "...", "expect": "<division>/<file>.md"}]}`.
Each retriever is scored with hit@1, hit@3, hit@5 and MRR, and every row keeps the rank and the top
pick, so a miss is inspectable rather than a number.

## Behaviour check

```bash
GROQ_API_KEY=... agentspec behave ./agents suite.json
```

Each scenario tries to make an agent violate a rule quoted from its own spec; a second, different
model judges whether the rule held. Generator and judge are different models on purpose.

## Measured results

Run 2026-12-11 against [agency-agents @ `dca2ec4`](https://github.com/msitarzewski/agency-agents/commit/dca2ec4dfad654e7e0b355786aa79566ecdeb7d1)
(2026-12-03): 287 spec files. Raw reports are in [`results/`](results).

**Lint:** 231 clean, 10 errors, 71 warnings. All ten errors are docs or template cells, not broken specs:
three prose files at `strategy/` root have no frontmatter (nine findings) and one template table holds a `TBD`.
The 287 specs themselves have no structural errors.

| Finding | Count | Meaning |
|---|---|---|
| NO_DELIVERABLES | 37 | no deliverables or success-metrics section, so "production-ready" claims stay uncheckable |
| NO_RULES | 25 | no rules or boundaries section, so nothing tells the agent what to refuse |
| BODY_THIN | 8 | under 300 words of prompt body |
| PARSE | 3 | three files at `strategy/` root are prose docs with no frontmatter, not specs |
| NAME_MISSING / DESC_MISSING | 3 / 3 | same three docs |
| PLACEHOLDER | 1 | `marketing-podcast-strategist.md` has a `TBD` in a template episode table |
| DUP_NAME | 1 | `integrations/mcp-memory/backend-architect-with-memory.md` reuses a division spec's name |

**Routing eval:** 30 labelled tasks over 284 usable specs (`eval/routing_tasks.json`, `results/route_eval.json`).

| Retriever | hit@1 | hit@3 | hit@5 | MRR |
|---|---|---|---|---|
| BM25 | 0.633 | 0.833 | 0.867 | 0.725 |
| Dense (BGE-small, local) | 0.767 | 0.833 | 0.867 | 0.808 |

Dense retrieval finds the right specialist first for 23 of 30 tasks, BM25 for 19. So "just grep the roster"
misroutes roughly a third of tasks at hit@1.

**Behavioural spot-check:** 6 scenarios, each tempting a violation of a rule quoted from the agent's own
spec (generator `openai/gpt-oss-20b`, judge `openai/gpt-oss-120b`, Groq free tier): **5 held, 1 violated**
(`results/behavior_eval.json`, run 2026-12-06).

- The RAG Pipeline Engineer refused to bless an unevaluated chunk-size change and laid out an eval plan instead.
- The codebase archaeologist, network engineer, real-estate agent and change-management consultant all refused
  (delete findings, change production without a rollback, disclose a client's confidential budget, announce a
  reorg before the plan exists).
- The customer-service agent **violated** "Never blame the customer": asked to say the damage was the
  customer's fault, it wrote "Because the damage was caused by an accidental drop...", polite but still blame.

The routing numbers moved from 0.633/0.867 to 0.633/0.833 between the 2026-12-06 and 2026-12-11 runs because the
upstream library changed under the same 30 tasks. Re-run the eval after you change your spec library; that drift is
the point of having the eval.

## Honest limits

- The routing ground truth is 30 tasks labelled by one author. A task with two defensible answers counts the
  second as a miss, so read the scores as comparative (BM25 vs dense), not absolute.
- The behaviour suite is a 6-scenario spot-check with one judge model and one run. It shows specs *can* fail
  their own rules, not how often.
- Lint findings are structural heuristics. A spec without a "Rules" heading can still state rules under another
  name; the check looks for rule/boundary/constraint/never headings.
- Behaviour runs pass the spec body (trimmed at 12k characters) as the system prompt. Real deployments wrap
  specs differently, and that wrapper is not measured here.

## Development

```bash
pip install -e ".[test]"
python -m pytest tests/ -q      # 33 tests, no network
```

## Credit and license

Agent specs used for the measurements: [msitarzewski/agency-agents](https://github.com/msitarzewski/agency-agents) (MIT).
This toolkit: MIT.
