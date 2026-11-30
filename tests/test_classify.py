"""Contract tests for tools.classify_run / tools.run_pytest (guard rail).

Each canary writes a tiny test file to a temp dir and runs the REAL pytest
through run_pytest, so these tests break first if a pytest or Python
upgrade changes the exit codes or messages that classify_run relies on.
Run them after any upgrade:  python -m pytest tests -q
"""
from __future__ import annotations

import textwrap

import pytest

from mvp.tools import classify_run, run_pytest


def _run(tmp_path, source: str) -> dict:
    f = tmp_path / "test_canary.py"
    f.write_text(textwrap.dedent(source), encoding="utf-8")
    return run_pytest([str(f)])


# --- canaries: real pytest runs -------------------------------------------

def test_all_passing_is_green(tmp_path):
    r = _run(tmp_path, """
        def test_ok():
            assert True
    """)
    assert (r["outcome"], r["returncode"]) == ("green", 0)


def test_assertion_failure_is_red(tmp_path):
    r = _run(tmp_path, """
        def test_bad():
            assert 1 == 2
    """)
    assert (r["outcome"], r["failed"]) == ("red", 1)


def test_missing_name_is_red(tmp_path):
    # The red-check case: the feature (a new function) does not exist yet.
    r = _run(tmp_path, """
        from json import feature_not_built_yet

        def test_x():
            assert feature_not_built_yet
    """)
    assert (r["outcome"], r["returncode"]) == ("red", 2)


def test_syntax_error_is_broken(tmp_path):
    r = _run(tmp_path, """
        def test_x(:
            pass
    """)
    assert (r["outcome"], r["returncode"]) == ("broken", 2)


def test_wrong_module_name_is_broken(tmp_path):
    # Tester typo in the module path: ModuleNotFoundError, not a missing feature.
    r = _run(tmp_path, """
        from no_such_module_xyz import anything

        def test_x():
            assert anything
    """)
    assert (r["outcome"], r["returncode"]) == ("broken", 2)


def test_setup_error_is_never_green(tmp_path):
    # "1 passed, 1 error": the old count parser called this green.
    r = _run(tmp_path, """
        import pytest

        @pytest.fixture
        def boom():
            raise RuntimeError("setup failed")

        def test_a():
            pass

        def test_b(boom):
            pass
    """)
    assert r["outcome"] == "red"
    assert (r["passed"], r["errors"], r["returncode"]) == (1, 1, 1)


def test_no_tests_is_broken(tmp_path):
    r = _run(tmp_path, "# no tests here\n")
    assert (r["outcome"], r["returncode"]) == ("broken", 5)


# --- pure unit tests: exit codes we cannot easily trigger -----------------

@pytest.mark.parametrize("code", [3, 4, 5, 99])
def test_other_exit_codes_are_broken(code):
    assert classify_run(code, 0, 0, 0, log="") == "broken"


def test_unrecognised_exit_2_fails_closed():
    # If pytest ever rewords its messages, exit 2 must block, not pass.
    assert classify_run(2, 0, 0, 1, log="Some new wording we do not know") == "broken"
