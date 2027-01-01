"""Judging a slug's failed repetitions.

The saved copies ``copies/experiment-failed-repetition`` (run 52134378830,
job 161208653022, failing in ``test:integration:design-automation``) and
``copies/experiment-failed-repetition-entrypoint`` (run 52111435318, job
161135326512, failing in ``test:integration:entrypoint``) are the two real
macOS repetitions whose flakes outside the measured lane ruled their slugs
out. Each keeps only its failed job, and of its log every line outside lane
output, the lines of the failing lane and of
``test:integration:release-guard``, and every task's start, finish and
failure lines.
"""

from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.failed_repetitions import (
    SET_ASIDES_PER_SLUG,
    ArmRuns,
    FailedJob,
    FailedRepetition,
    FailureInFlight,
    Held,
    Landed,
    NotYetReRun,
    OutcomeInRun,
    OwedAgain,
    Pending,
    RepetitionOutcomes,
    RepetitionRulesOutTheSlugError,
    ReRunFailed,
    RuledOut,
    RuleOutReason,
    SetAside,
    SlugFailures,
    UnmatchedReRunError,
    task_steps_of,
)
from tasks.ci_experiment.history import (
    ArmHistory,
    ExperimentRecord,
    PushedAttempt,
    PushedAttempts,
    RepetitionJob,
    RepetitionStanding,
    ReRun,
)
from tasks.ci_experiment.measured_lanes import MeasuredLanes
from tasks.ci_experiment.recorded_repetitions import RecordedJob
from tasks.ci_experiment.repetition_job import repetition_job_name
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange
from tasks.ci_experiment.runs import (
    AttemptRun,
    AttemptRunState,
    RunJob,
    RunJobs,
)
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.failures import attribute_failure
from tasks.shared.ci_timing.reading import read_run
from tasks.shared.ci_timing.record import (
    FailingTask,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    NotReported,
    NotReportedReason,
    Reported,
    StepRecord,
    TaskRecord,
    Unmatched,
)
from tasks.shared.ci_timing.task_records import task_records
from tests.unit.tasks.shared.ci_timing.doubles import (
    RUN_PAST_A_FAILURE_STEP,
    SIGNATURES,
    job_record,
    lines_run_past_a_failure,
    saved_fixture_copy,
    task_record,
)

RELEASE_GUARD = "test:integration:release-guard"
DESIGN_AUTOMATION = "test:integration:design-automation"
ENTRYPOINT = "test:integration:entrypoint"
REFUSED_CLICK = "a click that navigates to an internal host is refused"
SLOW_DOWNLOADER = (
    "tests/integration/entrypoint/test_accelerator_entrypoint.py"
    "::test_concurrent_cold_cache_slow_downloader_all_succeed"
)
MEASURED = MeasuredLanes.of([RELEASE_GUARD])
JOB_NAME = "s / baseline / macos-latest / rep 3"
JOB_ID = 161
TASK_STEP = "Run integration tests"
NOT_IN_THE_WORKFLOW = NotReported(reason=NotReportedReason.GITHUB_SUPPLIED_STEP)


def _step(name: str, command: str | None) -> StepRecord:
    return StepRecord(
        name=name,
        command=NOT_IN_THE_WORKFLOW
        if command is None
        else Reported(value=command),
        execution_seconds=Reported(value=1.0),
    )


STEPS = (
    _step("Set up job", None),
    _step("Report CPU counts", "mise run host:cpu-counts"),
    _step("Probe runner speed", "mise run host:runner-speed"),
    _step("Install nightly", "mise run deps:install:nightly"),
    _step(TASK_STEP, "mise run test:integration"),
    _step("Raise the job's annotations", "cat annotations"),
    _step("Complete job", None),
)


def _failing(task: str, test: str | None = REFUSED_CLICK) -> FailingTask:
    return FailingTask(
        task=task, test=None if test is None else Reported(value=test)
    )


def _attribution(
    *failing: FailingTask, step: str | None = TASK_STEP
) -> Reported[FailureAttribution]:
    first = failing[0] if failing else None
    return Reported(
        value=FailureAttribution(
            step=NotReported(reason=NotReportedReason.NO_FAILING_STEP)
            if step is None
            else Reported(value=step),
            task=None if first is None else first.task,
            test=None if first is None else first.test,
            failing_tasks=failing,
            cause=Unmatched(error_lines=(), lines_before=()),
        )
    )


def _lane(
    name: str = RELEASE_GUARD,
    *,
    step: str = TASK_STEP,
    seconds: float | None = 300.0,
    outcome: TaskOutcome = TaskOutcome.SUCCEEDED,
) -> TaskRecord:
    return task_record(name, step=step, seconds=seconds, outcome=outcome)


def _job(
    *,
    conclusion: JobConclusion = JobConclusion.FAILURE,
    steps: Sequence[StepRecord] = STEPS,
    tasks: Sequence[TaskRecord] = (
        _lane(),
        _lane(DESIGN_AUTOMATION, outcome=TaskOutcome.FAILED),
    ),
    failure: Reported[FailureAttribution] | NotReported | None = None,
) -> JobRecord:
    return job_record(
        JOB_NAME,
        job_id=JOB_ID,
        conclusion=conclusion,
        steps=steps,
        tasks=tasks,
        failure=_attribution(_failing(DESIGN_AUTOMATION))
        if failure is None
        else failure,
    )


def _listed(observed: str = "failure") -> RepetitionJob:
    return RepetitionJob(JOB_NAME, observed)


def _judged(
    record: JobRecord | None,
    *,
    listed: RepetitionJob | None = None,
    run_attempt: int = 1,
    measured: MeasuredLanes = MEASURED,
) -> FailedJob:
    return FailedJob.of(
        listed or _listed(),
        None if record is None else RecordedJob(record, run_attempt),
        measured,
    )


