"""Synthetic saved copies of CI runs, written as a fetch would write them.

A `SavedRun` is answered through a `RecordedTransport` and saved by
`fetch_run_copy`, so the copy is read back by the real offline read path.
Each step's log holds only the lines mise prefixes with a task's name:
leaves and the tasks they depend on, never a `depends`-only aggregate.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from tasks.shared.baseline_inventory.choices import ApiRead
from tasks.shared.baseline_inventory.saved_evidence import (
    MAIN_RUNS,
    READ_LOG,
    DateRange,
    ListingRequest,
    ListingScope,
    SavedEvidence,
    SavedListing,
    contending_jobs_path,
    listing_path,
    pull_request_commits_path,
    pull_request_path,
    read_listing,
)
from tasks.shared.ci_timing.baseline_inventory import AttemptId
from tasks.shared.ci_timing.concurrency_wait import HolderWindow, WaitingJob
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.log_archive import sanitised_job_name
from tasks.shared.ci_timing.read_path import record_for
from tasks.shared.ci_timing.record import CiRunRecord
from tasks.shared.ci_timing.run_copy import fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunAddress, RunReference
from tests.unit.tasks.shared.ci_timing.doubles import (
    HEAD_SHA,
    REPOSITORY,
    SIGNATURES,
    WORKFLOW_PATH,
    FixtureRun,
    RecordedTransport,
    api_job,
    api_step,
    jobs_page,
)

_WORKFLOW_ID = 11
_STEP_SECONDS = 10
_TASK_PREFIX_COLOUR = "\x1b[38;5;12m"
_RESET = "\x1b[0m"


@dataclass(frozen=True)
class SavedTask:
    name: str
    output: Sequence[str] = ()
    finished: bool = True
    seconds: str = "1.00"


@dataclass(frozen=True)
class SavedStep:
    name: str
    command: str | None = None
    tasks: Sequence[SavedTask] = ()
    ran: bool = True
    log: Sequence[str] = ()


@dataclass(frozen=True)
class SavedHolder:
    run_id: int
    job_id: int
    name: str
    started_at: str
    completed_at: str


@dataclass(frozen=True)
class SavedJob:
    job_id: int
    name: str
    labels: Sequence[str] = ("ubuntu-latest",)
    cpus: int | None = None
    steps: Sequence[SavedStep] = ()
    conclusion: str | None = None
    ran: bool = True
    awaiting_approval: bool = False
    created_at: str | None = None
    started_at: str | None = None
    holders: Sequence[SavedHolder] = ()
    step_seconds: int = _STEP_SECONDS


@dataclass(frozen=True)
class SavedRun:
    run_id: int
    workflow: str
    jobs: Sequence[SavedJob]
    event: str = "push"
    head_sha: str = HEAD_SHA
    merge_sha: str | None = None
    created_at: str = "2026-12-16T17:14:50Z"
    run_started_at: str | None = None
    attempt: int = 1
    workflow_path: str = WORKFLOW_PATH
    repository: str = REPOSITORY

    @property
    def address(self) -> RunAddress:
        return RunAddress(self.repository, self.run_id, self.attempt)

    @property
    def workflow_commit(self) -> str:
        if self.event == "pull_request" and self.merge_sha is not None:
            return self.merge_sha
        return self.head_sha

    @property
    def branch(self) -> str:
        return "main" if self.event == "push" else "feature"

    @property
    def awaiting_approval(self) -> bool:
        return any(job.awaiting_approval for job in self.jobs)

    @property
    def conclusion(self) -> str:
        if any(job.conclusion == "failure" for job in self.jobs):
            return "failure"
        return "success"


def _instant(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp)


def _api_stamp(at: datetime) -> str:
    return f"{at:%Y-%m-%dT%H:%M:%S}Z"


def _log_stamp(at: datetime) -> str:
    return f"{at:%Y-%m-%dT%H:%M:%S}.0000000Z"


def _created_at(run: SavedRun, job: SavedJob) -> datetime:
    return _instant(job.created_at or run.created_at)


def _started_at(run: SavedRun, job: SavedJob) -> datetime:
    return _instant(job.started_at) if job.started_at else _created_at(run, job)


def _step_start(job: SavedJob, started_at: datetime, position: int) -> datetime:
    return started_at + timedelta(seconds=position * job.step_seconds)


def _task_lines(task: SavedTask) -> list[str]:
    prefix = f"{_TASK_PREFIX_COLOUR}[{task.name}]{_RESET}"
    return [
        f"{prefix} $ invoke {task.name}",
        *(f"{prefix} {line}" for line in task.output),
        *([f"{prefix} Finished in {task.seconds}s"] if task.finished else []),
    ]


def _step_lines(step: SavedStep) -> list[str]:
    opening = (
        []
        if step.command is None
        else [f"##[group]Run {step.command.strip().splitlines()[0]}"]
    )
    return [
        *opening,
        *step.log,
        *(line for task in step.tasks for line in _task_lines(task)),
    ]


def _job_log(run: SavedRun, job: SavedJob, *, first: bool) -> str:
    started_at = _started_at(run, job)
    stamp = _log_stamp(started_at)
    lines: list[str] = []
    if first and run.event == "pull_request" and run.merge_sha is not None:
        lines += [
            f"{stamp} [command]/usr/bin/git log -1 --format=%H",
            f"{stamp} {run.merge_sha}",
        ]
    if job.cpus is not None:
        lines.append(f"{stamp} logical CPUs (psutil): {job.cpus}")
    for position, step in enumerate(job.steps):
        if step.ran:
            at = _log_stamp(_step_start(job, started_at, position))
            lines += [f"{at} {line}" for line in _step_lines(step)]
    return "".join(f"{line}\n" for line in lines)


def _api_steps(started_at: datetime, job: SavedJob) -> list[dict]:
    return [
        api_step(
            position + 1,
            step.name,
            _api_stamp(_step_start(job, started_at, position)),
            _api_stamp(
                _step_start(job, started_at, position)
                + timedelta(seconds=job.step_seconds - 1)
            ),
            conclusion="success" if step.ran else "skipped",
        )
        for position, step in enumerate(job.steps)
    ]


def _api_job(run: SavedRun, job: SavedJob) -> dict:
    created_at = _created_at(run, job)
    if job.awaiting_approval:
        return api_job(
            job.job_id,
            job.name,
            run_attempt=run.attempt,
            runner_name=None,
            conclusion=None,
            created_at=_api_stamp(created_at),
            labels=job.labels,
        ) | {"status": "waiting", "completed_at": None}
    if not job.ran:
        return api_job(
            job.job_id,
            job.name,
            run_attempt=run.attempt,
            runner_name=None,
            conclusion=job.conclusion or "skipped",
            created_at=_api_stamp(created_at),
            labels=job.labels,
        )
    started_at = _started_at(run, job)
    return api_job(
        job.job_id,
        job.name,
        run_attempt=run.attempt,
        runner_name=f"GitHub Actions {job.job_id}",
        conclusion=job.conclusion or "success",
        created_at=_api_stamp(created_at),
        started_at=_api_stamp(started_at),
        completed_at=_api_stamp(_step_start(job, started_at, len(job.steps))),
        labels=job.labels,
        steps=_api_steps(started_at, job),
    )


def _holder_lookups(run: SavedRun, job: SavedJob) -> dict[str, bytes]:
    window = HolderWindow(
        repository=run.repository,
        workflow_id=_WORKFLOW_ID,
        event=run.event,
        branch=run.branch,
        job=WaitingJob(
            job.job_id, _created_at(run, job), _started_at(run, job)
        ),
    )
    holder_runs = sorted({holder.run_id for holder in job.holders})
    lookups = {
        window.runs_page(1).endpoint: json.dumps(
            {
                "total_count": len(holder_runs),
                "workflow_runs": [
                    {
                        "id": run_id,
                        "updated_at": max(
                            holder.completed_at
                            for holder in job.holders
                            if holder.run_id == run_id
                        ),
                    }
                    for run_id in holder_runs
                ],
            }
        ).encode()
    }
    for run_id in holder_runs:
        lookups[window.jobs_page(run_id, 1).endpoint] = jobs_page(
            [
                api_job(
                    holder.job_id,
                    holder.name,
                    created_at=holder.started_at,
                    completed_at=holder.completed_at,
                )
                for holder in job.holders
                if holder.run_id == run_id
            ]
        )
    return lookups


def _fixture_run(run: SavedRun) -> FixtureRun:
    ran = [job for job in run.jobs if job.ran]
    logs = [
        (job, _job_log(run, job, first=ordinal == 0))
        for ordinal, job in enumerate(ran)
    ]
    return FixtureRun(
        repository=run.repository,
        run_id=run.run_id,
        attempt=run.attempt,
        event=run.event,
        status="waiting" if run.awaiting_approval else "completed",
        conclusion=run.conclusion,
        pages=(tuple(_api_job(run, job) for job in run.jobs),),
        archives={}
        if run.awaiting_approval
        else {
            run.attempt: {
                f"{ordinal}_{sanitised_job_name(job.name)}.txt": log
                for ordinal, (job, log) in enumerate(logs)
            }
        },
        job_logs={job.job_id: log for job, log in logs}
        if run.awaiting_approval
        else {},
        workflows={run.workflow_commit: run.workflow.encode()},
        head_sha=run.head_sha,
        created_at=run.created_at,
        run_started_at=run.run_started_at or run.created_at,
        workflow_path=run.workflow_path,
        holder_lookups={
            endpoint: lookup
            for job in ran
            for endpoint, lookup in _holder_lookups(run, job).items()
        },
    )


def saved_run(run: SavedRun, root: Path) -> RunAddress:
    address = run.address
    fetch_run_copy(
        address,
        _fixture_run(run).transport(),
        CopySource(root, writable=True).attempt_directory(
            address.run_id, address.attempt
        ),
    )
    return address


class _RefusingTransport(RecordedTransport):
    def get(self, endpoint, accept):
        raise AssertionError(f"an offline read requested {endpoint}")


def recorded(run: SavedRun, root: Path) -> CiRunRecord:
    """`run` saved under `root`, then read back offline and read-only."""
    address = saved_run(run, root)
    return record_for(
        address.repository,
        RunReference(address.run_id, address.attempt),
        _RefusingTransport(),
        CopySource(root, writable=False),
        offline=True,
        signatures=SIGNATURES,
    )


def saved_contending_jobs(
    root: Path, run: AttemptId, pages: Sequence[Sequence[dict]]
) -> Path:
    """Writes `run`'s jobs pages as `gh api --paginate --slurp` saves them."""
    path = root / contending_jobs_path(run)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            [{"total_count": len(jobs), "jobs": list(jobs)} for jobs in pages]
        )
    )
    return path


