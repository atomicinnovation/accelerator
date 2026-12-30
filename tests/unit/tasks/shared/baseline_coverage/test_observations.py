import pytest

from tasks.shared.baseline_coverage.observations import (
    JobLanes,
    JobOs,
    JobTasks,
    LaneCount,
    LaneIdentities,
    LaneShown,
    ReadingNotReported,
    StepCommand,
    sole_leg_count,
    what_run_shows,
)
from tasks.shared.baseline_coverage.runs import PipelineRun, ScheduledRun
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.record import (
    JobConclusion,
    NotReported,
    NotReportedReason,
    Reported,
)
from tests.unit.tasks.shared.baseline_coverage.histories import LATER
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    MACOS,
    RUNTIME_PIN_GUARD,
    TASKS,
    UBUNTU,
    VISUALISER,
    check_key,
    lane_key,
    reference,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    job,
    lane,
    pipeline_run,
    scheduled_run,
    step,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    mac_vm_job_record,
    task_record,
)

RUN = "10/1"
TEST_A = "tests/test_a.py::test_a"
TEST_B = "tests/test_a.py::test_b"
TEST_C = "tests/test_a.py::test_c"
UNRECOGNISED = NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED


def _shown(*jobs):
    return what_run_shows(
        PipelineRun(
            pipeline_run(10, Pipeline.PULL_REQUEST, LATER, jobs=jobs),
            Pipeline.PULL_REQUEST,
        )
    )


def _not_reported(reason):
    return NotReported(reason=reason)


def _references(*texts):
    return Reported(value=frozenset(reference(text) for text in texts))


def test_the_legs_of_one_lane_are_joined_and_counted_once_each():
    shows = _shown(
        job("Tests 1", UBUNTU, lanes=[lane(TASKS, TEST_A, TEST_B)]),
        job("Tests 2", UBUNTU, lanes=[lane(TASKS, TEST_B, TEST_C)]),
    )

    assert shows.run == RUN
    assert shows.lanes == {
        lane_key(TASKS, UBUNTU): LaneShown(
            references=_references(
                f"{TASKS}|ubuntu|{TEST_A}",
                f"{TASKS}|ubuntu|{TEST_B}",
                f"{TASKS}|ubuntu|{TEST_C}",
            ),
            count=Reported(value=3),
            jobs=("Tests 1", "Tests 2"),
        )
    }
    assert shows.not_reported == ()


def test_a_sole_leg_gives_its_recorded_count():
    assert sole_leg_count(
        [lane(TASKS, count=12, identities_not_reported=UNRECOGNISED)]
    ) == Reported(value=12)


def test_a_sole_leg_whose_count_is_not_reported_gives_that_reading():
    not_finished = NotReportedReason.LANE_DID_NOT_FINISH
    assert sole_leg_count(
        [lane(TASKS, count=not_finished, identities_not_reported=UNRECOGNISED)]
    ) == _not_reported(not_finished)


def test_several_legs_give_no_count_whatever_their_counts():
    count = sole_leg_count(
        [
            lane(TASKS, count=12, identities_not_reported=UNRECOGNISED),
            lane(TASKS, count=7, identities_not_reported=UNRECOGNISED),
        ]
    )

    assert isinstance(count, NotReported)


def test_a_sole_leg_without_identities_still_gives_its_count():
    shows = _shown(
        job(
            "Tests",
            UBUNTU,
            lanes=[lane(TASKS, count=12, identities_not_reported=UNRECOGNISED)],
        )
    )

    assert shows.lanes[lane_key(TASKS, UBUNTU)] == LaneShown(
        references=_not_reported(UNRECOGNISED),
        count=Reported(value=12),
        jobs=("Tests",),
    )


