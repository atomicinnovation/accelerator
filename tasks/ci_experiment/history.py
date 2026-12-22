import dataclasses
from collections.abc import Mapping
from datetime import datetime, timedelta
from enum import StrEnum, unique
from typing import Self

from .branches import Arm, ExperimentBranch
from .design import CachePolicy, ExperimentSettings
from .refusals import ChangeRequiredError
from .run_plan import ExperimentRunPlan, RepetitionRange
from .runs import AttemptRun, AttemptRunState

RUN_LISTING_PATIENCE = timedelta(minutes=5)

_TRAILERS = {
    "Experiment-Base": "base",
    "Experiment-Baseline": "baseline",
    "Experiment-Candidate": "candidate",
}


class RepeatedAttemptError(ChangeRequiredError):
    def __init__(self, branch: ExperimentBranch) -> None:
        super().__init__(f"the attempt {branch.name} was read more than once")


@dataclasses.dataclass(frozen=True)
class ExperimentRecord:
    base: str
    baseline: str
    candidate: str

    def describing(self, title: str) -> str:
        trailers = "".join(
            f"{trailer}: {getattr(self, field)}\n"
            for trailer, field in _TRAILERS.items()
        )
        return f"{title}\n\n{trailers}"

    @classmethod
    def from_description(cls, description: str) -> Self | None:
        values: dict[str, str] = {}
        for line in description.splitlines():
            trailer, _, value = line.partition(": ")
            if trailer in _TRAILERS:
                values[_TRAILERS[trailer]] = value.strip()
        if set(values) != set(_TRAILERS.values()):
            return None
        return cls(**values)


@dataclasses.dataclass(frozen=True)
class PushedAttempt:
    branch: ExperimentBranch
    commit: str
    plan: ExperimentRunPlan
    record: ExperimentRecord
    pushed_at: datetime
    cache_policy: CachePolicy

    @property
    def settings(self) -> ExperimentSettings:
        return ExperimentSettings(
            base=self.record.base,
            candidate=self.record.candidate,
            job_id=self.plan.job_id,
            oses=tuple(self.plan.os_counts),
            timeout_minutes=self.plan.timeout_minutes,
            cache_policy=self.cache_policy,
        )


@dataclasses.dataclass(frozen=True)
class PushedAttempts:
    attempts: tuple[PushedAttempt, ...]

    def __post_init__(self) -> None:
        read: set[ExperimentBranch] = set()
        for attempt in self.attempts:
            if attempt.branch in read:
                raise RepeatedAttemptError(attempt.branch)
            read.add(attempt.branch)


@unique
class AttemptStanding(StrEnum):
    LANDED = "landed"
    LANDING = "landing"
    PENDING = "pending"
    NOT_LANDED = "not landed"

    @property
    def counts(self) -> bool:
        return self is not AttemptStanding.NOT_LANDED


@dataclasses.dataclass(frozen=True)
class ArmAttempt:
    pushed: PushedAttempt
    run: AttemptRun | None
    standing: AttemptStanding


@dataclasses.dataclass(frozen=True)
class ArmHistory:
    arm: Arm
    attempts: tuple[ArmAttempt, ...]

    @classmethod
    def of(
        cls,
        arm: Arm,
        pushed: PushedAttempts,
        runs: Mapping[ExperimentBranch, AttemptRun | None],
        now: datetime,
    ) -> Self:
        return cls(
            arm,
            tuple(
                ArmAttempt(
                    attempt,
                    runs.get(attempt.branch),
                    standing_of(attempt, runs.get(attempt.branch), now),
                )
                for attempt in pushed.attempts
            ),
        )

    @property
    def landed_repetitions(self) -> int:
        return sum(
            len(attempt.pushed.plan.repetitions.repetitions)
            for attempt in self.attempts
            if attempt.standing.counts
        )

    @property
    def settled_repetitions(self) -> int:
        return sum(
            len(attempt.pushed.plan.repetitions.repetitions)
            for attempt in self.attempts
            if attempt.standing is AttemptStanding.LANDED
        )

    @property
    def unsettled(self) -> tuple[ArmAttempt, ...]:
        return tuple(
            attempt
            for attempt in self.attempts
            if attempt.standing
            in {AttemptStanding.LANDING, AttemptStanding.PENDING}
        )

    @property
    def next_attempt(self) -> int:
        return 1 + max(
            (attempt.pushed.branch.attempt for attempt in self.attempts),
            default=0,
        )

    @property
    def next_first_repetition(self) -> int:
        return 1 + max(
            (attempt.pushed.plan.repetitions.last for attempt in self.attempts),
            default=0,
        )

    @property
    def latest_commit(self) -> str | None:
        if not self.attempts:
            return None
        return self.attempts[-1].pushed.commit

    @property
    def pending_plans(self) -> list[ExperimentRunPlan]:
        return [
            attempt.pushed.plan
            for attempt in self.attempts
            if attempt.standing is AttemptStanding.PENDING
        ]

    def repetitions_toward(self, target: int) -> RepetitionRange | None:
        lacking = self.lacking_toward(target)
        if lacking <= 0:
            return None
        first = self.next_first_repetition
        return RepetitionRange(first, first + lacking - 1)

    def lacking_toward(self, target: int) -> int:
        return max(0, target - self.landed_repetitions)

    @property
    def next_repetition(self) -> RepetitionRange:
        first = self.next_first_repetition
        return RepetitionRange(first, first)


def standing_of(
    attempt: PushedAttempt, run: AttemptRun | None, now: datetime
) -> AttemptStanding:
    if run is None:
        if now - attempt.pushed_at < RUN_LISTING_PATIENCE:
            return AttemptStanding.PENDING
        return AttemptStanding.NOT_LANDED
    if run.state is AttemptRunState.IN_FLIGHT:
        return AttemptStanding.LANDING
    if run.state is AttemptRunState.GATE_PASSED:
        return AttemptStanding.LANDED
    return AttemptStanding.NOT_LANDED
