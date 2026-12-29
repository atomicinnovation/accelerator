import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum, unique
from pathlib import PurePosixPath
from typing import Final

from tasks.shared.baseline_coverage.commit_history import CommitHistory
from tasks.shared.baseline_coverage.errors import UnreadableNamedCommitError
from tasks.shared.baseline_coverage.runs import RunStandings
from tasks.shared.ci_timing.api_resources import COMMIT_SHA_PATTERN
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineInventory,
    CommitSha,
    TestReference,
    attempt_id_of,
)
from tasks.shared.ci_timing.errors import UnreadableTestReferenceError
from tasks.shared.ci_timing.record import CiRunRecord

_CI_DIRECTORIES: Final = frozenset({".github", "tasks"})
_CI_FILES: Final = frozenset({"mise.toml"})


@unique
class OrdinaryChange(StrEnum):
    REMOVED = "removed"
    RENAMED = "renamed"


@dataclass(frozen=True, slots=True)
class FromArgument:
    pass


@dataclass(frozen=True, slots=True)
class FromRecord:
    entry: str


type NamedCommitOrigin = FromArgument | FromRecord


@dataclass(frozen=True, slots=True)
class NamedCommit:
    kind: OrdinaryChange
    reference: TestReference
    commit: CommitSha
    origin: NamedCommitOrigin = field(default=FromArgument(), compare=False)


def named_commit(
    kind: OrdinaryChange, argument: str, inventory: BaselineInventory
) -> NamedCommit:
    def refuse(why: str) -> UnreadableNamedCommitError:
        return UnreadableNamedCommitError(
            f"--{kind} {argument!r} {why}; write --{kind} "
            f"'<leaf>|<os>|<identity>=<commit>', naming a baseline reference "
            f"and the full 40-character SHA of the commit that {kind} it"
        )

    text, separator, commit = argument.rpartition("=")
    if not separator:
        raise refuse("names no commit")
    if not re.fullmatch(COMMIT_SHA_PATTERN, commit):
        raise refuse(f"names {commit!r}, which is no full commit SHA")
    try:
        reference = TestReference.parse(text)
    except UnreadableTestReferenceError as error:
        raise refuse(f"names no readable reference: {error}") from error
    if reference not in {s.reference for s in inventory.references()}:
        raise refuse(
            f"names {text}, which the baseline inventory does not hold"
        )
    return NamedCommit(kind=kind, reference=reference, commit=commit)


@dataclass(frozen=True, slots=True)
class NamedCommitJudgement:
    named: NamedCommit
    accepted: bool
    reason: str | None


def _is_ci_path(path: str) -> bool:
    return path in _CI_FILES or PurePosixPath(path).parts[0] in _CI_DIRECTORIES


def _ci_paths_among(paths: Iterable[str]) -> tuple[str, ...]:
    return tuple(path for path in paths if _is_ci_path(path))


@dataclass(frozen=True, slots=True)
class _NamedCommitJudge:
    counted: tuple[CiRunRecord, ...]
    not_counted: tuple[CiRunRecord, ...]
    baseline_commit: CommitSha
    history: CommitHistory

    def judgement(self, named: NamedCommit) -> NamedCommitJudgement:
        reason = self._why_rejected(named.commit)
        return NamedCommitJudgement(
            named, accepted=reason is None, reason=reason
        )

    def _why_rejected(self, commit: str) -> str | None:
        if not self.history.has_commit(commit):
            return (
                "the checkout does not hold the named commit; fetch it, or "
                "name a checkout that holds it with --checkout"
            )
        if self.history.is_ancestor(commit, self.baseline_commit):
            return (
                "the baseline commit already contains the named commit; name "
                "the commit after the baseline that changed the test"
            )
        if not self._reaching(commit, self.counted):
            reaching = self._reaching(commit, self.not_counted)
            if not reaching:
                return (
                    "no run in the set contains the named commit; name a "
                    "later run with --run"
                )
            runs = ", ".join(attempt_id_of(run) for run in reaching)
            return (
                f"only runs that do not count contain the named commit: "
                f"{runs}; name a later run that counts with --run"
            )
        if ci_paths := _ci_paths_among(self.history.changed_paths(commit)):
            return (
                f"the named commit is a CI change: it changes "
                f"{', '.join(ci_paths)}; record a gate change instead"
            )
        return None

    def _reaching(
        self, commit: str, runs: Sequence[CiRunRecord]
    ) -> tuple[CiRunRecord, ...]:
        return tuple(
            run
            for run in runs
            if self.history.has_commit(run.head_sha)
            and self.history.is_ancestor(commit, run.head_sha)
        )


def judge_named_commits(
    named: Sequence[NamedCommit],
    standings: RunStandings,
    all_runs: Sequence[CiRunRecord],
    baseline_commit: CommitSha,
    history: CommitHistory,
) -> tuple[NamedCommitJudgement, ...]:
    counted = {
        attempt_id_of(run.record) for run in standings.counted_pipeline_runs
    }
    judge = _NamedCommitJudge(
        counted=tuple(run for run in all_runs if attempt_id_of(run) in counted),
        not_counted=tuple(
            run for run in all_runs if attempt_id_of(run) not in counted
        ),
        baseline_commit=baseline_commit,
        history=history,
    )
    return tuple(judge.judgement(commit) for commit in named)
