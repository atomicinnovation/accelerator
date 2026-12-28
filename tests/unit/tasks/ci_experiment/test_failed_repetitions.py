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

import pytest

from tasks.ci_experiment.failed_repetitions import (
    FailedJob,
    RecordedJob,
    RuleOutReason,
    task_step_of,
)
from tasks.ci_experiment.history import RepetitionJob
from tasks.ci_experiment.measured_lanes import MeasuredLanes
from tasks.shared.build_measurement.timeline import TaskOutcome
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
from tests.unit.tasks.shared.ci_timing.doubles import (
    SIGNATURES,
    job_record,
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
    assert task_step_of(_job()) == _step(TASK_STEP, "mise run test:integration")


def test_a_job_running_no_mise_task_has_no_task_step():
    record = _job(steps=(_step("Set up job", None), _step("Build", "make")))

    assert task_step_of(record) is None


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
