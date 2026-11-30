"""CLI for MVP step 1: run the Tester + Dev pipeline on the fixed task.

Usage (from the project root):
    .venv/bin/python -m mvp.cli --stub        # no key needed
    .venv/bin/python -m mvp.cli               # live, needs OPENROUTER_API_KEY
    .venv/bin/python -m mvp.cli --reset --stub  # restore sample app, then run
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mvp.graph import build_graph  # noqa: E402
from mvp.tools import PROJECT_ROOT, SCOPE  # noqa: E402

ORIGINAL = SCOPE / "tasks.py.orig"
GENERATED_TEST = SCOPE / "tests" / "test_due_dates.py"


def reset_sample_app() -> None:
    if ORIGINAL.exists():
        (SCOPE / "tasks.py").write_text(ORIGINAL.read_text(), encoding="utf-8")
    if GENERATED_TEST.exists():
        GENERATED_TEST.unlink()
    print("[CLI] sample app reset to its starting state")


def main() -> int:
    parser = argparse.ArgumentParser(description="MVP step 1: Tester + Dev")
    parser.add_argument("--stub", action="store_true", help="use canned model replies")
    parser.add_argument("--reset", action="store_true", help="reset sample app first")
    parser.add_argument("--max-rounds", type=int, default=3)
    args = parser.parse_args()

    if args.stub:
        os.environ["MVP_STUB"] = "1"
    if args.reset:
        reset_sample_app()

    # Keep a pristine copy for --reset and for the final diff.
    if not ORIGINAL.exists():
        ORIGINAL.write_text((SCOPE / "tasks.py").read_text(), encoding="utf-8")

    from mvp.agents import MAX_ROUNDS  # noqa: E402

    if args.max_rounds != MAX_ROUNDS:
        print(f"[CLI] note: --max-rounds {args.max_rounds} ignored in MVP step 1 "
              f"(fixed at {MAX_ROUNDS})")

    task_spec = (PROJECT_ROOT / "TASK.md").read_text(encoding="utf-8")
    graph = build_graph()
    state: dict = {
        "requirement": "Add due-date support to sample_app.tasks",
        "task_spec": task_spec,
        "test_file": "",
        "phase": "red_check",
        "implemented": False,
        "passing_tests": 0,
        "failing_tests": 0,
        "last_test_log": "",
        "rounds": 0,
        "status": "running",
        "blocker": "",
        "log": [],
    }
    print("[CLI] starting run (Tester writes tests first, Dev implements)")
    for event in graph.stream(state, {"recursion_limit": 25}):
        for _node, update in event.items():
            for line in update.get("log", []):
                print(line, flush=True)
            for key, value in update.items():
                if key == "log":
                    state["log"].extend(value)
                else:
                    state[key] = value

    status = state.get("status", "blocked")
    before = ORIGINAL.read_text().splitlines()
    after = (SCOPE / "tasks.py").read_text().splitlines()
    diff = "\n".join(
        difflib.unified_diff(before, after, "tasks.py (before)", "tasks.py (after)")
    )
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (PROJECT_ROOT / "runs").mkdir(exist_ok=True)
    report = {
        "status": status,
        "blocker": state.get("blocker", ""),
        "rounds": state.get("rounds", 0),
        "passing_tests": state.get("passing_tests", 0),
        "failing_tests": state.get("failing_tests", 0),
        "test_file": state.get("test_file", ""),
        "diff": diff,
    }
    (PROJECT_ROOT / "runs" / f"run-{stamp}.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(f"[CLI] run finished: {status.upper()} "
          f"({report['passing_tests']} passed, {report['failing_tests']} failed, "
          f"{report['rounds']} fix round(s))")
    print(f"[CLI] report saved to runs/run-{stamp}.json")
    if status == "done":
        print("[CLI] final diff:\n" + diff)
    return 0 if status == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
