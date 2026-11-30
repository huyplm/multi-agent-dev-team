"""HIDDEN evaluation tests for bench task due_date.

Written by an independent Claude subagent (fresh context, no tools) from
bench/prompts/due_date.txt only: spec + public signatures. Frozen by
hidden.lock; never edit after seeing agent results.
"""
from datetime import date

import pytest  # noqa: F401  (kept as written by the test writer)

from sample_app.tasks import Task, add_task, list_tasks, complete_task, overdue_tasks


# ---------------------------------------------------------------- Task field

def test_task_due_date_defaults_to_none():
    t = Task(id=1, title="a")
    assert t.due_date is None
    assert t.done is False


def test_task_accepts_due_date_keyword():
    d = date(2024, 5, 1)
    t = Task(id=1, title="a", due_date=d)
    assert t.due_date == d
    assert t.done is False


def test_task_accepts_all_fields_keyword():
    d = date(2024, 5, 1)
    t = Task(id=3, title="b", done=True, due_date=d)
    assert t.id == 3
    assert t.title == "b"
    assert t.done is True
    assert t.due_date == d


def test_task_existing_positional_construction_still_works():
    t = Task(7, "x")
    assert t.id == 7
    assert t.title == "x"
    assert t.done is False
    assert t.due_date is None
    t2 = Task(8, "y", True)
    assert t2.done is True
    assert t2.due_date is None


# ---------------------------------------------------------------- add_task

def test_add_task_without_due_date_has_none():
    tasks = []
    t = add_task(tasks, "write report")
    assert t.due_date is None
    assert t.title == "write report"
    assert t.done is False


def test_add_task_with_due_date_keyword():
    tasks = []
    d = date(2024, 3, 15)
    t = add_task(tasks, "pay bills", due_date=d)
    assert isinstance(t, Task)
    assert t.due_date == d
    assert t.title == "pay bills"
    assert t.done is False


def test_add_task_with_due_date_positional():
    tasks = []
    d = date(2024, 3, 15)
    t = add_task(tasks, "pay bills", d)
    assert t.due_date == d


def test_add_task_explicit_none_due_date():
    tasks = []
    t = add_task(tasks, "x", due_date=None)
    assert t.due_date is None


def test_add_task_appends_to_list():
    tasks = []
    t1 = add_task(tasks, "a")
    t2 = add_task(tasks, "b", due_date=date(2024, 1, 1))
    assert len(tasks) == 2
    assert tasks[0] is t1
    assert tasks[1] is t2


def test_add_task_ids_are_unique():
    tasks = []
    ts = [add_task(tasks, f"t{i}", due_date=(date(2024, 1, i + 1) if i % 2 else None)) for i in range(5)]
    ids = [t.id for t in ts]
    assert len(set(ids)) == 5
    assert all(isinstance(i, int) for i in ids)


def test_add_task_due_date_not_shared_between_tasks():
    tasks = []
    t1 = add_task(tasks, "a", due_date=date(2024, 1, 1))
    t2 = add_task(tasks, "b")
    assert t1.due_date == date(2024, 1, 1)
    assert t2.due_date is None


# ---------------------------------------------------------------- list_tasks / complete_task

def test_list_tasks_returns_all_in_insertion_order():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b", due_date=date(2024, 2, 2))
    c = add_task(tasks, "c")
    result = list_tasks(tasks)
    assert [t.id for t in result] == [a.id, b.id, c.id]
    assert [t.title for t in result] == ["a", "b", "c"]


def test_list_tasks_empty():
    assert list(list_tasks([])) == []


def test_complete_task_marks_done_and_returns_task():
    tasks = []
    a = add_task(tasks, "a", due_date=date(2024, 1, 1))
    b = add_task(tasks, "b")
    result = complete_task(tasks, a.id)
    assert result is not None
    assert result.id == a.id
    assert result.done is True
    assert a.done is True
    assert b.done is False
    assert a.due_date == date(2024, 1, 1)


def test_complete_task_missing_id_returns_none():
    tasks = []
    a = add_task(tasks, "a")
    missing = max(t.id for t in tasks) + 100
    assert complete_task(tasks, missing) is None
    assert a.done is False


def test_complete_task_empty_list_returns_none():
    assert complete_task([], 1) is None


# ---------------------------------------------------------------- overdue_tasks

TODAY = date(2024, 6, 15)


def test_overdue_empty_list():
    assert list(overdue_tasks([], TODAY)) == []


def test_overdue_includes_past_due_incomplete():
    tasks = []
    t = add_task(tasks, "late", due_date=date(2024, 6, 1))
    result = overdue_tasks(tasks, TODAY)
    assert [x.id for x in result] == [t.id]


def test_overdue_excludes_due_today():
    tasks = []
    add_task(tasks, "today", due_date=TODAY)
    assert list(overdue_tasks(tasks, TODAY)) == []


def test_overdue_includes_due_yesterday():
    tasks = []
    t = add_task(tasks, "yesterday", due_date=date(2024, 6, 14))
    assert [x.id for x in overdue_tasks(tasks, TODAY)] == [t.id]


def test_overdue_excludes_future():
    tasks = []
    add_task(tasks, "tomorrow", due_date=date(2024, 6, 16))
    add_task(tasks, "next year", due_date=date(2025, 1, 1))
    assert list(overdue_tasks(tasks, TODAY)) == []


