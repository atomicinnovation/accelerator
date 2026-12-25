"""Publishing the built commit and its release tag onto `main`."""

import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol, Self, assert_never

from .push_report import MAIN_BRANCH_REF, PushReport, PushVerdict

RELEASE_TAG = re.compile(r"v[0-9A-Za-z.+-]+")
MAXIMUM_PUSHES = 4

_NOTHING_PUSHED = "nothing was pushed and no release was created"
_CREATED_BY_HAND = (
    "no task creates a release for an existing tag, so a maintainer creates "
    "it by hand"
)
_RECOVERY = (
    'see "Recovering a release finalise left unfinished" in tasks/README.md'
)
_POST_STABLE_SKIPPED = (
    "a stable release also skipped its post-stable prerelease, which the "
    "next push to main cuts"
)


@dataclass(frozen=True, slots=True)
class BuiltCommit:
    sha: str
    parent: str
    tag: str

    def __post_init__(self) -> None:
        if not RELEASE_TAG.fullmatch(self.tag):
            raise ValueError(f"not a release tag: {self.tag!r}")

    @property
    def merge_message(self) -> str:
        return f"Merge {self.tag} into main [skip ci]"


@dataclass(frozen=True, slots=True)
class MainUpdate:
    commit: str
    based_on: str
    merges: bool

    @classmethod
    def fast_forward_to(cls, built: BuiltCommit) -> Self:
        return cls(commit=built.sha, based_on=built.parent, merges=False)


@dataclass(frozen=True, slots=True)
class FrozenFiles:
    paths: tuple[str, ...]
    why: str


@dataclass(frozen=True, slots=True)
class ReleaseKind:
    frozen: FrozenFiles | None


@dataclass(frozen=True, slots=True)
class Merged:
    commit: str


@dataclass(frozen=True, slots=True)
class Conflicted:
    paths: tuple[str, ...]


class CheckoutCommandError(RuntimeError):
    pass


class LocalBranch(Protocol):
    def fast_forward_to(self, commit: str) -> None: ...


class MainCheckout(Protocol):
    """The release job's checkout, as publishing onto `main` uses it.

    Every method raises only `CheckoutCommandError` when git fails.
    """

    def push(self, update: MainUpdate, tag: str) -> PushReport: ...

    def fetch_main(self) -> str: ...

    def contains(self, tip: str, commit: str) -> bool: ...

    def files_changed(
        self, base: str, tip: str, paths: tuple[str, ...]
    ) -> tuple[str, ...]: ...

    def merge_onto(
        self, tip: str, commit: str, message: str
    ) -> Merged | Conflicted: ...


class LocalCheckoutNotAdvancedError(RuntimeError):
    def __init__(self, tip: str) -> None:
        self.tip = tip
        super().__init__(
            f"the release is published and main is at {tip}; only this "
            "checkout could not fast-forward to it — do not re-run the "
            f"release; {_POST_STABLE_SKIPPED}"
        )


@dataclass(frozen=True, slots=True)
class PublishedMain:
    update: MainUpdate

    @property
    def tip(self) -> str:
        return self.update.commit

    @property
    def merged(self) -> bool:
        return self.update.merges

    def settle(self, branch: LocalBranch) -> None:
        if not self.merged:
            return
        with _translating(LocalCheckoutNotAdvancedError(self.tip)):
            branch.fast_forward_to(self.tip)


class ReleaseNotPublishedError(RuntimeError):
    def __init__(self, tip: str, tag: str) -> None:
        self.tip = tip
        self.tag = tag
        super().__init__(
            f"main is at {tip} and {tag} is published, but its release was "
            "not created or is still a draft; do not re-run the release: "
            f"{_CREATED_BY_HAND}; {_POST_STABLE_SKIPPED}; {_RECOVERY}"
        )


@contextmanager
def reporting_an_unfinished_release(
    published: PublishedMain, tag: str
) -> Iterator[None]:
    try:
        yield
    except Exception as cause:
        raise ReleaseNotPublishedError(published.tip, tag) from cause


class MainPublicationError(RuntimeError):
    """Finalise stopped before creating any release."""


class PushRefusedError(MainPublicationError):
    def __init__(
        self, report: PushReport, main_unmoved_at: str | None = None
    ) -> None:
        self.report = report
        self.main_unmoved_at = main_unmoved_at
        rejected = "; ".join(
            f"{status.destination} {status.summary}"
            for status in report.rejections
        )
        unmoved = (
            f"; a fetch found main still at {main_unmoved_at}, so main did "
            "not move"
            if main_unmoved_at
            else ""
        )
        super().__init__(
            f"the push was refused: {rejected}{unmoved}; {_NOTHING_PUSHED}"
        )


class PushOutcomeUnknownError(MainPublicationError):
    def __init__(
        self, report: PushReport, built: BuiltCommit, update: MainUpdate
    ) -> None:
        self.report = report
        self.built = built
        self.update = update
        super().__init__(
            f"git push exited {report.exited} without a definite status "
            f"for every ref, so whether main at {update.commit} and "
            f"{built.tag} reached the remote is unknown. git's error above "
            "says why: an authentication or connection failure before "
            "transfer means nothing was published, so re-run. Check with "
            f"`git ls-remote origin {MAIN_BRANCH_REF} refs/tags/{built.tag}`. "
            f"If the remote holds {built.tag}, do not re-run: "
            f"{_CREATED_BY_HAND}; {_RECOVERY}"
        )


