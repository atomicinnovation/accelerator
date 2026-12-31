import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Any, Self

import yaml

from tasks.shared.ci_timing.errors import (
    UnmappedJobError,
    UnreadableWorkflowFileError,
)
from tasks.shared.ci_timing.job_log import POST_STEP_OPENING, RUN_HEADER
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reading,
    Reported,
    RunEvent,
)
from tasks.shared.yaml_documents import load_yaml

REQUIRED_CHECKS_GATE_NAME = "CI passed"
PRERELEASE_JOB_KEY = "prerelease"
APPROVE_RELEASE_JOB_KEY = "approve-release"
RELEASE_JOB_KEY = "release"
_GITHUB_SUPPLIED_STEPS = frozenset({"Set up job", "Complete job"})
_POST_STEP_PREFIX = "Post "
_MATRIX_EXPRESSION = re.compile(r"\$\{\{\s*matrix\.(?P<key>[\w-]+)\s*\}\}")
_MATRIX_CONTROLS = frozenset({"include", "exclude"})

type Combination = dict[str, Any]
type Environment = tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class UnreadableEnvironment:
    expression: str


def _environment_of(
    definition: Mapping[str, Any],
) -> Environment | UnreadableEnvironment:
    declared = definition.get("env")
    if declared is None:
        return ()
    if not isinstance(declared, Mapping):
        return UnreadableEnvironment(str(declared))
    return tuple(
        sorted(
            (str(name), _environment_value(value))
            for name, value in declared.items()
        )
    )


def _environment_value(value: object) -> str:
    if value is None:
        return ""
    return _matrix_value(value)


@dataclass(frozen=True, slots=True)
class MappedStep:
    command: Reading[str]
    opened_by: str | None


@dataclass(frozen=True, slots=True)
class WorkflowStep:
    name: str | None
    run: str | None
    uses: str | None
    condition: str | None
    env: Environment | UnreadableEnvironment = ()

    @classmethod
    def from_yaml(cls, step: Mapping[str, Any]) -> Self:
        return cls(
            step.get("name"),
            step.get("run"),
            step.get("uses"),
            step.get("if"),
            _environment_of(step),
        )

    @property
    def _invocation(self) -> str:
        if self.run is not None:
            return self.run.strip().splitlines()[0]
        return str(self.uses)

    @property
    def display_name(self) -> str:
        return self.name or f"Run {self._invocation}"

    @property
    def command(self) -> str:
        return self.run.strip() if self.run is not None else str(self.uses)

    @property
    def mapped(self) -> MappedStep:
        return MappedStep(
            command=Reported(value=self.command),
            opened_by=f"{RUN_HEADER}{self._invocation}",
        )


def _github_supplied(opened_by: str | None) -> MappedStep:
    return MappedStep(
        command=NotReported(reason=NotReportedReason.GITHUB_SUPPLIED_STEP),
        opened_by=opened_by,
    )


_UNMATCHED_STEP = MappedStep(
    command=NotReported(reason=NotReportedReason.NO_WORKFLOW_STEP),
    opened_by=None,
)


def _matrix_value(value: object) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def _combinations(matrix: object) -> list[Combination]:
    if not isinstance(matrix, dict):
        return []
    axes = {k: v for k, v in matrix.items() if k not in _MATRIX_CONTROLS}
    if not all(isinstance(values, list) for values in axes.values()):
        return []
    combinations: list[Combination] = (
        [
            dict(zip(axes, values, strict=True))
            for values in product(*axes.values())
        ]
        if axes
        else []
    )
    for excluded in matrix.get("exclude") or []:
        combinations = [
            combination
            for combination in combinations
            if not all(combination.get(k) == v for k, v in excluded.items())
        ]
    added: list[Combination] = []
    for included in matrix.get("include") or []:
        extendable = [
            combination
            for combination in combinations
            if all(
                k not in axes or combination[k] == v
                for k, v in included.items()
            )
        ]
        for combination in extendable:
            combination.update(included)
        if not extendable:
            added.append(dict(included))
    return combinations + added


def _rendered(name: str, combination: Combination) -> str:
    if _MATRIX_EXPRESSION.search(name):
        return _MATRIX_EXPRESSION.sub(
            lambda used: _matrix_value(combination.get(used["key"], "")), name
        )
    values = ", ".join(_matrix_value(value) for value in combination.values())
    return f"{name} ({values})"


@dataclass(frozen=True, slots=True)
class JobInstance:
    name: str
    combination: Combination


def job_instances(key: str, job: Mapping[str, Any]) -> tuple[JobInstance, ...]:
    display_name = str(job.get("name") or key)
    matrix = (job.get("strategy") or {}).get("matrix")
    return tuple(
        JobInstance(_rendered(display_name, combination), combination)
        for combination in _combinations(matrix)
    ) or (JobInstance(display_name, {}),)


def _needs(job: Mapping[str, Any]) -> tuple[str, ...]:
    needs = job.get("needs") or ()
    return (needs,) if isinstance(needs, str) else tuple(needs)


