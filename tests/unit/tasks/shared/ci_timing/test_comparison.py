import json
import re
from collections.abc import Sequence
from fractions import Fraction

import pytest

from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.comparison import (
    MINIMUM_RUNS_PER_ARM,
    Arm,
    ArmComparison,
    ExactSpread,
    FailingTask,
    FigureSpread,
    LeftOut,
    NotJudged,
    Regression,
    RegressionKind,
    Spread,
    Verdict,
    comparison_text,
    exact_spread,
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
    RunCriticalPath,
)
from tasks.shared.ci_timing.stratum import Stratum
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.ci_timing.doubles import (
    job_record,
    lane_record,
    main_path,
    pull_request_path,
    run_record,
    task_record,
)

EXAMPLE = (
    REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/comparison-example.json"
)
INTEGRATION = "Run integration tests (macos-latest)"
UNIT_MACOS = "Run unit tests (macos-latest)"
UNIT_UBUNTU = "Run unit tests (ubuntu-latest)"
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


def _compare(
    baseline: Sequence[CiRunRecord],
    candidate: Sequence[CiRunRecord],
    figure: str = INTEGRATION_FIGURE,
    *,
    stratum: Stratum = MACOS_ON_3,
    qualifying_only: bool = False,
) -> ArmComparison:
    return compare_arms_pooled(
        baseline,
        candidate,
        stratum,
        FigureUnderTest.parse(figure),
        qualifying_only=qualifying_only,
    )


def _spread(comparison: ArmComparison, figure: str, arm: Arm) -> Spread | None:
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
        self, job_fields, reason
    ):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(105, job_record(INTEGRATION, **job_fields)),
        ]

        comparison = _compare(baseline, _steady(CANDIDATE_RUNS))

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

    def test_a_skipped_job_is_left_out_as_not_completed(self):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105, job_record(INTEGRATION, conclusion=JobConclusion.SKIPPED)
            ),
        ]

        [left_out] = _compare(baseline, _steady(CANDIDATE_RUNS)).left_out

        assert left_out.reason is LeftOutReason.DID_NOT_COMPLETE

    def test_a_failed_job_completed_and_is_admitted(self):
        baseline = _steady(BASELINE_RUNS, conclusion=JobConclusion.FAILURE)

        comparison = _compare(baseline, _steady(CANDIDATE_RUNS))

        assert comparison.left_out == ()

    def test_an_ubuntu_job_is_admitted_on_any_cpu_count(self):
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

        comparison = _compare(
            arm(BASELINE_RUNS),
            arm(CANDIDATE_RUNS),
            f"job:{UNIT_UBUNTU}",
            stratum=UBUNTU,
        )

        assert comparison.left_out == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_a_job_on_another_os_is_not_in_the_stratum(self):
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

        comparison = _compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

        assert comparison.left_out == ()
        assert f"job:{UNIT_UBUNTU}" not in {
            s.figure for s in comparison.spreads
        }

    def test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out(self):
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

        comparison = _compare(baseline, _steady(CANDIDATE_RUNS))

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

    def test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted(self):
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

        comparison = _compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

        assert comparison.left_out == ()
        spread = _spread(comparison, "critical-path", Arm.CANDIDATE)
        assert spread is not None
        assert spread.values == 5

    def test_a_critical_path_that_is_not_reported_is_left_out(self):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(
                105,
                job_record(INTEGRATION),
                critical_path=pull_request_path(seconds=None),
            ),
        ]

        comparison = _compare(baseline, _steady(CANDIDATE_RUNS))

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
    def test_a_jobs_spread_is_its_median_minimum_and_maximum(self):
        comparison = _compare(
            _timed(BASELINE_RUNS, [50.0, 10.0, 30.0, 40.0, 20.0]),
            _timed(CANDIDATE_RUNS, [10.0, 40.0, 20.0, 30.0]),
        )

        assert _spread(comparison, INTEGRATION_FIGURE, Arm.BASELINE) == Spread(
            median=30.0, minimum=10.0, maximum=50.0, values=5
        )
        assert _spread(comparison, INTEGRATION_FIGURE, Arm.CANDIDATE) == Spread(
            median=25.0, minimum=10.0, maximum=40.0, values=4
        )

    def test_a_tasks_timing_and_crates_are_figures_of_their_job(self):
        def arm(first: int) -> list:
            return _steady(
                first,
                tasks=[task_record("build:cli:dev", seconds=12.5, crates=40)],
            )

        comparison = _compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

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

    def test_a_task_run_in_more_than_one_step_is_named_with_its_step(self):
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
            for s in _compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS)).spreads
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

        comparison = _compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

        assert _spread(comparison, f"lane:{LANE}", Arm.BASELINE) == Spread(
            median=120.0, minimum=120.0, maximum=120.0, values=5
        )

    def test_the_arms_name_their_resolved_runs(self):
        comparison = _compare(
            _steady(BASELINE_RUNS, runs=1), _steady(CANDIDATE_RUNS, runs=2)
        )

        assert comparison.baseline_runs == ("100/1",)
        assert comparison.candidate_runs == ("200/1", "201/1")


