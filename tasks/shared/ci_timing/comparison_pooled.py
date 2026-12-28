from collections.abc import Sequence

from tasks.shared.ci_timing.comparison import (
    MINIMUM_RUNS_PER_ARM,
    NO_REGRESSION_FLOOR,
    Arm,
    ArmComparison,
    FailingTask,
    Judgement,
    PooledJudgement,
    Verdict,
    attached_to_arms,
    check_present,
    exact_spread,
    failing_tasks,
    figure_spread,
    figures_under_test_present,
    judge_figures,
    refuse_a_critical_path_outside_macos,
    refuse_misplaced_repetitions,
    refuse_repeated_runs,
)
from tasks.shared.ci_timing.figure_gathering import (
    ArmFigures,
    FiguresSeen,
    Gathering,
    gather_figures,
    refuse_mixed_critical_paths,
    run_reference,
)
from tasks.shared.ci_timing.figures import Figure, FigureUnderTest
from tasks.shared.ci_timing.record import CiRunRecord, OperatingSystem
from tasks.shared.ci_timing.set_aside import NO_JOB_SET_ASIDE, SetAsideJobs
from tasks.shared.ci_timing.stratum import Stratum


def _verdict(
    figure_under_test: Figure,
    baseline: ArmFigures,
    candidate: ArmFigures,
    judgement: Judgement,
    failing: Sequence[FailingTask],
) -> Verdict:
    if judgement.regressions or failing:
        return Verdict.REJECTED
    improved = (
        exact_spread(candidate.of(figure_under_test)).median
        < exact_spread(baseline.of(figure_under_test)).minimum
    )
    return Verdict.ACCEPTED if improved else Verdict.WITHIN_NOISE


def compare_arms_pooled(
    baseline: Sequence[CiRunRecord],
    candidate: Sequence[CiRunRecord],
    stratum: Stratum,
    figure_under_test: FigureUnderTest,
    *,
    qualifying_only: bool,
    set_aside: SetAsideJobs = NO_JOB_SET_ASIDE,
) -> ArmComparison:
    """Compare the arms over the whole stratum, whatever its runner speed."""
    under_test = figure_under_test.figure
    refuse_a_critical_path_outside_macos(under_test, stratum)
    refuse_repeated_runs([*baseline, *candidate])
    refuse_misplaced_repetitions(Arm.BASELINE, baseline)
    refuse_misplaced_repetitions(Arm.CANDIDATE, candidate)
    gathering = Gathering(stratum, [], set_aside)
    baseline_runs = gathering.compared_runs(
        baseline, qualifying_only=qualifying_only
    )
    candidate_runs = gathering.compared_runs(
        candidate, qualifying_only=qualifying_only
    )
    every_run = [*baseline_runs, *candidate_runs]
    if stratum.os is OperatingSystem.MACOS:
        refuse_mixed_critical_paths(every_run)
    seen = FiguresSeen.across(stratum, every_run)
    before = gather_figures(gathering, baseline_runs, seen)
    after = gather_figures(gathering, candidate_runs, seen)
    figures = sorted(before.values.keys() | after.values.keys(), key=str)
    check_present(
        figure_under_test,
        figures_under_test_present(stratum, [*baseline, *candidate], figures),
    )
    failing = failing_tasks(candidate, gathering.set_aside)
    counted = min(len(before.of(under_test)), len(after.of(under_test)))
    if counted < MINIMUM_RUNS_PER_ARM:
        judgement = Judgement((), ())
        verdict = Verdict.TOO_FEW_RUNS
    else:
        judgement = judge_figures(
            figures, before, after, floor_seconds=NO_REGRESSION_FLOOR
        )
        verdict = _verdict(under_test, before, after, judgement, failing)
    return ArmComparison(
        stratum=stratum,
        figure_under_test=str(figure_under_test),
        qualifying_only=qualifying_only,
        baseline_runs=tuple(run_reference(record) for record in baseline),
        candidate_runs=tuple(run_reference(record) for record in candidate),
        judgement=PooledJudgement(
            spreads=tuple(figure_spread(f, before, after) for f in figures),
            regressions=judgement.regressions,
            not_judged=judgement.not_judged,
        ),
        left_out=attached_to_arms(gathering.left_out, baseline, candidate),
        failing_candidate_tasks=failing,
        verdict=verdict,
        pooled_across_speed_classes=True,
        stratum_uncalibrated=False,
    )
