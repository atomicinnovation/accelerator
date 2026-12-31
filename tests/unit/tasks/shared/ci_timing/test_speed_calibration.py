from fractions import Fraction

import pytest

from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing.comparison import (
    Arm,
)
from tasks.shared.ci_timing.errors import (
    MixedRunnerLabelsError,
    NoRepetitionInTheStratumError,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    JobConclusion,
    NotReportedReason,
    OperatingSystem,
    ProbeDidNotMeasure,
    Reported,
    RustCache,
)
from tasks.shared.ci_timing.speed_calibration import (
    SPEED_GROUPING_TASK,
    Coldness,
    Fails,
    GroupingFigureMissing,
    Holds,
    Interleaved,
    OneGroupObserved,
    Separated,
    TooCold,
    TooFewWarmYet,
    UnusableRepetition,
    UsableRepetition,
    calibrate,
    calibration_repetitions,
    guard_band,
    speed_groups,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.ci_timing.calibration_doubles import (
    STAND_IN_TASK,
    draw,
    oppositely_ordered_draw,
    part_figure,
    repetition_job,
    runs_holding,
    speed_of,
    unprobed_job,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    mac_vm_job_record,
    run_record,
)

UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)
MACOS = Stratum(os=OperatingSystem.MACOS, cpus=3)


def _repetitions(jobs, stratum=UBUNTU, grouping_task=SPEED_GROUPING_TASK):
    return calibration_repetitions(runs_holding(jobs), stratum, grouping_task)


def _usable(jobs) -> list[UsableRepetition]:
    considered = _repetitions(jobs).considered
    assert all(isinstance(each, UsableRepetition) for each in considered)
    return list(considered)


def _calibrate(jobs, stratum=UBUNTU, toward_the_target=None):
    return calibrate(_repetitions(jobs, stratum), toward_the_target)


def _group_figures(groups) -> list[list[float]]:
    return [
        [float(member.grouping_seconds) for member in group.members]
        for group in groups
    ]


def _two_groups(fast=1.0, slow=1.5, *, spread=0.1, per_group=10):
    return draw(
        {
            800.0: [fast] * per_group,
            1000.0: [slow] * per_group,
        },
        spread=spread,
    )


class TestSpeedGroups:
    def test_a_gap_above_ten_percent_splits_the_groups(self):
        jobs = [
            repetition_job(number, release_guard=figure)
            for number, figure in enumerate(
                (1000.0, 800.0, 1100.0, 820.0, 900.0), start=1
            )
        ]

        groups = speed_groups(_usable(jobs))

        assert _group_figures(groups) == [
            [800.0, 820.0, 900.0],
            [1000.0, 1100.0],
        ]

    def test_a_gap_of_exactly_ten_percent_stays_one_group(self):
        jobs = [
            repetition_job(1, release_guard=0.7),
            repetition_job(2, release_guard=0.77),
        ]

        assert _group_figures(speed_groups(_usable(jobs))) == [[0.7, 0.77]]

    def test_a_gap_one_step_above_ten_percent_splits(self):
        jobs = [
            repetition_job(1, release_guard=0.7),
            repetition_job(2, release_guard=0.7701),
        ]

        assert _group_figures(speed_groups(_usable(jobs))) == [
            [0.7],
            [0.7701],
        ]


class TestGuardBand:
    def test_the_widest_warm_spread_is_the_guard_band(self):
        jobs = [
            repetition_job(1, all_core=4.0, spread=0.2),
            repetition_job(2, all_core=4.2, spread=0.5),
            repetition_job(3, all_core=4.4, spread=0.3),
        ]

        assert guard_band(ProbePart.ALL_CORE, _usable(jobs)) == Fraction(1, 2)


