import dataclasses
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

import pytest
from pydantic import ValidationError

from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing.calibration_file import EntryClass, Span
from tasks.shared.ci_timing.comparison import (
    COMPARISON_DOCUMENT_VERSION,
    MINIMUM_RUNS_PER_ARM,
    Arm,
    ArmComparison,
    ClassVerdict,
    ExactSpread,
    FailingTask,
    FigureSpread,
    LeftOut,
    NotJudged,
    PerSpeedClassJudgement,
    PooledJudgement,
    Regression,
    RegressionKind,
    SpeedClassComparison,
    Spread,
    Verdict,
    compare_arms,
    comparison_text,
    exact_spread,
    overall_verdict,
)
from tasks.shared.ci_timing.comparison_pooled import compare_arms_pooled
from tasks.shared.ci_timing.errors import (
    AmbiguousFigureError,
    CriticalPathStratumError,
    IncomparableCriticalPathsError,
    InvalidStratumError,
    MisplacedRepetitionError,
    RepeatedRunError,
    UnknownFigureError,
)
from tasks.shared.ci_timing.figures import (
    CriticalPathFigure,
    FigureUnderTest,
    FigureUnit,
    JobFigure,
    TaskFigure,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    JobRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
    RunCriticalPath,
    RunEvent,
)
from tasks.shared.ci_timing.set_aside import SetAsideJobs
from tasks.shared.ci_timing.speed_classes import (
    CalibrationSource,
    NearestSpan,
    NotCalibratedFor,
    NotPlaceable,
    RunnerSpeedClassification,
    SpeedLeftOutReason,
    SpeedNotReported,
    UncalibratedClassification,
)
from tasks.shared.ci_timing.stratum import Stratum
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.ci_timing.doubles import (
    NO_RUNNER_SPEED_LINE,
    job_record,
    lane_record,
    mac_vm_job_record,
    main_path,
    pull_request_path,
    run_record,
    runner_speed,
    task_record,
)
from tests.unit.tasks.shared.ci_timing.speed_class_doubles import (
    FAST,
    SLOW,
    SOURCE,
    fast_and_slow,
    fast_and_slow_entry,
)

EXAMPLE = (
    REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/comparison-example.json"
)
INTEGRATION = "Run integration tests (macos-latest)"
UNIT_MACOS = "Run unit tests (macos-latest)"
UNIT_UBUNTU = "Run unit tests (ubuntu-latest)"
CHECK_CLI = "Check cli"
MACOS_ON_3 = Stratum(os=OperatingSystem.MACOS, cpus=3)
UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)
INTEGRATION_FIGURE = f"job:{INTEGRATION}"
LANE = "test:integration:tasks"
BASELINE_RUNS = 100
CANDIDATE_RUNS = 200


def _runs(first: int, jobs: Sequence[JobRecord], **run_fields) -> list:
    return [
        run_record(first + offset, job, **run_fields)
        for offset, job in enumerate(jobs)
    ]


def _timed(first: int, seconds: Sequence[float]) -> list:
    return _runs(first, [job_record(INTEGRATION, seconds=s) for s in seconds])


PER_SPEED_CLASS = "per speed class"
POOLED = "pooled"


@dataclass(frozen=True, slots=True)
class Judged:
    """A comparison's figures, read from either judgement's shape."""

    comparison: ArmComparison

    @property
    def verdict(self) -> Verdict:
        return self.comparison.verdict

    @property
    def left_out(self) -> tuple[LeftOut, ...]:
        return self.comparison.left_out

    @property
    def failing_candidate_tasks(self) -> tuple[FailingTask, ...]:
        return self.comparison.failing_candidate_tasks

    @property
    def baseline_runs(self) -> tuple[str, ...]:
        return self.comparison.baseline_runs

    @property
    def candidate_runs(self) -> tuple[str, ...]:
        return self.comparison.candidate_runs

    @property
    def spreads(self) -> tuple[FigureSpread, ...]:
        match self.comparison.judgement:
            case PooledJudgement(spreads=spreads):
                return spreads
            case PerSpeedClassJudgement(speed_classes=classes):
                return tuple(each for c in classes for each in c.spreads)

    @property
    def regressions(self) -> tuple[Regression, ...]:
        match self.comparison.judgement:
            case PooledJudgement(regressions=regressions):
                return regressions
            case PerSpeedClassJudgement() as judgement:
                return tuple(
                    sorted(
                        (
                            *(
                                each
                                for c in judgement.speed_classes
                                for each in c.regressions
                            ),
                            *judgement.test_count_regressions,
                        ),
                        key=lambda regression: regression.figure,
                    )
                )

    @property
    def not_judged(self) -> tuple[NotJudged, ...]:
        match self.comparison.judgement:
            case PooledJudgement(not_judged=not_judged):
                return not_judged
            case PerSpeedClassJudgement() as judgement:
                return (
                    *(
                        each
                        for c in judgement.speed_classes
                        for each in c.not_judged
                    ),
                    *judgement.test_count_not_judged,
                )


def _compare_per_class(
    baseline: Sequence[CiRunRecord],
    candidate: Sequence[CiRunRecord],
    figure: str = INTEGRATION_FIGURE,
    *,
    stratum: Stratum = MACOS_ON_3,
    qualifying_only: bool = False,
    classification: RunnerSpeedClassification | None = None,
    other_strata: Mapping[Stratum, RunnerSpeedClassification] | None = None,
    set_aside: Sequence[int] = (),
) -> ArmComparison:
    """Compares with every stratum not given uncalibrated."""
    given = {**(other_strata or {})}
    if classification is not None:
        given[stratum] = classification
    return compare_arms(
        baseline,
        candidate,
        stratum,
        FigureUnderTest.parse(figure),
        qualifying_only=qualifying_only,
        classification=lambda each: given.get(
            each, UncalibratedClassification()
        ),
        set_aside=SetAsideJobs.named(set_aside, [*baseline, *candidate]),
    )


def _compare_pooled(
    baseline: Sequence[CiRunRecord],
    candidate: Sequence[CiRunRecord],
    figure: str = INTEGRATION_FIGURE,
    *,
    stratum: Stratum = MACOS_ON_3,
    qualifying_only: bool = False,
    set_aside: Sequence[int] = (),
) -> Judged:
    return Judged(
        compare_arms_pooled(
            baseline,
            candidate,
            stratum,
            FigureUnderTest.parse(figure),
            qualifying_only=qualifying_only,
            set_aside=SetAsideJobs.named(set_aside, [*baseline, *candidate]),
        )
    )


@pytest.fixture(params=[PER_SPEED_CLASS, POOLED])
def compare(request) -> Callable[..., Judged]:
    """Compares by the rule the test is parametrised over.

    The per-class rule places every job in one uncalibrated class, so where
    the two rules agree one test pins both.
    """
    if request.param == POOLED:
        return _compare_pooled
    return lambda *arguments, **keywords: Judged(
        _compare_per_class(*arguments, **keywords)
    )


def _spread(comparison: Judged, figure: str, arm: Arm) -> Spread | None:
    [spreads] = [s for s in comparison.spreads if s.figure == figure]
    return spreads.baseline if arm is Arm.BASELINE else spreads.candidate


def _steady(
    first: int,
    runs: int = 5,
    critical_path: RunCriticalPath | None = None,
    **job_fields,
) -> list:
    return _runs(
        first,
        [job_record(INTEGRATION, **job_fields)] * runs,
        critical_path=critical_path,
    )


class TestStratumSelection:
    @pytest.mark.parametrize(
        ("job_fields", "reason"),
        [
            ({"cpus": 5}, LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT),
            (
                {"conclusion": JobConclusion.CANCELLED},
                LeftOutReason.DID_NOT_COMPLETE,
            ),
            ({"cpus": None}, LeftOutReason.CPU_COUNT_NOT_REPORTED),
        ],
    )
    def test_a_job_outside_the_stratum_is_left_out_with_its_run(
        self, compare, job_fields, reason
    ):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(105, job_record(INTEGRATION, **job_fields)),
        ]

        comparison = compare(baseline, _steady(CANDIDATE_RUNS))

        assert comparison.left_out == (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure=INTEGRATION_FIGURE,
                job=INTEGRATION,
                reason=reason,
            ),
        )
        spread = _spread(comparison, INTEGRATION_FIGURE, Arm.BASELINE)
        assert spread is not None
        assert spread.values == 5

    def test_a_skipped_job_is_left_out_as_not_completed(self, compare):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105, job_record(INTEGRATION, conclusion=JobConclusion.SKIPPED)
            ),
        ]

        [left_out] = compare(baseline, _steady(CANDIDATE_RUNS)).left_out

        assert left_out.reason is LeftOutReason.DID_NOT_COMPLETE

    def test_a_failed_job_completed_and_is_admitted(self, compare):
        baseline = _steady(BASELINE_RUNS, conclusion=JobConclusion.FAILURE)

        comparison = compare(baseline, _steady(CANDIDATE_RUNS))

        assert comparison.left_out == ()

    def test_an_ubuntu_job_is_admitted_on_any_cpu_count(self, compare):
        def arm(first: int) -> list:
            return _runs(
                first,
                [
                    job_record(
                        UNIT_UBUNTU, os=OperatingSystem.UBUNTU, cpus=cpus
                    )
                    for cpus in (4, 4, 2, 4, None)
                ],
            )

        comparison = compare(
            arm(BASELINE_RUNS),
            arm(CANDIDATE_RUNS),
            f"job:{UNIT_UBUNTU}",
            stratum=UBUNTU,
        )

        assert comparison.left_out == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_a_job_on_another_os_is_not_in_the_stratum(self, compare):
        def arm(first: int) -> list:
            return [
                run_record(
                    first + offset,
                    job_record(INTEGRATION),
                    job_record(
                        UNIT_UBUNTU, os=OperatingSystem.UBUNTU, cpus=None
                    ),
                )
                for offset in range(5)
            ]

        comparison = compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

        assert comparison.left_out == ()
        assert f"job:{UNIT_UBUNTU}" not in {
            s.figure for s in comparison.spreads
        }

    def test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out(
        self, compare
    ):
        on_the_path = pull_request_path(jobs=(UNIT_UBUNTU, INTEGRATION))
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105,
                job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU, cpus=4),
                job_record(INTEGRATION, cpus=5),
                critical_path=on_the_path,
            ),
        ]

        comparison = compare(baseline, _steady(CANDIDATE_RUNS))

        assert (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure="critical-path",
                job=INTEGRATION,
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            )
            in comparison.left_out
        )
        spread = _spread(comparison, "critical-path", Arm.BASELINE)
        assert spread is not None
        assert spread.values == 5

    def test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted(
        self, compare
    ):
        on_the_path = pull_request_path(jobs=(UNIT_UBUNTU, INTEGRATION))

        def arm(first: int) -> list:
            return [
                run_record(
                    first + offset,
                    job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU, cpus=4),
                    job_record(INTEGRATION, cpus=3),
                    critical_path=on_the_path,
                )
                for offset in range(5)
            ]

        comparison = compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

        assert comparison.left_out == ()
        spread = _spread(comparison, "critical-path", Arm.CANDIDATE)
        assert spread is not None
        assert spread.values == 5

    def test_a_critical_path_that_is_not_reported_is_left_out(self, compare):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105,
                job_record(INTEGRATION),
                critical_path=pull_request_path(seconds=None),
            ),
        ]

        comparison = compare(baseline, _steady(CANDIDATE_RUNS))

        assert comparison.left_out == (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure="critical-path",
                job=None,
                reason=LeftOutReason.PATH_NOT_REPORTED,
                not_reported=NotReportedReason.TARGET_DID_NOT_RUN,
            ),
        )


