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


def test_a_claim_of_an_artefact_never_built_fails_naming_it(tmp_path):
    absent = tmp_path / "accelerator"

    with pytest.raises(pytest.fail.Exception, match=f"not built: {absent}$"):
        artefacts.claim_artefact(absent, timeout=0.1)


def test_a_claim_of_a_task_built_binary_never_built_fails_naming_it(tmp_path):
    empty = tmp_path / "target"
    expected = empty / "debug" / "accelerator-research"

    with pytest.raises(pytest.fail.Exception, match=f"not built: {expected}$"):
        artefacts.claim_task_built(
            "accelerator-research", target_dir=empty, timeout=0.1
        )


def test_artefacts_sharing_a_name_are_claimed_without_overwriting_each_other(
    tmp_path,
):
    first = tmp_path / "first" / "accelerator"
    second = tmp_path / "second" / "accelerator"
    for built, payload in ((first, b"first"), (second, b"second")):
        built.parent.mkdir()
        built.write_bytes(payload)
        built.chmod(0o755)

    from_first = artefacts.claim_artefact(first)
    from_second = artefacts.claim_artefact(second)

    assert from_first != from_second
    assert from_first.read_bytes() == b"first"
    assert from_second.read_bytes() == b"second"
