import contextlib
import dataclasses
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterator, Sequence
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Protocol

from .branches import EXPERIMENT_BRANCH_ROOT, Arm, ExperimentBranch
from .generator import cache_policy_of, continues_past_a_failed_task
from .github_repository import GitHubRepository
from .history import (
    ExperimentRecord,
    PushedAttempt,
    PushedAttempts,
    ReRunOutsideItsAttemptError,
)
from .refusals import (
    ChangeRequiredError,
    ExperimentRefusedError,
    TransientRefusalError,
)
from .run_plan import EXPERIMENT_WORKFLOW_PATH, ExperimentRunPlan
from .workflow import UnreadableWorkflowError, Workflow

ORIGIN = "origin"
MAIN_AT_ORIGIN = f"main@{ORIGIN}"
WORKFLOWS_DIRECTORY = ".github/workflows"
HARNESS_DIRECTORY = "tasks/ci_experiment"
REMOTE_TIMEOUT = timedelta(minutes=5)
LOCAL_TIMEOUT = timedelta(minutes=2)
_UNREACHABLE = re.compile(
    r"could not resolve|failed to connect|connection (?:refused|reset|timed "
    r"out)|network is unreachable|operation timed out|temporary failure in "
    r"name resolution",
    re.IGNORECASE,
)
_FIELD_SEPARATOR = "\t"
_PUSHED_AT_FORMAT = "%Y-%m-%dT%H:%M:%S+00:00"
_ATTEMPT_NAMES_ON_ORIGIN = (
    f'remote_bookmarks.filter(|b| b.remote() == "{ORIGIN}")'
    '.map(|b| b.name()).join(" ")'
)


def _bookmarked_on_origin(matcher: str) -> str:
    return f'remote_bookmarks({matcher}, remote=exact:"{ORIGIN}")'


class RevisionUnresolvableError(ChangeRequiredError):
    def __init__(self, revision: str, reason: str) -> None:
        super().__init__(
            f"the revision {revision!r} does not name one commit: {reason}"
        )


class JjFailedError(ChangeRequiredError):
    def __init__(self, argv: Sequence[str], reason: str) -> None:
        self.reason = reason
        super().__init__(f"jj {' '.join(argv)} failed: {reason}")


class JjTimedOutError(JjFailedError):
    def __init__(self, argv: Sequence[str], timeout: timedelta) -> None:
        super().__init__(
            argv, f"no answer within {int(timeout.total_seconds())}s"
        )


class RemoteUnreachableError(TransientRefusalError):
    def __init__(self, argv: Sequence[str], reason: str) -> None:
        super().__init__(
            f"jj {' '.join(argv)} could not reach {ORIGIN}: {reason}"
        )


class RemoteRefusedError(ChangeRequiredError):
    def __init__(self, argv: Sequence[str], reason: str) -> None:
        super().__init__(
            f"jj {' '.join(argv)} reached {ORIGIN}, which refused it: {reason}"
        )


class PartialPushError(TransientRefusalError):
    def __init__(self, pushed: Sequence[ExperimentBranch]) -> None:
        self.pushed = tuple(pushed)
        super().__init__(
            "the push reached origin only in part; pushed: "
            + ", ".join(branch.name for branch in self.pushed)
        )


class AttemptUnreadableError(ChangeRequiredError):
    def __init__(self, branch: str, reason: str) -> None:
        super().__init__(f"the attempt {branch} cannot be read: {reason}")


@dataclasses.dataclass(frozen=True)
class AttemptCommit:
    branch: ExperimentBranch
    base: str
    tree_from: str
    workflow: str
    record: ExperimentRecord

    @property
    def title(self) -> str:
        return (
            f"CI experiment {self.branch.slug} / {self.branch.arm} / attempt "
            f"{self.branch.attempt}"
        )

    @property
    def workspace_name(self) -> str:
        return (
            f"ci-experiment-{self.branch.slug}-{self.branch.arm}-"
            f"{self.branch.attempt}"
        )


class Revisions(Protocol):
    def origin(self) -> GitHubRepository: ...
    def resolve(self, revision: str) -> str: ...
    def file_at(self, revision: str, path: str) -> str | None: ...
    def workflows_at(self, revision: str) -> dict[str, str]: ...
    def harness_at(self, revision: str) -> dict[str, str]: ...
    def is_on_main(self, revision: str) -> bool: ...
    def descends_from(self, revision: str, ancestor: str) -> bool: ...
    def paths_changed(self, base: str, revision: str) -> list[str]: ...


class AttemptBranches(Protocol):
    def history(self, slug: str, arm: Arm) -> PushedAttempts: ...
    def push_attempts(self, attempts: Sequence[AttemptCommit]) -> None: ...


