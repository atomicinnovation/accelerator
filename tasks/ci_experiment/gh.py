import re
import subprocess
from collections.abc import Sequence
from http import HTTPStatus
from typing import Protocol

from .refusals import (
    GhRequestError,
    GhRequestFailedError,
    GhRequestRejectedError,
)

GH_TIMEOUT_SECONDS = 60
GH_AUTHENTICATION_REQUIRED = 4

_HTTP_STATUS = re.compile(r"\(HTTP (?P<status>[0-9]{3})\)")
_RATE_LIMITED = re.compile(r"rate limit", re.IGNORECASE)
_UNREACHABLE = re.compile(
    r"error connecting to|could not resolve|no such host|connection "
    r"(?:refused|reset)|network is unreachable|i/o timeout|TLS handshake",
    re.IGNORECASE,
)


class GhRunner(Protocol):
    def __call__(self, argv: Sequence[str]) -> str: ...


def run_gh(argv: Sequence[str]) -> str:
    request = " ".join(["gh", *argv])
    try:
        completed = subprocess.run(
            ["gh", *argv],
            check=True,
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT_SECONDS,
        )
    except subprocess.CalledProcessError as error:
        raise gh_failure(
            request, error.returncode, (error.stderr or "").strip()
        ) from error
    except subprocess.TimeoutExpired as error:
        raise GhRequestFailedError(
            request, f"timed out after {GH_TIMEOUT_SECONDS}s"
        ) from error
    except OSError as error:
        raise GhRequestRejectedError(
            request, f"install the GitHub CLI, gh, on PATH ({error})"
        ) from error
    return completed.stdout


def gh_failure(request: str, exit_code: int, stderr: str) -> GhRequestError:
    status = _status_in(stderr)
    if (
        exit_code == GH_AUTHENTICATION_REQUIRED
        or status == HTTPStatus.UNAUTHORIZED
    ):
        return GhRequestRejectedError(
            request, f"{stderr}; check the login with gh auth status", status
        )
    if _clears_by_waiting(status, stderr):
        return GhRequestFailedError(request, stderr, status)
    return GhRequestRejectedError(request, stderr, status)


def _status_in(stderr: str) -> int | None:
    found = _HTTP_STATUS.search(stderr)
    return int(found["status"]) if found else None


def _clears_by_waiting(status: int | None, stderr: str) -> bool:
    if status is None:
        return bool(_UNREACHABLE.search(stderr))
    return (
        status >= HTTPStatus.INTERNAL_SERVER_ERROR
        or status == HTTPStatus.TOO_MANY_REQUESTS
        or (
            status == HTTPStatus.FORBIDDEN
            and bool(_RATE_LIMITED.search(stderr))
        )
    )