def test_a_failure_outside_every_measured_lane_meets_no_reason():
    judged = _judged(_job())

    assert judged == FailedJob(
        job_id=JOB_ID,
        name=JOB_NAME,
        failing_tasks=(_failing(DESIGN_AUTOMATION),),
        reasons=(),
    )


def test_a_failing_measured_lane_rules_the_slug_out():
    record = _job(
        tasks=(_lane(outcome=TaskOutcome.FAILED),),
        failure=_attribution(_failing(RELEASE_GUARD)),
    )

    assert _judged(record).reasons == (RuleOutReason.MEASURED_LANE_FAILED,)


@pytest.mark.parametrize(
    "tasks",
    [
        (_lane(seconds=None),),
        (_lane(seconds=None, outcome=TaskOutcome.FAILED),),
        (_lane(outcome=TaskOutcome.NOT_RUN),),
        (_lane(step="Install nightly"),),
        (),
    ],
    ids=[
        "cut short with no Finished in",
        "libtest-family lane cut short after its first binary",
        "did not succeed",
        "succeeded only outside the task step",
        "never ran",
    ],
)
def test_a_measured_lane_not_shown_to_pass_rules_the_slug_out(tasks):
    record = _job(
        tasks=(*tasks, _lane(DESIGN_AUTOMATION, outcome=TaskOutcome.FAILED))
    )

    assert _judged(record).reasons == (RuleOutReason.MEASURED_LANE_UNPROVEN,)


TWO_LANES = MeasuredLanes.of([RELEASE_GUARD, ENTRYPOINT])


@pytest.mark.parametrize(
    "lanes",
    [
        (_lane(RELEASE_GUARD), _lane(ENTRYPOINT, seconds=None)),
        (_lane(RELEASE_GUARD),),
        (_lane(ENTRYPOINT), _lane(RELEASE_GUARD, seconds=None)),
        (_lane(ENTRYPOINT),),
    ],
    ids=[
        "entrypoint cut short",
        "entrypoint never ran",
        "release-guard cut short",
        "release-guard never ran",
    ],
)
def test_each_measured_lane_must_be_shown_to_pass(lanes):
    record = _job(
        tasks=(*lanes, _lane(DESIGN_AUTOMATION, outcome=TaskOutcome.FAILED))
    )

    assert _judged(record, measured=TWO_LANES).reasons == (
        RuleOutReason.MEASURED_LANE_UNPROVEN,
    )


def test_every_measured_lane_shown_to_pass_meets_no_reason():
    record = _job(
        tasks=(
            _lane(RELEASE_GUARD),
            _lane(ENTRYPOINT),
            _lane(DESIGN_AUTOMATION, outcome=TaskOutcome.FAILED),
        )
    )

    assert _judged(record, measured=TWO_LANES).reasons == ()


@pytest.mark.parametrize("failing", [ENTRYPOINT, RELEASE_GUARD])
def test_either_measured_lane_failing_is_named_as_failed_alone(failing):
    passing = ({ENTRYPOINT, RELEASE_GUARD} - {failing}).pop()
    record = _job(
        tasks=(
            _lane(passing),
            _lane(failing, seconds=None, outcome=TaskOutcome.FAILED),
        ),
        failure=_attribution(_failing(failing)),
    )

    assert _judged(record, measured=TWO_LANES).reasons == (
        RuleOutReason.MEASURED_LANE_FAILED,
    )


def test_a_job_whose_tasks_were_not_read_does_not_show_a_measured_lane_pass():
    record = _job().model_copy(
        update={"tasks": NotReported(reason=NotReportedReason.NO_JOB_LOG)}
    )

    assert _judged(record).reasons == (RuleOutReason.MEASURED_LANE_UNPROVEN,)


def test_a_run_re_run_on_github_rules_the_slug_out():
    assert _judged(_job(), run_attempt=2).reasons == (
        RuleOutReason.RECORD_UNREADABLE,
    )


def test_a_timed_out_job_rules_the_slug_out():
    record = _job(conclusion=JobConclusion.TIMED_OUT)

    judged = _judged(record, listed=_listed("timed_out"))

    assert judged.reasons == (RuleOutReason.TIMED_OUT,)


def test_a_timed_out_job_missing_from_its_record_still_names_the_timeout():
    judged = _judged(None, listed=_listed("timed_out"))

    assert judged.reasons == (
        RuleOutReason.RECORD_UNREADABLE,
        RuleOutReason.TIMED_OUT,
    )


@pytest.mark.parametrize(
    "step", ["Probe runner speed", "Install nightly"], ids=["probe", "set-up"]
)
def test_a_failure_in_a_step_before_the_task_step_rules_the_slug_out(step):
    record = _job(failure=_attribution(_failing(DESIGN_AUTOMATION), step=step))

    assert _judged(record).reasons == (
        RuleOutReason.FAILED_OUTSIDE_THE_TASK_STEP,
    )


@pytest.mark.parametrize(
    ("steps", "failed_in"),
    [
        (STEPS, None),
        (
            (
                *(step for step in STEPS if step.name != TASK_STEP),
                _step(TASK_STEP, None),
            ),
            TASK_STEP,
        ),
        ((*STEPS, _step(TASK_STEP, "mise run test:integration")), TASK_STEP),
    ],
    ids=[
        "an unnamed failing step",
        "no reported mise run command",
        "a step name held by two steps",
    ],
)
def test_a_record_that_cannot_place_the_failure_in_the_task_step_rules_out(
    steps, failed_in
):
    record = _job(
        steps=steps,
        failure=_attribution(_failing(DESIGN_AUTOMATION), step=failed_in),
    )

    assert RuleOutReason.FAILED_OUTSIDE_THE_TASK_STEP in _judged(record).reasons


