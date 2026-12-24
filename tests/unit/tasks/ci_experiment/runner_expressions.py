import dataclasses
from pathlib import Path

from tasks.ci_experiment.gate_job import GATE_DIRECTORY
from tasks.ci_experiment.job_token import JOB_TOKEN
from tasks.ci_experiment.workflow import Step


def in_runner(text: str, runner_temp: Path, workspace: Path) -> str:
    return text.replace("${{ runner.temp }}", str(runner_temp)).replace(
        "${{ github.workspace }}", str(workspace)
    )


@dataclasses.dataclass(frozen=True)
class Runner:
    workspace: Path
    temp: Path
    home: Path
    job_token: str

    def resolved(self, text: str) -> str:
        return in_runner(text, self.temp, self.workspace).replace(
            JOB_TOKEN, self.job_token
        )

    @property
    def gate_directory(self) -> Path:
        return self.workspace / self.resolved(GATE_DIRECTORY)


def as_the_runner_hands_it(step: Step, runner: Runner) -> Step:
    def resolved(value: object) -> object:
        if isinstance(value, str):
            return runner.resolved(value)
        if isinstance(value, dict):
            return {key: resolved(item) for key, item in value.items()}
        return value

    definition = resolved(dict(step.definition))
    assert isinstance(definition, dict)
    if not runner.job_token and "env" in definition:
        definition["env"] = _without_the_missing_job_token(
            step.definition["env"], definition["env"]
        )
    return Step(definition)


def _without_the_missing_job_token(
    declared: dict[str, object], resolved: dict[str, object]
) -> dict[str, object]:
    return {
        name: value
        for name, value in resolved.items()
        if declared[name] != JOB_TOKEN
    }
