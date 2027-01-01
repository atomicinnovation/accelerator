from datetime import UTC, datetime

import pytest

from tasks.ci_experiment.api_requests import (
    ApiRequestFile,
    ApiRequestLimitReachedError,
    ApiRequestRecord,
)
from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.gate_job import gate_job_name
from tasks.ci_experiment.recorded_repetitions import (
    RepetitionOnOs,
    RepetitionRecordsUnreachableError,
    RepetitionRecordsUnreadableError,
)
from tasks.ci_experiment.refusals import (
    ChangeRequiredError,
    TransientRefusalError,
)
from tasks.ci_experiment.repetition_job import repetition_job_name
from tasks.ci_experiment.repetition_records import (
    CalibrationUnreadableError,
    RepetitionRecordReader,
    ReservedTransport,
    SignaturesUnreadableError,
    live_repetition_records,
    live_speed_classification,
)
from tasks.ci_experiment.run_plan import (
    EXPERIMENT_WORKFLOW_PATH,
    ExperimentRunPlan,
)
from tasks.ci_experiment.workflow import Workflow
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import ApiRequestError
from tasks.shared.ci_timing.log_archive import sanitised_job_name
from tasks.shared.ci_timing.record import Reported
from tasks.shared.ci_timing.stratum import Stratum
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.ci_experiment.push_world import generated_workflow
from tests.unit.tasks.shared.ci_timing.doubles import (
    HEAD_SHA,
    REPOSITORY,
    SIGNATURES,
    FixtureRun,
    RecordedTransport,
    api_job,
    attempt_endpoint,
    checkout_log,
    probe_log,
)

BRANCH = ExperimentBranch("aa-check-cli", Arm.BASELINE, 1)
RUN_ID = 4001
OS = "ubuntu-latest"
NOW = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)


def _workflow() -> str:
    return generated_workflow(BRANCH, 1, 2)


def _plan() -> ExperimentRunPlan:
    return ExperimentRunPlan.of(Workflow.load(_workflow()))


def _settled_run(
    figures: tuple[float, ...] = (1.0, 1.6), attempt: int = 1
) -> FixtureRun:
    names = [repetition_job_name(BRANCH, OS, n) for n in (1, 2)]
    gate = gate_job_name(BRANCH)
    return FixtureRun(
        run_id=RUN_ID,
        attempt=attempt,
        event="push",
        workflow_path=EXPERIMENT_WORKFLOW_PATH,
        pages=(
            (
                api_job(1, gate),
                *(api_job(2 + i, name) for i, name in enumerate(names)),
            ),
        ),
        archives={
            each: {
                f"0_{sanitised_job_name(gate)}.txt": checkout_log(),
                **{
                    f"{1 + i}_{sanitised_job_name(name)}.txt": checkout_log()
                    + probe_log(figure)
                    for i, (name, figure) in enumerate(
                        zip(names, figures, strict=True)
                    )
                },
            }
            for each in range(1, attempt + 1)
        },
        workflows={HEAD_SHA: _workflow().encode()},
    )


def _record(tmp_path, limit: int = 1000) -> ApiRequestRecord:
    return ApiRequestRecord(
        ApiRequestFile(tmp_path / "api-requests.json"),
        limit=limit,
        now=lambda: NOW,
    )


def _repetition_records(
    tmp_path, transport, record: ApiRequestRecord | None = None
) -> RepetitionRecordReader:
    return RepetitionRecordReader(
        REPOSITORY,
        ReservedTransport(record or _record(tmp_path), transport),
        CopySource(tmp_path / "ci", writable=True),
        SIGNATURES,
    )


def _all_core(job) -> float:
    assert isinstance(job.runner_speed, Reported)
    [part] = job.runner_speed.value.parts
    return part.figure_seconds


def test_a_settled_run_gives_each_repetition_job_by_os_and_number(tmp_path):
    records = _repetition_records(tmp_path, _settled_run().transport())

    jobs = records.repetition_jobs(BRANCH, _plan(), RUN_ID)

    assert set(jobs) == {RepetitionOnOs(OS, 1), RepetitionOnOs(OS, 2)}
    assert _all_core(jobs[RepetitionOnOs(OS, 1)].job) == 1.0
    assert _all_core(jobs[RepetitionOnOs(OS, 2)].job) == 1.6


