import json
from dataclasses import dataclass

import pytest
from invoke import Context

from tasks import measure as measure_module
from tasks.measure import compare_ci as compare_ci_task
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.calibration_file import load_calibration_file
from tasks.shared.ci_timing.comparison import (
    ArmComparison,
    compare_arms,
    comparison_text,
)
from tasks.shared.ci_timing.comparison_pooled import compare_arms_pooled
from tasks.shared.ci_timing.comparison_report import arm_comparison_report
from tasks.shared.ci_timing.figures import FigureUnderTest
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    JobRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    RunEvent,
)
from tasks.shared.ci_timing.speed_classes import (
    RunnerSpeedClassification,
    UncalibratedClassification,
    classification_for,
)
from tasks.shared.ci_timing.stratum import Stratum
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.ci_timing.doubles import (
    NO_RUNNER_SPEED_LINE,
    job_record,
    lane_record,
    main_path,
    pull_request_path,
    run_record,
    runner_speed,
    saved_fixture_copy,
    task_record,
)

GOLDEN = REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/compare-ci-golden"
FIXTURE_CALIBRATION = (
    REPO_ROOT
    / "tests/unit/tasks/fixtures/ci-timing/runner-speed-calibration.toml"
)
UBUNTU_LABEL = "ubuntu-latest"
INTEGRATION = "Run integration tests (macos-latest)"
UNIT_MACOS = "Run unit tests (macos-latest)"
UNIT_UBUNTU = "Run unit tests (ubuntu-latest)"
CHECK_CLI = "Check cli"
INTEGRATION_LANE = "test:integration:tasks"
UNIT_LANE = "test:unit:tasks"
CLI_LANE = "test:unit:cli"
CARRIED_OVER = NotReported(reason=NotReportedReason.NO_CARRIED_OVER_ORIGIN)
NO_JOB_LOG = NotReported(reason=NotReportedReason.NO_JOB_LOG)


def _without_execution_time(job: JobRecord) -> JobRecord:
    return job.model_copy(update={"execution_seconds": CARRIED_OVER})


def _without_tasks(job: JobRecord) -> JobRecord:
    return job.model_copy(update={"tasks": NO_JOB_LOG})


def _without_lanes(job: JobRecord) -> JobRecord:
    return job.model_copy(update={"lanes": NO_JOB_LOG})


@dataclass(frozen=True, slots=True)
class _Variation:
    unit_macos_cpus: int | None = 3
    unit_macos_timed: bool = True
    unit_ubuntu_timed: bool = True
    unit_ubuntu_tasks: bool = True
    unit_ubuntu_lanes: bool = True
    unit_ubuntu_conclusion: JobConclusion = JobConclusion.SUCCESS
    ubuntu_jobs_ran: bool = True
    integration_step: str = "Run tests"
    integration_finished_in: bool = True
    integration_lane_cut_short: bool = False
    cli_lane_counted: bool = True
    path_reported: bool = True
    qualifying: bool = True


