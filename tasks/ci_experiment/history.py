import dataclasses
from collections.abc import (
    Callable,
    Collection,
    Iterable,
    Mapping,
    Sequence,
)
from datetime import datetime, timedelta
from enum import StrEnum, unique
from typing import Self

from .actions_state import COMPLETED
from .branches import Arm, ExperimentBranch
from .design import CachePolicy, ExperimentSettings
from .refusals import ChangeRequiredError
from .repetition_job import repetition_job_name
from .run_plan import ExperimentRunPlan, RepetitionRange
from .runs import SUCCESS, AttemptRun, AttemptRunState, RunJob

RUN_LISTING_PATIENCE = timedelta(minutes=5)
FAILED_CONCLUSIONS = frozenset({"failure", "timed_out"})
SKIPPED = "skipped"
MISSING = "missing"
WHY_A_FAILED_TASK_ENDS_THE_EXPERIMENT: Mapping[Arm, str] = {
    Arm.BASELINE: (
        "the base's task failed, so the experiment has no valid baseline"
    ),
    Arm.CANDIDATE: "a failed candidate task rules the candidate out",
}

type StartAgain = Callable[[Collection[Arm]], str]

_TRAILERS = {
    "Experiment-Base": "base",
    "Experiment-Baseline": "baseline",
    "Experiment-Candidate": "candidate",
}


class InFlightJobsNotReadError(RuntimeError):
    def __init__(self, branch: ExperimentBranch, run: AttemptRun) -> None:
        super().__init__(
            f"run {run.id} of {branch.name} is in flight but its jobs were "
            "not read, so its repetitions cannot be judged"
        )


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


@unique
class RepetitionStanding(StrEnum):
    LANDED = "landed"
    PENDING = "pending"
    CANCELLED = "cancelled"
    FAILED = "failed"
    SKIPPED = "skipped"
    MISSING = "missing"
    ATTEMPT_NOT_LANDED = "attempt not landed"

    @property
    def reasoned(self) -> bool:
        return self in {
            RepetitionStanding.CANCELLED,
            RepetitionStanding.FAILED,
            RepetitionStanding.SKIPPED,
            RepetitionStanding.MISSING,
        }


@dataclasses.dataclass(frozen=True)
class RepetitionTally:
    landed: int = 0
    pending: int = 0

    @property
    def toward_the_target(self) -> int:
        return self.landed + self.pending

    @property
    def pending_clause(self) -> str:
        return f" and {self.pending} pending" if self.pending else ""

    @property
    def described(self) -> str:
        return f"{self.landed} landed{self.pending_clause}"

    def __add__(self, other: Self) -> Self:
        return dataclasses.replace(
            self,
            landed=self.landed + other.landed,
            pending=self.pending + other.pending,
        )


@dataclasses.dataclass(frozen=True)
class RepetitionJob:
    name: str
    observed: str


@dataclasses.dataclass(frozen=True)
class RepetitionOutcome:
    repetition: int
    standing: RepetitionStanding
    job: RepetitionJob | None

    @classmethod
    def reasoned(
        cls, repetition: int, standing: RepetitionStanding, job: RepetitionJob
    ) -> Self:
        return cls(repetition, standing, job)

    @classmethod
    def unreasoned(cls, repetition: int, standing: RepetitionStanding) -> Self:
        return cls(repetition, standing, None)

    @property
    def described(self) -> str:
        if self.job is None:
            return f"rep {self.repetition} {self.standing}"
        observed = (
            ""
            if self.job.observed == self.standing
            else f" [{self.job.observed}]"
        )
        return (
            f"rep {self.repetition} {self.standing}{observed} ({self.job.name})"
        )


type RepetitionVerdict = tuple[RepetitionStanding, RepetitionJob | None]


@dataclasses.dataclass(frozen=True)
class RepetitionJobs:
    expected: tuple[tuple[str, RunJob | None], ...]
    run_in_flight: bool

    @classmethod
    def of(
        cls,
        branch: ExperimentBranch,
        plan: ExperimentRunPlan,
        repetition: int,
        run: AttemptRun,
    ) -> Self:
        names = (
            repetition_job_name(branch, os, repetition) for os in plan.os_counts
        )
        listed = run.jobs
        return cls(
            tuple(
                (name, None if listed is None else listed.named(name))
                for name in names
            ),
            run.state is AttemptRunState.IN_FLIGHT,
        )

    @property
    def failed_job(self) -> RepetitionJob | None:
        for name, job in self.expected:
            if job is not None and job.conclusion in FAILED_CONCLUSIONS:
                return RepetitionJob(name, str(job.conclusion))
        return None

    @property
    def pending(self) -> bool:
        return self.run_in_flight and any(
            job is None or job.status != COMPLETED for _, job in self.expected
        )

    @property
    def first_unsuccessful(self) -> tuple[str, RunJob | None] | None:
        return next(
            (
                (name, job)
                for name, job in self.expected
                if job is None or job.conclusion != SUCCESS
            ),
            None,
        )

    def verdict(self) -> RepetitionVerdict:
        if (failed := self.failed_job) is not None:
            return RepetitionStanding.FAILED, failed
        if self.pending:
            return RepetitionStanding.PENDING, None
        unsuccessful = self.first_unsuccessful
        if unsuccessful is None:
            return RepetitionStanding.LANDED, None
        return _unsuccessful_verdict(*unsuccessful)


