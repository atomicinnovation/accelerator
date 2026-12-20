import io
import json
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import ApiRequestError
from tasks.shared.ci_timing.run_copy import RunCopy, fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunAddress
from tasks.shared.ci_timing.transport import MediaType
from tasks.shared.paths import REPO_ROOT

type Answer = bytes | ApiRequestError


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
) -> bytes:
    return json.dumps(
        {
            "id": RUN_ID,
            "run_attempt": attempt,
            "event": event,
            "status": status,
            "head_sha": HEAD_SHA,
            "head_branch": "main" if event == "push" else "feature",
            "workflow_id": 11,
            "path": WORKFLOW_PATH,
            "conclusion": "success" if status == "completed" else None,
            "created_at": "2026-12-16T17:14:50Z",
            "run_started_at": "2026-12-16T17:14:50Z",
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


def logs_archive(entries: Mapping[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in entries.items():
            archive.writestr(zipfile.ZipInfo(name, ARCHIVED_AT), text)
    return buffer.getvalue()


def attempt_endpoint(attempt: int = 1, repository: str = REPOSITORY) -> str:
    return f"repos/{repository}/actions/runs/{RUN_ID}/attempts/{attempt}"


def jobs_endpoint(
    page: int, attempt: int = 1, repository: str = REPOSITORY
) -> str:
    return (
        f"{attempt_endpoint(attempt, repository)}/jobs?per_page=100&page={page}"
    )


def logs_endpoint(attempt: int = 1, repository: str = REPOSITORY) -> str:
    return f"{attempt_endpoint(attempt, repository)}/logs"


def all_jobs_endpoint(page: int, repository: str = REPOSITORY) -> str:
    return (
        f"repos/{repository}/actions/runs/{RUN_ID}/jobs"
        f"?filter=all&per_page=100&page={page}"
    )


def workflow_endpoint(sha: str, repository: str = REPOSITORY) -> str:
    return f"repos/{repository}/contents/{WORKFLOW_PATH}?ref={sha}"


@dataclass
class FixtureRun:
    repository: str = REPOSITORY
    attempt: int = 1
    event: str = "pull_request"
    status: str = "completed"
    pages: Sequence[Sequence[dict]] = ((api_job(1, "Check cli"),),)
    all_pages: Sequence[Sequence[dict]] = ()
    archives: Mapping[int, Mapping[str, str]] = field(
        default_factory=lambda: {1: {"0_Check cli.txt": checkout_log()}}
    )
    workflows: Mapping[str, bytes | ApiRequestError] = field(
        default_factory=lambda: {MERGE_SHA: WORKFLOW}
    )

    def answer(self, transport: RecordedTransport) -> None:
        transport.answer(
            f"repos/{self.repository}/actions/runs/{RUN_ID}",
            json.dumps({"run_attempt": self.attempt}).encode(),
        )
        transport.answer(
            attempt_endpoint(self.attempt, self.repository),
            attempt_document(
                attempt=self.attempt, event=self.event, status=self.status
            ),
        )
        for page, jobs in enumerate(self.pages, start=1):
            transport.answer(
                jobs_endpoint(page, self.attempt, self.repository),
                jobs_page(jobs),
            )
        for page, jobs in enumerate(self.all_pages, start=1):
            transport.answer(
                all_jobs_endpoint(page, self.repository), jobs_page(jobs)
            )
        for attempt, entries in self.archives.items():
            transport.answer(
                logs_endpoint(attempt, self.repository),
                logs_archive(entries),
            )
        for sha, content in self.workflows.items():
            transport.answer(
                workflow_endpoint(sha, self.repository),
                content,
                MediaType.RAW,
            )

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
