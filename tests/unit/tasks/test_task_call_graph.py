import textwrap
from pathlib import Path

import pytest

from tests.unit.tasks.task_call_graph import ImportGraph


def _write(root: Path, relative: str, source: str = "") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(source))


@pytest.fixture
def root(tmp_path: Path) -> Path:
    _write(tmp_path, "tasks/__init__.py", "from tasks import build, measure\n")
    _write(tmp_path, "tasks/measure.py")
    _write(tmp_path, "tasks/shared/__init__.py")
    _write(tmp_path, "tasks/shared/paths.py")
    _write(tmp_path, "tasks/test/__init__.py")
    return tmp_path


def _imports(root: Path, module: str) -> frozenset[str]:
    return ImportGraph.of(root).modules_imported_by(module)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("import tasks.measure\n", id="import"),
        pytest.param("from tasks.measure import build\n", id="from-module"),
        pytest.param("from tasks import measure\n", id="from-package"),
    ],
)
def test_each_import_form_reaches_its_module(root, source):
    _write(root, "tasks/build.py", source)

    assert "tasks.measure" in _imports(root, "tasks.build")


def test_a_relative_import_resolves_against_its_package(root):
    _write(root, "tasks/test/cli.py", "from .filters import run\n")
    _write(root, "tasks/test/filters.py", "from ..measure import x\n")

    assert _imports(root, "tasks.test.cli") >= {
        "tasks.test.filters",
        "tasks.measure",
    }


def test_imports_are_followed_transitively(root):
    _write(root, "tasks/build.py", "from tasks.shared import dev_builds\n")
    _write(root, "tasks/shared/dev_builds.py", "import tasks.measure\n")

    assert "tasks.measure" in _imports(root, "tasks.build")


def test_the_tasks_package_which_imports_every_module_is_not_followed(root):
    _write(root, "tasks/build.py", "import tasks.shared.paths\n")

    assert _imports(root, "tasks.build") == {
        "tasks.shared",
        "tasks.shared.paths",
    }


def test_an_import_from_outside_tasks_is_not_followed(root):
    _write(root, "tasks/build.py", "import json\nfrom invoke import task\n")

    assert _imports(root, "tasks.build") == frozenset()