def _unsuccessful_verdict(name: str, job: RunJob | None) -> RepetitionVerdict:
    if job is None:
        return RepetitionStanding.MISSING, RepetitionJob(name, MISSING)
    if job.status != COMPLETED:
        return RepetitionStanding.CANCELLED, RepetitionJob(name, job.status)
    observed = str(job.conclusion)
    if observed == SKIPPED:
        return RepetitionStanding.SKIPPED, RepetitionJob(name, observed)
    return RepetitionStanding.CANCELLED, RepetitionJob(name, observed)


@dataclasses.dataclass(frozen=True)
class AttemptRepetitions:
    branch: ExperimentBranch
    run_id: int | None
    run_in_flight: bool
    outcomes: tuple[RepetitionOutcome, ...]

    @classmethod
    def judged(
        cls, branch: ExperimentBranch, plan: ExperimentRunPlan, run: AttemptRun
    ) -> Self:
        judge = _judge_of(branch, plan, run)
        outcomes = tuple(
            _outcome(repetition, judge(repetition))
            for repetition in plan.repetitions.repetitions
        )
        in_flight = run.state is AttemptRunState.IN_FLIGHT
        return cls(branch, run.id, in_flight, outcomes)

    @classmethod
    def awaiting_listing(
        cls, branch: ExperimentBranch, plan: ExperimentRunPlan
    ) -> Self:
        return cls._unlisted(branch, plan, RepetitionStanding.PENDING)

    @classmethod
    def never_listed(
        cls, branch: ExperimentBranch, plan: ExperimentRunPlan
    ) -> Self:
        return cls._unlisted(
            branch, plan, RepetitionStanding.ATTEMPT_NOT_LANDED
        )

    @classmethod
    def _unlisted(
        cls,
        branch: ExperimentBranch,
        plan: ExperimentRunPlan,
        standing: RepetitionStanding,
    ) -> Self:
        return cls(
            branch=branch,
            run_id=None,
            run_in_flight=False,
            outcomes=tuple(
                RepetitionOutcome.unreasoned(repetition, standing)
                for repetition in plan.repetitions.repetitions
            ),
        )

    @property
    def tally(self) -> RepetitionTally:
        return RepetitionTally(
            landed=len(self._standing(RepetitionStanding.LANDED)),
            pending=len(self._standing(RepetitionStanding.PENDING)),
        )

    @property
    def not_landed(self) -> tuple[RepetitionOutcome, ...]:
        return tuple(
            outcome for outcome in self.outcomes if outcome.standing.reasoned
        )

    @property
    def not_landed_described(self) -> str | None:
        if not self.not_landed:
            return None
        return "not landed: " + ", ".join(
            outcome.described for outcome in self.not_landed
        )

    @property
    def cancelled(self) -> tuple[RepetitionOutcome, ...]:
        return self._standing(RepetitionStanding.CANCELLED)

    @property
    def lost_to_cancellation(self) -> bool:
        return (
            not self.run_in_flight
            and self.tally.toward_the_target == 0
            and bool(self.cancelled)
        )

    @property
    def failed(self) -> tuple[RepetitionOutcome, ...]:
        return self._standing(RepetitionStanding.FAILED)

    def _standing(
        self, standing: RepetitionStanding
    ) -> tuple[RepetitionOutcome, ...]:
        return tuple(
            outcome for outcome in self.outcomes if outcome.standing is standing
        )


def _judge_of(
    branch: ExperimentBranch, plan: ExperimentRunPlan, run: AttemptRun
) -> Callable[[int], RepetitionVerdict]:
    standing = run_standing(run)
    if standing is AttemptStanding.NOT_LANDED:
        return lambda repetition: _failed_or_not_landed(
            RepetitionJobs.of(branch, plan, repetition, run)
        )
    if run.jobs is None:
        if standing is AttemptStanding.LANDING:
            raise InFlightJobsNotReadError(branch, run)
        return lambda _: (RepetitionStanding.LANDED, None)
    return lambda repetition: RepetitionJobs.of(
        branch, plan, repetition, run
    ).verdict()


