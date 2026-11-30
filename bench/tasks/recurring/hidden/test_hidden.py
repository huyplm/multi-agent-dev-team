"""HIDDEN evaluation tests for bench task recurring.

Written by an independent Claude subagent (fresh context, no tools) from
bench/prompts/recurring.txt only: spec + public signatures. Frozen by
hidden.lock; never edit after seeing agent results.
"""
import datetime

import pytest

from sample_app.tasks import Task, add_task, complete_task, list_tasks

D = datetime.date


# ---------------------------------------------------------------- Task field

def test_task_repeat_days_defaults_to_none():
    t = Task(id=1, title="a")
    assert t.repeat_days is None
    assert t.done is False
    assert t.due_date is None


def test_task_accepts_repeat_days_keyword():
    t = Task(id=1, title="a", due_date=D(2026, 1, 1), repeat_days=3)
    assert t.repeat_days == 3


# ---------------------------------------------------------------- add_task

def test_add_task_without_repeat_still_works():
    tasks = []
    t = add_task(tasks, "buy milk")
    assert tasks == [t]
    assert t.title == "buy milk"
    assert t.done is False
    assert t.due_date is None
    assert t.repeat_days is None


def test_add_task_with_due_date_only():
    tasks = []
    t = add_task(tasks, "x", due_date=D(2026, 3, 1))
    assert t.due_date == D(2026, 3, 1)
    assert t.repeat_days is None
    assert tasks == [t]


def test_add_task_with_repeat_days():
    tasks = []
    t = add_task(tasks, "water plants", due_date=D(2026, 1, 1), repeat_days=7)
    assert t.repeat_days == 7
    assert t.due_date == D(2026, 1, 1)
    assert t.done is False
    assert tasks == [t]


def test_add_task_repeat_days_one_is_valid():
    tasks = []
    t = add_task(tasks, "daily", due_date=D(2026, 1, 1), repeat_days=1)
    assert t.repeat_days == 1
    assert len(tasks) == 1


def test_add_task_explicit_none_repeat_without_due_date_ok():
    tasks = []
    t = add_task(tasks, "x", due_date=None, repeat_days=None)
    assert t.repeat_days is None
    assert len(tasks) == 1


def test_add_task_multiple_tasks_get_distinct_ids():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b", due_date=D(2026, 1, 1), repeat_days=2)
    c = add_task(tasks, "c")
    assert len({a.id, b.id, c.id}) == 3
    assert tasks == [a, b, c]


@pytest.mark.parametrize("bad", [0, -1, -7, True, False, 1.5, 2.0, "2", [1]])
def test_add_task_invalid_repeat_days_raises_and_adds_nothing(bad):
    existing = Task(id=1, title="keep")
    tasks = [existing]
    with pytest.raises(ValueError):
        add_task(tasks, "bad", due_date=D(2026, 1, 1), repeat_days=bad)
    assert tasks == [existing]


def test_add_task_repeat_without_due_date_raises_and_adds_nothing():
    tasks = []
    with pytest.raises(ValueError):
        add_task(tasks, "x", repeat_days=3)
    assert tasks == []


def test_add_task_repeat_with_explicit_none_due_date_raises():
    tasks = [Task(id=1, title="keep")]
    with pytest.raises(ValueError):
        add_task(tasks, "x", due_date=None, repeat_days=1)
    assert len(tasks) == 1


# ---------------------------------------------------------------- complete_task: old behaviour

def test_complete_non_repeating_task_creates_nothing():
    t = Task(id=1, title="a", due_date=D(2026, 1, 1))
    tasks = [t]
    result = complete_task(tasks, 1)
    assert result is t
    assert t.done is True
    assert tasks == [t]


def test_complete_non_repeating_with_today_creates_nothing():
    t = Task(id=1, title="a", due_date=D(2026, 1, 1))
    tasks = [t]
    result = complete_task(tasks, 1, today=D(2026, 5, 1))
    assert result is t
    assert t.done is True
    assert len(tasks) == 1


def test_complete_missing_id_returns_none_and_changes_nothing():
    t = Task(id=1, title="a", due_date=D(2026, 1, 1), repeat_days=3)
    tasks = [t]
    assert complete_task(tasks, 99) is None
    assert complete_task(tasks, 99, today=D(2026, 1, 5)) is None
    assert tasks == [t]
    assert t.done is False


def test_complete_task_only_marks_matching_task():
    a = Task(id=1, title="a")
    b = Task(id=2, title="b")
    tasks = [a, b]
    assert complete_task(tasks, 2) is b
    assert b.done is True
    assert a.done is False


def test_add_then_complete_roundtrip():
    tasks = []
    t = add_task(tasks, "x")
    assert complete_task(tasks, t.id) is t
    assert t.done is True
    assert len(tasks) == 1


def test_list_tasks_empty():
    assert list_tasks([]) == []


# ---------------------------------------------------------------- complete_task: recurrence

def test_complete_repeating_without_today_creates_next():
    t = Task(id=1, title="water", due_date=D(2026, 1, 1), repeat_days=7)
    tasks = [t]
    result = complete_task(tasks, 1)
    assert result is t
    assert t.done is True
    assert t.due_date == D(2026, 1, 1)
    assert len(tasks) == 2
    new = tasks[1]
    assert new is not t
    assert new.title == "water"
    assert new.repeat_days == 7
    assert new.done is False
    assert new.due_date == D(2026, 1, 8)
    assert new.id == 2