def test_overdue_excludes_tasks_without_due_date():
    tasks = []
    add_task(tasks, "no date")
    t = add_task(tasks, "late", due_date=date(2024, 1, 1))
    add_task(tasks, "no date 2")
    assert [x.id for x in overdue_tasks(tasks, TODAY)] == [t.id]


def test_overdue_excludes_completed_tasks():
    tasks = []
    done = add_task(tasks, "done late", due_date=date(2024, 1, 1))
    pending = add_task(tasks, "pending late", due_date=date(2024, 2, 1))
    complete_task(tasks, done.id)
    assert [x.id for x in overdue_tasks(tasks, TODAY)] == [pending.id]


def test_overdue_excludes_task_constructed_done():
    tasks = [
        Task(id=1, title="a", done=True, due_date=date(2024, 1, 1)),
        Task(id=2, title="b", done=False, due_date=date(2024, 1, 2)),
    ]
    assert [x.id for x in overdue_tasks(tasks, TODAY)] == [2]


def test_overdue_sorted_by_due_date_ascending():
    tasks = []
    c = add_task(tasks, "c", due_date=date(2024, 5, 30))
    a = add_task(tasks, "a", due_date=date(2023, 12, 31))
    b = add_task(tasks, "b", due_date=date(2024, 3, 1))
    result = overdue_tasks(tasks, TODAY)
    assert [x.id for x in result] == [a.id, b.id, c.id]
    dates = [x.due_date for x in result]
    assert dates == sorted(dates)


def test_overdue_sorting_not_by_insertion_or_reverse():
    tasks = []
    first = add_task(tasks, "first", due_date=date(2024, 6, 10))
    second = add_task(tasks, "second", due_date=date(2024, 6, 1))
    third = add_task(tasks, "third", due_date=date(2024, 6, 5))
    result = overdue_tasks(tasks, TODAY)
    assert [x.id for x in result] == [second.id, third.id, first.id]


def test_overdue_sort_across_years_and_months():
    tasks = [
        Task(id=1, title="a", due_date=date(2024, 2, 1)),
        Task(id=2, title="b", due_date=date(2023, 11, 30)),
        Task(id=3, title="c", due_date=date(2024, 1, 31)),
        Task(id=4, title="d", due_date=date(2022, 12, 1)),
    ]
    assert [x.id for x in overdue_tasks(tasks, TODAY)] == [4, 2, 3, 1]


def test_overdue_mixed_filters_and_order():
    tasks = []
    add_task(tasks, "future", due_date=date(2024, 7, 1))
    late2 = add_task(tasks, "late2", due_date=date(2024, 6, 10))
    add_task(tasks, "nodate")
    done = add_task(tasks, "done", due_date=date(2024, 1, 1))
    add_task(tasks, "today", due_date=TODAY)
    late1 = add_task(tasks, "late1", due_date=date(2024, 4, 1))
    complete_task(tasks, done.id)
    result = overdue_tasks(tasks, TODAY)
    assert [x.id for x in result] == [late1.id, late2.id]


def test_overdue_returns_task_objects():
    tasks = []
    add_task(tasks, "late", due_date=date(2024, 1, 1))
    result = list(overdue_tasks(tasks, TODAY))
    assert len(result) == 1
    assert isinstance(result[0], Task)
    assert result[0].title == "late"
    assert result[0].due_date == date(2024, 1, 1)
    assert result[0].done is False


def test_overdue_does_not_mutate_input_list():
    tasks = []
    a = add_task(tasks, "a", due_date=date(2024, 6, 10))
    b = add_task(tasks, "b")
    c = add_task(tasks, "c", due_date=date(2024, 1, 1))
    d = add_task(tasks, "d", due_date=date(2024, 12, 1))
    before = [(t.id, t.title, t.done, t.due_date) for t in tasks]
    overdue_tasks(tasks, TODAY)
    after = [(t.id, t.title, t.done, t.due_date) for t in tasks]
    assert after == before
    assert [t.id for t in tasks] == [a.id, b.id, c.id, d.id]
    assert len(tasks) == 4


def test_overdue_respects_today_argument():
    tasks = []
    t = add_task(tasks, "x", due_date=date(2024, 6, 15))
    assert list(overdue_tasks(tasks, date(2024, 6, 15))) == []
    assert [x.id for x in overdue_tasks(tasks, date(2024, 6, 16))] == [t.id]
    assert list(overdue_tasks(tasks, date(2024, 6, 14))) == []


def test_overdue_all_completed_returns_empty():
    tasks = []
    a = add_task(tasks, "a", due_date=date(2024, 1, 1))
    b = add_task(tasks, "b", due_date=date(2024, 2, 1))
    complete_task(tasks, a.id)
    complete_task(tasks, b.id)
    assert list(overdue_tasks(tasks, TODAY)) == []


def test_overdue_repeated_calls_consistent():
    tasks = []
    add_task(tasks, "b", due_date=date(2024, 3, 1))
    add_task(tasks, "a", due_date=date(2024, 2, 1))
    r1 = [x.id for x in overdue_tasks(tasks, TODAY)]
    r2 = [x.id for x in overdue_tasks(tasks, TODAY)]
    assert r1 == r2
    assert len(r1) == 2
