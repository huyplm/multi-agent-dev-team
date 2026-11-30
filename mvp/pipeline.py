"""One pipeline run as a function, shared by the CLI and the benchmark."""
from __future__ import annotations

import time
from pathlib import Path

from .graph import build_graph
from .llm import request_count
from .tools import PRISTINE, reset_workspace, workspace_diff


def run_pipeline(
    task_spec: str,
    target_file: str,
    test_file: str,
    *,
    fixture: Path = PRISTINE,
    reset: bool = True,
    echo: bool = True,
) -> dict:
    """Run Tester -> red check -> Dev -> verify on ``fixture``.

    Returns a report dict (status, counts, rounds, requests, seconds, log,
    diff). Model selection and stub mode come from the environment
    (MODEL_NAME, MVP_STUB), exactly as for the CLI.
    """
    if reset:
        reset_workspace(fixture)
    state: dict = {
        "task_spec": task_spec,
        "target_file": target_file,
        "test_file": test_file,
        "phase": "red_check",
        "implemented": False,
        "test_outcome": "",
        "passing_tests": 0,
        "failing_tests": 0,
        "error_tests": 0,
        "last_test_log": "",
        "rounds": 0,
        "status": "running",
        "blocker": "",
        "log": [],
    }
    requests_before = request_count()
    started = time.monotonic()
    for event in build_graph().stream(state, {"recursion_limit": 25}):
        for _node, update in event.items():
            for key, value in update.items():
                if key == "log":
                    state["log"].extend(value)
                    if echo:
                        for line in value:
                            print(line, flush=True)
                else:
                    state[key] = value
    return {
        "status": state.get("status", "blocked"),
        "blocker": state.get("blocker", ""),
        "rounds": state.get("rounds", 0),
        "test_outcome": state.get("test_outcome", ""),
        "passing_tests": state.get("passing_tests", 0),
        "failing_tests": state.get("failing_tests", 0),
        "error_tests": state.get("error_tests", 0),
        "requests": request_count() - requests_before,
        "seconds": round(time.monotonic() - started, 1),
        "target_file": target_file,
        "test_file": test_file,
        "log": state["log"],
        "diff": workspace_diff(fixture),
    }
