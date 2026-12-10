# Contributing

## Setup

```bash
git clone https://github.com/AloneRider-pixel/agent-spec-toolkit
cd agent-spec-toolkit
pip install -e ".[test]"
python -m pytest tests/ -q
```

## Adding a lint rule

1. Add the rule to `agentspec/lint.py` with a short code, a severity and a message that says why it matters.
2. Add a fixture under `tests/fixtures/` that triggers it, and a test that fails without the rule.
3. Add the code to the table in the README.
4. Re-run the linter on a real library and say in the pull request how many files it newly flags. A rule that
   fires on most specs is noise; a rule that fires on a few real defects is worth keeping.

## Changing the measurements

The numbers in the README are measurements, not claims. If a change moves them, re-run
`agentspec lint` and `agentspec route-eval` against the upstream commit named in the README, commit the
refreshed reports in `results/`, and update the table and the date in the same pull request.

## Style

Standard library where it is enough, type hints on public functions, no new dependency for `lint` beyond PyYAML.
Keep findings deterministic: the same spec library must produce the same report on any machine.
