"""Reference solution for bench task undo_history (never shown to agents)."""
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


class TaskHistory:
    def __init__(self, tasks: list[Task]) -> None:
        self.tasks = tasks
        self._undo: list[tuple[str, Task]] = []
        self._redo: list[tuple[str, Task]] = []

    def _record(self, kind: str, task: Task) -> None:
        self._undo.append((kind, task))
        self._redo.clear()

    def add(self, title: str) -> Task:
        task = add_task(self.tasks, title)
        self._record("add", task)
        return task

    def complete(self, task_id: int) -> Task | None:
        target = next((t for t in self.tasks if t.id == task_id), None)
        was_open = target is not None and not target.done
        result = complete_task(self.tasks, task_id)
        if was_open:
            self._record("complete", target)
        return result

    def undo(self) -> bool:
        if not self._undo:
            return False
        kind, task = self._undo.pop()
        if kind == "add":
            self.tasks.remove(task)
        else:
            task.done = False
        self._redo.append((kind, task))
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        kind, task = self._redo.pop()
        if kind == "add":
            self.tasks.append(task)
        else:
            task.done = True
        self._undo.append((kind, task))
        return True
