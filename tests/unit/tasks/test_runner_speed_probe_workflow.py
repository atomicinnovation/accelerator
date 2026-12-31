import copy
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from tasks.shared.ci_log_contract import RUNNER_SPEED_COMMAND
from tasks.shared.paths import REPO_ROOT
from tasks.shared.yaml_documents import load_yaml
from tests.unit.tasks.cpu_count_report_rules import (
    HOST_TASK_FORM,
    workflows_held_to_the_cpu_count_report,
)
from tests.unit.tasks.mise_task_graph import tasks_run_by_step
from tests.unit.tasks.runner_speed_probe_rules import (
    PROBE_STEP_NAME,
    jobs_held_to_the_runner_speed_probe,
    jobs_probing_after_another_task,
    jobs_running_the_probe,
    jobs_without_a_runner_speed_probe,
    runs_the_probe,
)
from tests.unit.tasks.workflow_model import steps_of

WORKFLOWS = REPO_ROOT / ".github/workflows"
MAIN_WORKFLOW = WORKFLOWS / "main.yml"
PROBED_JOB = "check-cli"

type Jobs = dict
type Breakage = Callable[[Jobs], None]

PROBE_STEP = {
    "name": PROBE_STEP_NAME,
    "run": RUNNER_SPEED_COMMAND,
    "timeout-minutes": 2,
}


@pytest.fixture
def wf() -> dict:
    return load_yaml(MAIN_WORKFLOW.read_text())


def _load(path: Path) -> dict:
    return load_yaml(path.read_text())


def _held_workflows() -> list[Path]:
    return workflows_held_to_the_cpu_count_report(WORKFLOWS)


def _probe_index(jobs: Jobs, job: str) -> int:
    return next(
        index
        for index, step in enumerate(steps_of(jobs[job]))
        if runs_the_probe(step)
    )


def _probe_step(jobs: Jobs, job: str) -> dict:
    return jobs[job]["steps"][_probe_index(jobs, job)]


@pytest.mark.parametrize("path", _held_workflows(), ids=lambda path: path.name)
def test_every_job_reporting_cpu_counts_with_mise_probes_straight_after(path):
    workflow = _load(path)

    assert jobs_without_a_runner_speed_probe(workflow) == []
    assert jobs_probing_after_another_task(workflow) == []


def test_the_jobs_probing_are_exactly_those_reporting_cpu_counts_with_mise(wf):
    held = jobs_held_to_the_runner_speed_probe(wf)

    assert held
    assert jobs_running_the_probe(wf) == held


def test_every_probe_in_main_is_named_as_such(wf):
    names = {
        step.get("name")
        for job in wf["jobs"].values()
        for step in steps_of(job)
        if runs_the_probe(step)
    }

    assert names == {PROBE_STEP_NAME}


def _drop_the_probe(jobs: Jobs) -> None:
    jobs[PROBED_JOB]["steps"].pop(_probe_index(jobs, PROBED_JOB))


def _probe_after_another_task(jobs: Jobs) -> None:
    steps = jobs[PROBED_JOB]["steps"]
    probe = steps.pop(_probe_index(jobs, PROBED_JOB))
    another_task = next(
        index
        for index, step in enumerate(steps)
        if tasks_run_by_step(step) and step.get("run") != HOST_TASK_FORM
    )
    steps.insert(another_task + 1, probe)


def _make_the_probe_conditional(jobs: Jobs) -> None:
    _probe_step(jobs, PROBED_JOB)["if"] = "runner.os == 'Linux'"


def _let_the_probe_fail(jobs: Jobs) -> None:
    _probe_step(jobs, PROBED_JOB)["continue-on-error"] = True


def _drop_the_probes_timeout(jobs: Jobs) -> None:
    del _probe_step(jobs, PROBED_JOB)["timeout-minutes"]


def _lengthen_the_probes_timeout(jobs: Jobs) -> None:
    _probe_step(jobs, PROBED_JOB)["timeout-minutes"] = 10


_UNPROBED_MUTATIONS: list[Breakage] = [
    _drop_the_probe,
    _probe_after_another_task,
    _make_the_probe_conditional,
    _let_the_probe_fail,
    _drop_the_probes_timeout,
    _lengthen_the_probes_timeout,
]


@pytest.mark.parametrize(
    "mutate", _UNPROBED_MUTATIONS, ids=lambda mutate: mutate.__name__
)
def test_the_probe_rule_rejects_known_bad_shapes(wf, mutate):
    bad = copy.deepcopy(wf)
    mutate(bad["jobs"])

    assert jobs_without_a_runner_speed_probe(bad) == [PROBED_JOB]


def test_a_probe_after_another_task_is_named_as_such(wf):
    bad = copy.deepcopy(wf)
    _probe_after_another_task(bad["jobs"])

    assert jobs_probing_after_another_task(bad) == [PROBED_JOB]


def _experiment_workflow(steps: list[dict]) -> dict:
    return {
        "on": {"push": {"branches": ["ci-experiment/**"]}},
        "jobs": {
            "measure": {
                "runs-on": "ubuntu-latest",
                "steps": [
                    {"uses": "jdx/mise-action@v2"},
                    {"run": HOST_TASK_FORM},
                    *steps,
                ],
            }
        },
    }


def _held(tmp_path: Path, workflow: dict) -> dict:
    (tmp_path / "main.yml").write_text(MAIN_WORKFLOW.read_text())
    experiment = tmp_path / "experiment.yml"
    experiment.write_text(yaml.safe_dump(workflow))
    assert experiment in workflows_held_to_the_cpu_count_report(tmp_path)
    return _load(experiment)


def test_an_experiment_repetition_job_without_the_probe_is_found(tmp_path):
    experiment = _held(
        tmp_path, _experiment_workflow([{"run": "mise run test:unit"}])
    )

    assert jobs_without_a_runner_speed_probe(experiment) == ["measure"]


def test_an_experiment_repetition_job_probing_after_a_task_is_found(tmp_path):
    experiment = _held(
        tmp_path,
        _experiment_workflow([{"run": "mise run test:unit"}, PROBE_STEP]),
    )

    assert jobs_without_a_runner_speed_probe(experiment) == ["measure"]
    assert jobs_probing_after_another_task(experiment) == ["measure"]


def test_an_experiment_repetition_job_probing_in_the_one_form_holds(tmp_path):
    experiment = _held(
        tmp_path,
        _experiment_workflow([PROBE_STEP, {"run": "mise run test:unit"}]),
    )

    assert jobs_without_a_runner_speed_probe(experiment) == []
    assert jobs_probing_after_another_task(experiment) == []
