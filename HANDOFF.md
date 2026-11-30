# Handoff: Multi-Agent Dev Team — full context for Claude Code

> Updated 2026-11-30 ~13:37 by Muse (Kristina) for Huy, to hand to Claude
> Code to build the NEXT step. Everything below is verified against the
> actual repo state unless marked as a plan/decision. Read `README.md`
> first, then this file. Architecture v1 doc lives on the Muse VM at
> `~/workspace/your_files/multi-agent-dev-team-architecture.md`
> (not in the repo).

## 0. NEXT STEP — build this first (MVP step 2: PM + Reviewer)

Add PM and Reviewer agents to the existing LangGraph flow. Do not build
the web UI, sandbox, router, observability, evals or mutation testing yet.

- Input: a free-text feature request (CLI arg or prompt), for example
  "add due-date support". The existing fixed demo task in `TASK.md` stays
  as the default when no request is given.
- PM node (new): takes the request plus the repo file list and writes a
  task list. Each task has an id, the files it touches, what to change,
  and testable acceptance criteria. Store the PM output in state as
  `tasks` plus a frozen `spec`. Later agents read that frozen spec
  verbatim, never a PM paraphrase.
- Human gate (new, keep it simple): the CLI prints the PM task list and
  asks for approval before Dev runs (y/n). Add a `--auto-approve` flag
  to skip the gate for tests.
- Tester: unchanged from step 1. It writes tests from the frozen spec
  first, then the red check (new tests must fail first).
- Dev: unchanged from step 1. It implements, max 3 fix rounds.
- Reviewer node (new): runs AFTER Dev's verify is green. Fresh context,
  reads only the frozen spec plus the diff. Returns APPROVE or
  REQUEST_CHANGES with specific findings (file:line plus what would
  fail). On REQUEST_CHANGES, Dev gets one fix round per review round,
  max 3 review rounds total. After that the run is blocked and returns
  the best diff.
- Keep the existing guarantees: file tools scoped to `sample_app/` only,
  the only shell command allowed is `pytest`, JSON report in `runs/`
  (add review rounds and review findings to it), exit 0 means done and
  exit 1 means blocked, `--stub` keeps working end to end, `--reset`
  restores the pristine state.
- Acceptance: the stub run passes end to end (PM, approve, Tester, Dev,
  Reviewer approve, DONE). The live run with the free model in §2 also
  passes end to end on the due-date task. Update `README.md` with the
  new flow and the new flags.

## 1. Project in one paragraph

A multi-agent AI dev team: the user types a feature request in natural
language, and a team of LLM agents (PM/planner, Dev/coder, Reviewer,
Tester) coordinated by a LangGraph state machine analyses it, writes code,
reviews it and tests it, returning working code plus a report. Built in
Python. Target repo starts as a tiny sample app, later the user's real
project Healthineer. This is also a resume/portfolio project for Huy.

## 2. Repo and how to run

- GitHub (public): https://github.com/huyplm/multi-agent-dev-team
- Local path on this VM: `~/workspace/multi-agent-dev-team`. On Huy's
  machine: clone the GitHub repo.
- Branch: `main`. Latest commit at handoff time: `6ee0edd` (live demo
  output). Earlier commits: `47df39d` (MVP step 1), `6b8803f`
  (this handoff), `8e3cc41` (free-model note).
- Stack: Python 3.12, LangGraph 1.2.24, pytest 9.2.0 (venv in `.venv/`).

```bash
cd ~/workspace/multi-agent-dev-team
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Stub run (no key needed, canned model replies):
.venv/bin/python -m mvp.cli --reset --stub

# Live run on THIS VM (no env var needed; llm.py uses the vault-stored
# custom.openrouter credential through the dynamic_credentials surrogate):
MODEL_NAME='nvidia/nemotron-3-ultra-550b-a55b:free' .venv/bin/python -m mvp.cli --reset

# Live run on ANY OTHER machine (including Claude Code on Huy's PC):
# export OPENROUTER_API_KEY=<key from Huy>   # never commit it, never write it to a file
# export MODEL_NAME='nvidia/nemotron-3-ultra-550b-a55b:free'
# .venv/bin/python -m mvp.cli --reset
```

- The default model in `mvp/llm.py` is `deepseek/deepseek-chat-v3.1`
  (paid). For demos, always set `MODEL_NAME` to the free model above
  unless Huy says otherwise.

## 3. Architecture

### v1 — BUILT (this is what the code does today)

CLI, two agents (Tester + Dev), one fixed task. Flow:

1. Tester writes `sample_app/tests/test_due_dates.py` from `TASK.md`
   (the spec), before seeing any implementation.
2. Red check: the new tests must FAIL first. A test that passes
   immediately is vacuous and blocks the run.
3. Dev implements the feature in `sample_app/tasks.py`.
4. Verify: full suite runs. Green = done. Red = Dev fixes again,
   max 3 fix rounds (counter in state, enforced by code).
5. Report saved as JSON in `runs/`. Exit 0 = done, 1 = blocked.

