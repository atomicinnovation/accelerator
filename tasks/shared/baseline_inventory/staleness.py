from tasks.shared.baseline_inventory.choices import NotMerged, RecordedChoices
from tasks.shared.baseline_inventory.errors import StaleCheckError
from tasks.shared.baseline_inventory.saved_evidence import SavedEvidence


def refuse_stale_checks(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    cut_off = choices.cut_off
    checked_at = choices.children_checked.checked_at
    if checked_at < cut_off:
        raise StaleCheckError(
            f"children_checked was checked at {checked_at.isoformat()}, "
            f"before the cut_off {cut_off.isoformat()}; check the children "
            f"again, saving any newly opened pull request, and record when"
        )
    for marker in choices.ancestry_markers:
        if (
            isinstance(marker.merge, NotMerged)
            and marker.merge.checked_at < cut_off
        ):
            raise StaleCheckError(
                f"marker {marker.name!r} was checked as not merged at "
                f"{marker.merge.checked_at.isoformat()}, before the cut_off "
                f"{cut_off.isoformat()}; check whether it has merged again, "
                f"and record when"
            )
