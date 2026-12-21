import subprocess
from collections.abc import Callable

from tasks.shared.ci_timing.errors import (
    ApiRequestError,
    ResourceNotFoundError,
)
from tasks.shared.ci_timing.transport import MediaType

GH_TIMEOUT_SECONDS = 120
_NOT_FOUND = "(HTTP 404)"
_BAD_CREDENTIALS = "(HTTP 401)"
_NOT_LOGGED_IN_EXIT = 4
_LOGS_SUFFIX = "/logs"

type SubprocessRun = Callable[..., subprocess.CompletedProcess[bytes]]


class GhApiTransport:
    def __init__(self, run: SubprocessRun = subprocess.run) -> None:
        self._run = run

    def get(self, endpoint: str, accept: MediaType) -> bytes:
        try:
            completed = self._run(
                ["gh", "api", "-H", f"Accept: {accept}", endpoint],
                check=True,
                capture_output=True,
                timeout=GH_TIMEOUT_SECONDS,
            )
        except subprocess.CalledProcessError as error:
            raise _refusal(endpoint, error) from error
        except subprocess.TimeoutExpired as error:
            raise ApiRequestError(
                endpoint,
                _with_logs_remedy(
                    endpoint, f"timed out after {GH_TIMEOUT_SECONDS}s"
                ),
            ) from error
        except FileNotFoundError as error:
            raise ApiRequestError(
                endpoint, f"{error}; install the pinned gh with `mise install`"
            ) from error
        except OSError as error:
            raise ApiRequestError(endpoint, str(error)) from error
        return completed.stdout


def _refusal(
    endpoint: str, error: subprocess.CalledProcessError
) -> ApiRequestError:
    stderr = (error.stderr or b"").decode(errors="replace").strip()
    if _NOT_FOUND in stderr:
        return ResourceNotFoundError(
            endpoint, _with_logs_remedy(endpoint, stderr)
        )
    if _BAD_CREDENTIALS in stderr or error.returncode == _NOT_LOGGED_IN_EXIT:
        return ApiRequestError(
            endpoint, f"{stderr}; check the login with `gh auth status`"
        )
    return ApiRequestError(endpoint, _with_logs_remedy(endpoint, stderr))


def _with_logs_remedy(endpoint: str, detail: str) -> str:
    if not endpoint.endswith(_LOGS_SUFFIX):
        return detail
    return (
        f"{detail}; logs GitHub no longer serves are read from a preserved "
        f"copy with --copies <root>"
    )
