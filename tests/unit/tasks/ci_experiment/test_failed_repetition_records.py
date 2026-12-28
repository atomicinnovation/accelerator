from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.failed_repetition_records import (
    RefuseEveryFailure,
    SetAsideOutsideMeasuredLanes,
    failed_repetition_policy,
    judge_slug,
)
from tasks.ci_experiment.failed_repetitions import (
    FailedJob,
    RepetitionRulesOutTheSlugError,
    RuleOutReason,
    SlugFailures,
)
from tasks.ci_experiment.history import (
    ArmHistory,
    ExperimentRecord,
    FailedRepetitionError,
    PushedAttempt,
    PushedAttempts,
    RepetitionJob,
    ReRun,
)
from tasks.ci_experiment.measured_lanes import MeasuredLanes
from tasks.ci_experiment.repetition_job import repetition_job_name
from tasks.ci_experiment.repetition_records import (
    RecordedJob,
    RepetitionOnOs,
    RepetitionRecordsUnreachableError,
    RepetitionRecordsUnreadableError,
)
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange
from tasks.ci_experiment.runs import (
    AttemptRun,
    AttemptRunState,
    RunJob,
    RunJobs,
)
from tasks.shared.ci_timing.failures import attribute_failure
from tasks.shared.ci_timing.record import (
    JobConclusion,
    JobRecord,
    Reported,
    StepRecord,
)
from tasks.shared.ci_timing.task_records import task_records
from tests.unit.tasks.shared.ci_timing.doubles import (
    ENTRYPOINT,
    ENTRYPOINT_TEST,
    RELEASE_GUARD,
    RUN_PAST_A_FAILURE_STEP,
    SIGNATURES,
    job_record,
    lines_run_past_a_failure,
)

MACOS = "macos-latest"
UBUNTU = "ubuntu-latest"
MEASURED = MeasuredLanes.of([RELEASE_GUARD])
PUSHED_AT = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)


def _start_again(arms) -> str:
    return "start again"


def _branch(arm: Arm = Arm.BASELINE, attempt: int = 1) -> ExperimentBranch:
    return ExperimentBranch("s", arm, attempt)


def _pushed(
    branch: ExperimentBranch,
    repetitions: RepetitionRange,
    *,
    oses: tuple[str, ...] = (MACOS,),
    re_runs: tuple[ReRun, ...] = (),
) -> PushedAttempt:
    return PushedAttempt(
        branch=branch,
        commit="0" * 40,
        plan=ExperimentRunPlan(
            job_id="test-integration",
            os_counts=dict.fromkeys(oses, len(repetitions.repetitions)),
            max_parallel=1,
            timeout_minutes=60,
            repetitions=repetitions,
        ),
        record=ExperimentRecord(
            base="b",
            baseline="b",
            candidate="c",
            measured_lanes=MEASURED,
            re_runs=re_runs,
        ),
        pushed_at=PUSHED_AT,
        cache_policy=CachePolicy.RESTORE_ONLY,
        continues_past_a_failed_task=True,
    )


def _run(
    run_id: int,
    pushed: PushedAttempt,
    conclusions: Mapping[tuple[str, int], str | None],
    *,
    in_flight: bool = False,
) -> AttemptRun:
    return AttemptRun(
        id=run_id,
        status="in_progress" if in_flight else "completed",
        conclusion=None if in_flight else "failure",
        state=AttemptRunState.IN_FLIGHT
        if in_flight
        else AttemptRunState.GATE_PASSED,
        jobs=RunJobs.of(
            RunJob(
                repetition_job_name(pushed.branch, os, repetition),
                "completed" if conclusion else "queued",
                conclusion,
            )
            for (os, repetition), conclusion in conclusions.items()
        ),
    )


def _histories(
    *attempts: tuple[PushedAttempt, AttemptRun],
) -> dict[Arm, ArmHistory]:
    return {
        arm: ArmHistory.of(
            arm,
            PushedAttempts(
                tuple(
                    pushed for pushed, _ in attempts if pushed.branch.arm is arm
                )
            ),
            {pushed.branch: run for pushed, run in attempts},
            PUSHED_AT + timedelta(hours=1),
        )
        for arm in Arm
    }


def _failed_beside_a_passing_release_guard(name: str, job_id: int) -> JobRecord:
    lines = lines_run_past_a_failure()
    return job_record(
        name,
        job_id=job_id,
        conclusion=JobConclusion.FAILURE,
        steps=(
            StepRecord(
                name=RUN_PAST_A_FAILURE_STEP,
                command=Reported(
                    value="mise run --continue-on-error test:integration"
                ),
                execution_seconds=Reported(value=800.0),
            ),
        ),
        tasks=task_records(lines),
        failure=Reported(value=attribute_failure(lines, SIGNATURES)),
    )


