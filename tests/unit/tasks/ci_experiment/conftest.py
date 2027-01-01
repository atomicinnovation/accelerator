import pytest

from tasks.ci_experiment import admission, workflow
from tests.unit.tasks.ci_experiment.harness_read_once import harness_read_once
from tests.unit.tasks.ci_experiment.jj_experiment import ExperimentTemplates
from tests.unit.tasks.ci_experiment.state_home import isolated_state_home
from tests.unit.tasks.ci_experiment.yaml_parsed_once import (
    load_yaml_parsed_once,
)


@pytest.fixture(autouse=True)
def state_home_in_tmp(new_folder, monkeypatch):
    return isolated_state_home(monkeypatch, new_folder("state-home"))


@pytest.fixture(autouse=True)
def workflows_parsed_once(monkeypatch):
    monkeypatch.setattr(workflow, "load_yaml", load_yaml_parsed_once)


@pytest.fixture(autouse=True)
def running_harness_read_once(monkeypatch):
    monkeypatch.setattr(admission, "running_harness", harness_read_once)


@pytest.fixture(scope="session")
def experiment_templates(new_folder):
    return ExperimentTemplates(new_folder)
