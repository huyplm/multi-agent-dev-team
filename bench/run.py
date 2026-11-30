"""Run the pipeline on every bench task, k times, and score it with the
hidden tests. Resumable: re-running the same --label skips finished runs.

    python -m bench.run --label step1-nemotron --reps 1
    python -m bench.run --label harness-check --stub      # mechanics only

Guard rails (on top of bench.core G1-G6):
  R1 a task runs only if its hidden tests validate (G1-G5) AND are frozen (G6)
  R2 request budget: a run starts only if the worst case still fits
     --max-requests; HTTP 429 stops the whole benchmark cleanly (resume later)
  R3 stub and live results never mix: stub labels are forced to "stub-*"
     (gitignored), and a label is locked to one model
  R4 every result row records model, git commit and hidden-test hash; a live
     run refuses a dirty git tree (results must map to committed code)
  R5 the score is the HIDDEN-test outcome; "false green" (agent said done,
     hidden tests not green) is reported separately, never hidden
  R6 every run saves an artifact (agent log, full diff incl. the agent's own
     tests, failing hidden test ids, hidden log) under results/<label>/
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bench.core import (  # noqa: E402
    BenchError,
    all_task_ids,
    check_frozen,
    load_task,
    run_hidden,
    validate_task,
)
from mvp.agents import MAX_ROUNDS  # noqa: E402
from mvp.pipeline import run_pipeline  # noqa: E402
from mvp.tools import PROJECT_ROOT, reset_workspace  # noqa: E402

RESULTS_DIR = PROJECT_ROOT / "bench" / "results"
WORST_CASE_REQUESTS = MAX_ROUNDS + 2  # tester + first dev + fix rounds


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def load_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln]


def summarize(rows: list[dict], label: str) -> str:
    """Markdown table: per task + total. Pure function (unit-tested)."""
    by_task: dict[str, list[dict]] = {}
    for r in rows:
        by_task.setdefault(r["task"], []).append(r)
    models = sorted({r["model"] for r in rows})
    commits = sorted({
        r["commit"][:7] + ("-dirty" if r["commit"].endswith("-dirty") else "")
        for r in rows
    })
    lines = [
        f"# Benchmark: {label}",
        "",
        f"- model: {', '.join(models) or '-'}",
        f"- commit(s): {', '.join(commits) or '-'}",
        f"- tasks: {len(by_task)}, runs: {len(rows)}",
        "- score = hidden tests green on the agent's code. "
        f"Small sample ({len(by_task)} tasks): not a general success rate.",
        "",
        "| task | runs | agent DONE | hidden green | false green "
        "| avg fix rounds | avg requests | avg seconds |",
        "|---|---|---|---|---|---|---|---|",
    ]

    def row(name: str, rs: list[dict]) -> str:
        n = len(rs)
        done = sum(r["status"] == "done" for r in rs)
        green = sum(r["hidden_outcome"] == "green" for r in rs)
        false_green = sum(r["false_green"] for r in rs)
        avg = lambda k: sum(r[k] for r in rs) / n  # noqa: E731
        return (f"| {name} | {n} | {done}/{n} | {green}/{n} | {false_green} "
                f"| {avg('rounds'):.1f} | {avg('requests'):.1f} | {avg('seconds'):.0f} |")

    for task_id in sorted(by_task):
        lines.append(row(task_id, by_task[task_id]))
    if rows:
        lines.append(row("**total**", rows))
    return "\n".join(lines) + "\n"


def main() -> int:
    p = argparse.ArgumentParser(description="run the benchmark")
    p.add_argument("--label", required=True, help="results name, e.g. step1-nemotron")
    p.add_argument("--reps", type=int, default=1, help="runs per task (k)")
    p.add_argument("--tasks", default="", help="comma-separated task ids (default all)")
    p.add_argument("--stub", action="store_true", help="canned replies (mechanics only)")
    p.add_argument("--max-requests", type=int, default=40,
                   help="model request budget for this invocation")
    p.add_argument("--allow-dirty", action="store_true",
                   help="live run on uncommitted code (rows are marked dirty)")
    args = p.parse_args()

    if args.stub:
        os.environ["MVP_STUB"] = "1"
        label = args.label if args.label.startswith("stub-") else f"stub-{args.label}"
        model = "stub"
    else:
        label = args.label
        model = os.environ.get("MODEL_NAME", "")
        if not model:
            print("[bench] set MODEL_NAME explicitly for live runs (no silent default)")
            return 2

    dirty = bool(_git("status", "--porcelain"))
    if dirty and not args.stub and not args.allow_dirty:
        print("[bench] R4: git tree is dirty; commit first or pass --allow-dirty")
        return 2
    commit = _git("rev-parse", "HEAD") + ("-dirty" if dirty else "")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    rows_path = RESULTS_DIR / f"{label}.jsonl"
    rows = load_rows(rows_path)
    if rows and {r["model"] for r in rows} != {model}:
        print(f"[bench] R3: label {label!r} already holds results for "
              f"{sorted({r['model'] for r in rows})}; use a new label")
        return 2
    done_keys = {(r["task"], r["rep"], r["hidden_sha"]) for r in rows}

    task_ids = [t for t in args.tasks.split(",") if t] or all_task_ids()
    used = 0
    stopped = ""
    for task_id in task_ids:
        task = load_task(task_id)
        try:
            sha = check_frozen(task)
        except BenchError as exc:
            print(f"[bench] R1 skip {task_id}: {exc}")
            continue
        v = validate_task(task)
        if not v.ok:
            print(f"[bench] R1 skip {task_id}: hidden tests invalid: {v.problems}")
            continue
        for rep in range(1, args.reps + 1):
            if (task_id, rep, sha) in done_keys:
                continue
            if used + WORST_CASE_REQUESTS > args.max_requests:
                stopped = f"request budget ({used}/{args.max_requests} used)"
                break
            print(f"[bench] {task_id} rep {rep}/{args.reps}")
            try:
                report = run_pipeline(
                    task.spec, task.target_file, task.test_file,
                    fixture=task.fixture, echo=False,
                )
            except RuntimeError as exc:
                if "HTTP 429" in str(exc):
                    stopped = "rate limited (HTTP 429)"
                    break
                print(f"[bench]   error, not recorded (will retry on resume): {exc}")
                continue
            used += report["requests"]
            hidden = run_hidden(task)
            row = {
                "task": task_id,
                "rep": rep,
                "model": model,
                "commit": commit,
                "hidden_sha": sha,
                "status": report["status"],
                "blocker": report["blocker"],
                "rounds": report["rounds"],
                "requests": report["requests"],
                "seconds": report["seconds"],
                "agent_tests_passing": report["passing_tests"],
                "hidden_outcome": hidden["outcome"],
                "hidden_passed": hidden["passed"],
                "hidden_failed": hidden["failed"],
                "hidden_errors": hidden["errors"],
                "false_green": report["status"] == "done" and hidden["outcome"] != "green",
                "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            # R6: keep the evidence. sample_app/ is reset after every run, so
            # without this the diff and the failing hidden tests are lost.
            artifact = RESULTS_DIR / label / f"{task_id}-rep{rep}.json"
            artifact.parent.mkdir(parents=True, exist_ok=True)
            artifact.write_text(json.dumps({
                **row,
                "agent_log": report["log"],
                "diff": report["diff"],
                "hidden_failures": [
                    ln for ln in hidden["full_log"].splitlines()
                    if ln.startswith(("FAILED ", "ERROR "))
                ],
                "hidden_log": hidden["full_log"][-20000:],
            }, indent=2), encoding="utf-8")
            row["artifact"] = artifact.relative_to(PROJECT_ROOT).as_posix()
            with rows_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
            rows.append(row)
            print(f"[bench]   agent {report['status'].upper()}, hidden "
                  f"{hidden['outcome'].upper()} ({hidden['passed']} passed, "
                  f"{hidden['failed']} failed), {report['requests']} requests")
        if stopped:
            break

    reset_workspace()
    summary_path = RESULTS_DIR / f"{label}.md"
    summary_path.write_text(summarize(rows, label), encoding="utf-8")
    print(summarize(rows, label))
    if stopped:
        print(f"[bench] stopped early: {stopped}. Re-run the same command to resume.")
    print(f"[bench] results: {rows_path.relative_to(PROJECT_ROOT)}, "
          f"{summary_path.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
