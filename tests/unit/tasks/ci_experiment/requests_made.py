from datetime import datetime

from tasks.ci_experiment.api_requests import ApiRequestStore


def record_requests_made(
    store: ApiRequestStore, moment: datetime, count: int
) -> None:
    with store.held():
        store.replace([*store.read(), *[moment] * count])
