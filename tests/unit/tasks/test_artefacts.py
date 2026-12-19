import pytest

from tasks.build import cli_dev
from tasks.shared.cargo_command import MessageFormat
from tasks.shared.dev_builds import SHIM, package_build_command
from tests.support import artefacts
from tests.unit.tasks.recording_context import RecordingContext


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


def test_the_in_pytest_launcher_build_is_the_mise_dev_build(cargo_calls):
    context = RecordingContext()
    cli_dev(context)
    [mise_build] = context.argvs

    with pytest.raises(_CargoReachedError):
        artefacts.build_launcher()

    assert cargo_calls == [
        [
            *(word for word in mise_build if word != MessageFormat.CARGO),
            "--quiet",
        ]
    ]


def test_the_in_pytest_shim_build_builds_the_shim_alone(cargo_calls):
    with pytest.raises(_CargoReachedError):
        artefacts.build_shim()

    assert cargo_calls == [[*package_build_command(SHIM).argv(), "--quiet"]]


def test_a_claim_of_a_binary_the_dev_build_does_not_make_fails():
    with pytest.raises(pytest.fail.Exception, match="_DEV_BUILT"):
        artefacts.claim_task_built("accelerator-jira")
