import ast

import pytest

from tasks.shared.paths import REPO_ROOT

_PACKAGE_DIR = REPO_ROOT / "tasks" / "shared" / "baseline_inventory"
_HISTORY_ADAPTERS = "tasks.shared.build_measurement.history"
_COMPOSITION_ROOT = "wiring"
_MODULES = sorted(path.stem for path in _PACKAGE_DIR.glob("*.py"))


def _imported_modules(module: str) -> set[str]:
    tree = ast.parse((_PACKAGE_DIR / f"{module}.py").read_text())
    return {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    } | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }


def test_the_modules_are_found():
    assert {"ancestry", "choices", "wiring"} <= set(_MODULES)


@pytest.mark.parametrize(
    "module", [m for m in _MODULES if m != _COMPOSITION_ROOT]
)
def test_only_wiring_imports_the_history_adapters(module):
    assert _HISTORY_ADAPTERS not in _imported_modules(module)


def test_wiring_imports_the_history_adapters():
    assert _HISTORY_ADAPTERS in _imported_modules(_COMPOSITION_ROOT)
