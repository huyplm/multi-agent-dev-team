"""HIDDEN evaluation tests for bench task undo_history.

Written by an independent Claude subagent (fresh context, no tools) from
bench/prompts/undo_history.txt only: spec + public signatures. Frozen by
hidden.lock; never edit after seeing agent results.
"""
import copy

from sample_app.tasks import (
    Task,
    TaskHistory,
    add_task,
    complete_task,
    list_tasks,
)


def _snap(tasks):
    return [(t.id, t.title, t.done) for t in tasks]


# ---------- existing behaviour ----------

def test_add_task_still_works():
    tasks = []
    t1 = add_task(tasks, "a")
    t2 = add_task(tasks, "b")
    assert isinstance(t1, Task)
    assert t1.title == "a" and t2.title == "b"
    assert t1.done is False
    assert t1.id != t2.id
    assert tasks == [t1, t2]


def test_list_tasks_still_works():
    tasks = []
    t1 = add_task(tasks, "a")
    t2 = add_task(tasks, "b")
    listed = list_tasks(tasks)
    assert t1 in listed and t2 in listed


def test_complete_task_still_works():
    tasks = []
    t1 = add_task(tasks, "a")
    res = complete_task(tasks, t1.id)
    assert res is t1
    assert t1.done is True
    assert complete_task(tasks, 9999) is None


# ---------- point 1: in place, plain functions not recorded ----------

def test_history_works_in_place():
    tasks = []
    h = TaskHistory(tasks)
    t = h.add("a")
    assert tasks == [t]
    assert tasks[0] is t


def test_history_uses_existing_list_contents():
    tasks = []
    existing = add_task(tasks, "pre")
    h = TaskHistory(tasks)
    res = h.complete(existing.id)
    assert res is existing
    assert tasks[0].done is True
    assert tasks[0] is existing


def test_plain_function_changes_not_recorded():
    tasks = []
    h = TaskHistory(tasks)
    add_task(tasks, "plain")
    assert h.undo() is False
    assert len(tasks) == 1


def test_plain_complete_not_recorded():
    tasks = []
    t = add_task(tasks, "plain")
    h = TaskHistory(tasks)
    complete_task(tasks, t.id)
    assert h.undo() is False
    assert t.done is True


def test_plain_add_after_history_add_not_undone():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = add_task(tasks, "b")
    assert h.undo() is True
    assert a not in tasks
    assert b in tasks
    assert h.undo() is False


# ---------- point 2: add ----------

def test_add_matches_add_task_ids_and_returns_task():
    tasks = []
    mirror = []
    h = TaskHistory(tasks)
    for title in ["x", "y", "z"]:
        t = h.add(title)
        m = add_task(mirror, title)
        assert isinstance(t, Task)
        assert (t.id, t.title, t.done) == (m.id, m.title, m.done)
    assert _snap(tasks) == _snap(mirror)


def test_add_matches_add_task_with_preexisting_tasks():
    tasks = []
    add_task(tasks, "p1")
    add_task(tasks, "p2")
    mirror = copy.deepcopy(tasks)
    h = TaskHistory(tasks)
    t = h.add("new")
    m = add_task(mirror, "new")
    assert t.id == m.id
    assert _snap(tasks) == _snap(mirror)


def test_add_after_undo_uses_same_id_rule_as_add_task():
    tasks = []
    h = TaskHistory(tasks)
    h.add("a")
    h.add("b")
    h.undo()
    mirror = copy.deepcopy(tasks)
    t = h.add("c")
    m = add_task(mirror, "c")
    assert t.id == m.id
    assert _snap(tasks) == _snap(mirror)


# ---------- point 3: complete ----------

def test_complete_returns_same_as_complete_task():
    tasks = []
    h = TaskHistory(tasks)
    t = h.add("a")
    res = h.complete(t.id)
    assert res is t
    assert t.done is True


def test_complete_missing_returns_none_and_not_recorded():
    tasks = []
    h = TaskHistory(tasks)
    h.add("a")
    assert h.complete(12345) is None
    # the only recorded action is the add
    assert h.undo() is True
    assert tasks == []
    assert h.undo() is False


def test_complete_missing_on_empty_history_not_recorded():
    tasks = []
    h = TaskHistory(tasks)
    assert h.complete(1) is None
    assert h.undo() is False


def test_complete_already_done_matches_and_not_recorded():
    tasks = []
    h = TaskHistory(tasks)
    t = h.add("a")
    h.complete(t.id)
    mirror = copy.deepcopy(tasks)
    res = h.complete(t.id)
    mres = complete_task(mirror, t.id)
    if mres is None:
        assert res is None
    else:
        assert res is t
    assert t.done is True
    # one undo reverts the single recorded complete
    assert h.undo() is True
    assert t.done is False
    # next undo reverts the add, not a second complete
    assert h.undo() is True
    assert tasks == []
    assert h.undo() is False


def test_complete_already_done_by_plain_function_not_recorded():
    tasks = []
    t = add_task(tasks, "a")
    complete_task(tasks, t.id)
    h = TaskHistory(tasks)
    h.complete(t.id)
    assert h.undo() is False
    assert t.done is True


def test_complete_targets_correct_task():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    c = h.add("c")
    h.complete(b.id)
    assert (a.done, b.done, c.done) == (False, True, False)
    h.undo()
    assert (a.done, b.done, c.done) == (False, False, False)


# ---------- point 4: undo ----------

def test_undo_empty_returns_false():
    tasks = []
    h = TaskHistory(tasks)
    assert h.undo() is False
    assert tasks == []


