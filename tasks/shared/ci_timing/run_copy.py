import json
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, Self

from pydantic import ValidationError

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.ci_timing.api_resources import (
    ApiJob,
    RunAttempt,
    jobs_on_page,
)
from tasks.shared.ci_timing.carried_over import LogSource, log_source
from tasks.shared.ci_timing.concurrency_wait import (
    CandidateJob,
    HolderWindow,
    LookupRequest,
    WaitingJob,
    holder_candidates,
    holder_lookup,
)
from tasks.shared.ci_timing.copy_source import MANIFEST_NAME, CopySource
from tasks.shared.ci_timing.errors import (
    IncompleteRunCopyError,
    NoSavedCopyError,
    ResourceNotFoundError,
    RunNotCompletedError,
    UnreadableRunCopyError,
)
from tasks.shared.ci_timing.log_archive import job_log_in
from tasks.shared.ci_timing.record import NotReported
from tasks.shared.ci_timing.run_reference import RunAddress
from tasks.shared.ci_timing.transport import ApiTransport, MediaType
from tasks.shared.ci_timing.workflow import Workflow
from tasks.shared.ci_timing.workflow_commit import (
    WorkflowCommit,
    WorkflowCommitSource,
    workflow_commit,
)
from tasks.shared.files import atomic_write_bytes, atomic_write_text

LAYOUT_VERSION = 1
JOBS_PER_PAGE = 100
ATTEMPT_FILE = "attempt.json"


class CopiedFile(RecordModel):
    path: str
    endpoint: str
    accept: MediaType


class CopyManifest(RecordModel):
    layout_version: Literal[1] = LAYOUT_VERSION
    repository: str
    run_id: int
    attempt: int
    workflow_commit: str
    workflow_commit_source: WorkflowCommitSource
    files: tuple[CopiedFile, ...]


@dataclass(frozen=True, slots=True)
class CopyFile:
    path: str
    endpoint: str
    accept: MediaType = MediaType.JSON
    fallback: CopyFile | None = None

    @property
    def entry(self) -> CopiedFile:
        return CopiedFile(
            path=self.path, endpoint=self.endpoint, accept=self.accept
        )


def _attempt_file(address: RunAddress) -> CopyFile:
    return CopyFile(ATTEMPT_FILE, _attempt_endpoint(address, address.attempt))


def _jobs_file(address: RunAddress, page: int) -> CopyFile:
    return CopyFile(
        f"jobs/page-{page}.json",
        f"{_attempt_endpoint(address, address.attempt)}/jobs"
        f"?per_page={JOBS_PER_PAGE}&page={page}",
    )


def _every_attempts_jobs_file(address: RunAddress, page: int) -> CopyFile:
    return CopyFile(
        f"jobs-all/page-{page}.json",
        f"{address.run_endpoint}/jobs"
        f"?filter=all&per_page={JOBS_PER_PAGE}&page={page}",
    )


def _logs_file(address: RunAddress, attempt: int) -> CopyFile:
    return CopyFile(
        f"logs/attempt-{attempt}.zip",
        f"{_attempt_endpoint(address, attempt)}/logs",
    )


def _workflow_file(
    address: RunAddress, workflow_path: str, commit: str
) -> CopyFile:
    return CopyFile(
        f"workflow/{commit}.yml",
        f"repos/{address.repository}/contents/{workflow_path}?ref={commit}",
        MediaType.RAW,
    )


def _attempt_endpoint(address: RunAddress, attempt: int) -> str:
    return f"{address.run_endpoint}/attempts/{attempt}"


def _lookup_file(request: LookupRequest) -> CopyFile:
    return CopyFile(request.path, request.endpoint)


def _holder_window(
    repository: str, attempt: RunAttempt, ran_as: ApiJob
) -> HolderWindow | None:
    if ran_as.started_at is None:
        return None
    return HolderWindow(
        repository=repository,
        workflow_id=attempt.workflow_id,
        event=attempt.event,
        branch=attempt.head_branch,
        job=WaitingJob(ran_as.job_id, ran_as.created_at, ran_as.started_at),
    )


