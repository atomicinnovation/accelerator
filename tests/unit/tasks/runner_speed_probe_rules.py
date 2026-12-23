import itertools
from collections.abc import Mapping

from tasks.shared.ci_log_contract import RUNNER_SPEED_COMMAND, RUNNER_SPEED_TASK
from tests.unit.tasks.cpu_count_report_rules import HOST_TASK, HOST_TASK_FORM
from tests.unit.tasks.mise_task_graph import tasks_run_by_step
from tests.unit.tasks.workflow_model import steps_of

PROBE_STEP_NAME = "Probe the runner's speed"
PROBE_TIMEOUT_MINUTES = 2
PROBE_STEP_KEYS = frozenset({"name", "run", "timeout-minutes"})


def _command_of(step: Mapping) -> str:
    return step.get("run", "").strip()


def reports_cpu_counts_with_mise(step: Mapping) -> bool:
    return _command_of(step) == HOST_TASK_FORM


def runs_the_probe(step: Mapping) -> bool:
    return _command_of(step) == RUNNER_SPEED_COMMAND


def is_the_probe_in_its_one_form(step: Mapping) -> bool:
    return (
        runs_the_probe(step)
        and set(step) == PROBE_STEP_KEYS
        and step["timeout-minutes"] == PROBE_TIMEOUT_MINUTES
    )


def probes_straight_after_reporting_cpu_counts(job: Mapping) -> bool:
    return any(
        reports_cpu_counts_with_mise(reports)
        and is_the_probe_in_its_one_form(probes)
        for reports, probes in itertools.pairwise(steps_of(job))
    )


def jobs_held_to_the_runner_speed_probe(workflow: Mapping) -> list[str]:
    return sorted(
        name
        for name, job in workflow["jobs"].items()
        if any(map(reports_cpu_counts_with_mise, steps_of(job)))
    )


def jobs_running_the_probe(workflow: Mapping) -> list[str]:
    return sorted(
        name
        for name, job in workflow["jobs"].items()
        if any(map(runs_the_probe, steps_of(job)))
    )


def jobs_without_a_runner_speed_probe(workflow: Mapping) -> list[str]:
    jobs = workflow["jobs"]
    return [
        name
        for name in jobs_held_to_the_runner_speed_probe(workflow)
        if not probes_straight_after_reporting_cpu_counts(jobs[name])
    ]


def _runs_a_task_other_than_the_report(step: Mapping) -> bool:
    return any(
        task not in {HOST_TASK, RUNNER_SPEED_TASK}
        for task in tasks_run_by_step(step)
    )


def probes_after_another_task(job: Mapping) -> bool:
    for step in steps_of(job):
        if runs_the_probe(step):
            return False
        if _runs_a_task_other_than_the_report(step):
            return any(map(runs_the_probe, steps_of(job)))
    return False


def jobs_probing_after_another_task(workflow: Mapping) -> list[str]:
    return sorted(
        name
        for name, job in workflow["jobs"].items()
        if probes_after_another_task(job)
    )
