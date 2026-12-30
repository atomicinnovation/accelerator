import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum, unique
from pathlib import PurePosixPath
from typing import Final, assert_never

from tasks.shared.baseline_coverage.commit_history import CommitHistory
from tasks.shared.baseline_coverage.errors import UnreadableNamedCommitError
from tasks.shared.baseline_coverage.runs import RunStandings
from tasks.shared.baseline_coverage.test_layouts import (
    LaneWithoutLayout,
    TestFile,
    TestFileLookup,
    TestFileNotLocatable,
    TestLayouts,
    UnfitTestIdentity,
)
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

    def contradicts(self, other: NamedCommit) -> bool:
        return self.reference == other.reference and (
            self.kind,
            self.commit,
        ) != (other.kind, other.commit)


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


def _conflict_with_a_record(
    argument: NamedCommit, recorded: NamedCommit, entry: str
) -> UnreadableNamedCommitError:
    return UnreadableNamedCommitError(
        f"--{argument.kind} {argument.reference.text}={argument.commit} "
        f"conflicts with the experiment ledger's record {entry!r}, which "
        f"names it {recorded.kind} at {recorded.commit}; drop the argument, "
        f"or correct the record"
    )


def named_commits_of(
    arguments: Sequence[NamedCommit], recorded: Sequence[NamedCommit]
) -> tuple[NamedCommit, ...]:
    claimed = {argument.reference for argument in arguments}
    for record in recorded:
        if not isinstance(record.origin, FromRecord):
            continue
        for argument in arguments:
            if argument.contradicts(record):
                raise _conflict_with_a_record(
                    argument, record, record.origin.entry
                )
    return (
        *arguments,
        *(record for record in recorded if record.reference not in claimed),
    )


@unique
class NamedCommitRule(StrEnum):
    HELD_BY_THE_CHECKOUT = "held by the checkout"
    HELD_BEYOND_THE_COUNTED_RUNS = "held beyond the counted runs"
    AFTER_THE_BASELINE = "after the baseline"
    REACHED_BY_A_COUNTED_RUN = "reached by a counted run"
    NO_CI_CHANGE = "no CI change"
    CHANGES_THE_TEST_FILE = "changes the test file"


@unique
class NamedCommitVerdict(StrEnum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NOT_APPLIED = "not applied"


@dataclass(frozen=True, slots=True)
class BrokenRule:
    rule: NamedCommitRule
    reason: str


_BROKEN_UNTIL_A_COUNTED_RUN_REACHES_IT: Final = frozenset(
    {
        NamedCommitRule.HELD_BEYOND_THE_COUNTED_RUNS,
        NamedCommitRule.REACHED_BY_A_COUNTED_RUN,
    }
)


def verdict_of(
    broken: BrokenRule | None, origin: NamedCommitOrigin
) -> NamedCommitVerdict:
    if broken is None:
        return NamedCommitVerdict.ACCEPTED
    if (
        isinstance(origin, FromRecord)
        and broken.rule in _BROKEN_UNTIL_A_COUNTED_RUN_REACHES_IT
    ):
        return NamedCommitVerdict.NOT_APPLIED
    return NamedCommitVerdict.REJECTED


@dataclass(frozen=True, slots=True)
class NamedCommitJudgement:
    named: NamedCommit
    verdict: NamedCommitVerdict
    broken: BrokenRule | None

    @property
    def reason(self) -> str | None:
        if self.verdict is NamedCommitVerdict.NOT_APPLIED:
            return "no counted run contains the recorded commit yet"
        return None if self.broken is None else self.broken.reason


def _not_changing_the_test_file(reason: str) -> BrokenRule:
    return BrokenRule(NamedCommitRule.CHANGES_THE_TEST_FILE, reason)


def _test_file_rule(
    lookup: TestFileLookup, changed: Sequence[str]
) -> BrokenRule | None:
    match lookup:
        case LaneWithoutLayout(lane=lane):
            return _not_changing_the_test_file(
                f"{lane} has an unknown test layout, so no commit can be "
                f"shown to change the reference's test file; give the "
                f"lane a test layout before recording its references"
            )
        case UnfitTestIdentity(layout=layout, lane=lane, reason=reason):
            return _not_changing_the_test_file(
                f"the reference's identity does not fit the {layout} "
                f"layout of {lane}: {reason}; correct the record"
            )
        case TestFileNotLocatable(layout=layout, lane=lane, reason=reason):
            return _not_changing_the_test_file(
                f"the {layout} layout of {lane} cannot locate the "
                f"reference's test file in the tree of the recorded commit's "
                f"parent: {reason}; record the commit that removed or renamed "
                f"the test, whose parent still holds the test"
            )
        case TestFile(path=path) if path not in changed:
            return _not_changing_the_test_file(
                f"the recorded commit does not change {path}, the "
                f"reference's test file; record the commit that removed or "
                f"renamed the test"
            )
        case TestFile():
            return None
        case _:
            assert_never(lookup)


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
    test_layouts: TestLayouts

    def judgement(self, named: NamedCommit) -> NamedCommitJudgement:
        broken = self.broken_rule(named)
        return NamedCommitJudgement(
            named, verdict_of(broken, named.origin), broken
        )

    def broken_rule(self, named: NamedCommit) -> BrokenRule | None:
        commit = named.commit
        if not self.history.has_commit(commit):
            return BrokenRule(
                self._rule_for_a_commit_not_held(),
                "the checkout does not hold the named commit; fetch it, or "
                "name a checkout that holds it with --checkout",
            )
        if self.history.is_ancestor(commit, self.baseline_commit):
            return BrokenRule(
                NamedCommitRule.AFTER_THE_BASELINE,
                "the baseline commit already contains the named commit; name "
                "the commit after the baseline that changed the test",
            )
        if not self._reaching(commit, self.counted):
            return BrokenRule(
                NamedCommitRule.REACHED_BY_A_COUNTED_RUN,
                self._why_no_counted_run_reaches(commit),
            )
        changed = self.history.changed_paths(commit)
        if ci_paths := _ci_paths_among(changed):
            return BrokenRule(
                NamedCommitRule.NO_CI_CHANGE,
                f"the named commit is a CI change: it changes "
                f"{', '.join(ci_paths)}; record a gate change instead",
            )
        if not isinstance(named.origin, FromRecord):
            return None
        return _test_file_rule(
            self.test_layouts.lookup(named.reference, commit), changed
        )

    def _rule_for_a_commit_not_held(self) -> NamedCommitRule:
        if all(self.history.has_commit(run.head_sha) for run in self.counted):
            return NamedCommitRule.HELD_BEYOND_THE_COUNTED_RUNS
        return NamedCommitRule.HELD_BY_THE_CHECKOUT

    def _why_no_counted_run_reaches(self, commit: str) -> str:
        reaching = self._reaching(commit, self.not_counted)
        if not reaching:
            return (
                "no run in the set contains the named commit; name a later "
                "run with --run"
            )
        runs = ", ".join(attempt_id_of(run) for run in reaching)
        return (
            f"only runs that do not count contain the named commit: {runs}; "
            f"name a later run that counts with --run"
        )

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
    test_layouts: TestLayouts,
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
        test_layouts=test_layouts,
    )
    return tuple(judge.judgement(commit) for commit in named)