def test_the_task_step_is_the_last_step_running_mise():
    assert task_steps_of(_job()) == (
        _step(TASK_STEP, "mise run test:integration"),
    )


SKIPPED = NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN)
ON_LINUX = _step(TASK_STEP, "mise run --continue-on-error test:integration")
BEFORE_THE_BROWSER = _step(
    "Run the integration tests without a browser",
    "mise run --continue-on-error test:integration-without-browser",
)
IN_THE_BROWSER = _step(
    "Run the browser integration tests",
    f"mise run --continue-on-error {DESIGN_AUTOMATION}",
)


def _not_run(step: StepRecord) -> StepRecord:
    return step.model_copy(update={"execution_seconds": SKIPPED})


@pytest.mark.parametrize(
    ("steps", "task_steps"),
    [
        (
            (
                ON_LINUX,
                _not_run(BEFORE_THE_BROWSER),
                _not_run(IN_THE_BROWSER),
            ),
            (ON_LINUX,),
        ),
        (
            (_not_run(ON_LINUX), BEFORE_THE_BROWSER, IN_THE_BROWSER),
            (BEFORE_THE_BROWSER, IN_THE_BROWSER),
        ),
    ],
    ids=["Linux", "macOS"],
)
def test_every_step_that_ran_tests_is_a_task_step(steps, task_steps):
    record = _job(steps=(*STEPS[:4], *steps, *STEPS[5:]))

    assert task_steps_of(record) == task_steps


def test_a_failure_that_skipped_the_tests_is_outside_the_task_steps():
    record = _job(
        steps=(*STEPS[:3], *map(_not_run, STEPS[3:5]), *STEPS[5:]),
        tasks=(),
        failure=_attribution(
            _failing("host:runner-speed", test=None), step="Probe runner speed"
        ),
    )

    assert task_steps_of(record) == ()
    assert RuleOutReason.FAILED_OUTSIDE_THE_TASK_STEP in _judged(record).reasons


@pytest.mark.parametrize(
    ("failing_step", "failing_task"),
    [
        (BEFORE_THE_BROWSER, ENTRYPOINT),
        (IN_THE_BROWSER, DESIGN_AUTOMATION),
    ],
)
def test_a_failure_in_either_test_step_of_a_job_meets_no_reason(
    failing_step, failing_task
):
    record = _job(
        steps=(*STEPS[:4], BEFORE_THE_BROWSER, IN_THE_BROWSER, *STEPS[5:]),
        tasks=(
            _lane(step=BEFORE_THE_BROWSER.name),
            _lane(
                failing_task,
                step=failing_step.name,
                outcome=TaskOutcome.FAILED,
            ),
        ),
        failure=_attribution(_failing(failing_task), step=failing_step.name),
    )

    assert _judged(record).reasons == ()


def test_a_job_running_no_mise_task_has_no_task_step():
    record = _job(steps=(_step("Set up job", None), _step("Build", "make")))

    assert task_steps_of(record) == ()


def test_a_failed_job_missing_from_its_record_rules_the_slug_out():
    judged = _judged(None)

    assert judged == FailedJob(
        job_id=None,
        name=JOB_NAME,
        failing_tasks=(),
        reasons=(RuleOutReason.RECORD_UNREADABLE,),
    )


@pytest.mark.parametrize(
    "conclusion", [JobConclusion.SUCCESS, JobConclusion.CANCELLED]
)
def test_a_record_whose_job_did_not_fail_rules_the_slug_out(conclusion):
    assert _judged(_job(conclusion=conclusion)).reasons == (
        RuleOutReason.RECORD_UNREADABLE,
    )


@pytest.mark.parametrize(
    "failure",
    [None, NotReported(reason=NotReportedReason.NO_JOB_LOG)],
    ids=["none", "not reported"],
)
def test_a_failure_with_no_attribution_rules_the_slug_out(failure):
    record = _job().model_copy(update={"failure": failure})

    assert _judged(record).reasons == (RuleOutReason.ATTRIBUTION_UNREADABLE,)


def test_a_failure_naming_no_failing_task_rules_the_slug_out():
    record = _job(failure=_attribution())

    assert _judged(record).reasons == (RuleOutReason.FAILING_TASKS_UNREADABLE,)


@pytest.mark.parametrize(
    "failing",
    [
        FailingTask(task="build:cli:dev", test=None),
        FailingTask(
            task=DESIGN_AUTOMATION,
            test=NotReported(reason=NotReportedReason.NO_FAILING_TEST_NAMED),
        ),
    ],
    ids=["a failing build task", "a lane naming no test"],
)
def test_a_failing_task_naming_no_failing_test_rules_the_slug_out(failing):
    record = _job(failure=_attribution(_failing(ENTRYPOINT), failing))

    assert _judged(record).reasons == (RuleOutReason.FAILING_TEST_UNREADABLE,)


def test_two_failing_tasks_are_both_kept_with_their_tests():
    failing = (
        _failing(DESIGN_AUTOMATION),
        _failing(ENTRYPOINT, SLOW_DOWNLOADER),
    )

    judged = _judged(_job(failure=_attribution(*failing)))

    assert judged.failing_tasks == failing
    assert judged.reasons == ()


def test_every_reason_a_failure_meets_is_named():
    record = _job(
        steps=STEPS[:4],
        tasks=(),
        failure=_attribution(
            _failing(RELEASE_GUARD, None), step="Probe runner speed"
        ),
    )

    assert _judged(record, run_attempt=2).reasons == (
        RuleOutReason.RECORD_UNREADABLE,
        RuleOutReason.FAILED_OUTSIDE_THE_TASK_STEP,
        RuleOutReason.FAILING_TEST_UNREADABLE,
        RuleOutReason.MEASURED_LANE_FAILED,
    )


