from fractions import Fraction

import pytest

from tasks.shared.ci_timing.comparison import (
    ExactSpread,
    set_figures,
)
from tasks.shared.ci_timing.comparison_pooled import compare_arms_pooled
from tasks.shared.ci_timing.errors import (
    IncomparableCriticalPathsError,
    RepeatedRunError,
)
from tasks.shared.ci_timing.figure_gathering import SetLeftOut
from tasks.shared.ci_timing.figures import (
    CratesFigure,
    CriticalPathFigure,
    FigureUnderTest,
    JobFigure,
    LaneFigure,
    TaskFigure,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    NotReportedReason,
    OperatingSystem,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.ci_timing.doubles import (
    NO_RUNNER_SPEED_LINE,
    job_record,
    lane_record,
    main_path,
    pull_request_path,
    run_record,
    runner_speed,
    task_record,
)
from tests.unit.tasks.shared.ci_timing.test_compare_ci_golden import (
    RECORD_COMPARISONS,
    golden_records,
)

MACOS_ON_3 = Stratum(os=OperatingSystem.MACOS, cpus=3)
UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)
MACOS_INTEL = Stratum(os=OperatingSystem.MACOS_INTEL, cpus=None)
INTEGRATION = "Run integration tests (macos-latest)"
UNIT_UBUNTU = "Run unit tests (ubuntu-latest)"


class TestTheSameFiguresAsABaselineArm:
    @pytest.fixture(params=sorted(RECORD_COMPARISONS))
    def comparison_and_figures(self, request):
        stratum, figure = RECORD_COMPARISONS[request.param]
        baseline, _ = golden_records()
        comparison = compare_arms_pooled(
            baseline,
            [],
            stratum,
            FigureUnderTest.parse(figure),
            qualifying_only=False,
        )
        return comparison, set_figures(baseline, stratum)

    def test_every_spread_equals_the_baseline_arms(
        self, comparison_and_figures
    ):
        comparison, figures = comparison_and_figures

        assert {
            str(figure): spread.shown() for figure, spread in figures.spreads
        } == {
            spread.figure: spread.baseline
            for spread in comparison.judgement.spreads
        }

    def test_every_left_out_entry_equals_the_baseline_arms(
        self, comparison_and_figures
    ):
        comparison, figures = comparison_and_figures

        assert [
            (
                entry.run,
                None if entry.figure is None else str(entry.figure),
                entry.job,
                entry.reason,
                entry.not_reported,
            )
            for entry in figures.left_out
        ] == [
            (
                entry.run,
                entry.figure,
                entry.job,
                entry.reason,
                entry.not_reported,
            )
            for entry in comparison.left_out
        ]

    def test_the_golden_records_hold_every_kind_of_figure(
        self, comparison_and_figures
    ):
        _, figures = comparison_and_figures

        kinds = {type(figure) for figure, _ in figures.spreads}
        assert {JobFigure, TaskFigure, CratesFigure, LaneFigure} <= kinds
        if figures.stratum.os is OperatingSystem.MACOS:
            assert CriticalPathFigure in kinds


def test_the_set_names_its_stratum_and_runs():
    records = [
        run_record(101, job_record(INTEGRATION)),
        run_record(102, job_record(INTEGRATION), attempt=2),
    ]

    figures = set_figures(records, MACOS_ON_3)

    assert figures.stratum == MACOS_ON_3
    assert figures.runs == ("101/1", "102/2")


def test_the_median_of_an_even_number_of_runs_is_the_mean_of_the_middle_two():
    records = [
        run_record(run_id, job_record(INTEGRATION, seconds=seconds))
        for run_id, seconds in enumerate((10.0, 40.0, 20.0, 30.0), start=101)
    ]

    figures = set_figures(records, MACOS_ON_3)

    assert figures.spread_of(JobFigure(INTEGRATION)) == ExactSpread(
        median=Fraction(25),
        minimum=Fraction(10),
        maximum=Fraction(40),
        values=4,
    )


def test_a_value_not_reported_is_left_out_of_the_spread_with_its_reason():
    timed = job_record(INTEGRATION, tasks=[task_record("test:a", seconds=5.0)])
    untimed = job_record(
        INTEGRATION, tasks=[task_record("test:a", seconds=None)]
    )
    records = [run_record(101, timed), run_record(102, untimed)]

    figures = set_figures(records, MACOS_ON_3)

    task = TaskFigure(INTEGRATION, "test:a", None)
    assert figures.spread_of(task) == ExactSpread(
        Fraction(5), Fraction(5), Fraction(5), 1
    )
    assert figures.left_out == (
        SetLeftOut(
            run="102/1",
            figure=task,
            job=INTEGRATION,
            reason=LeftOutReason.VALUE_NOT_REPORTED,
            not_reported=NotReportedReason.NO_FINISHED_IN_LINE,
        ),
    )


def test_a_figure_no_run_gives_has_no_spread():
    figures = set_figures([run_record(101, job_record(INTEGRATION))], UBUNTU)

    assert figures.spread_of(JobFigure(INTEGRATION)) is None


