from tasks.shared.ci_timing.errors import CiTimingRefusedError


class UnreadableLedgerError(CiTimingRefusedError):
    pass


class UnreadableNamedCommitError(CiTimingRefusedError):
    pass


class UnreadableHistoryError(CiTimingRefusedError):
    pass
