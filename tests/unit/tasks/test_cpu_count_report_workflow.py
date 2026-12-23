import copy
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.ci_experiment_trigger_shapes import (
    NOT_RUN_BY_A_CI_EXPERIMENT_PUSH,
    RUN_BY_A_CI_EXPERIMENT_PUSH,
)
from tests.unit.tasks.cpu_count_report_rules import (
    HOST_TASK_FORM,
    REPORT_STEP_NAME,
    SHELL_FORM,
    is_ci_experiment_workflow,
    jobs_with_the_wrong_cpu_count_form,
    jobs_without_an_early_cpu_count_report,
    reports_cpu_counts,
    workflows_held_to_the_cpu_count_report,
)
from tests.unit.tasks.mise_task_graph import tasks_run_by_step
from tests.unit.tasks.withdrawal_sequences import (
    Steps,
    a_withdrawal_that_runs_on_main_before_the_report,
    set_up_the_runner_between_mise_and_the_report,
    set_up_the_runner_between_the_withdrawal_and_the_report,
    withdraw_before_the_report,
    withdraw_the_token_twice_before_the_report,
)
from tests.unit.tasks.workflow_model import (
    MISE_ACTION_USES_PREFIX,
    index_of_step_using,
    steps_of,
)

WORKFLOWS = REPO_ROOT / ".github/workflows"
MAIN_WORKFLOW = WORKFLOWS / "main.yml"

type Jobs = dict
type Breakage = Callable[[Jobs], None]


def _in_check_cli(build: Callable[[Steps], None]) -> Breakage:
    def mutate(jobs: Jobs) -> None:
        build(jobs["check-cli"]["steps"])

    mutate.__name__ = f"_{build.__name__}"
    return mutate


@pytest.fixture
def wf() -> dict:
    return yaml.safe_load(MAIN_WORKFLOW.read_text())


def _held_workflows() -> list[Path]:
    return workflows_held_to_the_cpu_count_report(WORKFLOWS)


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def _report_index(jobs: Jobs, job: str) -> int:
    return next(
        index
        for index, step in enumerate(steps_of(jobs[job]))
        if reports_cpu_counts(step)
    )


def _report_step(jobs: Jobs, job: str) -> dict:
    return jobs[job]["steps"][_report_index(jobs, job)]


@pytest.mark.parametrize("triggers", RUN_BY_A_CI_EXPERIMENT_PUSH)
def test_a_workflow_a_ci_experiment_push_would_run_is_held(triggers):
    assert is_ci_experiment_workflow(yaml.safe_load(triggers)) is True


@pytest.mark.parametrize("triggers", NOT_RUN_BY_A_CI_EXPERIMENT_PUSH)
def test_a_workflow_no_ci_experiment_push_would_run_is_not_held(triggers):
    assert is_ci_experiment_workflow(yaml.safe_load(triggers)) is False


@pytest.mark.parametrize("path", _held_workflows(), ids=lambda path: path.name)
def test_every_job_reports_its_cpu_count_before_any_other_task(path):
    assert jobs_without_an_early_cpu_count_report(_load(path)) == []


@pytest.mark.parametrize("path", _held_workflows(), ids=lambda path: path.name)
def test_a_cpu_count_report_uses_the_host_task_straight_after_mise_is_set_up(
    path,
):
    assert jobs_with_the_wrong_cpu_count_form(_load(path)) == []


@pytest.mark.parametrize("path", _held_workflows(), ids=lambda path: path.name)
def test_every_cpu_count_report_is_named_as_such(path):
    names = {
        step.get("name")
        for job in _load(path)["jobs"].values()
        for step in steps_of(job)
        if reports_cpu_counts(step)
    }

    assert names == {REPORT_STEP_NAME}


def _drop_the_cpu_count_report(jobs: Jobs) -> None:
    jobs["check-cli"]["steps"].pop(_report_index(jobs, "check-cli"))


def _report_after_another_task(jobs: Jobs) -> None:
    steps = jobs["check-cli"]["steps"]
    report = steps.pop(_report_index(jobs, "check-cli"))
    first_task = next(
        index for index, step in enumerate(steps) if tasks_run_by_step(step)
    )
    steps.insert(first_task + 1, report)


def _drop_the_gate_cpu_count_report(jobs: Jobs) -> None:
    jobs["ci-passed"]["steps"].pop(_report_index(jobs, "ci-passed"))


def _make_the_cpu_count_report_conditional(jobs: Jobs) -> None:
    _report_step(jobs, "check-cli")["if"] = "runner.os == 'Linux'"


def _let_the_cpu_count_report_fail(jobs: Jobs) -> None:
    _report_step(jobs, "check-cli")["continue-on-error"] = True


