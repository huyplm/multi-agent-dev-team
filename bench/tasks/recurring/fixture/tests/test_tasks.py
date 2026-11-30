"""Base tests for the starting version of sample_app.tasks."""

from sample_app.tasks import add_task, complete_task, list_tasks


def test_add_task_assigns_incrementing_ids():
    tasks = []
    a = add_task(tasks, "A")
    b = add_task(tasks, "B")
    assert (a.id, b.id) == (1, 2)
    assert [t.title for t in list_tasks(tasks)] == ["A", "B"]


def test_complete_task_marks_done():
    tasks = []
    t = add_task(tasks, "A")
    assert complete_task(tasks, t.id) is t
    assert t.done is True


def test_complete_unknown_task_returns_none():
    tasks = []
    assert complete_task(tasks, 99) is None
