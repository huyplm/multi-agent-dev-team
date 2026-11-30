"""Build the prompt for the independent hidden-test writer.

    python -m bench.writer_prompt due_date

The writer gets ONLY: the spec, the public signatures of the starting
module (no function bodies), and the conventions below. Never the
reference solution, the mutants, or any agent output.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bench.core import load_task  # noqa: E402


def public_signatures(source: str) -> str:
    """Classes (with fields) and function signatures, bodies replaced by '...'."""
    tree = ast.parse(source)
    out: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            decorators = "".join(f"@{ast.unparse(d)}\n" for d in node.decorator_list)
            fields = [
                "    " + ast.unparse(s) for s in node.body if isinstance(s, ast.AnnAssign)
            ]
            out.append(f"{decorators}class {node.name}:\n" + ("\n".join(fields) or "    ..."))
        elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            ret = f" -> {ast.unparse(node.returns)}" if node.returns else ""
            out.append(f"def {node.name}({ast.unparse(node.args)}){ret}: ...")
    return "\n\n".join(out)


def build_prompt(task_id: str) -> str:
    task = load_task(task_id)
    module = task.target_file.removesuffix(".py").replace("/", ".")
    fixture_target = task.fixture / Path(task.target_file).relative_to("sample_app")
    signatures = public_signatures(fixture_target.read_text(encoding="utf-8"))
    return f"""You are writing HIDDEN evaluation tests for a coding benchmark.
Another system will implement the spec below; your tests decide whether its
implementation is correct. You will never see that implementation.

SPEC:
{task.spec}

CURRENT PUBLIC API of `{module}` (before the change; bodies omitted):
```python
{signatures}
```

Rules:
- Test ONLY behaviour the spec states or that the current API already has.
  Do not test anything the spec leaves open (exact error messages, internal
  helpers, private names, performance).
- Cover every numbered point of the spec, its edge cases, and that existing
  behaviour still works.
- Each test should fail for a plausible wrong implementation (off-by-one,
  wrong order, missing filter, wrong default, mutating inputs...).
- Import only from `{module}` and the standard library. Plain pytest
  functions with plain asserts; `pytest.raises` is fine; no fixtures, no
  mocking, no randomness, no dates relative to the real today.
- Output ONLY one ```python fenced block with the complete test file.
"""


if __name__ == "__main__":
    print(build_prompt(sys.argv[1]))
