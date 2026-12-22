import hashlib
import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Final, Self, override
from urllib.parse import parse_qsl

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from tasks.shared.baseline_inventory.choices import (
    ApiRead,
    ApiReadOutcome,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.errors import (
    UnreadableSavedEvidenceError,
)
from tasks.shared.ci_timing.api_resources import ApiJob
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    attempt_id,
    run_and_attempt,
)
from tasks.shared.ci_timing.copy_source import (
    MANIFEST_NAME,
    attempt_directory_name,
)
from tasks.shared.ci_timing.run_copy import CopyManifest

CONTENDING_RUNS: Final = PurePosixPath("contending-runs")
LISTINGS: Final = PurePosixPath("listings")
PULL_REQUESTS: Final = PurePosixPath("pull-requests")
READ_LOG: Final = PurePosixPath("reads/api-reads.jsonl")
_JOBS_PAGES: Final = "jobs.json"
_PULL: Final = "pull.json"
_COMMITS: Final = "commits.json"
_LISTING: Final = "listing"
_RUN_ID: Final = re.compile(r"[1-9]\d*")
_ATTEMPT: Final = re.compile(r"attempt-(?P<attempt>[1-9]\d*)")
_NEVER_READ: Final = datetime.min.replace(tzinfo=UTC)
_REMEDY: Final = "save it again, through the operator script's reopened root"
_JOBS_REMEDY: Final = (
    "save the contending run's jobs pages again, through the operator "
    "script's reopened root"
)


def contending_jobs_path(run: AttemptId) -> PurePosixPath:
    run_id, attempt = run_and_attempt(run)
    return (
        CONTENDING_RUNS
        / str(run_id)
        / attempt_directory_name(attempt)
        / _JOBS_PAGES
    )


def contending_jobs_request(run: AttemptId) -> str:
    return f"jobs of {run}"


def listing_path(name: str) -> PurePosixPath:
    return LISTINGS / f"{name}.json"


def listing_file_request(name: str) -> str:
    return f"{_LISTING} {name}"


def pull_request_directory(number: int) -> PurePosixPath:
    return PULL_REQUESTS / str(number)


def pull_request_path(number: int) -> PurePosixPath:
    return pull_request_directory(number) / _PULL


def pull_request_commits_path(number: int) -> PurePosixPath:
    return pull_request_directory(number) / _COMMITS


def pull_request_request(number: int) -> str:
    return f"pull request {number}"


def pull_request_commits_request(number: int) -> str:
    return f"pull request {number} commits"


def fetch_request(run: AttemptId) -> str:
    return f"measure:ci-run {run}"


def named_file_request(request: str) -> str:
    words = request.split(" ")
    if words[0] == _LISTING and len(words) > 2:
        return listing_file_request(words[1])
    return request


def utc_day(at: datetime) -> date:
    return at.astimezone(UTC).date()


@dataclass(frozen=True, slots=True)
class DateRange:
    first: date
    last: date

    def holds(self, day: date) -> bool:
        return self.first <= day <= self.last

    def days(self) -> Iterator[date]:
        day = self.first
        while day <= self.last:
            yield day
            day += timedelta(days=1)

    @override
    def __str__(self) -> str:
        return f"{self.first.isoformat()}..{self.last.isoformat()}"


@dataclass(frozen=True, slots=True)
class ListingScope:
    workflow_file: str | None

    def holds(self, workflow_path: str) -> bool:
        return (
            self.workflow_file is None
            or workflow_path == f".github/workflows/{self.workflow_file}"
        )

    def resource(self) -> str:
        if self.workflow_file is None:
            return "actions/runs"
        return f"actions/workflows/{self.workflow_file}/runs"

    @override
    def __str__(self) -> str:
        return self.workflow_file or "every workflow"


EVERY_WORKFLOW: Final = ListingScope(None)
MAIN_RUNS: Final = ListingScope("main.yml")
RUNTIME_PIN_GUARD_RUNS: Final = ListingScope("runtime-pin-guard.yml")
_LISTING_REQUEST: Final = re.compile(
    rf"{_LISTING} (?P<name>\S+) repos/(?P<repository>[^/\s]+/[^/\s]+)/"
    r"actions/(?:workflows/(?P<workflow>[^/\s]+)/)?runs\?(?P<query>\S+)"
)
_PER_PAGE: Final = "100"


