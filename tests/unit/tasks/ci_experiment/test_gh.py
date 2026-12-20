import os

import pytest

from tasks.ci_experiment.gh import run_gh
from tasks.ci_experiment.refusals import (
    GhRequestFailedError,
    TransientRefusalError,
)
from tests.unit.tasks.ci_experiment.actions_api import (
    REPOSITORY,
    FakeActionsApi,
    fake_gh_on_path,
)

RUNS = f"repos/{REPOSITORY}/actions/runs?status=queued&per_page=100&page=1"


@pytest.fixture
def fake_gh(tmp_path, monkeypatch):
    directory = fake_gh_on_path(tmp_path / "fake-gh", FakeActionsApi())
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    return directory


def test_gh_answers_with_what_it_printed(fake_gh):
    assert run_gh(["api", RUNS]) == '{"workflow_runs": []}'


def test_a_failed_request_is_transient_and_names_the_endpoint(fake_gh):
    endpoint = f"repos/{REPOSITORY}/nothing-here"

    with pytest.raises(GhRequestFailedError) as failed:
        run_gh(["api", endpoint])

    assert isinstance(failed.value, TransientRefusalError)
    assert endpoint in str(failed.value)
    assert "HTTP 404" in str(failed.value)
