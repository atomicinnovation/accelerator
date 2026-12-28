from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.failed_repetition_records import judge_slug
from tasks.ci_experiment.failed_repetitions import (
    FailedJob,
    RepetitionRulesOutTheSlugError,
    RuleOutReason,
)
from tasks.ci_experiment.failure_policy import (
    FailuresReported,
    RefuseEveryFailure,
    SetAsideOutsideMeasuredLanes,
    failed_repetition_policy,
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
from tasks.ci_experiment.recorded_repetitions import (
    RecordedJob,
    RepetitionOnOs,
    RepetitionRecordsUnreachableError,
    RepetitionRecordsUnreadableError,
)
from tasks.ci_experiment.repetition_job import repetition_job_name
from tasks.ci_experiment.run_plan import ExperimentRunPlan, RepetitionRange
from tasks.ci_experiment.runs import (
    AttemptRun,
    AttemptRunState,
    JobsNotRead,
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
    run_attempt: int = 1,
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
        run_attempt=run_attempt,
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
    records: FakeRecords, *, run_id: int = 301, run_attempt: int = 1
) -> dict[Arm, ArmHistory]:
    pushed = _pushed(_branch(), RepetitionRange(3, 3))
    name = repetition_job_name(pushed.branch, MACOS, 3)
    records.jobs[run_id] = {
        RepetitionOnOs(MACOS, 3): _failed_beside_a_passing_release_guard(
            name, 31
        )
    }
    return _histories(
        (
            pushed,
            _run(
                run_id,
                pushed,
                {(MACOS, 3): "failure"},
                run_attempt=run_attempt,
            ),
        )
    )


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


def test_an_unreadable_record_keeps_why_it_could_not_be_read(records):
    histories = _a_baseline_failure_on_macos(records)
    records.refusals[301] = RepetitionRecordsUnreadableError(
        301, "its signature does not match"
    )

    (ruled_out,) = judge_slug(histories, records, MEASURED).ruled_out

    assert ruled_out.described.endswith(
        f"{RuleOutReason.RECORD_UNREADABLE} (the records of run 301 cannot "
        "be read: its signature does not match)"
    )


def test_a_readable_record_lacking_a_failed_job_rules_out_that_job(records):
    pushed = _pushed(_branch(), RepetitionRange(1, 1), oses=(MACOS, UBUNTU))
    on_macos = repetition_job_name(pushed.branch, MACOS, 1)
    on_ubuntu = repetition_job_name(pushed.branch, UBUNTU, 1)
    records.jobs[310] = {
        RepetitionOnOs(MACOS, 1): _failed_beside_a_passing_release_guard(
            on_macos, 71
        )
    }
    histories = _histories(
        (
            pushed,
            _run(310, pushed, {(MACOS, 1): "failure", (UBUNTU, 1): "failure"}),
        )
    )

    (ruled_out,) = judge_slug(histories, records, MEASURED).ruled_out

    assert [(job.name, job.reasons) for job in ruled_out.failed.jobs] == [
        (on_macos, ()),
        (on_ubuntu, (RuleOutReason.RECORD_UNREADABLE,)),
    ]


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


def test_a_failed_run_re_run_on_github_rules_out_whatever_its_record_shows(
    records,
):
    histories = _a_baseline_failure_on_macos(records, run_attempt=2)

    failures = judge_slug(histories, records, MEASURED)

    assert failures.every_set_aside == ()
    (ruled_out,) = failures.ruled_out
    assert ruled_out.reasons == (RuleOutReason.RE_RUN_ON_GITHUB,)
    assert ruled_out.described == (
        f"ruled out: {_branch().name} run 301 (attempt 2 on GitHub): "
        f"{RuleOutReason.RE_RUN_ON_GITHUB}"
    )


@pytest.mark.parametrize(
    "run",
    [
        AttemptRun(
            id=307,
            status="completed",
            conclusion="success",
            state=AttemptRunState.GATE_PASSED,
            jobs=JobsNotRead.RUN_SUCCEEDED,
            run_attempt=2,
        ),
        AttemptRun(
            id=307,
            status="in_progress",
            conclusion=None,
            state=AttemptRunState.IN_FLIGHT,
            jobs=RunJobs.of([]),
            run_attempt=2,
        ),
    ],
    ids=["succeeded", "in flight"],
)
def test_a_run_re_run_on_github_with_no_failure_listed_rules_out(records, run):
    pushed = _pushed(_branch(), RepetitionRange(1, 1))

    failures = judge_slug(_histories((pushed, run)), records, MEASURED)

    (ruled_out,) = failures.ruled_out
    assert ruled_out.reasons == (RuleOutReason.RE_RUN_ON_GITHUB,)
    assert records.reads == []


def test_a_re_run_marking_a_run_re_run_on_github_is_ruled_out_not_unmatched(
    records,
):
    first = _pushed(_branch(), RepetitionRange(3, 3))
    re_run = ReRun(repetition=4, failed_repetition=3, failed_run_id=301)
    second = _pushed(
        _branch(attempt=2), RepetitionRange(4, 4), re_runs=(re_run,)
    )
    histories = _histories(
        (
            first,
            AttemptRun(
                id=301,
                status="completed",
                conclusion="success",
                state=AttemptRunState.GATE_PASSED,
                jobs=JobsNotRead.RUN_SUCCEEDED,
                run_attempt=2,
            ),
        ),
        (second, _run(308, second, {(MACOS, 4): "success"})),
    )

    failures = judge_slug(histories, records, MEASURED)

    (ruled_out,) = failures.ruled_out
    assert ruled_out.reasons == (RuleOutReason.RE_RUN_ON_GITHUB,)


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


def test_refusing_every_failure_reports_any_failure_as_ruling_out_unread(
    records,
):
    histories = _a_baseline_failure_on_macos(records)

    assert RefuseEveryFailure().reported(histories, records) == (
        FailuresReported(lines=(), rules_the_slug_out=True)
    )
    assert records.reads == []


def test_refusing_every_failure_reports_a_slug_without_one_as_pushable(
    records,
):
    pushed = _pushed(_branch(), RepetitionRange(1, 1))
    histories = _histories((pushed, _run(309, pushed, {(MACOS, 1): "success"})))

    assert RefuseEveryFailure().reported(histories, records) == (
        FailuresReported(lines=(), rules_the_slug_out=False)
    )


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

    reported = SetAsideOutsideMeasuredLanes(MEASURED).reported(
        histories, records
    )

    assert reported.rules_the_slug_out
    (ruled_out,) = (
        line for line in reported.lines if line.startswith("ruled out: ")
    )
    assert "run 301 repetition 3" in ruled_out


def test_setting_aside_reports_each_set_aside_and_the_runs_that_count(
    records,
):
    histories = _a_baseline_failure_on_macos(records)

    reported = SetAsideOutsideMeasuredLanes(MEASURED).reported(
        histories, records
    )

    assert not reported.rules_the_slug_out
    assert reported.lines[0].startswith("set aside: baseline rep 3, run 301")
    assert reported.lines[1:] == (
        "baseline runs that count: none",
        "baseline set-aside jobs: 31",
        "candidate runs that count: none",
        "candidate set-aside jobs: none",
    )