def _saved(name: str, tmp_path) -> JobRecord:
    (job,) = read_run(saved_fixture_copy(name, tmp_path), SIGNATURES).jobs
    return job


REAL_FAILURES = {
    "experiment-failed-repetition": (
        161208653022,
        _failing(DESIGN_AUTOMATION, REFUSED_CLICK),
    ),
    "experiment-failed-repetition-entrypoint": (
        161135326512,
        _failing(ENTRYPOINT, SLOW_DOWNLOADER),
    ),
}


@pytest.mark.parametrize("copy", list(REAL_FAILURES))
def test_the_saved_real_failure_is_judged(copy, tmp_path):
    job_id, failing = REAL_FAILURES[copy]
    record = _saved(copy, tmp_path)

    judged = _judged(record, listed=RepetitionJob(record.name, "failure"))

    assert judged == FailedJob(
        job_id=job_id,
        name=record.name,
        failing_tasks=(failing,),
        reasons=(RuleOutReason.MEASURED_LANE_UNPROVEN,),
    )


def _release_guard_ending(
    record: JobRecord, ending: Callable[[TaskRecord], TaskRecord]
) -> JobRecord:
    assert isinstance(record.tasks, Reported)
    return record.model_copy(
        update={
            "tasks": Reported(
                value=tuple(
                    ending(task) if task.name == RELEASE_GUARD else task
                    for task in record.tasks.value
                )
            )
        }
    )


def _finished(outcome: TaskOutcome) -> Callable[[TaskRecord], TaskRecord]:
    return lambda task: task.model_copy(
        update={
            "outcome": outcome,
            "finished_in_seconds": Reported(value=600.0),
        }
    )


def test_a_flake_beside_a_measured_lane_run_to_its_end_is_set_aside():
    lines = lines_run_past_a_failure()
    record = job_record(
        JOB_NAME,
        job_id=JOB_ID,
        conclusion=JobConclusion.FAILURE,
        steps=(
            *STEPS[:4],
            _step(
                RUN_PAST_A_FAILURE_STEP,
                "mise run --continue-on-error test:integration",
            ),
        ),
        tasks=task_records(lines),
        failure=Reported(value=attribute_failure(lines, SIGNATURES)),
    )

    judged = _judged(record)

    assert judged.reasons == ()
    assert judged.failing_tasks == (_failing(ENTRYPOINT, SLOW_DOWNLOADER),)


@pytest.mark.parametrize("copy", list(REAL_FAILURES))
def test_a_real_failure_run_past_with_release_guard_passing_meets_no_reason(
    copy, tmp_path
):
    record = _release_guard_ending(
        _saved(copy, tmp_path), _finished(TaskOutcome.SUCCEEDED)
    )

    judged = _judged(record, listed=RepetitionJob(record.name, "failure"))

    assert judged.reasons == ()


@pytest.mark.parametrize("copy", list(REAL_FAILURES))
def test_a_real_failure_run_past_with_release_guard_failing_rules_the_slug_out(
    copy, tmp_path
):
    record = _release_guard_ending(
        _saved(copy, tmp_path), _finished(TaskOutcome.FAILED)
    )
    _, failing = REAL_FAILURES[copy]
    assert isinstance(record.failure, Reported)
    record = record.model_copy(
        update={
            "failure": _attribution(
                failing,
                _failing(RELEASE_GUARD, "test_a_release_binary_is_rejected"),
            )
        }
    )

    judged = _judged(record, listed=RepetitionJob(record.name, "failure"))

    assert judged.reasons == (RuleOutReason.MEASURED_LANE_FAILED,)


@pytest.mark.parametrize("copy", list(REAL_FAILURES))
def test_a_real_failure_run_past_its_timeout_rules_the_slug_out(copy, tmp_path):
    saved = _saved(copy, tmp_path)
    record = saved.model_copy(
        update={"conclusion": Reported(value=JobConclusion.TIMED_OUT)}
    )

    judged = _judged(record, listed=RepetitionJob(record.name, "timed_out"))

    assert judged.reasons == (
        RuleOutReason.TIMED_OUT,
        RuleOutReason.MEASURED_LANE_UNPROVEN,
    )


ELIGIBLE = FailedJob(
    job_id=JOB_ID,
    name=JOB_NAME,
    failing_tasks=(_failing(DESIGN_AUTOMATION),),
    reasons=(),
)
IN_A_MEASURED_LANE = FailedJob(
    job_id=JOB_ID + 1,
    name="s / baseline / ubuntu-latest / rep 3",
    failing_tasks=(_failing(RELEASE_GUARD),),
    reasons=(RuleOutReason.MEASURED_LANE_FAILED,),
)
NO_OUTCOMES = RepetitionOutcomes({})


def _branch(arm: Arm = Arm.BASELINE, attempt: int = 1) -> ExperimentBranch:
    return ExperimentBranch("s", arm, attempt)


def _run_of(repetition: int) -> int:
    return 100 + repetition


def _failed(
    repetition: int,
    *jobs: FailedJob,
    arm: Arm = Arm.BASELINE,
    attempt: int = 1,
    run_id: int | None = None,
    re_run_of: ReRun | None = None,
    job_ids: tuple[int, ...] | None = None,
) -> FailedRepetition:
    failed_jobs = jobs or (ELIGIBLE,)
    return FailedRepetition(
        attempt=_branch(arm, attempt),
        repetition=repetition,
        run_id=_run_of(repetition) if run_id is None else run_id,
        jobs=failed_jobs,
        repetition_job_ids=tuple(
            job.job_id for job in failed_jobs if job.job_id is not None
        )
        if job_ids is None
        else job_ids,
        re_run_of=re_run_of,
    )