def _golden_run(
    run_id: int, arm: str, offset: int, variation: _Variation
) -> CiRunRecord:
    integration_tasks = [
        task_record(
            INTEGRATION_LANE,
            seconds=200.0 + 7 * offset
            if variation.integration_finished_in
            else None,
            crates=3 + offset,
            step=variation.integration_step,
            outcome=TaskOutcome.FAILED
            if variation.integration_lane_cut_short
            else TaskOutcome.SUCCEEDED,
        )
    ]
    integration = job_record(
        INTEGRATION,
        seconds=300.0 + 11 * offset,
        tasks=integration_tasks,
        lanes=()
        if variation.integration_lane_cut_short
        else (lane_record(INTEGRATION_LANE, 40 + offset),),
    )
    unit_macos = job_record(
        UNIT_MACOS,
        seconds=150.0 + 3 * offset,
        cpus=variation.unit_macos_cpus,
        tasks=(task_record(UNIT_LANE, seconds=90.0 + offset),),
        lanes=(lane_record(UNIT_LANE, 120),),
    )
    if not variation.unit_macos_timed:
        unit_macos = _without_execution_time(unit_macos)
    unit_ubuntu = job_record(
        UNIT_UBUNTU,
        seconds=180.0 + 5 * offset,
        os=OperatingSystem.UBUNTU,
        labels=(UBUNTU_LABEL,),
        cpus=(2, 4, None)[offset % 3],
        conclusion=variation.unit_ubuntu_conclusion,
        tasks=(
            task_record(UNIT_LANE, seconds=100.0 + 2 * offset, crates=offset),
            task_record(CLI_LANE, seconds=None if offset == 3 else 60.0),
        ),
        lanes=(
            lane_record(UNIT_LANE, 120 + offset),
            lane_record(
                CLI_LANE,
                30
                if variation.cli_lane_counted
                else NotReportedReason.NO_RUNNER_SUMMARY,
            ),
        ),
    )
    if not variation.unit_ubuntu_timed:
        unit_ubuntu = _without_execution_time(unit_ubuntu)
    if not variation.unit_ubuntu_tasks:
        unit_ubuntu = _without_tasks(unit_ubuntu)
    if not variation.unit_ubuntu_lanes:
        unit_ubuntu = _without_lanes(unit_ubuntu)
    check_cli = job_record(
        CHECK_CLI,
        seconds=50.0 + offset,
        os=OperatingSystem.UBUNTU,
        labels=(UBUNTU_LABEL,),
        cpus=4,
        conclusion=JobConclusion.SUCCESS
        if variation.ubuntu_jobs_ran
        else JobConclusion.CANCELLED,
    )
    ubuntu_jobs = (
        (unit_ubuntu, check_cli) if variation.ubuntu_jobs_ran else (check_cli,)
    )
    repetitions = (
        job_record(
            f"golden / {arm} / ubuntu / rep {offset + 1}",
            seconds=70.0 + offset,
            os=OperatingSystem.UBUNTU,
            labels=(UBUNTU_LABEL,),
            cpus=4,
            lanes=()
            if offset == 2
            else (lane_record(UNIT_LANE, 118 + offset),),
        ),
        job_record(
            f"golden / {arm} / macos / rep {offset + 1}",
            seconds=80.0 + offset,
            lanes=(lane_record(UNIT_LANE, 119 + offset),),
        ),
    )
    return run_record(
        run_id,
        integration,
        unit_macos,
        *ubuntu_jobs,
        *repetitions,
        critical_path=pull_request_path(
            400.0 + 13 * offset, jobs=(CHECK_CLI, INTEGRATION, UNIT_MACOS)
        )
        if variation.path_reported
        else pull_request_path(None),
        qualifying=variation.qualifying,
    )


BASELINE_VARIATIONS = (
    _Variation(path_reported=False),
    _Variation(unit_macos_cpus=5),
    _Variation(unit_macos_timed=False, unit_ubuntu_timed=False),
    _Variation(
        unit_macos_cpus=None,
        unit_ubuntu_tasks=False,
        integration_finished_in=False,
    ),
    _Variation(integration_lane_cut_short=True, unit_ubuntu_lanes=False),
    _Variation(qualifying=False),
)
CANDIDATE_VARIATIONS = (
    _Variation(unit_macos_cpus=5, cli_lane_counted=False),
    _Variation(unit_macos_timed=False, unit_ubuntu_timed=False),
    _Variation(path_reported=False, ubuntu_jobs_ran=False),
    _Variation(integration_step="Run more tests", unit_ubuntu_lanes=False),
    _Variation(
        unit_macos_cpus=None,
        unit_ubuntu_conclusion=JobConclusion.CANCELLED,
    ),
)


def golden_records() -> tuple[list[CiRunRecord], list[CiRunRecord]]:
    baseline = [
        _golden_run(101 + offset, "baseline", offset, variation)
        for offset, variation in enumerate(BASELINE_VARIATIONS)
    ]
    candidate = [
        _golden_run(201 + offset, "candidate", offset, variation)
        for offset, variation in enumerate(CANDIDATE_VARIATIONS)
    ]
    return baseline, candidate


RECORD_COMPARISONS = {
    "macos": (
        Stratum(os=OperatingSystem.MACOS, cpus=3),
        f"job:{INTEGRATION}",
    ),
    "ubuntu": (
        Stratum(os=OperatingSystem.UBUNTU, cpus=None),
        "job:golden / ubuntu",
    ),
}


def _uncalibrated(stratum: Stratum) -> RunnerSpeedClassification:
    del stratum
    return UncalibratedClassification()


def _fixture_classification(stratum: Stratum) -> RunnerSpeedClassification:
    return classification_for(
        stratum, load_calibration_file(FIXTURE_CALIBRATION)
    )