@dataclass(frozen=True, slots=True)
class ListingRequest:
    name: str
    repository: str
    scope: ListingScope
    created: DateRange

    def render(self) -> str:
        return (
            f"{_LISTING} {self.name} repos/{self.repository}/"
            f"{self.scope.resource()}?created={self.created}"
            f"&per_page={_PER_PAGE}"
        )

    @classmethod
    def parse(cls, request: str) -> Self:
        try:
            return cls._parsed(request)
        except ValueError as error:
            raise UnreadableSavedEvidenceError(
                f"the read {request!r} is not a listing request of the form "
                f"listing <name> repos/<owner>/<repo>/actions/[workflows/"
                f"<file>/]runs?created=<from>..<to>&per_page=100; save the "
                f"listing again under a new name, through the operator script"
            ) from error

    @classmethod
    def _parsed(cls, request: str) -> Self:
        match = _LISTING_REQUEST.fullmatch(request)
        if match is None:
            raise ValueError(request)
        query = dict(parse_qsl(match["query"], strict_parsing=True))
        if set(query) != {"created", "per_page"}:
            raise ValueError(request)
        first, last = query["created"].split("..")
        return cls(
            name=match["name"],
            repository=match["repository"],
            scope=ListingScope(match["workflow"]),
            created=DateRange(
                date.fromisoformat(first), date.fromisoformat(last)
            ),
        )


class _GitHubAnswer(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="ignore")


class _PullRequestNumber(_GitHubAnswer):
    number: int


class _WorkflowRun(_GitHubAnswer):
    id: int
    run_attempt: int
    path: str
    head_branch: str | None
    head_sha: str
    event: str
    pull_requests: tuple[_PullRequestNumber, ...]
    created_at: datetime
    run_started_at: datetime
    updated_at: datetime


class _ListingPage(_GitHubAnswer):
    total_count: int
    workflow_runs: tuple[_WorkflowRun, ...]


_LISTING_PAGES: Final = TypeAdapter(tuple[_ListingPage, ...])


@dataclass(frozen=True, slots=True)
class ListedRun:
    run_id: int
    latest_attempt: int
    workflow_path: str
    head_branch: str | None
    head_commit: str
    event: str
    pull_requests: tuple[int, ...]
    created_at: datetime
    run_started_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, run: _WorkflowRun) -> Self:
        return cls(
            run_id=run.id,
            latest_attempt=run.run_attempt,
            workflow_path=run.path,
            head_branch=run.head_branch,
            head_commit=run.head_sha,
            event=run.event,
            pull_requests=tuple(each.number for each in run.pull_requests),
            created_at=run.created_at,
            run_started_at=run.run_started_at,
            updated_at=run.updated_at,
        )

    def attempt(self, number: int) -> AttemptId:
        return attempt_id(self.run_id, number)

    def attempts(self) -> range:
        return range(1, self.latest_attempt + 1)


@dataclass(frozen=True, slots=True)
class ListingPages:
    runs: tuple[ListedRun, ...]
    total_counts: tuple[int, ...]


def read_listing(path: Path) -> ListingPages:
    try:
        pages = _LISTING_PAGES.validate_json(path.read_bytes())
    except OSError as error:
        raise UnreadableSavedEvidenceError(
            f"the listing {path} could not be read: {error.strerror}; {_REMEDY}"
        ) from error
    except ValidationError as error:
        raise UnreadableSavedEvidenceError(
            f"the listing {path} is not a slurped list of workflow-run pages: "
            f"{error}; {_REMEDY}"
        ) from error
    if not pages:
        raise UnreadableSavedEvidenceError(
            f"the listing {path} holds no page; {_REMEDY}"
        )
    return ListingPages(
        runs=tuple(
            ListedRun.of(run) for page in pages for run in page.workflow_runs
        ),
        total_counts=tuple(page.total_count for page in pages),
    )


class _Head(_GitHubAnswer):
    ref: str


class _PullRequest(_GitHubAnswer):
    title: str
    body: str | None
    head: _Head
    merged_at: datetime | None
    merge_commit_sha: str | None


class _CommitMessage(_GitHubAnswer):
    message: str


class _Commit(_GitHubAnswer):
    sha: str
    commit: _CommitMessage


_PULL_REQUEST: Final = TypeAdapter(_PullRequest)
_COMMIT_PAGES: Final = TypeAdapter(tuple[tuple[_Commit, ...], ...])


@dataclass(frozen=True, slots=True)
class PullRequestCommit:
    sha: str
    message: str


@dataclass(frozen=True, slots=True)
class PullRequest:
    number: int
    title: str
    body: str | None
    head_branch: str
    merged_at: datetime | None
    merge_commit: str | None
    commits: tuple[PullRequestCommit, ...]

    def holds_commit(self, sha: str) -> bool:
        return any(commit.sha == sha for commit in self.commits)


