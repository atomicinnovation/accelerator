import json
from datetime import UTC, datetime

import pytest

from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing.errors import (
    UnknownApiValueError,
    UnreadableCiRecordError,
)
from tasks.shared.ci_timing.record import (
    CargoBuild,
    CiRunRecord,
    CriticalPath,
    ExecutedTest,
    FailingTask,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    LaneRecord,
    NonQualifyingKind,
    NonQualifyingReason,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    ProbeDidNotMeasure,
    ProbePartFigure,
    PullRequestCriticalPath,
    Qualification,
    Reading,
    Reported,
    RunEvent,
    RunnerSpeed,
    RustCache,
    RustCacheRestore,
    SignaturesSource,
    StepRecord,
    TaskRecord,
    Unmatched,
    api_value,
    parse_record,
    record_text,
    write_record,
)
from tasks.shared.ci_timing.workflow_commit import WorkflowCommitSource
from tasks.shared.paths import REPO_ROOT

EXAMPLE = REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/record-example.json"
STALE_INTEGRATION_KEY = (
    "v0-rust-test-integration-Darwin-arm64-e4753c4d-b9c20090"
)


def example_record() -> CiRunRecord:
    return CiRunRecord(
        repository="atomicinnovation/accelerator",
        run_id=49881498629,
        attempt=1,
        workflow_path=".github/workflows/main.yml",
        workflow_commit="f5eb83afb5397c85ec7d6652f05bb9d11f2eb2d6",
        workflow_commit_source=WorkflowCommitSource.MERGE_COMMIT,
        head_sha="bc81a3e86374322468e5ec44e01ee990f8dae193",
        event=RunEvent.PULL_REQUEST,
        created_at=datetime(2026, 12, 16, 19, 12, 47, tzinfo=UTC),
        attempt_started_at=datetime(2026, 12, 16, 19, 12, 47, tzinfo=UTC),
        conclusion=Reported(value=JobConclusion.SUCCESS),
        critical_path=PullRequestCriticalPath(
            path=Reported(
                value=CriticalPath(
                    jobs=("Run integration tests (macos-latest)", "CI passed"),
                    execution_seconds=2002.0,
                    runner_queue_seconds=306.0,
                    lock_wait_seconds=0.0,
                )
            ),
            wall_to_ci_passed_seconds=Reported(value=2317.0),
        ),
        qualification=Qualification(
            qualifying=False,
            reasons=(
                NonQualifyingReason(
                    kind=NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE,
                    job="Check measurement harness",
                ),
            ),
        ),
        signatures=SignaturesSource(
            path="tasks/shared/ci_timing/failure_signatures.toml",
            sha256=(
                "73ac2627d36f844fea8dd3b67a8da4988b352ba1af8e70ec942dcdd4b0a45153"
            ),
        ),
        jobs=(
            JobRecord(
                job_id=153718138276,
                name="Run integration tests (macos-latest)",
                os=Reported(value=OperatingSystem.MACOS),
                runner_labels=("macos-latest",),
                cpu_count=Reported(value=3),
                runner_speed=Reported(
                    value=RunnerSpeed(
                        parts=(
                            ProbePartFigure(
                                part=ProbePart.ALL_CORE,
                                figure_seconds=0.5103,
                                lowest_seconds=0.4471,
                                highest_seconds=0.5615,
                            ),
                        )
                    )
                ),
                queue_seconds=Reported(value=4.0),
                queue_split=None,
                execution_seconds=Reported(value=1998.0),
                conclusion=Reported(value=JobConclusion.SUCCESS),
                steps=(
                    StepRecord(
                        name="Set up job",
                        command=NotReported(
                            reason=NotReportedReason.GITHUB_SUPPLIED_STEP
                        ),
                        execution_seconds=Reported(value=4.0),
                    ),
                    StepRecord(
                        name="Run integration tests",
                        command=Reported(value="mise run test:integration"),
                        execution_seconds=Reported(value=1877.0),
                    ),
                ),
                tasks=Reported(
                    value=(
                        TaskRecord(
                            name="build:cli:dev",
                            step="Run integration tests",
                            finished_in_seconds=Reported(value=573.1),
                            outcome=TaskOutcome.SUCCEEDED,
                            third_party_crates=268,
                            cargo_builds=(
                                CargoBuild(
                                    profile="dev",
                                    seconds=561.0,
                                    workspace_crates=("kernel", "accelerator"),
                                ),
                            ),
                        ),
                        TaskRecord(
                            name="deps:install:python",
                            step="Report the runner's CPU counts",
                            finished_in_seconds=NotReported(
                                reason=NotReportedReason.NO_FINISHED_IN_LINE
                            ),
                            outcome=TaskOutcome.SUCCEEDED,
                            third_party_crates=0,
                            cargo_builds=(),
                        ),
                    )
                ),
                lanes=Reported(
                    value=(
                        LaneRecord(
                            leaf="test:integration:fixture-size",
                            identities=Reported(
                                value=(
                                    ExecutedTest(
                                        pass_label=None,
                                        name="test:integration:fixture-size",
                                    ),
                                )
                            ),
                            count=Reported(value=1),
                            runner_reported_run=Reported(value=1),
                        ),
                        LaneRecord(
                            leaf="test:integration:visualiser",
                            identities=NotReported(
                                reason=NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
                            ),
                            count=Reported(value=164),
                            runner_reported_run=Reported(value=164),
                        ),
                    )
                ),
                rust_cache=Reported(
                    value=RustCache(
                        restores=(
                            RustCacheRestore(
                                key=STALE_INTEGRATION_KEY,
                                restored_from=STALE_INTEGRATION_KEY,
                                full_match=True,
                            ),
                        ),
                        saved=False,
                    )
                ),
                failure=None,
            ),
            JobRecord(
                job_id=153718140510,
                name="Check measurement harness",
                os=NotReported(reason=NotReportedReason.NO_OS_LABEL),
                runner_labels=(),
                cpu_count=NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN),
                runner_speed=NotReported(
                    reason=NotReportedReason.JOB_DID_NOT_RUN
                ),
                queue_seconds=NotReported(
                    reason=NotReportedReason.JOB_DID_NOT_RUN
                ),
                queue_split=None,
                execution_seconds=NotReported(
                    reason=NotReportedReason.JOB_DID_NOT_RUN
                ),
                conclusion=Reported(value=JobConclusion.SKIPPED),
                steps=(),
                tasks=NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN),
                lanes=NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN),
                rust_cache=NotReported(
                    reason=NotReportedReason.JOB_DID_NOT_RUN
                ),
                failure=None,
            ),
        ),
    )


