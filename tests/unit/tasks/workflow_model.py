import re
from collections.abc import Mapping, Sequence

RUST_CACHE_ACTION = "Swatinem/rust-cache@"
MISE_ACTION = "jdx/mise-action@"

_GITHUB_ENV_WRITE = re.compile(r'>>\s*"?\$GITHUB_ENV\b')
_ASSIGNED_NAME = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)=")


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
