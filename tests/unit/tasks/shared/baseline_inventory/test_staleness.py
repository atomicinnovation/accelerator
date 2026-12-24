import json
from datetime import UTC, datetime, timedelta

import pytest

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.errors import StaleCheckError
from tasks.shared.baseline_inventory.staleness import refuse_stale_checks
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    MARKER_COMMIT,
    OPENING_MARKER,
    UNMERGED_MARKER,
    choices_document,
    merged_marker,
    unmerged_marker,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    saved_evidence,
)

CUT_OFF = datetime(2026, 12, 20, tzinfo=UTC)
NO_EVIDENCE = saved_evidence()


def _stamp(at: datetime) -> str:
    return at.isoformat()


def _choices(
    *, children_checked_at: datetime, marker_checked_at: datetime
) -> RecordedChoices:
    document = choices_document(cut_off=_stamp(CUT_OFF))
    document["children_checked"]["checked_at"] = _stamp(children_checked_at)
    document["ancestry_markers"] = [
        merged_marker(OPENING_MARKER, MARKER_COMMIT),
        unmerged_marker(UNMERGED_MARKER, _stamp(marker_checked_at)),
    ]
    return RecordedChoices.model_validate_json(json.dumps(document))


@pytest.mark.parametrize("at", [CUT_OFF, CUT_OFF + timedelta(hours=1)])
def test_checks_made_at_or_after_the_cut_off_pass(at):
    refuse_stale_checks(
        _choices(children_checked_at=at, marker_checked_at=at), NO_EVIDENCE
    )


def test_children_checked_before_the_cut_off_are_stale():
    early = CUT_OFF - timedelta(seconds=1)

    with pytest.raises(StaleCheckError) as refusal:
        refuse_stale_checks(
            _choices(children_checked_at=early, marker_checked_at=CUT_OFF),
            NO_EVIDENCE,
        )

    assert "children_checked" in str(refusal.value)
    assert early.isoformat() in str(refusal.value)


def test_an_unmerged_marker_checked_before_the_cut_off_is_stale():
    early = CUT_OFF - timedelta(seconds=1)

    with pytest.raises(StaleCheckError) as refusal:
        refuse_stale_checks(
            _choices(children_checked_at=CUT_OFF, marker_checked_at=early),
            NO_EVIDENCE,
        )

    assert repr(UNMERGED_MARKER) in str(refusal.value)
    assert early.isoformat() in str(refusal.value)
