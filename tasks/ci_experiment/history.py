import dataclasses
import re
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
from .measured_lanes import MeasuredLanes
from .refusals import ChangeRequiredError
from .repetition_job import repetition_job_name
from .run_plan import ExperimentRunPlan, RepetitionRange
from .runs import (
    SUCCESS,
    AttemptRun,
    AttemptRunState,
    JobsNotRead,
    RunJob,
    RunJobs,
)

RUN_LISTING_PATIENCE = timedelta(minutes=5)
TIMED_OUT = "timed_out"
FAILED_CONCLUSIONS = frozenset({"failure", TIMED_OUT})
WHY_A_FAILED_TASK_ENDS_THE_EXPERIMENT: Mapping[Arm, str] = {
    Arm.BASELINE: (
        "the base's task failed, so the experiment has no valid baseline"
    ),
    Arm.CANDIDATE: "a failed candidate task rules the candidate out",
}

type StartAgain = Callable[[Collection[Arm]], str]

MEASURED_LANE_TRAILER = "Experiment-Measured-Lane"
RE_RUN_TRAILER = "Experiment-Re-run"
_RE_RUN = re.compile(
    r"rep (?P<repetition>[0-9]+) re-runs rep (?P<failed>[0-9]+) "
    r"of run (?P<run>[0-9]+)"
)
_TRAILERS = {
    "Experiment-Base": "base",
    "Experiment-Baseline": "baseline",
    "Experiment-Candidate": "candidate",
}


class MismatchedOutcomeError(ValueError):
    def __init__(self, standing: RepetitionStanding) -> None:
        needs = "needs" if standing.reasoned else "has no"
        super().__init__(f"a repetition {standing} {needs} job as its reason")


class RepeatedAttemptError(ChangeRequiredError):
    def __init__(self, branch: ExperimentBranch) -> None:
        super().__init__(f"the attempt {branch.name} was read more than once")


class MeasuredLanesDisagreeError(ChangeRequiredError):
    def __init__(self, attempts: Iterable[PushedAttempt]) -> None:
        recorded = "; ".join(
            f"{attempt.branch.name} measures {attempt.record.measured_lanes}"
            for attempt in attempts
        )
        super().__init__(
            "the slug's attempts record different measured lanes, so which "
            f"failures it may set aside cannot be known: {recorded}"
        )


@dataclasses.dataclass(frozen=True)
class ReRun:
    repetition: int
    failed_repetition: int
    failed_run_id: int

    def as_trailer(self) -> str:
        return (
            f"{RE_RUN_TRAILER}: rep {self.repetition} re-runs rep "
            f"{self.failed_repetition} of run {self.failed_run_id}"
        )

    @classmethod
    def from_trailer(cls, value: str) -> Self | None:
        if (marking := _RE_RUN.fullmatch(value.strip())) is None:
            return None
        return cls(
            int(marking["repetition"]),
            int(marking["failed"]),
            int(marking["run"]),
        )


class ReRunOutsideItsAttemptError(ChangeRequiredError):
    def __init__(self, re_run: ReRun, repetitions: RepetitionRange) -> None:
        super().__init__(
            f"its marking {re_run.as_trailer()!r} names a repetition outside "
            f"its own, repetitions {repetitions.first} to {repetitions.last}"
        )


@dataclasses.dataclass(frozen=True)
class ExperimentRecord:
    base: str
    baseline: str
    candidate: str
    measured_lanes: MeasuredLanes = dataclasses.field(
        default_factory=MeasuredLanes
    )
    re_runs: tuple[ReRun, ...] = ()

    def describing(self, title: str) -> str:
        trailers = "".join(
            f"{trailer}: {getattr(self, field)}\n"
            for trailer, field in _TRAILERS.items()
        )
        lanes = "".join(
            f"{MEASURED_LANE_TRAILER}: {lane}\n" for lane in self.measured_lanes
        )
        re_runs = "".join(f"{re_run.as_trailer()}\n" for re_run in self.re_runs)
        return f"{title}\n\n{trailers}{lanes}{re_runs}"

    @classmethod
    def from_description(cls, description: str) -> Self | None:
        values: dict[str, str] = {}
        lanes: list[str] = []
        re_runs: list[ReRun | None] = []
        for line in description.splitlines():
            trailer, _, value = line.partition(": ")
            if trailer in _TRAILERS:
                values[_TRAILERS[trailer]] = value.strip()
            elif trailer == MEASURED_LANE_TRAILER:
                lanes.append(value.strip())
            elif trailer == RE_RUN_TRAILER:
                re_runs.append(ReRun.from_trailer(value))
        if set(values) != set(_TRAILERS.values()) or None in re_runs:
            return None
        return cls(
            **values,
            measured_lanes=MeasuredLanes.recorded(lanes),
            re_runs=tuple(re_run for re_run in re_runs if re_run is not None),
        )


