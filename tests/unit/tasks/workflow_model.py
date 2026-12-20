import re
from collections.abc import Mapping, Sequence
from pathlib import Path

RUST_CACHE_ACTION = "Swatinem/rust-cache@"
MISE_ACTION = "jdx/mise-action@"
CHECKOUT_ACTION = "actions/checkout@"

_GITHUB_ENV_WRITE = re.compile(r'>>\s*"?\$GITHUB_ENV\b')
_ASSIGNED_NAME = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)=")
_ASSIGNMENT = re.compile(
    r"\b(?P<name>[A-Za-z_][A-Za-z0-9_]*)="
    r"(?:\$\{?(?P<variable>[A-Za-z_][A-Za-z0-9_]*)\}?(?=[\"\s])|(?P<raw>\S*))"
)


def steps_of(job: Mapping) -> Sequence[Mapping]:
    return job.get("steps") or []


def index_of_step_using(job: Mapping, action: str) -> int | None:
    return next(
        (
            index
            for index, step in enumerate(steps_of(job))
            if step.get("uses", "").startswith(action)
        ),
        None,
    )


def index_of_step_with_id(job: Mapping, step_id: str) -> int | None:
    return next(
        (
            index
            for index, step in enumerate(steps_of(job))
            if step.get("id") == step_id
        ),
        None,
    )


def variables_set_by(step: Mapping) -> frozenset[str]:
    written = {
        name
        for line in step.get("run", "").splitlines()
        if _GITHUB_ENV_WRITE.search(line)
        for name in _ASSIGNED_NAME.findall(line)
    }
    return frozenset(step.get("env") or {}) | written


def github_env_writes(step: Mapping) -> Mapping[str, str]:
    environment = step.get("env") or {}
    writes = {}
    for line in step.get("run", "").splitlines():
        if _GITHUB_ENV_WRITE.search(line):
            for assignment in _ASSIGNMENT.finditer(line):
                variable = assignment["variable"]
                writes[assignment["name"]] = (
                    environment.get(variable, f"${variable}")
                    if variable
                    else assignment["raw"]
                )
    return writes


def push_branches_of(workflow: Mapping | None) -> tuple[str, ...]:
    workflow = workflow or {}
    triggers = workflow.get(True, workflow.get("on"))
    if not isinstance(triggers, Mapping):
        return ()
    push = triggers.get("push")
    if not isinstance(push, Mapping):
        return ()
    branches = push.get("branches") or ()
    return (branches,) if isinstance(branches, str) else tuple(branches)


def workflow_paths(directory: Path) -> list[Path]:
    return sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])
