import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import yaml

from tasks.shared.ci_timing.errors import UnreadableRunnerOsError
from tasks.shared.ci_timing.reading import operating_system_of
from tasks.shared.ci_timing.record import NotReported, OperatingSystem
from tasks.shared.ci_timing.workflow import (
    JobInstance,
    Workflow,
    WorkflowJob,
    WorkflowStep,
    job_instances,
)

_MATRIX_OS = re.compile(r"^\$\{\{\s*matrix\.os\s*\}\}$")


@dataclass(frozen=True, slots=True)
class WorkflowStepSpec:
    display_name: str
    condition: str | None
    command: str


@dataclass(frozen=True, slots=True)
class WorkflowJobSpec:
    key: str
    listed_names: frozenset[str]
    instances: tuple[JobInstance, ...]
    runs_on: str | Sequence[str]
    condition: str | None
    needs: tuple[str, ...]
    environment: str | None
    steps: tuple[WorkflowStepSpec, ...]

    @property
    def instance_names(self) -> tuple[str, ...]:
        return tuple(instance.name for instance in self.instances)

    def os_of(self, instance: str) -> OperatingSystem:
        combination = self._combination_of(instance)
        labels = self._labels(combination)
        os = operating_system_of(labels)
        if isinstance(os, NotReported):
            raise UnreadableRunnerOsError(
                f"job {self.key!r} never ran, and no OS can be read from "
                f"its runs-on labels {list(labels)}; give the job a literal "
                f"runs-on label, or ${{{{ matrix.os }}}} over literal labels"
            )
        return os.value

    def _combination_of(self, instance: str) -> Mapping[str, Any]:
        for candidate in self.instances:
            if candidate.name == instance:
                return candidate.combination
        message = f"job {self.key!r} has no instance {instance!r}"
        raise ValueError(message)

    def _labels(self, combination: Mapping[str, Any]) -> tuple[str, ...]:
        if isinstance(self.runs_on, str):
            if _MATRIX_OS.match(self.runs_on) and "os" in combination:
                return (str(combination["os"]),)
            return (self.runs_on,)
        return tuple(str(label) for label in self.runs_on)


def _environment(job: Mapping[str, Any]) -> str | None:
    environment = job.get("environment")
    if isinstance(environment, Mapping):
        return environment.get("name")
    return environment


def _step_spec(
    step: Mapping[str, Any], parsed: WorkflowStep
) -> WorkflowStepSpec:
    return WorkflowStepSpec(
        display_name=parsed.display_name,
        condition=step.get("if"),
        command=parsed.command,
    )


def _job_spec(
    key: str, job: Mapping[str, Any], parsed: WorkflowJob
) -> WorkflowJobSpec:
    return WorkflowJobSpec(
        key=key,
        listed_names=parsed.listed_names,
        instances=job_instances(key, job),
        runs_on=job.get("runs-on") or (),
        condition=job.get("if"),
        needs=parsed.needs,
        environment=_environment(job),
        steps=tuple(
            _step_spec(step, parsed_step)
            for step, parsed_step in zip(
                job.get("steps") or (), parsed.steps, strict=True
            )
        ),
    )


def workflow_jobs(text: str) -> tuple[WorkflowJobSpec, ...]:
    jobs = (yaml.safe_load(text).get("jobs") or {}).items()
    return tuple(
        _job_spec(key, job, parsed)
        for (key, job), parsed in zip(
            jobs, Workflow.parse(text).jobs, strict=True
        )
    )
