import dataclasses
from collections.abc import Sequence
from enum import StrEnum, unique
from typing import Self

from .annotations import Annotation, Severity
from .budget import BudgetLimit
from .guard import GuardRule

MAXIMUM_ANNOTATIONS = 10


@unique
class GateFault(StrEnum):
    COULD_NOT_READ_GITHUB = "the gate could not read the repository's Actions"
    MORE_REASONS = "GitHub keeps no more annotations for the gate"
    NO_VERDICT = "the gate did not run to a verdict"


@unique
class RetiredBudgetLimit(StrEnum):
    DAILY_MACOS_JOB_HOURS = "at most 4 macOS job-hours a day"


type ReasonMember = GuardRule | BudgetLimit | RetiredBudgetLimit | GateFault

_EARLIER_TEXTS: dict[ReasonMember, tuple[str, ...]] = {
    BudgetLimit.DAILY_RUNS: ("at most 24 experiment runs a day",),
}


@dataclasses.dataclass(frozen=True)
class GateReason:
    member: ReasonMember

    @classmethod
    def from_title(cls, title: str) -> Self | None:
        for vocabulary in _VOCABULARIES:
            if title in vocabulary.__members__:
                reason = cls(vocabulary[title])
                return None if reason.is_inferred_by_the_harness else reason
        return None

    @property
    def is_inferred_by_the_harness(self) -> bool:
        return self.member is GateFault.NO_VERDICT

    @property
    def title(self) -> str:
        return self.member.name

    @property
    def text(self) -> str:
        return self.member.value

    @property
    def is_transient(self) -> bool:
        return not isinstance(self.member, GuardRule)

    def detail_in(self, message: str) -> str:
        for text in (self.text, *_EARLIER_TEXTS.get(self.member, ())):
            if message.startswith(f"{text}: "):
                return message.removeprefix(f"{text}: ")
        return message

    def described(self, detail: str) -> str:
        return f"{self.title}: {detail}"

    def annotation(self, detail: str) -> Annotation:
        return Annotation(Severity.ERROR, self.title, f"{self.text}: {detail}")


_VOCABULARIES: tuple[type[ReasonMember], ...] = (
    GuardRule,
    BudgetLimit,
    RetiredBudgetLimit,
    GateFault,
)


def reason_annotations(
    reasons: Sequence[tuple[GateReason, str]],
) -> list[Annotation]:
    ordered = sorted(
        reasons, key=lambda reason: not isinstance(reason[0].member, GuardRule)
    )
    if len(ordered) > MAXIMUM_ANNOTATIONS:
        kept = MAXIMUM_ANNOTATIONS - 1
        ordered = [
            *ordered[:kept],
            (
                GateReason(GateFault.MORE_REASONS),
                f"{len(ordered) - kept} more reasons are not shown",
            ),
        ]
    return [reason.annotation(detail) for reason, detail in ordered]
