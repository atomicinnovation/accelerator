from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from tasks.shared.ci_timing.api_resources import ApiJob, RunAttempt
from tasks.shared.ci_timing.job_graph import JobGraph, critical_path_record
from tasks.shared.ci_timing.record import (
    CriticalPath,
    MainCriticalPath,
    NotReported,
    NotReportedReason,
    PullRequestCriticalPath,
    QueueSplit,
    Reported,
    WorkflowCriticalPath,
)
from tasks.shared.ci_timing.workflow import Workflow
from tests.unit.tasks.shared.ci_timing.doubles import (
    MAC_VM_LABEL,
    api_job,
    api_step,
)

RUN_CREATED = datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
TARGET_CARRIED_OVER = NotReported(reason=NotReportedReason.TARGET_CARRIED_OVER)


def _at(minutes: float) -> datetime:
    return RUN_CREATED + timedelta(minutes=minutes)


def _stamp(minutes: float) -> str:
    return _at(minutes).strftime("%Y-%m-%dT%H:%M:%SZ")


def _job(
    job_id: int,
    name: str,
    *,
    created: float = 0,
    started: float,
    completed: float,
    run_attempt: int = 1,
    conclusion: str = "success",
    labels: Sequence[str] = ("ubuntu-latest",),
) -> ApiJob:
    return ApiJob.from_api(
        api_job(
            job_id,
            name,
            labels=labels,
            run_attempt=run_attempt,
            conclusion=conclusion,
            created_at=_stamp(created),
            started_at=_stamp(started),
            completed_at=_stamp(completed),
        )
    )


def _carried_over(job_id: int, name: str, *, ran_until: float) -> ApiJob:
    return _job(
        job_id,
        name,
        created=200,
        started=1,
        completed=ran_until,
        run_attempt=2,
    )


def _skipped(job_id: int, name: str, at: float) -> ApiJob:
    return ApiJob.from_api(
        api_job(
            job_id,
            name,
            runner_name=None,
            conclusion="skipped",
            created_at=_stamp(at),
        )
    )


def _attempt(
    *,
    event: str = "push",
    attempt: int = 1,
    run_started: float = 0,
) -> RunAttempt:
    return RunAttempt(
        run_id=7,
        attempt=attempt,
        event=event,
        status="completed",
        conclusion="success",
        head_sha="b" * 40,
        head_branch="main",
        workflow_id=11,
        workflow_path=".github/workflows/main.yml",
        created_at=RUN_CREATED,
        run_started_at=_at(run_started),
    )


def _graph(
    workflow: str,
    jobs: Sequence[ApiJob],
    queue_splits: Mapping[int, QueueSplit] | None = None,
) -> JobGraph:
    return JobGraph.from_workflow(
        Workflow.parse(workflow), jobs, queue_splits or {}
    )


DIAMOND = """\
on: push
jobs:
  a: {runs-on: ubuntu-latest}
  b: {runs-on: ubuntu-latest, needs: a}
  c: {runs-on: ubuntu-latest, needs: a}
  d: {runs-on: ubuntu-latest, needs: [b, c]}
"""


def _path_to(
    target: str,
    workflow: str,
    jobs: Sequence[ApiJob],
    queue_splits: Mapping[int, QueueSplit] | None = None,
) -> CriticalPath:
    return _graph(workflow, jobs, queue_splits).critical_path(
        to=next(job for job in jobs if job.name == target)
    )


def _diamond_path(b_minutes: float, c_minutes: float) -> CriticalPath:
    return _path_to(
        "d",
        DIAMOND,
        [
            _job(4, "d", started=60, completed=65),
            _job(3, "c", started=10, completed=10 + c_minutes),
            _job(2, "b", started=10, completed=10 + b_minutes),
            _job(1, "a", started=0, completed=10),
        ],
    )


