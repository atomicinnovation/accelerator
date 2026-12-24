"""What a `git push --porcelain` said about each ref it tried to update."""

import re
from dataclasses import dataclass
from enum import Enum, auto
from typing import Self

MAIN_BRANCH_REF = "refs/heads/main"

_REF_STATUS = re.compile(
    r"^(?P<flag>[ +\-*!=])\t(?P<source>[^\t]*):(?P<destination>[^\t]+)"
    r"\t(?P<summary>.*)$"
)
_REJECTION = re.compile(
    r"^\[(?P<by>rejected|remote rejected)\] \((?P<why>.*)\)$"
)
_UNREPORTED = "[remote failure]"
_MAIN_BEHIND_THE_REMOTE = ("fetch first", "non-fast-forward")
_HELD_BACK_BY_AN_ATOMIC_PUSH = "atomic push failed"
_REF_UPDATE_FAILURES = (
    "atomic transaction failed",
    "failed to update ref",
    "incorrect old value provided",
)
_MAIN_LOCK_FAILED = f"cannot lock ref '{MAIN_BRANCH_REF}'"
_FAILED_WITH_THE_REMOTES_TRANSACTION = (
    "atomic push failure",
    "atomic transaction failed",
)


class PushVerdict(Enum):
    ACCEPTED = auto()
    REFUSED = auto()
    OUTCOME_UNKNOWN = auto()
    MAIN_MOVED = auto()
    MAIN_MAY_HAVE_MOVED = auto()


@dataclass(frozen=True, slots=True)
class Updated:
    pass


@dataclass(frozen=True, slots=True)
class Rejection:
    by_remote: bool
    reason: str


@dataclass(frozen=True, slots=True)
class Unreported:
    pass


@dataclass(frozen=True, slots=True)
class RefStatus:
    destination: str
    summary: str
    outcome: Updated | Rejection | Unreported

    @classmethod
    def read(cls, line: str) -> Self | None:
        matched = _REF_STATUS.match(line)
        if matched is None:
            return None
        summary = matched["summary"]
        return cls(
            destination=matched["destination"],
            summary=summary,
            outcome=_outcome(matched["flag"], summary),
        )


def _outcome(flag: str, summary: str) -> Updated | Rejection | Unreported:
    if flag != "!":
        return Updated()
    if summary.startswith(_UNREPORTED):
        return Unreported()
    rejected = _REJECTION.match(summary)
    if rejected is None:
        return Rejection(by_remote=False, reason=f"unrecognised: {summary}")
    return Rejection(
        by_remote=rejected["by"] == "remote rejected", reason=rejected["why"]
    )


@dataclass(frozen=True, slots=True)
class PushReport:
    statuses: tuple[RefStatus, ...]
    exited: int
    tag_ref: str

    @classmethod
    def of(cls, porcelain: str, exited: int, tag_ref: str) -> Self:
        read = (RefStatus.read(line) for line in porcelain.splitlines())
        return cls(
            statuses=tuple(status for status in read if status is not None),
            exited=exited,
            tag_ref=tag_ref,
        )

    @property
    def rejections(self) -> tuple[RefStatus, ...]:
        return tuple(
            status
            for status in self.statuses
            if isinstance(status.outcome, Rejection)
        )

    @property
    def verdict(self) -> PushVerdict:
        if self._outcome_unknown:
            return PushVerdict.OUTCOME_UNKNOWN
        if self._main_moved:
            return PushVerdict.MAIN_MOVED
        if self._main_may_have_moved:
            return PushVerdict.MAIN_MAY_HAVE_MOVED
        if self.rejections:
            return PushVerdict.REFUSED
        if self.exited == 0 and self._updated({MAIN_BRANCH_REF, self.tag_ref}):
            return PushVerdict.ACCEPTED
        return PushVerdict.OUTCOME_UNKNOWN

    @property
    def _outcome_unknown(self) -> bool:
        failed_silently = self.exited != 0 and not self.rejections
        partly_updated = bool(self.rejections) and self._any_updated
        return self._any_unreported or failed_silently or partly_updated

    @property
    def _main_moved(self) -> bool:
        main, companions = self._mains_rejection_and_its_companions
        return (
            main is not None
            and not main.by_remote
            and main.reason in _MAIN_BEHIND_THE_REMOTE
            and all(
                companion.reason == _HELD_BACK_BY_AN_ATOMIC_PUSH
                for companion in companions
            )
        )

    @property
    def _main_may_have_moved(self) -> bool:
        main, companions = self._mains_rejection_and_its_companions
        return (
            main is not None
            and main.by_remote
            and _is_a_ref_update_failure_on_main(main.reason)
            and all(
                _failed_with_mains_update(companion, main)
                for companion in companions
            )
        )

    @property
    def _mains_rejection_and_its_companions(
        self,
    ) -> tuple[Rejection | None, tuple[Rejection, ...]]:
        main = None
        companions = []
        for status in self.statuses:
            if not isinstance(status.outcome, Rejection):
                continue
            if status.destination == MAIN_BRANCH_REF:
                main = status.outcome
            else:
                companions.append(status.outcome)
        return main, tuple(companions)

    @property
    def _any_unreported(self) -> bool:
        return any(isinstance(s.outcome, Unreported) for s in self.statuses)

    @property
    def _any_updated(self) -> bool:
        return any(isinstance(s.outcome, Updated) for s in self.statuses)

    def _updated(self, refs: set[str]) -> bool:
        return refs <= {
            status.destination
            for status in self.statuses
            if isinstance(status.outcome, Updated)
        }


def _is_a_ref_update_failure_on_main(reason: str) -> bool:
    return reason in _REF_UPDATE_FAILURES or reason.startswith(
        _MAIN_LOCK_FAILED
    )


def _failed_with_mains_update(companion: Rejection, main: Rejection) -> bool:
    if not companion.by_remote:
        return companion.reason == _HELD_BACK_BY_AN_ATOMIC_PUSH
    return companion.reason in (
        *_FAILED_WITH_THE_REMOTES_TRANSACTION,
        main.reason,
    )
