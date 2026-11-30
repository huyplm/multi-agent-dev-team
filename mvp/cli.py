"""CLI for MVP step 1: run the Tester + Dev pipeline on the fixed task.

Usage (from the project root; on Windows use .venv\\Scripts\\python):
    .venv/bin/python -m mvp.cli --stub          # no key needed
    .venv/bin/python -m mvp.cli                 # live, needs OPENROUTER_API_KEY
    .venv/bin/python -m mvp.cli --reset --stub  # fresh sample app, then run
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mvp.agents import MAX_ROUNDS  # noqa: E402
from mvp.pipeline import run_pipeline  # noqa: E402
from mvp.tools import (  # noqa: E402
    DEFAULT_TARGET_FILE,
    DEFAULT_TEST_FILE,
    PROJECT_ROOT,
    SCOPE,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="MVP step 1: Tester + Dev")
    parser.add_argument("--stub", action="store_true", help="use canned model replies")
    parser.add_argument("--reset", action="store_true",
                        help="rebuild sample_app/ from fixtures/sample_app_pristine/ first")
    parser.add_argument("--max-rounds", type=int, default=3)
    args = parser.parse_args()

    if args.stub:
        os.environ["MVP_STUB"] = "1"
    reset = args.reset or not SCOPE.exists()
    if reset:
        print("[CLI] sample_app/ rebuilt from the pristine fixture")
    if args.max_rounds != MAX_ROUNDS:
        print(f"[CLI] note: --max-rounds {args.max_rounds} ignored in MVP step 1 "
              f"(fixed at {MAX_ROUNDS})")

    print("[CLI] starting run (Tester writes tests first, Dev implements)")
    report = run_pipeline(
        (PROJECT_ROOT / "TASK.md").read_text(encoding="utf-8"),
        DEFAULT_TARGET_FILE,
        DEFAULT_TEST_FILE,
        reset=reset,
    )
    report["model"] = "stub" if args.stub else os.environ.get("MODEL_NAME", "default")

    status = report["status"]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (PROJECT_ROOT / "runs").mkdir(exist_ok=True)
    (PROJECT_ROOT / "runs" / f"run-{stamp}.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(f"[CLI] run finished: {status.upper()} "
          f"({report['passing_tests']} passed, {report['failing_tests']} failed, "
          f"{report['error_tests']} errors, {report['rounds']} fix round(s), "
          f"{report['requests']} model request(s))")
    print(f"[CLI] report saved to runs/run-{stamp}.json")
    if status == "done":
        print("[CLI] final diff:\n" + report["diff"])
    return 0 if status == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
