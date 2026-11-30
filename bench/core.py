"""Benchmark core: task loading, hidden-test validation, guard rails.

A bench task lives in ``bench/tasks/<id>/``:
  task.json            fixture dir, target file, agent test file name
  spec.md              the spec the agents (and the hidden-test writer) see
  reference/           files that overlay sample_app/ = a correct solution
  mutants.json         deliberately wrong variants of the reference
                       ({name, why, find, replace}, applied to target_file)
  hidden/test_hidden.py  the evaluator's tests; agents never see them
  hidden.lock          sha256 of hidden/ written by `validate --freeze`

Guard rails enforced here (each one raises or returns a failure; none are
advisory):
  G1 hidden tests live outside the agents' scope (sample_app/)
  G2 hidden tests must be RED on the starting fixture (not vacuous)
  G3 hidden tests must be GREEN on the reference (not wrong / over-strict)
  G4 the reference must keep the fixture's own base tests green
  G5 every mutant must be RED (tests have teeth); a mutant whose find
     text is missing or ambiguous is an error, never silently skipped
  G6 hidden tests are frozen: a hash mismatch with hidden.lock blocks
     the task (no rewriting tests after seeing agent results)
"""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from mvp.tools import PROJECT_ROOT, SCOPE, reset_workspace, run_pytest

TASKS_DIR = PROJECT_ROOT / "bench" / "tasks"


class BenchError(Exception):
    """A task definition is invalid (bad mutant, missing file, ...)."""


@dataclass
class BenchTask:
    id: str
    dir: Path
    fixture: Path
    target_file: str
    test_file: str
    difficulty: str = ""
    kind: str = ""

    @property
    def spec(self) -> str:
        return (self.dir / "spec.md").read_text(encoding="utf-8")

    @property
    def hidden_dir(self) -> Path:
        return self.dir / "hidden"

    @property
    def hidden_tests(self) -> list[Path]:
        return sorted(self.hidden_dir.glob("test_*.py"))

    @property
    def lock_file(self) -> Path:
        return self.dir / "hidden.lock"

    def mutants(self) -> list[dict]:
        path = self.dir / "mutants.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def load_task(task_id: str) -> BenchTask:
    d = TASKS_DIR / task_id
    meta = json.loads((d / "task.json").read_text(encoding="utf-8"))
    return BenchTask(
        id=meta["id"],
        dir=d,
        fixture=PROJECT_ROOT / meta["fixture"],
        target_file=meta["target_file"],
        test_file=meta["test_file"],
        difficulty=meta.get("difficulty", ""),
        kind=meta.get("kind", ""),
    )


def all_task_ids() -> list[str]:
    return sorted(p.parent.name for p in TASKS_DIR.glob("*/task.json"))


# --- workspace states ------------------------------------------------------

def _overlay(src_dir: Path) -> None:
    """Copy every file under src_dir onto sample_app/ (same relative path)."""
    for f in src_dir.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            dest = SCOPE / f.relative_to(src_dir)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dest)


def apply_mutant(source: str, mutant: dict) -> str:
    """Apply one find/replace mutant. The find text must occur exactly once."""
    count = source.count(mutant["find"])
    if count != 1:
        raise BenchError(
            f"mutant {mutant.get('name')!r}: find text occurs {count} times "
            "(must be exactly 1)"
        )
    return source.replace(mutant["find"], mutant["replace"])


def materialize(task: BenchTask, state: str, mutant: dict | None = None) -> None:
    """Build sample_app/ as 'fixture', 'reference' or 'mutant'."""
    reset_workspace(task.fixture)
    if state in ("reference", "mutant"):
        _overlay(task.dir / "reference")
    if state == "mutant":
        target = PROJECT_ROOT / task.target_file
        target.write_text(
            apply_mutant(target.read_text(encoding="utf-8"), mutant), encoding="utf-8"
        )


# --- hidden tests ----------------------------------------------------------

def check_hidden_location(task: BenchTask) -> None:
    """G1: hidden tests must not be reachable through the agents' tools."""
    if not task.hidden_tests:
        raise BenchError(f"{task.id}: no hidden tests in {task.hidden_dir}")
    for path in task.hidden_tests:
        resolved = path.resolve()
        if resolved == SCOPE or SCOPE in resolved.parents:
            raise BenchError(f"{task.id}: hidden test {path} is inside agent scope")


def hidden_sha(task: BenchTask) -> str:
    h = hashlib.sha256()
    for path in task.hidden_tests:
        h.update(path.name.encode())
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def check_frozen(task: BenchTask) -> str:
    """G6: the hidden tests must match hidden.lock. Returns the hash."""
    if not task.lock_file.exists():
        raise BenchError(f"{task.id}: hidden tests not frozen (run validate --freeze)")
    locked = task.lock_file.read_text(encoding="utf-8").strip()
    current = hidden_sha(task)
    if locked != current:
        raise BenchError(
            f"{task.id}: hidden tests changed after freeze "
            f"(lock {locked[:12]}, now {current[:12]})"
        )
    return current


def run_hidden(task: BenchTask) -> dict:
    """Run the hidden tests against whatever is in sample_app/ now."""
    return run_pytest([str(p) for p in task.hidden_tests])


# --- validation ------------------------------------------------------------

@dataclass
class Validation:
    task_id: str
    ok: bool = True
    problems: list[str] = field(default_factory=list)
    mutants_killed: int = 0
    mutants_total: int = 0
    survivors: list[str] = field(default_factory=list)

    def fail(self, msg: str) -> None:
        self.ok = False
        self.problems.append(msg)


def validate_task(task: BenchTask) -> Validation:
    """Run G1-G5 for one task (G6 is checked separately by the runner)."""
    v = Validation(task.id)
    try:
        check_hidden_location(task)
        mutants = task.mutants()
        if not mutants:
            v.fail("G5: no mutants defined (tests would have no teeth check)")

        materialize(task, "fixture")
        r = run_hidden(task)
        if r["outcome"] != "red":
            v.fail(f"G2: hidden tests are {r['outcome']} on the starting fixture "
                   "(expected red)")

        materialize(task, "reference")
        r = run_hidden(task)
        if r["outcome"] != "green":
            v.fail(f"G3: hidden tests are {r['outcome']} on the reference "
                   f"(expected green)\n{r['log']}")
        base = run_pytest()  # the fixture's own tests in sample_app/tests
        if base["outcome"] != "green":
            v.fail(f"G4: reference breaks the base tests ({base['outcome']})")

        v.mutants_total = len(mutants)
        for m in mutants:
            materialize(task, "mutant", m)
            r = run_hidden(task)
            if r["outcome"] == "red":
                v.mutants_killed += 1
            elif r["outcome"] == "green":
                v.survivors.append(m["name"])
                v.fail(f"G5: mutant {m['name']!r} survived ({m.get('why', '')})")
            else:
                v.fail(f"G5: mutant {m['name']!r} is broken, fix the mutant "
                       f"(hidden run {r['outcome']})")
    except BenchError as exc:
        v.fail(str(exc))
    finally:
        reset_workspace()  # leave the default pristine working copy behind
    return v
