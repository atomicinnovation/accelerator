import pytest

from tests.unit.tasks.ci_experiment.state_home import isolated_state_home


@pytest.fixture(autouse=True)
def state_home_in_tmp(tmp_path_factory, monkeypatch):
    return isolated_state_home(
        monkeypatch, tmp_path_factory.mktemp("state-home")
    )