def _validated[T](adapter: TypeAdapter[T], path: Path, what: str) -> T:
    try:
        return adapter.validate_json(path.read_bytes())
    except OSError as error:
        raise UnreadableSavedEvidenceError(
            f"{what} {path} could not be read: {error.strerror}; {_REMEDY}"
        ) from error
    except ValidationError as error:
        raise UnreadableSavedEvidenceError(
            f"{what} {path} is not as GitHub answers it: {error}; {_REMEDY}"
        ) from error


def read_pull_request(directory: Path) -> PullRequest:
    pull = _validated(_PULL_REQUEST, directory / _PULL, "the pull request")
    pages = _validated(
        _COMMIT_PAGES, directory / _COMMITS, "the pull request's commits"
    )
    return PullRequest(
        number=int(directory.name),
        title=pull.title,
        body=pull.body,
        head_branch=pull.head.ref,
        merged_at=pull.merged_at,
        merge_commit=pull.merge_commit_sha,
        commits=tuple(
            PullRequestCommit(commit.sha, commit.commit.message)
            for page in pages
            for commit in page
        ),
    )


def read_api_reads(path: Path) -> tuple[ApiRead, ...]:
    try:
        lines = path.read_text().splitlines()
    except OSError as error:
        raise UnreadableSavedEvidenceError(
            f"the read log {path} could not be read: {error.strerror}; "
            f"restore it from the sealed root"
        ) from error
    reads = []
    for number, line in enumerate(lines, start=1):
        try:
            reads.append(ApiRead.model_validate_json(line))
        except ValidationError as error:
            raise UnreadableSavedEvidenceError(
                f"{path}, line {number}, is not an API read: {error}; "
                f"restore the read log from the sealed root"
            ) from error
    return tuple(reads)


def _jobs_of(pages: object) -> tuple[ApiJob, ...]:
    if not isinstance(pages, list):
        message = "the jobs pages are not a list of pages"
        raise TypeError(message)
    return tuple(
        ApiJob.from_api(entry) for page in pages for entry in page["jobs"]
    )


def read_contending_jobs(root: Path, run: AttemptId) -> tuple[ApiJob, ...]:
    path = root / contending_jobs_path(run)
    try:
        return _jobs_of(json.loads(path.read_bytes()))
    except OSError as error:
        raise UnreadableSavedEvidenceError(
            f"the jobs pages of contending run {run}, {path}, could not be "
            f"read: {error.strerror}; {_JOBS_REMEDY}"
        ) from error
    except (ValueError, KeyError, TypeError) as error:
        raise UnreadableSavedEvidenceError(
            f"the jobs pages of contending run {run}, {path}, are not "
            f"readable jobs pages: {error!r}; {_JOBS_REMEDY}"
        ) from error


@dataclass(frozen=True, slots=True)
class SavedFile:
    path: PurePosixPath
    request: str | None
    digest: str


@dataclass(frozen=True, slots=True)
class SavedListing:
    name: str
    path: Path
    runs: tuple[ListedRun, ...]
    total_counts: tuple[int, ...]
    read: ApiRead | None

    @property
    def read_end(self) -> datetime:
        return _NEVER_READ if self.read is None else self.read.span.ended_at


@dataclass(frozen=True, slots=True)
class SavedPullRequest:
    pull_request: PullRequest
    path: Path
    read: ApiRead | None


@dataclass(frozen=True, slots=True)
class SavedCopy:
    run: AttemptId
    saved_responses: int


@dataclass(frozen=True, slots=True)
class SavedEvidence:
    contending_jobs: Mapping[AttemptId, tuple[ApiJob, ...]]
    listings: Mapping[str, SavedListing]
    pull_requests: Mapping[int, SavedPullRequest]
    read_log: tuple[ApiRead, ...]
    copies: Mapping[AttemptId, SavedCopy]
    files: tuple[SavedFile, ...]

    def listed_runs(self) -> dict[int, ListedRun]:
        latest: dict[int, ListedRun] = {}
        for listing in sorted(
            self.listings.values(), key=lambda listing: listing.read_end
        ):
            latest.update((run.run_id, run) for run in listing.runs)
        return latest


def _digest(path: Path) -> str:
    return f"sha256:{hashlib.sha256(path.read_bytes()).hexdigest()}"


def _the_read(read_log: tuple[ApiRead, ...], request: str) -> ApiRead | None:
    naming = [
        read
        for read in read_log
        if read.outcome is ApiReadOutcome.SUCCEEDED
        and named_file_request(read.request) == request
    ]
    return naming[0] if len(naming) == 1 else None