class TestSpreads:
    def test_a_jobs_spread_is_its_median_minimum_and_maximum(self, compare):
        comparison = compare(
            _timed(BASELINE_RUNS, [50.0, 10.0, 30.0, 40.0, 20.0]),
            _timed(CANDIDATE_RUNS, [10.0, 40.0, 20.0, 30.0]),
        )

        assert _spread(comparison, INTEGRATION_FIGURE, Arm.BASELINE) == Spread(
            median=30.0, minimum=10.0, maximum=50.0, values=5
        )
        assert _spread(comparison, INTEGRATION_FIGURE, Arm.CANDIDATE) == Spread(
            median=25.0, minimum=10.0, maximum=40.0, values=4
        )

    def test_a_tasks_timing_and_crates_are_figures_of_their_job(self, compare):
        def arm(first: int) -> list:
            return _steady(
                first,
                tasks=[task_record("build:cli:dev", seconds=12.5, crates=40)],
            )

        comparison = compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

        timing = _spread(
            comparison, f"task:{INTEGRATION}/build:cli:dev", Arm.BASELINE
        )
        crates = _spread(
            comparison, f"crates:{INTEGRATION}/build:cli:dev", Arm.CANDIDATE
        )
        assert timing == Spread(
            median=12.5, minimum=12.5, maximum=12.5, values=5
        )
        assert crates == Spread(
            median=40.0, minimum=40.0, maximum=40.0, values=5
        )

    def test_a_task_run_in_more_than_one_step_is_named_with_its_step(
        self, compare
    ):
        def arm(first: int) -> list:
            return _steady(
                first,
                tasks=[
                    task_record("deps:install:python", step="Install"),
                    task_record("deps:install:python", step="Run tests"),
                ],
            )

        figures = {
            s.figure
            for s in compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS)).spreads
        }

        assert {
            f"task:{INTEGRATION}/deps:install:python#Install",
            f"task:{INTEGRATION}/deps:install:python#Run tests",
        } <= figures
        assert f"task:{INTEGRATION}/deps:install:python" not in figures

    def test_a_runs_lane_count_sums_its_admitted_jobs_of_the_os(self):
        def arm(first: int) -> list:
            return [
                run_record(
                    first + offset,
                    job_record(INTEGRATION, lanes=[lane_record(LANE, 100)]),
                    job_record(UNIT_MACOS, lanes=[lane_record(LANE, 20)]),
                    job_record(
                        UNIT_UBUNTU,
                        os=OperatingSystem.UBUNTU,
                        lanes=[lane_record(LANE, 7)],
                    ),
                )
                for offset in range(5)
            ]

        comparison = _compare_pooled(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

        assert _spread(comparison, f"lane:{LANE}", Arm.BASELINE) == Spread(
            median=120.0, minimum=120.0, maximum=120.0, values=5
        )

    def test_the_arms_name_their_resolved_runs(self, compare):
        comparison = compare(
            _steady(BASELINE_RUNS, runs=1), _steady(CANDIDATE_RUNS, runs=2)
        )

        assert comparison.baseline_runs == ("100/1",)
        assert comparison.candidate_runs == ("200/1", "201/1")


class TestTheVerdict:
    def test_a_job_median_below_the_baseline_minimum_is_accepted(
        self,
        compare,
    ):
        comparison = compare(
            _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
            _timed(CANDIDATE_RUNS, [90.0, 91.0, 99.9, 120.0, 120.0]),
        )

        assert comparison.verdict is Verdict.ACCEPTED

    def test_a_task_below_the_baseline_minimum_is_accepted(self, compare):
        def arm(first: int, seconds: Sequence[float]) -> list:
            return _runs(
                first,
                [
                    job_record(
                        INTEGRATION,
                        tasks=[task_record("build:cli:dev", seconds=s)],
                    )
                    for s in seconds
                ],
            )

        comparison = compare(
            arm(BASELINE_RUNS, [20.0] * 5),
            arm(CANDIDATE_RUNS, [15.0] * 5),
            f"task:{INTEGRATION}/build:cli:dev",
        )

        assert comparison.verdict is Verdict.ACCEPTED

    def test_a_critical_path_below_the_baseline_minimum_is_accepted(
        self, compare
    ):
        def arm(first: int, seconds: float) -> list:
            return _steady(first, critical_path=pull_request_path(seconds))

        comparison = compare(
            arm(BASELINE_RUNS, 100.0),
            arm(CANDIDATE_RUNS, 90.0),
            "critical-path",
        )

        assert comparison.verdict is Verdict.ACCEPTED

    def test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise(
        self,
        compare,
    ):
        comparison = compare(
            _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
            _timed(CANDIDATE_RUNS, [99.0, 100.0, 100.0, 101.0, 104.0]),
        )

        assert comparison.verdict is Verdict.WITHIN_NOISE
        assert comparison.regressions == ()

    def test_a_job_median_above_the_baseline_maximum_is_rejected(self, compare):
        comparison = compare(
            _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
            _timed(CANDIDATE_RUNS, [104.0, 104.5, 107.0, 107.0, 108.0]),
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.regressions == (
            Regression(
                figure=INTEGRATION_FIGURE,
                kind=RegressionKind.ABOVE_THE_BASELINE_MAXIMUM,
                baseline=104.0,
                candidate=107.0,
            ),
        )

    def test_a_job_median_equal_to_the_baseline_maximum_is_no_regression(
        self,
        compare,
    ):
        comparison = compare(
            _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
            _timed(CANDIDATE_RUNS, [103.0, 104.0, 104.0, 105.0, 105.0]),
        )

        assert comparison.regressions == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE

    @staticmethod
    def _with_task(first: int, seconds: float, crates: int = 0) -> list:
        return _steady(
            first,
            tasks=[
                task_record("build:cli:dev", seconds=seconds, crates=crates)
            ],
        )

    def test_a_task_rising_by_more_than_5_percent_is_rejected(self, compare):
        comparison = compare(
            self._with_task(BASELINE_RUNS, 40.80),
            self._with_task(CANDIDATE_RUNS, 42.88),
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.regressions == (
            Regression(
                figure=f"task:{INTEGRATION}/build:cli:dev",
                kind=RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                baseline=40.8,
                candidate=42.88,
            ),
        )

    def test_a_task_rising_by_exactly_5_percent_is_no_regression(self, compare):
        comparison = compare(
            self._with_task(BASELINE_RUNS, 10.20),
            self._with_task(CANDIDATE_RUNS, 10.71),
        )

        assert comparison.regressions == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_a_crate_count_rising_from_zero_is_rejected(self, compare):
        comparison = compare(
            self._with_task(BASELINE_RUNS, 10.0, crates=0),
            self._with_task(CANDIDATE_RUNS, 10.0, crates=1),
        )

        assert comparison.regressions == (
            Regression(
                figure=f"crates:{INTEGRATION}/build:cli:dev",
                kind=RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                baseline=0.0,
                candidate=1.0,
            ),
        )
        assert comparison.verdict is Verdict.REJECTED

    def test_another_task_rising_rejects_a_task_under_test_that_improved(
        self, compare
    ):
        def arm(first: int, under_test: float, other: float) -> list:
            return _steady(
                first,
                tasks=[
                    task_record("build:cli:dev", seconds=under_test),
                    task_record("test:integration", seconds=other),
                ],
            )

        comparison = compare(
            arm(BASELINE_RUNS, 20.0, 100.0),
            arm(CANDIDATE_RUNS, 15.0, 106.0),
            f"task:{INTEGRATION}/build:cli:dev",
        )

        assert comparison.verdict is Verdict.REJECTED
        assert [r.figure for r in comparison.regressions] == [
            f"task:{INTEGRATION}/test:integration"
        ]

    def test_a_critical_path_above_the_baseline_maximum_is_rejected(
        self, compare
    ):
        comparison = compare(
            _steady(BASELINE_RUNS, critical_path=pull_request_path(100.0)),
            _steady(CANDIDATE_RUNS, critical_path=pull_request_path(100.5)),
        )

        assert comparison.regressions == (
            Regression(
                figure="critical-path",
                kind=RegressionKind.ABOVE_THE_BASELINE_MAXIMUM,
                baseline=100.0,
                candidate=100.5,
            ),
        )

    def test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression(
        self,
        compare,
    ):
        comparison = compare(
            _steady(BASELINE_RUNS, critical_path=pull_request_path(100.0)),
            _steady(CANDIDATE_RUNS, critical_path=pull_request_path(100.0)),
        )

        assert comparison.regressions == ()


class TestLaneCounts:
    @staticmethod
    def _lane_arm(first: int, counts: Sequence[int]) -> list:
        return _runs(
            first,
            [
                job_record(INTEGRATION, lanes=[lane_record(LANE, c)])
                for c in counts
            ],
        )

    def test_a_fallen_lowest_count_is_rejected(self, compare):
        comparison = compare(
            self._lane_arm(BASELINE_RUNS, [100, 100, 101, 102, 100]),
            self._lane_arm(CANDIDATE_RUNS, [101, 101, 99, 102, 101]),
        )

        assert comparison.regressions == (
            Regression(
                figure=f"lane:{LANE}",
                kind=RegressionKind.LOWEST_COUNT_FELL,
                baseline=100.0,
                candidate=99.0,
            ),
        )
        assert comparison.verdict is Verdict.REJECTED

    def test_a_lowest_count_equal_to_the_baselines_is_no_fall(self, compare):
        comparison = compare(
            self._lane_arm(BASELINE_RUNS, [100, 100, 101, 102, 100]),
            self._lane_arm(CANDIDATE_RUNS, [101, 101, 100, 102, 101]),
        )

        assert comparison.regressions == ()

    def test_a_lane_absent_from_the_candidate_is_rejected(self, compare):
        comparison = compare(
            self._lane_arm(BASELINE_RUNS, [100] * 5),
            _steady(CANDIDATE_RUNS),
        )

        assert comparison.regressions == (
            Regression(
                figure=f"lane:{LANE}",
                kind=RegressionKind.ABSENT_FROM_THE_CANDIDATE,
                baseline=100.0,
                candidate=0.0,
            ),
        )
        assert comparison.verdict is Verdict.REJECTED

    def test_a_lane_absent_from_one_candidate_run_falls_to_zero(self, compare):
        comparison = compare(
            self._lane_arm(BASELINE_RUNS, [100] * 5),
            [
                *self._lane_arm(CANDIDATE_RUNS, [100] * 4),
                run_record(204, job_record(INTEGRATION)),
            ],
        )

        assert [r.kind for r in comparison.regressions] == [
            RegressionKind.LOWEST_COUNT_FELL
        ]

    def test_a_lane_moved_to_another_job_of_the_os_has_not_fallen(
        self, compare
    ):
        def arm(first: int, running_the_lane: str) -> list:
            return [
                run_record(
                    first + offset,
                    *(
                        job_record(
                            job,
                            lanes=[lane_record(LANE, 100)]
                            if job == running_the_lane
                            else [],
                        )
                        for job in (INTEGRATION, UNIT_MACOS)
                    ),
                )
                for offset in range(5)
            ]

        comparison = compare(
            arm(BASELINE_RUNS, INTEGRATION), arm(CANDIDATE_RUNS, UNIT_MACOS)
        )

        assert comparison.regressions == ()

    def test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other(
        self, compare
    ):
        def arm(first: int) -> list:
            return [
                run_record(
                    first + offset,
                    job_record(INTEGRATION),
                    job_record(
                        UNIT_UBUNTU,
                        os=OperatingSystem.UBUNTU,
                        lanes=[lane_record(LANE, 100)],
                    ),
                )
                for offset in range(5)
            ]

        comparison = compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

        assert comparison.regressions == ()
        assert f"lane:{LANE}" not in {s.figure for s in comparison.spreads}

    def test_a_lane_is_judged_only_with_5_runs_admitting_a_job_of_its_os(self):
        through_ubuntu = pull_request_path(jobs=(UNIT_UBUNTU,))

        def run(run_id: int, integration: JobRecord) -> CiRunRecord:
            return run_record(
                run_id,
                job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU),
                integration,
                critical_path=through_ubuntu,
            )

        baseline = [
            run(
                BASELINE_RUNS + offset,
                job_record(INTEGRATION, lanes=[lane_record(LANE, 100)]),
            )
            for offset in range(5)
        ]
        candidate = [
            *(
                run(CANDIDATE_RUNS + offset, job_record(INTEGRATION))
                for offset in range(4)
            ),
            run(
                204,
                job_record(INTEGRATION, conclusion=JobConclusion.SKIPPED),
            ),
        ]

        comparison = _compare_pooled(baseline, candidate, "critical-path")

        assert comparison.regressions == ()
        assert (
            NotJudged(
                figure=f"lane:{LANE}", baseline_values=5, candidate_values=4
            )
            in comparison.not_judged
        )

    @pytest.mark.parametrize(
        ("integration", "reason"),
        [
            (
                {"cpus": 5, "lanes": [lane_record(LANE, 100)]},
                LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            ),
            (
                {"conclusion": JobConclusion.CANCELLED},
                LeftOutReason.DID_NOT_COMPLETE,
            ),
        ],
    )
    def test_a_lane_whose_job_was_left_out_gives_no_value(
        self, integration, reason
    ):
        def run(run_id: int, **fields) -> CiRunRecord:
            return run_record(
                run_id,
                job_record(INTEGRATION, **fields),
                job_record(UNIT_MACOS),
            )

        baseline = [
            run(BASELINE_RUNS + offset, lanes=[lane_record(LANE, 100)])
            for offset in range(5)
        ]
        candidate = [
            *(
                run(CANDIDATE_RUNS + offset, lanes=[lane_record(LANE, 100)])
                for offset in range(5)
            ),
            run(205, **integration),
        ]

        comparison = _compare_pooled(baseline, candidate)

        assert comparison.regressions == ()
        assert (
            LeftOut(
                arm=Arm.CANDIDATE,
                run="205/1",
                figure=f"lane:{LANE}",
                job=INTEGRATION,
                reason=reason,
                not_reported=None,
            )
            in comparison.left_out
        )
        spread = _spread(comparison, f"lane:{LANE}", Arm.CANDIDATE)
        assert spread is not None
        assert spread.values == 5

    def test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out(
        self, compare
    ):
        candidate = [
            *self._lane_arm(CANDIDATE_RUNS, [100] * 5),
            run_record(
                205,
                job_record(INTEGRATION, cpus=5, lanes=[lane_record(LANE, 100)]),
            ),
        ]

        comparison = compare(
            self._lane_arm(BASELINE_RUNS, [100] * 5), candidate
        )

        assert (
            LeftOut(
                arm=Arm.CANDIDATE,
                run="205/1",
                figure=f"lane:{LANE}",
                job=INTEGRATION,
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            )
            in comparison.left_out
        )

    def test_a_lane_cut_short_by_a_failing_sibling_gives_no_value(self):
        failed = task_record(
            "test:integration:dev", seconds=None, outcome=TaskOutcome.FAILED
        )
        cut_short = run_record(
            205,
            job_record(
                INTEGRATION,
                conclusion=JobConclusion.FAILURE,
                tasks=[failed],
                lanes=[
                    lane_record("test:integration:dev", 3),
                    lane_record(LANE, NotReportedReason.LANE_DID_NOT_FINISH),
                ],
            ),
        )

        def arm(first: int) -> list:
            return _steady(
                first,
                lanes=[
                    lane_record("test:integration:dev", 3),
                    lane_record(LANE, 100),
                    lane_record("test:integration:hooks", 9),
                ],
            )

        comparison = _compare_pooled(
            arm(BASELINE_RUNS), [*arm(CANDIDATE_RUNS), cut_short]
        )

        assert comparison.regressions == ()
        for leaf in (LANE, "test:integration:hooks"):
            spread = _spread(comparison, f"lane:{leaf}", Arm.CANDIDATE)
            assert spread is not None
            assert spread.values == 5, leaf
        assert comparison.failing_candidate_tasks == (
            FailingTask(
                run="205/1", job=INTEGRATION, task="test:integration:dev"
            ),
        )
        assert [
            (entry.figure, entry.not_reported)
            for entry in comparison.left_out
            if entry.figure is not None and entry.figure.startswith("lane:")
        ] == [
            (leaf, NotReportedReason.LANE_DID_NOT_FINISH)
            for leaf in ("lane:test:integration:hooks", f"lane:{LANE}")
        ]


class TestValuesNotReported:
    @staticmethod
    def _arm(first: int, runs: int = 5) -> list:
        return _steady(
            first,
            runs,
            tasks=[task_record("build:cli:dev")],
            lanes=[lane_record(LANE, 100)],
        )

    @staticmethod
    def _not_reported(
        figure: str, reason: NotReportedReason, job: str = INTEGRATION
    ) -> LeftOut:
        return LeftOut(
            arm=Arm.CANDIDATE,
            run="205/1",
            figure=figure,
            job=job,
            reason=LeftOutReason.VALUE_NOT_REPORTED,
            not_reported=reason,
        )

    def test_a_job_whose_log_was_not_read_gives_no_task_or_lane_value(self):
        unread = run_record(
            205,
            job_record(INTEGRATION, unread_log=NotReportedReason.NO_JOB_LOG),
        )

        comparison = _compare_pooled(
            self._arm(BASELINE_RUNS), [*self._arm(CANDIDATE_RUNS), unread]
        )

        assert comparison.regressions == ()
        assert comparison.left_out == tuple(
            self._not_reported(figure, NotReportedReason.NO_JOB_LOG)
            for figure in (
                f"task:{INTEGRATION}/build:cli:dev",
                f"crates:{INTEGRATION}/build:cli:dev",
                f"lane:{LANE}",
            )
        )
        for figure in (f"lane:{LANE}", f"task:{INTEGRATION}/build:cli:dev"):
            spread = _spread(comparison, figure, Arm.CANDIDATE)
            assert spread is not None
            assert spread.values == 5, figure

    def test_a_job_whose_time_is_not_reported_is_listed_as_left_out(
        self, compare
    ):
        [untimed] = self._arm(CANDIDATE_RUNS + 5, runs=1)
        [job] = untimed.jobs
        missing = NotReportedReason.NO_CARRIED_OVER_ORIGIN
        untimed = untimed.model_copy(
            update={
                "jobs": (
                    job.model_copy(
                        update={
                            "execution_seconds": NotReported(reason=missing)
                        }
                    ),
                )
            }
        )

        comparison = compare(
            self._arm(BASELINE_RUNS), [*self._arm(CANDIDATE_RUNS), untimed]
        )

        assert comparison.left_out == (
            self._not_reported(INTEGRATION_FIGURE, missing),
        )

    def test_a_task_without_its_finished_in_line_is_listed_as_left_out(
        self, compare
    ):
        untimed = run_record(
            205,
            job_record(
                INTEGRATION,
                tasks=[task_record("build:cli:dev", seconds=None)],
                lanes=[lane_record(LANE, 100)],
            ),
        )

        comparison = compare(
            self._arm(BASELINE_RUNS), [*self._arm(CANDIDATE_RUNS), untimed]
        )

        assert comparison.left_out == (
            self._not_reported(
                f"task:{INTEGRATION}/build:cli:dev",
                NotReportedReason.NO_FINISHED_IN_LINE,
            ),
        )

    def test_a_lane_count_not_reported_is_listed_as_left_out(self, compare):
        reason = NotReportedReason.NO_RUNNER_SUMMARY
        uncounted = run_record(
            205,
            job_record(
                INTEGRATION,
                tasks=[task_record("build:cli:dev")],
                lanes=[lane_record(LANE, reason)],
            ),
        )

        comparison = compare(
            self._arm(BASELINE_RUNS), [*self._arm(CANDIDATE_RUNS), uncounted]
        )

        assert comparison.left_out == (
            self._not_reported(f"lane:{LANE}", reason),
        )


class TestFailingCandidateRuns:
    @staticmethod
    def _improved(
        first: int, runs: int = 5, *, failing_run: int | None = None
    ) -> list:
        def job(offset: int) -> JobRecord:
            outcome = (
                TaskOutcome.FAILED
                if first + offset == failing_run
                else TaskOutcome.SUCCEEDED
            )
            return job_record(
                INTEGRATION,
                seconds=80.0,
                tasks=[task_record("test:integration", outcome=outcome)],
                lanes=[lane_record(LANE, 100)],
            )

        return _runs(first, [job(offset) for offset in range(runs)])

    @staticmethod
    def _baseline() -> list:
        return _steady(
            BASELINE_RUNS,
            seconds=100.0,
            tasks=[task_record("test:integration")],
            lanes=[lane_record(LANE, 100)],
        )

    def test_an_arm_improved_but_for_one_failed_task_is_rejected(self, compare):
        comparison = compare(
            self._baseline(), self._improved(CANDIDATE_RUNS, failing_run=203)
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.regressions == ()
        assert comparison.failing_candidate_tasks == (
            FailingTask(run="203/1", job=INTEGRATION, task="test:integration"),
        )

    def test_the_same_arm_without_the_failure_is_accepted(self, compare):
        comparison = compare(self._baseline(), self._improved(CANDIDATE_RUNS))

        assert comparison.verdict is Verdict.ACCEPTED

    def test_a_task_failing_in_a_job_outside_the_stratum_still_rejects(
        self, compare
    ):
        candidate = self._improved(CANDIDATE_RUNS)
        failing_elsewhere = candidate[0].model_copy(
            update={
                "jobs": (
                    *candidate[0].jobs,
                    job_record(
                        UNIT_UBUNTU,
                        os=OperatingSystem.UBUNTU,
                        tasks=[
                            task_record(
                                "test:unit:cli", outcome=TaskOutcome.FAILED
                            )
                        ],
                    ),
                )
            }
        )

        comparison = compare(
            self._baseline(), [failing_elsewhere, *candidate[1:]]
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.failing_candidate_tasks == (
            FailingTask(run="200/1", job=UNIT_UBUNTU, task="test:unit:cli"),
        )

    def test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects(
        self, compare
    ):
        [red] = self._improved(CANDIDATE_RUNS + 5, runs=1, failing_run=205)
        not_qualifying = red.model_copy(
            update={
                "qualification": run_record(0, qualifying=False).qualification
            }
        )

        comparison = compare(
            self._baseline(),
            [*self._improved(CANDIDATE_RUNS), not_qualifying],
            qualifying_only=True,
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.failing_candidate_tasks == (
            FailingTask(run="205/1", job=INTEGRATION, task="test:integration"),
        )

    def test_a_failed_task_in_the_baseline_does_not_reject(self, compare):
        baseline = self._improved(BASELINE_RUNS, failing_run=BASELINE_RUNS)

        comparison = compare(baseline, self._improved(CANDIDATE_RUNS))

        assert comparison.failing_candidate_tasks == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE


class TestTooFewRuns:
    def test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression(
        self,
        compare,
    ):
        comparison = compare(
            _timed(BASELINE_RUNS, [100.0] * 5),
            _timed(CANDIDATE_RUNS, [100.0, 100.0, 110.0, 110.0]),
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert comparison.regressions == ()
        assert comparison.not_judged == ()

    def test_a_run_whose_job_under_test_is_left_out_is_not_counted(
        self, compare
    ):
        candidate = [
            *_steady(CANDIDATE_RUNS, runs=4),
            run_record(204, job_record(INTEGRATION, cpus=5)),
        ]

        comparison = compare(_steady(BASELINE_RUNS), candidate)

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert [entry.run for entry in comparison.left_out] == ["204/1"]

    def test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are(
        self,
        compare,
    ):
        candidate = [
            *_steady(CANDIDATE_RUNS, runs=4),
            run_record(204, job_record(INTEGRATION), qualifying=False),
        ]

        comparison = compare(
            _steady(BASELINE_RUNS), candidate, qualifying_only=True
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert comparison.left_out == (
            LeftOut(
                arm=Arm.CANDIDATE,
                run="204/1",
                figure=None,
                job=None,
                reason=LeftOutReason.RUN_DOES_NOT_QUALIFY,
            ),
        )

    def test_a_baseline_of_4_counted_runs_judges_nothing(self, compare):
        baseline = [
            *_steady(BASELINE_RUNS, runs=4),
            run_record(104, job_record(INTEGRATION, cpus=5)),
        ]

        comparison = compare(baseline, _timed(CANDIDATE_RUNS, [200.0] * 5))

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert comparison.regressions == ()

    def test_a_failed_task_in_too_few_runs_is_listed_but_judges_nothing(self):
        failing = run_record(
            203,
            job_record(
                INTEGRATION,
                tasks=[
                    task_record("test:integration", outcome=TaskOutcome.FAILED)
                ],
            ),
        )

        comparison = _compare_pooled(
            _steady(BASELINE_RUNS),
            [*_steady(CANDIDATE_RUNS, runs=3), failing],
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert comparison.failing_candidate_tasks == (
            FailingTask(run="203/1", job=INTEGRATION, task="test:integration"),
        )

    def test_the_minimum_is_5_runs_an_arm(self):
        assert MINIMUM_RUNS_PER_ARM == 5


class TestRepeatedRuns:
    @pytest.mark.parametrize(
        ("baseline", "candidate"),
        [
            ([*_steady(BASELINE_RUNS), *_steady(BASELINE_RUNS, runs=1)], []),
            (_steady(BASELINE_RUNS), _steady(BASELINE_RUNS + 4, runs=1)),
        ],
        ids=["within an arm", "across the arms"],
    )
    def test_a_run_given_twice_is_refused_naming_it(
        self, compare, baseline, candidate
    ):
        with pytest.raises(RepeatedRunError, match=r"10[04]/1"):
            compare(baseline, [*_steady(CANDIDATE_RUNS), *candidate])

    def test_two_attempts_of_one_run_are_two_runs(self, compare):
        baseline = [
            *_steady(BASELINE_RUNS, runs=4),
            run_record(BASELINE_RUNS, job_record(INTEGRATION), attempt=2),
        ]

        comparison = compare(baseline, _steady(CANDIDATE_RUNS))

        assert comparison.verdict is Verdict.WITHIN_NOISE


class TestNotJudged:
    def test_a_figure_with_fewer_than_5_values_is_not_judged(self, compare):
        def arm(first: int, with_the_task: int, seconds: float) -> list:
            return _runs(
                first,
                [
                    job_record(
                        INTEGRATION,
                        tasks=[task_record("build:cli:dev", seconds=seconds)]
                        if offset < with_the_task
                        else [],
                    )
                    for offset in range(5)
                ],
            )

        comparison = compare(
            arm(BASELINE_RUNS, 5, 10.0), arm(CANDIDATE_RUNS, 4, 50.0)
        )

        assert comparison.regressions == ()
        assert comparison.not_judged == (
            NotJudged(
                figure=f"crates:{INTEGRATION}/build:cli:dev",
                baseline_values=5,
                candidate_values=4,
            ),
            NotJudged(
                figure=f"task:{INTEGRATION}/build:cli:dev",
                baseline_values=5,
                candidate_values=4,
            ),
        )

    def test_a_figure_with_fewer_than_5_baseline_values_is_not_judged(
        self, compare
    ):
        def arm(first: int, with_the_task: int) -> list:
            return _runs(
                first,
                [
                    job_record(
                        INTEGRATION,
                        tasks=[task_record("build:cli:dev", seconds=10.0)]
                        if offset < with_the_task
                        else [],
                    )
                    for offset in range(5)
                ],
            )

        comparison = compare(arm(BASELINE_RUNS, 4), arm(CANDIDATE_RUNS, 5))

        assert (
            NotJudged(
                figure=f"task:{INTEGRATION}/build:cli:dev",
                baseline_values=4,
                candidate_values=5,
            )
            in comparison.not_judged
        )


class TestQualifyingOnly:
    def test_every_non_qualifying_run_is_left_out(self, compare):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(105, job_record(INTEGRATION), qualifying=False),
        ]
        candidate = [
            *_steady(CANDIDATE_RUNS),
            run_record(205, job_record(INTEGRATION), qualifying=False),
        ]

        comparison = compare(baseline, candidate, qualifying_only=True)

        assert [(e.arm, e.run, e.reason) for e in comparison.left_out] == [
            (Arm.BASELINE, "105/1", LeftOutReason.RUN_DOES_NOT_QUALIFY),
            (Arm.CANDIDATE, "205/1", LeftOutReason.RUN_DOES_NOT_QUALIFY),
        ]

    def test_without_it_a_non_qualifying_run_is_compared(self, compare):
        baseline = [
            *_steady(BASELINE_RUNS, runs=4),
            run_record(105, job_record(INTEGRATION), qualifying=False),
        ]

        comparison = compare(baseline, _steady(CANDIDATE_RUNS))

        assert comparison.left_out == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE


class TestCriticalPaths:
    def test_arms_mixing_pull_request_and_main_paths_are_refused(self, compare):
        with pytest.raises(IncomparableCriticalPathsError, match="main"):
            compare(
                _steady(BASELINE_RUNS),
                _steady(CANDIDATE_RUNS, critical_path=main_path()),
            )

    def test_outside_a_macos_stratum_paths_are_not_compared(self, compare):
        def arm(first: int, **run_fields) -> list:
            return _runs(
                first,
                [job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU)] * 5,
                **run_fields,
            )

        comparison = compare(
            arm(BASELINE_RUNS),
            arm(CANDIDATE_RUNS, critical_path=main_path()),
            f"job:{UNIT_UBUNTU}",
            stratum=UBUNTU,
        )

        assert "critical-path" not in {s.figure for s in comparison.spreads}

    @pytest.mark.parametrize(
        "os", [OperatingSystem.UBUNTU, OperatingSystem.MACOS_INTEL]
    )
    def test_a_critical_path_under_test_outside_macos_is_refused(
        self, compare, os
    ):
        with pytest.raises(CriticalPathStratumError, match="macos"):
            compare(
                _steady(BASELINE_RUNS),
                _steady(CANDIDATE_RUNS),
                "critical-path",
                stratum=Stratum(os=os, cpus=None),
            )


class TestFigureUnderTest:
    @pytest.mark.parametrize(
        ("text", "figure"),
        [
            (f"job:{INTEGRATION}", JobFigure(INTEGRATION)),
            (
                "task:Run unit tests (ubuntu-latest)/test:unit:cli",
                TaskFigure(
                    "Run unit tests (ubuntu-latest)", "test:unit:cli", None
                ),
            ),
            (
                "task:Run unit tests/deps:install:python#Run unit tests",
                TaskFigure(
                    "Run unit tests", "deps:install:python", "Run unit tests"
                ),
            ),
            ("task:a/b/c", TaskFigure("a/b", "c", None)),
            ("task:a/b#s#t/u", TaskFigure("a", "b", "s#t/u")),
            ("critical-path", CriticalPathFigure()),
        ],
    )
    def test_a_figure_is_parsed_and_spelt_the_same_way(self, text, figure):
        parsed = FigureUnderTest.parse(text)

        assert parsed.figure == figure
        assert str(parsed) == text

    @pytest.mark.parametrize(
        "text", ["lane:test:unit:cli", "crates:a/b", "job", "task:no-task", ""]
    )
    def test_a_figure_that_cannot_be_under_test_is_refused(self, text):
        with pytest.raises(UnknownFigureError, match="critical-path"):
            FigureUnderTest.parse(text)

    def test_a_bare_task_run_in_several_steps_is_ambiguous(self, compare):
        def arm(first: int) -> list:
            return _steady(
                first,
                tasks=[
                    task_record("deps:install:python", step="Install"),
                    task_record("deps:install:python", step="Run tests"),
                ],
            )

        with pytest.raises(AmbiguousFigureError) as refusal:
            compare(
                arm(BASELINE_RUNS),
                arm(CANDIDATE_RUNS),
                f"task:{INTEGRATION}/deps:install:python",
            )

        assert f"task:{INTEGRATION}/deps:install:python#Install" in str(
            refusal.value
        )
        assert f"task:{INTEGRATION}/deps:install:python#Run tests" in str(
            refusal.value
        )

    def test_an_unknown_figure_lists_the_figures_in_the_stratum(self, compare):
        def arm(first: int) -> list:
            return _steady(first, tasks=[task_record("build:cli:dev")])

        with pytest.raises(UnknownFigureError) as refusal:
            compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS), "job:Nonexistent")

        message = str(refusal.value)
        assert "job:Nonexistent" in message
        for present in (
            INTEGRATION_FIGURE,
            f"task:{INTEGRATION}/build:cli:dev",
            "critical-path",
        ):
            assert present in message


class TestStratum:
    def test_macos_takes_its_cpu_count(self):
        assert Stratum.parse("macos", "3") == MACOS_ON_3

    def test_ubuntu_takes_none(self):
        assert Stratum.parse("ubuntu", None) == UBUNTU

    @pytest.mark.parametrize(
        ("os", "cpus", "named"),
        [
            ("macos", None, "--cpus"),
            ("ubuntu", "3", "--cpus"),
            ("macos-intel", "4", "--cpus"),
            ("windows", None, "macos"),
            (None, None, "--os"),
            ("macos", "three", "three"),
            ("macos", "0", "'0'"),
            ("macos", "-3", "'-3'"),
        ],
    )
    def test_a_stratum_that_cannot_be_formed_is_refused(self, os, cpus, named):
        with pytest.raises(InvalidStratumError, match=named):
            Stratum.parse(os, cpus)


class TestExactSpread:
    def test_an_even_number_of_values_takes_the_mean_of_the_middle_two(self):
        assert exact_spread(
            [Fraction("10.2"), Fraction("10.71"), Fraction(3)]
        ) == ExactSpread(
            median=Fraction("10.2"),
            minimum=Fraction(3),
            maximum=Fraction("10.71"),
            values=3,
        )
        assert exact_spread([Fraction(1), Fraction(2)]).median == Fraction(3, 2)


def _figure_spread(figure: str, unit: FigureUnit) -> FigureSpread:
    return FigureSpread(
        figure=figure,
        unit=unit,
        baseline=Spread(
            median=1842.0, minimum=1800.5, maximum=1900.0, values=5
        ),
        candidate=Spread(
            median=1830.0, minimum=1790.0, maximum=1850.25, values=6
        ),
    )


EXAMPLE_SOURCE = CalibrationSource(
    path="tasks/shared/ci_timing/runner_speed_calibration.toml",
    sha256="9" * 64,
    runner_label="macos-latest",
    classifying_part=ProbePart.ALL_CORE,
)


def example_comparison() -> ArmComparison:
    return ArmComparison(
        stratum=MACOS_ON_3,
        figure_under_test=INTEGRATION_FIGURE,
        qualifying_only=True,
        baseline_runs=("49655686661/4", "49686152022/1", "49686152023/1"),
        candidate_runs=("49856472226/2",),
        judgement=PerSpeedClassJudgement(
            calibration=EXAMPLE_SOURCE,
            speed_classes=(
                SpeedClassComparison(
                    speed_class="fast",
                    baseline_runs=5,
                    candidate_runs=6,
                    baseline_needs=0,
                    candidate_needs=0,
                    spreads=(
                        _figure_spread(INTEGRATION_FIGURE, FigureUnit.SECONDS),
                        _figure_spread(
                            f"task:{INTEGRATION}/build:cli:dev",
                            FigureUnit.SECONDS,
                        ),
                    ),
                    regressions=(
                        Regression(
                            figure=f"task:{INTEGRATION}/build:cli:dev",
                            kind=RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                            baseline=10.2,
                            candidate=10.72,
                        ),
                    ),
                    not_judged=(
                        NotJudged(
                            figure=f"crates:{INTEGRATION}/build:cli:dev",
                            baseline_values=5,
                            candidate_values=4,
                        ),
                    ),
                    verdict=ClassVerdict.REJECTED,
                ),
                SpeedClassComparison(
                    speed_class="slow",
                    baseline_runs=1,
                    candidate_runs=0,
                    baseline_needs=4,
                    candidate_needs=5,
                    spreads=(),
                    regressions=(),
                    not_judged=(),
                    verdict=ClassVerdict.TOO_THIN,
                ),
            ),
            test_count_regressions=(
                Regression(
                    figure=f"lane:{LANE}",
                    kind=RegressionKind.LOWEST_COUNT_FELL,
                    baseline=100.0,
                    candidate=99.0,
                ),
            ),
            test_count_not_judged=(
                NotJudged(
                    figure="lane:test:integration:hooks",
                    baseline_values=5,
                    candidate_values=0,
                ),
            ),
            recalibration_needed=True,
        ),
        left_out=(
            LeftOut(
                arm=Arm.BASELINE,
                run="49686152022/1",
                figure=INTEGRATION_FIGURE,
                job=INTEGRATION,
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            ),
            LeftOut(
                arm=Arm.BASELINE,
                run="49686152023/1",
                figure=INTEGRATION_FIGURE,
                job=INTEGRATION,
                reason=LeftOutReason.LEFT_OUT_FOR_SPEED,
                speed=NotPlaceable(
                    reason=SpeedLeftOutReason.BEYOND_CLASS_SPANS,
                    classifying_part=ProbePart.ALL_CORE,
                    classifying_figure_seconds=1.85,
                    nearest_spans=(
                        NearestSpan(
                            name="slow", lowest_seconds=1.4, highest_seconds=1.8
                        ),
                    ),
                ),
            ),
        ),
        failing_candidate_tasks=(
            FailingTask(
                run="49856472226/2",
                job=INTEGRATION,
                task="test:integration:research",
            ),
        ),
        verdict=Verdict.REJECTED,
        pooled_across_speed_classes=False,
        stratum_uncalibrated=False,
    )


def example_pooled_comparison() -> ArmComparison:
    return ArmComparison(
        stratum=MACOS_ON_3,
        figure_under_test=INTEGRATION_FIGURE,
        qualifying_only=False,
        baseline_runs=("49655686661/4",),
        candidate_runs=("49856472226/2",),
        judgement=PooledJudgement(
            spreads=(_figure_spread(INTEGRATION_FIGURE, FigureUnit.SECONDS),),
            regressions=(),
            not_judged=(),
        ),
        left_out=(),
        failing_candidate_tasks=(),
        verdict=Verdict.WITHIN_NOISE,
        pooled_across_speed_classes=True,
        stratum_uncalibrated=False,
    )


def example_uncalibrated_comparison() -> ArmComparison:
    return _compare_per_class(_steady(BASELINE_RUNS), _steady(CANDIDATE_RUNS))


class TestTheComparisonDocument:
    def test_it_matches_the_committed_example(self):
        assert comparison_text(example_comparison()) == EXAMPLE.read_text()

    @pytest.mark.parametrize(
        "example",
        [example_comparison, example_pooled_comparison],
        ids=[PER_SPEED_CLASS, POOLED],
    )
    def test_it_round_trips(self, example):
        text = comparison_text(example())

        assert ArmComparison.model_validate_json(text) == example()

    def test_it_carries_schema_version_2(self):
        assert json.loads(EXAMPLE.read_text())["schema_version"] == 2
        assert COMPARISON_DOCUMENT_VERSION == 2

    @pytest.mark.parametrize(
        ("example", "marker"),
        [(example_comparison, False), (example_pooled_comparison, True)],
        ids=[PER_SPEED_CLASS, POOLED],
    )
    def test_it_says_whether_it_was_pooled_across_speed_classes(
        self, example, marker
    ):
        document = json.loads(comparison_text(example()))

        assert document["pooled_across_speed_classes"] is marker

    @pytest.mark.parametrize(
        "example",
        [example_comparison, example_pooled_comparison],
        ids=[PER_SPEED_CLASS, POOLED],
    )
    def test_a_marker_disagreeing_with_its_judgement_is_refused(self, example):
        document = json.loads(comparison_text(example()))
        document["pooled_across_speed_classes"] = not document[
            "pooled_across_speed_classes"
        ]

        with pytest.raises(ValidationError, match="pooled"):
            ArmComparison.model_validate_json(json.dumps(document))

    @pytest.mark.parametrize(
        ("example", "marker"),
        [
            (example_comparison, False),
            (example_pooled_comparison, False),
            (example_uncalibrated_comparison, True),
        ],
        ids=[PER_SPEED_CLASS, POOLED, "uncalibrated"],
    )
    def test_it_says_whether_the_stratum_was_judged_uncalibrated(
        self, example, marker
    ):
        document = json.loads(comparison_text(example()))

        assert document["stratum_uncalibrated"] is marker
        assert document["pooled_across_speed_classes"] is (
            example is example_pooled_comparison
        )

    @pytest.mark.parametrize(
        "example",
        [
            example_comparison,
            example_pooled_comparison,
            example_uncalibrated_comparison,
        ],
        ids=[PER_SPEED_CLASS, POOLED, "uncalibrated"],
    )
    def test_an_uncalibrated_marker_disagreeing_with_the_judgement_is_refused(
        self, example
    ):
        document = json.loads(comparison_text(example()))
        document["stratum_uncalibrated"] = not document["stratum_uncalibrated"]

        with pytest.raises(ValidationError, match="uncalibrated"):
            ArmComparison.model_validate_json(json.dumps(document))

    def test_a_left_out_for_speed_must_say_why(self):
        with pytest.raises(ValidationError, match="speed"):
            LeftOut(
                arm=Arm.BASELINE,
                run="1/1",
                figure=INTEGRATION_FIGURE,
                job=INTEGRATION,
                reason=LeftOutReason.LEFT_OUT_FOR_SPEED,
            )

    def test_only_a_left_out_for_speed_carries_a_speed(self):
        with pytest.raises(ValidationError, match="speed"):
            LeftOut(
                arm=Arm.BASELINE,
                run="1/1",
                figure=INTEGRATION_FIGURE,
                job=INTEGRATION,
                reason=LeftOutReason.DID_NOT_COMPLETE,
                speed=SpeedNotReported(
                    not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
                ),
            )

    def test_a_set_aside_entry_carries_its_job_id(self):
        entry = LeftOut(
            arm=Arm.BASELINE,
            run="100/1",
            figure=INTEGRATION_FIGURE,
            job=INTEGRATION,
            job_id=4002,
            reason=LeftOutReason.SET_ASIDE_FOR_A_RE_RUN,
        )

        document = json.loads(entry.model_dump_json())

        assert list(document)[:5] == ["arm", "run", "figure", "job", "job_id"]
        assert document["job_id"] == 4002
        assert document["reason"] == (
            "set aside by ci-experiment:push for a re-run"
        )

    def test_no_other_entry_carries_a_job_id_key(self):
        document = json.loads(comparison_text(example_comparison()))

        assert document["left_out"]
        assert not [
            entry for entry in document["left_out"] if "job_id" in entry
        ]

    @pytest.mark.parametrize(
        ("reason", "job_id"),
        [
            (LeftOutReason.DID_NOT_COMPLETE, 4002),
            (LeftOutReason.SET_ASIDE_FOR_A_RE_RUN, None),
        ],
        ids=["another reason with one", "set aside without one"],
    )
    def test_a_job_id_belongs_to_a_set_aside_entry_only(self, reason, job_id):
        with pytest.raises(ValidationError, match="job ID"):
            LeftOut(
                arm=Arm.BASELINE,
                run="1/1",
                figure=INTEGRATION_FIGURE,
                job=INTEGRATION,
                job_id=job_id,
                reason=reason,
            )


SLUG = "release-guard"
UBUNTU_LABEL = "ubuntu-latest"
MACOS_LABEL = "macos-latest"
EXPERIMENT_STRATA = [
    pytest.param(UBUNTU, UBUNTU_LABEL, OperatingSystem.UBUNTU, id="ubuntu"),
    pytest.param(MACOS_ON_3, MACOS_LABEL, OperatingSystem.MACOS, id="macos"),
]


def _repetition_name(
    arm: Arm, label: str, repetition: int, slug: str = SLUG
) -> str:
    return f"{slug} / {arm} / {label} / rep {repetition}"


def _gate_name(arm: Arm, attempt: int) -> str:
    return f"{SLUG} / {arm} / gate / attempt {attempt}"


def _experiment_run(
    run_id: int,
    arm: Arm,
    seconds: Sequence[float],
    *,
    label: str = UBUNTU_LABEL,
    os: OperatingSystem = OperatingSystem.UBUNTU,
    first_repetition: int = 1,
    attempt: int = 1,
    slug: str = SLUG,
    gate: JobRecord | None = None,
    **job_fields,
) -> CiRunRecord:
    return run_record(
        run_id,
        gate
        or job_record(
            _gate_name(arm, attempt), seconds=5.0, os=OperatingSystem.UBUNTU
        ),
        *(
            job_record(
                _repetition_name(arm, label, first_repetition + offset, slug),
                seconds=each,
                os=os,
                **job_fields,
            )
            for offset, each in enumerate(seconds)
        ),
    )


class TestExperimentRuns:
    @pytest.mark.parametrize(("stratum", "label", "os"), EXPERIMENT_STRATA)
    def test_every_repetition_is_one_value_of_its_slug_on_its_os(
        self, compare, stratum, label, os
    ):
        figure = f"job:{SLUG} / {label}"

        comparison = compare(
            [
                _experiment_run(
                    100, Arm.BASELINE, [50, 10, 30, 40, 20], label=label, os=os
                )
            ],
            [
                _experiment_run(
                    200, Arm.CANDIDATE, [9, 8, 7, 6, 5], label=label, os=os
                )
            ],
            figure,
            stratum=stratum,
        )

        assert _spread(comparison, figure, Arm.BASELINE) == Spread(
            median=30.0, minimum=10.0, maximum=50.0, values=5
        )
        assert _spread(comparison, figure, Arm.CANDIDATE) == Spread(
            median=7.0, minimum=5.0, maximum=9.0, values=5
        )
        assert comparison.left_out == ()
        assert comparison.verdict is Verdict.ACCEPTED

    @pytest.mark.parametrize(("stratum", "label", "os"), EXPERIMENT_STRATA)
    def test_a_top_up_adds_its_repetitions_to_its_arm(
        self, compare, stratum, label, os
    ):
        figure = f"job:{SLUG} / {label}"
        baseline = [
            _experiment_run(100, Arm.BASELINE, [60] * 4, label=label, os=os),
            _experiment_run(
                101,
                Arm.BASELINE,
                [60],
                label=label,
                os=os,
                first_repetition=5,
                attempt=2,
            ),
        ]

        comparison = compare(
            baseline,
            [_experiment_run(200, Arm.CANDIDATE, [60] * 5, label=label, os=os)],
            figure,
            stratum=stratum,
        )

        spread = _spread(comparison, figure, Arm.BASELINE)
        assert spread is not None
        assert spread.values == 5
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_an_arm_of_four_landed_repetitions_is_too_few(self, compare):
        comparison = compare(
            [_experiment_run(100, Arm.BASELINE, [60] * 5)],
            [_experiment_run(200, Arm.CANDIDATE, [60] * 4)],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS

    @pytest.mark.parametrize(("stratum", "label", "os"), EXPERIMENT_STRATA)
    def test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os(
        self, compare, stratum, label, os
    ):
        def arm(run_id: int, which: Arm) -> CiRunRecord:
            return _experiment_run(
                run_id,
                which,
                [60] * 5,
                label=label,
                os=os,
                tasks=[task_record("build:cli:dev", seconds=12.5, crates=40)],
            )

        timing = f"task:{SLUG} / {label}/build:cli:dev"

        comparison = compare(
            [arm(100, Arm.BASELINE)],
            [arm(200, Arm.CANDIDATE)],
            timing,
            stratum=stratum,
        )

        assert _spread(comparison, timing, Arm.BASELINE) == Spread(
            median=12.5, minimum=12.5, maximum=12.5, values=5
        )
        crates = _spread(
            comparison, f"crates:{SLUG} / {label}/build:cli:dev", Arm.CANDIDATE
        )
        assert crates is not None
        assert crates.values == 5
        assert comparison.verdict is Verdict.WITHIN_NOISE

    @pytest.mark.parametrize(("stratum", "label", "os"), EXPERIMENT_STRATA)
    def test_each_repetition_counts_its_own_lane(self, stratum, label, os):
        def arm(run_id: int, which: Arm, count: int) -> CiRunRecord:
            return _experiment_run(
                run_id,
                which,
                [60] * 5,
                label=label,
                os=os,
                lanes=[lane_record(LANE, count)],
            )

        lane = f"lane:{SLUG} / {label}/{LANE}"

        comparison = _compare_pooled(
            [arm(100, Arm.BASELINE, 100)],
            [arm(200, Arm.CANDIDATE, 99)],
            f"job:{SLUG} / {label}",
            stratum=stratum,
        )

        assert _spread(comparison, lane, Arm.BASELINE) == Spread(
            median=100.0, minimum=100.0, maximum=100.0, values=5
        )
        assert comparison.regressions == (
            Regression(
                figure=lane,
                kind=RegressionKind.LOWEST_COUNT_FELL,
                baseline=100.0,
                candidate=99.0,
            ),
        )
        assert comparison.verdict is Verdict.REJECTED

    def test_a_repetition_without_the_lane_counts_zero(self, compare):
        lane = f"lane:{SLUG} / {UBUNTU_LABEL}/{LANE}"
        baseline = _experiment_run(
            100, Arm.BASELINE, [60] * 5, lanes=[lane_record(LANE, 100)]
        )
        candidate = _experiment_run(200, Arm.CANDIDATE, [60] * 5)

        comparison = compare(
            [baseline],
            [candidate],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        assert comparison.regressions == (
            Regression(
                figure=lane,
                kind=RegressionKind.ABSENT_FROM_THE_CANDIDATE,
                baseline=100.0,
                candidate=0.0,
            ),
        )

    def test_gate_jobs_give_no_figure_and_are_never_left_out(self, compare):
        failing_gate = job_record(
            _gate_name(Arm.CANDIDATE, 1),
            os=OperatingSystem.UBUNTU,
            conclusion=JobConclusion.FAILURE,
            tasks=[task_record("gate", outcome=TaskOutcome.FAILED)],
        )

        comparison = compare(
            [_experiment_run(100, Arm.BASELINE, [60] * 5)],
            [_experiment_run(200, Arm.CANDIDATE, [60] * 5, gate=failing_gate)],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        assert not [s.figure for s in comparison.spreads if "gate" in s.figure]
        assert comparison.left_out == ()
        assert comparison.failing_candidate_tasks == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_a_gate_job_is_no_figure_under_test(self, compare):
        with pytest.raises(UnknownFigureError):
            compare(
                [_experiment_run(100, Arm.BASELINE, [60] * 5)],
                [_experiment_run(200, Arm.CANDIDATE, [60] * 5)],
                f"job:{_gate_name(Arm.BASELINE, 1)}",
                stratum=UBUNTU,
            )

    @pytest.mark.parametrize(
        ("given_as", "repetitions_of"),
        [(Arm.BASELINE, Arm.CANDIDATE), (Arm.CANDIDATE, Arm.BASELINE)],
    )
    def test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it(
        self, compare, given_as, repetitions_of
    ):
        arms = {
            Arm.BASELINE: [_experiment_run(100, Arm.BASELINE, [60] * 5)],
            Arm.CANDIDATE: [_experiment_run(200, Arm.CANDIDATE, [60] * 5)],
        }
        arms[given_as].append(_experiment_run(300, repetitions_of, [60]))
        misplaced = _repetition_name(repetitions_of, UBUNTU_LABEL, 1)

        with pytest.raises(
            MisplacedRepetitionError,
            match=re.escape(f"run 300/1, given as the {given_as} arm,")
            + ".*"
            + re.escape(f"{misplaced!r}"),
        ):
            compare(
                arms[Arm.BASELINE],
                arms[Arm.CANDIDATE],
                f"job:{SLUG} / {UBUNTU_LABEL}",
                stratum=UBUNTU,
            )

    def test_two_slugs_are_never_one_figure(self, compare):
        comparison = compare(
            [
                _experiment_run(100, Arm.BASELINE, [60] * 3),
                _experiment_run(101, Arm.BASELINE, [60] * 2, slug="other"),
            ],
            [
                _experiment_run(200, Arm.CANDIDATE, [60] * 3),
                _experiment_run(201, Arm.CANDIDATE, [60] * 2, slug="other"),
            ],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        jobs = {
            s.figure: s.baseline
            for s in comparison.spreads
            if s.figure.startswith("job:")
        }
        assert {figure: spread.values for figure, spread in jobs.items()} == {
            f"job:{SLUG} / {UBUNTU_LABEL}": 3,
            f"job:other / {UBUNTU_LABEL}": 2,
        }
        assert comparison.verdict is Verdict.TOO_FEW_RUNS

    def test_two_oses_are_never_one_figure(self, compare):
        def arm(run_id: int, which: Arm) -> list:
            return [
                _experiment_run(
                    run_id,
                    which,
                    [60] * 3,
                    label=MACOS_LABEL,
                    os=OperatingSystem.MACOS,
                ),
                _experiment_run(
                    run_id + 1,
                    which,
                    [60] * 2,
                    label="macos-15",
                    os=OperatingSystem.MACOS,
                ),
            ]

        comparison = compare(
            arm(100, Arm.BASELINE),
            arm(200, Arm.CANDIDATE),
            f"job:{SLUG} / {MACOS_LABEL}",
        )

        jobs = {
            s.figure: s.baseline
            for s in comparison.spreads
            if s.figure.startswith("job:")
        }
        assert {figure: spread.values for figure, spread in jobs.items()} == {
            f"job:{SLUG} / {MACOS_LABEL}": 3,
            f"job:{SLUG} / macos-15": 2,
        }
        assert comparison.verdict is Verdict.TOO_FEW_RUNS

    def test_a_failed_task_in_a_candidate_repetition_rejects(self, compare):
        failing = _experiment_run(
            200,
            Arm.CANDIDATE,
            [5] * 5,
            tasks=[task_record("test:integration", outcome=TaskOutcome.FAILED)],
        )

        comparison = compare(
            [_experiment_run(100, Arm.BASELINE, [60] * 5)],
            [failing],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        assert comparison.failing_candidate_tasks == tuple(
            FailingTask(
                run="200/1",
                job=_repetition_name(Arm.CANDIDATE, UBUNTU_LABEL, repetition),
                task="test:integration",
            )
            for repetition in range(1, 6)
        )
        assert comparison.verdict is Verdict.REJECTED

    def test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure(
        self, compare
    ):
        figure = f"job:{SLUG} / {MACOS_LABEL}"
        off_the_count = job_record(
            _repetition_name(Arm.BASELINE, MACOS_LABEL, 6), cpus=4
        )
        baseline = _experiment_run(
            100,
            Arm.BASELINE,
            [60] * 5,
            label=MACOS_LABEL,
            os=OperatingSystem.MACOS,
        )
        baseline = baseline.model_copy(
            update={"jobs": (*baseline.jobs, off_the_count)}
        )

        comparison = compare(
            [baseline],
            [
                _experiment_run(
                    200,
                    Arm.CANDIDATE,
                    [60] * 5,
                    label=MACOS_LABEL,
                    os=OperatingSystem.MACOS,
                )
            ],
            figure,
        )

        assert comparison.left_out == (
            LeftOut(
                arm=Arm.BASELINE,
                run="100/1",
                figure=figure,
                job=_repetition_name(Arm.BASELINE, MACOS_LABEL, 6),
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            ),
        )
        spread = _spread(comparison, figure, Arm.BASELINE)
        assert spread is not None
        assert spread.values == 5

    def test_a_slower_candidate_regresses_its_experiment_figure(self, compare):
        figure = f"job:{SLUG} / {UBUNTU_LABEL}"

        comparison = compare(
            [_experiment_run(100, Arm.BASELINE, [60] * 5)],
            [_experiment_run(200, Arm.CANDIDATE, [70] * 5)],
            figure,
            stratum=UBUNTU,
        )

        assert comparison.regressions == (
            Regression(
                figure=figure,
                kind=RegressionKind.ABOVE_THE_BASELINE_MAXIMUM,
                baseline=60.0,
                candidate=70.0,
            ),
        )
        assert comparison.verdict is Verdict.REJECTED


class TestPooledAndPerClassRulesDiffer:
    @staticmethod
    def _with_task(first: int, seconds: float) -> list:
        return _steady(
            first, tasks=[task_record("build:cli:dev", seconds=seconds)]
        )

    def test_per_class_a_task_6_percent_but_1_28_s_slower_is_no_regression(
        self,
    ):
        comparison = Judged(
            _compare_per_class(
                self._with_task(BASELINE_RUNS, 21.33),
                self._with_task(CANDIDATE_RUNS, 22.61),
            )
        )

        assert comparison.regressions == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_per_class_a_task_6_percent_and_2_5_s_slower_is_a_regression(
        self,
    ):
        comparison = Judged(
            _compare_per_class(
                self._with_task(BASELINE_RUNS, 41.67),
                self._with_task(CANDIDATE_RUNS, 44.17),
            )
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.regressions == (
            Regression(
                figure=f"task:{INTEGRATION}/build:cli:dev",
                kind=RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                baseline=41.67,
                candidate=44.17,
            ),
        )

    def test_per_class_a_task_3_s_but_4_percent_slower_is_no_regression(
        self,
    ):
        comparison = Judged(
            _compare_per_class(
                self._with_task(BASELINE_RUNS, 75.0),
                self._with_task(CANDIDATE_RUNS, 78.0),
            )
        )

        assert comparison.regressions == ()

    def test_pooled_a_task_6_percent_but_1_28_s_slower_is_still_a_regression(
        self,
    ):
        comparison = _compare_pooled(
            self._with_task(BASELINE_RUNS, 21.33),
            self._with_task(CANDIDATE_RUNS, 22.61),
        )

        assert comparison.verdict is Verdict.REJECTED

    @pytest.mark.parametrize(
        ("candidate", "regressed"), [(105.5, False), (106.5, True)]
    )
    def test_per_class_a_job_regresses_only_2_s_past_the_baseline_maximum(
        self, candidate, regressed
    ):
        comparison = Judged(
            _compare_per_class(
                _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
                _timed(CANDIDATE_RUNS, [candidate] * 5),
            )
        )

        assert bool(comparison.regressions) is regressed

    @pytest.mark.parametrize(
        ("candidate", "regressed"), [(22.0, False), (22.01, True)]
    )
    def test_per_class_a_task_regresses_only_past_2_s_above_its_median(
        self, candidate, regressed
    ):
        comparison = Judged(
            _compare_per_class(
                self._with_task(BASELINE_RUNS, 20.0),
                self._with_task(CANDIDATE_RUNS, candidate),
            )
        )

        assert bool(comparison.regressions) is regressed

    @pytest.mark.parametrize(
        ("candidate", "regressed"), [(106.0, False), (106.01, True)]
    )
    def test_per_class_a_job_regresses_only_past_2_s_above_the_maximum(
        self, candidate, regressed
    ):
        comparison = Judged(
            _compare_per_class(
                _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
                _timed(CANDIDATE_RUNS, [candidate] * 5),
            )
        )

        assert bool(comparison.regressions) is regressed

    @pytest.mark.parametrize(
        ("candidate", "regressed"), [(42.0, False), (42.01, True)]
    )
    def test_per_class_where_5_percent_is_2_s_a_task_regresses_past_both(
        self, candidate, regressed
    ):
        comparison = Judged(
            _compare_per_class(
                self._with_task(BASELINE_RUNS, 40.0),
                self._with_task(CANDIDATE_RUNS, candidate),
            )
        )

        assert bool(comparison.regressions) is regressed

    def test_pooled_a_job_past_the_baseline_maximum_by_under_2_s_regresses(
        self,
    ):
        comparison = _compare_pooled(
            _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
            _timed(CANDIDATE_RUNS, [105.5] * 5),
        )

        assert comparison.verdict is Verdict.REJECTED

    def test_a_lane_counts_toward_the_guard_summed_over_its_jobs_of_the_os(
        self,
    ):
        def arm(first: int, unit_count: int) -> list:
            return [
                run_record(
                    first + offset,
                    job_record(INTEGRATION, lanes=[lane_record(LANE, 100)]),
                    job_record(
                        UNIT_MACOS, lanes=[lane_record(LANE, unit_count)]
                    ),
                    job_record(
                        UNIT_UBUNTU,
                        os=OperatingSystem.UBUNTU,
                        lanes=[lane_record(LANE, 7)],
                    ),
                )
                for offset in range(5)
            ]

        comparison = _compare_per_class(
            arm(BASELINE_RUNS, 20), arm(CANDIDATE_RUNS, 19)
        )

        assert comparison.judgement.test_count_regressions == (
            Regression(
                figure=f"lane:{LANE}",
                kind=RegressionKind.LOWEST_COUNT_FELL,
                baseline=120.0,
                candidate=119.0,
            ),
        )
        assert f"lane:{LANE}" not in {
            spread.figure for spread in Judged(comparison).spreads
        }

    def test_the_test_count_guard_judges_a_lane_with_fewer_than_5_runs(self):
        baseline = TestLaneCounts._lane_arm(BASELINE_RUNS, [100, 100])
        candidate = TestLaneCounts._lane_arm(CANDIDATE_RUNS, [100, 99])

        comparison = _compare_per_class(baseline, candidate)

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.judgement.test_count_regressions == (
            Regression(
                figure=f"lane:{LANE}",
                kind=RegressionKind.LOWEST_COUNT_FELL,
                baseline=100.0,
                candidate=99.0,
            ),
        )

    def test_a_failed_task_rejects_even_when_no_class_is_judged(self):
        failing = run_record(
            203,
            job_record(
                INTEGRATION,
                tasks=[
                    task_record("test:integration", outcome=TaskOutcome.FAILED)
                ],
            ),
        )

        comparison = _compare_per_class(
            _steady(BASELINE_RUNS),
            [*_steady(CANDIDATE_RUNS, runs=3), failing],
        )

        assert comparison.verdict is Verdict.REJECTED
        assert [c.verdict for c in comparison.judgement.speed_classes] == [
            ClassVerdict.TOO_THIN
        ]

    def test_a_lane_left_out_with_its_job_gives_no_guard_value(self):
        def run(run_id: int, **fields) -> CiRunRecord:
            return run_record(
                run_id,
                job_record(INTEGRATION, **fields),
                job_record(UNIT_MACOS),
            )

        candidate = [
            *(
                run(CANDIDATE_RUNS + offset, lanes=[lane_record(LANE, 100)])
                for offset in range(5)
            ),
            run(205, cpus=5, lanes=[lane_record(LANE, 1)]),
        ]

        comparison = _compare_per_class(
            [
                run(BASELINE_RUNS + offset, lanes=[lane_record(LANE, 100)])
                for offset in range(5)
            ],
            candidate,
        )

        assert comparison.judgement.test_count_regressions == ()
        assert (
            LeftOut(
                arm=Arm.CANDIDATE,
                run="205/1",
                figure=f"lane:{LANE}",
                job=INTEGRATION,
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            )
            in comparison.left_out
        )

    def test_a_lane_cut_short_gives_no_guard_value_but_its_failure_rejects(
        self,
    ):
        failed = task_record(
            "test:integration:dev", seconds=None, outcome=TaskOutcome.FAILED
        )
        cut_short = run_record(
            205,
            job_record(
                INTEGRATION,
                conclusion=JobConclusion.FAILURE,
                tasks=[failed],
                lanes=[lane_record("test:integration:dev", 3)],
            ),
        )

        def arm(first: int) -> list:
            return _steady(
                first,
                lanes=[
                    lane_record("test:integration:dev", 3),
                    lane_record(LANE, 100),
                ],
            )

        comparison = _compare_per_class(
            arm(BASELINE_RUNS), [*arm(CANDIDATE_RUNS), cut_short]
        )

        assert comparison.judgement.test_count_regressions == ()
        assert comparison.verdict is Verdict.REJECTED
        assert [
            (entry.figure, entry.not_reported)
            for entry in comparison.left_out
            if entry.figure is not None and entry.figure.startswith("lane:")
        ] == [(f"lane:{LANE}", NotReportedReason.LANE_DID_NOT_FINISH)]

    def test_a_job_whose_log_was_not_read_is_left_out_for_its_speed(self):
        def arm(first: int) -> list:
            return _steady(
                first,
                tasks=[task_record("build:cli:dev")],
                lanes=[lane_record(LANE, 100)],
            )

        unread = run_record(
            205,
            job_record(INTEGRATION, unread_log=NotReportedReason.NO_JOB_LOG),
        )

        comparison = _compare_per_class(
            arm(BASELINE_RUNS), [*arm(CANDIDATE_RUNS), unread]
        )

        assert comparison.judgement.test_count_regressions == ()
        assert [
            (entry.figure, entry.reason) for entry in comparison.left_out
        ] == [
            (INTEGRATION_FIGURE, LeftOutReason.LEFT_OUT_FOR_SPEED),
            (f"lane:{LANE}", LeftOutReason.VALUE_NOT_REPORTED),
        ]

    def test_each_repetition_counts_its_own_lane_in_the_guard(self):
        def arm(run_id: int, which: Arm, count: int) -> CiRunRecord:
            return _experiment_run(
                run_id, which, [60] * 5, lanes=[lane_record(LANE, count)]
            )

        comparison = _compare_per_class(
            [arm(100, Arm.BASELINE, 100)],
            [arm(200, Arm.CANDIDATE, 99)],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        assert comparison.judgement.test_count_regressions == (
            Regression(
                figure=f"lane:{SLUG} / {UBUNTU_LABEL}/{LANE}",
                kind=RegressionKind.LOWEST_COUNT_FELL,
                baseline=100.0,
                candidate=99.0,
            ),
        )
        assert comparison.verdict is Verdict.REJECTED


RELEASE_GUARD = "test:integration:release-guard"
RELEASE_GUARD_FIGURE = f"task:{SLUG} / {UBUNTU_LABEL}/{RELEASE_GUARD}"
FAST_SPEED = 1.1
SLOW_SPEED = 1.6


def _speed_run(
    run_id: int,
    arm: Arm,
    draws: Sequence[tuple[float, float]],
    *,
    first_repetition: int = 1,
    **job_fields,
) -> CiRunRecord:
    """An experiment run, each repetition an (all-core, release guard) pair."""
    return run_record(
        run_id,
        job_record(_gate_name(arm, 1), seconds=5.0, os=OperatingSystem.UBUNTU),
        *(
            job_record(
                _repetition_name(arm, UBUNTU_LABEL, first_repetition + offset),
                seconds=guard + 60.0,
                os=OperatingSystem.UBUNTU,
                labels=(UBUNTU_LABEL,),
                speed=runner_speed(speed),
                tasks=[task_record(RELEASE_GUARD, seconds=guard)],
                **job_fields,
            )
            for offset, (speed, guard) in enumerate(draws)
        ),
    )


def _fast(*guards: float) -> list[tuple[float, float]]:
    return [(FAST_SPEED, guard) for guard in guards]


def _slow(*guards: float) -> list[tuple[float, float]]:
    return [(SLOW_SPEED, guard) for guard in guards]


def _by_speed(
    baseline: Sequence[tuple[float, float]],
    candidate: Sequence[tuple[float, float]],
    figure: str = RELEASE_GUARD_FIGURE,
    classification: RunnerSpeedClassification | None = None,
) -> ArmComparison:
    return _compare_per_class(
        [_speed_run(100, Arm.BASELINE, baseline)],
        [_speed_run(200, Arm.CANDIDATE, candidate)],
        figure,
        stratum=UBUNTU,
        classification=classification or fast_and_slow(),
    )


def _pooled_release_guard_regressions(
    baseline: Sequence[tuple[float, float]],
    candidate: Sequence[tuple[float, float]],
) -> list[RegressionKind]:
    pooled = _compare_pooled(
        [_speed_run(100, Arm.BASELINE, baseline)],
        [_speed_run(200, Arm.CANDIDATE, candidate)],
        RELEASE_GUARD_FIGURE,
        stratum=UBUNTU,
    )
    assert pooled.verdict is Verdict.REJECTED
    return [
        regression.kind
        for regression in pooled.regressions
        if regression.figure == RELEASE_GUARD_FIGURE
    ]


def _release_guard_spreads(
    comparison: ArmComparison, name: str
) -> tuple[Spread | None, Spread | None]:
    [spreads] = [
        each
        for each in _class(comparison, name).spreads
        if each.figure == RELEASE_GUARD_FIGURE
    ]
    return spreads.baseline, spreads.candidate


def _medians(comparison: ArmComparison, name: str) -> tuple[float, float]:
    baseline, candidate = _release_guard_spreads(comparison, name)
    assert baseline is not None and candidate is not None
    return baseline.median, candidate.median


def _ranges(comparison: ArmComparison, name: str) -> list[tuple[float, float]]:
    return [
        (spread.minimum, spread.maximum)
        for spread in _release_guard_spreads(comparison, name)
        if spread is not None
    ]


def _class(comparison: ArmComparison, name: str) -> SpeedClassComparison:
    [found] = [
        each
        for each in comparison.judgement.speed_classes
        if each.speed_class == name
    ]
    return found


FAST_GUARDS = (720.0, 780.0, 830.0, 850.0, 870.0, 920.0, 970.0)
SLOW_GUARDS = (1087.0, 1097.0, 1107.0, 1117.0, 1127.0)


class TestJudgingWithinSpeedClasses:
    def test_e1s_draw_is_too_few_runs_naming_what_each_class_lacks(self):
        comparison = _by_speed(
            [
                *_fast(766.0, 800.0, 830.0, 841.0, 880.0, 915.0),
                *_slow(1078.0, 1090.0, 1102.4, 1149.0),
            ],
            [
                *_fast(790.0, 832.2, 905.0),
                *_slow(1078.0, 1085.0, 1100.0, 1106.9, 1120.0, 1135.0, 1149.0),
            ],
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        fast, slow = comparison.judgement.speed_classes
        assert (fast.speed_class, fast.verdict) == (
            "fast",
            ClassVerdict.TOO_THIN,
        )
        assert (fast.baseline_needs, fast.candidate_needs) == (0, 2)
        assert (slow.speed_class, slow.verdict) == (
            "slow",
            ClassVerdict.TOO_THIN,
        )
        assert (slow.baseline_needs, slow.candidate_needs) == (1, 0)
        assert Judged(comparison).regressions == ()
        assert _medians(comparison, "fast") == (835.5, 832.2)
        assert _medians(comparison, "slow") == (1096.2, 1106.9)

    def test_equal_arms_on_an_uneven_draw_are_within_noise(self):
        baseline = [
            *_fast(766.0, 800.0, 820.0, 835.5, 860.0, 890.0, 915.0),
            *_slow(1078.0, 1085.0, 1096.2, 1120.0, 1149.0),
        ]
        candidate = [
            *_fast(766.0, 800.0, 832.2, 870.0, 915.0),
            *_slow(1078.0, 1090.0, 1100.0, 1106.9, 1120.0, 1135.0, 1149.0),
        ]

        comparison = _by_speed(baseline, candidate)

        assert comparison.verdict is Verdict.WITHIN_NOISE
        assert Judged(comparison).regressions == ()
        assert _ranges(comparison, "fast") == [(766.0, 915.0)] * 2
        assert _ranges(comparison, "slow") == [(1078.0, 1149.0)] * 2
        assert _medians(comparison, "fast") == (835.5, 832.2)
        assert _medians(comparison, "slow") == (1096.2, 1106.9)
        assert _pooled_release_guard_regressions(baseline, candidate) == [
            RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT
        ]

    def test_one_judged_class_decides_while_the_other_is_too_thin(self):
        baseline = [
            *_fast(800.0, 810.0, 820.0, 830.0, 840.0, 850.0),
            *_slow(1100.0, 1110.0),
        ]
        candidate = [
            *_fast(700.0, 710.0, 720.0, 730.0, 900.0, 910.0),
            *_slow(1100.0, 1110.0, 1120.0),
        ]

        comparison = _by_speed(baseline, candidate)

        assert comparison.verdict is Verdict.ACCEPTED
        fast = _class(comparison, "fast")
        assert fast.verdict is ClassVerdict.ACCEPTED
        assert (fast.baseline_runs, fast.candidate_runs) == (6, 6)
        assert _pooled_release_guard_regressions(baseline, candidate) == [
            RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT
        ]
        slow = _class(comparison, "slow")
        assert slow.verdict is ClassVerdict.TOO_THIN
        assert (slow.baseline_needs, slow.candidate_needs) == (3, 2)

    def test_every_judged_class_below_its_baseline_minimum_is_accepted(self):
        comparison = _by_speed(
            [
                *_fast(800.0, 810.0, 820.0, 830.0, 840.0),
                *_slow(1100.0, 1110.0, 1120.0, 1130.0, 1140.0),
            ],
            [
                *_fast(700.0, 710.0, 720.0, 730.0, 740.0),
                *_slow(1000.0, 1010.0, 1020.0, 1030.0, 1040.0),
            ],
        )

        assert comparison.verdict is Verdict.ACCEPTED
        assert _class(comparison, "fast").verdict is ClassVerdict.ACCEPTED
        assert _class(comparison, "slow").verdict is ClassVerdict.ACCEPTED

    def test_one_class_below_its_baseline_minimum_and_one_within_noise(self):
        comparison = _by_speed(
            [
                *_fast(800.0, 810.0, 820.0, 830.0, 840.0),
                *_slow(1100.0, 1110.0, 1120.0, 1130.0, 1140.0),
            ],
            [
                *_fast(700.0, 710.0, 720.0, 730.0, 740.0),
                *_slow(1100.0, 1110.0, 1120.0, 1130.0, 1140.0),
            ],
        )

        assert comparison.verdict is Verdict.WITHIN_NOISE
        assert _class(comparison, "fast").verdict is ClassVerdict.ACCEPTED
        assert _class(comparison, "slow").verdict is ClassVerdict.WITHIN_NOISE

    def test_a_class_only_the_candidate_drew_is_too_thin(self):
        comparison = _by_speed(
            _fast(*FAST_GUARDS[:5]),
            [*_fast(*FAST_GUARDS[:5]), *_slow(1100.0) * 3],
        )

        slow = _class(comparison, "slow")
        assert (slow.baseline_runs, slow.candidate_runs) == (0, 3)
        assert (slow.baseline_needs, slow.candidate_needs) == (5, 2)
        assert slow.verdict is ClassVerdict.TOO_THIN

    def test_a_class_neither_arm_drew_is_not_listed(self):
        three = dataclasses.replace(
            fast_and_slow_entry(),
            classes=(
                FAST,
                EntryClass(
                    name="middle 1",
                    observed=Span(Fraction("1.36"), Fraction("1.37")),
                    class_span=Span(Fraction("1.35"), Fraction("1.38")),
                ),
                SLOW,
            ),
        )

        comparison = _by_speed(
            [*_fast(*FAST_GUARDS[:5]), *_slow(*SLOW_GUARDS)],
            [*_fast(*FAST_GUARDS[:5]), *_slow(*SLOW_GUARDS)],
            classification=fast_and_slow(three),
        )

        assert [c.speed_class for c in comparison.judgement.speed_classes] == [
            "fast",
            "slow",
        ]

    def test_the_figure_under_tests_spread_is_shown_per_class_and_arm(self):
        comparison = _by_speed(
            [*_fast(*FAST_GUARDS[:5]), *_slow(*SLOW_GUARDS)],
            [*_fast(*FAST_GUARDS[:5]), *_slow(*SLOW_GUARDS)],
        )

        [spread] = [
            each
            for each in _class(comparison, "slow").spreads
            if each.figure == RELEASE_GUARD_FIGURE
        ]
        assert spread.baseline == Spread(
            median=1107.0, minimum=1087.0, maximum=1127.0, values=5
        )
        assert _class(comparison, "slow").baseline_runs == 5


class TestRejectedWithinAClass:
    @pytest.mark.parametrize(
        ("figure", "kind", "candidate_fields"),
        [
            (
                RELEASE_GUARD_FIGURE,
                RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                {"guard": 1200.0},
            ),
            (
                f"crates:{SLUG} / {UBUNTU_LABEL}/{RELEASE_GUARD}",
                RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                {"crates": 9},
            ),
            (
                f"job:{SLUG} / {UBUNTU_LABEL}",
                RegressionKind.ABOVE_THE_BASELINE_MAXIMUM,
                {"job_seconds": 2000.0},
            ),
        ],
    )
    def test_a_regression_in_one_judged_class_rejects_naming_it(
        self, figure, kind, candidate_fields
    ):
        def slow_run(
            run_id: int, arm: Arm, *, guard=1100.0, crates=0, job_seconds=None
        ):
            return run_record(
                run_id,
                *(
                    job_record(
                        _repetition_name(arm, UBUNTU_LABEL, rep),
                        seconds=job_seconds or 1160.0,
                        os=OperatingSystem.UBUNTU,
                        labels=(UBUNTU_LABEL,),
                        speed=runner_speed(SLOW_SPEED),
                        tasks=[
                            task_record(
                                RELEASE_GUARD, seconds=guard, crates=crates
                            )
                        ],
                    )
                    for rep in range(1, 6)
                ),
            )

        comparison = _compare_per_class(
            [slow_run(100, Arm.BASELINE)],
            [slow_run(200, Arm.CANDIDATE, **candidate_fields)],
            RELEASE_GUARD_FIGURE,
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        assert comparison.verdict is Verdict.REJECTED
        slow = _class(comparison, "slow")
        assert slow.verdict is ClassVerdict.REJECTED
        assert [(r.figure, r.kind) for r in slow.regressions] == [
            (figure, kind)
        ]


class TestTheOverallVerdict:
    @pytest.mark.parametrize(
        ("classes", "guard", "failed", "verdict"),
        [
            ((), False, False, Verdict.TOO_FEW_RUNS),
            ((ClassVerdict.TOO_THIN,), False, False, Verdict.TOO_FEW_RUNS),
            ((ClassVerdict.TOO_THIN,), True, False, Verdict.REJECTED),
            ((ClassVerdict.TOO_THIN,), False, True, Verdict.REJECTED),
            ((), True, False, Verdict.REJECTED),
            ((ClassVerdict.ACCEPTED,), False, False, Verdict.ACCEPTED),
            (
                (ClassVerdict.ACCEPTED, ClassVerdict.ACCEPTED),
                False,
                False,
                Verdict.ACCEPTED,
            ),
            (
                (ClassVerdict.ACCEPTED, ClassVerdict.TOO_THIN),
                False,
                False,
                Verdict.ACCEPTED,
            ),
            (
                (ClassVerdict.ACCEPTED, ClassVerdict.WITHIN_NOISE),
                False,
                False,
                Verdict.WITHIN_NOISE,
            ),
            ((ClassVerdict.WITHIN_NOISE,), False, False, Verdict.WITHIN_NOISE),
            (
                (ClassVerdict.ACCEPTED, ClassVerdict.REJECTED),
                False,
                False,
                Verdict.REJECTED,
            ),
            ((ClassVerdict.ACCEPTED,), True, False, Verdict.REJECTED),
            ((ClassVerdict.ACCEPTED,), False, True, Verdict.REJECTED),
        ],
    )
    def test_the_class_verdicts_and_guards_map_to_one_verdict(
        self, classes, guard, failed, verdict
    ):
        assert (
            overall_verdict(
                classes,
                test_count_regressed=guard,
                a_candidate_task_failed=failed,
            )
            is verdict
        )


NOT_REPORTED_SPEED = NO_RUNNER_SPEED_LINE


class TestJobsLeftOutForSpeed:
    def test_a_figure_every_job_of_which_is_speed_not_reported_is_too_few(
        self,
    ):
        comparison = _compare_per_class(
            [
                _experiment_run(
                    100, Arm.BASELINE, [60] * 5, speed=NOT_REPORTED_SPEED
                )
            ],
            [
                _experiment_run(
                    200, Arm.CANDIDATE, [60] * 5, speed=NOT_REPORTED_SPEED
                )
            ],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert comparison.judgement.speed_classes == ()
        assert len(comparison.left_out) == 10
        assert {entry.reason for entry in comparison.left_out} == {
            LeftOutReason.LEFT_OUT_FOR_SPEED
        }
        assert {entry.speed for entry in comparison.left_out} == {
            SpeedNotReported(
                not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
            )
        }

    @pytest.mark.parametrize(
        "speed_fields",
        [
            {"speed": NOT_REPORTED_SPEED},
            {"labels": ("ubuntu-24.04",)},
            {"speed": runner_speed(1.35)},
            {"speed": runner_speed(1.9)},
        ],
        ids=["not reported", "another label", "unclassified", "beyond"],
    )
    def test_a_failed_task_in_a_job_left_out_for_speed_rejects(
        self, speed_fields
    ):
        fields = {
            "labels": (UBUNTU_LABEL,),
            "speed": runner_speed(FAST_SPEED),
            **speed_fields,
        }
        failing = _experiment_run(
            200,
            Arm.CANDIDATE,
            [60],
            tasks=[task_record(RELEASE_GUARD, outcome=TaskOutcome.FAILED)],
            **fields,
        )

        comparison = _compare_per_class(
            [_speed_run(100, Arm.BASELINE, _fast(800.0))],
            [failing],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.failing_candidate_tasks != ()

    def test_a_job_beyond_the_class_spans_asks_for_a_recalibration(self):
        comparison = _by_speed(
            _fast(*FAST_GUARDS[:5]), [*_fast(*FAST_GUARDS[:5]), (1.9, 800.0)]
        )

        assert comparison.judgement.recalibration_needed is True

    def test_a_job_on_another_label_asks_for_no_recalibration(self):
        other_label = _experiment_run(
            201,
            Arm.CANDIDATE,
            [60],
            first_repetition=6,
            labels=("ubuntu-24.04",),
            speed=runner_speed(FAST_SPEED),
        )

        comparison = _compare_per_class(
            [_speed_run(100, Arm.BASELINE, _fast(*FAST_GUARDS[:5]))],
            [
                _speed_run(200, Arm.CANDIDATE, _fast(*FAST_GUARDS[:5])),
                other_label,
            ],
            RELEASE_GUARD_FIGURE,
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        assert comparison.judgement.recalibration_needed is False
        assert [
            entry.speed
            for entry in comparison.left_out
            if entry.reason is LeftOutReason.LEFT_OUT_FOR_SPEED
        ] == [
            NotCalibratedFor(
                reason=SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED
            )
        ]

    def test_an_entry_on_another_probe_leaves_every_job_out_and_asks(self):
        comparison = _by_speed(
            _fast(*FAST_GUARDS[:5]),
            _fast(*FAST_GUARDS[:5]),
            classification=fast_and_slow(fast_and_slow_entry("0" * 16)),
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert comparison.judgement.recalibration_needed is True

    def test_the_calibration_applied_is_named(self):
        comparison = _by_speed(_fast(800.0), _fast(800.0))

        assert comparison.judgement.calibration == SOURCE

    def test_an_uncalibrated_stratum_names_no_calibration(self):
        comparison = _compare_per_class(
            _steady(BASELINE_RUNS), _steady(CANDIDATE_RUNS)
        )

        assert comparison.judgement.calibration is None
        assert [c.speed_class for c in comparison.judgement.speed_classes] == [
            "every runner (uncalibrated)"
        ]
        assert comparison.stratum_uncalibrated is True
        assert comparison.pooled_across_speed_classes is False


def _guard_arm(
    first: int, arm: Arm, counts: Sequence[tuple[float, int | None]]
) -> list[CiRunRecord]:
    runs = []
    for offset, (speed, count) in enumerate(counts):
        runs.append(
            _speed_run(
                first + offset,
                arm,
                [(speed, 800.0)],
                first_repetition=offset + 1,
                lanes=[] if count is None else [lane_record(LANE, count)],
            )
        )
    return runs


REPETITION_LANE = f"lane:{SLUG} / {UBUNTU_LABEL}/{LANE}"


def _guarded(
    baseline: Sequence[tuple[float, int | None]],
    candidate: Sequence[tuple[float, int | None]],
) -> ArmComparison:
    return _compare_per_class(
        _guard_arm(100, Arm.BASELINE, baseline),
        _guard_arm(200, Arm.CANDIDATE, candidate),
        RELEASE_GUARD_FIGURE,
        stratum=UBUNTU,
        classification=fast_and_slow(),
    )


class TestTheTestCountGuard:
    def test_a_count_below_the_stratums_lowest_from_another_class_rejects(
        self,
    ):
        comparison = _guarded(
            [(FAST_SPEED, 100)] * 5 + [(SLOW_SPEED, 98)],
            [(FAST_SPEED, 97)] + [(FAST_SPEED, 100)] * 4,
        )

        assert comparison.judgement.test_count_regressions == (
            Regression(
                figure=REPETITION_LANE,
                kind=RegressionKind.LOWEST_COUNT_FELL,
                baseline=98.0,
                candidate=97.0,
            ),
        )
        assert comparison.verdict is Verdict.REJECTED

    def test_a_count_below_one_classs_lowest_but_not_the_stratums_is_kept(
        self,
    ):
        comparison = _guarded(
            [(FAST_SPEED, 100)] * 5 + [(SLOW_SPEED, 98)],
            [(FAST_SPEED, 99)] + [(FAST_SPEED, 100)] * 4,
        )

        assert comparison.judgement.test_count_regressions == ()

    @pytest.mark.parametrize(
        "speed", [1.35, 1.9], ids=["unclassified", "beyond"]
    )
    def test_a_job_left_out_for_speed_still_counts_toward_the_guard(
        self, speed
    ):
        comparison = _guarded(
            [(FAST_SPEED, 100)] * 2, [(FAST_SPEED, 100), (speed, 90)]
        )

        assert [
            r.candidate for r in comparison.judgement.test_count_regressions
        ] == [90.0]

    def test_a_job_speed_not_reported_still_counts_toward_the_guard(self):
        not_reported = _experiment_run(
            201,
            Arm.CANDIDATE,
            [60],
            first_repetition=2,
            speed=NOT_REPORTED_SPEED,
            lanes=[lane_record(LANE, 90)],
        )

        comparison = _compare_per_class(
            _guard_arm(100, Arm.BASELINE, [(FAST_SPEED, 100)] * 2),
            [
                *_guard_arm(200, Arm.CANDIDATE, [(FAST_SPEED, 100)]),
                not_reported,
            ],
            RELEASE_GUARD_FIGURE,
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        assert [
            r.candidate for r in comparison.judgement.test_count_regressions
        ] == [90.0]

    def test_with_2_runs_an_arm_a_fallen_count_rejects(self):
        comparison = _guarded(
            [(FAST_SPEED, 100)] * 2, [(FAST_SPEED, 100), (FAST_SPEED, 99)]
        )

        assert comparison.verdict is Verdict.REJECTED

    def test_a_lane_no_candidate_job_ran_is_absent_from_the_candidate(self):
        comparison = _guarded(
            [(SLOW_SPEED, 100)], [(FAST_SPEED, None), (1.9, None)]
        )

        assert comparison.judgement.test_count_regressions == (
            Regression(
                figure=REPETITION_LANE,
                kind=RegressionKind.ABSENT_FROM_THE_CANDIDATE,
                baseline=100.0,
                candidate=0.0,
            ),
        )

    def test_a_lane_run_only_in_candidate_jobs_left_out_for_speed_is_present(
        self,
    ):
        comparison = _guarded([(SLOW_SPEED, 100)], [(1.9, 100)])

        assert comparison.judgement.test_count_regressions == ()

    def test_a_lane_only_the_candidate_ran_is_not_judged_by_the_guard(self):
        comparison = _guarded([(FAST_SPEED, None)], [(FAST_SPEED, 5)])

        assert comparison.judgement.test_count_regressions == ()
        assert comparison.judgement.test_count_not_judged == ()

    def test_a_lane_the_candidate_ran_with_no_reported_count_is_not_judged(
        self,
    ):
        uncounted = _experiment_run(
            200,
            Arm.CANDIDATE,
            [60],
            labels=(UBUNTU_LABEL,),
            speed=runner_speed(FAST_SPEED),
            lanes=[lane_record(LANE, NotReportedReason.NO_RUNNER_SUMMARY)],
        )

        comparison = _compare_per_class(
            _guard_arm(100, Arm.BASELINE, [(FAST_SPEED, 100)]),
            [uncounted],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        assert comparison.judgement.test_count_regressions == ()
        assert comparison.judgement.test_count_not_judged == (
            NotJudged(
                figure=REPETITION_LANE, baseline_values=1, candidate_values=0
            ),
        )


UNIT_UBUNTU_FIGURE = f"job:{UNIT_UBUNTU}"


def _main_run(run_id: int, speed, *, name: str = UNIT_UBUNTU) -> CiRunRecord:
    return run_record(
        run_id,
        job_record(
            name,
            os=OperatingSystem.UBUNTU,
            labels=(UBUNTU_LABEL,),
            speed=speed,
        ),
        event=RunEvent.PUSH,
        critical_path=main_path(),
    )


class TestPostMergeComparisons:
    def test_each_sides_runs_are_judged_per_class_and_a_thin_class_reported(
        self,
    ):
        before = [
            *(_main_run(100 + n, runner_speed(FAST_SPEED)) for n in range(6)),
            *(_main_run(110 + n, runner_speed(SLOW_SPEED)) for n in range(3)),
        ]
        after = [
            *(_main_run(200 + n, runner_speed(FAST_SPEED)) for n in range(6)),
            *(_main_run(210 + n, runner_speed(SLOW_SPEED)) for n in range(6)),
        ]

        comparison = _compare_per_class(
            before,
            after,
            UNIT_UBUNTU_FIGURE,
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        fast, slow = comparison.judgement.speed_classes
        assert (fast.baseline_runs, fast.candidate_runs, fast.verdict) == (
            6,
            6,
            ClassVerdict.WITHIN_NOISE,
        )
        assert (slow.baseline_runs, slow.candidate_runs, slow.verdict) == (
            3,
            6,
            ClassVerdict.TOO_THIN,
        )
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_records_from_before_the_probe_are_left_out_never_pooled(self):
        before = [
            *(_main_run(100 + n, NOT_REPORTED_SPEED) for n in range(3)),
            *(_main_run(110 + n, runner_speed(FAST_SPEED)) for n in range(6)),
        ]
        after = [_main_run(200 + n, runner_speed(FAST_SPEED)) for n in range(6)]

        comparison = _compare_per_class(
            before,
            after,
            UNIT_UBUNTU_FIGURE,
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        [fast] = comparison.judgement.speed_classes
        assert (fast.baseline_runs, fast.candidate_runs) == (6, 6)
        assert comparison.verdict is Verdict.WITHIN_NOISE
        assert [
            (entry.arm, entry.run, entry.reason)
            for entry in comparison.left_out
        ] == [
            (Arm.BASELINE, f"{run_id}/1", LeftOutReason.LEFT_OUT_FOR_SPEED)
            for run_id in (100, 101, 102)
        ]
        assert [
            entry.speed.reason for entry in comparison.left_out if entry.speed
        ] == [SpeedLeftOutReason.SPEED_NOT_REPORTED] * 3

    def test_a_shell_form_job_without_the_probe_gives_too_few_runs(self):
        def arm(first: int) -> list:
            return [
                _main_run(first + n, NOT_REPORTED_SPEED, name="CI passed")
                for n in range(5)
            ]

        comparison = _compare_per_class(
            arm(100),
            arm(200),
            "job:CI passed",
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert {entry.job for entry in comparison.left_out} == {"CI passed"}


MACOS_LABEL_CLASSES = fast_and_slow(
    dataclasses.replace(
        fast_and_slow_entry(), stratum=MACOS_ON_3, runner_label=MACOS_LABEL
    )
)


def _path_run(run_id: int, integration_speed, unit_speed) -> CiRunRecord:
    return run_record(
        run_id,
        job_record(INTEGRATION, labels=(MACOS_LABEL,), speed=integration_speed),
        job_record(UNIT_MACOS, labels=(MACOS_LABEL,), speed=unit_speed),
        critical_path=pull_request_path(jobs=(INTEGRATION, UNIT_MACOS)),
    )


class TestCriticalPathsInSpeedClasses:
    def _compare_paths(self, baseline, candidate) -> ArmComparison:
        return _compare_per_class(
            baseline,
            candidate,
            "critical-path",
            classification=MACOS_LABEL_CLASSES,
        )

    def test_a_path_through_two_classes_is_left_out(self):
        slow = runner_speed(SLOW_SPEED)
        spanning = _path_run(105, runner_speed(FAST_SPEED), slow)

        comparison = self._compare_paths(
            [*(_path_run(100 + n, slow, slow) for n in range(5)), spanning],
            [_path_run(200 + n, slow, slow) for n in range(5)],
        )

        assert (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure="critical-path",
                job=None,
                reason=LeftOutReason.PATH_SPANS_SPEED_CLASSES,
            )
            in comparison.left_out
        )

    def test_a_path_with_a_job_left_out_for_speed_is_left_out_with_it(self):
        slow = runner_speed(SLOW_SPEED)
        unplaced = _path_run(105, NOT_REPORTED_SPEED, slow)

        comparison = self._compare_paths(
            [*(_path_run(100 + n, slow, slow) for n in range(5)), unplaced],
            [_path_run(200 + n, slow, slow) for n in range(5)],
        )

        assert (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure="critical-path",
                job=INTEGRATION,
                reason=LeftOutReason.LEFT_OUT_FOR_SPEED,
                speed=SpeedNotReported(
                    not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
                ),
            )
            in comparison.left_out
        )

    def test_a_path_wholly_in_one_class_is_judged_only_there(self):
        slow = runner_speed(SLOW_SPEED)
        fast = runner_speed(FAST_SPEED)
        baseline = [
            *(_path_run(100 + n, slow, slow) for n in range(5)),
            *(_path_run(110 + n, fast, fast) for n in range(2)),
        ]

        comparison = self._compare_paths(
            baseline,
            [
                *(_path_run(200 + n, slow, slow) for n in range(5)),
                _path_run(210, fast, fast),
            ],
        )

        slow_class = _class(comparison, "slow")
        assert (slow_class.baseline_runs, slow_class.candidate_runs) == (5, 5)
        assert _class(comparison, "fast").baseline_runs == 2


def _crossing_run(run_id: int, ubuntu_speed) -> CiRunRecord:
    slow = runner_speed(SLOW_SPEED)
    return run_record(
        run_id,
        job_record(INTEGRATION, labels=(MACOS_LABEL,), speed=slow),
        job_record(
            UNIT_UBUNTU,
            os=OperatingSystem.UBUNTU,
            labels=(UBUNTU_LABEL,),
            speed=ubuntu_speed,
        ),
        critical_path=pull_request_path(jobs=(UNIT_UBUNTU, INTEGRATION)),
    )


class TestCriticalPathsThroughAnotherStratum:
    @staticmethod
    def _compare_paths(baseline, candidate) -> ArmComparison:
        return _compare_per_class(
            baseline,
            candidate,
            "critical-path",
            classification=MACOS_LABEL_CLASSES,
            other_strata={UBUNTU: fast_and_slow()},
        )

    @staticmethod
    def _arm(first: int, ubuntu_speeds) -> list[CiRunRecord]:
        return [
            _crossing_run(first + offset, speed)
            for offset, speed in enumerate(ubuntu_speeds)
        ]

    def test_a_path_whose_other_strata_jobs_share_one_class_is_judged(self):
        fast = runner_speed(FAST_SPEED)

        comparison = self._compare_paths(
            self._arm(100, [fast] * 5), self._arm(200, [fast] * 5)
        )

        slow_class = _class(comparison, "slow")
        assert (slow_class.baseline_runs, slow_class.candidate_runs) == (5, 5)
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_paths_whose_ubuntu_jobs_differ_in_class_between_arms_are_left_out(
        self,
    ):
        fast, slow = runner_speed(FAST_SPEED), runner_speed(SLOW_SPEED)

        comparison = self._compare_paths(
            self._arm(100, [fast] * 5), self._arm(200, [slow] * 5)
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert [
            (entry.arm, entry.run)
            for entry in comparison.left_out
            if entry.reason
            is LeftOutReason.PATH_CROSSES_ANOTHER_STRATUMS_SPEED_CLASSES
        ] == [
            *((Arm.BASELINE, f"{100 + n}/1") for n in range(5)),
            *((Arm.CANDIDATE, f"{200 + n}/1") for n in range(5)),
        ]

    def test_a_path_through_an_unplaced_job_of_another_stratum_is_left_out(
        self,
    ):
        fast = runner_speed(FAST_SPEED)

        comparison = self._compare_paths(
            self._arm(100, [fast] * 5 + [NOT_REPORTED_SPEED]),
            self._arm(200, [fast] * 5),
        )

        assert (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure="critical-path",
                job=UNIT_UBUNTU,
                reason=LeftOutReason.LEFT_OUT_FOR_SPEED,
                speed=SpeedNotReported(
                    not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
                ),
            )
            in comparison.left_out
        )
        assert _class(comparison, "slow").baseline_runs == 5

    def test_a_path_through_a_job_reporting_no_os_is_left_out(self):
        fast = runner_speed(FAST_SPEED)
        unplaced = _crossing_run(105, fast)
        no_os = unplaced.model_copy(
            update={
                "jobs": tuple(
                    job.model_copy(
                        update={
                            "os": NotReported(
                                reason=NotReportedReason.NO_OS_LABEL
                            )
                        }
                    )
                    if job.name == UNIT_UBUNTU
                    else job
                    for job in unplaced.jobs
                )
            }
        )

        comparison = self._compare_paths(
            [*self._arm(100, [fast] * 5), no_os], self._arm(200, [fast] * 5)
        )

        assert (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure="critical-path",
                job=UNIT_UBUNTU,
                reason=LeftOutReason.PATH_JOB_IN_NO_STRATUM,
            )
            in comparison.left_out
        )
        assert _class(comparison, "slow").baseline_runs == 5

    def test_another_strata_job_beyond_its_spans_asks_no_recalibration(self):
        fast = runner_speed(FAST_SPEED)

        comparison = self._compare_paths(
            self._arm(100, [fast] * 5 + [runner_speed(2.5)]),
            self._arm(200, [fast] * 5),
        )

        assert comparison.judgement.recalibration_needed is False


class TestAClassWithoutTheFigureUnderTest:
    @staticmethod
    def _run(run_id: int, under_test_speed, other_speed) -> CiRunRecord:
        return run_record(
            run_id,
            job_record(
                UNIT_UBUNTU,
                os=OperatingSystem.UBUNTU,
                labels=(UBUNTU_LABEL,),
                speed=under_test_speed,
            ),
            job_record(
                CHECK_CLI,
                os=OperatingSystem.UBUNTU,
                labels=(UBUNTU_LABEL,),
                speed=other_speed,
            ),
            event=RunEvent.PUSH,
            critical_path=main_path(),
        )

    def test_its_placed_jobs_are_left_out_naming_why(self):
        fast, slow = runner_speed(FAST_SPEED), runner_speed(SLOW_SPEED)
        baseline = [self._run(100 + n, fast, fast) for n in range(5)]
        baseline.append(self._run(105, fast, slow))

        comparison = _compare_per_class(
            baseline,
            [self._run(200 + n, fast, fast) for n in range(5)],
            f"job:{UNIT_UBUNTU}",
            stratum=UBUNTU,
            classification=fast_and_slow(),
        )

        assert [c.speed_class for c in comparison.judgement.speed_classes] == [
            "fast"
        ]
        assert (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure=f"job:{CHECK_CLI}",
                job=CHECK_CLI,
                reason=LeftOutReason.NO_RUN_OF_THE_FIGURE_UNDER_TEST_IN_ITS_CLASS,
            )
            in comparison.left_out
        )


REPETITION_FIGURE = f"job:{SLUG} / {UBUNTU_LABEL}"
SET_ASIDE_ID = 4002
LANE_FIGURE = f"lane:{LANE}"
UNIT_MACOS_FIGURE = f"job:{UNIT_MACOS}"
DESIGN_AUTOMATION = "test:integration:design-automation"


def _rebuilt(run: CiRunRecord, index: int, **job_fields) -> CiRunRecord:
    """`run` with its job at `index` built afresh under its name and OS."""
    jobs = list(run.jobs)
    job = jobs[index]
    assert isinstance(job.os, Reported)
    jobs[index] = job_record(job.name, os=job.os.value, **job_fields)
    return run.model_copy(update={"jobs": tuple(jobs)})


def _with_job_id(run: CiRunRecord, index: int, job_id: int) -> CiRunRecord:
    jobs = list(run.jobs)
    jobs[index] = jobs[index].model_copy(update={"job_id": job_id})
    return run.model_copy(update={"jobs": tuple(jobs)})


def _set_aside(
    arm: Arm, run: str, figure: str, job: str, job_id: int = SET_ASIDE_ID
) -> LeftOut:
    return LeftOut(
        arm=arm,
        run=run,
        figure=figure,
        job=job,
        job_id=job_id,
        reason=LeftOutReason.SET_ASIDE_FOR_A_RE_RUN,
    )


def _left_out(
    arm: Arm,
    run: str,
    figure: str | None,
    job: str | None,
    reason: LeftOutReason,
    not_reported: NotReportedReason | None = None,
) -> LeftOut:
    return LeftOut(
        arm=arm,
        run=run,
        figure=figure,
        job=job,
        reason=reason,
        not_reported=not_reported,
    )


def _values(comparison: Judged, figure: str, arm: Arm) -> int:
    spread = _spread(comparison, figure, arm)
    assert spread is not None
    return spread.values


def _summed_lane_run(run_id: int, unit: JobRecord | None = None) -> CiRunRecord:
    return run_record(
        run_id,
        job_record(INTEGRATION, lanes=[lane_record(LANE, 100)]),
        unit or job_record(UNIT_MACOS, lanes=[lane_record(LANE, 20)]),
    )


def _lane_fell_to(count: float) -> Regression:
    return Regression(
        figure=LANE_FIGURE,
        kind=RegressionKind.LOWEST_COUNT_FELL,
        baseline=120.0,
        candidate=count,
    )


def _cut_short(**job_fields) -> dict:
    return {
        "conclusion": JobConclusion.FAILURE,
        "tasks": [task_record(DESIGN_AUTOMATION, outcome=TaskOutcome.FAILED)],
        **job_fields,
    }


class TestSetAsideJobs:
    def test_a_set_aside_repetition_gives_no_value_and_is_listed_once(
        self, compare
    ):
        run_a = _with_job_id(
            _experiment_run(100, Arm.BASELINE, [60] * 5), 2, SET_ASIDE_ID
        )
        run_b = _with_job_id(
            _experiment_run(101, Arm.BASELINE, [60] * 5), 2, 5002
        )

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                [run_a, run_b],
                [_experiment_run(200, Arm.CANDIDATE, [60] * 5)],
                REPETITION_FIGURE,
                stratum=UBUNTU,
                set_aside=set_aside,
            )

        without, with_it = compared(), compared([SET_ASIDE_ID])

        assert without.left_out == ()
        assert _values(without, REPETITION_FIGURE, Arm.BASELINE) == 10
        assert with_it.left_out == (
            _set_aside(
                Arm.BASELINE,
                "100/1",
                REPETITION_FIGURE,
                _repetition_name(Arm.BASELINE, UBUNTU_LABEL, 2),
            ),
        )
        assert _values(with_it, REPETITION_FIGURE, Arm.BASELINE) == 9

    def test_a_repetition_set_aside_gives_no_lane_count(self, compare):
        repetition_2 = _repetition_name(Arm.BASELINE, UBUNTU_LABEL, 2)
        baseline = _rebuilt(
            _experiment_run(
                100, Arm.BASELINE, [60] * 6, lanes=[lane_record(LANE, 100)]
            ),
            2,
            **_cut_short(job_id=SET_ASIDE_ID),
        )
        candidate = _experiment_run(
            200, Arm.CANDIDATE, [60] * 5, lanes=[lane_record(LANE, 99)]
        )
        fallen = Regression(
            figure=REPETITION_LANE,
            kind=RegressionKind.LOWEST_COUNT_FELL,
            baseline=100.0,
            candidate=99.0,
        )

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                [baseline],
                [candidate],
                REPETITION_FIGURE,
                stratum=UBUNTU,
                set_aside=set_aside,
            )

        without, with_it = compared(), compared([SET_ASIDE_ID])

        assert without.left_out == (
            _left_out(
                Arm.BASELINE,
                "100/1",
                REPETITION_LANE,
                repetition_2,
                LeftOutReason.VALUE_NOT_REPORTED,
                NotReportedReason.LANE_DID_NOT_FINISH,
            ),
        )
        assert with_it.left_out == (
            _set_aside(Arm.BASELINE, "100/1", REPETITION_FIGURE, repetition_2),
        )
        assert without.regressions == with_it.regressions == (fallen,)
        assert REPETITION_LANE not in {
            each.figure for each in with_it.not_judged
        }

    def test_a_run_sums_a_lane_over_its_jobs_not_set_aside(self, compare):
        cut_short = job_record(UNIT_MACOS, **_cut_short(job_id=SET_ASIDE_ID))
        baseline = [_summed_lane_run(BASELINE_RUNS + n) for n in range(5)]
        candidate = [
            *(_summed_lane_run(CANDIDATE_RUNS + n) for n in range(5)),
            _summed_lane_run(205, cut_short),
        ]

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(baseline, candidate, set_aside=set_aside)

        without, with_it = compared(), compared([SET_ASIDE_ID])

        assert without.left_out == (
            _left_out(
                Arm.CANDIDATE,
                "205/1",
                LANE_FIGURE,
                UNIT_MACOS,
                LeftOutReason.VALUE_NOT_REPORTED,
                NotReportedReason.LANE_DID_NOT_FINISH,
            ),
        )
        assert without.regressions == ()
        assert with_it.left_out == (
            _set_aside(Arm.CANDIDATE, "205/1", UNIT_MACOS_FIGURE, UNIT_MACOS),
        )
        assert with_it.regressions == (_lane_fell_to(100.0),)

    def test_a_set_aside_job_that_did_not_complete_stops_no_count(
        self, compare
    ):
        cancelled = job_record(
            UNIT_MACOS, conclusion=JobConclusion.CANCELLED, job_id=SET_ASIDE_ID
        )
        baseline = [_summed_lane_run(BASELINE_RUNS + n) for n in range(5)]
        candidate = [
            *(_summed_lane_run(CANDIDATE_RUNS + n) for n in range(5)),
            _summed_lane_run(205, cancelled),
        ]

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(baseline, candidate, set_aside=set_aside)

        without, with_it = compared(), compared([SET_ASIDE_ID])

        assert without.left_out == tuple(
            _left_out(
                Arm.CANDIDATE,
                "205/1",
                figure,
                UNIT_MACOS,
                LeftOutReason.DID_NOT_COMPLETE,
            )
            for figure in (UNIT_MACOS_FIGURE, LANE_FIGURE)
        )
        assert without.regressions == ()
        assert with_it.left_out == (
            _set_aside(Arm.CANDIDATE, "205/1", UNIT_MACOS_FIGURE, UNIT_MACOS),
        )
        assert with_it.regressions == (_lane_fell_to(100.0),)

    def test_a_set_aside_job_still_shows_which_jobs_run_a_lane(self, compare):
        def unit_only(run_id: int) -> CiRunRecord:
            return run_record(
                run_id, job_record(UNIT_MACOS, lanes=[lane_record(LANE, 120)])
            )

        run_a = _summed_lane_run(205)
        run_a = _with_job_id(run_a, 0, SET_ASIDE_ID)
        run_b = _summed_lane_run(206)
        run_b = _rebuilt(run_b, 0, conclusion=JobConclusion.CANCELLED)
        baseline = [unit_only(BASELINE_RUNS + n) for n in range(5)]
        candidate = [
            *(unit_only(CANDIDATE_RUNS + n) for n in range(5)),
            run_a,
            run_b,
        ]

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                baseline, candidate, UNIT_MACOS_FIGURE, set_aside=set_aside
            )

        without, with_it = compared(), compared([SET_ASIDE_ID])

        run_b_left_out = tuple(
            _left_out(
                Arm.CANDIDATE,
                "206/1",
                figure,
                INTEGRATION,
                LeftOutReason.DID_NOT_COMPLETE,
            )
            for figure in (INTEGRATION_FIGURE, LANE_FIGURE)
        )
        assert without.left_out == run_b_left_out
        assert without.regressions == ()
        assert with_it.left_out == (
            _set_aside(Arm.CANDIDATE, "205/1", INTEGRATION_FIGURE, INTEGRATION),
            *run_b_left_out,
        )
        assert with_it.regressions == (_lane_fell_to(20.0),)

    def test_a_set_aside_job_is_placed_in_no_speed_class(self):
        unclassified = _repetition_name(Arm.CANDIDATE, UBUNTU_LABEL, 5)
        candidate = _with_job_id(
            _speed_run(
                200,
                Arm.CANDIDATE,
                [*_fast(*FAST_GUARDS[:4]), (1.35, 800.0)],
            ),
            5,
            SET_ASIDE_ID,
        )

        def compared(set_aside: Sequence[int] = ()) -> ArmComparison:
            return _compare_per_class(
                [_speed_run(100, Arm.BASELINE, _fast(*FAST_GUARDS[:4]))],
                [candidate],
                RELEASE_GUARD_FIGURE,
                stratum=UBUNTU,
                classification=fast_and_slow(),
                set_aside=set_aside,
            )

        without, with_it = compared(), compared([SET_ASIDE_ID])

        assert without.verdict is Verdict.TOO_FEW_RUNS
        assert [
            (entry.reason, entry.job, entry.job_id)
            for entry in without.left_out
        ] == [(LeftOutReason.LEFT_OUT_FOR_SPEED, unclassified, None)]
        assert with_it.verdict is Verdict.TOO_FEW_RUNS
        assert with_it.left_out == (
            _set_aside(Arm.CANDIDATE, "200/1", REPETITION_FIGURE, unclassified),
        )

    def test_a_set_aside_job_beyond_the_spans_needs_no_recalibration(self):
        candidate = _with_job_id(
            _speed_run(
                200,
                Arm.CANDIDATE,
                [*_fast(*FAST_GUARDS[:5]), (1.9, 800.0)],
            ),
            6,
            SET_ASIDE_ID,
        )

        def compared(set_aside: Sequence[int] = ()) -> ArmComparison:
            return _compare_per_class(
                [_speed_run(100, Arm.BASELINE, _fast(*FAST_GUARDS[:5]))],
                [candidate],
                RELEASE_GUARD_FIGURE,
                stratum=UBUNTU,
                classification=fast_and_slow(),
                set_aside=set_aside,
            )

        assert compared().judgement.recalibration_needed is True
        assert compared([SET_ASIDE_ID]).judgement.recalibration_needed is False

    def test_a_set_aside_job_takes_precedence_over_its_cpu_count(self, compare):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105,
                job_record(INTEGRATION, cpus=4, job_id=SET_ASIDE_ID),
                critical_path=pull_request_path(seconds=None),
            ),
        ]
        path_not_reported = _left_out(
            Arm.BASELINE,
            "105/1",
            "critical-path",
            None,
            LeftOutReason.PATH_NOT_REPORTED,
            NotReportedReason.TARGET_DID_NOT_RUN,
        )

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                baseline, _steady(CANDIDATE_RUNS), set_aside=set_aside
            )

        assert compared().left_out == (
            _left_out(
                Arm.BASELINE,
                "105/1",
                INTEGRATION_FIGURE,
                INTEGRATION,
                LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            ),
            path_not_reported,
        )
        assert compared([SET_ASIDE_ID]).left_out == (
            _set_aside(Arm.BASELINE, "105/1", INTEGRATION_FIGURE, INTEGRATION),
            path_not_reported,
        )

    def test_a_set_aside_job_takes_precedence_over_its_speed(self):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105,
                job_record(
                    INTEGRATION, speed=NOT_REPORTED_SPEED, job_id=SET_ASIDE_ID
                ),
            ),
        ]

        def compared(set_aside: Sequence[int] = ()) -> ArmComparison:
            return _compare_per_class(
                baseline, _steady(CANDIDATE_RUNS), set_aside=set_aside
            )

        assert compared().left_out == (
            LeftOut(
                arm=Arm.BASELINE,
                run="105/1",
                figure=INTEGRATION_FIGURE,
                job=INTEGRATION,
                reason=LeftOutReason.LEFT_OUT_FOR_SPEED,
                speed=SpeedNotReported(
                    not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
                ),
            ),
        )
        assert compared([SET_ASIDE_ID]).left_out == (
            _set_aside(Arm.BASELINE, "105/1", INTEGRATION_FIGURE, INTEGRATION),
        )

    def test_a_failed_task_in_a_set_aside_candidate_job_does_not_reject(
        self, compare
    ):
        [failing] = TestFailingCandidateRuns._improved(
            CANDIDATE_RUNS + 5, runs=1, failing_run=CANDIDATE_RUNS + 5
        )
        candidate = [
            *TestFailingCandidateRuns._improved(CANDIDATE_RUNS),
            _with_job_id(failing, 0, SET_ASIDE_ID),
        ]

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                TestFailingCandidateRuns._baseline(),
                candidate,
                set_aside=set_aside,
            )

        without, with_it = compared(), compared([SET_ASIDE_ID])

        assert without.verdict is Verdict.REJECTED
        assert without.failing_candidate_tasks == (
            FailingTask(run="205/1", job=INTEGRATION, task="test:integration"),
        )
        assert with_it.verdict is Verdict.ACCEPTED
        assert with_it.failing_candidate_tasks == ()
        assert with_it.left_out == (
            _set_aside(Arm.CANDIDATE, "205/1", INTEGRATION_FIGURE, INTEGRATION),
        )

    def test_a_set_aside_job_in_a_run_left_out_as_not_qualifying(self, compare):
        gate_id = 4000
        other_os_id = 4003
        repetition_6 = _repetition_name(Arm.CANDIDATE, UBUNTU_LABEL, 6)
        red = _experiment_run(
            201,
            Arm.CANDIDATE,
            [50],
            first_repetition=6,
            gate=job_record(
                _gate_name(Arm.CANDIDATE, 1),
                os=OperatingSystem.UBUNTU,
                job_id=gate_id,
            ),
            tasks=[task_record("test:integration", outcome=TaskOutcome.FAILED)],
            job_id=SET_ASIDE_ID,
        )
        not_qualifying = red.model_copy(
            update={
                "jobs": [
                    *red.jobs,
                    job_record(INTEGRATION, job_id=other_os_id),
                ],
                "qualification": run_record(0, qualifying=False).qualification,
            }
        )

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                [_experiment_run(100, Arm.BASELINE, [60] * 5)],
                [
                    _experiment_run(200, Arm.CANDIDATE, [50] * 5),
                    not_qualifying,
                ],
                REPETITION_FIGURE,
                stratum=UBUNTU,
                qualifying_only=True,
                set_aside=set_aside,
            )

        without, with_it = (
            compared(),
            compared([gate_id, SET_ASIDE_ID, other_os_id]),
        )

        not_qualifying_entry = _left_out(
            Arm.CANDIDATE,
            "201/1",
            None,
            None,
            LeftOutReason.RUN_DOES_NOT_QUALIFY,
        )
        assert without.verdict is Verdict.REJECTED
        assert without.failing_candidate_tasks == (
            FailingTask(run="201/1", job=repetition_6, task="test:integration"),
        )
        assert without.left_out == (not_qualifying_entry,)
        assert with_it.verdict is Verdict.ACCEPTED
        assert with_it.failing_candidate_tasks == ()
        assert with_it.left_out == (
            not_qualifying_entry,
            _set_aside(Arm.CANDIDATE, "201/1", REPETITION_FIGURE, repetition_6),
        )

    @pytest.mark.parametrize(
        ("set_aside", "on_the_path"),
        [
            pytest.param(SET_ASIDE_ID, INTEGRATION, id="macos"),
            pytest.param(4001, UNIT_UBUNTU, id="ubuntu"),
        ],
    )
    def test_a_critical_path_through_a_set_aside_job_is_left_out(
        self, compare, set_aside, on_the_path
    ):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105,
                job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU, job_id=4001),
                job_record(INTEGRATION, job_id=SET_ASIDE_ID),
                job_record(UNIT_MACOS, cpus=4, job_id=4003),
                critical_path=pull_request_path(
                    jobs=(UNIT_UBUNTU, INTEGRATION, UNIT_MACOS)
                ),
            ),
        ]

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                baseline, _steady(CANDIDATE_RUNS), set_aside=set_aside
            )

        def off_the_cpu_count(figure: str) -> LeftOut:
            return _left_out(
                Arm.BASELINE,
                "105/1",
                figure,
                UNIT_MACOS,
                LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            )

        assert compared().left_out == (
            off_the_cpu_count(UNIT_MACOS_FIGURE),
            off_the_cpu_count("critical-path"),
        )
        assert compared([set_aside]).left_out == (
            *(
                [
                    _set_aside(
                        Arm.BASELINE, "105/1", INTEGRATION_FIGURE, INTEGRATION
                    )
                ]
                if on_the_path == INTEGRATION
                else []
            ),
            off_the_cpu_count(UNIT_MACOS_FIGURE),
            _set_aside(
                Arm.BASELINE, "105/1", "critical-path", on_the_path, set_aside
            ),
        )

    def test_a_critical_path_through_a_set_aside_job_gives_no_value(
        self, compare
    ):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105,
                job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU, job_id=4001),
                job_record(INTEGRATION),
                critical_path=pull_request_path(
                    jobs=(UNIT_UBUNTU, INTEGRATION)
                ),
            ),
        ]

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                baseline, _steady(CANDIDATE_RUNS), set_aside=set_aside
            )

        without, with_it = compared(), compared([4001])

        assert without.left_out == ()
        assert _values(without, "critical-path", Arm.BASELINE) == 6
        assert with_it.left_out == (
            _set_aside(
                Arm.BASELINE, "105/1", "critical-path", UNIT_UBUNTU, 4001
            ),
        )
        assert _values(with_it, "critical-path", Arm.BASELINE) == 5

    def test_a_set_aside_job_of_another_os_is_not_listed(self, compare):
        def arm(first: int) -> list:
            return [
                run_record(
                    first + offset,
                    job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU),
                    job_record(INTEGRATION, job_id=first + offset),
                )
                for offset in range(5)
            ]

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return compare(
                arm(BASELINE_RUNS),
                arm(CANDIDATE_RUNS),
                f"job:{UNIT_UBUNTU}",
                stratum=UBUNTU,
                set_aside=set_aside,
            )

        without, with_it = compared(), compared([BASELINE_RUNS])

        assert with_it.left_out == without.left_out == ()
        assert with_it.spreads == without.spreads

    def test_a_task_figure_whose_only_jobs_are_set_aside_is_unknown(
        self, compare
    ):
        candidate = [
            *_steady(CANDIDATE_RUNS),
            run_record(
                205,
                job_record(
                    CHECK_CLI, job_id=SET_ASIDE_ID, tasks=[task_record("lint")]
                ),
            ),
        ]
        figure = f"task:{CHECK_CLI}/lint"

        compare(_steady(BASELINE_RUNS), candidate, figure)
        with pytest.raises(UnknownFigureError, match=re.escape(figure)):
            compare(
                _steady(BASELINE_RUNS),
                candidate,
                figure,
                set_aside=[SET_ASIDE_ID],
            )

    def test_pooled_spreads_hold_no_value_of_a_set_aside_job(self):
        outlier = run_record(
            205,
            job_record(
                INTEGRATION,
                seconds=500.0,
                job_id=SET_ASIDE_ID,
                tasks=[
                    task_record("test:integration", outcome=TaskOutcome.FAILED)
                ],
                lanes=[lane_record(LANE, 7)],
            ),
        )
        baseline = _steady(
            BASELINE_RUNS, seconds=100.0, lanes=[lane_record(LANE, 100)]
        )
        candidate = [
            *_steady(
                CANDIDATE_RUNS, seconds=80.0, lanes=[lane_record(LANE, 100)]
            ),
            outlier,
        ]

        def compared(set_aside: Sequence[int] = ()) -> Judged:
            return _compare_pooled(baseline, candidate, set_aside=set_aside)

        without, with_it = compared(), compared([SET_ASIDE_ID])

        assert without.verdict is Verdict.REJECTED
        assert without.failing_candidate_tasks != ()
        assert _spread(without, INTEGRATION_FIGURE, Arm.CANDIDATE) == Spread(
            median=80.0, minimum=80.0, maximum=500.0, values=6
        )
        assert _spread(without, LANE_FIGURE, Arm.CANDIDATE) == Spread(
            median=100.0, minimum=7.0, maximum=100.0, values=6
        )
        assert with_it.verdict is Verdict.ACCEPTED
        assert with_it.failing_candidate_tasks == ()
        assert _spread(with_it, INTEGRATION_FIGURE, Arm.CANDIDATE) == Spread(
            median=80.0, minimum=80.0, maximum=80.0, values=5
        )
        assert _spread(with_it, LANE_FIGURE, Arm.CANDIDATE) == Spread(
            median=100.0, minimum=100.0, maximum=100.0, values=5
        )
        assert with_it.left_out == (
            _set_aside(Arm.CANDIDATE, "205/1", INTEGRATION_FIGURE, INTEGRATION),
        )


