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


class PushVerdict(Enum):
    ACCEPTED = auto()
    REFUSED = auto()
    OUTCOME_UNKNOWN = auto()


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
        if self._any_unreported or (self.exited != 0 and not self.rejections):
            return PushVerdict.OUTCOME_UNKNOWN
        if self.rejections:
            return PushVerdict.REFUSED
        if self.exited == 0 and self._updated({MAIN_BRANCH_REF, self.tag_ref}):
            return PushVerdict.ACCEPTED
        return PushVerdict.OUTCOME_UNKNOWN

    @property
    def _any_unreported(self) -> bool:
        return any(isinstance(s.outcome, Unreported) for s in self.statuses)

    def _updated(self, refs: set[str]) -> bool:
        return refs <= {
            status.destination
            for status in self.statuses
            if isinstance(status.outcome, Updated)
        }