def listed_run(
    run_id: int,
    *,
    attempt: int = 1,
    path: str = WORKFLOW_PATH,
    head_branch: str | None = "main",
    head_sha: str = HEAD_SHA,
    event: str = "push",
    pull_requests: Sequence[int] = (),
    created_at: str = "2026-12-16T17:14:50Z",
    run_started_at: str | None = None,
    updated_at: str | None = None,
) -> dict:
    """One entry of a listing's `workflow_runs`, as GitHub lists it."""
    started = run_started_at or created_at
    return {
        "id": run_id,
        "name": "Main",
        "run_attempt": attempt,
        "path": path,
        "head_branch": head_branch,
        "head_sha": head_sha,
        "event": event,
        "status": "completed",
        "pull_requests": [{"number": number} for number in pull_requests],
        "created_at": created_at,
        "run_started_at": started,
        "updated_at": updated_at or started,
    }


def saved_listing(
    root: Path,
    name: str,
    runs: Sequence[dict],
    *,
    page_size: int = 100,
    total_count: int | None = None,
) -> Path:
    """Writes `runs` as `gh api --paginate --slurp` saves a listing."""
    pages = [
        runs[start : start + page_size]
        for start in range(0, max(len(runs), 1), page_size)
    ]
    path = root / listing_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            [
                {
                    "total_count": len(runs)
                    if total_count is None
                    else total_count,
                    "workflow_runs": list(page),
                }
                for page in pages
            ]
        )
    )
    return path


