"""Dev + Tester agent nodes (LangGraph).

TDD-first flow, from the v2 design:
1. Tester writes tests from the SPEC, before seeing any implementation.
2. The new tests must FAIL first (red check). A test that passes
   immediately is vacuous and blocks the run.
3. Dev implements, then the real test run decides: green -> done,
   red -> fix again, max 3 fix rounds (counter in state, by code).

The LLM returns code in one ```python fenced block; the node extracts it
and writes the file with the scoped tools. Returning the whole file keeps
the MVP robust (no fragile edit parsing).
"""
from __future__ import annotations

import re

from .llm import call_llm
from .tools import TEST_FILE, read_file, run_pytest, write_file

TESTER_SYSTEM = (
    "You are a test engineer. Write pytest tests from the SPEC only, "
    "never from an implementation. Output ONLY one ```python fenced block "
    "containing the complete test file. No explanation, no other text."
)
DEV_SYSTEM = (
    "You are a developer. Implement the SPEC in sample_app/tasks.py. "
    "Return the COMPLETE new content of that file in one ```python fenced "
    "block. Keep existing behaviour unchanged. No explanation."
)
MAX_ROUNDS = 3

_FENCE_RE = re.compile(r"```python\s*\n(.*?)```", re.DOTALL)


def extract_code_block(text: str) -> str:
    m = _FENCE_RE.search(text)
    if m:
        return m.group(1).strip() + "\n"
    return text.strip() + "\n"


def tester_node(state: dict) -> dict:
    code = read_file("sample_app/tasks.py")
    user = (
        f"SPEC:\n{state['task_spec']}\n\n"
        f"CURRENT MODULE (sample_app/tasks.py):\n```python\n{code}```\n\n"
        "Write a pytest file that imports from sample_app.tasks and covers "
        "every point of the SPEC, including edge cases (no due date, due "
        "today, already done). Use plain asserts, no fixtures."
    )
    reply = call_llm(TESTER_SYSTEM, user, role="tester")
    content = extract_code_block(reply)
    write_file(str(TEST_FILE), content)
    lines = content.count("\n")
    return {
        "test_file": str(TEST_FILE),
        "phase": "red_check",
        "log": [
            f"[Tester] wrote {TEST_FILE.name} ({lines} lines) from the spec",
        ],
    }


def dev_node(state: dict) -> dict:
    rounds = state.get("rounds", 0)
    if state.get("implemented"):
        rounds += 1
    code = read_file("sample_app/tasks.py")
    test_code = read_file("sample_app/tests/test_due_dates.py")
    user = (
        f"SPEC:\n{state['task_spec']}\n\n"
        f"CURRENT MODULE (sample_app/tasks.py):\n```python\n{code}```\n\n"
        f"TESTS (sample_app/tests/test_due_dates.py):\n```python\n{test_code}```\n"
    )
    if state.get("implemented"):
        user += (
            "\nThe tests FAILED with this log:\n"
            f"{state.get('last_test_log', '')}\n"
            "Fix only what failed. Do not change passing behaviour."
        )
    reply = call_llm(DEV_SYSTEM, user, role="dev", rounds=rounds)
    content = extract_code_block(reply)
    write_file("sample_app/tasks.py", content)
    verb = "fixed" if state.get("implemented") else "implemented"
    return {
        "implemented": True,
        "rounds": rounds,
        "phase": "verify",
        "log": [f"[Dev] {verb} sample_app/tasks.py (fix round {rounds}/{MAX_ROUNDS})"],
    }


def run_tests_node(state: dict) -> dict:
    if state.get("phase") == "red_check":
        result = run_pytest([str(TEST_FILE)])
        kind = "red check"
    else:
        result = run_pytest()
        kind = "verify"
    return {
        "passing_tests": result["passed"],
        "failing_tests": result["failed"],
        "last_test_log": result["log"],
        "log": [
            f"[Tests] {kind}: {result['passed']} passed, "
            f"{result['failed']} failed"
        ],
    }
