from datetime import datetime, timedelta

from .answers import moment

VARIABLE = "ACCELERATOR_MAC_VM_UNTIL"
_LONGEST_SERVICE = timedelta(hours=12)


def serving_until(text: str | None, now: datetime) -> datetime | None:
    until = moment(text)
    if until is None or not now < until <= now + _LONGEST_SERVICE:
        return None
    return until
