import uuid
from collections import Counter

import pytest
import yaml

from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.workflow import UnreadableWorkflowError, Workflow
from tasks.ci_experiment.yaml_documents import load_yaml
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.ci_experiment.known_workflows import (
    COMMITTED_WORKFLOWS,
    REPEATABLE_JOBS,
    generated_for,
)
from tests.unit.tasks.ci_experiment.yaml_parsed_once import (
    load_yaml_parsed_once,
)


@pytest.fixture
def parses(monkeypatch):
    counted: Counter[str] = Counter()
    real_load = yaml.load

    def counting_load(text, *args, **kwargs):
        counted[text] += 1
        return real_load(text, *args, **kwargs)

    monkeypatch.setattr(yaml, "load", counting_load)
    return counted


def _workflow_never_read_before() -> str:
    return (
        f"name: {uuid.uuid4()}\n"
        "on: push\n"
        "jobs: {only: {steps: [run: 'true']}}\n"
    )


def test_an_experiment_test_parses_a_workflow_it_loads_twice_once(parses):
    text = _workflow_never_read_before()

    first, second = Workflow.load(text), Workflow.load(text)

    assert first == second
    assert parses == Counter([text])


def test_a_change_to_a_loaded_workflow_reaches_no_later_load():
    text = _workflow_never_read_before()
    first = Workflow.load(text)

    first.document["jobs"]["only"]["steps"][0]["run"] = "changed"
    first.document["jobs"]["added"] = {}

    assert Workflow.load(text).document["jobs"] == {
        "only": {"steps": [{"run": "true"}]}
    }


def test_a_change_to_a_loaded_workflow_reaches_no_earlier_load():
    text = _workflow_never_read_before()
    first, second = Workflow.load(text), Workflow.load(text)

    second.document["jobs"]["only"]["steps"].clear()

    assert first.document["jobs"] == {"only": {"steps": [{"run": "true"}]}}


def _assert_read_as_by_a_fresh_parse(text: str) -> None:
    fresh = load_yaml(text)

    for _ in range(2):
        loaded = load_yaml_parsed_once(text)
        assert loaded == fresh
        assert repr(loaded) == repr(fresh)


@pytest.mark.parametrize(
    "path",
    COMMITTED_WORKFLOWS,
    ids=lambda path: str(path.relative_to(REPO_ROOT)),
)
def test_a_committed_workflow_is_read_as_by_a_fresh_parse(path):
    _assert_read_as_by_a_fresh_parse(path.read_text())


@pytest.mark.parametrize("job_id", REPEATABLE_JOBS)
@pytest.mark.parametrize("cache_policy", CachePolicy)
def test_a_generated_workflow_is_read_as_by_a_fresh_parse(job_id, cache_policy):
    _assert_read_as_by_a_fresh_parse(generated_for(job_id, cache_policy).dump())


def test_an_unreadable_workflow_is_refused_at_every_load():
    for _ in range(2):
        with pytest.raises(UnreadableWorkflowError):
            Workflow.load("jobs: [")