@pytest.mark.parametrize("attempt", [1, 2])
def test_each_repetition_job_is_given_with_the_attempt_of_its_run(
    tmp_path, attempt
):
    records = _repetition_records(
        tmp_path, _settled_run(attempt=attempt).transport()
    )

    jobs = records.repetition_jobs(BRANCH, _plan(), RUN_ID)

    assert {job.run_attempt for job in jobs.values()} == {attempt}
    assert jobs[RepetitionOnOs(OS, 2)].job.job_id == 3


def test_every_request_is_reserved_against_the_harness_record(tmp_path):
    transport = _settled_run().transport()
    record = _record(tmp_path)

    _repetition_records(tmp_path, transport, record).repetition_jobs(
        BRANCH, _plan(), RUN_ID
    )

    assert record.count() == len(transport.requests) > 0


def test_a_saved_copy_of_a_settled_run_is_never_fetched_again(tmp_path):
    _repetition_records(tmp_path, _settled_run().transport()).repetition_jobs(
        BRANCH, _plan(), RUN_ID
    )
    transport = RecordedTransport()

    jobs = _repetition_records(tmp_path, transport).repetition_jobs(
        BRANCH, _plan(), RUN_ID
    )

    assert transport.requests == []
    assert len(jobs) == 2


def test_the_hours_limit_stops_the_read_before_its_next_request(tmp_path):
    transport = _settled_run().transport()
    record = _record(tmp_path, limit=2)

    with pytest.raises(ApiRequestLimitReachedError):
        _repetition_records(tmp_path, transport, record).repetition_jobs(
            BRANCH, _plan(), RUN_ID
        )

    assert len(transport.requests) == 2


def test_a_github_read_that_fails_is_a_transient_refusal(tmp_path):
    transport = RecordedTransport()
    transport.answer(
        f"repos/{REPOSITORY}/actions/runs/{RUN_ID}",
        b'{"run_attempt": 1}',
    )
    transport.answer(
        attempt_endpoint(1, REPOSITORY, RUN_ID),
        ApiRequestError("attempt", "gh: Bad Gateway (HTTP 502)"),
    )

    with pytest.raises(RepetitionRecordsUnreachableError) as refused:
        _repetition_records(tmp_path, transport).repetition_jobs(
            BRANCH, _plan(), RUN_ID
        )

    assert isinstance(refused.value, TransientRefusalError)
    assert f"run {RUN_ID}" in str(refused.value)


def test_a_malformed_signatures_file_refuses_by_name(tmp_path):
    signatures = tmp_path / "signatures.toml"
    signatures.write_text("not = [toml")

    with pytest.raises(SignaturesUnreadableError) as refused:
        live_repetition_records(
            REPOSITORY,
            _record(tmp_path),
            signatures_file=signatures,
            copies_root=tmp_path / "ci",
        )

    assert isinstance(refused.value, ChangeRequiredError)
    assert str(signatures) in str(refused.value)


FIXTURE_CALIBRATION = (
    REPO_ROOT
    / "tests/unit/tasks/fixtures/ci-timing/runner-speed-calibration.toml"
)


def test_a_calibration_file_classifies_its_strata_and_no_others():
    classification = live_speed_classification(FIXTURE_CALIBRATION)

    calibrated = classification(Stratum.of_runner_os("ubuntu-latest"))
    assert calibrated.calibration is not None
    assert calibrated.calibration.path.endswith("runner-speed-calibration.toml")
    assert classification(Stratum.of_runner_os("macos-latest")).calibration is (
        None
    )


def test_an_unreadable_calibration_file_refuses_by_name(tmp_path):
    calibration = tmp_path / "calibration.toml"
    calibration.write_text("format_version = 9\n")

    with pytest.raises(CalibrationUnreadableError) as refused:
        live_speed_classification(calibration)

    assert isinstance(refused.value, ChangeRequiredError)
    assert "calibration.toml" in str(refused.value)


def test_a_saved_copy_that_cannot_be_read_needs_a_change(tmp_path):
    _repetition_records(tmp_path, _settled_run().transport()).repetition_jobs(
        BRANCH, _plan(), RUN_ID
    )
    (tmp_path / "ci" / str(RUN_ID) / "attempt-1" / "attempt.json").write_text(
        "not json"
    )

    with pytest.raises(RepetitionRecordsUnreadableError) as refused:
        _repetition_records(tmp_path, RecordedTransport()).repetition_jobs(
            BRANCH, _plan(), RUN_ID
        )

    assert isinstance(refused.value, ChangeRequiredError)
    assert f"run {RUN_ID}" in str(refused.value)
