from tasks.shared.ci_timing.calibration_report import calibration_report
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.ci_timing.speed_calibration import (
    Fails,
    Holds,
    calibrate,
    calibration_repetitions,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.ci_timing.calibration_doubles import (
    SLUG,
    STAND_IN_TASK,
    oppositely_ordered_draw,
    repetition_job,
    runs_holding,
)
from tests.unit.tasks.shared.ci_timing.doubles import mac_vm_job_record

UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)


def _grouped_on_the_stand_in(jobs):
    return calibrate(
        calibration_repetitions(runs_holding(jobs), UBUNTU, STAND_IN_TASK),
        None,
    )


def test_a_holding_report_names_only_the_chosen_grouping_task():
    result = _grouped_on_the_stand_in(oppositely_ordered_draw())
    assert isinstance(result, Holds)

    report = calibration_report(SLUG, UBUNTU, [], result)

    assert report.count("; build:stand-in ") == 20
    assert "release-guard" not in report


def test_a_failing_report_names_the_chosen_grouping_tasks_order():
    result = _grouped_on_the_stand_in(
        oppositely_ordered_draw(fast_all_core=1.5, slow_all_core=1.0)
    )
    assert isinstance(result, Fails)

    report = calibration_report(SLUG, UBUNTU, [], result)

    assert (
        "its figures order the groups group 2, group 1, not as "
        "build:stand-in orders them: group 1, group 2"
    ) in report
    assert (
        "no part separates the groups by more than 2 guard bands in "
        "build:stand-in order"
    ) in report
    assert "release-guard" not in report


def _report_of(jobs) -> str:
    return calibration_report(SLUG, UBUNTU, [], _grouped_on_the_stand_in(jobs))


def test_a_report_counts_the_repetitions_run_in_a_mac_vm():
    in_a_mac_vm = [
        mac_vm_job_record(repetition_job(number).name) for number in (90, 91)
    ]

    lines = _report_of([*oppositely_ordered_draw(), *in_a_mac_vm]).splitlines()

    left_out = lines.index("Repetitions the stratum leaves out:")
    assert lines[left_out + 1 : left_out + 4] == [
        "  1020/1 rep 90 baseline: the job runs in a VM on the maintainer's "
        "Mac",
        "  1021/1 rep 91 baseline: the job runs in a VM on the maintainer's "
        "Mac",
        "Repetitions left out because they run in a VM on the maintainer's "
        "Mac: 2",
    ]


def test_a_report_with_no_mac_vm_repetition_counts_none():
    assert "maintainer's Mac" not in _report_of(oppositely_ordered_draw())
