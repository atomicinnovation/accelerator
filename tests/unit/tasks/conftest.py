from pathlib import Path

import pytest

from tasks.shared import frontend_dist
from tasks.shared.frontend_dist import FrontendDist
from tasks.test import cli as test_cli
from tests.support.mise import load_mise_config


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
