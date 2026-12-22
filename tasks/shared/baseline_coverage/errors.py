from tasks.shared.ci_timing.errors import CiTimingRefusedError


class UnreadableLedgerError(CiTimingRefusedError):
    pass


class UnreadableNamedCommitError(CiTimingRefusedError):
    pass


class UnreadableHistoryError(CiTimingRefusedError):
    pass


class BaselineCommitNotHeldError(CiTimingRefusedError):
    pass


class NoRunsNamedError(CiTimingRefusedError):
    def __init__(self) -> None:
        super().__init__(
            "no run is named; name at least one run with "
            "--run <run-id>[/<attempt>]"
        )
