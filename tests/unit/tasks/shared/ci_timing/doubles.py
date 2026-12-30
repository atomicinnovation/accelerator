import io
import json
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from tasks.shared.build_measurement.timeline import StampedLine, TaskOutcome
from tasks.shared.ci_log_contract import PINNED_CHECKSUM, ProbePart
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineInventory,
    inventory_texts,
    write_inventory_texts,
)
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import ApiRequestError
from tasks.shared.ci_timing.failures import SIGNATURES_FILE, load_signatures
from tasks.shared.ci_timing.job_log import (
    POST_STEP_OPENING,
    LoggedStep,
    StepLines,
    read_job_log,
)
from tasks.shared.ci_timing.record import (
    CargoBuild,
    CiRunRecord,
    CriticalPath,
    ExecutedTest,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    LaneRecord,
    MainCriticalPath,
    NonQualifyingKind,
    NonQualifyingReason,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    ProbePartFigure,
    PullRequestCriticalPath,
    Qualification,
    QueueSplit,
    Reading,
    Reported,
    RunCriticalPath,
    RunEvent,
    RunnerSpeed,
    RunnerSpeedReading,
    RustCache,
    StepRecord,
    TaskRecord,
)
from tasks.shared.ci_timing.run_copy import RunCopy, fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunAddress
from tasks.shared.ci_timing.runner_os import operating_system_of
from tasks.shared.ci_timing.transport import MediaType
from tasks.shared.ci_timing.workflow_commit import WorkflowCommitSource
from tasks.shared.paths import REPO_ROOT

type Answer = bytes | ApiRequestError

SIGNATURES = load_signatures(SIGNATURES_FILE)


class RecordedTransport:
    def __init__(self) -> None:
        self._answers: dict[tuple[str, MediaType], Answer] = {}
        self.requests: list[tuple[str, MediaType]] = []

    def answer(
        self,
        endpoint: str,
        content: Answer,
        accept: MediaType = MediaType.JSON,
    ) -> None:
        self._answers[endpoint, accept] = content

    def answer_from(
        self,
        endpoint: str,
        fixture: Path,
        accept: MediaType = MediaType.JSON,
    ) -> None:
        self.answer(endpoint, fixture.read_bytes(), accept)

    def get(self, endpoint: str, accept: MediaType) -> bytes:
        self.requests.append((endpoint, accept))
        try:
            answer = self._answers[endpoint, accept]
        except KeyError:
            raise AssertionError(
                f"unrecorded request: {endpoint} ({accept})"
            ) from None
        if isinstance(answer, ApiRequestError):
            raise answer
        return answer

    @property
    def endpoints(self) -> list[str]:
        return [endpoint for endpoint, _ in self.requests]


REPOSITORY = "o/r"
RUN_ID = 7
HEAD_SHA = "b" * 40
MERGE_SHA = "a" * 40
WORKFLOW_PATH = ".github/workflows/main.yml"
WORKFLOW = b"""\
name: Main
on:
  pull_request:
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
    steps:
      - run: mise run cli:check
  release:
    name: Release
    runs-on: macos-latest
    steps:
      - run: mise run release
"""
ARCHIVED_AT = (1980, 1, 1, 0, 0, 0)
GROUP_WORKFLOW = b"""\
on: push
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: check-cli
    concurrency:
      group: accelerator-release
"""
FIXTURE_COPIES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/copies"
RUNNER_REPORTS = (
    REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/runner-reports"
)


def attempt_document(
    *,
    attempt: int = 1,
    event: str = "pull_request",
    status: str = "completed",
    run_id: int = RUN_ID,
    head_sha: str = HEAD_SHA,
    created_at: str = "2026-12-16T17:14:50Z",
    run_started_at: str = "2026-12-16T17:14:50Z",
    path: str = WORKFLOW_PATH,
    conclusion: str | None = "success",
) -> bytes:
    return json.dumps(
        {
            "id": run_id,
            "run_attempt": attempt,
            "event": event,
            "status": status,
            "head_sha": head_sha,
            "head_branch": "main" if event == "push" else "feature",
            "workflow_id": 11,
            "path": path,
            "conclusion": conclusion if status == "completed" else None,
            "created_at": created_at,
            "run_started_at": run_started_at,
        }
    ).encode()


