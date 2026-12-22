import inspect

import pytest

from tasks.shared.baseline_inventory import errors
from tasks.shared.baseline_inventory.errors import (
    AncestryContradictionError,
    BaselineInventoryRefusedError,
    ForeignWorkflowRunError,
    IncompleteRecordedChoicesError,
    LaneCountMismatchError,
    LaneIdentitiesNotReportedError,
    MisrecordedCutOffError,
    NoBaselineMainRunError,
    NoPullRequestRunError,
    QualifyingRunLeftOutError,
    RemedyKind,
    RunnerLabelsChangedError,
    RunOutsideWindowError,
    StaleBaselineInventoryError,
    StaleCheckError,
    SupersededOpeningMarkerError,
    UnqualifiedRunInSetError,
    UnreadableAncestryError,
    UnreadableJobOsError,
    UnreadableNamedRunError,
    UnreadableRecordedChoicesError,
    UnreadableSavedEvidenceError,
    UnresolvableRunnerLabelsError,
)
from tasks.shared.ci_timing.errors import CiTimingRefusedError

_REFUSALS = [
    cls
    for _, cls in inspect.getmembers(errors, inspect.isclass)
    if issubclass(cls, CiTimingRefusedError)
    and cls is not BaselineInventoryRefusedError
    and cls.__module__ == errors.__name__
]


@pytest.mark.parametrize(
    ("refusal", "remedy"),
    [
        (UnreadableRecordedChoicesError, RemedyKind.CHOICES),
        (IncompleteRecordedChoicesError, RemedyKind.CHOICES),
        (AncestryContradictionError, RemedyKind.CHOICES),
        (UnqualifiedRunInSetError, RemedyKind.CHOICES),
        (NoBaselineMainRunError, RemedyKind.CHOICES),
        (NoPullRequestRunError, RemedyKind.CHOICES),
        (ForeignWorkflowRunError, RemedyKind.CHOICES),
        (RunOutsideWindowError, RemedyKind.CHOICES),
        (MisrecordedCutOffError, RemedyKind.CHOICES),
        (SupersededOpeningMarkerError, RemedyKind.CHOICES),
        (QualifyingRunLeftOutError, RemedyKind.CHOICES),
        (StaleCheckError, RemedyKind.EVIDENCE),
        (UnreadableAncestryError, RemedyKind.EVIDENCE),
        (UnreadableSavedEvidenceError, RemedyKind.EVIDENCE),
        (UnreadableNamedRunError, RemedyKind.EVIDENCE),
        (StaleBaselineInventoryError, RemedyKind.REGENERATE),
        (LaneCountMismatchError, RemedyKind.STOP),
        (LaneIdentitiesNotReportedError, RemedyKind.STOP),
        (UnreadableJobOsError, RemedyKind.STOP),
        (RunnerLabelsChangedError, RemedyKind.STOP),
        (UnresolvableRunnerLabelsError, RemedyKind.STOP),
    ],
    ids=lambda value: getattr(value, "__name__", str(value)),
)
def test_each_refusal_carries_its_remedy_kind(refusal, remedy):
    assert refusal.remedy is remedy


@pytest.mark.parametrize("refusal", _REFUSALS, ids=lambda cls: cls.__name__)
def test_every_refusal_names_its_own_remedy_kind(refusal):
    assert issubclass(refusal, BaselineInventoryRefusedError)
    assert "remedy" in vars(refusal)


def test_a_refusal_without_its_own_remedy_kind_cannot_be_defined():
    with pytest.raises(TypeError, match="remedy"):

        class _KindlessError(BaselineInventoryRefusedError):
            pass


def test_a_refusal_inheriting_a_remedy_kind_cannot_be_defined():
    with pytest.raises(TypeError, match="remedy"):

        class _InheritingError(StaleBaselineInventoryError):
            pass


def test_a_refusals_message_ends_with_its_remedy_kind():
    refusal = StaleBaselineInventoryError("the index is stale; run the task")

    assert str(refusal) == (
        "the index is stale; run the task (remedy: regenerate)"
    )