Agents return whole files in one ```python fenced block; nodes extract and
write them with scoped tools. No real tool-calling yet (kept simple for
step 1). File tools are scoped to `sample_app/` only; the only shell
command allowed is `pytest`.

### v2 — DESIGNED, NOT BUILT (the target design, agreed 2026-11-30)

Full 8-step flow: (1) Router picks a lane by task complexity (trivial =
single agent; standard = full team; vague = clarify/spec first;
cross-cutting = parallel subagents + integration agent). (2) PM writes a
spec (requirements + testable acceptance criteria); the human approves and
freezes it; every agent reads that spec verbatim, never a PM paraphrase.
(3) Tester writes tests from the spec FIRST, fail-to-pass (red/green TDD).
(4) Dev works in a disposable sandbox (container, no network, non-root,
worktree per task, shell allowlist, no secrets). (5) Deterministic gates in
order: lint/typecheck → old suite green → new tests fail-to-pass →
diff coverage up → mutation testing (`mutmut`) + property tests
(`Hypothesis`) → only then LLM review. (6) Reviewer is adversarial,
fresh context, different model family from Dev, must cite file:line +
a concrete failure scenario to approve. (7) Fix loop bounded in code:
numeric error signal (failing tests + open findings + lint errors) must
strictly decrease each round; repeated diff hash = oscillation → escalate
(stronger model, narrower checklist, or human interrupt); return the BEST
diff, not the last. (8) Human approves the final PR (diff + test results
+ mutation score + acceptance-criteria → test traceability) and merges.

Cost/context: per-role model routing (strong for PM/Review, cheap for
Dev/Tester), small-model-first cascade, parallel subagents, prompt caching,
per-feature token/$ budget; each agent has its own context, returns only a
structured summary; compaction at 60–70% of the window; observability via
LangSmith/Langfuse (one correlation ID, per-agent spans, versioned prompts,
checkpointed state) + trajectory evals.

Honest v2 weaknesses (do not re-litigate, already analysed): complexity
explodes into a second system to maintain; the human becomes the bottleneck
(spec approval + merge approval, approval fatigue); a frozen spec can freeze
in a wrong spec; deterministic gates cannot check semantic correctness
(a green, high-coverage, high-mutation-score test can still lock in a wrong
behaviour); the router misroutes ~13% of tasks (Kim et al.); loop fixes
mean "fail loudly", not "solve hard tasks"; compaction/isolation lose
information; sandboxing costs velocity and fidelity; security is reduced,
not eliminated. Pragmatic call already made: for a solo dev, implement
these three first — frozen spec + human approval, test-first, sandbox +
deterministic gates. Router, full observability and eval set come later,
once measured pain justifies them.

## 4. What is DONE (verified)

- MVP step 1 code complete: `mvp/` (llm, tools, agents, graph, cli) +
  `sample_app/` (tiny todo module + base tests) + `TASK.md` + `README.md`.
- Stub-tested end-to-end TWICE, both green: Tester writes tests →
  red check fails → Dev round 0 (deliberately buggy, unsorted overdue
  list) → 7 passed / 1 failed → Dev fix round 1 → 8 passed / 0 failed →
  DONE, exit 0. Reports in `runs/`.
- LIVE demo 2026-11-30 ~13:33 EST, real model, free tier, zero credits:
  model `nvidia/nemotron-3-ultra-550b-a55b:free`. Tester wrote 108 lines
  of tests, red check 0 passed / 1 failed, Dev round 0, verify 15 passed
  / 0 failed, DONE with 0 fix rounds. Report
  `runs/run-20261130-183339.json`, committed as `6ee0edd`. The real
  model preserved the file's type annotations (the stub dropped them).
- OpenRouter: account `huyplm2022@gmail.com` created 2026-11-30. Key
  `multi-agent-dev-team` (no expiration, $50 limit, suffix `fa7`,
  $0 used). The key is stored in Muse's secure vault as
  `custom.openrouter`; connector doc on this VM at
  `~/workspace/custom-connectors/custom.openrouter/CONNECTOR.md`. The
  OpenRouter account password is also in the vault. Never ask for either
  again and never write either anywhere.
- GitHub repo created (public) and pushed:
  `huyplm/multi-agent-dev-team`.
- Research completed on fixes for the 8 known weaknesses of the v1
  design (report on the Muse VM at
  `~/workspace/research_notes/multi-agent-dev-team-fixes-20261130-1736/report.md`;
  NOT in the repo — key numbers below).
- Architecture doc v1 written:
  `~/workspace/your_files/multi-agent-dev-team-architecture.md`.
- Resume ranking written for this project (strongest → weakest bullet),
  in the chat history 2026-11-30 ~12:50 — reuse it, do not re-derive.

## 5. What is UNFINISHED (priority order)

1. **MVP step 2: PM + Reviewer — THIS IS THE NEXT STEP (see §0).**
2. **Update the architecture doc to v2.** The v2 design in §3 above was
   described in chat but never written to a file. Write it into the
   architecture doc (keep v1 as "as built", add v2 as "target design").
3. **MVP step 3:** web UI (FastAPI + WebSocket/SSE, React, 3 columns:
   task list | agent log | diff + test output).
4. **MVP step 4:** polish for demo — one feature running smoothly end
   to end, 2–3 minute demo video.
5. **Implement the v2 fixes** in the priority order in §3 (the step 2
   human gate covers part of spec freeze + human approval; then sandbox
   + deterministic gates; router/observability/evals later).

## 6. Key files

| File | What it is |
|---|---|
| `mvp/llm.py` | Model client: OpenRouter live, vault surrogate, stub mode |
| `mvp/tools.py` | File tools scoped to `sample_app/`, pytest-only runner |
| `mvp/agents.py` | Tester + Dev nodes, prompts, `MAX_ROUNDS = 3` |
| `mvp/graph.py` | LangGraph state machine, routing, done/blocked markers |
| `mvp/cli.py` | CLI, live log streaming, JSON report in `runs/` |
| `sample_app/tasks.py` | Target module (tiny todo list) |
| `sample_app/tests/test_tasks.py` | Base tests (3, always green) |
| `sample_app/tests/test_due_dates.py` | Generated by the live demo (108 lines, 12 tests) |
| `TASK.md` | Fixed demo task: due-date support |
| `README.md` | Setup + run instructions + what is NOT in the MVP |
| `HANDOFF.md` | This file |
| `runs/` | JSON run reports (gitignored) |

## 7. Standing rules (do not break these)

- **Never invent metrics or results.** The numbers below are other
  people's research, NOT results of this system: Kim et al. centralised
  validation cuts error amplification 17.2× → 4.4×; Zhou et al.
  small-model-first cascade saves 16.4% GPU-hours (33% easy tasks);
  Anthropic multi-agent +90.2% at ~15× tokens; Meta TestGen-LLM only 25%
  of generated tests passed all filters. Never present them as this
  project's results. Only report numbers measured on this system.
- **Free models:** verify against the live list every time
  (`GET https://openrouter.ai/api/v1/models`, free means
  `pricing.prompt == "0"` and `pricing.completion == "0"`). Never trust
  an older list. Free DeepSeek is GONE as of 2026-11-30. Verified free
  on 2026-11-30 (13 models, best for code:
  `nvidia/nemotron-3-ultra-550b-a55b:free`, 1M context). Free tier
  limits: 50 requests/day, 20/min (account never bought credits). A
  demo run uses about 4–6 requests.