class MainKeptMovingError(MainPublicationError):
    def __init__(self, built: BuiltCommit, pushes: int) -> None:
        self.built = built
        self.pushes = pushes
        super().__init__(
            f"main kept moving: {pushes} pushes of {built.tag} were rejected "
            f"because main had moved on; {_NOTHING_PUSHED}"
        )


class MainChangedAFrozenFileError(MainPublicationError):
    def __init__(
        self,
        built: BuiltCommit,
        tip: str,
        files: tuple[str, ...],
        frozen: FrozenFiles,
    ) -> None:
        self.built = built
        self.tip = tip
        self.files = files
        self.frozen = frozen
        super().__init__(
            f"{', '.join(files)} changed on main (now {tip}) after "
            f"{built.tag} was prepared from {built.parent}: {frozen.why}; "
            f"{_NOTHING_PUSHED}; re-run the release"
        )


class MainHistoryRewrittenError(MainPublicationError):
    def __init__(self, built: BuiltCommit, based_on: str, tip: str) -> None:
        self.built = built
        self.based_on = based_on
        self.tip = tip
        super().__init__(
            f"main at {tip} no longer contains {based_on}, which "
            f"{built.tag} was built on; main's history was rewritten, so "
            f"{_NOTHING_PUSHED}"
        )


class MainAlreadyHoldsTheBuiltCommitError(MainPublicationError):
    def __init__(self, built: BuiltCommit, tip: str) -> None:
        self.built = built
        self.tip = tip
        super().__init__(
            f"main at {tip} already contains {built.tag}'s commit "
            f"{built.sha}, although git reported the push rejected; main "
            "and the tag are published but no release was created. Do not "
            f"re-run: {_CREATED_BY_HAND}; {_RECOVERY}"
        )


class MainCouldNotBeFetchedError(MainPublicationError):
    def __init__(self, built: BuiltCommit) -> None:
        self.built = built
        super().__init__(
            f"main could not be fetched after the push of {built.tag} was "
            f"rejected; {_NOTHING_PUSHED}"
        )


class BuiltCommitConflictsWithMainError(MainPublicationError):
    def __init__(
        self, built: BuiltCommit, tip: str, paths: tuple[str, ...]
    ) -> None:
        self.built = built
        self.tip = tip
        self.paths = paths
        super().__init__(
            f"{built.tag} conflicts with main at {tip} in: "
            f"{', '.join(paths)}; {_NOTHING_PUSHED}"
        )


class GitFailedAfterARejectionError(MainPublicationError):
    def __init__(self, built: BuiltCommit, tip: str) -> None:
        self.built = built
        self.tip = tip
        super().__init__(
            f"git failed after the push of {built.tag} was rejected, with "
            f"main at {tip}; {_NOTHING_PUSHED}"
        )


def publish_onto_main(
    checkout: MainCheckout,
    built: BuiltCommit,
    kind: ReleaseKind,
    announce: Callable[[str], None],
) -> PublishedMain:
    update = MainUpdate.fast_forward_to(built)
    for push in range(1, MAXIMUM_PUSHES + 1):
        report = checkout.push(update, built.tag)
        verdict = report.verdict
        match verdict:
            case PushVerdict.ACCEPTED:
                return PublishedMain(update=update)
            case PushVerdict.REFUSED:
                raise PushRefusedError(report)
            case PushVerdict.OUTCOME_UNKNOWN:
                raise PushOutcomeUnknownError(report, built, update)
            case PushVerdict.MAIN_MOVED | PushVerdict.MAIN_MAY_HAVE_MOVED:
                tip = _confirm_main_moved(checkout, update, built, report)
            case _:
                assert_never(verdict)
        if push == MAXIMUM_PUSHES:
            raise MainKeptMovingError(built, pushes=push)
        _refuse_frozen_files_changed(checkout, built, tip, kind)
        announce(f"main moved; merging into {tip}")
        update = _merge_onto(checkout, tip, built)
    raise AssertionError


def _confirm_main_moved(
    checkout: MainCheckout,
    update: MainUpdate,
    built: BuiltCommit,
    report: PushReport,
) -> str:
    with _translating(MainCouldNotBeFetchedError(built)):
        tip = checkout.fetch_main()
    if tip == update.based_on:
        raise PushRefusedError(report, main_unmoved_at=tip)
    with _translating(GitFailedAfterARejectionError(built, tip)):
        holds_built = checkout.contains(tip, built.sha)
        descends = checkout.contains(tip, update.based_on)
    if holds_built:
        raise MainAlreadyHoldsTheBuiltCommitError(built, tip)
    if not descends:
        raise MainHistoryRewrittenError(built, update.based_on, tip)
    return tip


def _refuse_frozen_files_changed(
    checkout: MainCheckout, built: BuiltCommit, tip: str, kind: ReleaseKind
) -> None:
    if kind.frozen is None:
        return
    with _translating(GitFailedAfterARejectionError(built, tip)):
        changed = checkout.files_changed(built.parent, tip, kind.frozen.paths)
    if changed:
        raise MainChangedAFrozenFileError(built, tip, changed, kind.frozen)


def _merge_onto(
    checkout: MainCheckout, tip: str, built: BuiltCommit
) -> MainUpdate:
    with _translating(GitFailedAfterARejectionError(built, tip)):
        merged = checkout.merge_onto(tip, built.sha, built.merge_message)
    if isinstance(merged, Conflicted):
        raise BuiltCommitConflictsWithMainError(built, tip, merged.paths)
    return MainUpdate(commit=merged.commit, based_on=tip, merges=True)


@contextmanager
def _translating(failure: Exception) -> Iterator[None]:
    try:
        yield
    except CheckoutCommandError as cause:
        raise failure from cause