def test_new_task_due_date_crosses_month_boundary():
    t = Task(id=1, title="x", due_date=D(2026, 1, 30), repeat_days=3)
    tasks = [t]
    complete_task(tasks, 1)
    assert tasks[-1].due_date == D(2026, 2, 2)


def test_new_id_is_max_plus_one_not_len_plus_one():
    a = Task(id=5, title="a")
    b = Task(id=2, title="b", due_date=D(2026, 1, 1), repeat_days=1)
    c = Task(id=9, title="c")
    tasks = [a, b, c]
    complete_task(tasks, 2)
    assert len(tasks) == 4
    assert tasks[-1].id == 10
    assert tasks[-1].title == "b"


def test_new_id_when_completed_task_has_max_id():
    a = Task(id=1, title="a")
    b = Task(id=4, title="b", due_date=D(2026, 1, 1), repeat_days=2)
    tasks = [a, b]
    complete_task(tasks, 4)
    assert tasks[-1].id == 5


def test_new_task_appended_at_end_and_others_untouched():
    a = Task(id=1, title="a", due_date=D(2026, 1, 1), repeat_days=2)
    b = Task(id=2, title="b")
    tasks = [a, b]
    complete_task(tasks, 1)
    assert tasks[0] is a
    assert tasks[1] is b
    assert b.done is False
    assert tasks[2].title == "a"


def test_today_skips_past_occurrences():
    t = Task(id=1, title="x", due_date=D(2026, 1, 1), repeat_days=7)
    tasks = [t]
    complete_task(tasks, 1, today=D(2026, 1, 20))
    # candidates: 01-08, 01-15, 01-22 -> first strictly after 01-20
    assert tasks[-1].due_date == D(2026, 1, 22)
    assert len(tasks) == 2


def test_today_equal_to_candidate_is_skipped_strictly_after():
    t = Task(id=1, title="x", due_date=D(2026, 1, 1), repeat_days=7)
    tasks = [t]
    complete_task(tasks, 1, today=D(2026, 1, 15))
    assert tasks[-1].due_date == D(2026, 1, 22)


def test_today_one_day_before_candidate():
    t = Task(id=1, title="x", due_date=D(2026, 1, 1), repeat_days=7)
    tasks = [t]
    complete_task(tasks, 1, today=D(2026, 1, 14))
    assert tasks[-1].due_date == D(2026, 1, 15)


def test_today_equal_to_old_due_gives_k_one():
    t = Task(id=1, title="x", due_date=D(2026, 1, 1), repeat_days=7)
    tasks = [t]
    complete_task(tasks, 1, today=D(2026, 1, 1))
    assert tasks[-1].due_date == D(2026, 1, 8)


def test_today_before_old_due_still_uses_k_at_least_one():
    t = Task(id=1, title="x", due_date=D(2026, 1, 10), repeat_days=5)
    tasks = [t]
    complete_task(tasks, 1, today=D(2025, 12, 1))
    assert tasks[-1].due_date == D(2026, 1, 15)


def test_today_far_in_future_daily_repeat():
    t = Task(id=1, title="x", due_date=D(2026, 1, 1), repeat_days=1)
    tasks = [t]
    complete_task(tasks, 1, today=D(2026, 3, 1))
    assert tasks[-1].due_date == D(2026, 3, 2)


def test_today_steps_stay_aligned_to_original_schedule():
    t = Task(id=1, title="x", due_date=D(2026, 1, 1), repeat_days=10)
    tasks = [t]
    complete_task(tasks, 1, today=D(2026, 1, 25))
    # 01-11, 01-21, 01-31 ; not today + 10
    assert tasks[-1].due_date == D(2026, 1, 31)


def test_completing_already_done_repeating_task_creates_nothing():
    t = Task(id=1, title="x", done=True, due_date=D(2026, 1, 1), repeat_days=3)
    tasks = [t]
    assert complete_task(tasks, 1) is t
    assert complete_task(tasks, 1, today=D(2026, 2, 1)) is t
    assert tasks == [t]
    assert t.done is True


def test_completing_twice_creates_only_one_new_task():
    t = Task(id=1, title="x", due_date=D(2026, 1, 1), repeat_days=3)
    tasks = [t]
    complete_task(tasks, 1)
    complete_task(tasks, 1)
    complete_task(tasks, 1, today=D(2026, 1, 2))
    assert len(tasks) == 2
    assert tasks[1].done is False


def test_completing_generated_task_chains():
    t = Task(id=1, title="x", due_date=D(2026, 1, 1), repeat_days=3)
    tasks = [t]
    complete_task(tasks, 1)
    second = tasks[1]
    assert complete_task(tasks, second.id) is second
    assert second.done is True
    assert len(tasks) == 3
    third = tasks[2]
    assert third.id == 3
    assert third.due_date == D(2026, 1, 7)
    assert third.repeat_days == 3
    assert third.done is False


def test_add_task_repeat_then_complete_integration():
    tasks = []
    t = add_task(tasks, "rent", due_date=D(2026, 1, 31), repeat_days=30)
    result = complete_task(tasks, t.id, today=D(2026, 1, 31))
    assert result is t
    assert len(tasks) == 2
    new = tasks[-1]
    assert new.id == max(x.id for x in tasks[:-1]) + 1
    assert new.due_date == D(2026, 3, 2)
    assert new.title == "rent"
    assert new.repeat_days == 30
    assert new.done is False