def api_job(
    job_id: int,
    name: str,
    *,
    run_attempt: int = 1,
    runner_name: str | None = "GitHub Actions 1",
    conclusion: str | None = "success",
    created_at: str = "2026-12-16T17:14:59Z",
    started_at: str | None = None,
    completed_at: str | None = None,
    labels: Sequence[str] = ("ubuntu-latest",),
    steps: Sequence[dict] = (),
) -> dict:
    started_at = created_at if started_at is None else started_at
    return {
        "id": job_id,
        "name": name,
        "run_attempt": run_attempt,
        "status": "completed",
        "conclusion": conclusion,
        "runner_name": runner_name,
        "created_at": created_at,
        "started_at": started_at,
        "completed_at": started_at if completed_at is None else completed_at,
        "labels": list(labels),
        "steps": list(steps),
    }


def awaiting_approval_job(
    job_id: int, name: str, *, started_at: str = "2026-12-16T17:20:00Z"
) -> dict:
    return api_job(job_id, name, started_at=started_at) | {
        "status": "waiting",
        "conclusion": None,
        "runner_name": None,
        "completed_at": None,
    }


def unfinished_job(job_id: int, name: str, status: str) -> dict:
    return api_job(job_id, name) | {
        "status": status,
        "conclusion": None,
        "completed_at": None,
    }


def carried_over_job(
    job_id: int, name: str, *, origin: dict, run_attempt: int = 2
) -> dict:
    return api_job(
        job_id,
        name,
        run_attempt=run_attempt,
        runner_name=origin["runner_name"],
        created_at="2026-12-16T17:44:39Z",
        started_at=origin["started_at"],
    )


def jobs_page(jobs: Sequence[dict]) -> bytes:
    return json.dumps({"total_count": len(jobs), "jobs": list(jobs)}).encode()


def checkout_log(sha: str = MERGE_SHA) -> str:
    return (
        "﻿2026-12-16T19:13:34.5410805Z "
        "[command]/usr/bin/git log -1 --format=%H\n"
        f"2026-12-16T19:13:34.5436551Z {sha}\n"
    )


def probe_log(all_core_seconds: float = 1.0) -> str:
    """A job log's runner speed line, carrying the pinned checksum."""
    figure = f"{all_core_seconds:.4f} s"
    return (
        f"2026-12-16T19:13:35.0000000Z runner speed: all-core {figure} "
        f"(lowest {figure}, highest {figure}); checksum {PINNED_CHECKSUM}\n"
    )