- **Secrets:** no API key, password, token or credential value in any
  file, chat message, memory note, log or commit. Keys travel only via
  env vars (transient) or the secure vault. `git log` / `grep` the tree
  before every push.
- **Honesty over speed:** a stub success proves the pipeline mechanics
  only, never model quality. Say so whenever reporting a stub run.
- **Resume rule:** only claim what is built and measured; "built a
  4-agent system" is false until step 2+ runs. (Full ranking in chat.)
- **User:** Huy (Liam Pham), U of Manitoba CS, Winnipeg (UTC-5
  year-round), writes English + Vietnamese. GitHub: huyplm.
  Email for accounts: huyplm2022@gmail.com.

## 8. Known quirks / limitations of the current code

- `--max-rounds` CLI flag is accepted but IGNORED in step 1 (fixed at 3).
- Red-check count "1 failed" on a collection error is coarse (the new
  test file fails to import before the feature exists) — correct
  behaviour, imprecise count.
- The stub Dev output drops the type annotations of the base file
  (stub content issue, not a pipeline bug). The live model does not.
- No cost tracking, no tracing, no eval set, no sandbox yet.
- `mvp/llm.py` default model is the paid DeepSeek slug. Demo runs must
  set `MODEL_NAME` to the free model in §2.
- On this VM the key comes from the vault surrogate. Anywhere else it
  needs the `OPENROUTER_API_KEY` env var.

## 9. Research anchors (for design decisions)

- Kim et al. (arXiv:2512.08296, Dec 2025): unstructured multi-agent
  teams amplify errors 17.2×; centralised orchestrator validation → 4.4×;
  multi-agent degrades sequential tasks 39–70%; negative returns once a
  single agent exceeds ~45%.
- Cemri et al. (MAST, NeurIPS 2025): spec failures are the largest
  category (~42–44% of multi-agent failures).
- Anthropic (2025): orchestrator–worker research system +90.2% vs single
  agent at ~15× tokens; route easy work to small models.
- Zhou et al. (arXiv:2611.24324, Nov 2026): small-model-first timeout
  cascade, −16.4% GPU-hours, no accuracy loss.
- Meta TestGen-LLM (arXiv:2402.09171): keep a generated test only if it
  builds, passes reliably and adds coverage (only 25% passed all three).

## 10. Open questions for Huy (unanswered at handoff time)

- Is this project for Cosmo Hacks 2026 (Dec 19–Jan 18) or personal?
- Step 2 vs v2 spec-freeze work — ANSWERED 2026-11-30: step 2 next
  (Huy: "viết bước tiếp").
- Model and credits for the demo — DECIDED 2026-11-30: free Nemotron 3
  Ultra, no credits.
