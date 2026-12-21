"""How long a concurrency-group job waited on the group, and on a runner.

The shape is run 48501144593's: its prerelease job 149014168829 was created
08:39:22 and started 10:10:49, and the previous ``accelerator-release``
holder, job 149009682350 of run 48501100598, completed 10:05:46 (``gh api
repos/atomicinnovation/accelerator/actions/runs/48501144593/attempts/1/jobs``
and ``…/runs/48501100598/jobs?filter=all``). That run, like most ``main``
runs, was updated days later when its release approval was cancelled.
"""

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

import pytest

from tasks.shared.ci_timing.concurrency_wait import (
    HOLDER_LOOKBACK,
    CandidateJob,
    HolderWindow,
    WaitingJob,
    group_members,
    holder_candidates,
    holder_lookup,
    queue_split,
)
from tasks.shared.ci_timing.errors import HolderWindowTruncatedError
from tasks.shared.ci_timing.record import QueueSplit
from tasks.shared.ci_timing.workflow import Workflow

CREATED = datetime(2026, 12, 10, 8, 39, 22, tzinfo=UTC)
STARTED = datetime(2026, 12, 10, 10, 10, 49, tzinfo=UTC)
WAITING = WaitingJob(
    job_id=149014168829, created_at=CREATED, started_at=STARTED
)
WINDOW = HolderWindow(
    repository="o/r",
    workflow_id=11,
    event="push",
    branch="main",
    job=WAITING,
)
DIRECTORY = "concurrency/job-149014168829"
RUNS_ENDPOINT = (
    "repos/o/r/actions/workflows/11/runs?event=push&branch=main"
    "&created=2026-11-10T08:39:22Z..2026-12-10T10:10:49Z&per_page=100"
)


def _at(clock: str, day: int = 10) -> datetime:
    hour, minute, second = (int(part) for part in clock.split(":"))
    return datetime(2026, 12, day, hour, minute, second, tzinfo=UTC)


def _candidate(
    job_id: int,
    completed_at: datetime,
    *,
    started_at: datetime | None = None,
    ran: bool = True,
) -> CandidateJob:
    return CandidateJob(
        job_id=job_id,
        name="Create prerelease",
        ran=ran,
        started_at=started_at or _at("07:00:00"),
        completed_at=completed_at,
    )


class TestQueueSplit:
    def test_the_previous_holder_splits_the_queue_into_lock_and_runner(self):
        split = queue_split(
            WAITING,
            [
                _candidate(
                    149009682350, _at("10:05:46"), started_at=_at("08:31:08")
                ),
                _candidate(1, _at("07:00:00"), started_at=_at("06:00:00")),
            ],
        )

        assert split.holder_job_id == 149009682350
        assert split.lock_wait_seconds / 60 == pytest.approx(86.4)
        assert split.runner_queue_seconds / 60 == pytest.approx(5.05)
        assert (
            split.lock_wait_seconds + split.runner_queue_seconds
        ) / 60 == pytest.approx(91.45)

    def test_with_no_holder_in_the_window_all_the_queue_is_runner_queue(self):
        split = queue_split(WAITING, [_candidate(1, _at("07:00:00"))])

        assert split == QueueSplit(
            holder_job_id=None,
            lock_wait_seconds=0.0,
            runner_queue_seconds=5487.0,
        )

    def test_the_later_of_two_candidates_in_the_window_holds_the_lock(self):
        split = queue_split(
            WAITING,
            [_candidate(1, _at("09:00:00")), _candidate(2, _at("09:30:00"))],
        )

        assert split.holder_job_id == 2

    @pytest.mark.parametrize(
        ("completed_at", "holder"),
        [(CREATED, None), (STARTED, 7)],
    )
    def test_the_window_excludes_its_start_and_includes_its_end(
        self, completed_at, holder
    ):
        split = queue_split(WAITING, [_candidate(7, completed_at)])

        assert split.holder_job_id == holder

    def test_a_job_that_never_ran_is_not_a_holder(self):
        skipped = _candidate(1, _at("09:00:00"), ran=False)
        cancelled_before_starting = _candidate(
            2, _at("09:10:00"), started_at=_at("09:10:00")
        )

        split = queue_split(WAITING, [skipped, cancelled_before_starting])

        assert split.holder_job_id is None

    def test_a_job_outside_the_group_is_not_a_holder(self):
        workflow = Workflow.parse(
            "on: push\n"
            "jobs:\n"
            "  prerelease:\n"
            "    name: Create prerelease\n"
            "    concurrency: {group: accelerator-release}\n"
            "  ci-passed:\n"
            "    name: CI passed\n"
        )
        outside = CandidateJob(
            job_id=3,
            name="CI passed",
            ran=True,
            started_at=_at("09:00:00"),
            completed_at=_at("09:30:00"),
        )

        members = group_members(
            [_candidate(1, _at("09:00:00")), outside],
            workflow,
            "accelerator-release",
        )

        assert queue_split(WAITING, members).holder_job_id == 1