RECORD_GOLDENS = {
    "macos": ("macos", _uncalibrated),
    "ubuntu": ("ubuntu", _uncalibrated),
    "ubuntu-calibrated": ("ubuntu", _fixture_classification),
}


def golden_comparison(name: str) -> ArmComparison:
    stratum_name, classification = RECORD_GOLDENS[name]
    stratum, figure = RECORD_COMPARISONS[stratum_name]
    baseline, candidate = golden_records()
    return compare_arms(
        baseline,
        candidate,
        stratum,
        FigureUnderTest.parse(figure),
        qualifying_only=True,
        classification=classification,
    )


class TestRecordLevelGolden:
    @pytest.mark.parametrize("name", sorted(RECORD_GOLDENS))
    def test_the_comparison_document_is_unchanged(self, name):
        expected = GOLDEN / f"records-{name}.json"

        assert comparison_text(golden_comparison(name)) == expected.read_text()

    @pytest.mark.parametrize("name", sorted(RECORD_GOLDENS))
    def test_the_comparison_report_is_unchanged(self, name):
        expected = GOLDEN / f"records-{name}.txt"

        assert (
            arm_comparison_report(golden_comparison(name))
            == expected.read_text()
        )


POOLED_WARNING = (
    "pooled across speed classes: runner speed is not judged, so the "
    "verdict may have been decided by the runner draw"
)


class TestPooledRecordLevelGolden:
    @pytest.mark.parametrize("stratum_name", sorted(RECORD_COMPARISONS))
    def test_the_pooled_document_is_unchanged(self, stratum_name):
        stratum, figure = RECORD_COMPARISONS[stratum_name]
        baseline, candidate = golden_records()

        comparison = compare_arms_pooled(
            baseline,
            candidate,
            stratum,
            FigureUnderTest.parse(figure),
            qualifying_only=True,
        )

        expected = GOLDEN / f"pooled-records-{stratum_name}.json"
        assert comparison_text(comparison) == expected.read_text()

    @pytest.mark.parametrize("stratum_name", sorted(RECORD_COMPARISONS))
    def test_the_pooled_report_is_unchanged(self, stratum_name):
        stratum, figure = RECORD_COMPARISONS[stratum_name]
        baseline, candidate = golden_records()

        comparison = compare_arms_pooled(
            baseline,
            candidate,
            stratum,
            FigureUnderTest.parse(figure),
            qualifying_only=True,
        )

        expected = GOLDEN / f"pooled-records-{stratum_name}.txt"
        assert arm_comparison_report(comparison) == expected.read_text()


class TestTaskLevelGolden:
    @pytest.fixture(autouse=True)
    def fixture_calibration(self, monkeypatch):
        monkeypatch.setattr(
            measure_module, "RUNNER_SPEED_CALIBRATION_FILE", FIXTURE_CALIBRATION
        )

    @pytest.fixture
    def copies(self, tmp_path):
        root = tmp_path / "copies"
        saved_fixture_copy("main", root)
        saved_fixture_copy("pull-request", root)
        return root

    def _compare(self, copies, **arguments) -> None:
        compare_ci_task(
            Context(),
            baseline=["48501144593/1"],
            candidate=["49881498629/1"],
            os="ubuntu",
            figure="job:CI passed",
            copies=str(copies),
            offline=True,
            **arguments,
        )

    def test_the_report_is_unchanged(self, copies, capsys):
        self._compare(copies)

        out = capsys.readouterr().out
        assert out.splitlines()[-1].startswith("Verdict: ")
        assert out == (GOLDEN / "copies-ubuntu.txt").read_text()

    def test_the_comparison_document_is_unchanged(self, copies, capsys):
        self._compare(copies, json=True)

        out = capsys.readouterr().out
        assert out == (GOLDEN / "copies-ubuntu.json").read_text()

    def test_the_pooled_report_is_unchanged(self, copies, capsys):
        self._compare(copies, pooled_stratum=True)

        out = capsys.readouterr().out
        assert out.splitlines()[0] == POOLED_WARNING
        assert out == (GOLDEN / "pooled-copies-ubuntu.txt").read_text()

    def test_the_pooled_document_is_unchanged(self, copies, capsys):
        self._compare(copies, pooled_stratum=True, json=True)

        out = capsys.readouterr().out
        assert out == (GOLDEN / "pooled-copies-ubuntu.json").read_text()


