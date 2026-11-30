"""HIDDEN evaluation tests for bench task unique_ids.

Written by an independent Claude subagent (fresh context, no tools) from
bench/prompts/unique_ids.txt only: spec + public signatures. Frozen by
hidden.lock; never edit after seeing agent results.
"""
from sample_app.tasks import Task, add_task, list_tasks, complete_task, remove_task


def _ids(tasks):
    return [t.id for t in tasks]


# ---- add_task: id assignment ----

def test_add_to_empty_list_gets_id_1():
    tasks = []
    t = add_task(tasks, "first")
    assert t.id == 1
    assert t.title == "first"
    assert t.done is False
    assert tasks == [t]


def test_add_returns_task_instance_appended_to_list():
    tasks = []
    t = add_task(tasks, "a")
    assert isinstance(t, Task)
    assert tasks[-1] is t


def test_sequential_adds_get_increasing_ids():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b")
    c = add_task(tasks, "c")
    assert (a.id, b.id, c.id) == (1, 2, 3)
    assert _ids(tasks) == [1, 2, 3]


def test_add_uses_max_plus_one_not_len_plus_one():
    tasks = [Task(id=5, title="x"), Task(id=2, title="y")]
    t = add_task(tasks, "z")
    assert t.id == 6


def test_add_uses_max_not_last_element():
    tasks = [Task(id=10, title="x"), Task(id=3, title="y")]
    t = add_task(tasks, "z")
    assert t.id == 11


def test_add_with_single_existing_task():
    tasks = [Task(id=7, title="only")]
    t = add_task(tasks, "next")
    assert t.id == 8


def test_add_after_removing_middle_task_keeps_ids_unique():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    add_task(tasks, "c")
    remove_task(tasks, 2)
    t = add_task(tasks, "d")
    assert t.id == 4
    ids = _ids(tasks)
    assert len(ids) == len(set(ids))
    assert ids == [1, 3, 4]


def test_add_after_removing_first_task_keeps_ids_unique():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    add_task(tasks, "c")
    remove_task(tasks, 1)
    t = add_task(tasks, "d")
    assert t.id == 4
    ids = _ids(tasks)
    assert len(ids) == len(set(ids))


def test_add_after_removing_last_task_uses_current_max():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    add_task(tasks, "c")
    remove_task(tasks, 3)
    t = add_task(tasks, "d")
    assert t.id == 3
    assert _ids(tasks) == [1, 2, 3]


def test_add_after_removing_all_tasks_restarts_at_1():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    remove_task(tasks, 1)
    remove_task(tasks, 2)
    assert tasks == []
    t = add_task(tasks, "c")
    assert t.id == 1


def test_many_add_remove_cycles_keep_ids_unique():
    tasks = []
    for i in range(5):
        add_task(tasks, f"t{i}")
    remove_task(tasks, 2)
    remove_task(tasks, 4)
    add_task(tasks, "n1")
    add_task(tasks, "n2")
    remove_task(tasks, 1)
    add_task(tasks, "n3")
    ids = _ids(tasks)
    assert len(ids) == len(set(ids))
    assert ids == [3, 5, 6, 7, 8]


def test_add_does_not_change_existing_tasks():
    tasks = [Task(id=1, title="a", done=True), Task(id=4, title="b")]
    add_task(tasks, "c")
    assert tasks[0] == Task(id=1, title="a", done=True)
    assert tasks[1] == Task(id=4, title="b", done=False)
    assert len(tasks) == 3


def test_add_does_not_share_state_between_lists():
    l1 = []
    l2 = []
    add_task(l1, "a")
    add_task(l1, "b")
    t = add_task(l2, "c")
    assert t.id == 1


# ---- remove_task ----

def test_remove_returns_removed_task_and_removes_it():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b")
    c = add_task(tasks, "c")
    removed = remove_task(tasks, 2)
    assert removed is b
    assert tasks == [a, c]


def test_remove_preserves_order_of_remaining():
    tasks = [Task(id=3, title="c"), Task(id=1, title="a"), Task(id=2, title="b")]
    removed = remove_task(tasks, 1)
    assert removed == Task(id=1, title="a")
    assert _ids(tasks) == [3, 2]


def test_remove_by_id_not_by_index():
    tasks = [Task(id=10, title="x"), Task(id=0, title="y"), Task(id=1, title="z")]
    removed = remove_task(tasks, 1)
    assert removed.title == "z"
    assert _ids(tasks) == [10, 0]


def test_remove_missing_id_returns_none_and_list_unchanged():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    snapshot = list(tasks)
    snapshot_vals = [Task(t.id, t.title, t.done) for t in tasks]
    assert remove_task(tasks, 99) is None
    assert tasks == snapshot
    assert tasks == snapshot_vals
    assert len(tasks) == 2


def test_remove_from_empty_list_returns_none():
    tasks = []
    assert remove_task(tasks, 1) is None
    assert tasks == []


def test_remove_same_id_twice_second_returns_none():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    assert remove_task(tasks, 1) is not None
    assert remove_task(tasks, 1) is None
    assert _ids(tasks) == [2]


def test_remove_only_one_task():
    tasks = [Task(id=1, title="a"), Task(id=2, title="b"), Task(id=3, title="c")]
    remove_task(tasks, 2)
    assert len(tasks) == 2


def test_remove_returns_done_state_intact():
    tasks = []
    add_task(tasks, "a")
    complete_task(tasks, 1)
    removed = remove_task(tasks, 1)
    assert removed.done is True
    assert removed.title == "a"


# ---- list_tasks ----

def test_list_tasks_returns_all_in_order():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b")
    assert list_tasks(tasks) == [a, b]


def test_list_tasks_empty():
    assert list_tasks([]) == []


def test_list_tasks_reflects_removal():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    add_task(tasks, "c")
    remove_task(tasks, 2)
    assert _ids(list_tasks(tasks)) == [1, 3]


def test_list_tasks_includes_completed():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    complete_task(tasks, 1)
    listed = list_tasks(tasks)
    assert _ids(listed) == [1, 2]
    assert listed[0].done is True
    assert listed[1].done is False


# ---- complete_task ----

def test_complete_task_marks_done_and_returns_it():
    tasks = []
    add_task(tasks, "a")
    b = add_task(tasks, "b")
    result = complete_task(tasks, 2)
    assert result is b
    assert b.done is True
    assert tasks[0].done is False


def test_complete_task_missing_returns_none():
    tasks = []
    add_task(tasks, "a")
    assert complete_task(tasks, 42) is None
    assert tasks[0].done is False


def test_complete_task_after_removal_targets_correct_id():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    add_task(tasks, "c")
    remove_task(tasks, 2)
    d = add_task(tasks, "d")
    result = complete_task(tasks, d.id)
    assert result is d
    assert d.done is True
    assert [t.done for t in tasks] == [False, False, True]


def test_complete_removed_id_returns_none():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    remove_task(tasks, 1)
    assert complete_task(tasks, 1) is None
    assert tasks[0].done is False


# ---- Task dataclass ----

def test_task_default_done_false():
    t = Task(id=1, title="x")
    assert t.done is False
    assert t.id == 1
    assert t.title == "x"
