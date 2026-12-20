import dataclasses
from datetime import UTC, date, datetime, time, timedelta
from typing import Self


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


@dataclasses.dataclass(frozen=True)
class UtcDay:
    date: date

    @classmethod
    def of(cls, moment: datetime) -> Self:
        return cls(moment.astimezone(UTC).date())

    @property
    def start(self) -> datetime:
        return datetime.combine(self.date, time(), tzinfo=UTC)

    @property
    def end(self) -> datetime:
        return self.start + timedelta(days=1)

    @property
    def previous(self) -> Self:
        return dataclasses.replace(self, date=self.date - timedelta(days=1))

    def holds(self, moment: datetime) -> bool:
        return self.start <= moment < self.end

    @property
    def clears(self) -> str:
        return f"clears at UTC midnight, {self.end:%Y-%m-%dT%H:%MZ}"
