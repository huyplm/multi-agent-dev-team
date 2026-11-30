"""Model client for the MVP.

Live mode: OpenRouter chat completions (OpenAI-compatible API).
- API key from the OPENROUTER_API_KEY env var, or from the connected
  ``custom.openrouter`` connector via the vault surrogate helper.
- Model from MODEL_NAME (default: deepseek/deepseek-chat-v3.1).
  Override it with the model your key can use.

Stub mode: MVP_STUB=1 returns canned per-role responses so the whole
pipeline (test-first, red check, implement, fix rounds) can be tested
without a key or network. The stub Dev is deliberately wrong on round 0
(overdue list not sorted) and correct from round 1, so the fix loop is
exercised.
"""
from __future__ import annotations

import json
import os
import urllib.request

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "deepseek/deepseek-chat-v3.1"

_STUB_TESTS = '''"""Tests for due-date support (written by the Tester agent from the spec)."""

from datetime import date

from sample_app.tasks import add_task, overdue_tasks


def test_add_task_with_due_date():
    tasks = []
    t = add_task(tasks, "Write report", due_date=date(2026, 12, 5))
    assert t.due_date == date(2026, 12, 5)
    assert tasks[0].due_date == date(2026, 12, 5)


def test_add_task_without_due_date_defaults_none():
    tasks = []
    t = add_task(tasks, "No date")
    assert t.due_date is None


def test_overdue_tasks_returns_only_incomplete_before_today():
    tasks = []
    add_task(tasks, "Overdue", due_date=date(2026, 11, 1))
    add_task(tasks, "Today", due_date=date(2026, 12, 1))
    add_task(tasks, "Future", due_date=date(2026, 12, 31))
    add_task(tasks, "No date")
    done = add_task(tasks, "Overdue but done", due_date=date(2026, 10, 1))
    done.done = True
    result = overdue_tasks(tasks, date(2026, 12, 1))
    assert [t.title for t in result] == ["Overdue"]


def test_overdue_tasks_sorted_by_due_date():
    tasks = []
    add_task(tasks, "Later overdue", due_date=date(2026, 11, 20))
    add_task(tasks, "Earlier overdue", due_date=date(2026, 11, 5))
    result = overdue_tasks(tasks, date(2026, 12, 1))
    assert [t.title for t in result] == ["Earlier overdue", "Later overdue"]


def test_existing_behaviour_unchanged():
    tasks = []
    add_task(tasks, "A")
    assert len(tasks) == 1
'''

_STUB_DEV_BUGGY = '''"""Tiny in-memory task list used as the MVP target repo."""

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
    return [t for t in tasks if t.due_date is not None and t.due_date < today and not t.done]
'''

_STUB_DEV_FIXED = '''"""Tiny in-memory task list used as the MVP target repo."""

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
'''


_request_count = 0


def request_count() -> int:
    """Model calls made by this process so far (stub calls included)."""
    return _request_count


def call_llm(system: str, user: str, *, role: str, rounds: int = 0) -> str:
    """One chat completion. ``role`` is 'tester' or 'dev' (stub routing)."""
    global _request_count
    _request_count += 1
    if os.environ.get("MVP_STUB") == "1":
        return _stub(role, rounds)
    return _live(system, user)


def _stub(role: str, rounds: int) -> str:
    if role == "tester":
        return "```python\n" + _STUB_TESTS + "\n```\n"
    if role == "dev":
        code = _STUB_DEV_FIXED if rounds >= 1 else _STUB_DEV_BUGGY
        return "```python\n" + code + "\n```\n"
    raise ValueError(f"unknown stub role: {role}")


def _live(system: str, user: str) -> str:
    model = os.environ.get("MODEL_NAME", DEFAULT_MODEL)
    key = os.environ.get("OPENROUTER_API_KEY")
    body = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
        }
    ).encode()
    req = urllib.request.Request(
        OPENROUTER_URL, data=body, headers={"Content-Type": "application/json"}
    )
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    else:
        # Fall back to the vault-stored custom.openrouter connector.
        try:
            import sys

            sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
            from dynamic_credentials import add_surrogate_to_request

            add_surrogate_to_request(
                req, "custom.openrouter", allowed_hosts=["openrouter.ai"]
            )
        except Exception as exc:  # noqa: BLE001 - surface a clear error
            raise RuntimeError(
                "No OPENROUTER_API_KEY env var and no connected "
                "custom.openrouter connector. Set the env var or connect "
                "OpenRouter first."
            ) from exc
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"OpenRouter HTTP {exc.code}: {detail}") from exc
    return data["choices"][0]["message"]["content"]
