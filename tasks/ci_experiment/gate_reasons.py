import dataclasses
from collections.abc import Sequence
from enum import StrEnum, unique
from typing import Self

from .annotations import Annotation, Severity
from .guard import GuardRule

MAXIMUM_ANNOTATIONS = 10


@unique
class GateFault(StrEnum):
    MORE_REASONS = "GitHub keeps no more annotations for the gate"


type ReasonMember = GuardRule | GateFault


@dataclasses.dataclass(frozen=True)
class GateReason:
    member: ReasonMember

    @classmethod
    def from_title(cls, title: str) -> Self | None:
        for vocabulary in _VOCABULARIES:
            if title in vocabulary.__members__:
                return cls(vocabulary[title])
        return None

    @property
    def title(self) -> str:
        return self.member.name

    @property
    def text(self) -> str:
        return self.member.value

    @property
    def is_transient(self) -> bool:
        return not isinstance(self.member, GuardRule)

    def annotation(self, detail: str) -> Annotation:
        return Annotation(Severity.ERROR, self.title, f"{self.text}: {detail}")


_VOCABULARIES: tuple[type[GuardRule | GateFault], ...] = (
    GuardRule,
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