FAST_ALL_CORE = 1.0
SLOW_ALL_CORE = 1.35


def _main_run(run_id: int, speed, seconds: float) -> CiRunRecord:
    return run_record(
        run_id,
        job_record(
            UNIT_UBUNTU,
            seconds=seconds,
            os=OperatingSystem.UBUNTU,
            labels=(UBUNTU_LABEL,),
            speed=speed,
        ),
        event=RunEvent.PUSH,
        critical_path=main_path(),
    )


def _before_merge() -> list[CiRunRecord]:
    return [
        *(_main_run(300 + n, NO_RUNNER_SPEED_LINE, 400.0) for n in range(3)),
        *(
            _main_run(310 + n, runner_speed(FAST_ALL_CORE), 180.0 + n)
            for n in range(6)
        ),
        *(
            _main_run(320 + n, runner_speed(SLOW_ALL_CORE), 260.0 + n)
            for n in range(3)
        ),
    ]


def _after_merge() -> list[CiRunRecord]:
    return [
        *(
            _main_run(410 + n, runner_speed(FAST_ALL_CORE), 180.0 + n)
            for n in range(6)
        ),
        *(
            _main_run(420 + n, runner_speed(SLOW_ALL_CORE), 260.0 + n)
            for n in range(6)
        ),
    ]


class TestPostMergeTaskLevelGolden:
    @pytest.fixture(autouse=True)
    def saved_main_runs(self, monkeypatch):
        monkeypatch.setattr(
            measure_module, "RUNNER_SPEED_CALIBRATION_FILE", FIXTURE_CALIBRATION
        )
        records = {
            f"{record.run_id}/{record.attempt}": record
            for record in (*_before_merge(), *_after_merge())
        }

        def saved_record(repository, reference, *arguments, **keywords):
            del repository, arguments, keywords
            return records[str(reference)]

        monkeypatch.setattr(measure_module, "record_for", saved_record)

    def _compare(self, tmp_path, **arguments) -> None:
        compare_ci_task(
            Context(),
            baseline=[f"{r.run_id}/{r.attempt}" for r in _before_merge()],
            candidate=[f"{r.run_id}/{r.attempt}" for r in _after_merge()],
            os="ubuntu",
            figure=f"job:{UNIT_UBUNTU}",
            copies=str(tmp_path),
            offline=True,
            **arguments,
        )

    def test_the_two_class_report_is_unchanged(self, tmp_path, capsys):
        self._compare(tmp_path)

        out = capsys.readouterr().out
        assert out == (GOLDEN / "post-merge-two-classes.txt").read_text()

    def test_the_two_class_document_is_unchanged(self, tmp_path, capsys):
        self._compare(tmp_path, json=True)

        out = capsys.readouterr().out
        assert out == (GOLDEN / "post-merge-two-classes.json").read_text()


SLUG = "release-guard"
SLUG_LANE = f"test:integration:{SLUG}"
DESIGN_AUTOMATION = "test:integration:design-automation"
SET_ASIDE_ID = 4002
REPETITION_FIGURE = f"job:{SLUG} / {UBUNTU_LABEL}"


def _repetition(
    arm: str, repetition: int, seconds: float, job_id: int
) -> JobRecord:
    return job_record(
        f"{SLUG} / {arm} / {UBUNTU_LABEL} / rep {repetition}",
        seconds=seconds,
        os=OperatingSystem.UBUNTU,
        labels=(UBUNTU_LABEL,),
        cpus=4,
        job_id=job_id,
        tasks=(task_record(SLUG_LANE, seconds=seconds - 20.0),),
        lanes=(lane_record(SLUG_LANE, 40),),
    )


def _cut_short_repetition(arm: str, repetition: int, job_id: int) -> JobRecord:
    return job_record(
        f"{SLUG} / {arm} / {UBUNTU_LABEL} / rep {repetition}",
        seconds=95.0,
        os=OperatingSystem.UBUNTU,
        labels=(UBUNTU_LABEL,),
        cpus=4,
        job_id=job_id,
        conclusion=JobConclusion.FAILURE,
        tasks=(
            task_record(SLUG_LANE, seconds=70.0),
            task_record(DESIGN_AUTOMATION, outcome=TaskOutcome.FAILED),
        ),
    )


