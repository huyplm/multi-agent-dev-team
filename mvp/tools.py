"""Scoped file tools + allowlisted test runner.

Safety rules for the MVP (from the v2 design, in miniature):
- Dev/Tester may only touch files under sample_app/.
- The only shell command allowed is ``python -m pytest ...``.
- NOT a sandbox: pytest executes the agent-written tests as normal Python
  with the user's privileges (see README "Known limitations").

Workspace model:
- ``fixtures/sample_app_pristine/`` is the committed starting state.
- ``sample_app/`` is the gitignored working copy the agents modify.
  ``reset_workspace()`` rebuilds it from the pristine copy.
"""
from __future__ import annotations

import difflib
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCOPE = PROJECT_ROOT / "sample_app"
PRISTINE = PROJECT_ROOT / "fixtures" / "sample_app_pristine"

# Defaults for the fixed demo task (TASK.md). Agents read the real paths
# from the run state, so step 2's PM can point them at other files.
DEFAULT_TARGET_FILE = "sample_app/tasks.py"
DEFAULT_TEST_FILE = "sample_app/tests/test_due_dates.py"

_COUNT_RE = re.compile(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed)\b")
# Words in the final summary line that mean "this test verified nothing".
_UNVERIFIED_WORDS = ("skipped", "xfailed", "xpassed")
# Second, independent signal: the -rsxX short summary lists each such test.
_UNVERIFIED_LINE_RE = re.compile(r"^(SKIPPED|XFAIL|XPASS)\b", re.MULTILINE)
_IGNORED_DIRS = {"__pycache__", ".pytest_cache"}


def _check_scope(path: Path) -> Path:
    resolved = (PROJECT_ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    if resolved != SCOPE and SCOPE not in resolved.parents:
        raise ValueError(f"refused: {path} is outside the agent scope ({SCOPE})")
    return resolved


def read_file(path: str) -> str:
    return _check_scope(Path(path)).read_text(encoding="utf-8")


def write_file(path: str, content: str) -> str:
    target = _check_scope(Path(path))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return str(target)


def reset_workspace(source: Path = PRISTINE) -> None:
    """Replace sample_app/ with a fresh copy of ``source`` (a fixture dir)."""
    if SCOPE.exists():
        shutil.rmtree(SCOPE)
    shutil.copytree(
        source, SCOPE, ignore=shutil.ignore_patterns(*_IGNORED_DIRS, "*.pyc")
    )


def _source_files(root: Path) -> dict[str, list[str]]:
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix == ".py" and not (_IGNORED_DIRS & set(p.parts)):
            files[p.relative_to(root).as_posix()] = (
                p.read_text(encoding="utf-8").splitlines()
            )
    return files


def workspace_diff(base: Path = PRISTINE) -> str:
    """Unified diff of every .py file: ``base`` fixture vs working copy."""
    before, after = _source_files(base), _source_files(SCOPE)
    chunks = []
    for rel in sorted(before.keys() | after.keys()):
        chunks.extend(
            difflib.unified_diff(
                before.get(rel, []),
                after.get(rel, []),
                f"a/sample_app/{rel}" if rel in before else "/dev/null",
                f"b/sample_app/{rel}" if rel in after else "/dev/null",
                lineterm="",
            )
        )
    return "\n".join(chunks)


def classify_run(
    returncode: int,
    passed: int,
    failed: int,
    errors: int,
    log: str = "",
    skipped: int = 0,
) -> str:
    """Turn a pytest result into one outcome the graph can route on.

    Returns one of:
      "green"  - the suite ran and everything passed
      "red"    - the suite ran and at least one test failed, OR the tests
                 could not import a name that does not exist yet (the
                 feature is missing: a legitimate red-check failure)
      "broken" - pytest could not run the tests properly (syntax error,
                 wrong module name, internal/usage error, no tests)

    pytest exit codes: 0 all passed, 1 some tests failed, 2 interrupted
    (e.g. ImportError while collecting a test file), 3 internal error,
    4 usage error, 5 no tests collected.

    Rules:
    - Trust ``returncode`` over the parsed counts: "1 passed, 1 error"
      exits 1 and must never count as green.
    - Fail closed: anything not recognised is "broken", never "red", so a
      changed pytest/Python message blocks loudly instead of passing.
    - ``log`` is the FULL pytest output (not a tail).
    - ``skipped`` counts skipped + xfailed + xpassed tests. Each verified
      nothing, yet pytest still exits 0, so a suite holding one is "broken",
      never green (or red: Dev cannot fix a skip). This also catches code
      that calls pytest.skip at import to skip the whole test module.
    The contract is pinned by tests/test_classify.py (real pytest runs).
    """
    outcome = _EXIT_OUTCOME.get(returncode, "broken")
    if returncode == 2 and _is_missing_name_only(log):
        # Collection stopped only because a name the tests import does not
        # exist yet: the feature is missing, which is exactly a red check.
        outcome = "red"
    if skipped and outcome in ("green", "red"):
        outcome = "broken"
    return outcome


# 0 = all passed, 1 = some tests failed (incl. setup errors). Every other
# exit code is "broken" unless _is_missing_name_only says otherwise.
_EXIT_OUTCOME = {0: "green", 1: "red"}
# The exact exception line, class name included, so test output that just
# mentions the phrase does not match.
_MISSING_NAME_RE = re.compile(r"\bImportError: cannot import name '\w+'")
_BROKEN_MARKERS = ("SyntaxError", "IndentationError", "ModuleNotFoundError")


def _is_missing_name_only(log: str) -> bool:
    return bool(_MISSING_NAME_RE.search(log)) and not any(
        marker in log for marker in _BROKEN_MARKERS
    )


def run_pytest(paths: list[str] | None = None) -> dict:
    """Run pytest (allowlisted command only). Returns outcome, counts, log tail."""
    targets = paths or [str(SCOPE / "tests")]
    # -rsxX: list every skipped/xfailed/xpassed test in the short summary.
    cmd = [sys.executable, "-m", "pytest", "-q", "-rsxX", "-p", "no:cacheprovider",
           *targets]
    proc = subprocess.run(
        cmd, cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=120
    )
    log = (proc.stdout + proc.stderr).strip()
    tail = log.splitlines()[-15:] if log else []
    summary = next(
        (ln for ln in reversed(tail) if _COUNT_RE.search(ln) or "no tests ran" in ln), ""
    )
    counts = {"passed": 0, "failed": 0, "errors": 0, "skipped": 0}
    for num, word in _COUNT_RE.findall(summary):
        if word in _UNVERIFIED_WORDS:
            counts["skipped"] += int(num)
        else:
            counts["errors" if word.startswith("error") else word] = int(num)
    # Take the larger of the two signals, so a reworded summary line alone
    # cannot hide a skip (the canaries in tests/test_classify.py pin both).
    counts["skipped"] = max(counts["skipped"], len(_UNVERIFIED_LINE_RE.findall(log)))
    return {
        "returncode": proc.returncode,
        "outcome": classify_run(proc.returncode, **counts, log=log),
        **counts,
        "log": "\n".join(tail),
        "full_log": log,
    }
