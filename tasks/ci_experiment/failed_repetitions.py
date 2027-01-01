import dataclasses
import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from enum import StrEnum, unique
from typing import Self

from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.record import (
    FailingTask,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    NotReported,
    NotReportedReason,
    Reported,
    StepRecord,
)

from .branches import Arm, ExperimentBranch
from .generator import RUN_A_TASK
from .history import (
    ArmHistory,
    RepetitionJob,
    RepetitionStanding,
    ReRun,
    StartAgain,
    still_in_progress,
)
from .measured_lanes import MeasuredLanes
from .recorded_repetitions import RecordedJob
from .refusals import ChangeRequiredError
from .run_plan import RepetitionRange

SET_ASIDES_PER_SLUG = 3


@unique
class RuleOutReason(StrEnum):
    MEASURED_LANE_FAILED = "a measured lane failed"
    MEASURED_LANE_UNPROVEN = (
        "the job's task steps do not show a measured lane run to its end "
        "and passed"
    )
    TIMED_OUT = "the job timed out"
    FAILED_OUTSIDE_THE_TASK_STEP = (
        "the job's record does not show it failed in a task step"
    )
    FAILING_TASKS_UNREADABLE = "its log names no failing task"
    FAILING_TEST_UNREADABLE = "a failing task names no failing test"
    ATTRIBUTION_UNREADABLE = "its record does not attribute the failure"
    RECORD_UNREADABLE = (
        "its run's record cannot be read, or does not hold the failed job "
        "as the run's listing reports it"
    )
    CANDIDATE_CHANGES_UNPROVEN = (
        "the candidate's changed code: no record of the sources each task "
        "declares exists, so the failure cannot be shown to lie outside "
        "the candidate's changes"
    )
    A_RE_RUN_FAILED = "it was its repetition's one re-run"
    RE_RUN_ON_GITHUB = (
        "its run was re-run on GitHub, so its listing and the record read "
        "from it may describe different attempts, and only the harness may "
        "re-run a repetition"
    )
    SET_ASIDES_EXHAUSTED = (
        f"the slug has already set aside {SET_ASIDES_PER_SLUG} "
        "repetitions, a sign of a broader problem"
    )


_RUNS_TESTS = re.compile(rf"{RUN_A_TASK}(?:--\S+ )*test\b")
_DID_NOT_RUN = NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN)


def _runs_a_task(step: StepRecord) -> bool:
    return isinstance(step.command, Reported) and step.command.value.startswith(
        RUN_A_TASK
    )


def _runs_tests(step: StepRecord) -> bool:
    return isinstance(step.command, Reported) and bool(
        _RUNS_TESTS.match(step.command.value)
    )


def task_steps_of(job: JobRecord) -> tuple[StepRecord, ...]:
    running_tasks = tuple(filter(_runs_a_task, job.steps))
    running_tests = tuple(filter(_runs_tests, running_tasks))
    return tuple(
        step
        for step in running_tests or running_tasks[-1:]
        if step.execution_seconds != _DID_NOT_RUN
    )


def _attribution(job: JobRecord) -> FailureAttribution | None:
    if isinstance(job.failure, Reported):
        return job.failure.value
    return None


def _failing_tasks(job: JobRecord) -> tuple[FailingTask, ...]:
    attribution = _attribution(job)
    return () if attribution is None else attribution.failing_tasks


type JobRule = Callable[[RepetitionJob, RecordedJob, MeasuredLanes], bool]


def _record_disagrees_with_the_listing(
    listed: RepetitionJob, recorded: RecordedJob, _: MeasuredLanes
) -> bool:
    return recorded.run_attempt > 1 or recorded.job.conclusion != Reported(
        value=JobConclusion(listed.observed)
    )


