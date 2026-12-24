import json

import pytest

from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import (
    IncompleteRunCopyError,
    NoSavedCopyError,
)
from tasks.shared.ci_timing.read_path import (
    record_for,
    run_under_its_workflow_for,
)
from tasks.shared.ci_timing.run_copy import fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunAddress, RunReference
from tasks.shared.ci_timing.workflow import Workflow
from tests.unit.tasks.shared.ci_timing.doubles import (
    REPOSITORY,
    RUN_ID,
    SIGNATURES,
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

    record = record_for(
        REPOSITORY,
        REFERENCE,
        transport,
        source,
        offline=False,
        signatures=SIGNATURES,
    )

    assert (record.run_id, record.attempt) == (RUN_ID, 1)
    assert [job.name for job in record.jobs] == ["Check cli"]
    assert (source.attempt_directory(RUN_ID, 1) / "copy.json").is_file()
    assert len(transport.requests) == 4


def test_offline_rebuilds_the_same_record_with_no_request(tmp_path):
    source = CopySource(tmp_path / "ci", writable=True)
    fetched = record_for(
        REPOSITORY,
        REFERENCE,
        FixtureRun().transport(),
        source,
        offline=False,
        signatures=SIGNATURES,
    )
    transport = RecordedTransport()

    rebuilt = record_for(
        REPOSITORY,
        REFERENCE,
        transport,
        source,
        offline=True,
        signatures=SIGNATURES,
    )

    assert rebuilt == fetched
    assert transport.requests == []


def test_offline_with_no_copy_is_refused_naming_the_run(tmp_path):
    source = CopySource(tmp_path / "ci", writable=True)
    transport = RecordedTransport()

    with pytest.raises(NoSavedCopyError, match=f"run {RUN_ID}/1"):
        record_for(
            REPOSITORY,
            REFERENCE,
            transport,
            source,
            offline=True,
            signatures=SIGNATURES,
        )

    assert transport.requests == []


def test_a_read_only_root_is_read_and_never_written(tmp_path):
    source = _preserved(tmp_path)
    before = _files_under(source.root)
    transport = RecordedTransport()

    record = record_for(
        REPOSITORY,
        RunReference(RUN_ID, None),
        transport,
        source,
        offline=False,
        signatures=SIGNATURES,
    )

    assert (record.run_id, record.attempt) == (RUN_ID, 1)
    assert transport.requests == []
    assert _files_under(source.root) == before


def test_an_incomplete_copy_under_a_read_only_root_is_refused(tmp_path):
    source = _preserved(tmp_path)
    (source.attempt_directory(RUN_ID, 1) / "logs/attempt-1.zip").unlink()
    before = _files_under(source.root)
    transport = FixtureRun().transport()

    with pytest.raises(IncompleteRunCopyError, match="preserve the copy"):
        record_for(
            REPOSITORY,
            REFERENCE,
            transport,
            source,
            offline=False,
            signatures=SIGNATURES,
        )

    assert transport.requests == []
    assert _files_under(source.root) == before


def test_a_run_absent_from_a_read_only_root_is_refused_naming_the_root(
    tmp_path,
):
    source = CopySource(tmp_path / "preserved", writable=False)

    with pytest.raises(NoSavedCopyError, match=str(source.root)):
        record_for(
            REPOSITORY,
            REFERENCE,
            FixtureRun().transport(),
            source,
            offline=False,
            signatures=SIGNATURES,
        )


def test_another_repository_is_named_in_every_request_and_the_manifest(
    tmp_path,
):
    source = CopySource(tmp_path / "ci", writable=True)
    transport = FixtureRun(repository="fork/accel").transport()

    record = record_for(
        "fork/accel",
        RunReference(RUN_ID, None),
        transport,
        source,
        offline=False,
        signatures=SIGNATURES,
    )

    assert len(transport.endpoints) == 5
    assert all(e.startswith("repos/fork/accel/") for e in transport.endpoints)
    assert record.repository == "fork/accel"
    directory = source.attempt_directory(RUN_ID, 1)
    manifest = json.loads((directory / "copy.json").read_text())
    assert manifest["repository"] == "fork/accel"
    assert all(
        entry["endpoint"].startswith("repos/fork/accel/")
        for entry in manifest["files"]
    )


def test_a_run_is_read_with_the_workflow_it_ran_under(tmp_path):
    source = _preserved(tmp_path)
    copy_directory = source.attempt_directory(RUN_ID, 1)
    [workflow_file] = (copy_directory / "workflow").iterdir()

    run = run_under_its_workflow_for(
        REPOSITORY,
        REFERENCE,
        RecordedTransport(),
        source,
        offline=True,
        signatures=SIGNATURES,
    )

    assert run.record == record_for(
        REPOSITORY,
        REFERENCE,
        RecordedTransport(),
        source,
        offline=True,
        signatures=SIGNATURES,
    )
    assert run.workflow == Workflow.parse(workflow_file.read_text())
