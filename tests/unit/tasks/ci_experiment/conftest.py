import pytest


@pytest.fixture(autouse=True)
def state_home_in_tmp(tmp_path_factory, monkeypatch):
    state_home = tmp_path_factory.mktemp("state-home")
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    return state_home