_BAD_CPU_COUNT_REPORT_MUTATIONS: list[tuple[Breakage, str]] = [
    (_drop_the_cpu_count_report, "check-cli"),
    (_report_after_another_task, "check-cli"),
    (_drop_the_gate_cpu_count_report, "ci-passed"),
    (_make_the_cpu_count_report_conditional, "check-cli"),
    (_let_the_cpu_count_report_fail, "check-cli"),
]


@pytest.mark.parametrize(
    ("mutate", "broken_job"),
    _BAD_CPU_COUNT_REPORT_MUTATIONS,
    ids=lambda case: getattr(case, "__name__", case),
)
def test_the_cpu_count_report_rejects_known_bad_shapes(wf, mutate, broken_job):
    bad = copy.deepcopy(wf)
    mutate(bad["jobs"])

    assert jobs_without_an_early_cpu_count_report(bad) == [broken_job]


def _report_with_the_host_task_without_mise(jobs: Jobs) -> None:
    step = _report_step(jobs, "ci-passed")
    step["run"] = HOST_TASK_FORM
    step.pop("shell", None)


def _report_with_the_shell_form_under_mise(jobs: Jobs) -> None:
    step = _report_step(jobs, "check-cli")
    step["run"] = SHELL_FORM
    step["shell"] = "bash"


def _drop_the_bash_shell(jobs: Jobs) -> None:
    del _report_step(jobs, "deploy-docs")["shell"]


def _report_before_mise_is_set_up(jobs: Jobs) -> None:
    steps = jobs["check-cli"]["steps"]
    report = steps.pop(_report_index(jobs, "check-cli"))
    mise = index_of_step_using(jobs["check-cli"], MISE_ACTION_USES_PREFIX)
    assert mise is not None
    steps.insert(mise, report)


def _set_up_the_runner_between_mise_and_the_report(jobs: Jobs) -> None:
    set_up_the_runner_between_mise_and_the_report(jobs["check-cli"]["steps"])


_BAD_CPU_COUNT_FORM_MUTATIONS: list[tuple[Breakage, str]] = [
    (_report_with_the_host_task_without_mise, "ci-passed"),
    (_report_with_the_shell_form_under_mise, "check-cli"),
    (_drop_the_bash_shell, "deploy-docs"),
    (_report_before_mise_is_set_up, "check-cli"),
    (_set_up_the_runner_between_mise_and_the_report, "check-cli"),
    (_in_check_cli(withdraw_the_token_twice_before_the_report), "check-cli"),
    (
        _in_check_cli(set_up_the_runner_between_the_withdrawal_and_the_report),
        "check-cli",
    ),
    (
        _in_check_cli(a_withdrawal_that_runs_on_main_before_the_report),
        "check-cli",
    ),
]


@pytest.mark.parametrize(
    ("mutate", "broken_job"),
    _BAD_CPU_COUNT_FORM_MUTATIONS,
    ids=lambda case: getattr(case, "__name__", case),
)
def test_the_cpu_count_form_rejects_known_bad_shapes(wf, mutate, broken_job):
    bad = copy.deepcopy(wf)
    mutate(bad["jobs"])

    assert jobs_with_the_wrong_cpu_count_form(bad) == [broken_job]


def test_a_report_after_mises_withdrawal_step_has_the_right_form(wf):
    withdraw_before_the_report(wf["jobs"]["check-cli"]["steps"])

    assert jobs_with_the_wrong_cpu_count_form(wf) == []


def test_a_report_written_as_a_block_scalar_has_the_right_form(wf):
    _report_step(wf["jobs"], "check-cli")["run"] = f"{HOST_TASK_FORM}\n"

    assert jobs_with_the_wrong_cpu_count_form(wf) == []


def test_a_job_without_a_report_is_not_also_said_to_have_the_wrong_form(wf):
    _drop_the_cpu_count_report(wf["jobs"])

    assert jobs_with_the_wrong_cpu_count_form(wf) == []


def test_a_ci_experiment_workflow_is_held_to_the_cpu_count_report(tmp_path):
    shutil.copy(MAIN_WORKFLOW, tmp_path / "main.yml")
    experiment = tmp_path / "experiment.yml"
    experiment.write_text(
        yaml.safe_dump(
            {
                "on": {"push": {"branches": ["ci-experiment/**"]}},
                "jobs": {
                    "measure": {
                        "runs-on": "ubuntu-latest",
                        "steps": [{"run": "mise run test:unit"}],
                    }
                },
            }
        )
    )

    assert experiment in workflows_held_to_the_cpu_count_report(tmp_path)
    assert jobs_without_an_early_cpu_count_report(_load(experiment)) == [
        "measure"
    ]


def test_a_workflow_without_the_experiment_trigger_is_not_held():
    runtime_pin_guard = WORKFLOWS / "runtime-pin-guard.yml"

    assert runtime_pin_guard.is_file()
    assert runtime_pin_guard not in _held_workflows()
