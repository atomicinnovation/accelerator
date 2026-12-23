from tasks.shared.ci_log_contract import RUNNER_SPEED_COMMAND
from tasks.shared.ci_timing.api_resources import ApiJob, ApiStep
from tasks.shared.ci_timing.record import Reading, Reported
from tasks.shared.ci_timing.workflow import WorkflowJob

_PROBE_COMMAND = Reported(value=RUNNER_SPEED_COMMAND)


def runs_the_probe(command: Reading[str]) -> bool:
    return command == _PROBE_COMMAND


def _execution_seconds(step: ApiStep) -> float:
    if not step.ran or step.started_at is None or step.completed_at is None:
        return 0.0
    return (step.completed_at - step.started_at).total_seconds()


def probe_step_seconds(api_job: ApiJob, workflow_job: WorkflowJob) -> float:
    mapped = workflow_job.map_steps(step.name for step in api_job.steps)
    return sum(
        (
            _execution_seconds(step)
            for step, mapped_step in zip(api_job.steps, mapped, strict=True)
            if runs_the_probe(mapped_step.command)
        ),
        start=0.0,
    )
