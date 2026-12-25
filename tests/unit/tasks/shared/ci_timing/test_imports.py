import ast

import pytest

from tasks.shared.paths import REPO_ROOT

_PACKAGE = "tasks.shared.ci_timing"
_PACKAGE_DIR = REPO_ROOT / "tasks" / "shared" / "ci_timing"
_ADAPTERS = frozenset({"gh_api"})
_COMPOSITION_ROOT = "wiring"
_BUILD_MEASUREMENT = "tasks.shared.build_measurement."
_SHARED_FROM_BUILD_MEASUREMENT = frozenset({"timeline", "record_model"})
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
    assert {"gh_api", "run_copy", "wiring"} <= set(_MODULES)


@pytest.mark.parametrize(
    "module", [m for m in _MODULES if m != _COMPOSITION_ROOT]
)
def test_only_wiring_imports_the_adapters(module):
    adapters = {f"{_PACKAGE}.{adapter}" for adapter in _ADAPTERS}
    assert not _imported_modules(module) & adapters


def test_wiring_imports_the_live_transport():
    assert f"{_PACKAGE}.gh_api" in _imported_modules(_COMPOSITION_ROOT)


@pytest.mark.parametrize("module", _MODULES)
def test_only_the_timeline_and_record_model_come_from_build_measurement(
    module,
):
    borrowed = {
        imported.removeprefix(_BUILD_MEASUREMENT)
        for imported in _imported_modules(module)
        if imported.startswith(_BUILD_MEASUREMENT)
    }
    assert borrowed <= _SHARED_FROM_BUILD_MEASUREMENT


@pytest.mark.parametrize("module", _MODULES)
def test_nothing_is_imported_from_tasks_outside_the_shared_package(module):
    assert not {
        imported
        for imported in _imported_modules(module)
        if (imported == "tasks" or imported.startswith("tasks."))
        and imported != "tasks.shared"
        and not imported.startswith("tasks.shared.")
    }


@pytest.mark.parametrize(
    "module",
    [
        "speed_classes",
        "calibration_file",
        "stratum",
        "left_out",
        "figure_gathering",
    ],
)
def test_what_a_comparison_builds_on_never_imports_a_comparison(module):
    assert not _imported_modules(module) & {
        f"{_PACKAGE}.comparison",
        f"{_PACKAGE}.comparison_pooled",
    }