class TestCalibrationRepetitions:
    def test_repetitions_are_taken_by_number_then_baseline_first(self):
        jobs = [
            repetition_job(2, "candidate"),
            repetition_job(1, "candidate"),
            repetition_job(2, "baseline"),
            repetition_job(1, "baseline"),
        ]

        considered = _repetitions(jobs).considered

        assert [(each.repetition, each.arm) for each in considered] == [
            (1, Arm.BASELINE),
            (1, Arm.CANDIDATE),
            (2, Arm.BASELINE),
            (2, Arm.CANDIDATE),
        ]

    def test_the_41st_and_later_are_ignored_and_listed(self):
        jobs = [repetition_job(number) for number in range(42, 0, -1)]

        selection = _calibrate(jobs).selection

        assert [each.repetition for each in selection.considered] == list(
            range(1, 41)
        )
        assert [each.repetition for each in selection.ignored] == [41, 42]

    def test_an_unusable_repetition_keeps_its_place_among_the_40(self):
        jobs = [unprobed_job(1)] + [
            repetition_job(number) for number in range(2, 42)
        ]

        selection = _calibrate(jobs).selection

        assert len(selection.considered) == 40
        assert isinstance(selection.considered[0], UnusableRepetition)
        assert [each.repetition for each in selection.ignored] == [41]

    def test_a_repetition_that_did_not_run_takes_no_place(self):
        jobs = [
            repetition_job(1, conclusion=JobConclusion.SKIPPED),
            *(repetition_job(number) for number in range(2, 42)),
        ]

        selection = _calibrate(jobs).selection

        assert [each.repetition for each in selection.did_not_run] == [1]
        assert [each.repetition for each in selection.considered] == list(
            range(2, 42)
        )
        assert selection.ignored == ()

    def test_a_repetition_the_stratum_leaves_out_is_listed_apart(self):
        jobs = [
            repetition_job(1, os=OperatingSystem.MACOS, cpus=4),
            repetition_job(2, os=OperatingSystem.MACOS, cpus=3),
        ]

        repetitions = _repetitions(jobs, MACOS)

        assert [each.repetition for each in repetitions.considered] == [2]
        [left_out] = repetitions.left_out
        assert left_out.repetition == 1
        assert left_out.reason is LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT

    @pytest.mark.parametrize("stratum", [UBUNTU, MACOS])
    @pytest.mark.parametrize("cpus", [3, 4])
    def test_a_repetition_run_in_a_mac_vm_is_listed_apart(self, stratum, cpus):
        ordinary = repetition_job(1, os=stratum.os, cpus=3)
        in_a_mac_vm = mac_vm_job_record(repetition_job(2).name, cpus=cpus)

        repetitions = _repetitions([ordinary, in_a_mac_vm], stratum)

        assert [each.repetition for each in repetitions.considered] == [1]
        [left_out] = repetitions.left_out
        assert left_out.repetition == 2
        assert left_out.reason is LeftOutReason.RUNS_IN_A_MAC_VM

    def test_a_mac_vm_repetition_that_never_ran_is_not_listed(self):
        skipped = mac_vm_job_record(
            repetition_job(2).name, conclusion=JobConclusion.SKIPPED
        )

        repetitions = _repetitions([repetition_job(1), skipped], UBUNTU)

        assert repetitions.left_out == ()

    def test_jobs_of_another_stratum_or_no_repetition_are_not_read(self):
        record = run_record(
            1000,
            repetition_job(1, os=OperatingSystem.MACOS),
            repetition_job(2),
        )

        repetitions = calibration_repetitions(
            [record], UBUNTU, SPEED_GROUPING_TASK
        )

        assert [each.repetition for each in repetitions.considered] == [2]
        assert repetitions.left_out == ()

    def test_a_repetition_without_a_probe_line_is_unusable(self):
        [unusable] = _repetitions([unprobed_job(1)]).considered

        assert isinstance(unusable, UnusableRepetition)
        assert unusable.reasons == (NotReportedReason.NO_RUNNER_SPEED_LINE,)

    def test_a_repetition_whose_probe_did_not_measure_is_unusable_saying_why(
        self,
    ):
        did_not_measure = ProbeDidNotMeasure(why="timed out after 60 s")
        [unusable] = _repetitions(
            [repetition_job(1, speed=did_not_measure)]
        ).considered

        assert isinstance(unusable, UnusableRepetition)
        assert unusable.reasons == (did_not_measure,)

    def test_a_repetition_without_a_grouping_figure_is_unusable(self):
        [unusable] = _repetitions(
            [repetition_job(1, release_guard=None)]
        ).considered

        assert isinstance(unusable, UnusableRepetition)
        assert unusable.reasons == (GroupingFigureMissing(SPEED_GROUPING_TASK),)

    def test_the_reason_names_the_chosen_grouping_task(self):
        [unusable] = _repetitions(
            [repetition_job(1)], grouping_task=STAND_IN_TASK
        ).considered

        assert isinstance(unusable, UnusableRepetition)
        assert [str(reason) for reason in unusable.reasons] == [
            "the job reports no Finished in figure for build:stand-in"
        ]

    def test_an_unusable_repetition_lists_every_reason(self):
        [unusable] = _repetitions(
            [unprobed_job(1, release_guard=None)]
        ).considered

        assert unusable.reasons == (
            NotReportedReason.NO_RUNNER_SPEED_LINE,
            GroupingFigureMissing(SPEED_GROUPING_TASK),
        )

    def test_a_usable_repetition_holds_its_figures_exactly(self):
        [usable] = _usable(
            [
                repetition_job(
                    3,
                    "candidate",
                    release_guard=900.1,
                    all_core=1.1,
                    spread=0.2,
                    probe_step_seconds=2.7,
                )
            ]
        )

        assert usable.run == "1000/1"
        assert usable.repetition == 3
        assert usable.arm is Arm.CANDIDATE
        assert usable.grouping_seconds == Fraction("900.1")
        assert usable.probe_step_seconds == Fraction("2.7")
        reading = usable.reading(ProbePart.ALL_CORE)
        assert (reading.figure, reading.lowest, reading.highest) == (
            Fraction("1.1"),
            Fraction("1.0"),
            Fraction("1.2"),
        )

    @pytest.mark.parametrize(
        ("warm", "expected"), [(True, True), (False, False), (None, False)]
    )
    def test_a_repetition_is_warm_only_when_every_restore_fully_matched(
        self, warm, expected
    ):
        [usable] = _usable([repetition_job(1, warm=warm)])

        assert usable.warm is expected

    @pytest.mark.parametrize(
        ("warm", "cold_because"),
        [
            (True, None),
            (False, Coldness.RESTORE_NOT_FULLY_MATCHED),
            (None, Coldness.RUST_CACHE_NOT_REPORTED),
        ],
    )
    def test_a_cold_repetition_says_why_it_is_cold(self, warm, cold_because):
        [usable] = _usable([repetition_job(1, warm=warm)])

        assert usable.cold_because is cold_because

    def test_a_cache_reading_with_no_restore_is_cold(self):
        job = repetition_job(1).model_copy(
            update={
                "rust_cache": Reported(value=RustCache(restores=(), saved=True))
            }
        )

        [usable] = _usable([job])

        assert usable.cold_because is Coldness.NO_RESTORE
        assert not usable.warm


