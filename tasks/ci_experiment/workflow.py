import dataclasses
from collections.abc import Iterator, Mapping
from typing import Any, Self, override

import yaml

from .yaml_documents import load_yaml

RUST_CACHE_ACTION = "Swatinem/rust-cache"
MISE_ACTION = "jdx/mise-action"
CHECKOUT_ACTION = "actions/checkout"

TRIGGERS_KEY = "on"
REPOSITORY_DEFAULT_PERMISSIONS = None
WRITE = "write"
WRITE_ALL = "write-all"

type Document = dict[str, Any]


class UnreadableWorkflowError(ValueError):
    pass


@dataclasses.dataclass(frozen=True)
class Permissions:
    granted: str | Mapping[str, str] | None

    @property
    def is_repository_default(self) -> bool:
        return self.granted is REPOSITORY_DEFAULT_PERMISSIONS

    @property
    def is_write_all(self) -> bool:
        return self.granted == WRITE_ALL

    def writes(self, scope: str) -> bool:
        if isinstance(self.granted, Mapping):
            return self.granted.get(scope) == WRITE
        return self.is_write_all

    def written_scopes(self) -> frozenset[str]:
        if isinstance(self.granted, Mapping):
            return frozenset(
                scope for scope, level in self.granted.items() if level == WRITE
            )
        return frozenset()


@dataclasses.dataclass(frozen=True)
class Step:
    definition: Mapping[str, Any]

    @property
    def name(self) -> str:
        return str(self.definition.get("name") or self.uses or "a step")

    @property
    def uses(self) -> str | None:
        uses = self.definition.get("uses")
        return uses if isinstance(uses, str) else None

    @property
    def action(self) -> str | None:
        return None if self.uses is None else self.uses.partition("@")[0]

    @property
    def ref(self) -> str | None:
        return None if self.uses is None else self.uses.partition("@")[2]

    @property
    def inputs(self) -> Mapping[str, Any]:
        inputs = self.definition.get("with")
        return inputs if isinstance(inputs, Mapping) else {}

    @property
    def run_text(self) -> str:
        return str(self.definition.get("run") or "")

    @property
    def condition(self) -> object:
        return self.definition.get("if")

    @property
    def continues_on_error(self) -> bool:
        return bool(self.definition.get("continue-on-error"))


@dataclasses.dataclass(frozen=True)
class Job:
    id: str
    definition: Mapping[str, Any]
    workflow_permissions: Permissions

    @property
    def needs(self) -> tuple[str, ...]:
        needs = self.definition.get("needs")
        if needs is None:
            return ()
        if isinstance(needs, str):
            return (needs,)
        return tuple(str(need) for need in needs)

    @property
    def environment_name(self) -> str | None:
        environment = self.definition.get("environment")
        if isinstance(environment, Mapping):
            return str(environment.get("name"))
        return None if environment is None else str(environment)

    @property
    def effective_permissions(self) -> Permissions:
        if "permissions" in self.definition:
            return Permissions(self.definition["permissions"])
        return self.workflow_permissions

    @property
    def steps(self) -> tuple[Step, ...]:
        return tuple(Step(step) for step in self.definition.get("steps") or [])

    @property
    def condition(self) -> object:
        return self.definition.get("if")

    @property
    def continues_on_error(self) -> bool:
        return bool(self.definition.get("continue-on-error"))


@dataclasses.dataclass(frozen=True)
class Workflow:
    document: Document

    @classmethod
    def load(cls, text: str) -> Self:
        try:
            loaded = load_yaml(text)
        except yaml.YAMLError as error:
            raise UnreadableWorkflowError(str(error)) from error
        if not isinstance(loaded, dict):
            raise UnreadableWorkflowError("the document is not a mapping")
        document: Document = {
            TRIGGERS_KEY if key is True else str(key): value
            for key, value in loaded.items()
        }
        _require_a_readable_shape(document)
        return cls(document)

    def dump(self) -> str:
        document = {
            _TriggersKey() if key == TRIGGERS_KEY else key: value
            for key, value in self.document.items()
        }
        return yaml.dump(
            document,
            Dumper=_WorkflowDumper,
            sort_keys=False,
            default_flow_style=False,
            width=1000,
        )

    @property
    def triggers(self) -> object:
        return self.document.get(TRIGGERS_KEY)

    @property
    def permissions(self) -> Permissions:
        return Permissions(self.document.get("permissions"))

    @property
    def jobs(self) -> dict[str, Job]:
        return {
            job_id: Job(job_id, definition, self.permissions)
            for job_id, definition in (self.document.get("jobs") or {}).items()
        }

    def all_steps(self) -> Iterator[tuple[Job, Step]]:
        for job in self.jobs.values():
            for step in job.steps:
                yield job, step


def _require_a_readable_shape(document: Document) -> None:
    if not isinstance(document.get(TRIGGERS_KEY), _READABLE_TRIGGERS):
        raise UnreadableWorkflowError("its triggers are not readable")
    jobs = document.get("jobs")
    if not isinstance(jobs, dict) or not all(
        isinstance(job, dict) for job in jobs.values()
    ):
        raise UnreadableWorkflowError("its jobs are not a mapping of jobs")


_READABLE_TRIGGERS: tuple[type, ...] = (str, list, dict)


class _TriggersKey(str):
    __slots__: tuple[str, ...] = ()

    def __new__(cls) -> Self:
        return super().__new__(cls, TRIGGERS_KEY)


class _WorkflowDumper(yaml.SafeDumper):
    @override
    def ignore_aliases(self, data: object) -> bool:
        return True


def _represent_triggers_key(
    dumper: yaml.SafeDumper, _: _TriggersKey
) -> yaml.ScalarNode:
    return dumper.represent_scalar("tag:yaml.org,2002:bool", TRIGGERS_KEY)


def _represent_text(dumper: yaml.SafeDumper, text: str) -> yaml.ScalarNode:
    style = "|" if "\n" in text else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", text, style=style)


_WorkflowDumper.add_representer(_TriggersKey, _represent_triggers_key)
_WorkflowDumper.add_representer(str, _represent_text)