def test_a_job_on_five_cpus_is_left_out_of_a_macos_set_on_three():
    records = [
        run_record(101, job_record(INTEGRATION, cpus=3)),
        run_record(102, job_record(INTEGRATION, cpus=5)),
    ]

    figures = set_figures(records, MACOS_ON_3)

    assert figures.spread_of(JobFigure(INTEGRATION)).values == 1
    assert figures.left_out == (
        SetLeftOut(
            run="102/1",
            figure=JobFigure(INTEGRATION),
            job=INTEGRATION,
            reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
        ),
    )


def test_ubuntu_jobs_on_two_and_four_cpus_pool_in_one_set():
    records = [
        run_record(
            101,
            job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU, cpus=2),
        ),
        run_record(
            102,
            job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU, cpus=4),
        ),
    ]

    figures = set_figures(records, UBUNTU)

    assert figures.spread_of(JobFigure(UNIT_UBUNTU)).values == 2
    assert figures.left_out == ()


def test_a_macos_intel_set_holds_only_macos_intel_jobs():
    intel = "Run unit tests (macos-intel)"
    records = [
        run_record(
            101,
            job_record(intel, os=OperatingSystem.MACOS_INTEL, cpus=4),
            job_record(INTEGRATION, cpus=3),
            job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU, cpus=4),
        )
    ]

    figures = set_figures(records, MACOS_INTEL)

    assert [figure for figure, _ in figures.spreads] == [JobFigure(intel)]


def test_every_run_is_admitted_whether_or_not_it_qualifies():
    records = [
        run_record(101, job_record(INTEGRATION), qualifying=False),
        run_record(102, job_record(INTEGRATION)),
    ]

    figures = set_figures(records, MACOS_ON_3)

    assert figures.spread_of(JobFigure(INTEGRATION)).values == 2
    assert figures.left_out == ()


def test_a_task_run_in_two_steps_is_named_by_its_step():
    records = [
        run_record(
            100 + offset,
            job_record(INTEGRATION, tasks=[task_record("test:a", step=step)]),
        )
        for offset, step in enumerate(("Run tests", "Run more tests"))
    ]

    figures = set_figures(records, MACOS_ON_3)

    assert figures.spread_of(TaskFigure(INTEGRATION, "test:a", "Run tests"))
    assert figures.spread_of(TaskFigure(INTEGRATION, "test:a", None)) is None


def test_the_spreads_are_sorted_by_figure_name():
    records = [
        run_record(
            101,
            job_record(
                INTEGRATION,
                tasks=[task_record("test:a")],
                lanes=[lane_record("test:a", 3)],
            ),
            critical_path=pull_request_path(100.0),
        )
    ]

    figures = set_figures(records, MACOS_ON_3)

    names = [str(figure) for figure, _ in figures.spreads]
    assert names == sorted(names)
    assert len(names) == 5


def test_a_run_given_twice_is_refused():
    record = run_record(101, job_record(INTEGRATION))

    with pytest.raises(RepeatedRunError, match="101/1"):
        set_figures([record, record], MACOS_ON_3)


def test_mixed_critical_path_kinds_in_macos_are_refused():
    records = [
        run_record(101, job_record(INTEGRATION), critical_path=main_path()),
        run_record(
            102, job_record(INTEGRATION), critical_path=pull_request_path()
        ),
    ]

    with pytest.raises(IncomparableCriticalPathsError):
        set_figures(records, MACOS_ON_3)


def test_mixed_critical_path_kinds_outside_macos_are_accepted():
    records = [
        run_record(101, job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU)),
        run_record(
            102,
            job_record(UNIT_UBUNTU, os=OperatingSystem.UBUNTU),
            critical_path=main_path(),
        ),
    ]

    figures = set_figures(records, UBUNTU)

    assert figures.spread_of(JobFigure(UNIT_UBUNTU)).values == 2


def test_a_critical_path_not_reported_is_left_out_with_its_reason():
    records = [
        run_record(
            101, job_record(INTEGRATION), critical_path=pull_request_path(None)
        )
    ]

    figures = set_figures(records, MACOS_ON_3)

    assert figures.spread_of(CriticalPathFigure()) is None
    assert figures.left_out == (
        SetLeftOut(
            run="101/1",
            figure=CriticalPathFigure(),
            job=None,
            reason=LeftOutReason.PATH_NOT_REPORTED,
            not_reported=NotReportedReason.TARGET_DID_NOT_RUN,
        ),
    )


def test_runner_speed_readings_leave_a_sets_figures_unchanged():
    baseline, _ = golden_records()
    readings = [NO_RUNNER_SPEED_LINE, runner_speed(0.5), runner_speed(9.0)]
    mixed = [
        record.model_copy(
            update={
                "jobs": tuple(
                    job.model_copy(
                        update={"runner_speed": readings[index % len(readings)]}
                    )
                    for index, job in enumerate(record.jobs)
                )
            }
        )
        for record in baseline
    ]

    for stratum, _ in RECORD_COMPARISONS.values():
        assert set_figures(mixed, stratum) == set_figures(baseline, stratum)
