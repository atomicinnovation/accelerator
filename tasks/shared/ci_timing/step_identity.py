import re
from dataclasses import dataclass
from typing import Final, override

from tasks.shared.ci_log_contract import RUNNER_SPEED_TASK
from tasks.shared.ci_timing.record import Reported, StepRecord
from tasks.shared.ci_timing.workflow import WorkflowStep

_INVOCATION_SEPARATOR = re.compile(r"\n|&&")
_TASK_INVOCATION = re.compile(r"mise run (?P<tasks>\S.*)")
_PARALLEL_TASK_SEPARATOR = " ::: "
_REPOSITORY_ACTION = re.compile(r"(?P<action>[\w.-]+/[\w.-]+(?:/[^@]+)?)@.+")
_WHOLE_REFERENCE_ACTION_PREFIXES = ("./", "docker://")


@dataclass(frozen=True, slots=True)
class TaskRun:
    tasks: tuple[str, ...]

    @override
    def __str__(self) -> str:
        return ", ".join(self.tasks)


@dataclass(frozen=True, slots=True)
class ActionUse:
    action: str

    @override
    def __str__(self) -> str:
        return self.action


@dataclass(frozen=True, slots=True)
class ShellCommand:
    text: str

    @override
    def __str__(self) -> str:
        return self.text.splitlines()[0]


type StepIdentity = TaskRun | ActionUse | ShellCommand

PROBE_IDENTITY: Final = TaskRun((RUNNER_SPEED_TASK,))


def _action_used(reference: str) -> ActionUse | None:
    if reference.startswith(_WHOLE_REFERENCE_ACTION_PREFIXES):
        return ActionUse(reference)
    if repository_action := _REPOSITORY_ACTION.fullmatch(reference):
        return ActionUse(repository_action["action"])
    return None


def _tasks_run(run: str) -> TaskRun | None:
    invocations = [
        invocation.strip()
        for invocation in _INVOCATION_SEPARATOR.split(run)
        if invocation.strip()
    ]
    task_invocations = [
        _TASK_INVOCATION.fullmatch(invocation) for invocation in invocations
    ]
    if not all(task_invocations):
        return None
    return TaskRun(
        tuple(
            task.strip()
            for invocation in task_invocations
            if invocation is not None
            for task in invocation["tasks"].split(_PARALLEL_TASK_SEPARATOR)
        )
    )


def identity_of_command(command: str) -> StepIdentity:
    text = command.strip()
    whitespace_free = not any(character.isspace() for character in text)
    if whitespace_free and (action := _action_used(text)) is not None:
        return action
    return _tasks_run(text) or ShellCommand(text)


def identity_of_definition(step: WorkflowStep) -> StepIdentity:
    return identity_of_command(step.command)


def identity_of_step_record(step: StepRecord) -> StepIdentity | None:
    if not isinstance(step.command, Reported):
        return None
    return identity_of_command(step.command.value)
