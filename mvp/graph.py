"""LangGraph state machine for MVP step 1: Tester + Dev, TDD-first."""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from .agents import MAX_ROUNDS, dev_node, run_tests_node, tester_node


class RunState(TypedDict, total=False):
    requirement: str
    task_spec: str
    test_file: str
    phase: str  # red_check | verify
    implemented: bool
    passing_tests: int
    failing_tests: int
    last_test_log: str
    rounds: int
    status: str  # running | done | blocked
    blocker: str
    log: Annotated[list[str], operator.add]


def _route_after_tests(state: RunState) -> str:
    if state.get("phase") == "red_check":
        if state.get("failing_tests", 0) == 0:
            return "vacuous"
        return "dev"
    # verify phase
    if state.get("failing_tests", 0) == 0:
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
            f"still {state.get('failing_tests', 0)} test(s) failing after "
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
    graph.add_node("done", _mark_done)
    graph.add_node("blocked", _mark_blocked)
    graph.add_edge(START, "tester")
    graph.add_edge("tester", "run_tests")
    graph.add_edge("dev", "run_tests")
    graph.add_conditional_edges(
        "run_tests",
        _route_after_tests,
        {"dev": "dev", "done": "done", "blocked": "blocked", "vacuous": "vacuous"},
    )
    graph.add_edge("done", END)
    graph.add_edge("blocked", END)
    graph.add_edge("vacuous", END)
    return graph.compile()