def _runs_page(
    runs: Sequence[tuple[int, str]], total_count: int | None = None
) -> bytes:
    return json.dumps(
        {
            "total_count": len(runs) if total_count is None else total_count,
            "workflow_runs": [
                {"id": run_id, "updated_at": updated_at}
                for run_id, updated_at in runs
            ],
        }
    ).encode()


def _job_entry(
    job_id: int,
    *,
    name: str = "Create prerelease",
    run_attempt: int = 1,
    status: str = "completed",
    conclusion: str | None = "success",
    runner_name: str | None = "GitHub Actions 9",
    started_at: str | None = "2026-12-10T08:31:08Z",
    completed_at: str | None = "2026-12-10T10:05:46Z",
) -> dict:
    return {
        "id": job_id,
        "name": name,
        "run_attempt": run_attempt,
        "status": status,
        "conclusion": conclusion,
        "runner_name": runner_name,
        "started_at": started_at,
        "completed_at": completed_at,
    }


def _jobs_page(jobs: Sequence[dict]) -> bytes:
    return json.dumps({"total_count": len(jobs), "jobs": list(jobs)}).encode()


def _runs_path(page: int) -> str:
    return f"{DIRECTORY}/runs-page-{page}.json"


def _jobs_path(run_id: int, page: int = 1) -> str:
    return f"{DIRECTORY}/run-{run_id}-jobs-page-{page}.json"


def _jobs_endpoint(run_id: int, page: int = 1) -> str:
    return (
        f"repos/o/r/actions/runs/{run_id}/jobs"
        f"?filter=all&per_page=100&page={page}"
    )


def _requested(saved: Mapping[str, bytes]) -> list[tuple[str, str]]:
    return [
        (request.path, request.endpoint)
        for request in holder_lookup(WINDOW, saved.get).requests
        if request.path not in saved
    ]


class TestHolderLookupRequests:
    def test_with_nothing_saved_the_windowed_runs_page_is_requested(self):
        assert _requested({}) == [
            (_runs_path(1), f"{RUNS_ENDPOINT}&page=1"),
        ]

    def test_the_branch_and_event_are_encoded_into_the_query(self):
        window = HolderWindow(
            repository="o/r",
            workflow_id=11,
            event="pull_request",
            branch="fork/x&created=2000-01-01..2000-01-02#{owner}+%",
            job=WAITING,
        )

        assert window.runs_page(1).endpoint == (
            "repos/o/r/actions/workflows/11/runs?event=pull_request"
            "&branch=fork%2Fx%26created%3D2000-01-01..2000-01-02%23%7Bowner"
            "%7D%2B%25"
            "&created=2026-11-10T08:39:22Z..2026-12-10T10:10:49Z"
            "&per_page=100&page=1"
        )

    def test_the_window_looks_back_thirty_days(self):
        assert HOLDER_LOOKBACK.days == 30

    def test_after_a_full_runs_page_the_next_page_is_requested(self):
        full = [(run, "2026-12-15T09:22:11Z") for run in range(1, 101)]

        assert _requested({_runs_path(1): _runs_page(full, 150)}) == [
            (_runs_path(2), f"{RUNS_ENDPOINT}&page=2"),
        ]

    def test_after_a_short_page_each_run_updated_after_the_wait_is_read(self):
        saved = {
            _runs_path(1): _runs_page(
                [
                    (48501100598, "2026-12-15T09:23:13Z"),
                    (3, "2026-12-01T00:00:00Z"),
                    (4, "2026-12-10T08:39:23Z"),
                ]
            )
        }

        assert _requested(saved) == [
            (_jobs_path(48501100598), _jobs_endpoint(48501100598)),
            (_jobs_path(4), _jobs_endpoint(4)),
        ]

    def test_a_full_jobs_page_asks_for_the_next(self):
        saved = {
            _runs_path(1): _runs_page([(5, "2026-12-15T09:23:13Z")]),
            _jobs_path(5): _jobs_page([_job_entry(n) for n in range(100)]),
        }

        assert _requested(saved) == [(_jobs_path(5, 2), _jobs_endpoint(5, 2))]

    def test_once_every_page_is_saved_nothing_is_requested(self):
        saved = {
            _runs_path(1): _runs_page([(5, "2026-12-15T09:23:13Z")]),
            _jobs_path(5): _jobs_page([_job_entry(149009682350)]),
        }

        assert _requested(saved) == []

    def test_a_window_github_would_truncate_is_refused(self):
        saved = {_runs_path(1): _runs_page([], total_count=1001)}

        with pytest.raises(HolderWindowTruncatedError, match="1001"):
            holder_lookup(WINDOW, saved.get)

    def test_a_window_of_exactly_1000_runs_is_read(self):
        saved = {_runs_path(1): _runs_page([], total_count=1000)}

        assert holder_candidates(WINDOW, saved.get) == ()


