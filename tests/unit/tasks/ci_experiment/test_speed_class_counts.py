from collections.abc import Callable, Iterable, Mapping

import pytest

from tasks.ci_experiment.branches import Arm
from tasks.ci_experiment.speed_class_counts import (
    ClassCounts,
    LandedRepetition,
    RepetitionNotPlaced,
    UnplaceableRepetitions,
    experiment_strata,
    remedy_for,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    JobRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    ProbeDidNotMeasure,
)
from tasks.shared.ci_timing.speed_classes import (
    RunnerSpeedClassification,
    SpeedLeftOutReason,
    UncalibratedClassification,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.ci_timing.calibration_doubles import (
    repetition_job,
)
from tests.unit.tasks.shared.ci_timing.speed_class_doubles import (
    MACOS_ON_3,
    UBUNTU,
    fast_and_slow,
)

FAST = 1.0
SLOW = 1.6
BETWEEN = 1.35
BEYOND = 2.5
UBUNTU_LATEST = "ubuntu-latest"
MACOS_LATEST = "macos-latest"


def _calibrated_ubuntu(stratum: Stratum) -> RunnerSpeedClassification:
    if stratum == UBUNTU:
        return fast_and_slow()
    return UncalibratedClassification()


def _ubuntu_job(number: int, arm: Arm, figure: float = FAST) -> JobRecord:
    return repetition_job(number, str(arm), all_core=figure)


def _macos_job(number: int, arm: Arm, *, cpus: int = 3) -> JobRecord:
    return repetition_job(
        number,
        str(arm),
        labels=(MACOS_LATEST,),
        os=OperatingSystem.MACOS,
        cpus=cpus,
    )


def _on_ubuntu(
    arm: Arm, figures: Iterable[float], first: int = 1
) -> list[LandedRepetition]:
    return [
        LandedRepetition(
            arm, number, {UBUNTU_LATEST: _ubuntu_job(number, arm, figure)}
        )
        for number, figure in enumerate(figures, start=first)
    ]


def _counts(
    landed: Iterable[LandedRepetition],
    *,
    target: int = 5,
    oses: tuple[str, ...] = (UBUNTU_LATEST,),
    classification: Callable[
        [Stratum], RunnerSpeedClassification
    ] = _calibrated_ubuntu,
) -> ClassCounts:
    return ClassCounts.of(
        target=target,
        oses=oses,
        classification=classification,
        landed=landed,
    )


def _pushes(counts: ClassCounts) -> Mapping[Arm, int]:
    return {arm: counts.actual_push(arm) for arm in Arm}


def _e1_draw() -> list[LandedRepetition]:
    return [
        *_on_ubuntu(Arm.BASELINE, [FAST] * 6 + [SLOW] * 4),
        *_on_ubuntu(Arm.CANDIDATE, [FAST] * 3 + [SLOW] * 7),
    ]


def test_experiment_strata_map_each_os_label_to_its_stratum():
    assert experiment_strata(
        ("ubuntu-latest", "macos-latest", "ubuntu-24.04")
    ) == {
        UBUNTU: ("ubuntu-latest", "ubuntu-24.04"),
        MACOS_ON_3: ("macos-latest",),
    }


def test_e1s_draw_tops_up_the_slow_class_by_one_baseline_repetition():
    counts = _counts(_e1_draw())

    assert counts.class_to_top_up(UBUNTU) == "slow"
    assert _pushes(counts) == {Arm.BASELINE: 1, Arm.CANDIDATE: 0}


def test_equal_shortfalls_top_up_the_faster_class():
    counts = _counts(
        [
            *_on_ubuntu(Arm.BASELINE, [FAST] * 4 + [SLOW] * 4),
            *_on_ubuntu(Arm.CANDIDATE, [FAST] * 4 + [SLOW] * 4),
        ]
    )

    assert counts.class_to_top_up(UBUNTU) == "fast"
    assert _pushes(counts) == {Arm.BASELINE: 1, Arm.CANDIDATE: 1}


def test_the_class_short_the_fewest_summed_over_the_arms_is_topped_up():
    counts = _counts(
        [
            *_on_ubuntu(Arm.BASELINE, [FAST] * 3 + [SLOW] * 2),
            *_on_ubuntu(Arm.CANDIDATE, [FAST] * 3 + [SLOW] * 5),
        ]
    )

    assert counts.class_to_top_up(UBUNTU) == "slow"
    assert _pushes(counts) == {Arm.BASELINE: 3, Arm.CANDIDATE: 0}


def test_one_class_holding_the_target_in_every_arm_pushes_nothing():
    counts = _counts(
        [
            *_on_ubuntu(Arm.BASELINE, [FAST] * 5),
            *_on_ubuntu(Arm.CANDIDATE, [FAST] * 5 + [SLOW]),
        ]
    )

    assert counts.target_met
    assert _pushes(counts) == {Arm.BASELINE: 0, Arm.CANDIDATE: 0}


def test_a_target_met_in_one_stratum_but_not_another_is_not_met():
    both = (UBUNTU_LATEST, MACOS_LATEST)
    landed = [
        LandedRepetition(
            arm,
            number,
            {
                UBUNTU_LATEST: _ubuntu_job(number, arm),
                **(
                    {MACOS_LATEST: _macos_job(number, arm)}
                    if number <= 4
                    else {}
                ),
            },
        )
        for arm in Arm
        for number in range(1, 6)
    ]

    counts = _counts(landed, oses=both)

    assert not counts.target_met
    assert _pushes(counts) == {Arm.BASELINE: 1, Arm.CANDIDATE: 1}


def test_an_arm_short_in_two_strata_pushes_its_larger_shortfall():
    ubuntu_and_macos = (UBUNTU_LATEST, MACOS_LATEST)
    landed = [
        LandedRepetition(
            Arm.BASELINE,
            number,
            {
                **(
                    {UBUNTU_LATEST: _ubuntu_job(number, Arm.BASELINE)}
                    if number <= 3
                    else {}
                ),
                MACOS_LATEST: _macos_job(number, Arm.BASELINE),
            },
        )
        for number in range(1, 5)
    ] + [
        LandedRepetition(
            Arm.CANDIDATE,
            number,
            {
                UBUNTU_LATEST: _ubuntu_job(number, Arm.CANDIDATE),
                MACOS_LATEST: _macos_job(number, Arm.CANDIDATE),
            },
        )
        for number in range(1, 6)
    ]

    counts = _counts(landed, oses=ubuntu_and_macos)

    assert counts.wanted_push(Arm.BASELINE) == 2
    assert _pushes(counts) == {Arm.BASELINE: 2, Arm.CANDIDATE: 0}


def test_an_arm_two_below_its_cap_pushes_two_of_a_shortfall_of_three():
    counts = _counts(
        [
            *_on_ubuntu(Arm.BASELINE, [FAST] * 2 + [BEYOND] * 11),
            *_on_ubuntu(Arm.CANDIDATE, [FAST] * 5),
        ]
    )

    assert counts.cap == 15
    assert counts.room_under_cap(Arm.BASELINE) == 2
    assert _pushes(counts) == {Arm.BASELINE: 2, Arm.CANDIDATE: 0}


def test_an_arm_past_its_cap_has_no_room_and_pushes_nothing():
    counts = _counts(
        [
            *_on_ubuntu(Arm.BASELINE, [FAST] * 2 + [BEYOND] * 14),
            *_on_ubuntu(Arm.CANDIDATE, [FAST] * 5),
        ]
    )

    assert counts.room_under_cap(Arm.BASELINE) == 0
    assert _pushes(counts) == {Arm.BASELINE: 0, Arm.CANDIDATE: 0}


def test_a_repetition_run_in_two_strata_takes_one_place_under_the_cap():
    landed = [
        LandedRepetition(
            Arm.BASELINE,
            1,
            {
                UBUNTU_LATEST: _ubuntu_job(1, Arm.BASELINE),
                MACOS_LATEST: _macos_job(1, Arm.BASELINE),
            },
        )
    ]

    counts = _counts(landed, oses=(UBUNTU_LATEST, MACOS_LATEST))

    assert counts.room_under_cap(Arm.BASELINE) == 14


@pytest.mark.parametrize(
    "job",
    [
        repetition_job(
            1,
            speed=NotReported(reason=NotReportedReason.NO_RUNNER_SPEED_LINE),
        ),
        repetition_job(1, all_core=BETWEEN),
        repetition_job(1, all_core=BEYOND),
    ],
    ids=["speed not reported", "unclassified", "beyond the class spans"],
)
def test_a_repetition_left_out_for_speed_lands_in_no_class_but_takes_room(
    job,
):
    counts = _counts([LandedRepetition(Arm.BASELINE, 1, {UBUNTU_LATEST: job})])

    assert all(
        counts.count(UBUNTU, speed_class, Arm.BASELINE) == 0
        for speed_class in ("fast", "slow")
    )
    assert counts.room_under_cap(Arm.BASELINE) == 14


def test_a_macos_job_off_the_strata_cpu_count_lands_in_no_class():
    landed = [
        LandedRepetition(
            Arm.BASELINE, 1, {MACOS_LATEST: _macos_job(1, Arm.BASELINE, cpus=4)}
        )
    ]

    counts = _counts(
        landed,
        oses=(MACOS_LATEST,),
        classification=lambda _: UncalibratedClassification(),
    )

    assert (
        counts.count(MACOS_ON_3, "every runner (uncalibrated)", Arm.BASELINE)
        == 0
    )
    assert counts.unplaced_reasons(MACOS_ON_3, Arm.BASELINE) == (
        LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
    )


def _checksum_differs(number: int) -> JobRecord:
    return repetition_job(
        number,
        speed=NotReported(
            reason=NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS
        ),
    )


def test_target_many_landed_and_none_placed_is_unplaceable():
    counts = _counts(
        LandedRepetition(Arm.BASELINE, number, {UBUNTU_LATEST: job})
        for number, job in (
            (number, _checksum_differs(number)) for number in range(1, 6)
        )
    )

    assert counts.unplaceable == UnplaceableRepetitions(
        stratum=UBUNTU,
        arm=Arm.BASELINE,
        count=5,
        reason=NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS,
        remedy=remedy_for(
            NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS, fast_and_slow()
        ),
    )


def test_the_commonest_reason_names_an_unplaceable_arm():
    unprobed = repetition_job(
        1, speed=NotReported(reason=NotReportedReason.NO_RUNNER_SPEED_LINE)
    )
    jobs = [repetition_job(1, all_core=BEYOND)] * 3 + [unprobed] * 2

    counts = _counts(
        LandedRepetition(Arm.BASELINE, number, {UBUNTU_LATEST: job})
        for number, job in enumerate(jobs, start=1)
    )

    assert counts.unplaceable is not None
    assert counts.unplaceable.reason is SpeedLeftOutReason.BEYOND_CLASS_SPANS
    assert "measure:calibrate-speed" in counts.unplaceable.remedy


def test_target_many_unplaced_since_the_last_placed_is_unplaceable():
    counts = _counts(_on_ubuntu(Arm.BASELINE, [FAST] + [BEYOND] * 5))

    assert counts.unplaceable is not None
    assert counts.unplaceable.count == 5
    assert counts.unplaceable.reason is SpeedLeftOutReason.BEYOND_CLASS_SPANS


def test_a_repetition_with_no_job_on_the_strata_os_is_unplaced():
    counts = _counts([LandedRepetition(Arm.BASELINE, 1, {})])

    assert counts.unplaced_reasons(UBUNTU, Arm.BASELINE) == (
        RepetitionNotPlaced.NO_JOB_ON_THE_STRATUMS_OS,
    )


def test_target_many_repetitions_with_no_job_on_the_os_are_unplaceable():
    counts = _counts(
        LandedRepetition(Arm.BASELINE, number, {}) for number in range(1, 6)
    )

    assert counts.unplaceable is not None
    assert counts.unplaceable.reason is (
        RepetitionNotPlaced.NO_JOB_ON_THE_STRATUMS_OS
    )


@pytest.mark.parametrize(
    "landed",
    [
        _on_ubuntu(Arm.BASELINE, [BEYOND] * 4),
        _on_ubuntu(Arm.BASELINE, [FAST] + [BEYOND] * 4),
        _on_ubuntu(Arm.BASELINE, [BEYOND] * 4 + [FAST]),
    ],
    ids=["four unplaced", "five with one placed", "four since one placed"],
)
def test_fewer_than_target_unplaced_or_one_placed_is_not_unplaceable(landed):
    assert _counts(landed).unplaceable is None


REMEDIES = {
    SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE: (
        "recalibrate the stratum with mise run measure:calibrate-speed"
    ),
    SpeedLeftOutReason.BEYOND_CLASS_SPANS: (
        "recalibrate the stratum with mise run measure:calibrate-speed"
    ),
    SpeedLeftOutReason.UNCLASSIFIED: (
        "the runners fall between the class spans; recalibrate the stratum "
        "with mise run measure:calibrate-speed if it persists"
    ),
    NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS: (
        "the arms ran another probe than this workspace's: push from a "
        "workspace whose probe matches the arms', or start a new slug from "
        "a base that runs the current probe"
    ),
    NotReportedReason.NO_RUNNER_SPEED_LINE: (
        "arms begun before the probe print no runner speed line: finish the "
        "slug from a workspace at its base, whose generator does not require "
        "the probe, or start a new slug; if the arms do run the probe, look "
        "in a repetition job's log for why its probe step printed nothing"
    ),
    NotReportedReason.PROBE_DID_NOT_MEASURE: (
        "the probe printed no figures: look in a repetition job's log for "
        "'runner speed: not measured (...)' and fix the probe"
    ),
    SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED: (
        "that runner label is not calibrated: start a new slug with --os "
        "ubuntu-latest"
    ),
    LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT: (
        "the runners ran off the stratum's CPU count: start a new slug "
        "once runners of the stratum's CPU count are back"
    ),
    LeftOutReason.CPU_COUNT_NOT_REPORTED: (
        "the jobs report no CPU count: look in a repetition job's log for "
        "its logical CPUs line"
    ),
    RepetitionNotPlaced.NO_JOB_ON_THE_STRATUMS_OS: (
        "the repetition's run holds no job of the stratum's OS: read the run "
        "with mise run measure:ci-run <run> to see why"
    ),
    NotReportedReason.NO_JOB_LOG: (
        "read a repetition job's run with mise run measure:ci-run <run> to "
        "see why"
    ),
}


@pytest.mark.parametrize(("reason", "remedy"), REMEDIES.items())
def test_every_reason_an_arm_is_unplaceable_names_its_remedy(reason, remedy):
    assert remedy_for(reason, fast_and_slow()) == remedy


def test_a_probe_that_did_not_measure_is_unplaced_by_its_record_reason():
    job = repetition_job(1, speed=ProbeDidNotMeasure(why="timed out"))

    counts = _counts([LandedRepetition(Arm.BASELINE, 1, {UBUNTU_LATEST: job})])

    assert counts.unplaced_reasons(UBUNTU, Arm.BASELINE) == (
        NotReportedReason.PROBE_DID_NOT_MEASURE,
    )


def test_raising_the_cap_gives_the_arm_short_the_most_room_for_its_shortfall():
    counts = _counts(
        [
            *_on_ubuntu(Arm.BASELINE, [FAST] * 2 + [BEYOND] * 14),
            *_on_ubuntu(Arm.CANDIDATE, [FAST] * 5),
        ]
    )

    raised = counts.target_with_room
    after = _counts(
        [
            *_on_ubuntu(Arm.BASELINE, [FAST] * 2 + [BEYOND] * 14),
            *_on_ubuntu(Arm.CANDIDATE, [FAST] * 5),
        ],
        target=raised,
    )

    assert raised == 7
    assert after.room_under_cap(Arm.BASELINE) >= after.wanted_push(Arm.BASELINE)


def test_raising_the_cap_gives_every_short_arm_room_by_the_target_it_needs():
    landed = [
        *_on_ubuntu(Arm.BASELINE, [BEYOND] * 13 + [FAST] * 2),
        *_on_ubuntu(Arm.CANDIDATE, [BEYOND] * 15 + [FAST] * 3),
    ]
    counts = _counts(landed)

    raised = counts.target_with_room
    after = _counts(landed, target=raised)

    assert raised == 8
    assert all(
        after.room_under_cap(arm) >= after.wanted_push(arm) for arm in Arm
    )


def test_an_arm_capped_on_one_stratum_leaves_the_other_arm_its_push():
    both = (UBUNTU_LATEST, MACOS_LATEST)
    capped = [
        LandedRepetition(
            Arm.BASELINE,
            number,
            {
                UBUNTU_LATEST: _ubuntu_job(
                    number, Arm.BASELINE, FAST if number <= 2 else BEYOND
                ),
                MACOS_LATEST: _macos_job(number, Arm.BASELINE),
            },
        )
        for number in range(1, 17)
    ]
    short_on_macos = [
        LandedRepetition(
            Arm.CANDIDATE,
            number,
            {
                UBUNTU_LATEST: _ubuntu_job(number, Arm.CANDIDATE),
                **(
                    {MACOS_LATEST: _macos_job(number, Arm.CANDIDATE)}
                    if number <= 3
                    else {}
                ),
            },
        )
        for number in range(1, 6)
    ]

    counts = _counts([*capped, *short_on_macos], oses=both)

    assert _pushes(counts) == {Arm.BASELINE: 0, Arm.CANDIDATE: 2}