def _passed(name: str, job_id: int) -> JobRecord:
    return job_record(name, job_id=job_id, conclusion=JobConclusion.SUCCESS)


class FakeRecords:
    def __init__(self) -> None:
        self.jobs: dict[int, dict[RepetitionOnOs, JobRecord]] = {}
        self.refusals: dict[int, Exception] = {}
        self.reads: list[int] = []

    def repetition_jobs(
        self, branch: ExperimentBranch, plan: ExperimentRunPlan, run_id: int
    ) -> Mapping[RepetitionOnOs, RecordedJob]:
        self.reads.append(run_id)
        if run_id in self.refusals:
            raise self.refusals[run_id]
        return {
            place: RecordedJob(job, 1)
            for place, job in self.jobs.get(run_id, {}).items()
        }


@pytest.fixture
def records() -> FakeRecords:
    return FakeRecords()


def _a_baseline_failure_on_macos(
    records: FakeRecords, *, run_id: int = 301
) -> dict[Arm, ArmHistory]:
    pushed = _pushed(_branch(), RepetitionRange(3, 3))
    name = repetition_job_name(pushed.branch, MACOS, 3)
    records.jobs[run_id] = {
        RepetitionOnOs(MACOS, 3): _failed_beside_a_passing_release_guard(
            name, 31
        )
    }
    return _histories((pushed, _run(run_id, pushed, {(MACOS, 3): "failure"})))


def test_a_completed_failure_is_judged_from_its_runs_record(records):
    failures = judge_slug(
        _a_baseline_failure_on_macos(records), records, MEASURED
    )

    (aside,) = failures.set_asides(Arm.BASELINE)
    assert aside.failed.run_id == 301
    assert aside.failed.repetition == 3
    assert aside.failed.jobs == (
        FailedJob(
            job_id=31,
            name="s / baseline / macos-latest / rep 3",
            failing_tasks=aside.failed.jobs[0].failing_tasks,
            reasons=(),
        ),
    )
    assert [failing.task for failing in aside.failed.jobs[0].failing_tasks] == [
        ENTRYPOINT
    ]
    assert aside.failed.jobs[0].failing_tasks[0].test == Reported(
        value=ENTRYPOINT_TEST
    )


def test_every_job_of_a_failed_repetition_is_kept_by_its_id(records):
    pushed = _pushed(_branch(), RepetitionRange(1, 1), oses=(MACOS, UBUNTU))
    records.jobs[302] = {
        RepetitionOnOs(MACOS, 1): _passed(
            repetition_job_name(pushed.branch, MACOS, 1), 41
        ),
        RepetitionOnOs(UBUNTU, 1): _failed_beside_a_passing_release_guard(
            repetition_job_name(pushed.branch, UBUNTU, 1), 42
        ),
    }
    histories = _histories(
        (
            pushed,
            _run(302, pushed, {(MACOS, 1): "success", (UBUNTU, 1): "failure"}),
        )
    )

    (aside,) = judge_slug(histories, records, MEASURED).set_asides(Arm.BASELINE)

    assert aside.failed.repetition_job_ids == (41, 42)


def test_an_unreadable_record_of_a_two_os_run_rules_out_every_listed_job(
    records,
):
    pushed = _pushed(_branch(), RepetitionRange(1, 1), oses=(MACOS, UBUNTU))
    records.refusals[303] = RepetitionRecordsUnreadableError(303, "no copy")
    histories = _histories(
        (
            pushed,
            _run(303, pushed, {(MACOS, 1): "failure", (UBUNTU, 1): "failure"}),
        )
    )

    (ruled_out,) = judge_slug(histories, records, MEASURED).ruled_out

    assert [job.reasons for job in ruled_out.failed.jobs] == [
        (RuleOutReason.RECORD_UNREADABLE,)
    ] * 2


def test_an_unreachable_record_still_refuses_transiently(records):
    histories = _a_baseline_failure_on_macos(records)
    records.refusals[301] = RepetitionRecordsUnreachableError(301, "HTTP 502")

    with pytest.raises(RepetitionRecordsUnreachableError):
        judge_slug(histories, records, MEASURED)


def test_a_failure_in_flight_is_held_without_reading_its_record(records):
    pushed = _pushed(_branch(), RepetitionRange(1, 2))
    histories = _histories(
        (
            pushed,
            _run(
                304,
                pushed,
                {(MACOS, 1): "failure", (MACOS, 2): None},
                in_flight=True,
            ),
        )
    )

    failures = judge_slug(histories, records, MEASURED)

    (held,) = failures.held
    assert held.failure.repetition == 1
    assert held.failure.jobs == (
        RepetitionJob("s / baseline / macos-latest / rep 1", "failure"),
    )
    assert records.reads == []