class TestTheVerdict:
    def test_a_job_median_below_the_baseline_minimum_is_accepted(
        self,
    ):
        comparison = _compare(
            _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
            _timed(CANDIDATE_RUNS, [90.0, 91.0, 99.9, 120.0, 120.0]),
        )

        assert comparison.verdict is Verdict.ACCEPTED

    def test_a_task_below_the_baseline_minimum_is_accepted(self):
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

        comparison = _compare(
            arm(BASELINE_RUNS, [20.0] * 5),
            arm(CANDIDATE_RUNS, [15.0] * 5),
            f"task:{INTEGRATION}/build:cli:dev",
        )

        assert comparison.verdict is Verdict.ACCEPTED

    def test_a_critical_path_below_the_baseline_minimum_is_accepted(self):
        def arm(first: int, seconds: float) -> list:
            return _steady(first, critical_path=pull_request_path(seconds))

        comparison = _compare(
            arm(BASELINE_RUNS, 100.0),
            arm(CANDIDATE_RUNS, 90.0),
            "critical-path",
        )

        assert comparison.verdict is Verdict.ACCEPTED

    def test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise(
        self,
    ):
        comparison = _compare(
            _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
            _timed(CANDIDATE_RUNS, [99.0, 100.0, 100.0, 101.0, 104.0]),
        )

        assert comparison.verdict is Verdict.WITHIN_NOISE
        assert comparison.regressions == ()

    def test_a_job_median_above_the_baseline_maximum_is_rejected(self):
        comparison = _compare(
            _timed(BASELINE_RUNS, [100.0, 101.0, 102.0, 103.0, 104.0]),
            _timed(CANDIDATE_RUNS, [104.0, 104.5, 105.0, 105.0, 106.0]),
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.regressions == (
            Regression(
                figure=INTEGRATION_FIGURE,
                kind=RegressionKind.ABOVE_THE_BASELINE_MAXIMUM,
                baseline=104.0,
                candidate=105.0,
            ),
        )

    def test_a_job_median_equal_to_the_baseline_maximum_is_no_regression(
        self,
    ):
        comparison = _compare(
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

    def test_a_task_rising_by_more_than_5_percent_is_rejected(self):
        comparison = _compare(
            self._with_task(BASELINE_RUNS, 10.20),
            self._with_task(CANDIDATE_RUNS, 10.72),
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.regressions == (
            Regression(
                figure=f"task:{INTEGRATION}/build:cli:dev",
                kind=RegressionKind.MEDIAN_ROSE_MORE_THAN_5_PERCENT,
                baseline=10.2,
                candidate=10.72,
            ),
        )

    def test_a_task_rising_by_exactly_5_percent_is_no_regression(self):
        comparison = _compare(
            self._with_task(BASELINE_RUNS, 10.20),
            self._with_task(CANDIDATE_RUNS, 10.71),
        )

        assert comparison.regressions == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_a_crate_count_rising_from_zero_is_rejected(self):
        comparison = _compare(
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

    def test_another_task_rising_rejects_a_task_under_test_that_improved(self):
        def arm(first: int, under_test: float, other: float) -> list:
            return _steady(
                first,
                tasks=[
                    task_record("build:cli:dev", seconds=under_test),
                    task_record("test:integration", seconds=other),
                ],
            )

        comparison = _compare(
            arm(BASELINE_RUNS, 20.0, 100.0),
            arm(CANDIDATE_RUNS, 15.0, 106.0),
            f"task:{INTEGRATION}/build:cli:dev",
        )

        assert comparison.verdict is Verdict.REJECTED
        assert [r.figure for r in comparison.regressions] == [
            f"task:{INTEGRATION}/test:integration"
        ]

    def test_a_critical_path_above_the_baseline_maximum_is_rejected(self):
        comparison = _compare(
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
    ):
        comparison = _compare(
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

    def test_a_fallen_lowest_count_is_rejected(self):
        comparison = _compare(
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

    def test_a_lowest_count_equal_to_the_baselines_is_no_fall(self):
        comparison = _compare(
            self._lane_arm(BASELINE_RUNS, [100, 100, 101, 102, 100]),
            self._lane_arm(CANDIDATE_RUNS, [101, 101, 100, 102, 101]),
        )

        assert comparison.regressions == ()

    def test_a_lane_absent_from_the_candidate_is_rejected(self):
        comparison = _compare(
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

    def test_a_lane_absent_from_one_candidate_run_falls_to_zero(self):
        comparison = _compare(
            self._lane_arm(BASELINE_RUNS, [100] * 5),
            [
                *self._lane_arm(CANDIDATE_RUNS, [100] * 4),
                run_record(204, job_record(INTEGRATION)),
            ],
        )

        assert [r.kind for r in comparison.regressions] == [
            RegressionKind.LOWEST_COUNT_FELL
        ]

    def test_a_lane_moved_to_another_job_of_the_os_has_not_fallen(self):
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

        comparison = _compare(
            arm(BASELINE_RUNS, INTEGRATION), arm(CANDIDATE_RUNS, UNIT_MACOS)
        )

        assert comparison.regressions == ()

    def test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other(self):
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

        comparison = _compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS))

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

        comparison = _compare(baseline, candidate, "critical-path")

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

        comparison = _compare(baseline, candidate)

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

    def test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out(self):
        candidate = [
            *self._lane_arm(CANDIDATE_RUNS, [100] * 5),
            run_record(
                205,
                job_record(INTEGRATION, cpus=5, lanes=[lane_record(LANE, 100)]),
            ),
        ]

        comparison = _compare(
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

        comparison = _compare(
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

        comparison = _compare(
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

    def test_a_job_whose_time_is_not_reported_is_listed_as_left_out(self):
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

        comparison = _compare(
            self._arm(BASELINE_RUNS), [*self._arm(CANDIDATE_RUNS), untimed]
        )

        assert comparison.left_out == (
            self._not_reported(INTEGRATION_FIGURE, missing),
        )

    def test_a_task_without_its_finished_in_line_is_listed_as_left_out(self):
        untimed = run_record(
            205,
            job_record(
                INTEGRATION,
                tasks=[task_record("build:cli:dev", seconds=None)],
                lanes=[lane_record(LANE, 100)],
            ),
        )

        comparison = _compare(
            self._arm(BASELINE_RUNS), [*self._arm(CANDIDATE_RUNS), untimed]
        )

        assert comparison.left_out == (
            self._not_reported(
                f"task:{INTEGRATION}/build:cli:dev",
                NotReportedReason.NO_FINISHED_IN_LINE,
            ),
        )

    def test_a_lane_count_not_reported_is_listed_as_left_out(self):
        reason = NotReportedReason.NO_RUNNER_SUMMARY
        uncounted = run_record(
            205,
            job_record(
                INTEGRATION,
                tasks=[task_record("build:cli:dev")],
                lanes=[lane_record(LANE, reason)],
            ),
        )

        comparison = _compare(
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

    def test_an_arm_improved_but_for_one_failed_task_is_rejected(self):
        comparison = _compare(
            self._baseline(), self._improved(CANDIDATE_RUNS, failing_run=203)
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.regressions == ()
        assert comparison.failing_candidate_tasks == (
            FailingTask(run="203/1", job=INTEGRATION, task="test:integration"),
        )

    def test_the_same_arm_without_the_failure_is_accepted(self):
        comparison = _compare(self._baseline(), self._improved(CANDIDATE_RUNS))

        assert comparison.verdict is Verdict.ACCEPTED

    def test_a_task_failing_in_a_job_outside_the_stratum_still_rejects(self):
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

        comparison = _compare(
            self._baseline(), [failing_elsewhere, *candidate[1:]]
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.failing_candidate_tasks == (
            FailingTask(run="200/1", job=UNIT_UBUNTU, task="test:unit:cli"),
        )

    def test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects(self):
        [red] = self._improved(CANDIDATE_RUNS + 5, runs=1, failing_run=205)
        not_qualifying = red.model_copy(
            update={
                "qualification": run_record(0, qualifying=False).qualification
            }
        )

        comparison = _compare(
            self._baseline(),
            [*self._improved(CANDIDATE_RUNS), not_qualifying],
            qualifying_only=True,
        )

        assert comparison.verdict is Verdict.REJECTED
        assert comparison.failing_candidate_tasks == (
            FailingTask(run="205/1", job=INTEGRATION, task="test:integration"),
        )

    def test_a_failed_task_in_the_baseline_does_not_reject(self):
        baseline = self._improved(BASELINE_RUNS, failing_run=BASELINE_RUNS)

        comparison = _compare(baseline, self._improved(CANDIDATE_RUNS))

        assert comparison.failing_candidate_tasks == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE


class TestTooFewRuns:
    def test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression(
        self,
    ):
        comparison = _compare(
            _timed(BASELINE_RUNS, [100.0] * 5),
            _timed(CANDIDATE_RUNS, [100.0, 100.0, 110.0, 110.0]),
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert comparison.regressions == ()
        assert comparison.not_judged == ()

    def test_a_run_whose_job_under_test_is_left_out_is_not_counted(self):
        candidate = [
            *_steady(CANDIDATE_RUNS, runs=4),
            run_record(204, job_record(INTEGRATION, cpus=5)),
        ]

        comparison = _compare(_steady(BASELINE_RUNS), candidate)

        assert comparison.verdict is Verdict.TOO_FEW_RUNS
        assert [entry.run for entry in comparison.left_out] == ["204/1"]

    def test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are(
        self,
    ):
        candidate = [
            *_steady(CANDIDATE_RUNS, runs=4),
            run_record(204, job_record(INTEGRATION), qualifying=False),
        ]

        comparison = _compare(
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

    def test_a_baseline_of_4_counted_runs_judges_nothing(self):
        baseline = [
            *_steady(BASELINE_RUNS, runs=4),
            run_record(104, job_record(INTEGRATION, cpus=5)),
        ]

        comparison = _compare(baseline, _timed(CANDIDATE_RUNS, [200.0] * 5))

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

        comparison = _compare(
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
    def test_a_run_given_twice_is_refused_naming_it(self, baseline, candidate):
        with pytest.raises(RepeatedRunError, match=r"10[04]/1"):
            _compare(baseline, [*_steady(CANDIDATE_RUNS), *candidate])

    def test_two_attempts_of_one_run_are_two_runs(self):
        baseline = [
            *_steady(BASELINE_RUNS, runs=4),
            run_record(BASELINE_RUNS, job_record(INTEGRATION), attempt=2),
        ]

        comparison = _compare(baseline, _steady(CANDIDATE_RUNS))

        assert comparison.verdict is Verdict.WITHIN_NOISE


class TestNotJudged:
    def test_a_figure_with_fewer_than_5_values_is_not_judged(self):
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

        comparison = _compare(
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

    def test_a_figure_with_fewer_than_5_baseline_values_is_not_judged(self):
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

        comparison = _compare(arm(BASELINE_RUNS, 4), arm(CANDIDATE_RUNS, 5))

        assert (
            NotJudged(
                figure=f"task:{INTEGRATION}/build:cli:dev",
                baseline_values=4,
                candidate_values=5,
            )
            in comparison.not_judged
        )


class TestQualifyingOnly:
    def test_every_non_qualifying_run_is_left_out(self):
        baseline = [
            *_steady(BASELINE_RUNS),
            run_record(105, job_record(INTEGRATION), qualifying=False),
        ]
        candidate = [
            *_steady(CANDIDATE_RUNS),
            run_record(205, job_record(INTEGRATION), qualifying=False),
        ]

        comparison = _compare(baseline, candidate, qualifying_only=True)

        assert [(e.arm, e.run, e.reason) for e in comparison.left_out] == [
            (Arm.BASELINE, "105/1", LeftOutReason.RUN_DOES_NOT_QUALIFY),
            (Arm.CANDIDATE, "205/1", LeftOutReason.RUN_DOES_NOT_QUALIFY),
        ]

    def test_without_it_a_non_qualifying_run_is_compared(self):
        baseline = [
            *_steady(BASELINE_RUNS, runs=4),
            run_record(105, job_record(INTEGRATION), qualifying=False),
        ]

        comparison = _compare(baseline, _steady(CANDIDATE_RUNS))

        assert comparison.left_out == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE


class TestCriticalPaths:
    def test_arms_mixing_pull_request_and_main_paths_are_refused(self):
        with pytest.raises(IncomparableCriticalPathsError, match="main"):
            _compare(
                _steady(BASELINE_RUNS),
                _steady(CANDIDATE_RUNS, critical_path=main_path()),
            )

    def test_outside_a_macos_stratum_paths_are_not_compared(self):
        def arm(first: int, **run_fields) -> list:
            return _runs(
                first,
                [job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU)] * 5,
                **run_fields,
            )

        comparison = _compare(
            arm(BASELINE_RUNS),
            arm(CANDIDATE_RUNS, critical_path=main_path()),
            f"job:{UNIT_UBUNTU}",
            stratum=UBUNTU,
        )

        assert "critical-path" not in {s.figure for s in comparison.spreads}

    @pytest.mark.parametrize(
        "os", [OperatingSystem.UBUNTU, OperatingSystem.MACOS_INTEL]
    )
    def test_a_critical_path_under_test_outside_macos_is_refused(self, os):
        with pytest.raises(CriticalPathStratumError, match="macos"):
            _compare(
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

    def test_a_bare_task_run_in_several_steps_is_ambiguous(self):
        def arm(first: int) -> list:
            return _steady(
                first,
                tasks=[
                    task_record("deps:install:python", step="Install"),
                    task_record("deps:install:python", step="Run tests"),
                ],
            )

        with pytest.raises(AmbiguousFigureError) as refusal:
            _compare(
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

    def test_an_unknown_figure_lists_the_figures_in_the_stratum(self):
        def arm(first: int) -> list:
            return _steady(first, tasks=[task_record("build:cli:dev")])

        with pytest.raises(UnknownFigureError) as refusal:
            _compare(arm(BASELINE_RUNS), arm(CANDIDATE_RUNS), "job:Nonexistent")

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


def example_comparison() -> ArmComparison:
    return ArmComparison(
        stratum=MACOS_ON_3,
        figure_under_test=INTEGRATION_FIGURE,
        qualifying_only=True,
        baseline_runs=("49655686661/4", "49686152022/1"),
        candidate_runs=("49856472226/2",),
        spreads=(
            _figure_spread(INTEGRATION_FIGURE, FigureUnit.SECONDS),
            _figure_spread(f"lane:{LANE}", FigureUnit.TESTS),
        ),
        left_out=(
            LeftOut(
                arm=Arm.BASELINE,
                run="49686152022/1",
                figure=INTEGRATION_FIGURE,
                job=INTEGRATION,
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            ),
        ),
        failing_candidate_tasks=(
            FailingTask(
                run="49856472226/2",
                job=INTEGRATION,
                task="test:integration:research",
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
                figure=f"lane:{LANE}", baseline_values=5, candidate_values=4
            ),
        ),
        verdict=Verdict.REJECTED,
    )


class TestTheComparisonDocument:
    def test_it_matches_the_committed_example(self):
        assert comparison_text(example_comparison()) == EXAMPLE.read_text()

    def test_it_round_trips(self):
        text = comparison_text(example_comparison())

        assert ArmComparison.model_validate_json(text) == example_comparison()

    def test_it_carries_schema_version_1(self):
        assert json.loads(EXAMPLE.read_text())["schema_version"] == 1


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
        self, stratum, label, os
    ):
        figure = f"job:{SLUG} / {label}"

        comparison = _compare(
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
    def test_a_top_up_adds_its_repetitions_to_its_arm(self, stratum, label, os):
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

        comparison = _compare(
            baseline,
            [_experiment_run(200, Arm.CANDIDATE, [60] * 5, label=label, os=os)],
            figure,
            stratum=stratum,
        )

        spread = _spread(comparison, figure, Arm.BASELINE)
        assert spread is not None
        assert spread.values == 5
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_an_arm_of_four_landed_repetitions_is_too_few(self):
        comparison = _compare(
            [_experiment_run(100, Arm.BASELINE, [60] * 5)],
            [_experiment_run(200, Arm.CANDIDATE, [60] * 4)],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        assert comparison.verdict is Verdict.TOO_FEW_RUNS

    @pytest.mark.parametrize(("stratum", "label", "os"), EXPERIMENT_STRATA)
    def test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os(
        self, stratum, label, os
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

        comparison = _compare(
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

        comparison = _compare(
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

    def test_a_repetition_without_the_lane_counts_zero(self):
        lane = f"lane:{SLUG} / {UBUNTU_LABEL}/{LANE}"
        baseline = _experiment_run(
            100, Arm.BASELINE, [60] * 5, lanes=[lane_record(LANE, 100)]
        )
        candidate = _experiment_run(200, Arm.CANDIDATE, [60] * 5)

        comparison = _compare(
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

    def test_gate_jobs_give_no_figure_and_are_never_left_out(self):
        failing_gate = job_record(
            _gate_name(Arm.CANDIDATE, 1),
            os=OperatingSystem.UBUNTU,
            conclusion=JobConclusion.FAILURE,
            tasks=[task_record("gate", outcome=TaskOutcome.FAILED)],
        )

        comparison = _compare(
            [_experiment_run(100, Arm.BASELINE, [60] * 5)],
            [_experiment_run(200, Arm.CANDIDATE, [60] * 5, gate=failing_gate)],
            f"job:{SLUG} / {UBUNTU_LABEL}",
            stratum=UBUNTU,
        )

        assert not [s.figure for s in comparison.spreads if "gate" in s.figure]
        assert comparison.left_out == ()
        assert comparison.failing_candidate_tasks == ()
        assert comparison.verdict is Verdict.WITHIN_NOISE

    def test_a_gate_job_is_no_figure_under_test(self):
        with pytest.raises(UnknownFigureError):
            _compare(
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
        self, given_as, repetitions_of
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
            _compare(
                arms[Arm.BASELINE],
                arms[Arm.CANDIDATE],
                f"job:{SLUG} / {UBUNTU_LABEL}",
                stratum=UBUNTU,
            )

    def test_two_slugs_are_never_one_figure(self):
        comparison = _compare(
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

    def test_two_oses_are_never_one_figure(self):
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

        comparison = _compare(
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

    def test_a_failed_task_in_a_candidate_repetition_rejects(self):
        failing = _experiment_run(
            200,
            Arm.CANDIDATE,
            [5] * 5,
            tasks=[task_record("test:integration", outcome=TaskOutcome.FAILED)],
        )

        comparison = _compare(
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

    def test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure(self):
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

        comparison = _compare(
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

    def test_a_slower_candidate_regresses_its_experiment_figure(self):
        figure = f"job:{SLUG} / {UBUNTU_LABEL}"

        comparison = _compare(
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