def test_a_record_round_trips_through_its_text():
    record = example_record()

    assert parse_record(record_text(record), source=EXAMPLE) == record


def test_a_probe_that_did_not_measure_round_trips_with_its_why():
    record = example_record()
    [first, *rest] = record.jobs
    unmeasured = first.model_copy(
        update={"runner_speed": ProbeDidNotMeasure(why="timed out after 60 s")}
    )
    record = record.model_copy(update={"jobs": (unmeasured, *rest)})

    assert parse_record(record_text(record), source=EXAMPLE) == record


def test_the_text_matches_the_committed_example_key_for_key():
    assert record_text(example_record()) == EXAMPLE.read_text()


def test_a_run_is_referred_to_by_its_id_and_attempt():
    record = example_record().model_copy(update={"attempt": 2})

    assert record.reference == "49881498629/2"


def test_the_record_is_at_schema_version_3():
    assert example_record().schema_version == 3


@pytest.mark.parametrize("version", [1, 2, 4])
def test_any_other_schema_version_is_unreadable_naming_the_file(
    tmp_path, version
):
    document = json.loads(record_text(example_record()))
    document["schema_version"] = version
    source = tmp_path / "record.json"

    with pytest.raises(UnreadableCiRecordError, match=str(source)):
        parse_record(json.dumps(document), source=source)


def test_a_record_is_written_whole_creating_its_directory(tmp_path):
    path = tmp_path / "ci" / "7" / "attempt-1" / "record.json"

    write_record(example_record(), path)

    assert path.read_text() == record_text(example_record())
    assert [p.name for p in path.parent.iterdir()] == ["record.json"]


def test_a_reading_is_reported_or_not_reported_with_its_reason():
    assert Reported(value=3).standing == "reported"
    assert NotReported(reason=NotReportedReason.NO_CPU_COUNT_LINE).standing == (
        "not reported"
    )