@dataclasses.dataclass(frozen=True)
class PushedAttempt:
    branch: ExperimentBranch
    commit: str
    plan: ExperimentRunPlan
    record: ExperimentRecord
    pushed_at: datetime
    cache_policy: CachePolicy
    continues_past_a_failed_task: bool

    def __post_init__(self) -> None:
        for re_run in self.record.re_runs:
            if re_run.repetition not in self.plan.repetitions.repetitions:
                raise ReRunOutsideItsAttemptError(re_run, self.plan.repetitions)

    @property
    def settings(self) -> ExperimentSettings:
        return ExperimentSettings(
            base=self.record.base,
            candidate=self.record.candidate,
            job_id=self.plan.job_id,
            oses=tuple(self.plan.os_counts),
            timeout_minutes=self.plan.timeout_minutes,
            cache_policy=self.cache_policy,
            measured_lanes=self.record.measured_lanes,
        )


def settings_recorded_by(
    attempts: Iterable[PushedAttempt],
) -> ExperimentSettings | None:
    read = tuple(attempts)
    if len({attempt.record.measured_lanes for attempt in read}) > 1:
        raise MeasuredLanesDisagreeError(read)
    return read[0].settings if read else None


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

    @property
    def timed_out(self) -> bool:
        return self.observed == TIMED_OUT


@dataclasses.dataclass(frozen=True)
class UnreasonedOutcome:
    repetition: int
    standing: RepetitionStanding

    def __post_init__(self) -> None:
        if self.standing.reasoned:
            raise MismatchedOutcomeError(self.standing)


@dataclasses.dataclass(frozen=True)
class ReasonedOutcome:
    repetition: int
    standing: RepetitionStanding
    jobs: tuple[RepetitionJob, ...]

    def __post_init__(self) -> None:
        if not self.standing.reasoned or not self.jobs:
            raise MismatchedOutcomeError(self.standing)

    @property
    def first_job(self) -> RepetitionJob:
        return self.jobs[0]

    @property
    def described(self) -> str:
        observed = (
            ""
            if self.first_job.observed == self.standing
            else f" [{self.first_job.observed}]"
        )
        return (
            f"rep {self.repetition} {self.standing}{observed} "
            f"({self.first_job.name})"
        )


type RepetitionOutcome = UnreasonedOutcome | ReasonedOutcome


