import pytest

from tests.unit.tasks.ci_experiment.state_home import isolated_state_home


@pytest.fixture(autouse=True)
def state_home_in_tmp(new_folder, monkeypatch):
    return isolated_state_home(monkeypatch, new_folder("state-home"))
