from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import Any, Self
from urllib.parse import quote

from tasks.shared.ci_timing.api_resources import (
    COMPLETED,
    instant,
    json_object,
    unreadable,
)
from tasks.shared.ci_timing.errors import HolderWindowTruncatedError
from tasks.shared.ci_timing.record import QueueSplit
from tasks.shared.ci_timing.workflow import Workflow

HOLDER_LOOKBACK = timedelta(days=30)
FILTERED_LISTING_CAP = 1000
PER_PAGE = 100
_WINDOW_BOUND = "%Y-%m-%dT%H:%M:%SZ"

type SavedResponse = Callable[[str], bytes | None]


@dataclass(frozen=True, slots=True)
class WaitingJob:
    job_id: int
    created_at: datetime
    started_at: datetime

    @property
    def queue_seconds(self) -> float:
        return (self.started_at - self.created_at).total_seconds()

    def released_while_waiting(self, completed_at: datetime) -> bool:
        return self.created_at < completed_at <= self.started_at


@dataclass(frozen=True, slots=True)
class HolderWindow:
    repository: str
    workflow_id: int
    event: str
    branch: str
    job: WaitingJob

    @property
    def directory(self) -> str:
        return f"concurrency/job-{self.job.job_id}"

    def runs_page(self, page: int) -> LookupRequest:
        opens = self.job.created_at - HOLDER_LOOKBACK
        return LookupRequest(
            f"{self.directory}/runs-page-{page}.json",
            f"repos/{self.repository}/actions/workflows/{self.workflow_id}"
            f"/runs?event={quote(self.event, safe='')}"
            f"&branch={quote(self.branch, safe='')}"
            f"&created={opens.strftime(_WINDOW_BOUND)}"
            f"..{self.job.started_at.strftime(_WINDOW_BOUND)}"
            f"&per_page={PER_PAGE}&page={page}",
        )

    def jobs_page(self, run_id: int, page: int) -> LookupRequest:
        return LookupRequest(
            f"{self.directory}/run-{run_id}-jobs-page-{page}.json",
            f"repos/{self.repository}/actions/runs/{run_id}/jobs"
            f"?filter=all&per_page={PER_PAGE}&page={page}",
        )


@dataclass(frozen=True, slots=True)
class LookupRequest:
    path: str
    endpoint: str


@dataclass(frozen=True, slots=True)
class CandidateJob:
    job_id: int
    name: str
    ran: bool
    started_at: datetime
    completed_at: datetime

    @classmethod
    def from_api(cls, entry: Mapping[str, Any]) -> Self | None:
        started_at = instant(entry["started_at"])
        completed_at = instant(entry["completed_at"])
        if (
            entry["status"] != COMPLETED
            or entry["conclusion"] is None
            or started_at is None
            or completed_at is None
        ):
            return None
        return cls(
            job_id=int(entry["id"]),
            name=str(entry["name"]),
            ran=bool(entry["runner_name"]),
            started_at=started_at,
            completed_at=completed_at,
        )

    def could_hold_the_lock_for(self, job: WaitingJob) -> bool:
        return (
            self.ran
            and self.started_at < self.completed_at
            and job.released_while_waiting(self.completed_at)
        )


@dataclass(frozen=True, slots=True)
class HolderLookup:
    requests: tuple[LookupRequest, ...]
    candidates: tuple[CandidateJob, ...] | None


def _saved_pages[T](
    page_request: Callable[[int], LookupRequest],
    saved: SavedResponse,
    entries_on: Callable[[LookupRequest, bytes], Sequence[T]],
    requests: list[LookupRequest],
) -> list[T] | None:
    entries: list[T] = []
    page = 1
    while True:
        request = page_request(page)
        requests.append(request)
        if (content := saved(request.path)) is None:
            return None
        on_page = entries_on(request, content)
        entries.extend(on_page)
        if len(on_page) < PER_PAGE:
            return entries
        page += 1


def _runs_updated_after_the_wait_began(
    window: HolderWindow,
) -> Callable[[LookupRequest, bytes], Sequence[int | None]]:
    def kept(request: LookupRequest, content: bytes) -> Sequence[int | None]:
        document = json_object(content, described_as=request.path)
        try:
            total_count = int(document["total_count"])
            runs = [
                (int(run["id"]), instant(run["updated_at"]))
                for run in document["workflow_runs"]
            ]
        except (KeyError, TypeError, ValueError) as error:
            raise unreadable(request.path, error) from error
        if total_count > FILTERED_LISTING_CAP:
            raise HolderWindowTruncatedError(
                f"{request.endpoint} lists {total_count} runs, more than the "
                f"{FILTERED_LISTING_CAP} GitHub returns for a filtered "
                f"listing, so the previous holder of the group could be "
                f"missed"
            )
        return [
            run_id
            if updated_at is not None and updated_at > window.job.created_at
            else None
            for run_id, updated_at in runs
        ]

    return kept


def _candidates_on(
    request: LookupRequest, content: bytes
) -> Sequence[CandidateJob | None]:
    document = json_object(content, described_as=request.path)
    try:
        return [CandidateJob.from_api(entry) for entry in document["jobs"]]
    except (KeyError, TypeError, ValueError) as error:
        raise unreadable(request.path, error) from error


def holder_lookup(window: HolderWindow, saved: SavedResponse) -> HolderLookup:
    requests: list[LookupRequest] = []
    runs = _saved_pages(
        window.runs_page,
        saved,
        _runs_updated_after_the_wait_began(window),
        requests,
    )
    if runs is None:
        return HolderLookup(tuple(requests), None)
    candidates: list[CandidateJob] = []
    complete = True
    for run_id in filter(None, runs):
        listed = _saved_pages(
            partial(window.jobs_page, run_id), saved, _candidates_on, requests
        )
        if listed is None:
            complete = False
        else:
            candidates.extend(filter(None, listed))
    return HolderLookup(
        tuple(requests), tuple(candidates) if complete else None
    )


def holder_lookup_requests(
    window: HolderWindow, saved: SavedResponse
) -> tuple[LookupRequest, ...]:
    return tuple(
        request
        for request in holder_lookup(window, saved).requests
        if saved(request.path) is None
    )


def holder_candidates(
    window: HolderWindow, saved: SavedResponse
) -> tuple[CandidateJob, ...] | None:
    return holder_lookup(window, saved).candidates


def group_members(
    candidates: Iterable[CandidateJob], workflow: Workflow, group: str
) -> tuple[CandidateJob, ...]:
    return tuple(
        candidate
        for candidate in candidates
        if workflow.declares_group(candidate.name, group)
    )


def queue_split(
    job: WaitingJob, candidates: Iterable[CandidateJob]
) -> QueueSplit:
    holder = max(
        (
            candidate
            for candidate in candidates
            if candidate.could_hold_the_lock_for(job)
        ),
        key=lambda candidate: candidate.completed_at,
        default=None,
    )
    lock_wait = (
        0.0
        if holder is None
        else (holder.completed_at - job.created_at).total_seconds()
    )
    return QueueSplit(
        holder_job_id=None if holder is None else holder.job_id,
        lock_wait_seconds=lock_wait,
        runner_queue_seconds=job.queue_seconds - lock_wait,
    )
