"""HIDDEN evaluation tests for bench task priority.

Written by an independent Claude subagent (fresh context, no tools) from
bench/prompts/priority.txt only: spec + public signatures. Frozen by
hidden.lock; never edit after seeing agent results.
"""
import pytest

from sample_app.tasks import (
    Task,
    add_task,
    complete_task,
    list_tasks,
    tasks_by_priority,
)


# ---------- 1. Task.priority field ----------

def test_task_priority_defaults_to_medium():
    t = Task(id=1, title="a")
    assert t.priority == "medium"


def test_task_priority_can_be_set():
    for p in ("low", "medium", "high"):
        t = Task(id=1, title="a", priority=p)
        assert t.priority == p


def test_task_existing_fields_unchanged():
    t = Task(id=7, title="x")
    assert t.id == 7
    assert t.title == "x"
    assert t.done is False


# ---------- 2. add_task with priority ----------

def test_add_task_default_priority_is_medium():
    tasks = []
    t = add_task(tasks, "write report")
    assert t.priority == "medium"
    assert tasks[-1].priority == "medium"


@pytest.mark.parametrize("p", ["low", "medium", "high"])
def test_add_task_accepts_each_valid_priority(p):
    tasks = []
    t = add_task(tasks, "job", priority=p)
    assert t.priority == p
    assert len(tasks) == 1
    assert tasks[0] is t


def test_add_task_priority_positional():
    tasks = []
    t = add_task(tasks, "job", "high")
    assert t.priority == "high"


@pytest.mark.parametrize("bad", ["urgent", "HIGH", "High", "", " low", "med", None, 1])
def test_add_task_invalid_priority_raises(bad):
    tasks = []
    with pytest.raises(ValueError):
        add_task(tasks, "job", priority=bad)
    assert tasks == []


def test_add_task_invalid_priority_does_not_modify_nonempty_list():
    tasks = []
    first = add_task(tasks, "first", priority="low")
    with pytest.raises(ValueError):
        add_task(tasks, "bad", priority="critical")
    assert len(tasks) == 1
    assert tasks[0] is first
    assert tasks[0].title == "first"


def test_add_task_after_invalid_still_works():
    tasks = []
    with pytest.raises(ValueError):
        add_task(tasks, "bad", priority="nope")
    t = add_task(tasks, "good", priority="high")
    assert len(tasks) == 1
    assert tasks[0] is t
    assert t.title == "good"


# ---------- 3. tasks_by_priority ----------

def _make(specs):
    # specs: list of (title, priority, done)
    return [Task(id=i + 1, title=ti, done=d, priority=p)
            for i, (ti, p, d) in enumerate(specs)]


def test_tasks_by_priority_orders_high_medium_low():
    tasks = _make([
        ("l", "low", False),
        ("m", "medium", False),
        ("h", "high", False),
    ])
    result = tasks_by_priority(tasks)
    assert [t.title for t in result] == ["h", "m", "l"]


def test_tasks_by_priority_is_not_alphabetical():
    # alphabetical on priority string would give high, low, medium
    tasks = _make([
        ("m", "medium", False),
        ("l", "low", False),
        ("h", "high", False),
    ])
    assert [t.priority for t in tasks_by_priority(tasks)] == ["high", "medium", "low"]


def test_tasks_by_priority_stable_within_same_priority():
    tasks = _make([
        ("l1", "low", False),
        ("h1", "high", False),
        ("m1", "medium", False),
        ("l2", "low", False),
        ("h2", "high", False),
        ("m2", "medium", False),
        ("h3", "high", False),
        ("l3", "low", False),
    ])
    result = tasks_by_priority(tasks)
    assert [t.title for t in result] == ["h1", "h2", "h3", "m1", "m2", "l1", "l2", "l3"]


def test_tasks_by_priority_excludes_done_tasks():
    tasks = _make([
        ("h_done", "high", True),
        ("m_open", "medium", False),
        ("l_done", "low", True),
        ("l_open", "low", False),
        ("h_open", "high", False),
    ])
    result = tasks_by_priority(tasks)
    assert [t.title for t in result] == ["h_open", "m_open", "l_open"]
    assert all(not t.done for t in result)


def test_tasks_by_priority_all_done_returns_empty():
    tasks = _make([("a", "high", True), ("b", "low", True)])
    assert list(tasks_by_priority(tasks)) == []


def test_tasks_by_priority_empty_list():
    assert list(tasks_by_priority([])) == []


def test_tasks_by_priority_returns_same_task_objects():
    tasks = _make([("a", "low", False), ("b", "high", False)])
    result = tasks_by_priority(tasks)
    assert result[0] is tasks[1]
    assert result[1] is tasks[0]


def test_tasks_by_priority_does_not_modify_input():
    tasks = _make([
        ("l", "low", False),
        ("d", "high", True),
        ("m", "medium", False),
        ("h", "high", False),
    ])
    snapshot = list(tasks)
    snapshot_fields = [(t.id, t.title, t.done, t.priority) for t in tasks]
    tasks_by_priority(tasks)
    assert len(tasks) == 4
    assert all(a is b for a, b in zip(tasks, snapshot))
    assert [(t.id, t.title, t.done, t.priority) for t in tasks] == snapshot_fields


def test_tasks_by_priority_result_is_independent_list():
    tasks = _make([("a", "high", False), ("b", "low", False)])
    result = tasks_by_priority(tasks)
    assert result is not tasks
    result.clear()
    assert len(tasks) == 2


def test_tasks_by_priority_with_add_task_and_complete_task():
    tasks = []
    a = add_task(tasks, "a", priority="low")
    b = add_task(tasks, "b")
    c = add_task(tasks, "c", priority="high")
    d = add_task(tasks, "d", priority="high")
    complete_task(tasks, c.id)
    result = tasks_by_priority(tasks)
    assert [t.title for t in result] == ["d", "b", "a"]


# ---------- existing behaviour ----------

def test_add_task_appends_and_returns_task():
    tasks = []
    t = add_task(tasks, "buy milk")
    assert isinstance(t, Task)
    assert t.title == "buy milk"
    assert t.done is False
    assert tasks == [t]


def test_add_task_assigns_distinct_ids():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b", priority="high")
    c = add_task(tasks, "c", priority="low")
    assert len({a.id, b.id, c.id}) == 3
    assert [t.title for t in tasks] == ["a", "b", "c"]


def test_complete_task_marks_done():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b", priority="high")
    result = complete_task(tasks, b.id)
    assert result is b
    assert b.done is True
    assert a.done is False
    assert b.priority == "high"


def test_complete_task_unknown_id_returns_none():
    tasks = []
    a = add_task(tasks, "a")
    assert complete_task(tasks, a.id + 1000) is None
    assert a.done is False


def test_list_tasks_includes_open_tasks():
    tasks = []
    a = add_task(tasks, "a", priority="low")
    b = add_task(tasks, "b", priority="high")
    result = list_tasks(tasks)
    assert a in result
    assert b in result
