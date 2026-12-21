import dataclasses
from collections.abc import Mapping
from typing import Any

from .workflow import MISE_ACTION, RUST_CACHE_ACTION, Step

EXPERIMENT_CACHE_PREFIX = "ci-experiment-"
CACHING_SETUP_ACTIONS = frozenset(
    {
        "actions/setup-go",
        "actions/setup-node",
        "actions/setup-python",
        "actions/setup-java",
    }
)


@dataclasses.dataclass(frozen=True)
class RestoreOnlyForm:
    action: str | None = None
    inputs: Mapping[str, object] = dataclasses.field(
        default_factory=dict[str, object]
    )

    def of(self, step: Step) -> dict[str, Any]:
        restoring = dict(step.definition)
        if self.action is not None:
            restoring["uses"] = f"{self.action}@{step.ref}"
        if self.inputs:
            restoring["with"] = {**step.inputs, **self.inputs}
        return restoring


@dataclasses.dataclass(frozen=True)
class CacheAction:
    key_inputs: tuple[str, ...]
    default_key: str = ""
    save_switches: tuple[str, ...] = ()
    saves: bool = True
    restore_only: RestoreOnlyForm | None = RestoreOnlyForm()

    def saves_in(self, step: Step) -> bool:
        return self.saves and not any(
            is_switched_off(step.inputs.get(switch))
            for switch in self.save_switches
        )

    def effective_key(self, step: Step) -> str:
        return next(
            (
                str(step.inputs[name])
                for name in self.key_inputs
                if step.inputs.get(name)
            ),
            self.default_key,
        )

    def saving_under(self, step: Step, prefix: str) -> dict[str, Any]:
        saving = dict(step.definition)
        saving["with"] = {
            **step.inputs,
            self._input_holding_the_key(step): prefix
            + self.effective_key(step),
        }
        return saving

    def _input_holding_the_key(self, step: Step) -> str:
        *overriding, defaulted = self.key_inputs
        return next(
            (name for name in overriding if step.inputs.get(name)), defaulted
        )


CACHE_ACTIONS: Mapping[str, CacheAction] = {
    RUST_CACHE_ACTION: CacheAction(
        key_inputs=("prefix-key",),
        default_key="v0-rust",
        save_switches=("save-if",),
        restore_only=RestoreOnlyForm(inputs={"save-if": False}),
    ),
    MISE_ACTION: CacheAction(
        key_inputs=("cache_key", "cache_key_prefix"),
        default_key="mise-v1",
        save_switches=("cache", "cache_save"),
        restore_only=RestoreOnlyForm(inputs={"cache_save": False}),
    ),
    "actions/cache": CacheAction(
        key_inputs=("key",),
        restore_only=RestoreOnlyForm(action="actions/cache/restore"),
    ),
    "actions/cache/save": CacheAction(key_inputs=("key",), restore_only=None),
    "actions/cache/restore": CacheAction(key_inputs=("key",), saves=False),
}


def is_switched_off(value: object) -> bool:
    return value is False or str(value).strip().lower() in {"false", ""}


def is_cache_step(step: Step) -> bool:
    action = step.action
    if action is None:
        return False
    owner_and_repository = "/".join(action.split("/")[:2])
    if action in CACHE_ACTIONS or "cache" in owner_and_repository.lower():
        return True
    if action in CACHING_SETUP_ACTIONS:
        return not is_switched_off(step.inputs.get("cache", True))
    return any(
        "cache" in name.lower() and not _is_unset(value)
        for name, value in step.inputs.items()
    )


def _is_unset(value: object) -> bool:
    return value is None or is_switched_off(value)
