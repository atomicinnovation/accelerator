import json
from pathlib import PurePosixPath

import pytest

from tasks.shared.baseline_inventory.choices import ApiRead, RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    UnfoundedCopyManifestReadError,
    UnloggedEvidenceError,
    UnrecordedApiReadError,
)
from tasks.shared.baseline_inventory.read_log_audit import (
    refuse_unfounded_copy_manifest_reads,
    refuse_unlogged_evidence,
    refuse_unrecorded_api_reads,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    SavedCopy,
    SavedFile,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
    MAIN_RUN,
    PULL_REQUEST_RUN,
    api_read,
    choices_document,
    ci_run_read,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    saved_evidence,
)

LISTING_REQUEST = (
    "listing main-runs-1 repos/atomic/accelerator/actions/workflows/main.yml/"
    "runs?created=2026-12-01..2026-12-21&per_page=100"
)
COPIED_RUNS = (MAIN_RUN, PULL_REQUEST_RUN, LEFT_OUT_MACOS_5_CPUS, LEFT_OUT_RED)
SAVED_RESPONSES = (29, 32, 32, 32)
SAVED_FILES = (
    SavedFile(
        PurePosixPath("listings/main-runs-1.json"), "listing main-runs-1", "d"
    ),
    SavedFile(
        PurePosixPath("pull-requests/250/pull.json"), "pull request 250", "d"
    ),
    SavedFile(
        PurePosixPath("pull-requests/250/commits.json"),
        "pull request 250 commits",
        "d",
    ),
    SavedFile(
        PurePosixPath("contending-runs/900/attempt-1/jobs.json"),
        "jobs of 900/1",
        "d",
    ),
    SavedFile(PurePosixPath("reads/api-reads.jsonl"), None, "d"),
)
FILE_READS = (
    api_read(LISTING_REQUEST, requests_made=2, counted_by="pages"),
    api_read("pull request 250"),
    api_read("pull request 250 commits", counted_by="pages"),
    api_read("jobs of 900/1", counted_by="pages"),
)


def _copy_manifest_read(run: str, requests_made: int, at: int) -> dict:
    return api_read(
        f"measure:ci-run {run}",
        started_at=f"2026-12-21T09:{at:02}:00Z",
        ended_at=f"2026-12-21T09:{at:02}:40Z",
        requests_made=requests_made,
        counted_by="copy-manifest",
        fetched=run,
        detail="a bound from the copy's saved responses",
    )


COPY_MANIFEST_READS = tuple(
    _copy_manifest_read(run, responses + 2, at)
    for at, (run, responses) in enumerate(
        zip(COPIED_RUNS, SAVED_RESPONSES, strict=True), start=40
    )
)


def _reads(reads) -> tuple[ApiRead, ...]:
    return tuple(
        ApiRead.model_validate_json(json.dumps(read)) for read in reads
    )


def _choices(api_reads) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(choices_document(api_reads=list(api_reads)))
    )


def _evidence(log=FILE_READS, files=SAVED_FILES, copies=COPIED_RUNS):
    return saved_evidence(
        read_log=_reads(log),
        files=files,
        copies={
            run: SavedCopy(run, responses)
            for run, responses in zip(COPIED_RUNS, SAVED_RESPONSES, strict=True)
            if run in copies
        },
    )


def _audited(log, api_reads, *, copies=COPIED_RUNS) -> None:
    choices = _choices(api_reads)
    evidence = _evidence(log, copies=copies)
    refuse_unfounded_copy_manifest_reads(choices, evidence)
    refuse_unlogged_evidence(choices, evidence)
    refuse_unrecorded_api_reads(choices, evidence)


class TestTheCopyManifestReads:
    def test_the_four_evidence_fetches_counted_from_their_copies_pass(self):
        _audited(FILE_READS, (*FILE_READS, *COPY_MANIFEST_READS))

    def test_a_read_naming_a_copy_with_a_logged_fetch_is_refused(self):
        fetched = ci_run_read(MAIN_RUN)

        with pytest.raises(UnfoundedCopyManifestReadError) as refused:
            _audited(
                (*FILE_READS, fetched),
                (*FILE_READS, fetched, *COPY_MANIFEST_READS),
            )

        assert MAIN_RUN in str(refused.value)

    def test_a_read_naming_a_run_with_no_copy_is_refused(self):
        with pytest.raises(UnfoundedCopyManifestReadError) as refused:
            _audited(
                FILE_READS,
                (*FILE_READS, *COPY_MANIFEST_READS),
                copies=COPIED_RUNS[1:],
            )

        assert MAIN_RUN in str(refused.value)

    def test_two_reads_naming_one_copy_are_refused(self):
        again = _copy_manifest_read(MAIN_RUN, 31, 50)

        with pytest.raises(UnfoundedCopyManifestReadError) as refused:
            _audited(FILE_READS, (*FILE_READS, *COPY_MANIFEST_READS, again))

        assert MAIN_RUN in str(refused.value)

    def test_a_count_other_than_the_saved_responses_and_two_is_refused(self):
        one_too_few = (
            _copy_manifest_read(MAIN_RUN, 30, 40),
            *COPY_MANIFEST_READS[1:],
        )

        with pytest.raises(UnfoundedCopyManifestReadError) as refused:
            _audited(FILE_READS, (*FILE_READS, *one_too_few))

        assert '"requests_made": 31' in str(refused.value)


