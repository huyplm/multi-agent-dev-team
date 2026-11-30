"""LangGraph state machine for MVP step 1: Tester + Dev, TDD-first.

Routing reads ``test_outcome`` ("green" | "red" | "broken", decided by
``tools.classify_run`` from the pytest exit code), never raw counts.
"""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from .agents import MAX_ROUNDS, dev_node, run_tests_node, tester_node


class RunState(TypedDict, total=False):
    requirement: str
    task_spec: str
    target_file: str
    test_file: str
    phase: str  # red_check | verify
    implemented: bool
    test_outcome: str  # green | red | broken
    passing_tests: int
    failing_tests: int
    error_tests: int
    last_test_log: str
    rounds: int
    status: str  # running | done | blocked
    blocker: str
    log: Annotated[list[str], operator.add]


def _route_after_tester(state: RunState) -> str:
    return "end" if state.get("status") == "blocked" else "run_tests"


def _route_after_tests(state: RunState) -> str:
    outcome = state.get("test_outcome")
    if state.get("phase") == "red_check":
        return {"red": "dev", "green": "vacuous"}.get(outcome, "broken")
    # verify phase
    if outcome == "green":
        return "done"
    if state.get("rounds", 0) >= MAX_ROUNDS:
        return "blocked"
    return "dev"


def _mark_vacuous(state: RunState) -> dict:
    return {
        "status": "blocked",
        "blocker": "new tests passed immediately (vacuous test, red check failed)",
        "log": ["[Orchestrator] BLOCKED: new tests passed before any code change"],
    }


def _mark_broken(state: RunState) -> dict:
    return {
        "status": "blocked",
        "blocker": "red check could not run the new tests (broken test file)",
        "log": ["[Orchestrator] BLOCKED: red check run was broken, see test log"],
    }


def _mark_done(state: RunState) -> dict:
    return {
        "status": "done",
        "log": [
            f"[Orchestrator] DONE: {state.get('passing_tests', 0)} tests passing, "
            f"{state.get('rounds', 0)} fix round(s) used"
        ],
    }


def _mark_blocked(state: RunState) -> dict:
    return {
        "status": "blocked",
        "blocker": (
            f"suite still {state.get('test_outcome', 'red')} after "
            f"{MAX_ROUNDS} fix rounds"
        ),
        "log": ["[Orchestrator] BLOCKED: fix rounds exhausted, see test log"],
    }


def build_graph():
    graph = StateGraph(RunState)
    graph.add_node("tester", tester_node)
    graph.add_node("dev", dev_node)
    graph.add_node("run_tests", run_tests_node)
    graph.add_node("vacuous", _mark_vacuous)
    graph.add_node("broken", _mark_broken)
    graph.add_node("done", _mark_done)
    graph.add_node("blocked", _mark_blocked)
    graph.add_edge(START, "tester")
    graph.add_conditional_edges(
        "tester", _route_after_tester, {"run_tests": "run_tests", "end": END}
    )
    graph.add_edge("dev", "run_tests")
    graph.add_conditional_edges(
        "run_tests",
        _route_after_tests,
        {
            "dev": "dev",
            "done": "done",
            "blocked": "blocked",
            "vacuous": "vacuous",
            "broken": "broken",
        },
    )
    for terminal in ("done", "blocked", "vacuous", "broken"):
        graph.add_edge(terminal, END)
    return graph.compile()