def _in_flight(
    repetition: int,
    observed: str = "failure",
    *,
    arm: Arm = Arm.BASELINE,
    re_run_of: ReRun | None = None,
) -> FailureInFlight:
    return FailureInFlight(
        attempt=_branch(arm),
        repetition=repetition,
        run_id=_run_of(repetition),
        jobs=(RepetitionJob(JOB_NAME, observed),),
        re_run_of=re_run_of,
    )


def _slug(
    *failed: FailedRepetition,
    in_flight: Sequence[FailureInFlight] = (),
    re_runs: dict[ExperimentBranch, tuple[ReRun, ...]] | None = None,
    outcomes: RepetitionOutcomes = NO_OUTCOMES,
) -> SlugFailures:
    return SlugFailures.judged(failed, in_flight, re_runs or {}, outcomes)


def _ruled_out(failures: SlugFailures) -> list[tuple[int, tuple]]:
    return [
        (ruled_out.failed.repetition, ruled_out.reasons)
        for ruled_out in failures.ruled_out
    ]


def test_a_failure_outside_every_measured_lane_in_the_baseline_is_set_aside():
    failures = _slug(_failed(3))

    assert failures.set_asides(Arm.BASELINE) == (
        SetAside(_failed(3), NotYetReRun()),
    )
    assert failures.ruled_out == ()
    assert failures.held == ()


def test_a_slug_with_no_failure_has_none():
    assert _slug() == SlugFailures.none()
    assert SlugFailures.none().set_asides(Arm.BASELINE) == ()


@pytest.mark.parametrize(
    "jobs",
    [(ELIGIBLE, IN_A_MEASURED_LANE), (IN_A_MEASURED_LANE, ELIGIBLE)],
    ids=["eligible first", "measured lane first"],
)
def test_a_measured_lane_failing_on_another_os_rules_the_slug_out(
    jobs,
):
    failures = _slug(_failed(3, *jobs))

    assert _ruled_out(failures) == [(3, (RuleOutReason.MEASURED_LANE_FAILED,))]
    assert failures.set_asides(Arm.BASELINE) == ()


def test_a_repetition_failed_on_two_oses_is_one_set_aside():
    other_os = FailedJob(
        JOB_ID + 1, "s / baseline / ubuntu-latest / rep 3", (), ()
    )

    failures = _slug(_failed(3, ELIGIBLE, other_os))

    assert [
        aside.failed.repetition for aside in failures.set_asides(Arm.BASELINE)
    ] == [3]


def test_any_candidate_failure_rules_the_slug_out_under_the_changed_code_rule():
    failures = _slug(_failed(3, arm=Arm.CANDIDATE))

    assert _ruled_out(failures) == [
        (3, (RuleOutReason.CANDIDATE_CHANGES_UNPROVEN,))
    ]


def test_a_failure_of_a_re_run_rules_the_slug_out_naming_the_run_it_re_ran():
    marking = ReRun(12, 3, _run_of(3))
    failures = _slug(
        _failed(3),
        _failed(12, attempt=2, re_run_of=marking),
        re_runs={_branch(attempt=2): (marking,)},
        outcomes=RepetitionOutcomes(
            {(Arm.BASELINE, 12): OutcomeInRun(RepetitionStanding.FAILED, 112)}
        ),
    )

    (ruled_out,) = failures.ruled_out
    assert ruled_out.reasons == (RuleOutReason.A_RE_RUN_FAILED,)
    assert ruled_out.failed.re_run_of == marking
    assert failures.set_asides(Arm.BASELINE) == (
        SetAside(_failed(3), ReRunFailed(12, 112)),
    )


def test_the_reasons_of_every_job_and_of_the_repetition_are_named_once():
    failed = _failed(
        3,
        IN_A_MEASURED_LANE,
        IN_A_MEASURED_LANE,
        arm=Arm.CANDIDATE,
        re_run_of=ReRun(3, 1, 101),
    )

    assert failed.reasons == (
        RuleOutReason.MEASURED_LANE_FAILED,
        RuleOutReason.CANDIDATE_CHANGES_UNPROVEN,
        RuleOutReason.A_RE_RUN_FAILED,
    )


def _re_run_outcome(standing: RepetitionStanding, repetition: int) -> tuple:
    return (
        (Arm.BASELINE, repetition),
        OutcomeInRun(standing, 200 + repetition),
    )


def _standing_over(*outcomes: tuple[RepetitionStanding, int]):
    markings = tuple(
        ReRun(repetition, 3, _run_of(3)) for _, repetition in outcomes
    )
    failures = _slug(
        _failed(3),
        re_runs={_branch(attempt=2): markings},
        outcomes=RepetitionOutcomes(
            dict(
                _re_run_outcome(standing, repetition)
                for standing, repetition in outcomes
            )
        ),
    )
    (aside,) = failures.set_asides(Arm.BASELINE)
    return aside.re_run


@pytest.mark.parametrize(
    "standing",
    [
        RepetitionStanding.CANCELLED,
        RepetitionStanding.SKIPPED,
        RepetitionStanding.MISSING,
        RepetitionStanding.ATTEMPT_NOT_LANDED,
    ],
)
def test_a_re_run_that_did_not_land_leaves_the_set_aside_owed_again(
    standing,
):
    assert _standing_over((standing, 12)) == OwedAgain(12, 212, standing)


def test_a_re_run_owed_again_names_the_re_run_that_did_not_land():
    assert OwedAgain(12, 212, RepetitionStanding.CANCELLED).described == (
        "owed again (rep 12 cancelled in run 212)"
    )
    assert OwedAgain(
        12, None, RepetitionStanding.ATTEMPT_NOT_LANDED
    ).described == ("owed again (rep 12 attempt not landed)")


