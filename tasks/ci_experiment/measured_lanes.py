import dataclasses
from collections.abc import Iterable, Iterator
from typing import Self, override

from tasks.shared.ci_timing.lanes import LANE_RUNNERS

from .refusals import ChangeRequiredError


class UnknownMeasuredLaneError(ChangeRequiredError):
    def __init__(self, unknown: Iterable[str]) -> None:
        super().__init__(
            f"the CI timing tool knows no lane {', '.join(unknown)}, so it "
            "could not tell that lane's failures from others; the lanes it "
            f"knows are {', '.join(sorted(LANE_RUNNERS))}"
        )


@dataclasses.dataclass(frozen=True)
class MeasuredLanes:
    lanes: tuple[str, ...] = ()

    @classmethod
    def of(cls, names: Iterable[str]) -> Self:
        lanes = cls.recorded(names)
        unknown = [lane for lane in lanes if lane not in LANE_RUNNERS]
        if unknown:
            raise UnknownMeasuredLaneError(unknown)
        return lanes

    @classmethod
    def recorded(cls, names: Iterable[str]) -> Self:
        return cls(tuple(sorted(set(names))))

    def names(self, task: str) -> bool:
        return task in self.lanes

    def __iter__(self) -> Iterator[str]:
        return iter(self.lanes)

    def __bool__(self) -> bool:
        return bool(self.lanes)

    @override
    def __str__(self) -> str:
        return ", ".join(self.lanes) or "none"