def _failed_or_not_landed(jobs: RepetitionJobs) -> RepetitionVerdict:
    if (failed := jobs.failed_job) is not None:
        return RepetitionStanding.FAILED, failed
    return RepetitionStanding.ATTEMPT_NOT_LANDED, None


def _outcome(repetition: int, verdict: RepetitionVerdict) -> RepetitionOutcome:
    standing, job = verdict
    if job is None:
        return RepetitionOutcome.unreasoned(repetition, standing)
    return RepetitionOutcome.reasoned(repetition, standing, job)


class FailedRepetitionError(ChangeRequiredError):
    def __init__(
        self, attempts: Sequence[AttemptRepetitions], start_again: StartAgain
    ) -> None:
        slug = attempts[0].branch.slug
        failed_arms = {attempt.branch.arm for attempt in attempts}
        reasons = "; ".join(
            WHY_A_FAILED_TASK_ENDS_THE_EXPERIMENT[arm]
            for arm in Arm
            if arm in failed_arms
        )
        failures = "".join(
            f"\n{_failure_line(attempt, outcome)}"
            for attempt in attempts
            for outcome in attempt.failed
        )
        super().__init__(
            f"a repetition of {slug} failed: {reasons}. The slug can no "
            "longer be pushed, because the failed job stays in its history "
            f"and every later push of it refuses:{failures}\n"
            "fix the task, then start a new slug: "
            f"{start_again(failed_arms)}"
        )


def _failure_line(
    attempt: AttemptRepetitions, outcome: RepetitionOutcome
) -> str:
    job = "" if outcome.job is None else outcome.job.name
    line = (
        f"{attempt.branch.name} run {attempt.run_id} repetition "
        f"{outcome.repetition}: {job}"
    )
    if attempt.run_in_flight:
        line += (
            f" (the run is still in progress; gh run cancel "
            f"{attempt.run_id} stops it)"
        )
    return line


def require_no_failed_repetition(
    attempts: Iterable[AttemptRepetitions], start_again: StartAgain
) -> None:
    failed = [attempt for attempt in attempts if attempt.failed]
    if failed:
        raise FailedRepetitionError(failed, start_again)


@dataclasses.dataclass(frozen=True)
class ArmAttempt:
    pushed: PushedAttempt
    run: AttemptRun | None
    standing: AttemptStanding
    repetitions: AttemptRepetitions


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
                _arm_attempt(attempt, runs.get(attempt.branch), now)
                for attempt in pushed.attempts
            ),
        )

    @property
    def failed_attempts(self) -> tuple[AttemptRepetitions, ...]:
        return tuple(
            attempt.repetitions
            for attempt in self.attempts
            if attempt.repetitions.failed
        )

    @property
    def tally(self) -> RepetitionTally:
        return sum(
            (attempt.repetitions.tally for attempt in self.attempts),
            RepetitionTally(),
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
        return max(0, target - self.tally.toward_the_target)

    @property
    def next_repetition(self) -> RepetitionRange:
        first = self.next_first_repetition
        return RepetitionRange(first, first)


def _arm_attempt(
    attempt: PushedAttempt, run: AttemptRun | None, now: datetime
) -> ArmAttempt:
    standing = standing_of(attempt, run, now)
    return ArmAttempt(
        attempt, run, standing, _repetitions_of(attempt, run, standing)
    )


def _repetitions_of(
    attempt: PushedAttempt, run: AttemptRun | None, standing: AttemptStanding
) -> AttemptRepetitions:
    if run is not None:
        return AttemptRepetitions.judged(attempt.branch, attempt.plan, run)
    if standing is AttemptStanding.PENDING:
        return AttemptRepetitions.awaiting_listing(attempt.branch, attempt.plan)
    return AttemptRepetitions.never_listed(attempt.branch, attempt.plan)


def standing_of(
    attempt: PushedAttempt, run: AttemptRun | None, now: datetime
) -> AttemptStanding:
    if run is None:
        if now - attempt.pushed_at < RUN_LISTING_PATIENCE:
            return AttemptStanding.PENDING
        return AttemptStanding.NOT_LANDED
    return run_standing(run)


def run_standing(run: AttemptRun) -> AttemptStanding:
    if run.state is AttemptRunState.IN_FLIGHT:
        return AttemptStanding.LANDING
    if run.state is AttemptRunState.GATE_PASSED:
        return AttemptStanding.LANDED
    return AttemptStanding.NOT_LANDED
