import json
import re
from dataclasses import dataclass

from .network_rules import UnsafeNetworkError, require_one_address
from .tart import JOB, TEST, Device

_COMMIT = re.compile(r"[0-9a-f]{40}")
_JOB_NAME = re.compile(r"[a-z0-9-]{1,60}")
_HIGHEST_NUMBER = 10**12


class BadRequestError(Exception):
    pass


@dataclass(frozen=True)
class JobRequest:
    number: int
    run: int
    job: str
    commit: str

    @property
    def vm(self) -> str:
        return f"{JOB}{self.number}"

    def chosen(self) -> bytes:
        return json.dumps(
            {"run": self.run, "job": self.job, "commit": self.commit}
        ).encode()


@dataclass(frozen=True)
class TestCopyRequest:
    number: int
    opened: str | None = None
    opens_the_gateway: bool = False
    device: Device | None = None
    limit: int | None = None

    @property
    def vm(self) -> str:
        return f"{TEST}{self.number}"


@dataclass(frozen=True)
class ReportRequest:
    planted: str | None = None
    with_sums: bool = False


type Request = JobRequest | TestCopyRequest | ReportRequest


def _whole_number(value: object) -> int:
    if type(value) is not int or not 0 < value < _HIGHEST_NUMBER:
        raise BadRequestError
    return value


def _matching(value: object, pattern: re.Pattern[str]) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise BadRequestError
    return value


def _flag(value: object) -> bool:
    if not isinstance(value, bool):
        raise BadRequestError
    return value


def _job(fields: dict[str, object]) -> JobRequest:
    return JobRequest(
        number=_whole_number(fields.pop("number")),
        run=_whole_number(fields.pop("run")),
        job=_matching(fields.pop("job"), _JOB_NAME),
        commit=_matching(fields.pop("commit"), _COMMIT),
    )


def _test_copy(fields: dict[str, object]) -> TestCopyRequest:
    opened = fields.pop("opened", None)
    device = fields.pop("device", None)
    limit = fields.pop("limit", None)
    return TestCopyRequest(
        number=_whole_number(fields.pop("number")),
        opened=require_one_address(str(opened)) if opened else None,
        opens_the_gateway=_flag(fields.pop("gateway", False)),
        device=Device[str(device)] if device else None,
        limit=_whole_number(limit) if limit else None,
    )


def _report(fields: dict[str, object]) -> ReportRequest:
    planted = fields.pop("planted", None)
    if planted is not None and not isinstance(planted, str):
        raise BadRequestError
    return ReportRequest(planted, _flag(fields.pop("sums", False)))


_READERS = {"job": _job, "test copy": _test_copy, "report": _report}


def request_in(line: bytes) -> Request:
    try:
        fields = json.loads(line)
        request = _READERS[fields.pop("ask")](fields)
    except (
        AttributeError,
        KeyError,
        TypeError,
        UnsafeNetworkError,
        ValueError,
    ):
        raise BadRequestError from None
    if fields:
        raise BadRequestError
    return request