def _concurrency_group(job: Mapping[str, Any]) -> str | None:
    concurrency = job.get("concurrency")
    if isinstance(concurrency, Mapping):
        return concurrency.get("group")
    return concurrency


def _runs_on(job: Mapping[str, Any]) -> str | tuple[str, ...]:
    runs_on = job.get("runs-on") or ()
    if isinstance(runs_on, str):
        return runs_on
    if isinstance(runs_on, Mapping):
        return _runs_on({"runs-on": runs_on.get("labels")})
    return tuple(str(label) for label in runs_on)


def _environment(job: Mapping[str, Any]) -> str | None:
    environment = job.get("environment")
    if isinstance(environment, Mapping):
        return environment.get("name")
    return environment


@dataclass(frozen=True, slots=True)
class WorkflowJob:
    key: str
    listed_names: frozenset[str]
    instance_names: frozenset[str]
    steps: tuple[WorkflowStep, ...]
    needs: tuple[str, ...]
    concurrency_group: str | None
    instances: tuple[JobInstance, ...]
    runs_on: str | tuple[str, ...]
    condition: str | None
    environment: str | None
    env: Environment | UnreadableEnvironment = ()

    @classmethod
    def from_yaml(cls, key: str, job: Mapping[str, Any]) -> Self:
        display_name = str(job.get("name") or key)
        instances = job_instances(key, job)
        instance_names = frozenset(instance.name for instance in instances)
        return cls(
            key=key,
            listed_names=instance_names | {display_name},
            instance_names=instance_names,
            steps=tuple(
                WorkflowStep.from_yaml(step) for step in job.get("steps") or ()
            ),
            needs=_needs(job),
            concurrency_group=_concurrency_group(job),
            instances=instances,
            runs_on=_runs_on(job),
            condition=job.get("if"),
            environment=_environment(job),
            env=_environment_of(job),
        )

    def map_steps(
        self, api_step_names: Iterable[str]
    ) -> tuple[MappedStep, ...]:
        unclaimed = list(self.steps)

        def mapped(name: str) -> MappedStep:
            if name in _GITHUB_SUPPLIED_STEPS:
                return _github_supplied(None)
            if name.startswith(_POST_STEP_PREFIX):
                return _github_supplied(POST_STEP_OPENING)
            for step in unclaimed:
                if step.display_name == name:
                    unclaimed.remove(step)
                    return step.mapped
            return _UNMATCHED_STEP

        return tuple(mapped(name) for name in api_step_names)


@dataclass(frozen=True, slots=True)
class Workflow:
    triggers: frozenset[str]
    jobs: tuple[WorkflowJob, ...]
    env: Environment | UnreadableEnvironment = ()

    @classmethod
    def parse(cls, text: str) -> Self:
        document = load_yaml(text)
        triggers = document.get(True) or {}
        return cls(
            triggers=frozenset(
                [triggers] if isinstance(triggers, str) else triggers
            ),
            jobs=tuple(
                WorkflowJob.from_yaml(key, job)
                for key, job in (document.get("jobs") or {}).items()
            ),
            env=_environment_of(document),
        )

    def job_named(self, api_name: str) -> WorkflowJob:
        for job in self.jobs:
            if api_name in job.listed_names:
                return job
        raise UnmappedJobError(
            f"GitHub lists a job {api_name!r} that no job of the workflow "
            f"file names"
        )

    def required_checks_gate(self) -> WorkflowJob | None:
        return next(
            (
                job
                for job in self.jobs
                if REQUIRED_CHECKS_GATE_NAME in job.listed_names
            ),
            None,
        )

    def prerelease(self) -> WorkflowJob | None:
        return self.job_keyed(PRERELEASE_JOB_KEY)

    def main_run_prerelease(self, event: RunEvent) -> WorkflowJob | None:
        if event is not RunEvent.PUSH:
            return None
        return self.prerelease()

    def needs_closure(self, job: WorkflowJob) -> frozenset[str]:
        closure: set[str] = set()
        pending = [job.key]
        while pending:
            current = pending.pop()
            if current in closure:
                continue
            closure.add(current)
            if (needed := self.job_keyed(current)) is not None:
                pending.extend(needed.needs)
        return frozenset(closure)

    def job_keyed(self, key: str) -> WorkflowJob | None:
        return next((job for job in self.jobs if job.key == key), None)

    def group_of(self, api_name: str) -> str | None:
        return next(
            (
                job.concurrency_group
                for job in self.jobs
                if api_name in job.listed_names
            ),
            None,
        )

    def declares_group(self, api_name: str, group: str) -> bool:
        return self.group_of(api_name) == group


def read_workflow_file(path: Path) -> Workflow:
    try:
        text = path.read_text()
    except OSError as error:
        raise UnreadableWorkflowFileError(
            f"{path} cannot be read as a workflow: {error.strerror}"
        ) from error
    try:
        document = load_yaml(text)
    except yaml.YAMLError as error:
        raise UnreadableWorkflowFileError(
            f"{path} is not YAML: {error}"
        ) from error
    if not isinstance(document, dict):
        raise UnreadableWorkflowFileError(
            f"{path} is not a workflow: it holds no mapping of jobs"
        )
    return Workflow.parse(text)
