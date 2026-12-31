from collections.abc import Mapping
from pathlib import Path

from tasks.ci_experiment.branches import run_by_experiment_pushes
from tasks.ci_experiment.measured_setup import has_its_tools_installed_by_mise
from tasks.ci_experiment.workflow import Step
from tasks.shared.ci_log_contract import LOGICAL_CPUS
from tasks.shared.yaml_documents import load_yaml
from tests.unit.tasks.mise_task_graph import tasks_run_by_step
from tests.unit.tasks.workflow_model import (
    MISE_ACTION_USES_PREFIX,
    index_of_step_using,
    steps_of,
    workflow_paths,
)

REPORT_STEP_NAME = "Report the runner's CPU counts"
HOST_TASK = "host:cpu-counts"
HOST_TASK_FORM = f"mise run {HOST_TASK}"
SHELL_FORM = f'echo "{LOGICAL_CPUS}: $(getconf _NPROCESSORS_ONLN)"'
MAIN_WORKFLOW_FILENAME = "main.yml"


def _command_of(step: Mapping) -> str:
    return step.get("run", "").strip()


def reports_cpu_counts(step: Mapping) -> bool:
    return (
        _command_of(step) in {HOST_TASK_FORM, SHELL_FORM}
        and "if" not in step
        and not step.get("continue-on-error")
    )


def runs_another_task(step: Mapping) -> bool:
    return any(task != HOST_TASK for task in tasks_run_by_step(step))


def reports_before_any_other_task(job: Mapping) -> bool:
    for step in steps_of(job):
        if reports_cpu_counts(step):
            return True
        if runs_another_task(step):
            return False
    return False


def jobs_without_an_early_cpu_count_report(workflow: Mapping) -> list[str]:
    return sorted(
        name
        for name, job in workflow["jobs"].items()
        if not reports_before_any_other_task(job)
    )


def sets_up_mise_before(job: Mapping, step_index: int) -> bool:
    mise = index_of_step_using(job, MISE_ACTION_USES_PREFIX)
    return mise is not None and mise < step_index


def follows_mise_once_its_tools_are_installed(
    job: Mapping, step_index: int
) -> bool:
    steps = [Step(step) for step in steps_of(job)]
    return has_its_tools_installed_by_mise(steps, step_index)


def has_the_right_form(job: Mapping, step_index: int) -> bool:
    step = steps_of(job)[step_index]
    if sets_up_mise_before(job, step_index):
        return _command_of(
            step
        ) == HOST_TASK_FORM and follows_mise_once_its_tools_are_installed(
            job, step_index
        )
    return _command_of(step) == SHELL_FORM and step.get("shell") == "bash"


def _report_indices(job: Mapping) -> list[int]:
    return [
        index
        for index, step in enumerate(steps_of(job))
        if reports_cpu_counts(step)
    ]


def jobs_with_the_wrong_cpu_count_form(workflow: Mapping) -> list[str]:
    return sorted(
        name
        for name, job in workflow["jobs"].items()
        if (reports := _report_indices(job))
        and not any(has_the_right_form(job, index) for index in reports)
    )


def is_ci_experiment_workflow(workflow: Mapping | None) -> bool:
    workflow = workflow or {}
    return run_by_experiment_pushes(workflow.get(True, workflow.get("on")))


def workflows_held_to_the_cpu_count_report(directory: Path) -> list[Path]:
    experiments = [
        path
        for path in workflow_paths(directory)
        if is_ci_experiment_workflow(load_yaml(path.read_text()))
    ]
    return [directory / MAIN_WORKFLOW_FILENAME, *experiments]
