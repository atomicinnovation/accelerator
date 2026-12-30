"""What a run's records need after its agents and watches were lost.

recovery_of returns the changes that need no judgement, as (path, value)
pairs, and one line for each thing the coordinator still has to do.
"""

from collections.abc import Collection

from item_status import (
    POST_LANDING_STEPS,
    WATCH_STEP,
    in_agreed_order,
    is_waited_for,
)

DEFERRAL_HOLDS = frozenset({"deferral", "take-back"})
STEPS_A_DEFERRAL_NEEDS = frozenset({"W1", "W1.1", "W2"})
STEPS_NO_WAIT_STOPS = frozenset({"W1", "W1.1"})


def recovery_of(
    state: dict[str, object], live: Collection[str]
) -> tuple[list[tuple[str, object]], list[str]]:
    changes = []
    lines = ["ask run"] if state.get("open_decision") else []
    for key, item in in_agreed_order(state.get("items", {})):
        correction = None if key in live else _correction(item, state)
        if correction:
            field, value = correction
            changes.append((f"items/{key}/{field}", value))
        elif key not in live and _needs_an_agent(item):
            lines.append(f"resume {key} {item['next']}")
        elif key not in live and _lacks_its_wait(item, state):
            lines.append(f"recheck {key}")
        if item.get("paused_for"):
            lines.append(f"live-session {key}")
        if item.get("open_decision") or _waits_for_an_answer(item):
            lines.append(f"ask {key}")
        if item.get("split_off") and not _is_being_split(item):
            lines.append(f"split-off {key}")
        if item.get("proposals"):
            lines.append(f"proposals {key}")
    return changes, lines


def _correction(
    item: dict[str, object], state: dict[str, object]
) -> tuple[str, str] | None:
    step = item.get("next")
    if item["status"] == "landed" and step and step not in POST_LANDING_STEPS:
        return "next", _first_step_after_landing(item)
    if item["status"] != "running":
        return None
    if step in POST_LANDING_STEPS:
        return "status", "landed"
    if step not in STEPS_NO_WAIT_STOPS and is_waited_for(item, state):
        return "status", "blocked"
    if step == WATCH_STEP or _is_overtaken_by_its_deferral(item):
        return "status", "ready"
    return None


def _first_step_after_landing(item: dict[str, object]) -> str:
    return "W13" if "W13" in item.get("steps", ["W13"]) else "W14"


def _needs_an_agent(item: dict[str, object]) -> bool:
    if _is_overtaken_by_its_deferral(item):
        return False
    return item["status"] == "running" or (
        item["status"] == "failed" and not item.get("open_decision")
    )


def _lacks_its_wait(item: dict[str, object], state: dict[str, object]) -> bool:
    return (
        item["status"] == "blocked"
        and not is_waited_for(item, state)
        and not _is_overtaken_by_its_deferral(item)
    )


def _waits_for_an_answer(item: dict[str, object]) -> bool:
    return (
        item["status"] in {"needs-user", "paused"}
        and not item.get("paused_for")
        and not _is_overtaken_by_its_deferral(item)
    )


def _is_overtaken_by_its_deferral(item: dict[str, object]) -> bool:
    return (
        item.get("on_hold") in DEFERRAL_HOLDS
        and item.get("next") not in STEPS_A_DEFERRAL_NEEDS
    )


def _is_being_split(item: dict[str, object]) -> bool:
    return item["status"] == "running" and item.get("next") == "W2"
