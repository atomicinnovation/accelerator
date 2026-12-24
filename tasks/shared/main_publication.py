"""Publishing the built commit and its release tag onto `main`."""

import re
from dataclasses import dataclass
from typing import Protocol, Self, assert_never

from .push_report import PushReport, PushVerdict

RELEASE_TAG = re.compile(r"v[0-9A-Za-z.+-]+")


@dataclass(frozen=True, slots=True)
class BuiltCommit:
    sha: str
    parent: str
    tag: str

    def __post_init__(self) -> None:
        if not RELEASE_TAG.fullmatch(self.tag):
            raise ValueError(f"not a release tag: {self.tag!r}")


@dataclass(frozen=True, slots=True)
class MainUpdate:
    commit: str
    based_on: str
    merges: bool

    @classmethod
    def fast_forward_to(cls, built: BuiltCommit) -> Self:
        return cls(commit=built.sha, based_on=built.parent, merges=False)


class CheckoutCommandError(RuntimeError):
    pass


class MainCheckout(Protocol):
    """The release job's checkout, as publishing onto `main` uses it.

    Every method raises only `CheckoutCommandError` when git fails.
    """

    def push(self, update: MainUpdate, tag: str) -> PushReport: ...


@dataclass(frozen=True, slots=True)
class PublishedMain:
    update: MainUpdate

    @property
    def tip(self) -> str:
        return self.update.commit

    @property
    def merged(self) -> bool:
        return self.update.merges


class MainPublicationError(RuntimeError):
    """Finalise stopped before creating any release."""


class PushRefusedError(MainPublicationError):
    def __init__(self, report: PushReport) -> None:
        self.report = report
        rejected = "; ".join(
            f"{status.destination} {status.summary}"
            for status in report.rejections
        )
        super().__init__(
            f"the push was refused: {rejected}; nothing was pushed and no "
            "release was created"
        )


class PushOutcomeUnknownError(MainPublicationError):
    def __init__(self, report: PushReport, built: BuiltCommit) -> None:
        self.report = report
        self.built = built
        super().__init__(
            f"git push exited {report.exited} without a definite status "
            f"for every ref, so whether main and {built.tag} reached the "
            "remote is unknown. git's error above says why: an "
            "authentication or connection failure before transfer means "
            "nothing was published, so re-run. If the remote holds "
            f"{built.tag}, do not re-run: no task creates a release for an "
            "existing tag, so a maintainer creates it by hand"
        )


def publish_onto_main(
    checkout: MainCheckout, built: BuiltCommit
) -> PublishedMain:
    update = MainUpdate.fast_forward_to(built)
    report = checkout.push(update, built.tag)
    verdict = report.verdict
    match verdict:
        case PushVerdict.ACCEPTED:
            return PublishedMain(update=update)
        case PushVerdict.REFUSED:
            raise PushRefusedError(report)
        case PushVerdict.OUTCOME_UNKNOWN:
            raise PushOutcomeUnknownError(report, built)
        case _:
            assert_never(verdict)
