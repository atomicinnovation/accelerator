from tasks.shared.ci_timing.errors import CiTimingRefusedError


class UnreadableRecordedChoicesError(CiTimingRefusedError):
    pass


class IncompleteRecordedChoicesError(CiTimingRefusedError):
    pass


class AncestryContradictionError(CiTimingRefusedError):
    pass


class UnreadableAncestryError(CiTimingRefusedError):
    pass


class UnqualifiedRunInSetError(CiTimingRefusedError):
    pass


class NoBaselineMainRunError(CiTimingRefusedError):
    pass


class NoPullRequestRunError(CiTimingRefusedError):
    pass


class LaneCountMismatchError(CiTimingRefusedError):
    pass


class LaneIdentitiesNotReportedError(CiTimingRefusedError):
    pass


class StaleBaselineInventoryError(CiTimingRefusedError):
    pass
