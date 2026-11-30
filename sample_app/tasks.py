"""Tiny in-memory task list used as the MVP target repo."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class Task:
    id: int
    title: str
    done: bool = False
    due_date: date | None = None


def add_task(tasks, title, due_date=None):
    task = Task(id=max((t.id for t in tasks), default=0) + 1, title=title, due_date=due_date)
    tasks.append(task)
    return task


def list_tasks(tasks):
    return list(tasks)


def complete_task(tasks, task_id):
    for t in tasks:
        if t.id == task_id:
            t.done = True
            return t
    return None


def overdue_tasks(tasks, today):
    overdue = [t for t in tasks if t.due_date is not None and t.due_date < today and not t.done]
    return sorted(overdue, key=lambda t: t.due_date)
