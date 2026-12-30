import shutil
import textwrap
from collections import Counter
from pathlib import Path

import pytest

from tests.unit.tasks.module_syntax import forget_per_source_memos, syntax_tree
from tests.unit.tasks.task_call_graph import (
    RUN_CARGO,
    CallGraph,
    Function,
    ImportGraph,
    call_graph,
    reaches_run_cargo,
)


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


@pytest.mark.parametrize(
    ("relative", "source", "module", "reached"),
    [
        pytest.param(
            "tasks/build.py",
            "def run():\n    import tasks.measure\n",
            "tasks.build",
            "tasks.measure",
            id="import-inside-a-function",
        ),
        pytest.param(
            "tasks/build.py",
            "from . import measure\n",
            "tasks.build",
            "tasks.measure",
            id="bare-relative-from",
        ),
        pytest.param(
            "tasks/test/__init__.py",
            "from .. import measure\n",
            "tasks.test",
            "tasks.measure",
            id="relative-from-a-package-init",
        ),
    ],
)
def test_each_further_import_form_reaches_its_module(
    root, relative, source, module, reached
):
    _write(root, relative, source)

    assert reached in _imports(root, module)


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


def test_identical_sources_in_two_packages_resolve_their_own_imports(root):
    _write(root, "tasks/shared/build.py", "from . import paths\n")
    _write(root, "tasks/test/build.py", "from . import paths\n")
    _write(root, "tasks/test/paths.py")

    shared, test = (
        _imports(root, f"tasks.{package}.build")
        for package in ("shared", "test")
    )
    assert "tasks.shared.paths" in shared - test
    assert "tasks.test.paths" in test - shared


def test_an_import_graph_follows_a_module_rewritten_at_the_same_root(root):
    _write(root, "tasks/build.py", "")
    assert "tasks.measure" not in _imports(root, "tasks.build")

    _write(root, "tasks/build.py", "from tasks import measure\n")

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


def test_the_import_graph_of_a_copy_parses_no_module(root, tmp_path, parses):
    _write(root, "tasks/build.py", "from tasks import measure\n")
    ImportGraph.of(root)
    copied = tmp_path / "copy"
    shutil.copytree(root / "tasks", copied / "tasks")
    parses.clear()

    graph = ImportGraph.of(copied)

    assert parses == Counter()
    assert graph.modules_imported_by("tasks.build") == {"tasks.measure"}


RUN_CARGO_MODULE = """
def run_cargo(context, command):
    pass
"""


@pytest.fixture
def cargo_root(root: Path) -> Path:
    _write(root, "tasks/shared/cargo.py", RUN_CARGO_MODULE)
    return root


def _reaches_run_cargo(root: Path, module: str, function: str) -> bool:
    return CallGraph.of(root).reaches(Function(module, function), RUN_CARGO)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            """
            from tasks.shared.cargo import run_cargo

            def build(context):
                run_cargo(context, "build")
            """,
            id="an-imported-name",
        ),
        pytest.param(
            """
            from tasks.shared.cargo import run_cargo

            def build(context):
                _compile(context)

            def _compile(context):
                run_cargo(context, "build")
            """,
            id="a-same-module-call",
        ),
        pytest.param(
            """
            from tasks.shared import cargo

            def build(context):
                cargo.run_cargo(context, "build")
            """,
            id="a-module-attribute",
        ),
        pytest.param(
            """
            import tasks.shared.cargo

            def build(context):
                tasks.shared.cargo.run_cargo(context, "build")
            """,
            id="a-dotted-module-attribute",
        ),
        pytest.param(
            """
            from tasks.shared.cargo import run_cargo

            def build(context):
                for_each_target(context, _compile)

            def for_each_target(context, compile):
                pass

            def _compile(context):
                run_cargo(context, "build")
            """,
            id="a-function-passed-as-a-value",
        ),
        pytest.param(
            """
            from .shared.cargo import run_cargo as cargo

            def build(context):
                cargo(context, "build")
            """,
            id="a-relative-import-under-another-name",
        ),
    ],
)
def test_each_followed_reference_reaches_run_cargo(cargo_root, source):
    _write(cargo_root, "tasks/build.py", source)

    assert _reaches_run_cargo(cargo_root, "tasks.build", "build")


def test_a_call_into_another_tasks_module_is_followed(cargo_root):
    _write(
        cargo_root,
        "tasks/build.py",
        """
        from tasks.shared.cargo import run_cargo

        def cross_compile(context):
            run_cargo(context, "zigbuild")
        """,
    )
    _write(
        cargo_root,
        "tasks/release.py",
        """
        from . import build

        def prepare(context):
            build.cross_compile(context)
        """,
    )

    assert _reaches_run_cargo(cargo_root, "tasks.release", "prepare")


def test_an_import_alone_does_not_reach_run_cargo(cargo_root):
    _write(
        cargo_root,
        "tasks/release.py",
        """
        from tasks.shared.cargo import run_cargo

        def sign(context):
            context.run("minisign")
        """,
    )

    assert not _reaches_run_cargo(cargo_root, "tasks.release", "sign")


def test_a_reference_through_any_other_object_is_not_followed(cargo_root):
    _write(
        cargo_root,
        "tasks/build.py",
        """
        from tasks.shared.cargo import run_cargo

        STEPS = {"compile": run_cargo}

        def build(context):
            STEPS["compile"](context, "build")
        """,
    )

    assert not _reaches_run_cargo(cargo_root, "tasks.build", "build")


def test_the_call_graph_reuses_the_trees_the_import_graph_parsed(
    cargo_root, parses
):
    ImportGraph.of(cargo_root)
    parses.clear()

    CallGraph.of(cargo_root)

    assert parses == Counter()


def test_forgetting_per_source_memos_forgets_the_call_graphs_too(cargo_root):
    graph = call_graph(cargo_root)
    tree = syntax_tree("x = 1\n")

    forget_per_source_memos()

    assert call_graph(cargo_root) is not graph
    assert syntax_tree("x = 1\n") is not tree


@pytest.mark.parametrize("task", ["prerelease:prepare", "release:prepare"])
def test_a_release_path_prepare_task_reaches_run_cargo(task):
    assert reaches_run_cargo(task)


@pytest.mark.parametrize(
    "task",
    [
        "prerelease:sign",
        "release:sign",
        "prerelease:finalise",
        "release:finalise",
    ],
)
def test_a_sign_or_finalise_task_does_not_reach_run_cargo(task):
    assert not reaches_run_cargo(task)


def test_a_task_without_an_invoke_body_does_not_reach_run_cargo():
    assert not reaches_run_cargo("check")
