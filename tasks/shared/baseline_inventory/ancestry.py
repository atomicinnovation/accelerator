from collections.abc import Mapping
from typing import Protocol

from tasks.shared.baseline_inventory.choices import (
    AncestryMarker,
    MarkerContainment,
    Merged,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.errors import AncestryContradictionError
from tasks.shared.ci_timing.baseline_inventory import AttemptId


class CommitAncestry(Protocol):
    def has_commit(self, commit: str) -> bool: ...

    def is_ancestor(self, ancestor: str, descendant: str) -> bool: ...


def _containment_wording(contained: bool) -> str:
    return "contains it" if contained else "does not contain it"


def _confirm_containment(
    run: AttemptId,
    commit: str,
    marker: AncestryMarker,
    recorded: MarkerContainment,
    lookup: CommitAncestry,
) -> None:
    if not isinstance(marker.merge, Merged):
        return
    merge = marker.merge.commit
    if not (lookup.has_commit(commit) and lookup.has_commit(merge)):
        return
    contained = lookup.is_ancestor(merge, commit)
    if contained != recorded.contained:
        raise AncestryContradictionError(
            f"run {run} records contained: {str(recorded.contained).lower()} "
            f"for marker {marker.name} ({merge}), but its commit "
            f"{commit} {_containment_wording(contained)}; correct the "
            f"recorded ancestry of run {run}"
        )


def confirm_ancestry(
    choices: RecordedChoices,
    run_commits: Mapping[AttemptId, str],
    lookup: CommitAncestry,
) -> None:
    markers = {marker.name: marker for marker in choices.ancestry_markers}
    for ancestry in choices.ancestry:
        for recorded in ancestry.contains:
            _confirm_containment(
                ancestry.run,
                run_commits[ancestry.run],
                markers[recorded.marker],
                recorded,
                lookup,
            )