def test_a_leg_whose_count_is_not_reported_leaves_the_lane_uncounted():
    not_finished = NotReportedReason.LANE_DID_NOT_FINISH
    shows = _shown(
        job("Tests 1", UBUNTU, lanes=[lane(TASKS, TEST_A)]),
        job("Tests 2", UBUNTU, lanes=[lane(TASKS, TEST_B, count=not_finished)]),
    )

    assert shows.lanes[lane_key(TASKS, UBUNTU)].count == _not_reported(
        not_finished
    )


def test_several_legs_one_without_identities_leave_the_lane_uncounted():
    shows = _shown(
        job("Tests 1", UBUNTU, lanes=[lane(TASKS, TEST_A)]),
        job(
            "Tests 2",
            UBUNTU,
            lanes=[lane(TASKS, count=4, identities_not_reported=UNRECOGNISED)],
        ),
    )

    assert isinstance(shows.lanes[lane_key(TASKS, UBUNTU)].count, NotReported)


def test_each_leg_reading_not_reported_names_its_lane():
    not_finished = NotReportedReason.LANE_DID_NOT_FINISH
    shows = _shown(
        job(
            "Tests",
            UBUNTU,
            lanes=[
                lane(TASKS, count=3, identities_not_reported=UNRECOGNISED),
                lane(VISUALISER, TEST_A, count=not_finished),
            ],
        )
    )

    assert shows.not_reported == (
        ReadingNotReported(
            RUN, "Tests", UBUNTU, LaneIdentities(TASKS), UNRECOGNISED
        ),
        ReadingNotReported(
            RUN, "Tests", UBUNTU, LaneCount(VISUALISER), not_finished
        ),
    )


def test_a_job_whose_lanes_are_not_reported_shows_none_of_them():
    no_log = NotReportedReason.NO_JOB_LOG
    shows = _shown(
        job("Tests 1", UBUNTU, lanes_not_reported=no_log),
        job("Tests 2", MACOS, lanes=[lane(TASKS, TEST_A)]),
    )

    assert list(shows.lanes) == [lane_key(TASKS, MACOS)]
    assert shows.not_reported == (
        ReadingNotReported(RUN, "Tests 1", UBUNTU, JobLanes(), no_log),
    )


def test_a_job_whose_os_is_not_reported_shows_nothing():
    no_label = NotReportedReason.NO_OS_LABEL
    shows = _shown(
        job(
            "Tests",
            UBUNTU,
            lanes=[lane(TASKS, TEST_A)],
            tasks=["lint:check"],
            os_not_reported=no_label,
        )
    )

    assert shows.lanes == {}
    assert shows.checks == {}
    assert shows.not_reported == (
        ReadingNotReported(RUN, "Tests", None, JobOs(), no_label),
    )


def test_a_job_whose_tasks_are_not_reported_shows_its_lanes_but_no_checks():
    no_log = NotReportedReason.NO_JOB_LOG
    shows = _shown(
        job(
            "Tests",
            UBUNTU,
            lanes=[lane(TASKS, TEST_A)],
            tasks_not_reported=no_log,
        )
    )

    assert list(shows.lanes) == [lane_key(TASKS, UBUNTU)]
    assert shows.checks == {}
    assert shows.not_reported == (
        ReadingNotReported(RUN, "Tests", UBUNTU, JobTasks(), no_log),
    )


def test_a_job_that_did_not_run_is_passed_over():
    shows = _shown(
        job(
            "Tests",
            UBUNTU,
            lanes=[lane(TASKS, TEST_A)],
            tasks=["lint:check"],
            conclusion=JobConclusion.SKIPPED,
        )
    )

    assert shows.lanes == {}
    assert shows.checks == {}
    assert shows.not_reported == ()


def test_each_check_names_every_job_that_ran_it():
    shows = _shown(
        job("Check 1", UBUNTU, tasks=["lint:check", "test:unit:tasks"]),
        job("Check 2", UBUNTU, tasks=["lint:check", "types:check"]),
    )

    assert shows.checks == {
        check_key("ubuntu|task|lint:check"): ("Check 1", "Check 2"),
        check_key("ubuntu|task|types:check"): ("Check 2",),
    }