def _holder_windows(
    address: RunAddress,
    attempt: RunAttempt,
    sources: Sequence[tuple[ApiJob, LogSource]],
    workflow: Workflow,
) -> Iterator[HolderWindow]:
    for job, source in sources:
        if workflow.group_of(job.name) is None:
            continue
        if window := _holder_window(address.repository, attempt, source.job):
            yield window


@dataclass(frozen=True, slots=True)
class _Derivation:
    files: tuple[CopyFile, ...]
    attempt: RunAttempt | None = None
    jobs: tuple[ApiJob, ...] = ()
    every_attempts_jobs: tuple[ApiJob, ...] = ()
    workflow: WorkflowCommit | None = None

    def missing_in(self, directory: Path) -> tuple[CopyFile, ...]:
        return tuple(
            file for file in self.files if not (directory / file.path).exists()
        )

    def settled_in(self, directory: Path) -> _SettledCopy | None:
        if (
            self.attempt is None
            or self.workflow is None
            or self.missing_in(directory)
        ):
            return None
        return _SettledCopy(
            self.files,
            self.attempt,
            self.jobs,
            self.every_attempts_jobs,
            self.workflow,
        )


@dataclass(frozen=True, slots=True)
class _SettledCopy:
    files: tuple[CopyFile, ...]
    attempt: RunAttempt
    jobs: tuple[ApiJob, ...]
    every_attempts_jobs: tuple[ApiJob, ...]
    workflow: WorkflowCommit


def _read(directory: Path, file: CopyFile) -> bytes | None:
    return _read_path(directory, file.path)


def _read_path(directory: Path, relative: str) -> bytes | None:
    path = directory / relative
    return path.read_bytes() if path.exists() else None


def _saved_listing(
    directory: Path,
    file_for_page: Callable[[int], CopyFile],
    files: list[CopyFile],
) -> tuple[ApiJob, ...] | None:
    jobs: list[ApiJob] = []
    page = 1
    while True:
        page_file = file_for_page(page)
        files.append(page_file)
        if (saved_page := _read(directory, page_file)) is None:
            return None
        on_page = jobs_on_page(
            saved_page, described_as=str(directory / page_file.path)
        )
        jobs.extend(on_page)
        if len(on_page) < JOBS_PER_PAGE:
            return tuple(jobs)
        page += 1


def _derive(address: RunAddress, directory: Path) -> _Derivation:
    files = [_attempt_file(address)]
    saved_attempt = _read(directory, files[0])
    if saved_attempt is None:
        return _Derivation(tuple(files))
    attempt = RunAttempt.parse(
        saved_attempt, described_as=str(directory / ATTEMPT_FILE)
    )
    jobs = _saved_listing(
        directory, lambda page: _jobs_file(address, page), files
    )
    if jobs is None:
        return _Derivation(tuple(files), attempt)
    every_attempts_jobs: tuple[ApiJob, ...] = ()
    if any(job.carried_over for job in jobs):
        listed = _saved_listing(
            directory,
            lambda page: _every_attempts_jobs_file(address, page),
            files,
        )
        if listed is None:
            return _Derivation(tuple(files), attempt, jobs)
        every_attempts_jobs = listed
    sourced = _log_sources(jobs, every_attempts_jobs)
    sources = tuple(source for _, source in sourced)
    archive_files = {
        ran_in: _logs_file(address, ran_in)
        for ran_in in sorted({source.attempt for source in sources})
    }
    files.extend(archive_files.values())
    archives = {
        ran_in: saved
        for ran_in, file in archive_files.items()
        if (saved := _read(directory, file)) is not None
    }
    if len(archives) < len(archive_files):
        return _Derivation(tuple(files), attempt, jobs, every_attempts_jobs)
    commit, workflow_file = _workflow_requirement(
        address,
        attempt,
        workflow_commit(attempt, _logs_in(archives, sources)),
        directory,
    )
    files.append(workflow_file)
    if (workflow_text := _read(directory, workflow_file)) is not None:
        workflow = Workflow.parse(workflow_text.decode())
        for window in _holder_windows(address, attempt, sourced, workflow):
            files.extend(
                _lookup_file(request)
                for request in holder_lookup(
                    window, lambda path: _read_path(directory, path)
                ).requests
            )
    return _Derivation(tuple(files), attempt, jobs, every_attempts_jobs, commit)


