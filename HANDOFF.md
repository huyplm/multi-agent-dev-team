# Handoff: Multi-Agent Dev Team — context for continuing this project

> Written 2026-11-30 by Muse (Kristina) for Huy, to hand to Claude so it can
> continue the unfinished work. Everything below is verified against the
> actual repo state unless marked as a plan/decision. Read `README.md` and
> `~/workspace/your_files/multi-agent-dev-team-architecture.md` (v1) first.

## 1. Project in one paragraph

A multi-agent AI dev team: the user types a feature request in natural
language, and a team of LLM agents (PM/planner, Dev/coder, Reviewer,
Tester) coordinated by a LangGraph state machine analyses it, writes code,
reviews it and tests it, returning working code plus a report. Built in
Python. Target repo starts as a tiny sample app, later the user's real
project Healthineer. This is also a resume/portfolio project for Huy.

## 2. Repo and how to run

- GitHub (public): https://github.com/huyplm/multi-agent-dev-team
- Local path on this machine: `~/workspace/multi-agent-dev-team`
- Branch: `main`. Last commit at handoff time: `47df39d` ("MVP step 1...").
- Stack: Python 3.12, LangGraph 1.2.24, pytest 9.2.0 (venv in `.venv/`).

```bash
cd ~/workspace/multi-agent-dev-team
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Stub run (no key needed, canned model replies):
.venv/bin/python -m mvp.cli --reset --stub

# Live run (real model):
export OPENROUTER_API_KEY=...        # never commit this; env var only
export MODEL_NAME=deepseek/deepseek-chat-v3.1   # optional, this is the default
.venv/bin/python -m mvp.cli --reset
```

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
- GitHub repo created (public) and pushed: `huyplm/multi-agent-dev-team`.
- Research completed on fixes for the 8 known weaknesses of the v1
  design (report on the Muse VM at
  `~/workspace/research_notes/multi-agent-dev-team-fixes-20261130-1736/report.md`;
  NOT in the repo — key numbers below).
- Architecture doc v1 written:
  `~/workspace/your_files/multi-agent-dev-team-architecture.md`.
- Resume ranking written for this project (strongest → weakest bullet),
  in the chat history 2026-11-30 ~12:50 — reuse it, do not re-derive.

## 5. What is UNFINISHED (priority order)

1. **OpenRouter account + API key — IN PROGRESS, BLOCKED once.**
   Signup for huyplm2022@gmail.com failed 4× on the Cloudflare Turnstile
   check in the cloud browser. Password was set by Huy via secure entry
   and is saved in the vault for openrouter.ai (do NOT ask for it again,
   do NOT write it anywhere). Retry is now running on Huy's own Chrome
   (browser task 8db0eb29). Once the account exists: create a key named
   "multi-agent-dev-team" on the API Keys page, then run the live demo
   (item 2). The key must NEVER be written to a file, chat message,
   memory note or repo. Use it only via the `OPENROUTER_API_KEY` env var
   (transient) or the vault-stored `custom.openrouter` connector (the
   code in `mvp/llm.py` already supports both). The key is shown once
   by OpenRouter; Huy can always re-copy it from his Keys page.
2. **Live demo run with a real model.** Needs the key (item 1). Expect
   the real model to behave differently from the stub (the stub is canned
   and deliberately buggy on round 0). Verify the full loop works and
   record the actual result (rounds used, pass/fail, cost if visible).
   If the account has no credits, paid models return 402 — use a FREE
   model instead (set `MODEL_NAME` to a currently-free slug). NOTE (Nov 30):
   free DeepSeek is GONE from OpenRouter (checked Nov 24, 2026: 20 DeepSeek
   entries, none `:free`); do NOT assume `deepseek-chat-v3.1:free` works.
   Verify against the live model list and pick a working free model
   (candidates seen Nov 24: `nvidia/nemotron-3-ultra-550b-a55b:free`,
   `google/gemma-4-31b-it:free`, `openai/gpt-oss-20b:free` — all
   unverified, the free list rotates fast). Free limits: 50 req/day
   (no credits ever bought), 20/min — plenty for the demo. Paid DeepSeek
   V3.1 itself is ~$0.15/1M in, $0.75/1M out, so one demo run costs a
   fraction of a cent if a free model fails.
3. **Update the architecture doc to v2.** The v2 design in §3 above was
   described in chat but never written to a file. Write it into the
   architecture doc (keep v1 as "as built", add v2 as "target design").
4. **MVP step 2:** add PM + Reviewer agents, full LangGraph flow,
   3-round review mechanism.
5. **MVP step 3:** web UI (FastAPI + WebSocket/SSE, React, 3 columns:
   task list | agent log | diff + test output).
6. **MVP step 4:** polish for demo — one feature running smoothly end
   to end, 2–3 minute demo video.
7. **Implement the v2 fixes** in the priority order in §3 (spec freeze,
   test-first, sandbox + gates first; router/observability/evals later).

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
| `TASK.md` | Fixed demo task: due-date support |
| `README.md` | Setup + run instructions + what is NOT in the MVP |

## 7. Standing rules (do not break these)

- **Never invent metrics or results.** The numbers below are other
  people's research, NOT results of this system: Kim et al. centralised
  validation cuts error amplification 17.2× → 4.4×; Zhou et al.
  small-model-first cascade saves 16.4% GPU-hours (33% easy tasks);
  Anthropic multi-agent +90.2% at ~15× tokens; Meta TestGen-LLM only 25%
  of generated tests passed all filters. Never present them as this
  project's results. Only report numbers measured on this system.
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
  (stub content issue, not a pipeline bug).
- No cost tracking, no tracing, no eval set, no sandbox yet.
- `mvp/llm.py` default model is `deepseek/deepseek-chat-v3.1`; confirm
  the slug is still valid on OpenRouter before the live run, and let
  `MODEL_NAME` override it.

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
- Which model should the live run use, and is adding OpenRouter credits
  OK, or stick to free models?
- After step 1 works live, continue to step 2 (PM + Reviewer) or jump
  to the v2 spec-freeze + sandbox work first?
