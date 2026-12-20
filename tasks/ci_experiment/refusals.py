class ExperimentRefusedError(Exception):
    pass


class TransientRefusalError(ExperimentRefusedError):
    pass


class ChangeRequiredError(ExperimentRefusedError):
    pass


class RunPlanUnreadableError(ChangeRequiredError):
    def __init__(self, reason: str) -> None:
        super().__init__(f"the experiment's run plan cannot be read: {reason}")