class TestTheGroupingTask:
    def test_the_groups_follow_the_chosen_tasks_figures(self):
        repetitions = _repetitions(
            oppositely_ordered_draw(), grouping_task=STAND_IN_TASK
        )

        result = calibrate(repetitions, None)

        assert isinstance(result, Holds)
        assert {
            each.name: [member.repetition for member in each.group.members]
            for each in result.classes
        } == {"fast": list(range(1, 11)), "slow": list(range(11, 21))}


class TestAStratumWithNoRepetitionToConsider:
    def test_a_stratum_the_experiment_never_ran_is_refused(self):
        with pytest.raises(
            NoRepetitionInTheStratumError,
            match=(
                r"^the experiment holds no repetition of the macos on 3 CPUs "
                r"stratum to consider$"
            ),
        ):
            _calibrate([repetition_job(1)], stratum=MACOS)

    def test_a_stratum_whose_repetitions_are_all_left_out_is_refused_saying_why(
        self,
    ):
        jobs = [
            repetition_job(number, os=OperatingSystem.MACOS, cpus=4)
            for number in (1, 2)
        ]

        with pytest.raises(
            NoRepetitionInTheStratumError,
            match=(
                r"to consider; 2 repetitions are left out: the job ran off "
                r"the stratum's CPU count$"
            ),
        ):
            _calibrate(jobs, stratum=MACOS)

    def test_repetitions_that_did_not_run_leave_too_few_warm_yet(self):
        jobs = [
            repetition_job(1, conclusion=JobConclusion.SKIPPED),
            repetition_job(1, "candidate", conclusion=JobConclusion.SKIPPED),
        ]

        assert isinstance(_calibrate(jobs), TooFewWarmYet)