def _experiment_run(
    run_id: int, arm: str, attempt: int, repetitions: list[JobRecord]
) -> CiRunRecord:
    return run_record(
        run_id,
        job_record(
            f"{SLUG} / {arm} / gate / attempt {attempt}",
            seconds=5.0,
            os=OperatingSystem.UBUNTU,
            labels=(UBUNTU_LABEL,),
            cpus=4,
            job_id=run_id * 10,
        ),
        *repetitions,
    )


def _set_aside_baseline() -> list[CiRunRecord]:
    return [
        _experiment_run(
            100,
            "baseline",
            1,
            [
                _repetition("baseline", 1, 80.0, 4001),
                _cut_short_repetition("baseline", 2, SET_ASIDE_ID),
                _repetition("baseline", 3, 82.0, 4003),
                _repetition("baseline", 4, 79.0, 4004),
                _repetition("baseline", 5, 81.0, 4005),
            ],
        ),
        _experiment_run(
            101,
            "baseline",
            2,
            [
                _repetition("baseline", 6, 83.0, 4011),
                _repetition("baseline", 7, 80.0, 4012),
            ],
        ),
    ]


def _set_aside_candidate() -> list[CiRunRecord]:
    return [
        _experiment_run(
            200,
            "candidate",
            1,
            [
                _repetition("candidate", n, 70.0 + n % 3, 5000 + n)
                for n in range(1, 6)
            ],
        ),
        _experiment_run(
            201,
            "candidate",
            2,
            [
                _repetition("candidate", n, 71.0 + n % 2, 5000 + n)
                for n in range(6, 8)
            ],
        ),
    ]


class TestSetAsideTaskLevelGolden:
    @pytest.fixture(autouse=True)
    def experiment_runs(self, monkeypatch):
        monkeypatch.setattr(
            measure_module, "RUNNER_SPEED_CALIBRATION_FILE", FIXTURE_CALIBRATION
        )
        records = {
            record.reference: record
            for record in (*_set_aside_baseline(), *_set_aside_candidate())
        }

        def saved_record(repository, reference, *arguments, **keywords):
            del repository, arguments, keywords
            return records[str(reference)]

        monkeypatch.setattr(measure_module, "record_for", saved_record)

    def _compare(self, tmp_path, **arguments) -> None:
        compare_ci_task(
            Context(),
            baseline=[run.reference for run in _set_aside_baseline()],
            candidate=[run.reference for run in _set_aside_candidate()],
            os="ubuntu",
            figure=REPETITION_FIGURE,
            copies=str(tmp_path),
            offline=True,
            **arguments,
        )

    def test_the_set_aside_report_is_unchanged(self, tmp_path, capsys):
        self._compare(tmp_path, set_aside=[str(SET_ASIDE_ID)])

        out = capsys.readouterr().out
        assert out == (GOLDEN / "set-aside-ubuntu.txt").read_text()

    def test_the_set_aside_document_is_unchanged(self, tmp_path, capsys):
        self._compare(tmp_path, set_aside=[str(SET_ASIDE_ID)], json=True)

        out = capsys.readouterr().out
        assert out == (GOLDEN / "set-aside-ubuntu.json").read_text()

    def test_without_the_flag_the_repetition_is_compared(
        self, tmp_path, capsys
    ):
        self._compare(tmp_path)
        report = capsys.readouterr().out
        self._compare(tmp_path, json=True)
        without = json.loads(capsys.readouterr().out)
        self._compare(tmp_path, set_aside=[str(SET_ASIDE_ID)], json=True)
        with_it = json.loads(capsys.readouterr().out)

        assert "set aside by ci-experiment:push" not in report
        assert (
            f"  baseline 100/1 lane:{SLUG} / {UBUNTU_LABEL}/{SLUG_LANE}: "
            "the run does not report the value, as a task failed in the job "
            "before the lane printed its summary "
            f"({SLUG} / baseline / {UBUNTU_LABEL} / rep 2)\n"
        ) in report
        assert _baseline_values(without) == _baseline_values(with_it) + 1


def _baseline_values(document: dict) -> int:
    [speed_class] = document["judgement"]["speed_classes"]
    [spread] = [
        spread
        for spread in speed_class["spreads"]
        if spread["figure"] == REPETITION_FIGURE
    ]
    return spread["baseline"]["values"]
