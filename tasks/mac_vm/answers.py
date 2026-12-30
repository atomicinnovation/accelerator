"""Careful looks into documents that somebody else wrote."""

import re
from datetime import datetime

_COMMIT = re.compile(r"[0-9a-f]{40}")
_NUMBER = re.compile(r"[1-9][0-9]{0,18}")
_MOMENT = re.compile(r"[0-9]{4}(-[0-9]{2}){2}T[0-9]{2}(:[0-9]{2}){2}Z")


def found_at(document: object, *path: str) -> object:
    for name in path:
        if not isinstance(document, dict):
            return None
        document = document.get(name)
    return document


def text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def number(value: object) -> int | None:
    return value if type(value) is int and value > 0 else None


def number_in(value: str | None) -> int | None:
    return int(value) if value and _NUMBER.fullmatch(value) else None


def commit(value: object) -> str | None:
    is_one = isinstance(value, str) and _COMMIT.fullmatch(value)
    return text(value) if is_one else None


def moment(value: object) -> datetime | None:
    if not isinstance(value, str) or not _MOMENT.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