def test_undo_empty_does_not_change_existing_list():
    tasks = []
    add_task(tasks, "a")
    before = _snap(tasks)
    h = TaskHistory(tasks)
    assert h.undo() is False
    assert _snap(tasks) == before


def test_undo_add_removes_task():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    assert h.undo() is True
    assert tasks == [a]
    assert b not in tasks


def test_undo_complete_sets_done_false_keeps_task():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.complete(a.id)
    assert h.undo() is True
    assert tasks == [a]
    assert a.done is False


def test_undo_order_is_lifo():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    h.complete(a.id)
    assert h.undo() is True  # undo complete a
    assert a.done is False
    assert tasks == [a, b]
    assert h.undo() is True  # undo add b
    assert tasks == [a]
    assert h.undo() is True  # undo add a
    assert tasks == []
    assert h.undo() is False
    assert tasks == []


def test_undo_add_removes_only_that_task_from_middle():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.add("b")
    c = add_task(tasks, "c")  # plain, unrecorded
    h.undo()  # undo add b
    assert tasks == [a, c]


def test_undo_after_all_undone_returns_false_and_no_change():
    tasks = []
    h = TaskHistory(tasks)
    h.add("a")
    h.undo()
    assert h.undo() is False
    assert tasks == []


# ---------- point 5: redo ----------

def test_redo_empty_returns_false():
    tasks = []
    h = TaskHistory(tasks)
    assert h.redo() is False
    assert tasks == []


def test_redo_without_undo_returns_false():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.complete(a.id)
    before = _snap(tasks)
    assert h.redo() is False
    assert _snap(tasks) == before


def test_redo_add_appends_same_object_to_end():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    h.undo()
    c = add_task(tasks, "c")  # plain; does not clear redo
    assert h.redo() is True
    assert tasks == [a, c, b]
    assert tasks[-1] is b
    assert tasks[-1].id == b.id


def test_redo_add_same_id():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    original_id = a.id
    h.undo()
    assert h.redo() is True
    assert tasks[-1] is a
    assert tasks[-1].id == original_id
    assert tasks[-1].title == "a"


def test_redo_complete_sets_done_true():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.complete(a.id)
    h.undo()
    assert a.done is False
    assert h.redo() is True
    assert a.done is True
    assert tasks == [a]


def test_redo_order_reapplies_most_recently_undone():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    h.complete(a.id)
    h.undo()  # complete a
    h.undo()  # add b
    h.undo()  # add a
    assert tasks == []
    assert h.redo() is True  # add a
    assert tasks == [a]
    assert a.done is False
    assert h.redo() is True  # add b
    assert tasks == [a, b]
    assert a.done is False
    assert h.redo() is True  # complete a
    assert a.done is True
    assert h.redo() is False
    assert tasks == [a, b]


def test_undo_redo_cycle_repeatable():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    for _ in range(3):
        assert h.undo() is True
        assert tasks == []
        assert h.redo() is True
        assert tasks == [a]
    assert h.redo() is False


def test_redo_then_undo_again():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.complete(a.id)
    h.undo()
    h.redo()
    assert h.undo() is True
    assert a.done is False
    assert h.undo() is True
    assert tasks == []


def test_partial_undo_then_redo():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    c = h.add("c")
    h.undo()
    h.undo()
    assert tasks == [a]
    assert h.redo() is True
    assert tasks == [a, b]
    assert h.undo() is True
    assert tasks == [a]
    assert h.redo() is True
    assert h.redo() is True
    assert tasks == [a, b, c]
    assert h.redo() is False


# ---------- point 6: new action clears redo ----------

def test_new_add_clears_redo():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    h.undo()
    c = h.add("c")
    assert h.redo() is False
    assert b not in tasks
    assert tasks == [a, c]


def test_new_complete_clears_redo():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.add("b")
    h.undo()  # remove b
    h.complete(a.id)
    assert h.redo() is False
    assert tasks == [a]
    assert a.done is True


def test_no_op_complete_missing_does_not_clear_redo():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    h.undo()
    assert h.complete(9999) is None
    assert h.redo() is True
    assert tasks == [a, b]


def test_no_op_complete_already_done_does_not_clear_redo():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.complete(a.id)
    b = h.add("b")
    h.undo()  # remove b
    h.complete(a.id)  # already done -> not recorded
    assert h.redo() is True
    assert tasks == [a, b]


def test_plain_function_does_not_clear_redo():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.complete(a.id)
    h.undo()
    add_task(tasks, "plain")
    assert h.redo() is True
    assert a.done is True


def test_undo_after_clear_still_works_on_older_actions():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    h.add("b")
    h.undo()
    c = h.add("c")
    assert h.undo() is True
    assert tasks == [a]
    assert h.undo() is True
    assert tasks == []
    assert h.undo() is False
    assert h.redo() is True
    assert tasks == [a]
    assert h.redo() is True
    assert tasks == [a, c]
    assert h.redo() is False


# ---------- misc ----------

def test_separate_histories_independent():
    t1 = []
    t2 = []
    h1 = TaskHistory(t1)
    h2 = TaskHistory(t2)
    a = h1.add("a")
    assert h2.undo() is False
    assert t1 == [a]
    assert t2 == []


def test_list_tasks_works_with_history_changes():
    tasks = []
    h = TaskHistory(tasks)
    a = h.add("a")
    b = h.add("b")
    h.undo()
    listed = list_tasks(tasks)
    assert a in listed
    assert b not in listed
