"""The ``gh api`` adapter, against captured ``gh`` stderr.

The ``*.stderr`` fixtures were captured from the pinned ``gh`` (2.89.0):

- ``gh-not-found.stderr``: ``mise exec -- gh api
  repos/atomicinnovation/accelerator/actions/runs/1/attempts/1``;
- ``gh-bad-credentials.stderr``: the same with ``GH_TOKEN=bogus``;
- ``gh-not-logged-in.stderr``: the same with ``GH_TOKEN`` unset and
  ``GH_CONFIG_DIR`` an empty directory, which exits 4.
"""

import subprocess

import pytest

from tasks.shared.ci_timing.errors import (
    ApiRequestError,
    ResourceNotFoundError,
)
from tasks.shared.ci_timing.gh_api import GH_TIMEOUT_SECONDS, GhApiTransport
from tasks.shared.ci_timing.transport import MediaType
from tasks.shared.sources import repo_root

_FIXTURES = repo_root() / "tests/unit/tasks/fixtures/ci-timing"
ENDPOINT = "repos/o/r/actions/runs/1/attempts/1"
LOGS = "repos/o/r/actions/runs/1/attempts/1/logs"


def _captured(name: str) -> bytes:
    return (_FIXTURES / name).read_bytes()


class FakeRun:
    def __init__(self, outcome: bytes | BaseException) -> None:
        self.outcome = outcome
        self.calls: list[tuple[list[str], dict]] = []

    def __call__(self, argv, **options):
        self.calls.append((argv, options))
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return subprocess.CompletedProcess(argv, 0, self.outcome, b"")


def _failing(stderr: bytes, returncode: int = 1) -> FakeRun:
    return FakeRun(
        subprocess.CalledProcessError(returncode, ["gh"], b"", stderr)
    )


def test_a_get_runs_gh_api_in_bytes_mode_with_the_accept_header():
    run = FakeRun(b'{"id": 1}\n')

    content = GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)

    assert content == b'{"id": 1}\n'
    assert run.calls == [
        (
            [
                "gh",
                "api",
                "-H",
                "Accept: application/vnd.github+json",
                ENDPOINT,
            ],
            {
                "check": True,
                "capture_output": True,
                "timeout": GH_TIMEOUT_SECONDS,
            },
        )
    ]


def test_a_raw_get_asks_for_the_raw_media_type():
    run = FakeRun(b"name: Main\n")

    GhApiTransport(run=run).get(ENDPOINT, MediaType.RAW)

    [(argv, _)] = run.calls
    assert argv[2:4] == ["-H", "Accept: application/vnd.github.raw"]


def test_a_non_zero_exit_names_the_endpoint_and_stderr():
    run = _failing(b"gh: Server Error (HTTP 500)\n")

    with pytest.raises(ApiRequestError, match=ENDPOINT) as refusal:
        GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)

    assert "gh: Server Error (HTTP 500)" in str(refusal.value)
    assert not isinstance(refusal.value, ResourceNotFoundError)


def test_a_timeout_names_the_endpoint_and_the_limit():
    run = FakeRun(subprocess.TimeoutExpired(["gh"], GH_TIMEOUT_SECONDS))

    with pytest.raises(ApiRequestError, match=ENDPOINT) as refusal:
        GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)

    assert f"{GH_TIMEOUT_SECONDS}s" in str(refusal.value)
    assert not isinstance(refusal.value, ResourceNotFoundError)


def test_an_os_error_names_the_endpoint():
    run = FakeRun(PermissionError("permission denied: gh"))

    with pytest.raises(ApiRequestError, match=ENDPOINT) as refusal:
        GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)

    assert "permission denied: gh" in str(refusal.value)


def test_a_missing_gh_names_mise_install():
    run = FakeRun(FileNotFoundError("No such file or directory: 'gh'"))

    with pytest.raises(ApiRequestError, match="`mise install`"):
        GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)


@pytest.mark.parametrize(
    ("fixture", "returncode"),
    [("gh-bad-credentials.stderr", 1), ("gh-not-logged-in.stderr", 4)],
)
def test_an_authentication_failure_names_gh_auth_status(fixture, returncode):
    run = _failing(_captured(fixture), returncode)

    with pytest.raises(ApiRequestError, match="`gh auth status`"):
        GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)


def test_an_other_failure_does_not_name_gh_auth_status():
    run = _failing(b"gh: Server Error (HTTP 500)\n")

    with pytest.raises(ApiRequestError) as refusal:
        GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)

    assert "gh auth status" not in str(refusal.value)


def test_a_failed_logs_request_names_reading_a_preserved_copy():
    run = _failing(b"gh: Gone (HTTP 410)\n")

    with pytest.raises(ApiRequestError, match="--copies"):
        GhApiTransport(run=run).get(LOGS, MediaType.JSON)


def test_a_failed_request_for_anything_else_does_not_name_copies():
    run = _failing(b"gh: Server Error (HTTP 500)\n")

    with pytest.raises(ApiRequestError) as refusal:
        GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)

    assert "--copies" not in str(refusal.value)


def test_gh_reporting_http_404_is_a_resource_not_found():
    run = _failing(_captured("gh-not-found.stderr"))

    with pytest.raises(ResourceNotFoundError, match=ENDPOINT):
        GhApiTransport(run=run).get(ENDPOINT, MediaType.JSON)
