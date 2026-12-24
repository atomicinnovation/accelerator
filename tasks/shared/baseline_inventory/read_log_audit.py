from collections import Counter

from tasks.shared.baseline_inventory.choices import (
    ApiRead,
    ApiReadOutcome,
    RecordedChoices,
    RequestCountSource,
)
from tasks.shared.baseline_inventory.errors import (
    UnfoundedCopyManifestReadError,
    UnloggedEvidenceError,
    UnrecordedApiReadError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    SavedEvidence,
    named_file_request,
)
from tasks.shared.ci_timing.baseline_inventory import AttemptId

_LOOKUPS_BEYOND_THE_COPY = 2


def _copy_manifest_reads(choices: RecordedChoices) -> list[ApiRead]:
    return [
        read
        for read in choices.api_reads
        if read.counted_by is RequestCountSource.COPY_MANIFEST
    ]


def _logged_fetches(evidence: SavedEvidence) -> Counter[AttemptId]:
    return Counter(
        read.fetched
        for read in evidence.read_log
        if read.outcome is ApiReadOutcome.SUCCEEDED and read.fetched is not None
    )


def _described(read: ApiRead) -> str:
    return (
        f"{read.request!r} ({read.span.started_at.isoformat()} to "
        f"{read.span.ended_at.isoformat()}, {read.requests_made} requests)"
    )


def refuse_unfounded_copy_manifest_reads(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    logged = _logged_fetches(evidence)
    counted: set[AttemptId] = set()
    for read in _copy_manifest_reads(choices):
        run = read.fetched
        copy = None if run is None else evidence.copies.get(run)
        if run is None or copy is None:
            raise UnfoundedCopyManifestReadError(
                f"the copy-manifest read {_described(read)} names no saved "
                f"copy to count; record it against the copy it counts, or "
                f"drop it"
            )
        if logged[run]:
            raise UnfoundedCopyManifestReadError(
                f"the copy-manifest read {_described(read)} names copy {run}, "
                f"whose fetch the read log holds; drop the copy-manifest read"
            )
        if run in counted:
            raise UnfoundedCopyManifestReadError(
                f"the copy-manifest read {_described(read)} names copy {run} "
                f"a second time; keep one copy-manifest read for it"
            )
        counted.add(run)
        derived = copy.saved_responses + _LOOKUPS_BEYOND_THE_COPY
        if read.requests_made != derived:
            raise UnfoundedCopyManifestReadError(
                f"the copy-manifest read {_described(read)} does not count "
                f"copy {run}'s {copy.saved_responses} saved responses and "
                f"{_LOOKUPS_BEYOND_THE_COPY} lookups; record "
                f'"requests_made": {derived}'
            )


def _refuse_unlogged_copies(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    reads = _logged_fetches(evidence) + Counter(
        read.fetched for read in _copy_manifest_reads(choices)
    )
    for run in evidence.copies:
        if reads[run] != 1:
            raise UnloggedEvidenceError(
                f"copy {run} is named by {reads[run]} succeeded reads, not "
                f"one; every saved copy is fetched once, through the operator "
                f"script, which logs the fetch"
            )


def _refuse_unlogged_files(evidence: SavedEvidence) -> None:
    reads = Counter(
        named_file_request(read.request)
        for read in evidence.read_log
        if read.outcome is ApiReadOutcome.SUCCEEDED
    )
    for file in evidence.files:
        if file.request is not None and reads[file.request] != 1:
            raise UnloggedEvidenceError(
                f"the saved file {file.path} is named by "
                f"{reads[file.request]} succeeded reads of "
                f"{file.request!r}, not one; every saved file is read once, "
                f"through the operator script, which logs the read"
            )


def refuse_unlogged_evidence(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    _refuse_unlogged_copies(choices, evidence)
    _refuse_unlogged_files(evidence)


def refuse_unrecorded_api_reads(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    unmatched = list(choices.api_reads)
    for number, line in enumerate(evidence.read_log, start=1):
        if line in unmatched:
            unmatched.remove(line)
            continue
        differing = [read for read in unmatched if read.request == line.request]
        state = "differs from its entry in" if differing else "is missing from"
        raise UnrecordedApiReadError(
            f"read-log line {number}, {_described(line)}, {state} api_reads; "
            f"record api_reads as the read log's lines, unchanged, plus the "
            f"copy-manifest reads"
        )
    for read in unmatched:
        if read.counted_by is not RequestCountSource.COPY_MANIFEST:
            raise UnrecordedApiReadError(
                f"api_reads holds {_described(read)}, which is neither a "
                f"line of the read log nor a copy-manifest read; drop it, or "
                f"record the read the log holds"
            )
