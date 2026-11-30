"""Tiny in-memory task list used as the MVP target repo.

This is the pristine starting point. `--reset` copies this whole folder to
`sample_app/`, which is the working copy the agents modify. It has no
due-date support on purpose: adding it is the fixed demo task (TASK.md).
Never commit agent output here.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Task:
    id: int
    title: str
    done: bool = False


def add_task(tasks: list[Task], title: str) -> Task:
    task = Task(id=max((t.id for t in tasks), default=0) + 1, title=title)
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