class TestUnloggedEvidence:
    def test_a_copy_with_no_read_naming_it_is_refused(self):
        with pytest.raises(UnloggedEvidenceError) as refused:
            _audited(FILE_READS, (*FILE_READS, *COPY_MANIFEST_READS[1:]))

        assert f"copy {MAIN_RUN}" in str(refused.value)

    def test_a_copy_with_a_logged_fetch_passes(self):
        fetched = ci_run_read(MAIN_RUN)

        _audited(
            (*FILE_READS, fetched),
            (*FILE_READS, fetched, *COPY_MANIFEST_READS[1:]),
        )

    def test_a_copy_fetched_twice_is_refused(self):
        fetches = (ci_run_read(MAIN_RUN), ci_run_read(MAIN_RUN))

        with pytest.raises(UnloggedEvidenceError) as refused:
            _audited(
                (*FILE_READS, *fetches),
                (*FILE_READS, *fetches, *COPY_MANIFEST_READS[1:]),
            )

        assert f"copy {MAIN_RUN}" in str(refused.value)

    @pytest.mark.parametrize("unread", range(len(FILE_READS)), ids=str)
    def test_a_saved_file_with_no_read_naming_it_is_refused(self, unread):
        log = tuple(
            read for index, read in enumerate(FILE_READS) if index != unread
        )

        with pytest.raises(UnloggedEvidenceError) as refused:
            _audited(log, (*log, *COPY_MANIFEST_READS))

        assert SAVED_FILES[unread].path.as_posix() in str(refused.value)

    def test_a_saved_file_read_twice_is_refused(self):
        log = (*FILE_READS, FILE_READS[1])

        with pytest.raises(UnloggedEvidenceError) as refused:
            _audited(log, (*log, *COPY_MANIFEST_READS))

        assert "pull-requests/250/pull.json" in str(refused.value)

    def test_a_failed_read_does_not_count(self):
        failed = api_read("pull request 250", outcome="failed")
        log = (failed, *FILE_READS[:1], *FILE_READS[2:])

        with pytest.raises(UnloggedEvidenceError):
            _audited(log, (*log, *COPY_MANIFEST_READS))

    def test_a_carried_earlier_window_read_names_nothing(self):
        carried = api_read(f"earlier window: {LISTING_REQUEST}")
        log = (carried, *FILE_READS[1:])

        with pytest.raises(UnloggedEvidenceError) as refused:
            _audited(log, (*log, *COPY_MANIFEST_READS))

        assert "listings/main-runs-1.json" in str(refused.value)


class TestTheRecordedReads:
    def test_a_log_line_missing_from_the_choices_is_refused(self):
        with pytest.raises(UnrecordedApiReadError) as refused:
            _audited(FILE_READS, (*FILE_READS[1:], *COPY_MANIFEST_READS))

        assert LISTING_REQUEST in str(refused.value)

    @pytest.mark.parametrize(
        "change",
        [
            {"requests_made": 3},
            {
                "span": {
                    "started_at": "2026-12-21T09:30:00Z",
                    "ended_at": "2026-12-21T09:31:30Z",
                }
            },
        ],
        ids=["its count", "its span"],
    )
    def test_a_log_line_whose_entry_differs_is_refused(self, change):
        recorded = (FILE_READS[0] | change, *FILE_READS[1:])

        with pytest.raises(UnrecordedApiReadError) as refused:
            _audited(FILE_READS, (*recorded, *COPY_MANIFEST_READS))

        assert LISTING_REQUEST in str(refused.value)

    def test_a_read_neither_logged_nor_counted_from_a_copy_is_refused(self):
        unlogged = api_read("pull request 999")

        with pytest.raises(UnrecordedApiReadError) as refused:
            _audited(FILE_READS, (*FILE_READS, unlogged, *COPY_MANIFEST_READS))

        assert "pull request 999" in str(refused.value)
