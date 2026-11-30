"""Tiny in-memory task list (reference solution for bench task unique_ids; never shown to agents)."""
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


def remove_task(tasks: list[Task], task_id: int) -> Task | None:
    for i, t in enumerate(tasks):
        if t.id == task_id:
            return tasks.pop(i)
    return None