def test_a_failed_re_run_is_failed():
    assert _standing_over((RepetitionStanding.FAILED, 12)) == ReRunFailed(
        12, 212
    )
    assert ReRunFailed(12, 212).described == "rep 12 failed in run 212"


def test_a_set_aside_owed_again_is_re_run_and_one_whose_re_run_failed_is_not():
    cancelled = ReRun(12, 3, _run_of(3))
    failed = ReRun(13, 7, _run_of(7))
    failures = _slug(
        _failed(3),
        _failed(7),
        re_runs={_branch(attempt=2): (cancelled, failed)},
        outcomes=RepetitionOutcomes(
            dict(
                (
                    _re_run_outcome(RepetitionStanding.CANCELLED, 12),
                    _re_run_outcome(RepetitionStanding.FAILED, 13),
                )
            )
        ),
    )

    assert failures.re_runs_for(Arm.BASELINE, RepetitionRange(14, 15)) == (
        ReRun(14, 3, _run_of(3)),
    )


def test_a_pending_re_run_is_pending():
    assert _standing_over((RepetitionStanding.PENDING, 12)) == Pending(12, 212)


def test_a_landed_re_run_is_landed():
    assert _standing_over((RepetitionStanding.LANDED, 12)) == Landed(12, 212)


@pytest.mark.parametrize(
    ("outcomes", "standing"),
    [
        (
            (
                (RepetitionStanding.CANCELLED, 12),
                (RepetitionStanding.PENDING, 13),
            ),
            Pending(13, 213),
        ),
        (
            (
                (RepetitionStanding.CANCELLED, 12),
                (RepetitionStanding.LANDED, 13),
            ),
            Landed(13, 213),
        ),
        (
            ((RepetitionStanding.LANDED, 12), (RepetitionStanding.PENDING, 13)),
            Landed(12, 212),
        ),
        (
            (
                (RepetitionStanding.CANCELLED, 12),
                (RepetitionStanding.FAILED, 13),
            ),
            ReRunFailed(13, 213),
        ),
        (
            (
                (RepetitionStanding.CANCELLED, 12),
                (RepetitionStanding.MISSING, 13),
            ),
            OwedAgain(13, 213, RepetitionStanding.MISSING),
        ),
    ],
    ids=[
        "cancelled then pending",
        "cancelled then landed",
        "landed beside pending",
        "cancelled then failed",
        "cancelled then missing",
    ],
)
def test_the_standing_is_taken_over_every_re_run_naming_the_set_aside(
    outcomes, standing
):
    assert _standing_over(*outcomes) == standing


def test_a_cancelled_then_failed_re_run_rules_the_slug_out_once():
    cancelled = ReRun(12, 3, _run_of(3))
    failed = ReRun(13, 3, _run_of(3))

    failures = _slug(
        _failed(3),
        _failed(13, attempt=3, re_run_of=failed),
        re_runs={
            _branch(attempt=2): (cancelled,),
            _branch(attempt=3): (failed,),
        },
        outcomes=RepetitionOutcomes(
            dict(
                (
                    _re_run_outcome(RepetitionStanding.CANCELLED, 12),
                    _re_run_outcome(RepetitionStanding.FAILED, 13),
                )
            )
        ),
    )

    assert _ruled_out(failures) == [(13, (RuleOutReason.A_RE_RUN_FAILED,))]
    assert len(failures.set_asides(Arm.BASELINE)) == 1


def test_a_re_run_marking_no_failed_repetition_refuses():
    marking = ReRun(12, 4, _run_of(3))

    with pytest.raises(UnmatchedReRunError) as refused:
        _slug(_failed(3), re_runs={_branch(attempt=2): (marking,)})

    assert _branch(attempt=2).name in str(refused.value)
    assert "rep 12 re-runs rep 4 of run 103" in str(refused.value)


def test_a_re_run_marking_a_failure_of_the_other_arm_refuses():
    marking = ReRun(12, 3, _run_of(3))

    with pytest.raises(UnmatchedReRunError):
        _slug(
            _failed(3, arm=Arm.CANDIDATE),
            re_runs={_branch(attempt=2): (marking,)},
        )


def test_two_failed_repetitions_of_one_run_are_two_set_asides():
    failures = _slug(_failed(3, run_id=100), _failed(4, run_id=100))

    assert [
        (aside.failed.repetition, aside.failed.run_id)
        for aside in failures.set_asides(Arm.BASELINE)
    ] == [(3, 100), (4, 100)]


@pytest.mark.parametrize("count", range(1, SET_ASIDES_PER_SLUG + 1))
def test_set_asides_up_to_the_limit_are_kept(count):
    failures = _slug(
        *(_failed(repetition) for repetition in range(1, count + 1))
    )

    assert len(failures.set_asides(Arm.BASELINE)) == count
    assert failures.ruled_out == ()


def test_the_fourth_eligible_failure_rules_the_slug_out():
    failures = _slug(
        _failed(2, arm=Arm.CANDIDATE, run_id=900),
        *(_failed(repetition) for repetition in (9, 1, 5, 7)),
    )

    assert _ruled_out(failures) == [
        (9, (RuleOutReason.SET_ASIDES_EXHAUSTED,)),
        (2, (RuleOutReason.CANDIDATE_CHANGES_UNPROVEN,)),
    ]
    assert [
        aside.failed.repetition for aside in failures.set_asides(Arm.BASELINE)
    ] == [1, 5, 7]


