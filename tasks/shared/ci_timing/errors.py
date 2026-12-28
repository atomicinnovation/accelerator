class CiTimingRefusedError(RuntimeError):
    """The CI timing tool cannot read the run; nothing more is written."""


class ApiRequestError(CiTimingRefusedError):
    def __init__(self, endpoint: str, detail: str) -> None:
        self.endpoint = endpoint
        super().__init__(f"gh api {endpoint} failed: {detail}")


class ResourceNotFoundError(ApiRequestError):
    pass


class InvalidRunReferenceError(CiTimingRefusedError):
    pass


class NoSavedCopyError(CiTimingRefusedError):
    pass


class RunNotCompletedError(CiTimingRefusedError):
    pass


class IncompleteRunCopyError(CiTimingRefusedError):
    pass


class UnreadableRunCopyError(CiTimingRefusedError):
    pass


class UnknownApiValueError(CiTimingRefusedError):
    def __init__(self, field: str, value: object) -> None:
        super().__init__(
            f"GitHub gave {field} {value!r}, which the CI timing tool does "
            f"not know; teach the tool the value before reading the run"
        )


class UnreadableCiRecordError(CiTimingRefusedError):
    pass


class UnmappedJobError(CiTimingRefusedError):
    pass


class HolderWindowTruncatedError(CiTimingRefusedError):
    pass


class InvalidStratumError(CiTimingRefusedError):
    pass


class UnknownFigureError(CiTimingRefusedError):
    pass


class AmbiguousFigureError(CiTimingRefusedError):
    pass


class CriticalPathStratumError(CiTimingRefusedError):
    pass


class IncomparableCriticalPathsError(CiTimingRefusedError):
    pass


class RepeatedRunError(CiTimingRefusedError):
    pass


class UnreadableSignaturesError(CiTimingRefusedError):
    pass


class UnreadableReferenceFiguresError(CiTimingRefusedError):
    pass


class MisplacedRepetitionError(CiTimingRefusedError):
    pass


class UnreadableTestReferenceError(CiTimingRefusedError):
    pass


class UnreadableCheckKeyError(CiTimingRefusedError):
    pass


class UnreadableBaselineInventoryError(CiTimingRefusedError):
    pass


class UnreadableRunnerOsError(CiTimingRefusedError):
    pass


class JobTasksNotReportedError(CiTimingRefusedError):
    pass


class JobLanesNotReportedError(CiTimingRefusedError):
    pass


class DuplicateReferenceError(CiTimingRefusedError):
    pass


class ReferencesDoNotSumError(CiTimingRefusedError):
    pass


class MixedRunnerLabelsError(CiTimingRefusedError):
    pass


class NoRepetitionInTheStratumError(CiTimingRefusedError):
    pass


class UnreadableCalibrationFileError(CiTimingRefusedError):
    pass


class UnwritableBaselineInventoryError(CiTimingRefusedError):
    pass


class NoReleasePathError(CiTimingRefusedError):
    pass


class UnreadableReleaseStepAllowancesError(CiTimingRefusedError):
    pass


class NoPrereleaseJobError(CiTimingRefusedError):
    pass


class UnreadableWorkflowFileError(CiTimingRefusedError):
    pass


class InvalidJobIdError(CiTimingRefusedError):
    pass


class UnknownSetAsideJobError(CiTimingRefusedError):
    pass


class RepeatedSetAsideJobError(CiTimingRefusedError):
    pass