class TestAMacVmJob:
    MAC_VM = "Run unit tests (Mac VM)"

    def _mac_vm_run(self, *mac_vm_jobs: JobRecord, **run_fields) -> CiRunRecord:
        return run_record(
            CANDIDATE_RUNS + 5,
            job_record(INTEGRATION),
            *mac_vm_jobs,
            **run_fields,
        )

    def _left_out(
        self,
        job: str = MAC_VM,
        conclusion: JobConclusion = JobConclusion.SUCCESS,
    ) -> LeftOut:
        return LeftOut(
            arm=Arm.CANDIDATE,
            run=f"{CANDIDATE_RUNS + 5}/1",
            figure=None,
            job=job,
            reason=LeftOutReason.RUNS_IN_A_MAC_VM,
            conclusion=conclusion,
        )

    @pytest.mark.parametrize("name", [MAC_VM, INTEGRATION])
    @pytest.mark.parametrize("cpus", [None, 3, 4])
    def test_it_is_left_out_once_and_gives_no_figure(self, compare, name, cpus):
        without = compare(
            _steady(BASELINE_RUNS),
            [*_steady(CANDIDATE_RUNS), self._mac_vm_run()],
        )

        with_it = compare(
            _steady(BASELINE_RUNS),
            [
                *_steady(CANDIDATE_RUNS),
                self._mac_vm_run(
                    mac_vm_job_record(
                        name,
                        cpus=cpus,
                        seconds=9000.0,
                        tasks=[task_record("test:unit:tasks")],
                        lanes=[lane_record("test:unit:tasks", 7)],
                    )
                ),
            ],
        )

        assert without.left_out == ()
        assert with_it.left_out == (self._left_out(name),)
        assert with_it.spreads == without.spreads
        assert with_it.verdict == without.verdict

    def test_its_failed_task_rejects_no_candidate_and_is_told(self, compare):
        failing = mac_vm_job_record(
            self.MAC_VM,
            conclusion=JobConclusion.FAILURE,
            tasks=[task_record("test:unit:tasks", outcome=TaskOutcome.FAILED)],
        )

        comparison = compare(
            _steady(BASELINE_RUNS),
            [*_steady(CANDIDATE_RUNS), self._mac_vm_run(failing)],
        )

        assert comparison.failing_candidate_tasks == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE
        assert comparison.left_out == (
            self._left_out(conclusion=JobConclusion.FAILURE),
        )

    def test_it_is_left_out_of_a_run_that_does_not_qualify(self, compare):
        run = self._mac_vm_run(mac_vm_job_record(self.MAC_VM), qualifying=False)

        comparison = compare(
            _steady(BASELINE_RUNS),
            [*_steady(CANDIDATE_RUNS), run],
            qualifying_only=True,
        )

        assert comparison.left_out == (
            self._left_out(),
            self._left_out().model_copy(
                update={
                    "job": None,
                    "conclusion": None,
                    "reason": LeftOutReason.RUN_DOES_NOT_QUALIFY,
                }
            ),
        )

    def test_a_skipped_one_is_not_listed(self, compare):
        skipped = mac_vm_job_record(
            self.MAC_VM, conclusion=JobConclusion.SKIPPED
        )

        comparison = compare(
            _steady(BASELINE_RUNS),
            [*_steady(CANDIDATE_RUNS), self._mac_vm_run(skipped)],
        )

        assert comparison.left_out == ()