def test_a_step_command_not_reported_is_a_reading_unless_github_supplies_it():
    no_step = NotReportedReason.NO_WORKFLOW_STEP
    shows = _shown(
        job(
            "Check",
            MACOS,
            steps=[
                step("Mystery", no_step),
                step("Set up job", NotReportedReason.GITHUB_SUPPLIED_STEP),
            ],
        )
    )

    assert shows.not_reported == (
        ReadingNotReported(
            RUN, "Check", MACOS, StepCommand("Mystery"), no_step
        ),
    )


def test_a_scheduled_run_shows_only_its_completed_jobs_checks():
    shows = what_run_shows(
        ScheduledRun(
            scheduled_run(
                10,
                RUNTIME_PIN_GUARD,
                LATER,
                jobs=[
                    job("Pins", UBUNTU, tasks=["pins:check"]),
                    job(
                        "Lock",
                        UBUNTU,
                        tasks=["lock:check"],
                        conclusion=JobConclusion.FAILURE,
                    ),
                    job(
                        "Runtime",
                        MACOS,
                        tasks=["runtime:check"],
                        conclusion=JobConclusion.CANCELLED,
                    ),
                ],
            ),
            RUNTIME_PIN_GUARD,
        )
    )

    assert shows.checks == {
        check_key("ubuntu|task|lock:check"): ("Lock",),
        check_key("ubuntu|task|pins:check"): ("Pins",),
    }


def test_a_pipeline_run_shows_what_its_jobs_that_did_not_complete_ran():
    shows = _shown(
        job(
            "Tests",
            UBUNTU,
            lanes=[lane(TASKS, TEST_A)],
            tasks=["lint:check"],
            conclusion=JobConclusion.CANCELLED,
        ),
        job(
            "Check",
            MACOS,
            tasks=["types:check"],
            conclusion=NotReportedReason.NO_JOB_LOG,
        ),
    )

    assert list(shows.lanes) == [lane_key(TASKS, UBUNTU)]
    assert shows.checks == {
        check_key("ubuntu|task|lint:check"): ("Tests",),
        check_key("macos|task|types:check"): ("Check",),
    }


_FIELDS = ["os_not_reported", "tasks_not_reported", "lanes_not_reported"]


@pytest.mark.parametrize("field", _FIELDS)
@pytest.mark.parametrize("reason", list(NotReportedReason))
def test_any_reading_not_reported_is_shown_without_refusing(field, reason):
    shows = _shown(
        job(
            "Tests",
            UBUNTU,
            lanes=[lane(TASKS, TEST_A)],
            tasks=["lint:check"],
            **{field: reason},
        )
    )

    assert [reading.reason for reading in shows.not_reported] == [reason]


@pytest.mark.parametrize(
    ("subject", "text"),
    [
        (JobOs(), "os"),
        (JobLanes(), "lanes"),
        (JobTasks(), "tasks"),
        (LaneIdentities(TASKS), f"lane {TASKS} identities"),
        (LaneCount(TASKS), f"lane {TASKS} count"),
        (StepCommand("Mystery"), "step Mystery command"),
    ],
)
def test_each_reading_subject_is_described_in_the_report_s_words(subject, text):
    reading = ReadingNotReported(RUN, "Tests", UBUNTU, subject, UNRECOGNISED)

    assert reading.described == (
        f"in {RUN}, job Tests, {text} not reported: {UNRECOGNISED}"
    )


def test_a_job_run_in_a_mac_vm_shows_nothing_and_hides_nothing():
    ordinary = job("Tests", UBUNTU, lanes=[lane(TASKS, TEST_A)])
    in_a_mac_vm = mac_vm_job_record(
        "Run unit tests (Mac VM)",
        lanes=[lane(TASKS, TEST_B)],
        tasks=[task_record("lint:check")],
    )

    assert _shown(ordinary, in_a_mac_vm) == _shown(ordinary)
