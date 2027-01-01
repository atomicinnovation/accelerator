import ast
import functools
from collections.abc import Mapping
from pathlib import Path

GATE_MODULE = "gate"
PACKAGE = Path(__file__).parent


def running_harness() -> dict[str, str]:
    return {path.name: path.read_text() for path in PACKAGE.glob("*.py")}


def gate_closure(harness: Mapping[str, str]) -> set[str]:
    closure: set[str] = set()
    pending = [GATE_MODULE]
    while pending:
        module = pending.pop()
        if module in closure or f"{module}.py" not in harness:
            continue
        closure.add(module)
        pending.extend(_relative_imports(harness[f"{module}.py"]))
    return closure


@functools.cache
def _relative_imports(source: str) -> frozenset[str]:
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.level:
            if node.module:
                imported.add(node.module.split(".")[0])
            else:
                imported |= {alias.name for alias in node.names}
    return frozenset(imported)
