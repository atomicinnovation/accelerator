import pytest

from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing.comparison import (
    Arm,
    ArmComparison,
    ClassVerdict,
    FigureSpread,
    LeftOut,
    PerSpeedClassJudgement,
    SpeedClassComparison,
    Spread,
    Verdict,
)
from tasks.shared.ci_timing.comparison_report import arm_comparison_report
from tasks.shared.ci_timing.figures import FigureUnit
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    JobConclusion,
    NotReportedReason,
    OperatingSystem,
)
from tasks.shared.ci_timing.speed_classes import (
    NearestSpan,
    NotCalibratedFor,
    NotPlaceable,
    SpeedLeftOut,
    SpeedLeftOutReason,
    SpeedNotReported,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.ci_timing.test_comparison import (
    INTEGRATION,
    INTEGRATION_FIGURE,
    example_comparison,
    example_pooled_comparison,
    example_uncalibrated_comparison,
)

FAST_SPAN = NearestSpan(name="fast", lowest_seconds=0.9, highest_seconds=1.3)
SLOW_SPAN = NearestSpan(name="slow", lowest_seconds=1.55, highest_seconds=1.8)
POOLED_WARNING = (
    "pooled across speed classes: runner speed is not judged, so the "
    "verdict may have been decided by the runner draw"
)


def _report_lines(comparison: ArmComparison) -> list[str]:
    return arm_comparison_report(comparison).splitlines()


def _judgement(comparison: ArmComparison) -> PerSpeedClassJudgement:
    assert isinstance(comparison.judgement, PerSpeedClassJudgement)
    return comparison.judgement


def _with_judgement(**fields) -> ArmComparison:
    comparison = example_comparison()
    return comparison.model_copy(
        update={"judgement": _judgement(comparison).model_copy(update=fields)}
    )


def _speed_left_out(
    speed: SpeedLeftOut, arm: Arm = Arm.CANDIDATE, run: str = "9/1"
) -> LeftOut:
    return LeftOut(
        arm=arm,
        run=run,
        figure=INTEGRATION_FIGURE,
        job=INTEGRATION,
        reason=LeftOutReason.LEFT_OUT_FOR_SPEED,
        speed=speed,
    )


def _with_left_out(*left_out: LeftOut, **fields) -> ArmComparison:
    return _with_judgement(**fields).model_copy(update={"left_out": left_out})


def test_it_names_the_stratum_the_figure_under_test_and_each_arms_runs():
    lines = _report_lines(example_comparison())

    assert lines[:4] == [
        "Stratum: macos on 3 CPUs",
        f"Figure under test: {INTEGRATION_FIGURE}",
        "Baseline runs: 49655686661/4 49686152022/1 49686152023/1",
        "Candidate runs: 49856472226/2",
    ]


def test_it_names_a_stratum_without_a_cpu_count_by_its_os():
    comparison = example_comparison().model_copy(
        update={"stratum": Stratum(os=OperatingSystem.UBUNTU, cpus=None)}
    )

    assert _report_lines(comparison)[0] == "Stratum: ubuntu"


def test_it_names_the_calibration_it_applied():
    assert (
        "Calibration: tasks/shared/ci_timing/runner_speed_calibration.toml "
        f"(sha256 {'9' * 64}), classifying part all-core on macos-latest"
    ) in _report_lines(example_comparison())


def test_an_uncalibrated_stratum_opens_saying_so():
    lines = _report_lines(example_uncalibrated_comparison())

    assert lines[0] == (
        "stratum not calibrated: every runner is judged as one class"
    )
    assert not any(line.startswith("Calibration:") for line in lines)


UNCALIBRATED = "uncalibrated: judged as one class of unmeasured speed"


def test_an_uncalibrated_strata_class_and_verdict_say_how_it_was_judged():
    lines = _report_lines(example_uncalibrated_comparison())

    assert (
        "Speed class every runner (uncalibrated): 5 baseline runs, 5 "
        f"candidate runs; within noise; {UNCALIBRATED}"
    ) in lines
    assert lines[-1] == f"Verdict: within noise ({UNCALIBRATED})"


def test_a_calibrated_strata_class_and_verdict_say_nothing_of_it():
    report = arm_comparison_report(example_comparison())

    assert UNCALIBRATED not in report


def test_it_states_the_2_s_floor_on_job_and_task_times():
    assert (
        "A job or task time regresses only when it also rose by more than 2 s"
    ) in _report_lines(example_comparison())


def test_a_pooled_report_states_no_floor():
    assert "more than 2 s" not in arm_comparison_report(
        example_pooled_comparison()
    )


def test_each_class_names_its_runs_per_arm_and_its_verdict():
    lines = _report_lines(example_comparison())

    assert "Speed class fast: 5 baseline runs, 6 candidate runs; rejected" in (
        lines
    )
    assert "Speed class slow: 1 baseline run, 0 candidate runs; too thin" in (
        lines
    )


def test_each_classs_spreads_are_printed_per_arm_in_their_unit():
    lines = _report_lines(example_comparison())

    start = lines.index(f"  {INTEGRATION_FIGURE} (seconds)")
    assert lines[start + 1 : start + 3] == [
        "    baseline: median 1842.0, minimum 1800.5, maximum 1900.0 (5 runs)",
        "    candidate: median 1830.0, minimum 1790.0, maximum 1850.25 "
        "(6 runs)",
    ]


def test_an_arm_without_a_value_says_so():
    [fast, slow] = _judgement(example_comparison()).speed_classes
    thin = fast.model_copy(
        update={
            "spreads": (
                FigureSpread(
                    figure="task:a/b",
                    unit=FigureUnit.SECONDS,
                    baseline=Spread(
                        median=1.0, minimum=1.0, maximum=1.0, values=1
                    ),
                    candidate=None,
                ),
            )
        }
    )

    lines = _report_lines(_with_judgement(speed_classes=(thin, slow)))

    assert "    candidate: no value" in lines


def test_a_judged_classs_regressions_and_figures_not_judged_are_listed():
    lines = _report_lines(example_comparison())

    assert (
        f"    task:{INTEGRATION}/build:cli:dev: the candidate median is more "
        "than 5% above the baseline median "
        "(baseline median 10.2, candidate median 10.72)"
    ) in lines
    assert (
        f"    crates:{INTEGRATION}/build:cli:dev: 5 baseline values, 4 "
        "candidate values"
    ) in lines


def test_a_too_thin_class_names_the_runs_each_arm_needs_and_the_top_up():
    lines = _report_lines(example_comparison())

    assert (
        "  needs 4 more baseline runs and 5 more candidate runs; re-run "
        "ci-experiment:push, which tops up the class needing the fewest runs"
    ) in lines


def test_a_too_thin_class_short_on_one_arm_names_that_arm_only():
    [fast, slow] = _judgement(example_comparison()).speed_classes
    short = slow.model_copy(
        update={
            "baseline_runs": 6,
            "baseline_needs": 0,
            "candidate_runs": 3,
            "candidate_needs": 2,
        }
    )

    lines = _report_lines(_with_judgement(speed_classes=(fast, short)))

    assert (
        "  needs 2 more candidate runs; re-run ci-experiment:push, which "
        "tops up the class needing the fewest runs"
    ) in lines


def test_the_test_count_guard_is_reported_over_the_whole_stratum():
    lines = _report_lines(example_comparison())

    assert "Test-count regressions (over every admitted job):" in lines
    assert (
        "  lane:test:integration:tasks: the candidate's lowest count is "
        "below the baseline's lowest (baseline lowest 100.0, candidate "
        "lowest 99.0)"
    ) in lines
    assert (
        "  lane:test:integration:hooks: 5 baseline values, 0 candidate values"
    ) in lines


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


def _set_aside(figure: str, job: str) -> LeftOut:
    return LeftOut(
        arm=Arm.BASELINE,
        run="100/1",
        figure=figure,
        job=job,
        job_id=4002,
        reason=LeftOutReason.SET_ASIDE_FOR_A_RE_RUN,
    )


def test_a_set_aside_job_names_its_job_and_job_id():
    repetition = "release-guard / baseline / ubuntu-latest / rep 2"
    comparison = _with_left_out(
        _set_aside("job:release-guard / ubuntu", repetition)
    )

    assert (
        "  baseline 100/1 job:release-guard / ubuntu: set aside by "
        "ci-experiment:push for a re-run (release-guard / baseline / "
        "ubuntu-latest / rep 2, job 4002)"
    ) in _report_lines(comparison)


def test_a_set_aside_job_whose_figure_is_its_name_names_only_its_job_id():
    comparison = _with_left_out(_set_aside("job:Check cli", "Check cli"))

    assert (
        "  baseline 100/1 job:Check cli: set aside by ci-experiment:push for "
        "a re-run (job 4002)"
    ) in _report_lines(comparison)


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


def test_an_unclassified_job_shows_its_figure_and_the_spans_around_it():
    comparison = _with_left_out(
        _speed_left_out(
            NotPlaceable(
                reason=SpeedLeftOutReason.UNCLASSIFIED,
                classifying_part=ProbePart.ALL_CORE,
                classifying_figure_seconds=1.42,
                nearest_spans=(FAST_SPAN, SLOW_SPAN),
            )
        )
    )

    assert (
        f"  candidate 9/1 {INTEGRATION_FIGURE}: unclassified: all-core "
        "1.4200 s, between fast (up to 1.3000 s) and slow (from 1.5500 s)"
    ) in _report_lines(comparison)


def test_a_job_beyond_the_class_spans_shows_the_span_it_passed():
    comparison = _with_left_out(
        _speed_left_out(
            NotPlaceable(
                reason=SpeedLeftOutReason.BEYOND_CLASS_SPANS,
                classifying_part=ProbePart.ALL_CORE,
                classifying_figure_seconds=1.9,
                nearest_spans=(SLOW_SPAN,),
            )
        ),
        _speed_left_out(
            NotPlaceable(
                reason=SpeedLeftOutReason.BEYOND_CLASS_SPANS,
                classifying_part=ProbePart.ALL_CORE,
                classifying_figure_seconds=0.5,
                nearest_spans=(FAST_SPAN,),
            ),
            run="10/1",
        ),
    )

    lines = _report_lines(comparison)

    assert (
        f"  candidate 9/1 {INTEGRATION_FIGURE}: beyond the class spans: "
        "all-core 1.9000 s, past slow (up to 1.8000 s)"
    ) in lines
    assert (
        f"  candidate 10/1 {INTEGRATION_FIGURE}: beyond the class spans: "
        "all-core 0.5000 s, below fast (from 0.9000 s)"
    ) in lines


def test_a_job_with_no_probe_line_points_to_its_log():
    comparison = _with_left_out(
        _speed_left_out(
            SpeedNotReported(
                not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
            )
        )
    )

    assert (
        f"  candidate 9/1 {INTEGRATION_FIGURE}: speed not reported, as the "
        "job's log has no runner speed line; a job from before the probe "
        "has none, otherwise look in its log for `runner speed: not "
        "measured (...)`"
    ) in _report_lines(comparison)


def test_a_probe_that_did_not_measure_says_what_it_said():
    comparison = _with_left_out(
        _speed_left_out(
            SpeedNotReported(
                not_reported=NotReportedReason.PROBE_DID_NOT_MEASURE,
                probe_said="timed out after 60 s",
            )
        )
    )

    assert (
        f"  candidate 9/1 {INTEGRATION_FIGURE}: speed not reported, as the "
        "runner speed probe did not measure: timed out after 60 s"
    ) in _report_lines(comparison)


def test_a_job_off_the_calibrated_label_says_so():
    comparison = _with_left_out(
        _speed_left_out(
            NotCalibratedFor(
                reason=SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED
            )
        )
    )

    assert (
        f"  candidate 9/1 {INTEGRATION_FIGURE}: the job's runner label is "
        "not the one the speed classes were calibrated on"
    ) in _report_lines(comparison)


def test_a_needed_recalibration_names_its_jobs_and_how_to_recalibrate():
    lines = _report_lines(example_comparison())

    start = lines.index("Recalibration needed, for:")
    assert lines[start + 1 : start + 3] == [
        f"  baseline 49686152023/1 {INTEGRATION_FIGURE}: beyond the class "
        "spans: all-core 1.8500 s, past slow (up to 1.8000 s)",
        '  recalibrate with mise run measure:calibrate-speed; see "Runner '
        'speed calibration" in tasks/README.md',
    ]


def test_a_comparison_needing_no_recalibration_says_nothing_of_it():
    lines = _report_lines(_with_judgement(recalibration_needed=False))

    assert not any(line.startswith("Recalibration") for line in lines)


def test_no_class_judged_counts_the_jobs_left_out_by_reason_and_arm():
    not_reported = SpeedNotReported(
        not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
    )
    other_label = NotCalibratedFor(
        reason=SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED
    )
    thin = SpeedClassComparison(
        speed_class="fast",
        baseline_runs=0,
        candidate_runs=1,
        baseline_needs=5,
        candidate_needs=4,
        spreads=(),
        regressions=(),
        not_judged=(),
        verdict=ClassVerdict.TOO_THIN,
    )
    comparison = _with_left_out(
        *(
            _speed_left_out(not_reported, Arm.BASELINE, f"{n}/1")
            for n in range(2)
        ),
        *(
            _speed_left_out(not_reported, Arm.CANDIDATE, f"{n}/1")
            for n in range(3)
        ),
        _speed_left_out(other_label, Arm.CANDIDATE, "7/1"),
        speed_classes=(thin,),
    ).model_copy(update={"verdict": Verdict.TOO_FEW_RUNS})

    lines = _report_lines(comparison)

    assert lines[-2] == (
        "no class judged: 2 baseline and 3 candidate jobs left out as speed "
        "not reported; 0 baseline and 1 candidate jobs left out as runner "
        "label not calibrated"
    )


def test_a_judged_class_prints_no_count_of_jobs_left_out():
    assert not any(
        line.startswith("no class judged")
        for line in _report_lines(example_comparison())
    )


def test_failing_tasks_are_listed():
    assert (
        f"  49856472226/2: {INTEGRATION}/test:integration:research failed"
        in _report_lines(example_comparison())
    )


def test_an_empty_section_says_none():
    comparison = _with_judgement(
        speed_classes=(),
        test_count_regressions=(),
        test_count_not_judged=(),
    ).model_copy(update={"left_out": (), "failing_candidate_tasks": ()})

    lines = _report_lines(comparison)

    for heading in (
        "Speed classes: none",
        "Test-count regressions (over every admitted job): none",
        "Test counts not judged: none",
        "Left out: none",
        "Failing candidate tasks: none",
    ):
        assert heading in lines


def test_it_ends_with_the_verdict():
    comparison = example_comparison().model_copy(
        update={"verdict": Verdict.WITHIN_NOISE}
    )

    assert arm_comparison_report(comparison).endswith(
        "\nVerdict: within noise\n"
    )


class TestAPooledReport:
    def test_it_opens_with_the_pooled_warning(self):
        assert _report_lines(example_pooled_comparison())[0] == POOLED_WARNING

    def test_its_verdict_says_it_was_pooled(self):
        assert arm_comparison_report(example_pooled_comparison()).endswith(
            "\nVerdict: within noise (pooled across speed classes)\n"
        )

    def test_it_prints_the_rule_from_before_speed_classes(self):
        lines = _report_lines(example_pooled_comparison())

        assert lines[1:] == [
            "Stratum: macos on 3 CPUs",
            f"Figure under test: {INTEGRATION_FIGURE}",
            "Baseline runs: 49655686661/4",
            "Candidate runs: 49856472226/2",
            "Figures (median, minimum and maximum over the runs giving a "
            "value):",
            f"  {INTEGRATION_FIGURE} (seconds)",
            "    baseline: median 1842.0, minimum 1800.5, maximum 1900.0 "
            "(5 runs)",
            "    candidate: median 1830.0, minimum 1790.0, maximum 1850.25 "
            "(6 runs)",
            "Left out: none",
            "Failing candidate tasks: none",
            "Regressions: none",
            "Not judged: none",
            "Verdict: within noise (pooled across speed classes)",
        ]


MAC_VM_LEFT_OUT = LeftOut(
    arm=Arm.CANDIDATE,
    run="9/1",
    figure=None,
    job="Run unit tests (Mac VM)",
    reason=LeftOutReason.RUNS_IN_A_MAC_VM,
    conclusion=JobConclusion.SUCCESS,
)


@pytest.mark.parametrize(
    "example", [example_comparison, example_pooled_comparison]
)
def test_it_lists_and_counts_the_jobs_left_out_for_running_in_a_mac_vm(example):
    another = MAC_VM_LEFT_OUT.model_copy(
        update={"run": "10/1", "conclusion": JobConclusion.FAILURE}
    )
    lines = _report_lines(
        example().model_copy(update={"left_out": (MAC_VM_LEFT_OUT, another)})
    )

    left_out = lines.index("Left out:")
    assert lines[left_out + 1 : left_out + 4] == [
        "  candidate 9/1: the job runs in a VM on the maintainer's Mac "
        "(Run unit tests (Mac VM), success)",
        "  candidate 10/1: the job runs in a VM on the maintainer's Mac "
        "(Run unit tests (Mac VM), failure)",
        "Jobs left out because they run in a VM on the maintainer's Mac: 2",
    ]


def test_it_counts_no_mac_vm_jobs_when_there_are_none():
    assert "maintainer's Mac" not in arm_comparison_report(example_comparison())
