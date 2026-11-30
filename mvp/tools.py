"""Scoped file tools + allowlisted test runner.

Safety rules for the MVP (from the v2 design, in miniature):
- Dev/Tester may only touch files under sample_app/.
- The only shell command allowed is ``python -m pytest ...``.
- No network, no secrets, nothing outside the scope dir.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCOPE = PROJECT_ROOT / "sample_app"
TEST_FILE = SCOPE / "tests" / "test_due_dates.py"

_SUMMARY_RE = re.compile(r"(?:(\d+) failed, )?(\d+) passed")
_FAILED_RE = re.compile(r"(\d+) failed")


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


def run_pytest(paths: list[str] | None = None) -> dict:
    """Run pytest (allowlisted command only). Returns counts + log tail."""
    targets = paths or [str(SCOPE / "tests")]
    cmd = [sys.executable, "-m", "pytest", "-q", *targets]
    proc = subprocess.run(
        cmd, cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=120
    )
    log = (proc.stdout + proc.stderr).strip()
    passed, failed = 0, 0
    tail = log.splitlines()[-5:] if log else []
    summary = next((ln for ln in reversed(tail) if "passed" in ln or "failed" in ln), "")
    m = _SUMMARY_RE.search(summary)
    if m:
        failed = int(m.group(1) or 0)
        passed = int(m.group(2))
    elif "no tests ran" in log:
        passed, failed = 0, 0
    else:
        # Collection error or other non-summary outcome: treat as failure.
        failed = 1
    return {
        "returncode": proc.returncode,
        "passed": passed,
        "failed": failed,
        "log": "\n".join(tail),
    }