class TestCriticalPath:
    def test_the_longest_path_by_execution_reaches_the_target(self):
        path = _diamond_path(b_minutes=30, c_minutes=20)

        assert path.jobs == ("a", "b", "d")
        assert path.execution_seconds == 45 * 60

    def test_equal_paths_are_broken_by_workflow_order(self):
        assert _diamond_path(b_minutes=20, c_minutes=20).jobs == (
            "a",
            "b",
            "d",
        )

    @pytest.mark.parametrize(
        ("ubuntu_minutes", "macos_minutes", "longest"),
        [(30, 20, "test (ubuntu-latest)"), (20, 30, "test (macos-latest)")],
    )
    def test_a_needer_waits_on_every_instance_of_a_matrix(
        self, ubuntu_minutes, macos_minutes, longest
    ):
        path = _path_to(
            "gate",
            """\
on: push
jobs:
  test:
    strategy: {matrix: {os: [ubuntu-latest, macos-latest]}}
    runs-on: ${{ matrix.os }}
  gate: {runs-on: ubuntu-latest, needs: test}
""",
            [
                _job(
                    1,
                    "test (ubuntu-latest)",
                    started=0,
                    completed=ubuntu_minutes,
                ),
                _job(
                    2, "test (macos-latest)", started=0, completed=macos_minutes
                ),
                _job(3, "gate", started=31, completed=32),
            ],
        )

        assert path.jobs == (
            longest,
            "gate",
        )

    def test_queues_are_summed_with_lock_wait_apart_from_runner_queue(self):
        path = _path_to(
            "d",
            DIAMOND,
            [
                _job(1, "a", created=0, started=2, completed=10),
                _job(2, "b", created=10, started=13, completed=40),
                _job(3, "c", created=10, started=11, completed=20),
                _job(4, "d", created=40, started=100, completed=105),
            ],
            {
                4: QueueSplit(
                    holder_job_id=9,
                    lock_wait_seconds=55 * 60,
                    runner_queue_seconds=5 * 60,
                )
            },
        )

        assert path == CriticalPath(
            jobs=("a", "b", "d"),
            execution_seconds=(8 + 27 + 5) * 60,
            runner_queue_seconds=(2 + 3 + 5) * 60,
            lock_wait_seconds=55 * 60,
        )


PULL_REQUEST = """\
on: pull_request
jobs:
  unit: {name: Run unit tests, runs-on: ubuntu-latest}
  integration: {name: Run integration tests, runs-on: macos-latest}
  ci-passed:
    name: CI passed
    runs-on: ubuntu-latest
    needs: [unit, integration]
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: ci-passed
"""


def test_a_pull_request_run_reports_its_path_and_wall_to_ci_passed():
    graph = _graph(
        PULL_REQUEST,
        [
            _job(1, "Run unit tests", started=1, completed=11),
            _job(2, "Run integration tests", started=2, completed=32),
            _job(3, "CI passed", created=32, started=33, completed=34),
            _skipped(4, "Create prerelease", 34),
        ],
    )

    record = critical_path_record(graph, _attempt(event="pull_request"))

    assert record == PullRequestCriticalPath(
        path=Reported(
            value=CriticalPath(
                jobs=("Run integration tests", "CI passed"),
                execution_seconds=31 * 60,
                runner_queue_seconds=3 * 60,
                lock_wait_seconds=0,
            )
        ),
        wall_to_ci_passed_seconds=Reported(value=34 * 60),
    )


MAIN = """\
on: push
jobs:
  check: {name: Check cli, runs-on: ubuntu-latest}
  assemble-runtime: {name: Assemble vendored runtime, runs-on: ubuntu-latest}
  ci-passed: {name: CI passed, runs-on: ubuntu-latest, needs: check}
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: [check, assemble-runtime]
    concurrency: {group: accelerator-release}
"""
PRERELEASE_WAIT = QueueSplit(
    holder_job_id=9, lock_wait_seconds=5184, runner_queue_seconds=5 * 60
)


def _main_jobs(
    *, prerelease: str = "success", run_attempt: int = 1
) -> list[ApiJob]:
    return [
        _job(1, "Check cli", started=1, completed=30, run_attempt=run_attempt),
        _job(
            2,
            "Assemble vendored runtime",
            started=1,
            completed=5,
            run_attempt=run_attempt,
        ),
        _job(3, "CI passed", created=30, started=31, completed=32),
        _job(
            4,
            "Create prerelease",
            created=35,
            started=126.4,
            completed=230,
            conclusion=prerelease,
            run_attempt=run_attempt,
        ),
    ]