class JjExperimentRepository:
    def __init__(
        self,
        root: Path,
        *,
        scratch: Path | None = None,
        remote_timeout: timedelta = REMOTE_TIMEOUT,
    ) -> None:
        self._root = root
        self._scratch = scratch
        self._remote_timeout = remote_timeout

    def origin(self) -> GitHubRepository:
        for line in self._jj("git", "remote", "list").splitlines():
            name, _, url = line.partition(" ")
            if name == ORIGIN:
                return GitHubRepository.from_remote_url(url.strip())
        raise JjFailedError(["git", "remote", "list"], "no origin remote")

    def resolve(self, revision: str) -> str:
        try:
            listed = self._jj(
                "log", "--no-graph", "-r", revision, "-T", 'commit_id ++ "\\n"'
            )
        except JjFailedError as failure:
            raise RevisionUnresolvableError(revision, str(failure)) from failure
        commits = listed.split()
        if len(commits) != 1:
            raise RevisionUnresolvableError(
                revision, f"it names {len(commits)} commits"
            )
        return commits[0]

    def file_at(self, revision: str, path: str) -> str | None:
        commit = self.resolve(revision)
        if path not in self._files_at(commit, path):
            return None
        return self._show(commit, path)

    def workflows_at(self, revision: str) -> dict[str, str]:
        return self._directory_at(
            revision, WORKFLOWS_DIRECTORY, (".yml", ".yaml")
        )

    def harness_at(self, revision: str) -> dict[str, str]:
        return self._directory_at(revision, HARNESS_DIRECTORY, (".py",))

    def is_on_main(self, revision: str) -> bool:
        commit = self.resolve(revision)
        return self._is_non_empty(f"{commit} & ::{MAIN_AT_ORIGIN}")

    def descends_from(self, revision: str, ancestor: str) -> bool:
        commit = self.resolve(revision)
        return self._is_non_empty(f"{self.resolve(ancestor)} & ::{commit}")

    def paths_changed(self, base: str, revision: str) -> list[str]:
        changed = self._jj(
            "diff",
            "--from",
            self.resolve(base),
            "--to",
            self.resolve(revision),
            "--name-only",
        )
        return changed.splitlines()

    def history(self, slug: str, arm: Arm) -> PushedAttempts:
        self._fetch(f"{EXPERIMENT_BRANCH_ROOT}{slug}/*")
        return self.local_history(slug, arm)

    def local_history(self, slug: str, arm: Arm) -> PushedAttempts:
        arm_root = PurePosixPath(EXPERIMENT_BRANCH_ROOT, slug, arm)
        listed = self._jj(
            "log",
            "--no-graph",
            "-r",
            _bookmarked_on_origin(f'glob:"{arm_root}/*"'),
            "-T",
            "commit_id ++ "
            f'"{_FIELD_SEPARATOR}" ++ {_ATTEMPT_NAMES_ON_ORIGIN} ++ '
            f'"{_FIELD_SEPARATOR}" ++ '
            f'committer.timestamp().utc().format("{_PUSHED_AT_FORMAT}") '
            '++ "\\n"',
        )
        attempts = [
            attempt
            for listing in listed.splitlines()
            for attempt in self._attempts_listed(listing, arm_root)
        ]
        return PushedAttempts(
            tuple(sorted(attempts, key=lambda pushed: pushed.branch.attempt))
        )

    def push_attempts(self, attempts: Sequence[AttemptCommit]) -> None:
        commits = {
            attempt.branch: self._attempt_commit(attempt)
            for attempt in attempts
        }
        self._leave_attempt_bookmarks_to_origin(commits)
        named = [
            argument
            for branch, commit in commits.items()
            for argument in ("--named", f"{branch.name}={commit}")
        ]
        try:
            self._jj_remote("git", "push", "--remote", ORIGIN, *named)
        except RemoteUnreachableError, RemoteRefusedError:
            self._settle_a_failed_push(commits)
            raise
        finally:
            self._leave_attempt_bookmarks_to_origin(commits)

    def _settle_a_failed_push(
        self, commits: dict[ExperimentBranch, str]
    ) -> None:
        with contextlib.suppress(ExperimentRefusedError):
            self._fetch(*(branch.name for branch in commits))
        pushed = [branch for branch in commits if self._is_on_origin(branch)]
        unpushed = {
            branch: commit
            for branch, commit in commits.items()
            if branch not in pushed
        }
        self._leave_attempt_bookmarks_to_origin(unpushed)
        for commit in unpushed.values():
            self._jj("abandon", commit)
        if pushed:
            raise PartialPushError(pushed)

    def _is_on_origin(self, branch: ExperimentBranch) -> bool:
        return self._is_non_empty(
            _bookmarked_on_origin(f'exact:"{branch.name}"')
        )

    def _leave_attempt_bookmarks_to_origin(
        self, commits: dict[ExperimentBranch, str]
    ) -> None:
        for branch in commits:
            if self._is_non_empty(f'bookmarks(exact:"{branch.name}")'):
                self._jj("bookmark", "forget", f"exact:{branch.name}")

    def _attempt_commit(self, attempt: AttemptCommit) -> str:
        with self._temporary_workspace(attempt) as workspace:
            tree_from = self.resolve(attempt.tree_from)
            self._jj("restore", "--from", tree_from, cwd=workspace)
            workflow = workspace / EXPERIMENT_WORKFLOW_PATH
            workflow.parent.mkdir(parents=True, exist_ok=True)
            workflow.write_text(attempt.workflow)
            self._jj(
                "describe",
                "-m",
                attempt.record.describing(attempt.title),
                cwd=workspace,
            )
            return self._jj(
                "log", "--no-graph", "-r", "@", "-T", "commit_id", cwd=workspace
            )

    @contextlib.contextmanager
    def _temporary_workspace(self, attempt: AttemptCommit) -> Iterator[Path]:
        name = attempt.workspace_name
        if name in self._workspace_names():
            self._jj("workspace", "forget", name)
        directory = Path(tempfile.mkdtemp(prefix=f"{name}-", dir=self._scratch))
        workspace = directory / "workspace"
        added = False
        try:
            self._jj(
                "workspace",
                "add",
                "--name",
                name,
                "--revision",
                attempt.base,
                str(workspace),
            )
            added = True
            yield workspace
        finally:
            if added:
                self._jj("workspace", "forget", name)
            shutil.rmtree(directory, ignore_errors=True)

    def _workspace_names(self) -> list[str]:
        return self._jj("workspace", "list", "-T", 'name ++ "\\n"').split()

    def _attempts_listed(
        self, listing: str, arm_root: PurePosixPath
    ) -> Iterator[PushedAttempt]:
        commit, names_on_origin, moment = listing.split(_FIELD_SEPARATOR)
        pushed_at = datetime.fromisoformat(moment)
        for name in names_on_origin.split():
            if PurePosixPath(name).parent == arm_root:
                yield self._pushed_attempt(name, commit, pushed_at)

    def _pushed_attempt(
        self, name: str, commit: str, pushed_at: datetime
    ) -> PushedAttempt:
        branch = ExperimentBranch.parse(name)
        record = ExperimentRecord.from_description(
            self._jj("log", "--no-graph", "-r", commit, "-T", "description")
        )
        if record is None:
            raise AttemptUnreadableError(name, "its commit has no record")
        workflow = self.file_at(commit, EXPERIMENT_WORKFLOW_PATH)
        if workflow is None:
            raise AttemptUnreadableError(name, "its commit has no workflow")
        try:
            pushed = Workflow.load(workflow)
            plan = ExperimentRunPlan.of(pushed)
        except (UnreadableWorkflowError, ChangeRequiredError) as error:
            raise AttemptUnreadableError(name, str(error)) from error
        try:
            return PushedAttempt(
                branch=branch,
                commit=commit,
                plan=plan,
                record=record,
                pushed_at=pushed_at,
                cache_policy=cache_policy_of(pushed),
                continues_past_a_failed_task=continues_past_a_failed_task(
                    pushed
                ),
            )
        except ReRunOutsideItsAttemptError as error:
            raise AttemptUnreadableError(name, str(error)) from error

    def _directory_at(
        self, revision: str, directory: str, suffixes: tuple[str, ...]
    ) -> dict[str, str]:
        commit = self.resolve(revision)
        return {
            PurePosixPath(path).name: self._show(commit, path)
            for path in self._files_at(commit, directory)
            if PurePosixPath(path).parent == PurePosixPath(directory)
            and path.endswith(suffixes)
        }

    def _files_at(self, commit: str, path: str) -> list[str]:
        return self._jj(
            "file", "list", "-r", commit, f'root:"{path}"'
        ).splitlines()

    def _show(self, commit: str, path: str) -> str:
        return self._jj(
            "file", "show", "-r", commit, f'root-file:"{path}"', strip=False
        )

    def _is_non_empty(self, revset: str) -> bool:
        return bool(
            self._jj("log", "--no-graph", "-r", revset, "-T", "commit_id")
        )

    def _fetch(self, *patterns: str) -> None:
        branches = [
            argument
            for pattern in patterns
            for argument in ("--branch", pattern)
        ]
        self._jj_remote("git", "fetch", "--remote", ORIGIN, *branches)

    def _jj_remote(self, *argv: str) -> None:
        try:
            self._jj(*argv, timeout=self._remote_timeout)
        except JjTimedOutError as timed_out:
            raise RemoteUnreachableError(argv, timed_out.reason) from timed_out
        except JjFailedError as failure:
            if _UNREACHABLE.search(failure.reason):
                raise RemoteUnreachableError(argv, failure.reason) from failure
            raise RemoteRefusedError(argv, failure.reason) from failure

    def _jj(
        self,
        *argv: str,
        cwd: Path | None = None,
        strip: bool = True,
        timeout: timedelta = LOCAL_TIMEOUT,
    ) -> str:
        try:
            completed = subprocess.run(
                ["jj", "--color=never", *argv],
                cwd=cwd or self._root,
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout.total_seconds(),
            )
        except subprocess.CalledProcessError as error:
            raise JjFailedError(argv, (error.stderr or "").strip()) from error
        except subprocess.TimeoutExpired as error:
            raise JjTimedOutError(argv, timeout) from error
        except OSError as error:
            raise JjFailedError(
                argv, f"install jj on PATH ({error})"
            ) from error
        return completed.stdout.strip() if strip else completed.stdout
