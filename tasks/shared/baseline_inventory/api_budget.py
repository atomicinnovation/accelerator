from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

from tasks.shared.baseline_inventory.choices import (
    ApiRead,
    RecordedChoices,
    TimeSpan,
)
from tasks.shared.baseline_inventory.errors import ApiRequestLimitBreachedError
from tasks.shared.baseline_inventory.saved_evidence import SavedEvidence

HOURLY_REQUEST_LIMIT: Final = 1_000
_HOUR: Final = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class BusiestHour:
    start: datetime
    requests: int
    reads: tuple[ApiRead, ...]


def _hour_from(start: datetime, reads: Sequence[ApiRead]) -> BusiestHour:
    hour = TimeSpan(started_at=start, ended_at=start + _HOUR)
    met = tuple(read for read in reads if read.span.meets(hour))
    return BusiestHour(
        start=start,
        requests=sum(read.requests_made for read in met),
        reads=met,
    )


def busiest_hour(reads: Sequence[ApiRead]) -> BusiestHour | None:
    hours = [_hour_from(read.span.ended_at, reads) for read in reads]
    return max(
        hours,
        key=lambda hour: (hour.requests, -hour.start.timestamp()),
        default=None,
    )


def refuse_api_request_limit_breach(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    hour = busiest_hour(choices.api_reads)
    if hour is None or hour.requests <= HOURLY_REQUEST_LIMIT:
        return
    reads = ", ".join(
        f"{read.request!r} ({read.requests_made})" for read in hour.reads
    )
    raise ApiRequestLimitBreachedError(
        f"the hour from {hour.start.isoformat()} holds {hour.requests} "
        f"requests, over the {HOURLY_REQUEST_LIMIT:,} the inventory's reads "
        f"may make in any hour: {reads}; report the breach to the "
        f"coordinator, and record nothing until it is resolved"
    )
