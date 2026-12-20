from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from typing import Protocol

from tasks.shared.clock import Clock

from .branches import ExperimentBranch
from .history import RUN_LISTING_PATIENCE
from .refusals import TransientRefusalError
from .runs import AttemptRun, GateReasons

POLL_INTERVAL = timedelta(seconds=30)


class RunNotFoundError(TransientRefusalError):
    def __init__(
        self, branches: Sequence[ExperimentBranch], resume: str
    ) -> None:
        minutes = int(RUN_LISTING_PATIENCE.total_seconds() // 60)
        super().__init__(
            f"no run appeared within {minutes} minutes of the push for "
            f"{', '.join(branch.name for branch in branches)}; the branches "
            f"stay on origin, and a re-run pushes again what has not landed: "
            f"{resume}"
        )


class RunTracking(Protocol):
    def run_for(self, branch: ExperimentBranch) -> AttemptRun | None: ...
    def gate_reasons(self, gate_job_id: int) -> GateReasons: ...


class RunWaiter:
    def __init__(
        self,
        tracker: RunTracking,
        clock: Clock,
        now: Callable[[], datetime],
    ) -> None:
        self._tracker = tracker
        self._clock = clock
        self._now = now

    def wait_until_listed(
        self,
        branches: Sequence[ExperimentBranch],
        pushed_at: datetime,
        resume: str,
    ) -> dict[ExperimentBranch, AttemptRun]:
        listed: dict[ExperimentBranch, AttemptRun] = {}
        while True:
            for branch in branches:
                if branch not in listed and (
                    run := self._tracker.run_for(branch)
                ):
                    listed[branch] = run
            unlisted = [branch for branch in branches if branch not in listed]
            if not unlisted:
                return listed
            if self._now() - pushed_at >= RUN_LISTING_PATIENCE:
                raise RunNotFoundError(unlisted, resume)
            self._clock.sleep(POLL_INTERVAL.total_seconds())