class TestHolderCandidates:
    def _candidates(self, *jobs: dict) -> tuple[CandidateJob, ...]:
        saved = {
            _runs_path(1): _runs_page([(5, "2026-12-15T09:23:13Z")]),
            _jobs_path(5): _jobs_page(jobs),
        }
        return holder_candidates(WINDOW, saved.get)

    def test_every_attempts_jobs_of_every_kept_run_are_candidates(self):
        candidates = self._candidates(
            _job_entry(1, run_attempt=1), _job_entry(2, run_attempt=2)
        )

        assert [candidate.job_id for candidate in candidates] == [1, 2]
        assert candidates[0] == CandidateJob(
            job_id=1,
            name="Create prerelease",
            ran=True,
            started_at=_at("08:31:08"),
            completed_at=_at("10:05:46"),
        )

    @pytest.mark.parametrize("runner_name", [None, ""])
    def test_a_job_without_a_runner_did_not_run(self, runner_name):
        [candidate] = self._candidates(_job_entry(1, runner_name=runner_name))

        assert not candidate.ran

    def test_a_job_still_waiting_in_a_run_in_progress_is_no_candidate(self):
        candidates = self._candidates(
            _job_entry(
                1,
                status="waiting",
                conclusion=None,
                runner_name=None,
                started_at=None,
                completed_at=None,
            ),
            _job_entry(
                2,
                status="queued",
                conclusion=None,
                started_at="2026-12-10T09:00:00Z",
                completed_at=None,
            ),
        )

        assert candidates == ()

    def test_an_incomplete_lookup_has_no_candidates_yet(self):
        assert holder_candidates(WINDOW, {}.get) is None

    def test_a_lookup_missing_one_runs_jobs_has_no_candidates_yet(self):
        saved = {
            _runs_path(1): _runs_page(
                [(5, "2026-12-15T09:23:13Z"), (6, "2026-12-15T09:23:13Z")]
            ),
            _jobs_path(5): _jobs_page([_job_entry(149009682350)]),
        }

        assert holder_candidates(WINDOW, saved.get) is None

    def test_a_run_last_updated_as_the_wait_began_is_not_read(self):
        saved = {
            _runs_path(1): _runs_page([(5, "2026-12-10T08:39:22Z")]),
        }

        assert holder_candidates(WINDOW, saved.get) == ()


@pytest.mark.parametrize(
    "holder",
    [
        _job_entry(2, run_attempt=1, completed_at="2026-12-10T10:05:46Z"),
        _job_entry(
            2,
            name="Create release",
            started_at="2026-12-10T09:30:00Z",
            completed_at="2026-12-10T10:05:46Z",
        ),
        _job_entry(2, run_attempt=3, completed_at="2026-12-10T10:05:46Z"),
    ],
    ids=[
        "in an earlier attempt of its run",
        "a release approved days after its run was created",
        "in a re-run of a run created weeks earlier",
    ],
)
def test_a_holder_in_any_run_updated_after_the_wait_began_is_found(holder):
    saved = {
        _runs_path(1): _runs_page([(5, "2026-12-15T09:22:11Z")]),
        _jobs_path(5): _jobs_page(
            [
                _job_entry(
                    1, run_attempt=2, completed_at="2026-12-10T09:00:00Z"
                ),
                holder,
            ]
        ),
    }

    split = queue_split(WAITING, holder_candidates(WINDOW, saved.get) or ())

    assert split.holder_job_id == 2
