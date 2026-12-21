import os

import pytest

from tasks.ci_experiment.gh import run_gh
from tasks.ci_experiment.refusals import (
    ChangeRequiredError,
    GhRequestFailedError,
    GhRequestRejectedError,
    TransientRefusalError,
)
from tests.unit.tasks.ci_experiment.actions_api import (
    REPOSITORY,
    FakeActionsApi,
    fake_gh_on_path,
)
from tests.unit.tasks.stub_gh import StubGh

RUNS = f"repos/{REPOSITORY}/actions/runs?status=queued&per_page=100&page=1"
ENDPOINT = f"repos/{REPOSITORY}/actions/caches"
NETWORK_FAILURE = (
    "error connecting to api.github.com\n"
    "check your internet connection or https://githubstatus.com\n"
)
NOT_LOGGED_IN = (
    "To get started with GitHub CLI, please run:  gh auth login\n"
    "Alternatively, populate the GH_TOKEN environment variable with a "
    "GitHub API authentication token.\n"
)
GH_AUTHENTICATION_REQUIRED = 4


@pytest.fixture
def fake_gh(tmp_path, monkeypatch):
    directory = fake_gh_on_path(tmp_path / "fake-gh", FakeActionsApi())
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    return directory


@pytest.fixture
def stub_gh(tmp_path, monkeypatch):
    stub = StubGh.on_path_in(tmp_path / "stub-gh")
    monkeypatch.setenv(
        "PATH", f"{stub.directory}{os.pathsep}{os.environ['PATH']}"
    )
    return stub


def test_gh_answers_with_what_it_printed(fake_gh):
    assert run_gh(["api", RUNS]) == '{"workflow_runs": []}'


def test_a_missing_endpoint_needs_a_change_and_names_it(fake_gh):
    endpoint = f"repos/{REPOSITORY}/nothing-here"

    with pytest.raises(GhRequestRejectedError) as rejected:
        run_gh(["api", endpoint])

    assert isinstance(rejected.value, ChangeRequiredError)
    assert rejected.value.status == 404
    assert endpoint in str(rejected.value)


@pytest.mark.parametrize(
    ("stderr", "status"),
    [
        ("gh: Server Error (HTTP 500)\n", 500),
        ("gh: Bad Gateway (HTTP 502)\n", 502),
        ("gh: API rate limit exceeded for user ID 1. (HTTP 403)\n", 403),
        ("gh: You have exceeded a secondary rate limit (HTTP 403)\n", 403),
        ("gh: Too Many Requests (HTTP 429)\n", 429),
        (NETWORK_FAILURE, None),
    ],
    ids=[
        "5xx",
        "bad gateway",
        "primary rate limit",
        "secondary rate limit",
        "too many requests",
        "network",
    ],
)
def test_a_failure_that_clears_by_waiting_is_transient(stub_gh, stderr, status):
    stub_gh.answer(f"api {ENDPOINT}", stderr=stderr, exit_code=1)

    with pytest.raises(GhRequestFailedError) as failed:
        run_gh(["api", ENDPOINT])

    assert isinstance(failed.value, TransientRefusalError)
    assert failed.value.status == status
    assert ENDPOINT in str(failed.value)


@pytest.mark.parametrize(
    ("stderr", "exit_code", "status"),
    [
        ("gh: Bad credentials (HTTP 401)\n", 1, 401),
        ("gh: Resource not accessible by integration (HTTP 403)\n", 1, 403),
        ("gh: Not Found (HTTP 404)\n", 1, 404),
        ("gh: Validation Failed (HTTP 422)\n", 1, 422),
        (NOT_LOGGED_IN, GH_AUTHENTICATION_REQUIRED, None),
        ("unknown flag: --bogus\n", 1, None),
    ],
    ids=[
        "bad credentials",
        "forbidden",
        "not found",
        "unprocessable",
        "not logged in",
        "unrecognised",
    ],
)
def test_a_failure_that_waiting_cannot_clear_needs_a_change(
    stub_gh, stderr, exit_code, status
):
    stub_gh.answer(f"api {ENDPOINT}", stderr=stderr, exit_code=exit_code)

    with pytest.raises(GhRequestRejectedError) as rejected:
        run_gh(["api", ENDPOINT])

    assert isinstance(rejected.value, ChangeRequiredError)
    assert not isinstance(rejected.value, TransientRefusalError)
    assert rejected.value.status == status
    assert ENDPOINT in str(rejected.value)


@pytest.mark.parametrize(
    ("stderr", "exit_code"),
    [
        ("gh: Bad credentials (HTTP 401)\n", 1),
        (NOT_LOGGED_IN, GH_AUTHENTICATION_REQUIRED),
    ],
    ids=["bad credentials", "not logged in"],
)
def test_an_authentication_failure_points_at_the_gh_login(
    stub_gh, stderr, exit_code
):
    stub_gh.answer(f"api {ENDPOINT}", stderr=stderr, exit_code=exit_code)

    with pytest.raises(GhRequestRejectedError) as rejected:
        run_gh(["api", ENDPOINT])

    assert "gh auth status" in str(rejected.value)


def test_a_missing_gh_needs_a_change_naming_the_cli(tmp_path, monkeypatch):
    empty = tmp_path / "no-gh"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))

    with pytest.raises(GhRequestRejectedError) as rejected:
        run_gh(["api", ENDPOINT])

    assert isinstance(rejected.value, ChangeRequiredError)
    assert "install the GitHub CLI" in str(rejected.value)
