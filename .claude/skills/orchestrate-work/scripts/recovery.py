"""What a run's records need after its agents and watches were lost.

recovery_of returns the changes that need no judgement, as (path, value)
pairs, and one line for each thing the coordinator still has to do.
"""

from collections.abc import Collection

from item_status import (
    POST_LANDING_STEPS,
    WATCH_STEP,
    in_agreed_order,
    is_overtaken_by_its_deferral,
    is_waited_for,
    waits_for_an_answer,
)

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
        if item["status"] == "paused" and item.get("paused_for"):
            lines.append(f"live-session {key}")
        if item.get("open_decision") or waits_for_an_answer(item):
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
    if item["status"] == "failed" and step == WATCH_STEP:
        return None if item.get("open_decision") else ("status", "ready")
    if item["status"] != "running":
        return None
    if not step:
        return "status", "done"
    if step in POST_LANDING_STEPS:
        return "status", "landed"
    if step not in STEPS_NO_WAIT_STOPS and is_waited_for(item, state):
        return "status", "blocked"
    if step == WATCH_STEP and item.get("open_decision"):
        return "status", "blocked"
    if step == WATCH_STEP or is_overtaken_by_its_deferral(item):
        return "status", "ready"
    return None


def _first_step_after_landing(item: dict[str, object]) -> str:
    return "W13" if "W13" in item.get("steps", ["W13"]) else "W14"


def _needs_an_agent(item: dict[str, object]) -> bool:
    if is_overtaken_by_its_deferral(item):
        return False
    return item["status"] == "running" or (
        item["status"] == "failed" and not item.get("open_decision")
    )


def _lacks_its_wait(item: dict[str, object], state: dict[str, object]) -> bool:
    may_lack_its_wait = item.get(
        "next"
    ) in STEPS_NO_WAIT_STOPS or not is_waited_for(item, state)
    return (
        item["status"] == "blocked"
        and may_lack_its_wait
        and not item.get("open_decision")
        and not is_overtaken_by_its_deferral(item)
    )


def _is_being_split(item: dict[str, object]) -> bool:
    return item["status"] == "running" and item.get("next") == "W2"
