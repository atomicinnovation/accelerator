import pytest

from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import (
    InvalidRunReferenceError,
    NoSavedCopyError,
)
from tasks.shared.ci_timing.run_reference import (
    RunAddress,
    RunReference,
    resolve_attempt,
)
from tests.unit.tasks.shared.ci_timing.doubles import RecordedTransport

REPOSITORY = "o/r"


def test_a_bare_run_id_names_no_attempt():
    assert RunReference.parse("49655686661") == RunReference(49655686661, None)


def test_a_run_id_and_attempt_name_both():
    assert RunReference.parse("49655686661/4") == RunReference(49655686661, 4)


@pytest.mark.parametrize(
    "text",
    ["", "abc", "49655686661/", "/4", "49655686661/0", "1/2/3", "-1", "1/x"],
)
def test_anything_else_is_refused(text):
    with pytest.raises(InvalidRunReferenceError, match=repr(text)):
        RunReference.parse(text)


def test_a_reference_reads_as_it_is_written():
    assert str(RunReference(1, 2)) == "1/2"
    assert str(RunReference(1, None)) == "1"


def _saved(root, run_id: int, *attempts: int, manifest: bool = True) -> None:
    for attempt in attempts:
        directory = root / str(run_id) / f"attempt-{attempt}"
        directory.mkdir(parents=True)
        if manifest:
            (directory / "copy.json").write_text("{}")


class TestResolveAttempt:
    def test_an_attempt_in_the_reference_is_used_as_given(self, tmp_path):
        transport = RecordedTransport()

        address = resolve_attempt(
            RunReference(7, 3),
            REPOSITORY,
            transport,
            CopySource(tmp_path, writable=True),
            offline=False,
        )

        assert address == RunAddress(REPOSITORY, 7, 3)
        assert transport.requests == []

    def test_online_without_one_the_run_names_its_latest_attempt(
        self, tmp_path
    ):
        transport = RecordedTransport()
        transport.answer("repos/o/r/actions/runs/7", b'{"run_attempt": 2}')

        address = resolve_attempt(
            RunReference(7, None),
            REPOSITORY,
            transport,
            CopySource(tmp_path, writable=True),
            offline=False,
        )

        assert address == RunAddress(REPOSITORY, 7, 2)
        assert transport.endpoints == ["repos/o/r/actions/runs/7"]

    @pytest.mark.parametrize(
        ("writable", "offline"), [(True, True), (False, False), (False, True)]
    )
    def test_offline_or_read_only_the_highest_saved_attempt_is_read(
        self, tmp_path, writable, offline
    ):
        _saved(tmp_path, 7, 1, 2, 10)
        _saved(tmp_path, 7, 11, manifest=False)
        transport = RecordedTransport()

        address = resolve_attempt(
            RunReference(7, None),
            REPOSITORY,
            transport,
            CopySource(tmp_path, writable=writable),
            offline=offline,
        )

        assert address == RunAddress(REPOSITORY, 7, 10)
        assert transport.requests == []

    def test_offline_with_no_saved_attempt_is_refused_naming_the_run(
        self, tmp_path
    ):
        _saved(tmp_path, 7, 1, manifest=False)
        transport = RecordedTransport()

        with pytest.raises(NoSavedCopyError, match="run 7") as refusal:
            resolve_attempt(
                RunReference(7, None),
                REPOSITORY,
                transport,
                CopySource(tmp_path, writable=True),
                offline=True,
            )

        assert str(tmp_path) in str(refusal.value)
        assert transport.requests == []