def logs_archive(entries: Mapping[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in entries.items():
            archive.writestr(zipfile.ZipInfo(name, ARCHIVED_AT), text)
    return buffer.getvalue()


def attempt_endpoint(
    attempt: int = 1, repository: str = REPOSITORY, run_id: int = RUN_ID
) -> str:
    return f"repos/{repository}/actions/runs/{run_id}/attempts/{attempt}"


def jobs_endpoint(
    page: int,
    attempt: int = 1,
    repository: str = REPOSITORY,
    run_id: int = RUN_ID,
) -> str:
    return (
        f"{attempt_endpoint(attempt, repository, run_id)}/jobs"
        f"?per_page=100&page={page}"
    )


def logs_endpoint(
    attempt: int = 1, repository: str = REPOSITORY, run_id: int = RUN_ID
) -> str:
    return f"{attempt_endpoint(attempt, repository, run_id)}/logs"


def job_logs_endpoint(job_id: int, repository: str = REPOSITORY) -> str:
    return f"repos/{repository}/actions/jobs/{job_id}/logs"


def all_jobs_endpoint(
    page: int, repository: str = REPOSITORY, run_id: int = RUN_ID
) -> str:
    return (
        f"repos/{repository}/actions/runs/{run_id}/jobs"
        f"?filter=all&per_page=100&page={page}"
    )


def workflow_endpoint(
    sha: str, repository: str = REPOSITORY, path: str = WORKFLOW_PATH
) -> str:
    return f"repos/{repository}/contents/{path}?ref={sha}"


@dataclass
class FixtureRun:
    repository: str = REPOSITORY
    run_id: int = RUN_ID
    attempt: int = 1
    event: str = "pull_request"
    status: str = "completed"
    conclusion: str | None = "success"
    pages: Sequence[Sequence[dict]] = ((api_job(1, "Check cli"),),)
    all_pages: Sequence[Sequence[dict]] = ()
    archives: Mapping[int, Mapping[str, str]] = field(
        default_factory=lambda: {1: {"0_Check cli.txt": checkout_log()}}
    )
    workflows: Mapping[str, bytes | ApiRequestError] = field(
        default_factory=lambda: {MERGE_SHA: WORKFLOW}
    )
    job_logs: Mapping[int, str] = field(default_factory=dict)
    head_sha: str = HEAD_SHA
    created_at: str = "2026-12-16T17:14:50Z"
    run_started_at: str = "2026-12-16T17:14:50Z"
    workflow_path: str = WORKFLOW_PATH
    holder_lookups: Mapping[str, bytes] = field(default_factory=dict)

    def answer(self, transport: RecordedTransport) -> None:
        transport.answer(
            f"repos/{self.repository}/actions/runs/{self.run_id}",
            json.dumps({"run_attempt": self.attempt}).encode(),
        )
        transport.answer(
            attempt_endpoint(self.attempt, self.repository, self.run_id),
            attempt_document(
                attempt=self.attempt,
                event=self.event,
                status=self.status,
                run_id=self.run_id,
                head_sha=self.head_sha,
                created_at=self.created_at,
                run_started_at=self.run_started_at,
                path=self.workflow_path,
                conclusion=self.conclusion,
            ),
        )
        for page, jobs in enumerate(self.pages, start=1):
            transport.answer(
                jobs_endpoint(page, self.attempt, self.repository, self.run_id),
                jobs_page(jobs),
            )
        for page, jobs in enumerate(self.all_pages, start=1):
            transport.answer(
                all_jobs_endpoint(page, self.repository, self.run_id),
                jobs_page(jobs),
            )
        for attempt, entries in self.archives.items():
            transport.answer(
                logs_endpoint(attempt, self.repository, self.run_id),
                logs_archive(entries),
            )
        for job_id, log in self.job_logs.items():
            transport.answer(
                job_logs_endpoint(job_id, self.repository), log.encode()
            )
        for sha, content in self.workflows.items():
            transport.answer(
                workflow_endpoint(sha, self.repository, self.workflow_path),
                content,
                MediaType.RAW,
            )
        for endpoint, lookup in self.holder_lookups.items():
            transport.answer(endpoint, lookup)

    def transport(self) -> RecordedTransport:
        transport = RecordedTransport()
        self.answer(transport)
        return transport


def api_step(
    number: int,
    name: str,
    started_at: str,
    completed_at: str,
    *,
    conclusion: str = "success",
) -> dict:
    return {
        "name": name,
        "status": "completed",
        "conclusion": conclusion,
        "number": number,
        "started_at": started_at,
        "completed_at": completed_at,
    }


def saved_fixture_copy(name: str, root: Path) -> RunCopy:
    """A fixture copy saved under `root` as a fetch would save it.

    Each `logs/attempt-<m>/` directory of the fixture becomes the entries of
    that attempt's logs zip. Its `concurrency/` holder lookups are saved as
    they are, as though fetched before.
    """
    fixture = FIXTURE_COPIES / name
    attempt = json.loads((fixture / "attempt.json").read_bytes())
    address = RunAddress(
        attempt["repository"]["full_name"],
        attempt["id"],
        attempt["run_attempt"],
    )
    attempt_endpoint = f"{address.run_endpoint}/attempts/{address.attempt}"
    transport = RecordedTransport()
    transport.answer_from(attempt_endpoint, fixture / "attempt.json")
    for page in fixture.glob("jobs/page-*.json"):
        number = page.stem.removeprefix("page-")
        transport.answer_from(
            f"{attempt_endpoint}/jobs?per_page=100&page={number}", page
        )
    for logs in fixture.glob("logs/attempt-*"):
        number = logs.name.removeprefix("attempt-")
        transport.answer(
            f"{address.run_endpoint}/attempts/{number}/logs",
            logs_archive(
                {
                    entry.name: entry.read_bytes().decode()
                    for entry in logs.iterdir()
                }
            ),
        )
    for workflow in fixture.glob("workflow/*.yml"):
        transport.answer_from(
            f"repos/{address.repository}/contents/{attempt['path']}"
            f"?ref={workflow.stem}",
            workflow,
            MediaType.RAW,
        )
    source = CopySource(root, writable=True)
    directory = source.attempt_directory(address.run_id, address.attempt)
    for lookup in fixture.glob("concurrency/*/*.json"):
        saved = directory / lookup.relative_to(fixture)
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(lookup.read_bytes())
    fetch_run_copy(address, transport, directory)
    return RunCopy.open(address, source)


def runner_output(fixture: str) -> list[str]:
    """A lane's output as saved under `runner-reports/`, one line each."""
    return (RUNNER_REPORTS / fixture).read_text().splitlines()


def task_record(
    name: str,
    *,
    seconds: float | None = 10.0,
    crates: int = 0,
    step: str = "Run tests",
    outcome: TaskOutcome = TaskOutcome.SUCCEEDED,
    cargo_builds: Sequence[CargoBuild] = (),
) -> TaskRecord:
    """A task's record with only the figures a comparison reads."""
    return TaskRecord(
        name=name,
        step=step,
        finished_in_seconds=NotReported(
            reason=NotReportedReason.NO_FINISHED_IN_LINE
        )
        if seconds is None
        else Reported(value=seconds),
        outcome=outcome,
        third_party_crates=crates,
        cargo_builds=tuple(cargo_builds),
    )


def lane_record(leaf: str, count: int | NotReportedReason) -> LaneRecord:
    counted: Reading[int] = (
        NotReported(reason=count)
        if isinstance(count, NotReportedReason)
        else Reported(value=count)
    )
    return LaneRecord(
        leaf=leaf,
        identities=Reported(value=(ExecutedTest(pass_label=None, name=leaf),)),
        count=counted,
        runner_reported_run=counted,
    )


NO_CACHE_STEP = NotReported(reason=NotReportedReason.NO_CACHE_STEP)
NO_RUNNER_SPEED_LINE = NotReported(
    reason=NotReportedReason.NO_RUNNER_SPEED_LINE
)


def runner_speed(
    all_core_seconds: float = 1.0, *, single_core_seconds: float | None = None
) -> Reported[RunnerSpeed]:
    figures = {ProbePart.ALL_CORE: all_core_seconds}
    if single_core_seconds is not None:
        figures[ProbePart.SINGLE_CORE] = single_core_seconds
    return Reported(
        value=RunnerSpeed(
            parts=tuple(
                ProbePartFigure(
                    part=part,
                    figure_seconds=seconds,
                    lowest_seconds=seconds,
                    highest_seconds=seconds,
                )
                for part, seconds in figures.items()
            )
        )
    )


def job_record(
    name: str,
    *,
    seconds: float = 60.0,
    os: OperatingSystem = OperatingSystem.MACOS,
    cpus: int | None = 3,
    conclusion: JobConclusion = JobConclusion.SUCCESS,
    tasks: Sequence[TaskRecord] = (),
    lanes: Sequence[LaneRecord] = (),
    job_id: int = 1,
    steps: Sequence[StepRecord] = (),
    queue_split: QueueSplit | None = None,
    rust_cache: Reading[RustCache] = NO_CACHE_STEP,
    speed: RunnerSpeedReading | None = None,
    labels: Sequence[str] = (),
    failure: Reading[FailureAttribution] | None = None,
    unread_log: NotReportedReason | None = None,
) -> JobRecord:
    """A job's record with only the figures a comparison or check reads.

    A job concluded `skipped` did not run, so it reports no time, CPUs or
    speed, and a job whose log was not read, `unread_log` saying why,
    reports no tasks, lanes or speed. Otherwise its speed is `speed`, or an
    all-core figure of 1 s.
    """
    did_not_run = NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN)
    ran = conclusion is not JobConclusion.SKIPPED
    unread: NotReported | None = None
    if unread_log is not None:
        unread = NotReported(reason=unread_log)
    elif not ran:
        unread = did_not_run
    return JobRecord(
        job_id=job_id,
        name=name,
        os=Reported(value=os),
        runner_labels=tuple(labels),
        cpu_count=(
            NotReported(reason=NotReportedReason.NO_CPU_COUNT_LINE)
            if cpus is None
            else Reported(value=cpus)
        )
        if ran
        else did_not_run,
        runner_speed=unread or speed or runner_speed(),
        queue_seconds=Reported(value=5.0) if ran else did_not_run,
        queue_split=None
        if queue_split is None
        else Reported(value=queue_split),
        execution_seconds=Reported(value=seconds) if ran else did_not_run,
        conclusion=Reported(value=conclusion),
        steps=tuple(steps),
        tasks=Reported(value=tuple(tasks)) if unread is None else unread,
        lanes=Reported(value=tuple(lanes)) if unread is None else unread,
        rust_cache=rust_cache,
        failure=failure,
    )


MAC_VM_LABEL = "accelerator-mac-vm-51554964779-unit"


def mac_vm_job_record(name: str, **detail) -> JobRecord:
    """A job's record as `job_record` gives it, but run in a Mac VM."""
    return job_record(name, labels=[MAC_VM_LABEL], **detail).model_copy(
        update={"os": operating_system_of([MAC_VM_LABEL])}
    )


def pull_request_path(
    seconds: float | None = 100.0, jobs: Sequence[str] = ()
) -> PullRequestCriticalPath:
    return PullRequestCriticalPath(
        path=NotReported(reason=NotReportedReason.TARGET_DID_NOT_RUN)
        if seconds is None
        else Reported(
            value=CriticalPath(
                jobs=tuple(jobs),
                execution_seconds=seconds,
                runner_queue_seconds=0.0,
                lock_wait_seconds=0.0,
            )
        ),
        wall_to_ci_passed_seconds=NotReported(
            reason=NotReportedReason.TARGET_DID_NOT_RUN
        ),
    )


def main_path(seconds: float = 100.0) -> MainCriticalPath:
    return MainCriticalPath(
        path=Reported(
            value=CriticalPath(
                jobs=(),
                execution_seconds=seconds,
                runner_queue_seconds=0.0,
                lock_wait_seconds=0.0,
            )
        ),
        wall_to_gate_seconds=NotReported(
            reason=NotReportedReason.TARGET_DID_NOT_RUN
        ),
        wall_to_prerelease_seconds=NotReported(
            reason=NotReportedReason.TARGET_DID_NOT_RUN
        ),
    )


def run_record(
    run_id: int,
    *jobs: JobRecord,
    attempt: int = 1,
    critical_path: RunCriticalPath | None = None,
    qualifying: bool = True,
    workflow_path: str = WORKFLOW_PATH,
    event: RunEvent = RunEvent.PULL_REQUEST,
    head_sha: str = HEAD_SHA,
    reasons: Sequence[NonQualifyingReason] = (
        NonQualifyingReason(kind=NonQualifyingKind.RED_RESULT, job=None),
    ),
) -> CiRunRecord:
    """A run's record holding `jobs`, built for a comparison to read.

    A run that does not qualify gives `reasons` as why.
    """
    at = datetime(2026, 12, 16, 17, 14, 50, tzinfo=UTC)
    return CiRunRecord(
        repository=REPOSITORY,
        run_id=run_id,
        attempt=attempt,
        workflow_path=workflow_path,
        workflow_commit=MERGE_SHA,
        workflow_commit_source=WorkflowCommitSource.MERGE_COMMIT,
        head_sha=head_sha,
        event=event,
        created_at=at,
        attempt_started_at=at,
        conclusion=Reported(value=JobConclusion.SUCCESS),
        critical_path=pull_request_path()
        if critical_path is None
        else critical_path,
        qualification=Qualification(qualifying=True, reasons=())
        if qualifying
        else Qualification(qualifying=False, reasons=tuple(reasons)),
        signatures=SIGNATURES.source,
        jobs=tuple(jobs),
    )


STEP_ATTRIBUTION = (
    REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/step-attribution"
)
CREATE_TOKEN = (
    "actions/create-github-app-token@bcd2ba49218906704ab6c1aa796996da409d3eb1"
)
PRERELEASE_OPENINGS = {
    "Get releaser token": CREATE_TOKEN,
    "Checkout code": (
        "actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"
    ),
    "Install dependencies": (
        "jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d"
    ),
    "Cache cargo build": (
        "Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4"
    ),
    "Download assembled runtime": (
        "actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093"
    ),
    "Prepare prerelease": "mise run prerelease:prepare",
    "Sign prerelease": "mise run prerelease:sign",
    "Attest binary provenance": (
        "actions/attest-build-provenance@"
        "0f67c3f4856b2e3261c31976d6725780e5e4c373"
    ),
    "Refresh releaser token for the push": CREATE_TOKEN,
    "Finalise prerelease": "mise run prerelease:finalise",
}


def step_attribution_job(
    fixture: str, directory: Path = STEP_ATTRIBUTION
) -> dict:
    """A job log fixture's job, as its jobs API entry has it."""
    return json.loads((directory / f"{fixture}.job.json").read_text())


def step_attribution_log(
    fixture: str, job: dict, directory: Path = STEP_ATTRIBUTION
) -> tuple[StampedLine, ...]:
    return read_job_log(
        (directory / f"{fixture}.log").read_text(encoding="utf-8"),
        datetime.fromisoformat(job["started_at"]),
    )


def logged_steps(job: dict, openings: Mapping[str, str]) -> list[LoggedStep]:
    """`job`'s steps, each opened by its `openings` command if it has one."""
    started = datetime.fromisoformat(job["started_at"])

    def offset(stamp: str) -> int:
        return int((datetime.fromisoformat(stamp) - started).total_seconds())

    def opening(name: str) -> str | None:
        if name.startswith("Post "):
            return POST_STEP_OPENING
        if name in openings:
            return f"##[group]Run {openings[name]}"
        return None

    return [
        LoggedStep(
            name=step["name"],
            ran=step["conclusion"] != "skipped",
            started_at=offset(step["started_at"]),
            completed_at=offset(step["completed_at"]),
            opened_by=opening(step["name"]),
            failed=step["conclusion"] == "failure",
        )
        for step in job["steps"]
    ]


def write_inventory(inventory: BaselineInventory, path: Path) -> None:
    write_inventory_texts(inventory_texts(inventory, name=path.name), path)


ENTRYPOINT = "test:integration:entrypoint"
RELEASE_GUARD = "test:integration:release-guard"
ENTRYPOINT_TEST = (
    "tests/integration/entrypoint/test_accelerator_entrypoint.py"
    "::test_concurrent_cold_cache_slow_downloader_all_succeed"
)
RUN_PAST_A_FAILURE_STEP = "Run integration tests"


def _mise_prefix(task: str) -> str:
    return f"\x1b[38;5;13m[{task}]\x1b[0m"


def lines_run_past_a_failure() -> tuple[StepLines, ...]:
    """A task step as `mise run --continue-on-error` logs it.

    The entrypoint lane fails while release-guard runs on to its end; mise
    then names the failed task again under its count of failed tasks.
    """
    entrypoint = _mise_prefix(ENTRYPOINT)
    release_guard = _mise_prefix(RELEASE_GUARD)
    texts = (
        f"{entrypoint} $ invoke test.integration.entrypoint",
        f"{release_guard} $ invoke test.integration.release_guard",
        f"{entrypoint} {ENTRYPOINT_TEST} FAILED [100%]",
        f"{entrypoint} FAILED {ENTRYPOINT_TEST} - timed out",
        f"{entrypoint} exited with status 1",
        f"{entrypoint} \x1b[31mERROR\x1b[0m task failed",
        f"{release_guard} 16 passed in 731.20s",
        f"{release_guard} Finished in 733.02s",
        "\x1b[31mERROR\x1b[0m 1 task(s) failed:",
        f"{entrypoint} exited with status 1",
        f"{entrypoint} \x1b[31mERROR\x1b[0m task failed",
    )
    return (
        StepLines(
            LoggedStep(
                name=RUN_PAST_A_FAILURE_STEP,
                ran=True,
                started_at=0,
                completed_at=800,
                opened_by=f"##[group]Run {RUN_PAST_A_FAILURE_STEP}",
                failed=True,
            ),
            tuple(
                StampedLine(at=float(at), text=text)
                for at, text in enumerate(texts)
            ),
        ),
    )
