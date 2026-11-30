"""Tiny in-memory task list with due dates (bench task recurring starting state)."""
from __future__ import annotations

import datetime
from dataclasses import dataclass


@dataclass
class Task:
    id: int
    title: str
    done: bool = False
    due_date: datetime.date | None = None


def add_task(tasks: list[Task], title: str, due_date: datetime.date | None = None) -> Task:
    task = Task(id=max((t.id for t in tasks), default=0) + 1, title=title, due_date=due_date)
    tasks.append(task)
    return task


def list_tasks(tasks: list[Task]) -> list[Task]:
    return list(tasks)


def complete_task(tasks: list[Task], task_id: int) -> Task | None:
    for t in tasks:
        if t.id == task_id:
            t.done = True
            return t
    return None


def overdue_tasks(tasks: list[Task], today: datetime.date) -> list[Task]:
    overdue = [t for t in tasks if not t.done and t.due_date is not None and t.due_date < today]
    return sorted(overdue, key=lambda t: t.due_date)