@pytest.mark.parametrize(
    "conclusion",
    [
        "success",
        "failure",
        "cancelled",
        "skipped",
        "neutral",
        "timed_out",
        "action_required",
        "stale",
        "startup_failure",
    ],
)
def test_every_documented_conclusion_is_read(conclusion):
    assert api_value(JobConclusion, "conclusion", conclusion) == conclusion


def test_an_unknown_api_value_names_the_field_and_the_value():
    with pytest.raises(UnknownApiValueError, match=r"conclusion.*'exploded'"):
        api_value(JobConclusion, "conclusion", "exploded")


def test_a_missing_api_value_is_unknown():
    with pytest.raises(UnknownApiValueError, match=r"event.*None"):
        api_value(RunEvent, "event", None)


@pytest.mark.parametrize(
    "event", ["pull_request", "push", "workflow_dispatch", "schedule"]
)
def test_documented_events_are_read(event):
    assert api_value(RunEvent, "event", event) == event


def _job_concluding(conclusion: Reading[JobConclusion]) -> JobRecord:
    return (
        example_record().jobs[0].model_copy(update={"conclusion": conclusion})
    )


def test_a_job_that_succeeded_is_green():
    assert _job_concluding(Reported(value=JobConclusion.SUCCESS)).green


@pytest.mark.parametrize(
    "conclusion",
    [
        Reported(value=JobConclusion.FAILURE),
        Reported(value=JobConclusion.CANCELLED),
        Reported(value=JobConclusion.SKIPPED),
        Reported(value=JobConclusion.TIMED_OUT),
        NotReported(reason=NotReportedReason.AWAITING_APPROVAL),
    ],
    ids=["failure", "cancelled", "skipped", "timed out", "awaiting approval"],
)
def test_a_job_that_did_not_succeed_is_not_green(conclusion):
    assert not _job_concluding(conclusion).green


ENTRYPOINT = "test:integration:entrypoint"
LINT = "lint:cli:check"
ENTRYPOINT_TEST = Reported(
    value="tests/integration/entrypoint/test_accelerator_entrypoint.py"
    "::test_concurrent_cold_cache_slow_downloader_all_succeed"
)
NO_TEST_NAMED = NotReported(reason=NotReportedReason.NO_FAILING_TEST_NAMED)
UNMATCHED = Unmatched(error_lines=(), lines_before=())


def _attribution(
    task: str | None,
    test: Reading[str] | None,
    failing_tasks: tuple[FailingTask, ...],
) -> FailureAttribution:
    return FailureAttribution(
        step=Reported(value="Run integration tests"),
        task=task,
        test=test,
        failing_tasks=failing_tasks,
        cause=UNMATCHED,
    )


@pytest.mark.parametrize(
    ("task", "test"),
    [(LINT, ENTRYPOINT_TEST), (ENTRYPOINT, NO_TEST_NAMED)],
    ids=["another task", "another test"],
)
def test_an_attribution_disagreeing_with_its_first_failing_task_is_refused(
    task, test
):
    with pytest.raises(ValueError, match="first failing task"):
        _attribution(
            task,
            test,
            (FailingTask(task=ENTRYPOINT, test=ENTRYPOINT_TEST),),
        )


def test_an_attribution_naming_a_task_with_no_failing_tasks_is_refused():
    with pytest.raises(ValueError, match="no failing task"):
        _attribution(ENTRYPOINT, ENTRYPOINT_TEST, ())


def test_an_attribution_naming_failing_tasks_with_no_task_is_refused():
    with pytest.raises(ValueError, match="names no task"):
        _attribution(
            None, None, (FailingTask(task=ENTRYPOINT, test=ENTRYPOINT_TEST),)
        )


def test_a_record_naming_failing_tasks_round_trips():
    record = example_record()
    [first, *rest] = record.jobs
    failed = first.model_copy(
        update={
            "conclusion": Reported[JobConclusion](value=JobConclusion.FAILURE),
            "failure": Reported[FailureAttribution](
                value=_attribution(
                    ENTRYPOINT,
                    NO_TEST_NAMED,
                    (
                        FailingTask(task=ENTRYPOINT, test=NO_TEST_NAMED),
                        FailingTask(task=LINT, test=None),
                    ),
                )
            ),
        }
    )
    record = record.model_copy(update={"jobs": (failed, *rest)})

    assert parse_record(record_text(record), source=EXAMPLE) == record
