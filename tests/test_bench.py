"""Tests for the benchmark harness itself (fast: no model, no pytest runs)."""
from __future__ import annotations

from pathlib import Path

import pytest

import bench.core as core
from bench.core import BenchError, BenchTask, all_task_ids, apply_mutant, load_task
from bench.run import summarize
from bench.writer_prompt import build_prompt


# --- mutants ----------------------------------------------------------------

def test_apply_mutant_replaces_exactly_once():
    assert apply_mutant("a < b", {"name": "m", "find": "<", "replace": "<="}) == "a <= b"


@pytest.mark.parametrize("source", ["no match here", "x < y < z"])
def test_apply_mutant_rejects_missing_or_ambiguous_find(source):
    with pytest.raises(BenchError):
        apply_mutant(source, {"name": "m", "find": " < y", "replace": ""}
                     if source == "no match here" else {"name": "m", "find": "<", "replace": ""})


@pytest.mark.parametrize("task_id", all_task_ids())
def test_every_mutant_applies_to_its_reference(task_id):
    """Static G5 check: a typo in mutants.json fails here, not mid-validation."""
    task = load_task(task_id)
    ref = (task.dir / "reference" / Path(task.target_file).relative_to("sample_app"))
    source = ref.read_text(encoding="utf-8")
    for m in task.mutants():
        assert apply_mutant(source, m) != source, m["name"]


# --- G1 location / G6 freeze -------------------------------------------------

def _fake_task(tmp_path: Path, hidden_dir: Path) -> BenchTask:
    hidden_dir.mkdir(parents=True, exist_ok=True)
    # write_bytes: write_text would turn \n into \r\n on Windows
    (hidden_dir / "test_hidden.py").write_bytes(b"def test_x():\n    assert True\n")
    task = BenchTask("fake", tmp_path, tmp_path, "sample_app/tasks.py", "t.py")
    # point the task's hidden dir at hidden_dir
    object.__setattr__(task, "dir", hidden_dir.parent)
    return task


def test_hidden_tests_inside_agent_scope_are_rejected(tmp_path, monkeypatch):
    scope = tmp_path / "sample_app"
    monkeypatch.setattr(core, "SCOPE", scope)
    task = _fake_task(tmp_path, scope / "hidden")
    with pytest.raises(BenchError, match="inside agent scope"):
        core.check_hidden_location(task)


def test_hidden_tests_outside_scope_are_accepted(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "SCOPE", tmp_path / "sample_app")
    task = _fake_task(tmp_path, tmp_path / "bench_task" / "hidden")
    core.check_hidden_location(task)


def test_freeze_detects_missing_lock_and_changes(tmp_path):
    task = _fake_task(tmp_path, tmp_path / "t" / "hidden")
    with pytest.raises(BenchError, match="not frozen"):
        core.check_frozen(task)
    task.lock_file.write_text(core.hidden_sha(task) + "\n")
    assert core.check_frozen(task) == core.hidden_sha(task)
    (task.hidden_dir / "test_hidden.py").write_text("def test_x():\n    assert False\n")
    with pytest.raises(BenchError, match="changed after freeze"):
        core.check_frozen(task)


def test_freeze_hash_ignores_line_endings(tmp_path):
    task = _fake_task(tmp_path, tmp_path / "t" / "hidden")
    lf = core.hidden_sha(task)
    f = task.hidden_dir / "test_hidden.py"
    f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
    assert core.hidden_sha(task) == lf


# --- writer prompt leak guard ------------------------------------------------

@pytest.mark.parametrize("task_id", all_task_ids())
def test_writer_prompt_never_leaks_the_reference(task_id):
    """No line that exists only in the reference may reach the test writer."""
    task = load_task(task_id)
    rel = Path(task.target_file).relative_to("sample_app")
    fixture_src = (task.fixture / rel).read_text(encoding="utf-8")
    # A reference line only "leaks" if it is new logic: fragments of the
    # public API already in the fixture (e.g. a multi-line signature piece
    # like "def add_task(") are not secrets.
    ref_only = [
        ln.strip() for ln in
        (task.dir / "reference" / rel).read_text(encoding="utf-8").splitlines()
        if len(ln.strip()) > 12 and ln.strip() not in fixture_src
    ]
    assert ref_only, "guard would be vacuous: reference adds no new lines"
    prompt = build_prompt(task_id)
    leaked = [ln for ln in ref_only if ln in prompt]
    assert not leaked, leaked


# --- scoring -----------------------------------------------------------------

def _row(task, status, hidden):
    return {"task": task, "rep": 1, "model": "m", "commit": "abc1234def",
            "status": status, "hidden_outcome": hidden, "rounds": 0,
            "requests": 2, "seconds": 10.0,
            "false_green": status == "done" and hidden != "green"}


def test_summary_counts_false_green_and_states_sample_size():
    rows = [_row("a", "done", "green"), _row("b", "done", "red"),
            _row("c", "blocked", "red")]
    md = summarize(rows, "x")
    assert "| a | 1 | 1/1 | 1/1 | 0 |" in md
    assert "| b | 1 | 1/1 | 0/1 | 1 |" in md          # agent DONE, hidden red
    assert "| **total** | 3 | 2/3 | 1/3 | 1 |" in md
    assert "not a general success rate" in md