def _log_sources(
    jobs: Sequence[ApiJob], every_attempts_jobs: Sequence[ApiJob]
) -> tuple[tuple[ApiJob, LogSource], ...]:
    return tuple(
        (job, source)
        for job in jobs
        if isinstance(
            source := log_source(job, jobs, every_attempts_jobs), LogSource
        )
    )


def _logs_in(
    archives: Mapping[int, bytes], sources: Sequence[LogSource]
) -> Iterator[str]:
    for source in sources:
        if log := job_log_in(
            archives[source.attempt], source.job, source.listed_with
        ):
            yield log


def _workflow_requirement(
    address: RunAddress,
    attempt: RunAttempt,
    commit: WorkflowCommit,
    directory: Path,
) -> tuple[WorkflowCommit, CopyFile]:
    at_commit = _workflow_file(address, attempt.workflow_path, commit.sha)
    if commit.source is not WorkflowCommitSource.MERGE_COMMIT:
        return commit, at_commit
    at_head = _workflow_file(address, attempt.workflow_path, attempt.head_sha)
    fallback_taken = (directory / at_head.path).exists() and not (
        directory / at_commit.path
    ).exists()
    if fallback_taken:
        return (
            WorkflowCommit(
                attempt.head_sha,
                WorkflowCommitSource.MERGE_COMMIT_NO_LONGER_SERVED,
            ),
            at_head,
        )
    return commit, replace(at_commit, fallback=at_head)


def _save(directory: Path, file: CopyFile, content: bytes) -> None:
    path = directory / file.path
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(path, content)


def _fetch(file: CopyFile, transport: ApiTransport, directory: Path) -> None:
    try:
        content = transport.get(file.endpoint, file.accept)
    except ResourceNotFoundError:
        if file.fallback is None:
            raise
        file = file.fallback
        content = transport.get(file.endpoint, file.accept)
    _save(directory, file, content)


def _fetch_completed_attempt(
    address: RunAddress, transport: ApiTransport, directory: Path
) -> None:
    file = _attempt_file(address)
    if (directory / file.path).exists():
        return
    content = transport.get(file.endpoint, file.accept)
    attempt = RunAttempt.parse(content, described_as=file.endpoint)
    if not attempt.completed:
        raise RunNotCompletedError(
            f"run {address} is {attempt.status}, not completed; read it "
            f"once it completes"
        )
    _save(directory, file, content)


def _refuse_a_newer_layout(directory: Path) -> None:
    path = directory / MANIFEST_NAME
    if not path.exists():
        return
    try:
        layout_version = json.loads(path.read_bytes()).get("layout_version")
    except ValueError, AttributeError:
        return
    if isinstance(layout_version, int) and layout_version > LAYOUT_VERSION:
        raise UnreadableRunCopyError(
            f"{path} has layout_version {layout_version}, newer than the "
            f"{LAYOUT_VERSION} this checkout reads; read it with a newer "
            f"checkout"
        )


def _manifest_of(address: RunAddress, settled: _SettledCopy) -> CopyManifest:
    return CopyManifest(
        repository=address.repository,
        run_id=address.run_id,
        attempt=address.attempt,
        workflow_commit=settled.workflow.sha,
        workflow_commit_source=settled.workflow.source,
        files=tuple(file.entry for file in settled.files),
    )


