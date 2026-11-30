"""Dev + Tester agent nodes (LangGraph).

TDD-first flow, from the v2 design:
1. Tester writes tests from the SPEC, before seeing any implementation.
2. The new tests must FAIL first (red check). A test that passes
   immediately is vacuous and blocks the run.
3. Dev implements, then the real test run decides: green -> done,
   red -> fix again, max 3 fix rounds (counter in state, by code).

The LLM returns code in one ```python fenced block; the node extracts it
and writes the file with the scoped tools. Returning the whole file keeps
the MVP robust (no fragile edit parsing). A reply with no code block is
never written to disk.

File paths come from the run state (``target_file``, ``test_file``), not
from constants, so a planner can point the agents at other files.
"""
from __future__ import annotations

import re

from .llm import call_llm
from .tools import read_file, run_pytest, write_file

TESTER_SYSTEM = (
    "You are a test engineer. Write pytest tests from the SPEC only, "
    "never from an implementation. Output ONLY one ```python fenced block "
    "containing the complete test file. No explanation, no other text."
)
DEV_SYSTEM = (
    "You are a developer. Implement the SPEC in the TARGET FILE you are "
    "given. Return the COMPLETE new content of that file in one ```python "
    "fenced block. Keep existing behaviour unchanged. No explanation."
)
MAX_ROUNDS = 3

_FENCE_RE = re.compile(r"```python\s*\n(.*?)```", re.DOTALL)


def extract_code_block(text: str | None) -> str | None:
    """Return the first ```python block, or None if the reply has none."""
    m = _FENCE_RE.search(text or "")
    if not m:
        return None
    return m.group(1).strip() + "\n"


def _module_name(path: str) -> str:
    """'sample_app/tasks.py' -> 'sample_app.tasks'."""
    return path.removesuffix(".py").replace("\\", "/").replace("/", ".")


def tester_node(state: dict) -> dict:
    target, test_file = state["target_file"], state["test_file"]
    code = read_file(target)
    user = (
        f"SPEC:\n{state['task_spec']}\n\n"
        f"CURRENT MODULE ({target}):\n```python\n{code}```\n\n"
        f"Write a pytest file that imports from {_module_name(target)} and "
        "covers every point of the SPEC, including edge cases. Use plain "
        "asserts, no fixtures."
    )
    reply = call_llm(TESTER_SYSTEM, user, role="tester")
    content = extract_code_block(reply)
    if content is None:
        return {
            "status": "blocked",
            "blocker": "Tester reply contained no ```python block",
            "log": ["[Tester] reply had no python code block, nothing written"],
        }
    write_file(test_file, content)
    return {
        "phase": "red_check",
        "log": [
            f"[Tester] wrote {test_file} ({content.count(chr(10))} lines) from the spec",
        ],
    }


def dev_node(state: dict) -> dict:
    target, test_file = state["target_file"], state["test_file"]
    rounds = state.get("rounds", 0)
    if state.get("implemented"):
        rounds += 1
    code = read_file(target)
    test_code = read_file(test_file)
    user = (
        f"SPEC:\n{state['task_spec']}\n\n"
        f"TARGET FILE ({target}):\n```python\n{code}```\n\n"
        f"TESTS ({test_file}):\n```python\n{test_code}```\n"
    )
    if state.get("implemented"):
        user += (
            "\nThe tests FAILED with this log:\n"
            f"{state.get('last_test_log', '')}\n"
            "Fix only what failed. Do not change passing behaviour."
        )
    reply = call_llm(DEV_SYSTEM, user, role="dev", rounds=rounds)
    content = extract_code_block(reply)
    verb = "fixed" if state.get("implemented") else "implemented"
    if content is None:
        # Keep the file as it was; the test run that follows counts this
        # as a used round, so a model that never answers in code still
        # ends blocked after MAX_ROUNDS.
        line = f"[Dev] reply had no python code block, {target} unchanged"
    else:
        write_file(target, content)
        line = f"[Dev] {verb} {target}"
    return {
        "implemented": True,
        "rounds": rounds,
        "phase": "verify",
        "log": [f"{line} (fix round {rounds}/{MAX_ROUNDS})"],
    }


def run_tests_node(state: dict) -> dict:
    if state.get("phase") == "red_check":
        result = run_pytest([state["test_file"]])
        kind = "red check"
    else:
        result = run_pytest()
        kind = "verify"
    return {
        "test_outcome": result["outcome"],
        "passing_tests": result["passed"],
        "failing_tests": result["failed"],
        "error_tests": result["errors"],
        "last_test_log": result["log"],
        "log": [
            f"[Tests] {kind}: {result['outcome'].upper()} "
            f"({result['passed']} passed, {result['failed']} failed, "
            f"{result['errors']} errors, exit {result['returncode']})"
        ],
    }
