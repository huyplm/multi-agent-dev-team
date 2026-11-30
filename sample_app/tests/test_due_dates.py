"""Tests for due-date support (written by the Tester agent from the spec)."""

from datetime import date

from sample_app.tasks import add_task, overdue_tasks


def test_add_task_with_due_date():
    tasks = []
    t = add_task(tasks, "Write report", due_date=date(2026, 12, 5))
    assert t.due_date == date(2026, 12, 5)
    assert tasks[0].due_date == date(2026, 12, 5)


def test_add_task_without_due_date_defaults_none():
    tasks = []
    t = add_task(tasks, "No date")
    assert t.due_date is None


def test_overdue_tasks_returns_only_incomplete_before_today():
    tasks = []
    add_task(tasks, "Overdue", due_date=date(2026, 11, 1))
    add_task(tasks, "Today", due_date=date(2026, 12, 1))
    add_task(tasks, "Future", due_date=date(2026, 12, 31))
    add_task(tasks, "No date")
    done = add_task(tasks, "Overdue but done", due_date=date(2026, 10, 1))
    done.done = True
    result = overdue_tasks(tasks, date(2026, 12, 1))
    assert [t.title for t in result] == ["Overdue"]


def test_overdue_tasks_sorted_by_due_date():
    tasks = []
    add_task(tasks, "Later overdue", due_date=date(2026, 11, 20))
    add_task(tasks, "Earlier overdue", due_date=date(2026, 11, 5))
    result = overdue_tasks(tasks, date(2026, 12, 1))
    assert [t.title for t in result] == ["Earlier overdue", "Later overdue"]


def test_existing_behaviour_unchanged():
    tasks = []
    add_task(tasks, "A")
    assert len(tasks) == 1