def fetch_run_copy(
    address: RunAddress, transport: ApiTransport, directory: Path
) -> None:
    _refuse_a_newer_layout(directory)
    _fetch_completed_attempt(address, transport, directory)
    derivation = _derive(address, directory)
    while (settled := derivation.settled_in(directory)) is None:
        for file in derivation.missing_in(directory):
            _fetch(file, transport, directory)
        derivation = _derive(address, directory)
    atomic_write_text(
        directory / MANIFEST_NAME,
        _manifest_of(address, settled).model_dump_json(indent=2) + "\n",
    )


def _read_manifest(directory: Path) -> CopyManifest | None:
    path = directory / MANIFEST_NAME
    if not path.exists():
        return None
    try:
        return CopyManifest.model_validate_json(path.read_bytes())
    except ValidationError as error:
        first = error.errors()[0]
        location = ".".join(str(part) for part in first["loc"]) or "manifest"
        raise UnreadableRunCopyError(
            f"{path} is not a readable copy manifest: {location}: "
            f"{first['msg']}"
        ) from error


def missing_files(address: RunAddress, directory: Path) -> tuple[str, ...]:
    manifest = _read_manifest(directory)
    derived = (file.path for file in _derive(address, directory).files)
    listed = () if manifest is None else (f.path for f in manifest.files)
    return tuple(
        dict.fromkeys(
            path
            for path in (*derived, *listed, MANIFEST_NAME)
            if not (directory / path).exists()
        )
    )


@dataclass(frozen=True, slots=True)
class JobRun:
    ran_as: ApiJob
    log: str | None


@dataclass(frozen=True, slots=True)
class RunCopy:
    directory: Path
    manifest: CopyManifest
    attempt: RunAttempt
    jobs: tuple[ApiJob, ...]
    every_attempts_jobs: tuple[ApiJob, ...]

    @classmethod
    def open(cls, address: RunAddress, source: CopySource) -> Self:
        directory = source.attempt_directory(address.run_id, address.attempt)
        if not directory.is_dir():
            raise NoSavedCopyError(
                f"no saved copy of run {address} under {source.root}; "
                f"{source.remedy}"
            )
        manifest = _read_manifest(directory)
        settled = _derive(address, directory).settled_in(directory)
        missing = missing_files(address, directory)
        if manifest is None or settled is None or missing:
            raise IncompleteRunCopyError(
                f"the copy of run {address} under {directory} is missing "
                f"{', '.join(missing)}; {source.remedy}"
            )
        return cls(
            directory,
            manifest,
            settled.attempt,
            settled.jobs,
            settled.every_attempts_jobs,
        )

    @property
    def workflow_text(self) -> str:
        return (
            self.directory / "workflow" / f"{self.manifest.workflow_commit}.yml"
        ).read_text(encoding="utf-8")

    def job_run(self, job: ApiJob) -> JobRun | NotReported | None:
        source = log_source(job, self.jobs, self.every_attempts_jobs)
        if not isinstance(source, LogSource):
            return source
        archive = self.directory / f"logs/attempt-{source.attempt}.zip"
        return JobRun(
            source.job,
            job_log_in(archive.read_bytes(), source.job, source.listed_with),
        )

    def holder_candidates(self, ran_as: ApiJob) -> tuple[CandidateJob, ...]:
        window = _holder_window(self.manifest.repository, self.attempt, ran_as)
        candidates = (
            None
            if window is None
            else holder_candidates(
                window, lambda path: _read_path(self.directory, path)
            )
        )
        if candidates is None:
            raise IncompleteRunCopyError(
                f"the copy under {self.directory} holds no complete lookup "
                f"of the job that held a concurrency group before job "
                f"{ran_as.job_id}"
            )
        return candidates

    def job_log(self, job: ApiJob) -> str | NotReported | None:
        run = self.job_run(job)
        return run.log if isinstance(run, JobRun) else run
