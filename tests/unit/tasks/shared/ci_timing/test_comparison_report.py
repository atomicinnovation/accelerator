from tasks.shared.ci_timing.comparison import (
    Arm,
    ArmComparison,
    FigureSpread,
    LeftOut,
    Spread,
    Verdict,
)
from tasks.shared.ci_timing.comparison_report import arm_comparison_report
from tasks.shared.ci_timing.figures import FigureUnit
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import NotReportedReason, OperatingSystem
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.ci_timing.test_comparison import (
    INTEGRATION,
    INTEGRATION_FIGURE,
    example_comparison,
)


def _report_lines(comparison: ArmComparison) -> list[str]:
    return arm_comparison_report(comparison).splitlines()


def test_it_names_the_stratum_the_figure_under_test_and_each_arms_runs():
    lines = _report_lines(example_comparison())

    assert lines[:4] == [
        "Stratum: macos on 3 CPUs",
        f"Figure under test: {INTEGRATION_FIGURE}",
        "Baseline runs: 49655686661/4 49686152022/1",
        "Candidate runs: 49856472226/2",
    ]


def test_it_names_a_stratum_without_a_cpu_count_by_its_os():
    comparison = example_comparison().model_copy(
        update={"stratum": Stratum(os=OperatingSystem.UBUNTU, cpus=None)}
    )

    assert _report_lines(comparison)[0] == "Stratum: ubuntu"


def test_each_figures_spread_is_printed_per_arm_in_its_unit():
    lines = _report_lines(example_comparison())

    start = lines.index(f"  {INTEGRATION_FIGURE} (seconds)")
    assert lines[start + 1 : start + 3] == [
        "    baseline: median 1842.0, minimum 1800.5, maximum 1900.0 (5 runs)",
        "    candidate: median 1830.0, minimum 1790.0, maximum 1850.25 "
        "(6 runs)",
    ]


def test_an_arm_without_a_value_says_so():
    comparison = example_comparison().model_copy(
        update={
            "spreads": (
                FigureSpread(
                    figure="lane:test:unit:cli",
                    unit=FigureUnit.TESTS,
                    baseline=Spread(
                        median=1.0, minimum=1.0, maximum=1.0, values=1
                    ),
                    candidate=None,
                ),
            )
        }
    )

    assert "    candidate: no value" in _report_lines(comparison)


def test_a_spread_is_printed_exactly_as_the_document_holds_it():
    report = arm_comparison_report(example_comparison())

    assert "baseline median 10.2, candidate median 10.72" in report


def test_every_left_out_entry_names_its_arm_run_and_reason():
    lines = _report_lines(example_comparison())

    assert (
        f"  baseline 49686152022/1 {INTEGRATION_FIGURE}: "
        "the job ran off the stratum's CPU count"
    ) in lines


def test_a_left_out_run_and_a_left_out_critical_path_name_their_cause():
    comparison = example_comparison().model_copy(
        update={
            "left_out": (
                LeftOut(
                    arm=Arm.CANDIDATE,
                    run="9/1",
                    figure=None,
                    job=None,
                    reason=LeftOutReason.RUN_DOES_NOT_QUALIFY,
                ),
                LeftOut(
                    arm=Arm.BASELINE,
                    run="8/1",
                    figure="critical-path",
                    job=INTEGRATION,
                    reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
                ),
            )
        }
    )

    lines = _report_lines(comparison)

    assert "  candidate 9/1: the run does not qualify" in lines
    assert (
        f"  baseline 8/1 critical-path: the job ran off the stratum's CPU "
        f"count ({INTEGRATION})"
    ) in lines


def test_a_value_not_reported_says_why():
    comparison = example_comparison().model_copy(
        update={
            "left_out": (
                LeftOut(
                    arm=Arm.CANDIDATE,
                    run="9/1",
                    figure="lane:test:integration:tasks",
                    job=INTEGRATION,
                    reason=LeftOutReason.VALUE_NOT_REPORTED,
                    not_reported=NotReportedReason.NO_JOB_LOG,
                ),
            )
        }
    )

    assert (
        "  candidate 9/1 lane:test:integration:tasks: the run does not "
        "report the value, as the attempt's logs archive holds no log for "
        f"the job ({INTEGRATION})"
    ) in _report_lines(comparison)


def test_failing_tasks_regressions_and_figures_not_judged_are_listed():
    lines = _report_lines(example_comparison())

    assert (
        f"  49856472226/2: {INTEGRATION}/test:integration:research failed"
        in lines
    )
    assert (
        f"  task:{INTEGRATION}/build:cli:dev: the candidate median is more "
        "than 5% above the baseline median "
        "(baseline median 10.2, candidate median 10.72)"
    ) in lines
    assert (
        "  lane:test:integration:tasks: 5 baseline values, 4 candidate values"
    ) in lines


def test_an_empty_section_says_none():
    comparison = example_comparison().model_copy(
        update={
            "left_out": (),
            "failing_candidate_tasks": (),
            "regressions": (),
            "not_judged": (),
        }
    )

    lines = _report_lines(comparison)

    for heading in (
        "Left out: none",
        "Failing candidate tasks: none",
        "Regressions: none",
        "Not judged: none",
    ):
        assert heading in lines


def test_it_ends_with_the_verdict():
    comparison = example_comparison().model_copy(
        update={"verdict": Verdict.WITHIN_NOISE}
    )

    assert arm_comparison_report(comparison).endswith(
        "\nVerdict: within noise\n"
    )
