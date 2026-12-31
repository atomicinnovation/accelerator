import ast
import os
import tempfile
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from tasks.shared import cargo, cargo_metadata, frontend_dist
from tasks.shared.frontend_dist import FrontendDist
from tasks.test import cli as test_cli
from tests.support.mise import load_mise_config
from tests.unit.tasks.module_syntax import forget_per_source_memos
from tests.unit.tasks.numbered_folders import link_beside
from tests.unit.tasks.stub_gh import StubGh


@pytest.fixture
def mise() -> dict:
    return load_mise_config()


@pytest.fixture
def shared_fixture_roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Keep a run of the cli task off the real shared root and logs.

    Also drops the fault-injection switches, so one left exported in a
    developer's shell never reaches a unit test.
    """
    monkeypatch.setattr(
        test_cli, "shared_fixtures_root", lambda: tmp_path / "shared-fixtures"
    )
    monkeypatch.setattr(
        test_cli, "_FIXTURE_LOGS", tmp_path / "vcs-fixture-logs"
    )
    monkeypatch.delenv("ACCELERATOR_SHARED_FIXTURES_HOLD", raising=False)
    monkeypatch.delenv("ACCELERATOR_SHARED_FIXTURES_FAIL", raising=False)


@pytest.fixture
def tmp_path(tmp_path: Path) -> Iterator[Path]:
    """Remove the link pytest never does, so later tests need not scan it."""
    yield tmp_path
    link_beside(tmp_path).unlink(missing_ok=True)


@pytest.fixture(scope="session")
def new_folder(
    tmp_path_factory: pytest.TempPathFactory,
) -> Callable[[str], Path]:
    """Make a folder without a scan of the folders made before it.

    `tmp_path_factory.mktemp` lists all of them to number the next one.
    """
    parent = tmp_path_factory.mktemp("unnumbered")
    return lambda name: Path(tempfile.mkdtemp(prefix=f"{name}-", dir=parent))


@pytest.fixture(autouse=True)
def outside_a_ci_cache_job(
    new_folder: Callable[[str], Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep every unit test off the real Actions cache and its job token."""
    for variable in (
        "ACCELERATOR_RUST_CACHE_HIT",
        "ACCELERATOR_RUST_CACHE_KEY",
        "ACCELERATOR_RUST_CACHE_SHARED_KEY",
        "GH_TOKEN",
    ):
        monkeypatch.delenv(variable, raising=False)
    runner_temp = new_folder("runner-temp")
    monkeypatch.setenv("RUNNER_TEMP", str(runner_temp))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(runner_temp / "summary"))
    cargo_metadata.resolved_dependencies.cache_clear()
    cargo.default_guard.cache_clear()


@pytest.fixture(autouse=True)
def overlay_binaries_stubbed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, str]:
    """Keep the test-lane overlay from claiming out of the real cli/target/."""
    stubs = {
        "ACCELERATOR_BIN": str(tmp_path / "stub-bin" / "accelerator"),
        "ACCELERATOR_CORPUS_BIN": str(
            tmp_path / "stub-bin" / "accelerator-corpus"
        ),
    }
    for variable, stub in stubs.items():
        monkeypatch.setenv(variable, stub)
    return stubs


@pytest.fixture(autouse=True)
def frontend_dist_in_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> FrontendDist:
    in_tmp = FrontendDist(
        live=tmp_path / "frontend" / "dist",
        exchange_lock=tmp_path / "locks" / "frontend-dist-exchange.lock",
        publish_lock=tmp_path / "locks" / "frontend-dist-publish.lock",
    )
    monkeypatch.setattr(frontend_dist, "FRONTEND_DIST", in_tmp)
    return in_tmp


@pytest.fixture
def stub_gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> StubGh:
    stub = StubGh.on_path_in(tmp_path / "stub-gh")
    monkeypatch.setenv("PATH", f"{stub.directory}:{os.environ['PATH']}")
    return stub


@pytest.fixture
def parses(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    forget_per_source_memos()
    counted: Counter[str] = Counter()
    real_parse = ast.parse

    def counting_parse(source, *args, **kwargs):
        counted[source] += 1
        return real_parse(source, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", counting_parse)
    return counted
