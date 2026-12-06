import shlex

import pytest
from invoke import Context

from tasks.build import cli_dev
from tasks.shared.dev_builds import SHIM, cargo_package_build_arguments
from tests.support import artefacts


class _CargoReachedError(Exception):
    pass


@pytest.fixture
def no_claims(monkeypatch):
    monkeypatch.setattr(artefacts, "_CLAIMED", {})


@pytest.fixture
def cargo_calls(monkeypatch, no_claims):
    calls = []

    def record(arguments, **_):
        calls.append(arguments)
        raise _CargoReachedError

    monkeypatch.setattr(artefacts, "require", lambda _: None)
    monkeypatch.setattr(artefacts.subprocess, "run", record)
    return calls


def test_the_in_pytest_launcher_build_is_the_mise_dev_build(
    cargo_calls, mocker
):
    ctx = mocker.MagicMock(spec=Context)
    cli_dev(ctx)

    with pytest.raises(_CargoReachedError):
        artefacts.build_launcher()

    assert cargo_calls == [[*shlex.split(ctx.run.call_args.args[0]), "--quiet"]]


def test_the_in_pytest_shim_build_builds_the_shim_alone(cargo_calls):
    with pytest.raises(_CargoReachedError):
        artefacts.build_shim()

    assert cargo_calls == [[*cargo_package_build_arguments(SHIM), "--quiet"]]


def test_a_claim_of_a_binary_the_dev_build_does_not_make_fails():
    with pytest.raises(pytest.fail.Exception, match="_DEV_BUILT"):
        artefacts.claim_task_built("accelerator-jira")
