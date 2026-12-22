import ast

import pytest

from tasks.shared.paths import REPO_ROOT

_PACKAGE = "tasks.shared.baseline_coverage"
_PACKAGE_DIR = REPO_ROOT / "tasks" / "shared" / "baseline_coverage"
_COMPOSITION_ROOT = "wiring"
_WIRED_ONLY = frozenset(
    {
        "tasks.shared.build_measurement.history",
        f"{_PACKAGE}.history_refusals",
    }
)
_NEVER_IMPORTED = frozenset(
    {"tasks.shared.ci_timing.gh_api", "tasks.shared.ci_timing.wiring"}
)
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
    assert {"history_refusals", "gate_changes", "wiring"} <= set(_MODULES)


@pytest.mark.parametrize(
    "module", [m for m in _MODULES if m != _COMPOSITION_ROOT]
)
def test_only_wiring_imports_the_history_adapters_and_their_refusals(module):
    assert not _imported_modules(module) & _WIRED_ONLY


def test_wiring_imports_the_history_adapters_and_their_refusals():
    assert _imported_modules(_COMPOSITION_ROOT) >= _WIRED_ONLY


@pytest.mark.parametrize("module", _MODULES)
def test_nothing_imports_the_ci_timing_adapters_or_their_wiring(module):
    assert not _imported_modules(module) & _NEVER_IMPORTED


@pytest.mark.parametrize("module", _MODULES)
def test_nothing_is_imported_from_tasks_outside_the_shared_package(module):
    assert not {
        imported
        for imported in _imported_modules(module)
        if (imported == "tasks" or imported.startswith("tasks."))
        and not imported.startswith("tasks.shared.")
    }
