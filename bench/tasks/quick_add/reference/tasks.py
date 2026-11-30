"""Reference solution for bench task quick_add (never shown to agents)."""
from __future__ import annotations

import datetime
import re
from dataclasses import dataclass

_PRIORITIES = {"!low": "low", "!medium": "medium", "!high": "high"}
_DATE_RE = re.compile(r"@(\d{4})-(\d{2})-(\d{2})")
_TAG_RE = re.compile(r"#([A-Za-z0-9_-]+)")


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


def parse_quick_add(text: str) -> dict:
    words: list[str] = []
    priority = None
    due_date = None
    tags: list[str] = []
    for token in text.split():
        if token.startswith("\\"):
            words.append(token[1:])
            continue
        if token in _PRIORITIES:
            if priority is not None:
                raise ValueError("more than one priority")
            priority = _PRIORITIES[token]
            continue
        m = _DATE_RE.fullmatch(token)
        if m:
            if due_date is not None:
                raise ValueError("more than one due date")
            due_date = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            continue
        m = _TAG_RE.fullmatch(token)
        if m:
            tag = m.group(1).lower()
            if tag not in tags:
                tags.append(tag)
            continue
        words.append(token)
    title = " ".join(words)
    if not title:
        raise ValueError("empty title")
    return {
        "title": title,
        "priority": priority or "medium",
        "due_date": due_date,
        "tags": tags,
    }
