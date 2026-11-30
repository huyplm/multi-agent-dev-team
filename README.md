# Multi-Agent Dev Team — MVP step 1

CLI with two agents, **Tester + Dev**, running a TDD-first loop on a fixed
task in a tiny sample app. From the architecture in
`~/workspace/your_files/multi-agent-dev-team-architecture.md` (step 1 of 4)
and the v2 fixes (test-first, max 3 fix rounds, scoped tools, red check).

## What it does

1. **Tester** writes `sample_app/tests/test_due_dates.py` from `TASK.md`
   (the spec), before seeing any implementation.
2. **Red check**: the new tests must FAIL first. A test that passes
   immediately is vacuous and blocks the run.
3. **Dev** implements the feature in `sample_app/tasks.py`.
4. **Verify**: full test suite runs. Green → done. Red → Dev fixes again,
   max 3 fix rounds (counter in state, enforced by code). Still red after
   that → task blocked, best effort kept, report saved.

## Layout

- `mvp/llm.py` — model client (OpenRouter live, vault surrogate, stub)
- `mvp/tools.py` — file tools scoped to `sample_app/`, pytest-only runner
- `mvp/agents.py` — Tester + Dev nodes
- `mvp/graph.py` — LangGraph state machine
- `mvp/cli.py` — CLI with live log + JSON report in `runs/`
- `fixtures/sample_app_pristine/` — the committed starting state of the
  target repo (tiny todo module + base tests, no due-date support)
- `sample_app/` — the agents' working copy (gitignored). Built from the
  pristine fixture on the first run or with `--reset`; never commit it.
- `TASK.md` — the fixed demo task (due-date support)

## Quickstart

```bash
cd ~/workspace/multi-agent-dev-team
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# No key needed: canned model replies (Dev is wrong on round 0 on purpose,
# so the fix loop is exercised)
.venv/bin/python -m mvp.cli --stub

# Fresh run from the starting state:
.venv/bin/python -m mvp.cli --reset --stub

# Orchestrator's own tests (contract tests that run real pytest; re-run
# after upgrading pytest or Python):
.venv/bin/python -m pytest tests -q
```

On Windows use `.venv\Scripts\python` instead of `.venv/bin/python`.

## Live run (real model)

```bash
export OPENROUTER_API_KEY=...   # or connect the custom.openrouter connector
export MODEL_NAME=deepseek/deepseek-chat-v3.1   # optional, this is the default
.venv/bin/python -m mvp.cli --reset
```

## What is NOT in this MVP

- No PM agent, no Reviewer agent, no web UI (steps 2–3).
- No sandbox yet: file tools are scoped to `sample_app/` by code, and the
  only shell command allowed is `pytest`. This is NOT isolation: pytest
  runs the agent-written tests as normal Python with your user's
  privileges (files, network, env vars such as `OPENROUTER_API_KEY`).
- Test outcomes come from the pytest exit code (`tools.classify_run`),
  not from parsing counts, so "5 passed, 1 error" is never green.
- Agents return whole files in one code block instead of using tool calls
  or incremental edits (kept simple on purpose for step 1).
- No cost tracking, no tracing, no eval set yet.

## Exit codes

- `0` — done, all tests green.
- `1` — blocked (vacuous test, or fix rounds exhausted).