@dataclass(frozen=True)
class SavedCommit:
    sha: str
    message: str


@dataclass(frozen=True)
class SavedPullRequest:
    number: int
    head_branch: str
    commits: Sequence[Sequence[SavedCommit]]
    title: str = "Report the lanes"
    body: str | None = "Reports each lane."
    merged_at: str | None = None
    merge_commit: str | None = None


def saved_pull_request(root: Path, pull_request: SavedPullRequest) -> Path:
    """Writes a pull request and its commit pages as the operator saves them."""
    pull = root / pull_request_path(pull_request.number)
    pull.parent.mkdir(parents=True, exist_ok=True)
    pull.write_text(
        json.dumps(
            {
                "number": pull_request.number,
                "title": pull_request.title,
                "body": pull_request.body,
                "head": {"ref": pull_request.head_branch, "sha": "f" * 40},
                "merged_at": pull_request.merged_at,
                "merge_commit_sha": pull_request.merge_commit,
            }
        )
    )
    (root / pull_request_commits_path(pull_request.number)).write_text(
        json.dumps(
            [
                [
                    {"sha": commit.sha, "commit": {"message": commit.message}}
                    for commit in page
                ]
                for page in pull_request.commits
            ]
        )
    )
    return pull.parent


def saved_read_log(root: Path, reads: Sequence[dict]) -> Path:
    """Writes the read log, one `ApiRead` per line, as the script appends it."""
    path = root / READ_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{json.dumps(read)}\n" for read in reads))
    return path


def saved_evidence(**fields) -> SavedEvidence:
    return SavedEvidence(
        **(
            {
                "contending_jobs": {},
                "listings": {},
                "pull_requests": {},
                "read_log": (),
                "copies": {},
                "files": (),
            }
            | fields
        )
    )


def loaded_listing(
    root: Path,
    name: str,
    runs: Sequence[dict],
    *,
    scope: ListingScope = MAIN_RUNS,
    created: tuple[str, str] = ("2026-11-01", "2026-12-31"),
    read_end: str = "2026-12-22T00:00:00Z",
) -> SavedListing:
    """A listing saved under `root` and loaded with its one read."""
    path = saved_listing(root, name, runs)
    pages = read_listing(path)
    request = ListingRequest(
        name,
        "atomic/accelerator",
        scope,
        DateRange(*(datetime.fromisoformat(day).date() for day in created)),
    )
    return SavedListing(
        name=name,
        path=path,
        runs=pages.runs,
        total_counts=pages.total_counts,
        read=ApiRead.model_validate_json(
            json.dumps(
                {
                    "span": {"started_at": read_end, "ended_at": read_end},
                    "request": request.render(),
                    "outcome": "succeeded",
                    "requests_made": len(pages.total_counts),
                    "counted_by": "pages",
                    "fetched": None,
                    "detail": None,
                }
            )
        ),
    )