def test_a_failure_that_rules_the_slug_out_takes_no_place_under_the_cap():
    failures = _slug(
        _failed(1, IN_A_MEASURED_LANE),
        *(_failed(repetition) for repetition in (2, 3, 4)),
    )

    assert _ruled_out(failures) == [(1, (RuleOutReason.MEASURED_LANE_FAILED,))]
    assert len(failures.set_asides(Arm.BASELINE)) == SET_ASIDES_PER_SLUG


def test_a_set_aside_never_re_run_counts_toward_the_cap():
    landed = ReRun(20, 1, _run_of(1))
    failures = _slug(
        *(_failed(repetition) for repetition in (1, 2, 3, 4)),
        re_runs={_branch(attempt=2): (landed,)},
        outcomes=RepetitionOutcomes(
            dict((_re_run_outcome(RepetitionStanding.LANDED, 20),))
        ),
    )

    assert [
        (aside.failed.repetition, aside.re_run)
        for aside in failures.set_asides(Arm.BASELINE)
    ] == [(1, Landed(20, 220)), (2, NotYetReRun()), (3, NotYetReRun())]
    assert _ruled_out(failures) == [(4, (RuleOutReason.SET_ASIDES_EXHAUSTED,))]


def test_a_failure_in_flight_is_held():
    failures = _slug(_failed(1), in_flight=[_in_flight(4)])

    assert failures.held == (Held(_in_flight(4)),)
    assert failures.ruled_out == ()


@pytest.mark.parametrize(
    ("failure", "earlier", "reason"),
    [
        (_in_flight(4, "timed_out"), (), RuleOutReason.TIMED_OUT),
        (
            _in_flight(4, arm=Arm.CANDIDATE),
            (),
            RuleOutReason.CANDIDATE_CHANGES_UNPROVEN,
        ),
        (
            _in_flight(4, re_run_of=ReRun(4, 1, 101)),
            (1,),
            RuleOutReason.A_RE_RUN_FAILED,
        ),
        (_in_flight(4), (1, 2, 3), RuleOutReason.SET_ASIDES_EXHAUSTED),
    ],
    ids=["timed out", "candidate", "a re-run", "the cap reached"],
)
def test_a_failure_in_flight_that_its_listing_rules_out_is_ruled_out_at_once(
    failure, earlier, reason
):
    failures = _slug(
        *(_failed(repetition) for repetition in earlier),
        in_flight=[failure],
        re_runs={_branch(attempt=2): (failure.re_run_of,)}
        if failure.re_run_of
        else None,
    )

    assert failures.ruled_out == (RuledOut(failure, (reason,)),)
    assert failures.held == ()


PUSHED_AT = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)


def _pushed(
    arm: Arm, attempt: int, repetitions: RepetitionRange
) -> PushedAttempt:
    return PushedAttempt(
        branch=_branch(arm, attempt),
        commit="0" * 40,
        plan=ExperimentRunPlan(
            job_id="test-integration",
            os_counts={"macos-latest": len(repetitions.repetitions)},
            max_parallel=1,
            timeout_minutes=60,
            repetitions=repetitions,
        ),
        record=ExperimentRecord(base="b", baseline="b", candidate="c"),
        pushed_at=PUSHED_AT,
        cache_policy=CachePolicy.RESTORE_ONLY,
        continues_past_a_failed_task=True,
    )


def _arm_history(
    arm: Arm, *attempts: tuple[PushedAttempt, AttemptRun | None]
) -> ArmHistory:
    return ArmHistory.of(
        arm,
        PushedAttempts(tuple(pushed for pushed, _ in attempts)),
        {pushed.branch: run for pushed, run in attempts},
        PUSHED_AT + timedelta(hours=1),
    )


def _run(
    run_id: int,
    pushed: PushedAttempt,
    conclusions: dict[int, str | None],
    *,
    state: AttemptRunState = AttemptRunState.GATE_PASSED,
) -> AttemptRun:
    in_flight = state is AttemptRunState.IN_FLIGHT
    return AttemptRun(
        id=run_id,
        status="in_progress" if in_flight else "completed",
        conclusion=None if in_flight else "failure",
        state=state,
        jobs=RunJobs.of(
            RunJob(
                repetition_job_name(pushed.branch, "macos-latest", repetition),
                "completed" if conclusion else "queued",
                conclusion,
            )
            for repetition, conclusion in conclusions.items()
        ),
    )


def test_the_outcomes_are_looked_up_by_arm_and_repetition():
    first = _pushed(Arm.BASELINE, 1, RepetitionRange(1, 2))
    second = _pushed(Arm.BASELINE, 2, RepetitionRange(3, 3))
    candidate = _pushed(Arm.CANDIDATE, 1, RepetitionRange(1, 1))
    outcomes = RepetitionOutcomes.of(
        [
            _arm_history(
                Arm.BASELINE,
                (first, _run(301, first, {1: "success", 2: "failure"})),
                (
                    second,
                    _run(
                        302, second, {3: None}, state=AttemptRunState.IN_FLIGHT
                    ),
                ),
            ),
            _arm_history(Arm.CANDIDATE, (candidate, None)),
        ]
    )

    assert [
        outcomes.at(arm, repetition)
        for arm, repetition in [
            (Arm.BASELINE, 1),
            (Arm.BASELINE, 2),
            (Arm.BASELINE, 3),
            (Arm.CANDIDATE, 1),
            (Arm.CANDIDATE, 2),
        ]
    ] == [
        OutcomeInRun(RepetitionStanding.LANDED, 301),
        OutcomeInRun(RepetitionStanding.FAILED, 301),
        OutcomeInRun(RepetitionStanding.PENDING, 302),
        OutcomeInRun(RepetitionStanding.ATTEMPT_NOT_LANDED, None),
        None,
    ]


