import pytest
import yaml

from tasks.ci_experiment import workflow as workflow_module
from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.generator import (
    experiment_workflow,
    oses_of,
    supported_job_ids,
)
from tasks.ci_experiment.run_plan import RepetitionRange
from tasks.ci_experiment.workflow import Workflow, _WorkflowDumper
from tasks.shared.paths import REPO_ROOT

_PIPELINE = REPO_ROOT / ".github/workflows/main.yml"
_COMMITTED = sorted(
    path
    for folder in (".github/workflows", "tests/unit/tasks/fixtures")
    for path in (REPO_ROOT / folder).rglob("*.yml")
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


def _generated(job_id: str, cache_policy: CachePolicy) -> Workflow:
    pipeline = Workflow.load(_PIPELINE.read_text())
    return experiment_workflow(
        pipeline,
        ExperimentDesign(
            branch=ExperimentBranch("probe", Arm.CANDIDATE, 3),
            job_id=job_id,
            oses=oses_of(pipeline.jobs[job_id]),
            repetitions=RepetitionRange(1, 5),
            max_parallel=2,
            timeout_minutes=None,
            cache_policy=cache_policy,
        ),
    )


@pytest.mark.parametrize(
    "path", _COMMITTED, ids=lambda path: str(path.relative_to(REPO_ROOT))
)
def test_both_dumpers_write_a_committed_workflow_alike(path):
    workflow = Workflow.load(path.read_text())

    assert workflow.dump() == _written_by_python(workflow)


@pytest.mark.parametrize(
    "job_id", supported_job_ids(Workflow.load(_PIPELINE.read_text()))
)
@pytest.mark.parametrize("cache_policy", CachePolicy)
def test_both_dumpers_write_a_generated_workflow_alike(job_id, cache_policy):
    workflow = _generated(job_id, cache_policy)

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
