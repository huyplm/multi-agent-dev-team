"""Validate (and optionally freeze) the hidden tests of bench tasks.

    python -m bench.validate                 # all tasks, G1-G6
    python -m bench.validate due_date        # one task
    python -m bench.validate --freeze        # validate, then write hidden.lock

--freeze only writes a lock for a task that passes G1-G5, and refuses to
overwrite an existing lock unless --refreeze is given (re-freezing after
seeing agent results defeats the purpose; do it only when the SPEC changed).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bench.core import (  # noqa: E402
    BenchError,
    all_task_ids,
    check_frozen,
    hidden_sha,
    load_task,
    validate_task,
)


def main() -> int:
    p = argparse.ArgumentParser(description="validate bench hidden tests")
    p.add_argument("tasks", nargs="*", help="task ids (default: all)")
    p.add_argument("--freeze", action="store_true", help="write hidden.lock if valid")
    p.add_argument("--refreeze", action="store_true",
                   help="allow overwriting an existing hidden.lock")
    args = p.parse_args()

    all_ok = True
    for task_id in args.tasks or all_task_ids():
        task = load_task(task_id)
        v = validate_task(task)
        frozen = ""
        if v.ok:
            try:
                check_frozen(task)
                frozen = "frozen"
            except BenchError as exc:
                if args.freeze and (not task.lock_file.exists() or args.refreeze):
                    task.lock_file.write_text(hidden_sha(task) + "\n", encoding="utf-8")
                    frozen = "frozen now"
                else:
                    v.fail(f"G6: {exc}")
        mark = "OK  " if v.ok else "FAIL"
        print(f"[{mark}] {task_id}: mutants killed {v.mutants_killed}/{v.mutants_total}"
              + (f", {frozen}" if frozen else ""))
        for problem in v.problems:
            print(f"       - {problem}")
        all_ok &= v.ok
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