def _timed_out(
    listed: RepetitionJob, _recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    return listed.timed_out


def _attribution_unreadable(
    _: RepetitionJob, recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    return _attribution(recorded.job) is None


def _failed_outside_the_task_step(
    _: RepetitionJob, recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    attribution = _attribution(recorded.job)
    if attribution is None:
        return False
    if not isinstance(attribution.step, Reported):
        return True
    named = [
        step
        for step in recorded.job.steps
        if step.name == attribution.step.value
    ]
    return len(named) != 1 or named[0] not in task_steps_of(recorded.job)


def _failing_tasks_unreadable(
    _: RepetitionJob, recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    return _attribution(recorded.job) is not None and not _failing_tasks(
        recorded.job
    )


def _failing_test_unreadable(
    _: RepetitionJob, recorded: RecordedJob, _measured: MeasuredLanes
) -> bool:
    return any(
        not isinstance(failing.test, Reported)
        for failing in _failing_tasks(recorded.job)
    )


def _measured_lane_failed(
    _: RepetitionJob, recorded: RecordedJob, measured: MeasuredLanes
) -> bool:
    return any(
        measured.names(failing.task) for failing in _failing_tasks(recorded.job)
    )


def _passed_lanes_in_the_task_steps(job: JobRecord) -> frozenset[str]:
    task_steps = {step.name for step in task_steps_of(job)}
    if not isinstance(job.tasks, Reported):
        return frozenset()
    return frozenset(
        task.name
        for task in job.tasks.value
        if task.step in task_steps
        and task.outcome is TaskOutcome.SUCCEEDED
        and isinstance(task.finished_in_seconds, Reported)
    )


def _measured_lane_unproven(
    _: RepetitionJob, recorded: RecordedJob, measured: MeasuredLanes
) -> bool:
    failing = {failing.task for failing in _failing_tasks(recorded.job)}
    passed = _passed_lanes_in_the_task_steps(recorded.job)
    return any(lane not in passed for lane in measured if lane not in failing)


_JOB_RULES: tuple[tuple[RuleOutReason, JobRule], ...] = (
    (RuleOutReason.RECORD_UNREADABLE, _record_disagrees_with_the_listing),
    (RuleOutReason.TIMED_OUT, _timed_out),
    (RuleOutReason.ATTRIBUTION_UNREADABLE, _attribution_unreadable),
    (
        RuleOutReason.FAILED_OUTSIDE_THE_TASK_STEP,
        _failed_outside_the_task_step,
    ),
    (RuleOutReason.FAILING_TASKS_UNREADABLE, _failing_tasks_unreadable),
    (RuleOutReason.FAILING_TEST_UNREADABLE, _failing_test_unreadable),
    (RuleOutReason.MEASURED_LANE_FAILED, _measured_lane_failed),
    (RuleOutReason.MEASURED_LANE_UNPROVEN, _measured_lane_unproven),
)


@dataclasses.dataclass(frozen=True)
class FailedJob:
    job_id: int | None
    name: str
    failing_tasks: tuple[FailingTask, ...]
    reasons: tuple[RuleOutReason, ...]

    @classmethod
    def of(
        cls,
        listed: RepetitionJob,
        recorded: RecordedJob | None,
        measured: MeasuredLanes,
    ) -> Self:
        if recorded is None:
            reasons = [RuleOutReason.RECORD_UNREADABLE]
            if listed.timed_out:
                reasons.append(RuleOutReason.TIMED_OUT)
            return cls(None, listed.name, (), tuple(reasons))
        return cls(
            job_id=recorded.job.job_id,
            name=listed.name,
            failing_tasks=_failing_tasks(recorded.job),
            reasons=tuple(
                reason
                for reason, met in _JOB_RULES
                if met(listed, recorded, measured)
            ),
        )


def _named_once(
    reasons: Iterable[RuleOutReason],
) -> tuple[RuleOutReason, ...]:
    return tuple(dict.fromkeys(reasons))


def _reasons_of_the_repetition(
    attempt: ExperimentBranch, re_run_of: ReRun | None
) -> tuple[RuleOutReason, ...]:
    reasons = []
    if attempt.arm is Arm.CANDIDATE:
        reasons.append(RuleOutReason.CANDIDATE_CHANGES_UNPROVEN)
    if re_run_of is not None:
        reasons.append(RuleOutReason.A_RE_RUN_FAILED)
    return tuple(reasons)


@dataclasses.dataclass(frozen=True)
class FailedRepetition:
    attempt: ExperimentBranch
    repetition: int
    run_id: int
    jobs: tuple[FailedJob, ...]
    repetition_job_ids: tuple[int, ...]
    re_run_of: ReRun | None
    records_unreadable_because: str | None = None

    @property
    def arm(self) -> Arm:
        return self.attempt.arm

    @property
    def reasons(self) -> tuple[RuleOutReason, ...]:
        return _named_once(
            (
                *(reason for job in self.jobs for reason in job.reasons),
                *_reasons_of_the_repetition(self.attempt, self.re_run_of),
            )
        )


@dataclasses.dataclass(frozen=True)
class FailureInFlight:
    attempt: ExperimentBranch
    repetition: int
    run_id: int
    jobs: tuple[RepetitionJob, ...]
    re_run_of: ReRun | None

    @property
    def arm(self) -> Arm:
        return self.attempt.arm

    @property
    def reasons(self) -> tuple[RuleOutReason, ...]:
        timed_out = any(job.timed_out for job in self.jobs)
        return (
            *((RuleOutReason.TIMED_OUT,) if timed_out else ()),
            *_reasons_of_the_repetition(self.attempt, self.re_run_of),
        )


type Failure = FailedRepetition | FailureInFlight


@dataclasses.dataclass(frozen=True)
class RunReRunOnGitHub:
    attempt: ExperimentBranch
    run_id: int
    run_attempt: int

    @property
    def arm(self) -> Arm:
        return self.attempt.arm


@dataclasses.dataclass(frozen=True)
class NotYetReRun:
    @property
    def described(self) -> str:
        return "not yet pushed"


@dataclasses.dataclass(frozen=True)
class Pending:
    repetition: int
    run_id: int | None

    @property
    def described(self) -> str:
        return f"rep {self.repetition} pending"


@dataclasses.dataclass(frozen=True)
class Landed:
    repetition: int
    run_id: int | None

    @property
    def described(self) -> str:
        return f"rep {self.repetition} in run {self.run_id}"


@dataclasses.dataclass(frozen=True)
class ReRunFailed:
    repetition: int
    run_id: int | None

    @property
    def described(self) -> str:
        return f"rep {self.repetition} failed in run {self.run_id}"


@dataclasses.dataclass(frozen=True)
class OwedAgain:
    repetition: int
    run_id: int | None
    standing: RepetitionStanding

    @property
    def described(self) -> str:
        run = "" if self.run_id is None else f" in run {self.run_id}"
        return f"owed again (rep {self.repetition} {self.standing}{run})"


type ReRunStanding = NotYetReRun | OwedAgain | ReRunFailed | Pending | Landed


def _failing_test_described(failing: FailingTask) -> str:
    test = failing.test
    return (
        f"{failing.task} ({test.value})"
        if isinstance(test, Reported)
        else (failing.task)
    )


def _failed_job_described(job: FailedJob) -> str:
    tasks = ", ".join(map(_failing_test_described, job.failing_tasks))
    return f"job {job.job_id} ({job.name}): {tasks}"


@dataclasses.dataclass(frozen=True)
class SetAside:
    failed: FailedRepetition
    re_run: ReRunStanding

    @property
    def described(self) -> str:
        failed = self.failed
        jobs = "; ".join(map(_failed_job_described, failed.jobs))
        return (
            f"set aside: {failed.arm} rep {failed.repetition}, run "
            f"{failed.run_id} {jobs}; re-run: {self.re_run.described}"
        )


@dataclasses.dataclass(frozen=True)
class Held:
    failure: FailureInFlight

    @property
    def described(self) -> str:
        failure = self.failure
        return (
            f"held: {failure.arm} rep {failure.repetition} failed in run "
            f"{failure.run_id}, still in progress; judged once the run "
            "completes"
        )


@dataclasses.dataclass(frozen=True)
class RuledOut:
    failed: Failure | RunReRunOnGitHub
    reasons: tuple[RuleOutReason, ...]

    @property
    def described(self) -> str:
        return f"ruled out: {_ruled_out_line(self)}"


@dataclasses.dataclass(frozen=True)
class OutcomeInRun:
    standing: RepetitionStanding
    run_id: int | None


@dataclasses.dataclass(frozen=True)
class RepetitionOutcomes:
    by_repetition: Mapping[tuple[Arm, int], OutcomeInRun]

    @classmethod
    def of(cls, histories: Iterable[ArmHistory]) -> Self:
        return cls(
            {
                (history.arm, outcome.repetition): OutcomeInRun(
                    outcome.standing, attempt.repetitions.run_id
                )
                for history in histories
                for attempt in history.attempts
                for outcome in attempt.repetitions.outcomes
            }
        )

    def at(self, arm: Arm, repetition: int) -> OutcomeInRun | None:
        return self.by_repetition.get((arm, repetition))


class UnmatchedReRunError(ChangeRequiredError):
    def __init__(self, attempt: ExperimentBranch, re_run: ReRun) -> None:
        super().__init__(
            f"the attempt {attempt.name} marks {re_run.as_trailer()!r}, but "
            f"its arm has no failed repetition {re_run.failed_repetition} "
            f"in run {re_run.failed_run_id}, so the repetition it set aside "
            "could be re-run twice"
        )


def _marks(marking: ReRun, failure: Failure) -> bool:
    return (marking.failed_repetition, marking.failed_run_id) == (
        failure.repetition,
        failure.run_id,
    )


def _require_every_marking_matched(
    failures: Sequence[Failure],
    re_runs: Mapping[ExperimentBranch, Sequence[ReRun]],
    re_run_on_github: Sequence[RunReRunOnGitHub],
) -> None:
    ruled_out_runs = {run.run_id for run in re_run_on_github}
    for attempt, markings in re_runs.items():
        for marking in markings:
            if marking.failed_run_id not in ruled_out_runs and not any(
                failure.arm is attempt.arm and _marks(marking, failure)
                for failure in failures
            ):
                raise UnmatchedReRunError(attempt, marking)


def _in_arm_then_repetition_order[F: Failure](
    failures: Iterable[F],
) -> list[F]:
    arms = list(Arm)
    return sorted(
        failures,
        key=lambda failure: (arms.index(failure.arm), failure.repetition),
    )


def _re_run_outcomes(
    failed: FailedRepetition,
    re_runs: Mapping[ExperimentBranch, Sequence[ReRun]],
    outcomes: RepetitionOutcomes,
) -> Iterator[tuple[int, OutcomeInRun]]:
    for attempt, markings in re_runs.items():
        if attempt.arm is not failed.arm:
            continue
        for marking in markings:
            outcome = outcomes.at(failed.arm, marking.repetition)
            if _marks(marking, failed) and outcome is not None:
                yield marking.repetition, outcome


def _standing_of_re_runs(
    failed: FailedRepetition,
    re_runs: Mapping[ExperimentBranch, Sequence[ReRun]],
    outcomes: RepetitionOutcomes,
) -> ReRunStanding:
    standings = list(_re_run_outcomes(failed, re_runs, outcomes))
    for standing, of in (
        (RepetitionStanding.LANDED, Landed),
        (RepetitionStanding.PENDING, Pending),
        (RepetitionStanding.FAILED, ReRunFailed),
    ):
        for repetition, outcome in standings:
            if outcome.standing is standing:
                return of(repetition, outcome.run_id)
    if standings:
        repetition, outcome = standings[-1]
        return OwedAgain(repetition, outcome.run_id, outcome.standing)
    return NotYetReRun()


@dataclasses.dataclass(frozen=True)
class SlugFailures:
    every_set_aside: tuple[SetAside, ...] = ()
    held: tuple[Held, ...] = ()
    ruled_out: tuple[RuledOut, ...] = ()

    @classmethod
    def none(cls) -> Self:
        return cls()

    @classmethod
    def judged(
        cls,
        failed: Iterable[FailedRepetition],
        in_flight: Iterable[FailureInFlight],
        re_runs: Mapping[ExperimentBranch, Sequence[ReRun]],
        outcomes: RepetitionOutcomes,
        re_run_on_github: Sequence[RunReRunOnGitHub] = (),
    ) -> Self:
        completed = _in_arm_then_repetition_order(failed)
        running = _in_arm_then_repetition_order(in_flight)
        _require_every_marking_matched(
            [*completed, *running], re_runs, re_run_on_github
        )
        set_asides: list[SetAside] = []
        ruled_out = [
            RuledOut(run, (RuleOutReason.RE_RUN_ON_GITHUB,))
            for run in re_run_on_github
        ]
        for failure in completed:
            reasons = failure.reasons or _beyond_the_cap(set_asides)
            if reasons:
                ruled_out.append(RuledOut(failure, reasons))
            else:
                standing = _standing_of_re_runs(failure, re_runs, outcomes)
                set_asides.append(SetAside(failure, standing))
        held: list[Held] = []
        for failure in running:
            reasons = (*failure.reasons, *_beyond_the_cap(set_asides))
            if reasons:
                ruled_out.append(RuledOut(failure, reasons))
            else:
                held.append(Held(failure))
        return cls(tuple(set_asides), tuple(held), tuple(ruled_out))

    @property
    def arms_held(self) -> frozenset[Arm]:
        return frozenset(held.failure.arm for held in self.held)

    def set_asides(self, arm: Arm) -> tuple[SetAside, ...]:
        return tuple(
            aside for aside in self.every_set_aside if aside.failed.arm is arm
        )

    def re_runs_for(
        self, arm: Arm, repetitions: RepetitionRange
    ) -> tuple[ReRun, ...]:
        owed = (
            aside.failed
            for aside in self.set_asides(arm)
            if isinstance(aside.re_run, NotYetReRun | OwedAgain)
        )
        return tuple(
            ReRun(repetition, failed.repetition, failed.run_id)
            for failed, repetition in zip(
                owed, repetitions.repetitions, strict=False
            )
        )


def _beyond_the_cap(
    set_asides: Sequence[SetAside],
) -> tuple[RuleOutReason, ...]:
    if len(set_asides) < SET_ASIDES_PER_SLUG:
        return ()
    return (RuleOutReason.SET_ASIDES_EXHAUSTED,)


@dataclasses.dataclass(frozen=True)
class ArmRuns:
    arm: Arm
    counting: tuple[int, ...]
    holding_a_set_aside: Mapping[int, tuple[int, ...]]
    set_aside_job_ids: tuple[int, ...]

    @classmethod
    def of(cls, arm: Arm, history: ArmHistory, failures: SlugFailures) -> Self:
        set_asides = failures.set_asides(arm)
        set_aside_jobs_by_run: dict[int, tuple[int, ...]] = {}
        for aside in set_asides:
            run_id = aside.failed.run_id
            set_aside_jobs_by_run[run_id] = (
                *set_aside_jobs_by_run.get(run_id, ()),
                *aside.failed.repetition_job_ids,
            )
        landed_in_completed_runs = [
            attempt.repetitions.run_id
            for attempt in history.attempts
            if attempt.repetitions.run_id is not None
            and not attempt.repetitions.run_in_flight
            and attempt.repetitions.landed_repetitions
        ]
        return cls(
            arm=arm,
            counting=tuple(
                run
                for run in landed_in_completed_runs
                if run not in set_aside_jobs_by_run
            ),
            holding_a_set_aside={
                run: set_aside_jobs_by_run[run]
                for run in landed_in_completed_runs
                if run in set_aside_jobs_by_run
            },
            set_aside_job_ids=tuple(
                job_id
                for aside in set_asides
                for job_id in aside.failed.repetition_job_ids
            ),
        )

    @property
    def described(self) -> tuple[str, ...]:
        holding = (
            (
                f"{self.arm} runs holding a set-aside job (give each to "
                "measure:compare-ci with --set-aside for each job listed "
                "beside it; see Failed repetitions): "
                + ", ".join(
                    f"{run} (jobs {_ids(jobs)})"
                    for run, jobs in self.holding_a_set_aside.items()
                ),
            )
            if self.holding_a_set_aside
            else ()
        )
        return (
            f"{self.arm} runs that count: {_ids(self.counting)}",
            *holding,
            f"{self.arm} set-aside jobs: {_ids(self.set_aside_job_ids)}",
        )


def _ids(ids: Iterable[int]) -> str:
    return ", ".join(map(str, ids)) or "none"


def _ruled_out_line(ruled_out: RuledOut) -> str:
    failure = ruled_out.failed
    reasons = "; ".join(ruled_out.reasons)
    if isinstance(failure, RunReRunOnGitHub):
        return (
            f"{failure.attempt.name} run {failure.run_id} (attempt "
            f"{failure.run_attempt} on GitHub): {reasons}"
        )
    jobs = ", ".join(job.name for job in failure.jobs)
    line = (
        f"{failure.attempt.name} run {failure.run_id} repetition "
        f"{failure.repetition} ({jobs}): {reasons}"
    )
    if (
        isinstance(failure, FailedRepetition)
        and (unreadable := failure.records_unreadable_because) is not None
    ):
        line += f" ({unreadable})"
    if (re_ran := failure.re_run_of) is not None:
        line += (
            f", re-running repetition {re_ran.failed_repetition} of run "
            f"{re_ran.failed_run_id}"
        )
    if isinstance(failure, FailureInFlight):
        line += still_in_progress(failure.run_id)
    return line


class RepetitionRulesOutTheSlugError(ChangeRequiredError):
    def __init__(
        self, ruled_out: Sequence[RuledOut], start_again: StartAgain
    ) -> None:
        slug = ruled_out[0].failed.attempt.slug
        arms = {each.failed.arm for each in ruled_out}
        lines = "".join(f"\n{_ruled_out_line(each)}" for each in ruled_out)
        super().__init__(
            f"a failed repetition rules {slug} out, so the slug can no "
            f"longer be pushed:{lines}\nfix the cause, then start a new "
            f"slug: {start_again(arms)}"
        )