def test_two_failed_repetitions_of_one_run_read_the_run_once(records):
    pushed = _pushed(_branch(), RepetitionRange(1, 2))
    records.jobs[305] = {
        RepetitionOnOs(MACOS, repetition): (
            _failed_beside_a_passing_release_guard(
                repetition_job_name(pushed.branch, MACOS, repetition),
                50 + repetition,
            )
        )
        for repetition in (1, 2)
    }
    histories = _histories(
        (
            pushed,
            _run(305, pushed, {(MACOS, 1): "failure", (MACOS, 2): "failure"}),
        )
    )

    failures = judge_slug(histories, records, MEASURED)

    assert len(failures.set_asides(Arm.BASELINE)) == 2
    assert records.reads == [305]


def test_a_failed_re_run_names_the_repetition_it_re_ran(records):
    histories = _a_baseline_failure_on_macos(records)
    re_run = ReRun(repetition=4, failed_repetition=3, failed_run_id=301)
    second = _pushed(
        _branch(attempt=2), RepetitionRange(4, 4), re_runs=(re_run,)
    )
    records.jobs[306] = {
        RepetitionOnOs(MACOS, 4): _failed_beside_a_passing_release_guard(
            repetition_job_name(second.branch, MACOS, 4), 61
        )
    }
    first = histories[Arm.BASELINE].attempts[0]
    histories = _histories(
        (first.pushed, first.run),
        (second, _run(306, second, {(MACOS, 4): "failure"})),
    )

    failures = judge_slug(histories, records, MEASURED)

    (ruled_out,) = failures.ruled_out
    assert ruled_out.failed.re_run_of == re_run
    assert ruled_out.reasons == (RuleOutReason.A_RE_RUN_FAILED,)


def test_a_slug_naming_no_measured_lane_refuses_every_failure():
    assert isinstance(
        failed_repetition_policy(MeasuredLanes.of([])), RefuseEveryFailure
    )


def test_a_slug_naming_measured_lanes_sets_aside_failures_outside_them():
    assert failed_repetition_policy(MEASURED) == SetAsideOutsideMeasuredLanes(
        MEASURED
    )


def test_refusing_every_failure_refuses_before_pushing_and_reads_no_record(
    records,
):
    histories = _a_baseline_failure_on_macos(records)

    with pytest.raises(FailedRepetitionError):
        RefuseEveryFailure().before_pushing(histories, records, _start_again)

    assert records.reads == []


def test_refusing_every_failure_refuses_after_waiting(records):
    histories = _a_baseline_failure_on_macos(records)
    judged = histories[Arm.BASELINE].failed_attempts

    with pytest.raises(FailedRepetitionError):
        RefuseEveryFailure().after_waiting(judged, _start_again)


def test_refusing_every_failure_reports_no_failure_and_reads_no_record(
    records,
):
    histories = _a_baseline_failure_on_macos(records)

    assert RefuseEveryFailure().reported(histories, records) == (
        SlugFailures.none()
    )
    assert records.reads == []


def test_setting_aside_gives_the_judged_failures_before_pushing(records):
    histories = _a_baseline_failure_on_macos(records)

    failures = SetAsideOutsideMeasuredLanes(MEASURED).before_pushing(
        histories, records, _start_again
    )

    assert len(failures.set_asides(Arm.BASELINE)) == 1


def test_setting_aside_refuses_before_pushing_a_failure_that_rules_out(
    records,
):
    histories = _a_baseline_failure_on_macos(records)
    records.refusals[301] = RepetitionRecordsUnreadableError(301, "no copy")

    with pytest.raises(RepetitionRulesOutTheSlugError):
        SetAsideOutsideMeasuredLanes(MEASURED).before_pushing(
            histories, records, _start_again
        )


def test_setting_aside_leaves_judgement_after_waiting_to_the_next_push(
    records,
):
    histories = _a_baseline_failure_on_macos(records)
    judged = histories[Arm.BASELINE].failed_attempts

    SetAsideOutsideMeasuredLanes(MEASURED).after_waiting(judged, _start_again)


def test_setting_aside_reports_a_failure_that_rules_out_without_refusing(
    records,
):
    histories = _a_baseline_failure_on_macos(records)
    records.refusals[301] = RepetitionRecordsUnreadableError(301, "no copy")

    failures = SetAsideOutsideMeasuredLanes(MEASURED).reported(
        histories, records
    )

    assert len(failures.ruled_out) == 1