class TestTooFewWarm:
    def test_19_warm_among_40_considered_are_too_cold(self):
        jobs = [
            repetition_job(number, warm=number <= 19) for number in range(1, 41)
        ]

        result = _calibrate(jobs)

        assert isinstance(result, TooCold)
        assert result.selection.cold_count == 21

    def test_20_warm_among_the_first_40_give_an_outcome(self):
        jobs = [
            repetition_job(number, warm=number <= 20) for number in range(1, 41)
        ]

        assert isinstance(_calibrate(jobs), OneGroupObserved)

    def test_too_few_warm_yet_asks_for_half_the_warm_needed_more_per_arm(
        self,
    ):
        jobs = [
            repetition_job(
                (offset // 2) + 1,
                "baseline" if offset % 2 == 0 else "candidate",
                warm=offset < 15,
            )
            for offset in range(30)
        ]

        result = _calibrate(
            jobs, toward_the_target={Arm.BASELINE: 15, Arm.CANDIDATE: 15}
        )

        assert isinstance(result, TooFewWarmYet)
        assert result.warm_needed == 5
        assert result.repetitions_to_ask_for == 18

    def test_the_target_exceeds_what_counts_toward_it_when_some_did_not_run(
        self,
    ):
        jobs = [
            repetition_job(
                (offset // 2) + 1,
                "baseline" if offset % 2 == 0 else "candidate",
                warm=offset < 16,
            )
            for offset in range(36)
        ]

        result = _calibrate(
            jobs, toward_the_target={Arm.BASELINE: 20, Arm.CANDIDATE: 20}
        )

        assert isinstance(result, TooFewWarmYet)
        assert result.repetitions_to_ask_for == 22

    def test_offline_too_few_warm_yet_has_no_target(self):
        jobs = [repetition_job(number) for number in range(1, 11)]

        result = _calibrate(jobs, toward_the_target=None)

        assert isinstance(result, TooFewWarmYet)
        assert result.repetitions_to_ask_for is None

    def test_fewer_places_left_than_warm_needed_is_too_cold_at_once(self):
        jobs = [
            repetition_job(number, warm=number <= 17) for number in range(1, 39)
        ]

        result = _calibrate(jobs)

        assert isinstance(result, TooCold)
        assert result.selection.cold_count == 21

    def test_a_cold_repetition_takes_no_part_in_groups_or_guard_bands(self):
        jobs = [
            *_two_groups(),
            repetition_job(30, release_guard=900.0, all_core=1.25, warm=False),
            repetition_job(
                31, release_guard=1000.0, all_core=1.5, spread=2.0, warm=False
            ),
        ]

        result = _calibrate(jobs)

        assert isinstance(result, Holds)
        assert result.selection.cold_count == 2
        [separation] = result.separations
        assert separation.guard_band == Fraction("0.1")

    def test_unprobed_repetitions_are_all_unusable_and_write_nothing(self):
        jobs = [
            unprobed_job(number, release_guard=figure)
            for number, figure in enumerate(
                (1020.0, 1090.0, 760.0, 1100.0, 830.0) * 4, start=1
            )
        ]

        result = _calibrate(jobs)

        assert isinstance(result, TooFewWarmYet)
        assert all(
            isinstance(each, UnusableRepetition)
            for each in result.selection.considered
        )


class TestOutcomes:
    def test_two_groups_more_than_twice_the_guard_band_apart_hold(self):
        result = _calibrate(_two_groups(fast=1.0, slow=1.5))

        assert isinstance(result, Holds)
        assert result.classifying_part is ProbePart.ALL_CORE
        assert [
            (each.name, each.class_span.lowest, each.class_span.highest)
            for each in result.classes
        ] == [
            ("fast", Fraction("0.9"), Fraction("1.1")),
            ("slow", Fraction("1.4"), Fraction("1.6")),
        ]

    def test_the_class_span_is_the_observed_span_widened_by_the_guard_band(
        self,
    ):
        jobs = [
            repetition_job(number, all_core=figure, spread=spread)
            for number, (figure, spread) in enumerate(
                [(4.0, 0.2), (4.4, 0.5), (4.2, 0.3)] * 7, start=1
            )
        ]
        jobs.append(repetition_job(30, all_core=4.1, spread=2.0, warm=False))

        result = _calibrate(jobs)

        assert isinstance(result, OneGroupObserved)
        [one_group] = result.classes
        assert (one_group.observed.lowest, one_group.observed.highest) == (
            Fraction(4),
            Fraction("4.4"),
        )
        assert (
            one_group.class_span.lowest,
            one_group.class_span.highest,
        ) == (Fraction("3.5"), Fraction("4.9"))

    def test_one_group_is_one_group_observed_classified_by_all_core(self):
        result = _calibrate(draw({900.0: [1.0] * 20}))

        assert isinstance(result, OneGroupObserved)
        assert result.classifying_part is ProbePart.ALL_CORE
        assert [each.name for each in result.classes] == ["one group"]

    def test_a_gap_of_exactly_twice_the_guard_band_fails(self):
        result = _calibrate(_two_groups(fast=1.1, slow=1.3, spread=0.1))

        assert isinstance(result, Fails)
        [separation] = result.separations
        [gap] = separation.adjacent_gaps
        assert gap == Separated(gap=Fraction("0.2"), multiple=Fraction(2))
        assert not separation.separates

    def test_a_smaller_gap_fails(self):
        result = _calibrate(_two_groups(fast=1.1, slow=1.25, spread=0.1))

        assert isinstance(result, Fails)

    def test_interleaved_figures_fail_with_their_overlap(self):
        jobs = draw({800.0: [1.0] * 9 + [1.3], 1000.0: [1.2] * 10}, spread=0.1)

        result = _calibrate(jobs)

        assert isinstance(result, Fails)
        [separation] = result.separations
        assert separation.adjacent_gaps == (
            Interleaved(overlap=Fraction("0.1")),
        )

    def test_three_groups_of_which_one_pair_separates_fail(self):
        jobs = draw(
            {
                700.0: [1.0] * 7,
                800.0: [1.1] * 7,
                1000.0: [1.6] * 6,
            },
            spread=0.1,
        )

        result = _calibrate(jobs)

        assert isinstance(result, Fails)
        [separation] = result.separations
        assert len(separation.adjacent_gaps) == 2

    def test_three_groups_ordered_differently_by_their_figures_fail(self):
        jobs = draw(
            {
                700.0: [1.0] * 7,
                800.0: [2.0] * 7,
                1000.0: [1.5] * 6,
            },
            spread=0.1,
        )

        result = _calibrate(jobs)

        assert isinstance(result, Fails)
        [separation] = result.separations
        assert not separation.order_matches
        assert all(
            isinstance(gap, Separated) for gap in separation.adjacent_gaps
        )

    def test_three_groups_that_separate_are_fast_middle_and_slow(self):
        jobs = draw(
            {
                700.0: [1.0] * 7,
                800.0: [1.5] * 7,
                1000.0: [2.0] * 6,
            },
            spread=0.1,
        )

        result = _calibrate(jobs)

        assert isinstance(result, Holds)
        assert [each.name for each in result.classes] == [
            "fast",
            "middle 1",
            "slow",
        ]

    def test_four_classes_number_their_middles(self):
        jobs = draw(
            {
                600.0: [1.0] * 5,
                700.0: [1.5] * 5,
                800.0: [2.0] * 5,
                1000.0: [2.5] * 5,
            },
            spread=0.1,
        )

        result = _calibrate(jobs)

        assert [each.name for each in result.classes] == [
            "fast",
            "middle 1",
            "middle 2",
            "slow",
        ]

    def test_mixed_runner_labels_are_refused(self):
        jobs = [
            repetition_job(1),
            repetition_job(2, labels=("ubuntu-24.04",)),
        ]

        with pytest.raises(MixedRunnerLabelsError, match=r"ubuntu-24\.04"):
            _calibrate(jobs)

    @pytest.mark.parametrize(
        ("labels", "named"),
        [
            (("self-hosted", "linux"), "self-hosted linux"),
            ((), "no label"),
        ],
    )
    def test_one_label_set_without_exactly_one_label_is_refused(
        self, labels, named
    ):
        jobs = [repetition_job(number, labels=labels) for number in (1, 2)]

        with pytest.raises(
            MixedRunnerLabelsError,
            match=(
                rf"^the usable repetitions ran on the runner labels {named}; "
                r"a calibration is of one runner label$"
            ),
        ):
            _calibrate(jobs)


def _three_parts(
    number: int,
    release_guard: float,
    all_core: float,
    single_core: float,
    memory: float,
    *,
    spreads: tuple[float, float, float] = (0.1, 0.1, 0.1),
):
    return repetition_job(
        number,
        release_guard=release_guard,
        speed=speed_of(
            part_figure(ProbePart.ALL_CORE, all_core, spreads[0]),
            part_figure(ProbePart.SINGLE_CORE, single_core, spreads[1]),
            part_figure(ProbePart.MEMORY, memory, spreads[2]),
        ),
    )


def _three_part_draw(fast, slow, *, spreads=(0.1, 0.1, 0.1)):
    return [
        _three_parts(number, 800.0, *fast, spreads=spreads)
        for number in range(1, 11)
    ] + [
        _three_parts(number, 1000.0, *slow, spreads=spreads)
        for number in range(11, 21)
    ]


class TestTheClassifyingPart:
    def test_the_part_with_the_larger_multiple_classifies(self):
        result = _calibrate(
            _three_part_draw(fast=(1.0, 1.0, 1.0), slow=(1.3, 1.5, 1.05))
        )

        assert isinstance(result, Holds)
        assert result.classifying_part is ProbePart.SINGLE_CORE
        assert result.why == (
            "single-core separates the groups with the widest narrowest gap, "
            "5.00 times its guard band"
        )

    def test_on_an_equal_multiple_all_core_classifies(self):
        result = _calibrate(
            _three_part_draw(fast=(1.0, 1.0, 1.0), slow=(1.5, 1.5, 1.5))
        )

        assert isinstance(result, Holds)
        assert result.classifying_part is ProbePart.ALL_CORE
        assert result.why == (
            "all-core separates the groups with the widest narrowest gap, "
            "5.00 times its guard band; it ties with single-core and memory, "
            "and comes first in probe part order"
        )

    def test_with_single_core_and_memory_equal_single_core_classifies(self):
        result = _calibrate(
            _three_part_draw(fast=(1.0, 1.0, 1.0), slow=(1.3, 1.5, 1.5))
        )

        assert isinstance(result, Holds)
        assert result.classifying_part is ProbePart.SINGLE_CORE
        assert result.why == (
            "single-core separates the groups with the widest narrowest gap, "
            "5.00 times its guard band; it ties with memory, and comes first "
            "in probe part order"
        )

    def test_with_a_zero_guard_band_touching_figures_fail(self):
        result = _calibrate(_two_groups(fast=1.0, slow=1.0, spread=0.0))

        assert isinstance(result, Fails)

    def test_with_a_zero_guard_band_a_positive_gap_holds(self):
        result = _calibrate(_two_groups(fast=1.0, slow=1.0001, spread=0.0))

        assert isinstance(result, Holds)
        [separation] = result.separations
        assert separation.adjacent_gaps == (
            Separated(gap=Fraction("0.0001"), multiple=None),
        )

    def test_two_parts_with_zero_bands_that_separate_pick_all_core(self):
        result = _calibrate(
            _three_part_draw(
                fast=(1.0, 1.0, 1.0),
                slow=(1.5, 1.5, 1.0),
                spreads=(0.0, 0.0, 0.0),
            )
        )

        assert isinstance(result, Holds)
        assert result.classifying_part is ProbePart.ALL_CORE
        assert result.why == (
            "all-core separates the groups with the widest narrowest gap, an "
            "unbounded multiple of its guard band, which is 0; it ties with "
            "single-core, and comes first in probe part order"
        )