def _numbered(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(
        (
            entry
            for entry in directory.iterdir()
            if _RUN_ID.fullmatch(entry.name)
        ),
        key=lambda entry: int(entry.name),
    )


def _attempts(run_directory: Path) -> Iterator[tuple[int, Path]]:
    for entry in sorted(run_directory.iterdir()):
        if match := _ATTEMPT.fullmatch(entry.name):
            yield int(match["attempt"]), entry


def _saved_jobs_pages(root: Path) -> Iterator[AttemptId]:
    for run in _numbered(root / CONTENDING_RUNS):
        for attempt, directory in _attempts(run):
            if (directory / _JOBS_PAGES).is_file():
                yield attempt_id(int(run.name), attempt)


def _copy(manifest: Path, run: AttemptId) -> SavedCopy:
    try:
        copied = CopyManifest.model_validate_json(manifest.read_bytes())
    except (OSError, ValidationError) as error:
        raise UnreadableSavedEvidenceError(
            f"the copy manifest {manifest} of run {run} is not readable: "
            f"{error}; restore the copy from the sealed root"
        ) from error
    return SavedCopy(run, len(copied.files))


def _copies(root: Path) -> dict[AttemptId, SavedCopy]:
    copies = {}
    for run in _numbered(root):
        for attempt, directory in _attempts(run):
            manifest = directory / MANIFEST_NAME
            if manifest.is_file():
                saved = attempt_id(int(run.name), attempt)
                copies[saved] = _copy(manifest, saved)
    return copies


def _required_pull_requests(choices: RecordedChoices) -> set[int]:
    return {
        *(evidence.pull_request for evidence in choices.pull_request_evidence),
        *(
            improvement.pull_request
            for improvement in choices.children_checked.improvements
            if improvement.pull_request is not None
        ),
    }


def _pull_requests(
    root: Path, choices: RecordedChoices, read_log: tuple[ApiRead, ...]
) -> dict[int, SavedPullRequest]:
    for number in sorted(_required_pull_requests(choices)):
        directory = root / pull_request_directory(number)
        if not directory.is_dir():
            raise UnreadableSavedEvidenceError(
                f"pull request {number}, named in the recorded choices, has "
                f"no saved directory {directory}; save it with the operator "
                f"script's save_pull_request {number}"
            )
    return {
        int(directory.name): SavedPullRequest(
            pull_request=read_pull_request(directory),
            path=directory / _PULL,
            read=_the_read(read_log, pull_request_request(int(directory.name))),
        )
        for directory in _numbered(root / PULL_REQUESTS)
    }


def _listing(
    root: Path, name: str, read_log: tuple[ApiRead, ...]
) -> SavedListing:
    path = root / listing_path(name)
    pages = read_listing(path)
    return SavedListing(
        name=name,
        path=path,
        runs=pages.runs,
        total_counts=pages.total_counts,
        read=_the_read(read_log, listing_file_request(name)),
    )


def _evidence_files(
    root: Path, contending: Mapping[AttemptId, object]
) -> Iterator[tuple[PurePosixPath, str | None]]:
    listings = root / LISTINGS
    if listings.is_dir():
        for path in sorted(listings.glob("*.json")):
            yield listing_path(path.stem), listing_file_request(path.stem)
    for directory in _numbered(root / PULL_REQUESTS):
        number = int(directory.name)
        yield pull_request_path(number), pull_request_request(number)
        yield (
            pull_request_commits_path(number),
            pull_request_commits_request(number),
        )
    for run in contending:
        yield contending_jobs_path(run), contending_jobs_request(run)
    yield READ_LOG, None


def read_saved_evidence(root: Path, choices: RecordedChoices) -> SavedEvidence:
    recorded = [contending.run for contending in choices.contending_runs]
    contending_jobs = {
        run: read_contending_jobs(root, run)
        for run in sorted(
            {*recorded, *_saved_jobs_pages(root)}, key=run_and_attempt
        )
    }
    read_log = read_api_reads(root / READ_LOG)
    return SavedEvidence(
        contending_jobs=contending_jobs,
        listings={
            name: _listing(root, name, read_log)
            for name in choices.listing.files
        },
        pull_requests=_pull_requests(root, choices, read_log),
        read_log=read_log,
        copies=_copies(root),
        files=tuple(
            SavedFile(path, request, _digest(root / path))
            for path, request in _evidence_files(root, contending_jobs)
        ),
    )
