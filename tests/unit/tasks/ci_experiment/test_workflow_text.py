import pytest
import yaml

from tasks.ci_experiment import workflow as workflow_module
from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.workflow import Workflow, _WorkflowDumper
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.ci_experiment.known_workflows import (
    COMMITTED_WORKFLOWS,
    REPEATABLE_JOBS,
    generated_for,
)

_UNUSUAL_TEXTS = [
    "",
    "on",
    "1",
    "null",
    "- item",
    "a: b",
    "a # b",
    "it's",
    '"quoted"',
    "${{ github.ref == 'refs/heads/main' }}",
    "first\nsecond\n",
    "first\nsecond",
    "  indented\nsecond\n",
    "trailing \nspace\n",
    "tab\there",
    "tab\there\nsecond\n",
    "café — ünïcode",
    "café\nsecond\n",
    "\N{GRINNING FACE}",
    pytest.param("word " * 400, id="a text wider than a line"),
]


class _PythonWorkflowDumper(yaml.SafeDumper):
    ignore_aliases = _WorkflowDumper.ignore_aliases
    yaml_representers = _WorkflowDumper.yaml_representers


def _written_by_python(workflow: Workflow) -> str:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(workflow_module, "_WorkflowDumper", _PythonWorkflowDumper)
        return workflow.dump()


@pytest.mark.parametrize(
    "path",
    COMMITTED_WORKFLOWS,
    ids=lambda path: str(path.relative_to(REPO_ROOT)),
)
def test_both_dumpers_write_a_committed_workflow_alike(path):
    workflow = Workflow.load(path.read_text())

    assert workflow.dump() == _written_by_python(workflow)


@pytest.mark.parametrize("job_id", REPEATABLE_JOBS)
@pytest.mark.parametrize("cache_policy", CachePolicy)
def test_both_dumpers_write_a_generated_workflow_alike(job_id, cache_policy):
    workflow = generated_for(job_id, cache_policy)

    assert workflow.dump() == _written_by_python(workflow)


@pytest.mark.parametrize("text", _UNUSUAL_TEXTS, ids=ascii)
def test_both_dumpers_write_an_unusual_text_alike(text):
    step = {"name": text, "run": text, f"{text}.": text}
    workflow = Workflow({"on": "push", "jobs": {"only": {"steps": [step]}}})

    assert workflow.dump() == _written_by_python(workflow)


def test_both_dumpers_repeat_a_shared_value_alike():
    shared = {"env": {"A": "1"}}
    workflow = Workflow({"on": "push", "jobs": {"one": shared, "two": shared}})

    dumped = workflow.dump()

    assert dumped == _written_by_python(workflow)
    assert dumped.count("A: '1'") == 2
