from enum import StrEnum, unique
from typing import ClassVar, override

from tasks.shared.ci_timing.errors import CiTimingRefusedError


@unique
class RemedyKind(StrEnum):
    CHOICES = "choices"
    EVIDENCE = "evidence"
    REGENERATE = "regenerate"
    STOP = "stop"


class BaselineInventoryRefusedError(CiTimingRefusedError):
    remedy: ClassVar[RemedyKind]

    @override
    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if "remedy" not in vars(cls):
            message = f"{cls.__name__} names no remedy of its own"
            raise TypeError(message)

    @override
    def __str__(self) -> str:
        return f"{super().__str__()} (remedy: {self.remedy})"


class UnreadableRecordedChoicesError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class IncompleteRecordedChoicesError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class AncestryContradictionError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnreadableAncestryError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class UnqualifiedRunInSetError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class NoBaselineMainRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class NoPullRequestRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class LaneCountMismatchError(BaselineInventoryRefusedError):
    remedy = RemedyKind.STOP


class LaneIdentitiesNotReportedError(BaselineInventoryRefusedError):
    remedy = RemedyKind.STOP


class StaleBaselineInventoryError(BaselineInventoryRefusedError):
    remedy = RemedyKind.REGENERATE


class UnreadableSavedEvidenceError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class UnreadableNamedRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class UnreadableJobOsError(BaselineInventoryRefusedError):
    remedy = RemedyKind.STOP


class UnrecordableBaselineInventoryError(BaselineInventoryRefusedError):
    remedy = RemedyKind.STOP


class ForeignWorkflowRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class RunOutsideWindowError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class MisrecordedCutOffError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class SupersededOpeningMarkerError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class QualifyingRunLeftOutError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class StaleCheckError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class RunnerLabelsChangedError(BaselineInventoryRefusedError):
    remedy = RemedyKind.STOP


class UnresolvableRunnerLabelsError(BaselineInventoryRefusedError):
    remedy = RemedyKind.STOP


class IncompleteListingError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class UncoveredListingRangeError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class StaleListingError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class UnfetchedListedRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class UnsavedContendingRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class UnfetchedRuntimePinGuardRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class StaleImprovementPullRequestError(BaselineInventoryRefusedError):
    remedy = RemedyKind.EVIDENCE


class MisrecordedListingTimeError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class MisrecordedImprovementMergeError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class SupersededRuntimePinGuardRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnaccountedListedRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class EarlierOpeningRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnattributedPullRequestRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnconfirmedSupersededScheduledRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class ImprovementNamedInPullRequestError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnverifiablePullRequestHeadError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnconfirmedUnverifiableHeadError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnrecordedContendingRunError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnconfirmedWindowRuleError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnrecordedApiReadError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnfoundedCopyManifestReadError(BaselineInventoryRefusedError):
    remedy = RemedyKind.CHOICES


class UnloggedEvidenceError(BaselineInventoryRefusedError):
    remedy = RemedyKind.STOP


class ApiRequestLimitBreachedError(BaselineInventoryRefusedError):
    remedy = RemedyKind.STOP
