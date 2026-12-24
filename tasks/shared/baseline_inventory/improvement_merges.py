import json
from collections.abc import Iterator
from typing import Final

from tasks.shared.baseline_inventory.choices import (
    Improvement,
    ImprovementMerge,
    Merged,
    NotMerged,
    RecordedChoices,
    recorded_instant,
)
from tasks.shared.baseline_inventory.errors import (
    MisrecordedImprovementMergeError,
    StaleImprovementPullRequestError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    SavedEvidence,
    SavedPullRequest,
)

IMPROVEMENTS_BEFORE_THE_BASELINE: Final = frozenset({1, 2})


def _with_saved_pull_requests(
    choices: RecordedChoices, evidence: SavedEvidence
) -> Iterator[tuple[Improvement, SavedPullRequest]]:
    for improvement in choices.children_checked.improvements:
        if improvement.pull_request is not None:
            yield improvement, evidence.pull_requests[improvement.pull_request]


def _merge_of(
    improvement: Improvement, saved: SavedPullRequest
) -> ImprovementMerge | None:
    pull_request = saved.pull_request
    if pull_request.merged_at is None or pull_request.merge_commit is None:
        return None
    return ImprovementMerge(
        item=improvement.item,
        commit=pull_request.merge_commit,
        merged_at=pull_request.merged_at,
    )


def _first_merge(
    choices: RecordedChoices, evidence: SavedEvidence
) -> ImprovementMerge | None:
    merges = [
        merge
        for improvement, saved in _with_saved_pull_requests(choices, evidence)
        if improvement.number not in IMPROVEMENTS_BEFORE_THE_BASELINE
        and (merge := _merge_of(improvement, saved)) is not None
    ]
    return min(merges, key=lambda merge: merge.merged_at, default=None)


def _merge_json(merge: ImprovementMerge | None) -> str:
    if merge is None:
        return "null"
    return json.dumps(
        {
            "item": merge.item,
            "commit": merge.commit,
            "merged_at": recorded_instant(merge.merged_at),
        }
    )


def _refuse_a_misrecorded_first_merge(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    derived = _first_merge(choices, evidence)
    if choices.first_improvement_merge != derived:
        raise MisrecordedImprovementMergeError(
            f"first_improvement_merge is not the earliest merge among the "
            f"saved pull requests of the improvements other than "
            f"[1] and [2]; record "
            f'"first_improvement_merge": {_merge_json(derived)}'
        )


def _marker_merge_json(
    merge: ImprovementMerge | None, saved: SavedPullRequest
) -> str:
    if merge is not None:
        return json.dumps(
            {
                "standing": "merged",
                "commit": merge.commit,
                "merged_at": recorded_instant(merge.merged_at),
            }
        )
    checked = (
        {}
        if saved.read is None
        else {"checked_at": recorded_instant(saved.read.span.ended_at)}
    )
    return json.dumps({"standing": "not merged", **checked})


def _agrees(
    marker_merge: Merged | NotMerged, merge: ImprovementMerge | None
) -> bool:
    if merge is None:
        return isinstance(marker_merge, NotMerged)
    return (
        isinstance(marker_merge, Merged)
        and marker_merge.commit == merge.commit
        and marker_merge.merged_at == merge.merged_at
    )


def _refuse_misrecorded_markers(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    markers = {marker.name: marker for marker in choices.ancestry_markers}
    for improvement, saved in _with_saved_pull_requests(choices, evidence):
        marker = markers.get(improvement.item)
        if marker is None:
            continue
        merge = _merge_of(improvement, saved)
        if not _agrees(marker.merge, merge):
            raise MisrecordedImprovementMergeError(
                f"marker {marker.name!r} is not recorded as its saved pull "
                f"request #{saved.pull_request.number} stands; record its "
                f'"merge": {_marker_merge_json(merge, saved)}'
            )


def refuse_misrecorded_improvement_merges(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    _refuse_a_misrecorded_first_merge(choices, evidence)
    _refuse_misrecorded_markers(choices, evidence)


def refuse_stale_improvement_pull_requests(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    for improvement, saved in _with_saved_pull_requests(choices, evidence):
        read = saved.read
        if read is not None and read.span.ended_at < choices.cut_off:
            raise StaleImprovementPullRequestError(
                f"the saved pull request {saved.path} of {improvement.item} "
                f"was read at {read.span.ended_at.isoformat()}, before the "
                f"cut_off {choices.cut_off.isoformat()}; save it again after "
                f"the cut-off, in a new baseline directory"
            )
