import os

import pytest

from tasks.ci_experiment.api_requests import state_directory_of
from tests.unit.tasks.ci_experiment.push_world import GITHUB_REPOSITORY
from tests.unit.tasks.ci_experiment.state_home import isolated_state_home


def test_harness_state_lives_under_the_isolated_state_home(
    monkeypatch, tmp_path
):
    state_home = isolated_state_home(monkeypatch, tmp_path / "state-home")

    assert state_directory_of(GITHUB_REPOSITORY).is_relative_to(state_home)


def test_the_isolation_is_undone_with_the_environment_it_was_made_in(
    tmp_path,
):
    before = os.environ.get("XDG_STATE_HOME")

    with pytest.MonkeyPatch.context() as environment:
        isolated_state_home(environment, tmp_path / "state-home")

    assert os.environ.get("XDG_STATE_HOME") == before