class TestAMainRun:
    def _record(self, jobs: Sequence[ApiJob], **attempt) -> MainCriticalPath:
        record = critical_path_record(
            _graph(MAIN, jobs, {4: PRERELEASE_WAIT}), _attempt(**attempt)
        )
        assert isinstance(record, MainCriticalPath)
        return record

    def test_the_path_to_prerelease_splits_its_queue(self):
        record = self._record(_main_jobs())

        assert record.path == Reported(
            value=CriticalPath(
                jobs=("Check cli", "Create prerelease"),
                execution_seconds=29 * 60 + 6216,
                runner_queue_seconds=(1 + 5) * 60,
                lock_wait_seconds=5184,
            )
        )

    def test_the_gate_is_done_when_prereleases_last_need_completes(self):
        assert self._record(_main_jobs()).wall_to_gate_seconds == Reported(
            value=30 * 60
        )

    def test_a_published_prerelease_completes_the_run(self):
        assert self._record(
            _main_jobs()
        ).wall_to_prerelease_seconds == Reported(value=230 * 60)

    def test_a_prerelease_that_failed_published_nothing(self):
        record = self._record(_main_jobs(prerelease="failure"))

        assert record.wall_to_prerelease_seconds == NotReported(
            reason=NotReportedReason.PRERELEASE_DID_NOT_SUCCEED
        )

    def test_a_first_attempts_walls_run_from_the_runs_creation(self):
        record = self._record(_main_jobs(), run_started=5)

        assert record.wall_to_gate_seconds == Reported(value=30 * 60)

    def test_a_later_attempts_walls_run_from_its_own_start(self):
        record = self._record(
            _main_jobs(run_attempt=2), attempt=2, run_started=-10
        )

        assert record.wall_to_gate_seconds == Reported(value=40 * 60)

    def test_a_re_run_of_prerelease_alone_has_its_gate_done_at_once(self):
        jobs = [
            _carried_over(11, "Check cli", ran_until=30),
            _carried_over(12, "Assemble vendored runtime", ran_until=5),
            _carried_over(13, "CI passed", ran_until=32),
            _job(
                14,
                "Create prerelease",
                created=300,
                started=301,
                completed=400,
                run_attempt=2,
            ),
        ]

        record = self._record(jobs, attempt=2, run_started=300)

        assert record.wall_to_gate_seconds == Reported(value=0)
        assert record.path == Reported(
            value=CriticalPath(
                jobs=("Create prerelease",),
                execution_seconds=99 * 60,
                runner_queue_seconds=60,
                lock_wait_seconds=0,
            )
        )

    def test_a_gate_none_of_whose_jobs_finished_has_no_wall(self):
        jobs = [
            _skipped(1, "Check cli", 0),
            _skipped(2, "Assemble vendored runtime", 0),
            _skipped(3, "CI passed", 0),
            _job(4, "Create prerelease", created=1, started=2, completed=9),
        ]

        assert self._record(jobs).wall_to_gate_seconds == NotReported(
            reason=NotReportedReason.NO_GATE_JOB_FINISHED
        )

    def test_a_carried_over_prerelease_has_no_path_of_its_own(self):
        jobs = [
            _job(
                11,
                "Check cli",
                created=300,
                started=301,
                completed=330,
                run_attempt=2,
            ),
            _carried_over(12, "Assemble vendored runtime", ran_until=5),
            _carried_over(13, "CI passed", ran_until=32),
            _carried_over(14, "Create prerelease", ran_until=230),
        ]

        record = self._record(jobs, attempt=2, run_started=300)

        assert record == MainCriticalPath(
            path=TARGET_CARRIED_OVER,
            wall_to_gate_seconds=TARGET_CARRIED_OVER,
            wall_to_prerelease_seconds=TARGET_CARRIED_OVER,
        )


def test_a_re_run_carrying_its_gate_over_has_no_path_of_its_own():
    jobs = [
        _carried_over(11, "Run unit tests", ran_until=11),
        _carried_over(12, "Run integration tests", ran_until=32),
        _carried_over(13, "CI passed", ran_until=34),
        _job(
            14,
            "Create prerelease",
            created=300,
            started=301,
            completed=310,
            run_attempt=2,
        ),
    ]

    record = critical_path_record(
        _graph(PULL_REQUEST, jobs),
        _attempt(event="pull_request", attempt=2, run_started=300),
    )

    assert record == PullRequestCriticalPath(
        path=TARGET_CARRIED_OVER, wall_to_ci_passed_seconds=TARGET_CARRIED_OVER
    )


