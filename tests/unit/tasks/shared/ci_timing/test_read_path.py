import json

import pytest

from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import (
    IncompleteRunCopyError,
    NoSavedCopyError,
)
from tasks.shared.ci_timing.read_path import run_copy_for
from tasks.shared.ci_timing.run_copy import fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunAddress, RunReference
from tests.unit.tasks.shared.ci_timing.doubles import (
    REPOSITORY,
    RUN_ID,
    FixtureRun,
    RecordedTransport,
)

REFERENCE = RunReference(RUN_ID, 1)


def _files_under(root) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}


def _preserved(tmp_path) -> CopySource:
    source = CopySource(tmp_path / "preserved", writable=False)
    fetch_run_copy(
        RunAddress(REPOSITORY, RUN_ID, 1),
        FixtureRun().transport(),
        source.attempt_directory(RUN_ID, 1),
    )
    return source


def test_the_default_root_fetches_the_copy_then_reads_it(tmp_path):
    source = CopySource(tmp_path / "ci", writable=True)
    transport = FixtureRun().transport()

    copy = run_copy_for(REPOSITORY, REFERENCE, transport, source, offline=False)

    assert copy.directory == source.attempt_directory(RUN_ID, 1)
    assert len(transport.requests) == 4


def test_offline_reads_a_saved_copy_with_no_request(tmp_path):
    source = CopySource(tmp_path / "ci", writable=True)
    run_copy_for(
        REPOSITORY, REFERENCE, FixtureRun().transport(), source, offline=False
    )
    transport = RecordedTransport()

    run_copy_for(REPOSITORY, REFERENCE, transport, source, offline=True)

    assert transport.requests == []


def test_offline_with_no_copy_is_refused_naming_the_run(tmp_path):
    source = CopySource(tmp_path / "ci", writable=True)
    transport = RecordedTransport()

    with pytest.raises(NoSavedCopyError, match=f"run {RUN_ID}/1"):
        run_copy_for(REPOSITORY, REFERENCE, transport, source, offline=True)

    assert transport.requests == []


def test_a_read_only_root_is_read_and_never_written(tmp_path):
    source = _preserved(tmp_path)
    before = _files_under(source.root)
    transport = RecordedTransport()

    copy = run_copy_for(
        REPOSITORY, RunReference(RUN_ID, None), transport, source, offline=False
    )

    assert copy.directory == source.attempt_directory(RUN_ID, 1)
    assert transport.requests == []
    assert _files_under(source.root) == before


def test_an_incomplete_copy_under_a_read_only_root_is_refused(tmp_path):
    source = _preserved(tmp_path)
    (source.attempt_directory(RUN_ID, 1) / "logs/attempt-1.zip").unlink()
    before = _files_under(source.root)
    transport = FixtureRun().transport()

    with pytest.raises(IncompleteRunCopyError, match="preserve the copy"):
        run_copy_for(REPOSITORY, REFERENCE, transport, source, offline=False)

    assert transport.requests == []
    assert _files_under(source.root) == before


def test_a_run_absent_from_a_read_only_root_is_refused_naming_the_root(
    tmp_path,
):
    source = CopySource(tmp_path / "preserved", writable=False)

    with pytest.raises(NoSavedCopyError, match=str(source.root)):
        run_copy_for(
            REPOSITORY,
            REFERENCE,
            FixtureRun().transport(),
            source,
            offline=False,
        )


def test_another_repository_is_named_in_every_request_and_the_manifest(
    tmp_path,
):
    source = CopySource(tmp_path / "ci", writable=True)
    transport = FixtureRun(repository="fork/accel").transport()

    copy = run_copy_for(
        "fork/accel",
        RunReference(RUN_ID, None),
        transport,
        source,
        offline=False,
    )

    assert len(transport.endpoints) == 5
    assert all(e.startswith("repos/fork/accel/") for e in transport.endpoints)
    manifest = json.loads((copy.directory / "copy.json").read_text())
    assert manifest["repository"] == "fork/accel"
    assert all(
        entry["endpoint"].startswith("repos/fork/accel/")
        for entry in manifest["files"]
    )
