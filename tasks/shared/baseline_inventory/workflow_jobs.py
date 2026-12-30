import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from tasks.shared.baseline_inventory.errors import (
    UnresolvableRunnerLabelsError,
)
from tasks.shared.ci_timing.errors import UnreadableRunnerOsError
from tasks.shared.ci_timing.record import NotReported, OperatingSystem
from tasks.shared.ci_timing.runner_os import operating_system_of
from tasks.shared.ci_timing.workflow import (
    JobInstance,
    Workflow,
    WorkflowJob,
    WorkflowStep,
)
from tasks.shared.mac_vm_label import MAC_VM_LABEL_PREFIX, asks_for_a_mac_vm

_MATRIX_OS = re.compile(r"^\$\{\{\s*matrix\.os\s*\}\}$")
_MATRIX_OS_SUBSTITUTED = re.compile(
    r"^\$\{\{\s*matrix\.os\s*==\s*'(?P<os>[^']+)'\s*&&\s*"
    r"'(?P<substitute>[^']+)'\s*\|\|\s*matrix\.os\s*\}\}$"
)
_EXPRESSION = "${{"
_MAC_VM_LABEL_OF_THE_RUN = re.compile(
    rf"^{re.escape(MAC_VM_LABEL_PREFIX)}"
    r"\$\{\{\s*github\.run_id\s*\}\}-[a-z0-9-]+$"
)


def _is_a_mac_vm_label(label: str) -> bool:
    if _EXPRESSION in label:
        return _MAC_VM_LABEL_OF_THE_RUN.match(label) is not None
    return asks_for_a_mac_vm((label,))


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

    @property
    def runs_in_a_mac_vm(self) -> bool:
        labels = (
            (self.runs_on,) if isinstance(self.runs_on, str) else self.runs_on
        )
        return any(_is_a_mac_vm_label(str(label)) for label in labels)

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

    def labels_of(self, instance: str) -> tuple[str, ...]:
        combination = self._combination_of(instance)
        if isinstance(self.runs_on, str):
            return (self._resolved_label(self.runs_on, combination),)
        return tuple(
            self._resolved_label(str(label), combination)
            for label in self.runs_on
        )

    def _resolved_label(
        self, runs_on: str, combination: Mapping[str, Any]
    ) -> str:
        if _EXPRESSION not in runs_on:
            return runs_on
        os = combination.get("os")
        if os is not None and _MATRIX_OS.match(runs_on):
            return str(os)
        if os is not None and (
            substituted := _MATRIX_OS_SUBSTITUTED.match(runs_on)
        ):
            if str(os) == substituted["os"]:
                return substituted["substitute"]
            return str(os)
        raise UnresolvableRunnerLabelsError(
            f"job {self.key!r} takes its runner labels from runs-on "
            f"{runs_on!r}, which resolves to no labels for its combination "
            f"{dict(combination)}; raise a bug for the inventory to "
            f"resolve it"
        )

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


def _step_spec(step: WorkflowStep) -> WorkflowStepSpec:
    return WorkflowStepSpec(
        display_name=step.display_name,
        condition=step.condition,
        command=step.command,
    )


def _job_spec(job: WorkflowJob) -> WorkflowJobSpec:
    return WorkflowJobSpec(
        key=job.key,
        listed_names=job.listed_names,
        instances=job.instances,
        runs_on=job.runs_on,
        condition=job.condition,
        needs=job.needs,
        environment=job.environment,
        steps=tuple(_step_spec(step) for step in job.steps),
    )


def workflow_jobs(text: str) -> tuple[WorkflowJobSpec, ...]:
    return tuple(_job_spec(job) for job in Workflow.parse(text).jobs)