def test_a_re_run_counts_only_the_jobs_it_ran_again():
    first_longest = _carried_over(11, "Run integration tests", ran_until=60)
    re_run = _job(
        12,
        "Run unit tests",
        created=300,
        started=301,
        completed=311,
        run_attempt=2,
    )
    gate = _job(
        13, "CI passed", created=311, started=312, completed=313, run_attempt=2
    )

    record = critical_path_record(
        _graph(PULL_REQUEST, [re_run, first_longest, gate]),
        _attempt(event="pull_request", attempt=2, run_started=300),
    )

    assert isinstance(record, PullRequestCriticalPath)
    assert record.wall_to_ci_passed_seconds == Reported(value=13 * 60)
    assert record.path == Reported(
        value=CriticalPath(
            jobs=("Run unit tests", "CI passed"),
            execution_seconds=11 * 60,
            runner_queue_seconds=2 * 60,
            lock_wait_seconds=0,
        )
    )


def test_another_workflows_path_ends_at_the_job_that_completes_last():
    graph = _graph(
        """\
on: workflow_dispatch
jobs:
  build: {runs-on: ubuntu-latest}
  measure: {runs-on: ubuntu-latest, needs: build}
  report: {runs-on: ubuntu-latest, needs: build}
""",
        [
            _job(1, "build", started=0, completed=10),
            _job(2, "measure", created=10, started=10, completed=50),
            _job(3, "report", created=10, started=10, completed=12),
        ],
    )

    record = critical_path_record(graph, _attempt(event="workflow_dispatch"))

    assert record == WorkflowCriticalPath(
        path=Reported(
            value=CriticalPath(
                jobs=("build", "measure"),
                execution_seconds=50 * 60,
                runner_queue_seconds=0,
                lock_wait_seconds=0,
            )
        )
    )


def test_a_gate_that_never_ran_has_neither_a_path_nor_a_wall():
    did_not_run = NotReported(reason=NotReportedReason.TARGET_DID_NOT_RUN)

    record = critical_path_record(
        _graph(
            PULL_REQUEST,
            [
                _job(1, "Run unit tests", started=1, completed=11),
                _job(2, "Run integration tests", started=2, completed=32),
                _skipped(3, "CI passed", 32),
            ],
        ),
        _attempt(event="pull_request"),
    )

    assert record == PullRequestCriticalPath(
        path=did_not_run, wall_to_ci_passed_seconds=did_not_run
    )


@pytest.mark.parametrize(
    ("integration", "gate"),
    [
        ("cancelled", "failure"),
        ("success", "failure"),
        ("timed_out", "success"),
    ],
    ids=["a path job cancelled", "the gate failed", "a path job timed out"],
)
def test_a_path_through_a_job_that_did_not_succeed_is_not_reported(
    integration, gate
):
    record = critical_path_record(
        _graph(
            PULL_REQUEST,
            [
                _job(1, "Run unit tests", started=1, completed=11),
                _job(
                    2,
                    "Run integration tests",
                    started=2,
                    completed=32,
                    conclusion=integration,
                ),
                _job(
                    3,
                    "CI passed",
                    created=32,
                    started=33,
                    completed=34,
                    conclusion=gate,
                ),
            ],
        ),
        _attempt(event="pull_request"),
    )

    assert isinstance(record, PullRequestCriticalPath)
    assert record.path == NotReported(
        reason=NotReportedReason.PATH_JOB_DID_NOT_SUCCEED
    )
    assert record.wall_to_ci_passed_seconds == Reported(value=34 * 60)


def test_another_workflow_in_which_no_job_ran_has_no_path():
    record = critical_path_record(
        _graph(
            "on: workflow_dispatch\njobs:\n  build: {runs-on: ubuntu-latest}\n",
            [_skipped(1, "build", 0)],
        ),
        _attempt(event="workflow_dispatch"),
    )

    assert record == WorkflowCriticalPath(
        path=NotReported(reason=NotReportedReason.NO_JOB_RAN)
    )


def _probed_workflow(probe_command: str = "mise run host:runner-speed") -> str:
    def job(key: str) -> str:
        return f"""\
  {key}:
    runs-on: ubuntu-latest
    steps:
      - name: Probe the runner's speed
        run: {probe_command}
      - run: mise run {key}
"""

    return (
        "on: push\njobs:\n"
        + job("a")
        + job("b")
        + "  gate: {runs-on: ubuntu-latest, needs: [a, b]}\n"
    )