def test_re_runs_pair_set_asides_with_the_first_new_repetitions_in_order():
    failures = _slug(_failed(7), _failed(3))

    assert failures.re_runs_for(Arm.BASELINE, RepetitionRange(12, 14)) == (
        ReRun(12, 3, _run_of(3)),
        ReRun(13, 7, _run_of(7)),
    )


def test_a_set_aside_beyond_the_new_range_is_left_not_yet_re_run():
    failures = _slug(_failed(3), _failed(7))

    assert failures.re_runs_for(Arm.BASELINE, RepetitionRange(12, 12)) == (
        ReRun(12, 3, _run_of(3)),
    )


def test_only_a_set_aside_not_yet_re_run_is_re_run():
    pending = ReRun(12, 3, _run_of(3))
    failures = _slug(
        _failed(3),
        _failed(7),
        re_runs={_branch(attempt=2): (pending,)},
        outcomes=RepetitionOutcomes(
            dict((_re_run_outcome(RepetitionStanding.PENDING, 12),))
        ),
    )

    assert failures.re_runs_for(Arm.BASELINE, RepetitionRange(13, 14)) == (
        ReRun(13, 7, _run_of(7)),
    )


def test_an_arm_holding_no_set_aside_re_runs_nothing():
    assert (
        _slug(_failed(3)).re_runs_for(Arm.CANDIDATE, RepetitionRange(1, 5))
        == ()
    )


def test_arm_runs_list_the_runs_that_count_and_the_runs_holding_a_set_aside():
    beside_landed = _pushed(Arm.BASELINE, 1, RepetitionRange(1, 2))
    landed = _pushed(Arm.BASELINE, 2, RepetitionRange(3, 3))
    alone = _pushed(Arm.BASELINE, 3, RepetitionRange(4, 4))
    in_flight = _pushed(Arm.BASELINE, 4, RepetitionRange(5, 6))
    history = _arm_history(
        Arm.BASELINE,
        (beside_landed, _run(301, beside_landed, {1: "success", 2: "failure"})),
        (landed, _run(302, landed, {3: "success"})),
        (alone, _run(303, alone, {4: "failure"})),
        (
            in_flight,
            _run(
                304,
                in_flight,
                {5: "success", 6: None},
                state=AttemptRunState.IN_FLIGHT,
            ),
        ),
    )
    failures = _slug(
        _failed(2, run_id=301, job_ids=(12,)),
        _failed(4, run_id=303, job_ids=(14,)),
    )

    runs = ArmRuns.of(Arm.BASELINE, history, failures)

    assert runs == ArmRuns(
        arm=Arm.BASELINE,
        counting=(302,),
        holding_a_set_aside={301: (12,)},
        set_aside_job_ids=(12, 14),
    )


def test_a_run_holding_two_set_asides_names_the_jobs_of_both():
    beside_landed = _pushed(Arm.BASELINE, 1, RepetitionRange(1, 3))
    history = _arm_history(
        Arm.BASELINE,
        (
            beside_landed,
            _run(
                301,
                beside_landed,
                {1: "failure", 2: "success", 3: "failure"},
            ),
        ),
    )
    failures = _slug(
        _failed(1, run_id=301, job_ids=(11,)),
        _failed(3, run_id=301, job_ids=(13,)),
    )

    runs = ArmRuns.of(Arm.BASELINE, history, failures)

    assert runs.holding_a_set_aside == {301: (11, 13)}


def test_set_aside_job_ids_include_the_passing_jobs_of_the_repetition():
    on_two_oses = _pushed(Arm.BASELINE, 1, RepetitionRange(1, 1))
    history = _arm_history(
        Arm.BASELINE, (on_two_oses, _run(301, on_two_oses, {1: "failure"}))
    )
    failures = _slug(
        _failed(1, run_id=301, job_ids=(21, 22)),
        _failed(1, arm=Arm.CANDIDATE, run_id=401, job_ids=(31,)),
    )

    runs = ArmRuns.of(Arm.BASELINE, history, failures)

    assert runs.set_aside_job_ids == (21, 22)


def _start_again(arms) -> str:
    return "start again after " + " and ".join(
        arm for arm in Arm if arm in arms
    )


def test_the_refusal_names_each_ruled_out_failure_with_every_reason():
    marking = ReRun(12, 3, _run_of(3))
    failures = _slug(
        _failed(3),
        _failed(12, IN_A_MEASURED_LANE, attempt=2, re_run_of=marking),
        re_runs={_branch(attempt=2): (marking,)},
    )

    message = str(
        RepetitionRulesOutTheSlugError(failures.ruled_out, _start_again)
    )

    assert message.startswith("a failed repetition rules s out")
    assert (
        f"{_branch(attempt=2).name} run 112 repetition 12 "
        f"({IN_A_MEASURED_LANE.name}): {RuleOutReason.MEASURED_LANE_FAILED}; "
        f"{RuleOutReason.A_RE_RUN_FAILED}, re-running repetition 3 of run "
        f"{_run_of(3)}"
    ) in message
    assert "repetition 3 (" not in message
    assert message.endswith("start a new slug: start again after baseline")


def test_the_refusal_says_how_to_stop_a_run_still_in_flight():
    failures = _slug(in_flight=[_in_flight(4, arm=Arm.CANDIDATE)])

    message = str(
        RepetitionRulesOutTheSlugError(failures.ruled_out, _start_again)
    )

    assert (
        f"{_branch(Arm.CANDIDATE).name} run {_run_of(4)} repetition 4 "
        f"({JOB_NAME}): {RuleOutReason.CANDIDATE_CHANGES_UNPROVEN} (the run "
        f"is still in progress; gh run cancel {_run_of(4)} stops it)"
    ) in message
    assert message.endswith("start again after candidate")
