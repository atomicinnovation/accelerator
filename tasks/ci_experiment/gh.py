import subprocess
from collections.abc import Sequence
from typing import Protocol

from .refusals import GhRequestFailedError

GH_TIMEOUT_SECONDS = 60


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
        raise GhRequestFailedError(
            request, (error.stderr or "").strip()
        ) from error
    except subprocess.TimeoutExpired as error:
        raise GhRequestFailedError(
            request, f"timed out after {GH_TIMEOUT_SECONDS}s"
        ) from error
    except OSError as error:
        raise GhRequestFailedError(request, str(error)) from error
    return completed.stdout
