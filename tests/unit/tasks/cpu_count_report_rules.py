import re
from collections.abc import Mapping
from pathlib import Path

import yaml

from tasks.shared.ci_log_contract import LOGICAL_CPUS
from tests.unit.tasks.mise_task_graph import tasks_run_by_step
from tests.unit.tasks.workflow_model import (
    MISE_ACTION,
    index_of_step_using,
    push_trigger_of,
    ref_patterns,
    steps_of,
    workflow_paths,
)

REPORT_STEP_NAME = "Report the runner's CPU counts"
HOST_TASK = "host:cpu-counts"
HOST_TASK_FORM = f"mise run {HOST_TASK}"
SHELL_FORM = f'echo "{LOGICAL_CPUS}: $(getconf _NPROCESSORS_ONLN)"'
CI_EXPERIMENT_BRANCH_PREFIX = "ci-experiment/"
ANY_CI_EXPERIMENT_BRANCH = f"{CI_EXPERIMENT_BRANCH_PREFIX}any-name"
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
    mise = index_of_step_using(job, MISE_ACTION)
    return mise is not None and mise < step_index


def follows_mise_directly(job: Mapping, step_index: int) -> bool:
    return index_of_step_using(job, MISE_ACTION) == step_index - 1


def has_the_right_form(job: Mapping, step_index: int) -> bool:
    step = steps_of(job)[step_index]
    if sets_up_mise_before(job, step_index):
        return _command_of(step) == HOST_TASK_FORM and follows_mise_directly(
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


def _matches_any_ci_experiment_branch(branch_pattern: str) -> bool:
    glob = "".join(
        ".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part)
        for part in re.split(r"(\*\*|\*)", branch_pattern)
    )
    return re.fullmatch(glob, ANY_CI_EXPERIMENT_BRANCH) is not None


def _admits_a_ci_experiment_branch(branch_pattern: str) -> bool:
    return branch_pattern.startswith(
        CI_EXPERIMENT_BRANCH_PREFIX
    ) or _matches_any_ci_experiment_branch(branch_pattern)


def is_ci_experiment_workflow(workflow: Mapping | None) -> bool:
    push = push_trigger_of(workflow)
    if push is None:
        return False
    if "branches" in push:
        return any(
            _admits_a_ci_experiment_branch(pattern)
            for pattern in ref_patterns(push, "branches")
        )
    if "branches-ignore" in push:
        return not any(
            _matches_any_ci_experiment_branch(pattern)
            for pattern in ref_patterns(push, "branches-ignore")
        )
    return "tags" not in push and "tags-ignore" not in push


def workflows_held_to_the_cpu_count_report(directory: Path) -> list[Path]:
    experiments = [
        path
        for path in workflow_paths(directory)
        if is_ci_experiment_workflow(yaml.safe_load(path.read_text()))
    ]
    return [directory / MAIN_WORKFLOW_FILENAME, *experiments]
