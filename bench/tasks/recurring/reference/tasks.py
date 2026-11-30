"""Reference solution for bench task recurring (never shown to agents)."""
from __future__ import annotations

import datetime
from dataclasses import dataclass


@dataclass
class Task:
    id: int
    title: str
    done: bool = False
    due_date: datetime.date | None = None
    repeat_days: int | None = None


def _next_id(tasks: list[Task]) -> int:
    return max((t.id for t in tasks), default=0) + 1


def add_task(
    tasks: list[Task],
    title: str,
    due_date: datetime.date | None = None,
    repeat_days: int | None = None,
) -> Task:
    if repeat_days is not None:
        if isinstance(repeat_days, bool) or not isinstance(repeat_days, int) or repeat_days < 1:
            raise ValueError("repeat_days must be an int >= 1")
        if due_date is None:
            raise ValueError("repeat_days needs a due_date")
    task = Task(id=_next_id(tasks), title=title, due_date=due_date, repeat_days=repeat_days)
    tasks.append(task)
    return task


def list_tasks(tasks: list[Task]) -> list[Task]:
    return list(tasks)


def complete_task(
    tasks: list[Task], task_id: int, today: datetime.date | None = None
) -> Task | None:
    for t in tasks:
        if t.id == task_id:
            if t.done:
                return t
            t.done = True
            if t.repeat_days:
                step = datetime.timedelta(days=t.repeat_days)
                due = t.due_date + step
                while today is not None and due <= today:
                    due += step
                tasks.append(Task(id=_next_id(tasks), title=t.title,
                                  due_date=due, repeat_days=t.repeat_days))
            return t
    return None


def overdue_tasks(tasks: list[Task], today: datetime.date) -> list[Task]:
    overdue = [t for t in tasks if not t.done and t.due_date is not None and t.due_date < today]
    return sorted(overdue, key=lambda t: t.due_date)