def _probed_job(
    job_id: int,
    name: str,
    *,
    completed: float,
    probe_minutes: float,
    probe_conclusion: str = "success",
) -> ApiJob:
    return ApiJob.from_api(
        api_job(
            job_id,
            name,
            created_at=_stamp(0),
            started_at=_stamp(0),
            completed_at=_stamp(completed),
            steps=[
                api_step(
                    1,
                    "Probe the runner's speed",
                    _stamp(0),
                    _stamp(probe_minutes),
                    conclusion=probe_conclusion,
                ),
                api_step(
                    2,
                    f"Run mise run {name}",
                    _stamp(probe_minutes),
                    _stamp(completed),
                ),
            ],
        )
    )


def _gate() -> ApiJob:
    return _job(3, "gate", created=40, started=40, completed=41)


class TestTheProbeStep:
    def test_a_path_jobs_probe_step_is_out_of_the_path(self):
        jobs = [
            _probed_job(1, "a", completed=30, probe_minutes=0.2),
            _probed_job(2, "b", completed=10, probe_minutes=0.2),
            _gate(),
        ]

        probed = _path_to("gate", _probed_workflow(), jobs)
        unprobed = _path_to(
            "gate", _probed_workflow("mise run host:renamed"), jobs
        )

        assert probed.jobs == unprobed.jobs == ("a", "gate")
        assert probed.execution_seconds == unprobed.execution_seconds - 12

    def test_a_skipped_probe_step_leaves_the_path_unchanged(self):
        jobs = [
            _probed_job(
                1,
                "a",
                completed=30,
                probe_minutes=0.2,
                probe_conclusion="skipped",
            ),
            _probed_job(2, "b", completed=10, probe_minutes=0.2),
            _gate(),
        ]

        assert (
            _path_to("gate", _probed_workflow(), jobs).execution_seconds
            == (30 + 1) * 60
        )

    def test_the_chain_is_chosen_by_its_probe_free_time(self):
        jobs = [
            _probed_job(1, "a", completed=30, probe_minutes=15),
            _probed_job(2, "b", completed=20, probe_minutes=0),
            _gate(),
        ]

        path = _path_to("gate", _probed_workflow(), jobs)

        assert path.jobs == ("b", "gate")
        assert path.execution_seconds == (20 + 1) * 60


class TestARunWithAMacVmJob:
    NOT_REPORTED = NotReported(reason=NotReportedReason.RUNS_IN_A_MAC_VM)
    WORKFLOW = """\
on: push
jobs:
  check: {name: Check cli, runs-on: ubuntu-latest}
  unit-mac-vm:
    name: Run unit tests (Mac VM)
    runs-on: accelerator-mac-vm-${{ github.run_id }}-unit
  ci-passed: {name: CI passed, runs-on: ubuntu-latest, needs: check}
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: [check, ci-passed]
"""

    def _record(self, event: str, mac_vm_job: ApiJob, workflow: str = WORKFLOW):
        jobs = [
            _job(1, "Check cli", started=1, completed=30),
            _job(2, "CI passed", created=30, started=31, completed=32),
            _job(3, "Create prerelease", created=32, started=33, completed=40),
            mac_vm_job,
        ]
        return critical_path_record(
            _graph(workflow, jobs), _attempt(event=event)
        )

    def _mac_vm_job(self) -> ApiJob:
        return _job(
            4,
            "Run unit tests (Mac VM)",
            started=1,
            completed=60,
            labels=[MAC_VM_LABEL],
        )

    def test_a_pull_request_run_reports_no_path_and_no_total_time(self):
        assert self._record(
            "pull_request", self._mac_vm_job()
        ) == PullRequestCriticalPath(
            path=self.NOT_REPORTED, wall_to_ci_passed_seconds=self.NOT_REPORTED
        )

    def test_a_main_run_reports_no_path_and_no_total_time(self):
        assert self._record("push", self._mac_vm_job()) == MainCriticalPath(
            path=self.NOT_REPORTED,
            wall_to_gate_seconds=self.NOT_REPORTED,
            wall_to_prerelease_seconds=self.NOT_REPORTED,
        )

    def test_another_workflows_run_reports_no_path(self):
        assert self._record(
            "workflow_dispatch", self._mac_vm_job()
        ) == WorkflowCriticalPath(path=self.NOT_REPORTED)

    def test_a_skipped_one_leaves_the_path_as_it_is(self):
        skipped = replace(
            _skipped(4, "Run unit tests (Mac VM)", 1), labels=(MAC_VM_LABEL,)
        )
        record = self._record("pull_request", skipped)

        assert isinstance(record, PullRequestCriticalPath)
        assert record.wall_to_ci_passed_seconds == Reported(value=32 * 60)
