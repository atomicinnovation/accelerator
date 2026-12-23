import pytest

from tasks.shared.baseline_inventory.derived_runs import (
    attempt_time,
    derive_runs,
)
from tasks.shared.baseline_inventory.errors import (
    NoBaselineMainRunError,
    NoPullRequestRunError,
    UnqualifiedRunInSetError,
)
from tasks.shared.ci_timing.baseline_inventory import (
    LaneKey,
    Pipeline,
    attempt_id_of,
)
from tasks.shared.ci_timing.record import JobConclusion
from tests.unit.tasks.shared.baseline_inventory.set_records import (
    MACOS,
    UBUNTU,
    at,
    harness,
    job,
    lane,
    main_run,
    pull_request_run,
    run,
)


def _ids(runs: dict) -> dict:
    return {key: attempt_id_of(record) for key, record in runs.items()}


class TestTheBaselineAndCheckSourceRuns:
    def test_the_baseline_is_the_latest_main_attempt_whose_harness_succeeded(
        self,
    ):
        retried_main = main_run(1, attempt=2, created=0, started=60)
        latest_main = run(
            2,
            harness(UBUNTU, JobConclusion.FAILURE),
            harness(MACOS),
            created=30,
            started=30,
        )
        later_failing_main = run(
            3, harness(UBUNTU, JobConclusion.FAILURE), created=90
        )
        retried_pull_request = pull_request_run(
            4, attempt=2, created=10, started=100
        )
        later_created_pull_request = pull_request_run(5, created=80)

        derived = derive_runs(
            [
                retried_main,
                latest_main,
                later_failing_main,
                retried_pull_request,
                later_created_pull_request,
            ]
        )

        assert attempt_id_of(derived.baseline_main) == "1/2"
        assert _ids(derived.check_sources) == {
            Pipeline.PULL_REQUEST: "4/2",
            Pipeline.MAIN: "1/2",
        }

    def test_a_retried_attempt_is_later_than_a_run_created_before_it_started(
        self,
    ):
        derived = derive_runs(
            [
                main_run(1, attempt=2, created=0, started=60),
                main_run(2, created=30),
                pull_request_run(3),
            ]
        )

        assert attempt_id_of(derived.baseline_main) == "1/2"

    def test_no_main_run_whose_harness_succeeded_is_refused(self):
        with pytest.raises(NoBaselineMainRunError, match=r"; "):
            derive_runs(
                [
                    run(1, harness(UBUNTU, JobConclusion.FAILURE)),
                    pull_request_run(2),
                ]
            )

    def test_a_main_run_listing_no_harness_job_is_no_baseline(self):
        with pytest.raises(NoBaselineMainRunError):
            derive_runs([run(1, job("Check cli")), pull_request_run(2)])

    def test_a_set_with_no_pull_request_run_is_refused(self):
        with pytest.raises(NoPullRequestRunError, match=r"; "):
            derive_runs([main_run(1)])

    def test_a_run_that_does_not_qualify_is_refused_naming_it(self):
        with pytest.raises(UnqualifiedRunInSetError, match=r"run 2/1.*; "):
            derive_runs([main_run(1), pull_request_run(2, qualifying=False)])


class TestAttemptTime:
    def test_a_first_attempt_is_timed_by_its_creation(self):
        assert attempt_time(main_run(1, created=0, started=20)) == at(0)

    def test_a_later_attempt_is_timed_by_its_start(self):
        assert attempt_time(
            main_run(1, attempt=2, created=0, started=20)
        ) == at(20)


class TestLaneSourceRuns:
    def test_a_lane_the_baseline_ran_comes_from_it(self):
        baseline = main_run(2, job("Unit", lane("t", "a")), created=30)
        later_pull_request = pull_request_run(
            3, job("Unit", lane("t", "a")), created=60
        )

        derived = derive_runs([baseline, later_pull_request])

        assert _ids(derived.lane_sources) == {
            LaneKey(leaf="t", os=UBUNTU): "2/1"
        }

    def test_a_lane_only_older_main_runs_ran_comes_from_the_latest_of_them(
        self,
    ):
        derived = derive_runs(
            [
                main_run(1, job("Docker", lane("d", "a")), created=0),
                main_run(2, job("Docker", lane("d", "a")), created=10),
                main_run(3, created=20),
                pull_request_run(4, job("Docker", lane("d", "a")), created=30),
            ]
        )

        assert _ids(derived.lane_sources) == {
            LaneKey(leaf="d", os=UBUNTU): "2/1"
        }

    def test_a_pull_request_only_lane_comes_from_the_latest_run_of_it(self):
        derived = derive_runs(
            [
                main_run(1),
                pull_request_run(2, job("Only", lane("p", "a")), created=10),
                pull_request_run(3, job("Only", lane("p", "a")), created=20),
                pull_request_run(4, created=30),
            ]
        )

        assert _ids(derived.lane_sources) == {
            LaneKey(leaf="p", os=UBUNTU): "3/1"
        }

    def test_a_set_running_no_lane_has_no_lane_sources(self):
        derived = derive_runs([main_run(1), pull_request_run(2)])

        assert derived.lane_sources == {}