@dataclasses.dataclass(frozen=True)
class RepetitionJobs:
    repetition: int
    expected: tuple[tuple[str, RunJob | None], ...]
    run_in_flight: bool

    @classmethod
    def of(
        cls,
        branch: ExperimentBranch,
        plan: ExperimentRunPlan,
        repetition: int,
        run: AttemptRun,
        jobs: RunJobs,
    ) -> Self:
        names = (
            repetition_job_name(branch, os, repetition) for os in plan.os_counts
        )
        return cls(
            repetition,
            tuple((name, jobs.named(name)) for name in names),
            run.state is AttemptRunState.IN_FLIGHT,
        )

    @property
    def failed_jobs(self) -> tuple[RepetitionJob, ...]:
        return tuple(
            RepetitionJob(name, str(job.conclusion))
            for name, job in self.expected
            if job is not None and job.conclusion in FAILED_CONCLUSIONS
        )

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

    def outcome(self) -> RepetitionOutcome:
        if (failed := self.failed_outcome) is not None:
            return failed
        if self.pending:
            return UnreasonedOutcome(
                self.repetition, RepetitionStanding.PENDING
            )
        unsuccessful = self.first_unsuccessful
        if unsuccessful is None:
            return UnreasonedOutcome(self.repetition, RepetitionStanding.LANDED)
        return self._unsuccessful_outcome(*unsuccessful)

    def outcome_of_an_attempt_not_landed(self) -> RepetitionOutcome:
        if (failed := self.failed_outcome) is not None:
            return failed
        return UnreasonedOutcome(
            self.repetition, RepetitionStanding.ATTEMPT_NOT_LANDED
        )

    @property
    def failed_outcome(self) -> ReasonedOutcome | None:
        if not (failed := self.failed_jobs):
            return None
        return ReasonedOutcome(
            self.repetition, RepetitionStanding.FAILED, failed
        )

    def _unsuccessful_outcome(
        self, name: str, job: RunJob | None
    ) -> ReasonedOutcome:
        if job is None:
            return self._reasoned(RepetitionStanding.MISSING, name)
        if job.status != COMPLETED:
            return self._reasoned(
                RepetitionStanding.CANCELLED, name, job.status
            )
        observed = str(job.conclusion)
        if observed == RepetitionStanding.SKIPPED:
            return self._reasoned(RepetitionStanding.SKIPPED, name)
        return self._reasoned(RepetitionStanding.CANCELLED, name, observed)

    def _reasoned(
        self,
        standing: RepetitionStanding,
        name: str,
        observed: str | None = None,
    ) -> ReasonedOutcome:
        job = RepetitionJob(name, standing if observed is None else observed)
        return ReasonedOutcome(self.repetition, standing, (job,))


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
        outcomes = tuple(map(judge, plan.repetitions.repetitions))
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
                UnreasonedOutcome(repetition, standing)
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
    def landed_repetitions(self) -> tuple[int, ...]:
        return tuple(
            outcome.repetition
            for outcome in self._standing(RepetitionStanding.LANDED)
        )

    @property
    def not_landed_with_reasons(self) -> tuple[ReasonedOutcome, ...]:
        return tuple(
            outcome
            for outcome in self.outcomes
            if isinstance(outcome, ReasonedOutcome)
        )

    @property
    def not_landed_clause(self) -> str:
        if not self.not_landed_with_reasons:
            return ""
        return "; not landed: " + ", ".join(
            outcome.described for outcome in self.not_landed_with_reasons
        )

    @property
    def cancelled(self) -> tuple[ReasonedOutcome, ...]:
        return self._with_reason(RepetitionStanding.CANCELLED)

    @property
    def lost_to_cancellation(self) -> bool:
        return (
            not self.run_in_flight
            and self.tally.toward_the_target == 0
            and bool(self.cancelled)
        )

    @property
    def failed(self) -> tuple[ReasonedOutcome, ...]:
        return self._with_reason(RepetitionStanding.FAILED)

    def _with_reason(
        self, standing: RepetitionStanding
    ) -> tuple[ReasonedOutcome, ...]:
        return tuple(
            outcome
            for outcome in self.not_landed_with_reasons
            if outcome.standing is standing
        )

    def _standing(
        self, standing: RepetitionStanding
    ) -> tuple[RepetitionOutcome, ...]:
        return tuple(
            outcome for outcome in self.outcomes if outcome.standing is standing
        )


def _judge_of(
    branch: ExperimentBranch, plan: ExperimentRunPlan, run: AttemptRun
) -> Callable[[int], RepetitionOutcome]:
    match run.jobs:
        case JobsNotRead.RUN_SUCCEEDED:
            return lambda repetition: UnreasonedOutcome(
                repetition, RepetitionStanding.LANDED
            )
        case JobsNotRead.RUN_FAILED_TO_START:
            return lambda repetition: UnreasonedOutcome(
                repetition, RepetitionStanding.ATTEMPT_NOT_LANDED
            )
        case RunJobs() as jobs if (
            run_standing(run) is AttemptStanding.NOT_LANDED
        ):
            return lambda repetition: RepetitionJobs.of(
                branch, plan, repetition, run, jobs
            ).outcome_of_an_attempt_not_landed()
        case RunJobs() as jobs:
            return lambda repetition: RepetitionJobs.of(
                branch, plan, repetition, run, jobs
            ).outcome()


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


def _failure_line(attempt: AttemptRepetitions, outcome: ReasonedOutcome) -> str:
    line = (
        f"{attempt.branch.name} run {attempt.run_id} repetition "
        f"{outcome.repetition}: {outcome.first_job.name}"
    )
    if attempt.run_in_flight:
        line += still_in_progress(attempt.run_id)
    return line


def still_in_progress(run_id: int | None) -> str:
    return f" (the run is still in progress; gh run cancel {run_id} stops it)"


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

    def repetitions_of(self, count: int) -> RepetitionRange:
        first = self.next_first_repetition
        return RepetitionRange(first, first + count - 1)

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
