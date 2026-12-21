class ExperimentRefusedError(Exception):
    pass


class TransientRefusalError(ExperimentRefusedError):
    pass


class ChangeRequiredError(ExperimentRefusedError):
    pass


class RunPlanUnreadableError(ChangeRequiredError):
    def __init__(self, reason: str) -> None:
        super().__init__(f"the experiment's run plan cannot be read: {reason}")


class GhRequestError(ExperimentRefusedError):
    def __init__(
        self, request: str, reason: str, status: int | None = None
    ) -> None:
        self.request = request
        self.status = status
        super().__init__(f"GitHub did not answer {request}: {reason}")


class GhRequestFailedError(GhRequestError, TransientRefusalError):
    pass


class GhRequestRejectedError(GhRequestError, ChangeRequiredError):
    pass
