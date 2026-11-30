"""Reference solution for bench task priority (never shown to agents)."""
from __future__ import annotations

from dataclasses import dataclass

_RANK = {"high": 0, "medium": 1, "low": 2}


@dataclass
class Task:
    id: int
    title: str
    done: bool = False
    priority: str = "medium"


def add_task(tasks: list[Task], title: str, priority: str = "medium") -> Task:
    if priority not in _RANK:
        raise ValueError(f"invalid priority: {priority!r}")
    task = Task(id=max((t.id for t in tasks), default=0) + 1, title=title, priority=priority)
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


def tasks_by_priority(tasks: list[Task]) -> list[Task]:
    return sorted((t for t in tasks if not t.done), key=lambda t: _RANK[t.priority])
