"""What a run item's record means for the run."""

import re
from datetime import datetime

SETTLED = frozenset({"landed", "done"})
DEFERRED = "deferred"
WATCH_STEP = "L7"
PREPARATION_STEPS = frozenset({"W1", "W1.1", "W2", "W3", "W4"})
POST_LANDING_STEPS = frozenset({"W13", "W14"})
STEPS_NO_DEPENDENCY_HOLDS = PREPARATION_STEPS | POST_LANDING_STEPS
STEPS_NO_WAIT_STOPS = frozenset({"W1", "W1.1"})
DEFERRAL_HOLDS = frozenset({"deferral", "take-back"})
STEPS_A_DEFERRAL_NEEDS = frozenset({"W1", "W1.1", "W2"})
APPROVAL_LEVEL = 3
HIGHEST_LEVEL = 5
USER_MERGE = "user-merge"
ANOTHER_HEAD = "head {} is not the approved commit {}"
STALE = "stale: {}"
COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def is_settled(item: dict[str, object]) -> bool:
    return item["status"] in SETTLED


def is_deferred(item: dict[str, object]) -> bool:
    return item["status"] == DEFERRED


def is_closed_for_this_run(item: dict[str, object]) -> bool:
    return is_settled(item) or is_deferred(item)


def has_merged(item: dict[str, object]) -> bool:
    return is_settled(item) or item.get("next") in POST_LANDING_STEPS


def item_named(
    name: object, items: dict[str, object]
) -> dict[str, object] | None:
    if name is None:
        return None
    key_or_work_item = str(name)
    if key_or_work_item in items:
        return items[key_or_work_item]
    return next(
        (
            item
            for item in items.values()
            if str(item.get("work_item")) == key_or_work_item
        ),
        None,
    )


def in_agreed_order(
    items: dict[str, dict[str, object]],
) -> list[tuple[str, dict[str, object]]]:
    return sorted(
        items.items(), key=lambda entry: (entry[1].get("order", 0), entry[0])
    )


def has_a_standing_wait(
    item: dict[str, object],
    state: dict[str, object],
    released: str | None = None,
) -> bool:
    return bool(_waits_of(item, state, released))


def _waits_of(
    item: dict[str, object],
    state: dict[str, object],
    released: str | None = None,
) -> list[dict[str, object]]:
    return [
        wait
        for name, wait in state.get("waits", {}).items()
        if name != released
        and item_named(wait.get("item"), state["items"]) is item
    ]


def may_be_watched_again(
    item: dict[str, object],
    state: dict[str, object],
    released: str | None = None,
) -> bool:
    return item.get("next") == WATCH_STEP and all(
        wait.get("kind") == USER_MERGE
        for wait in _waits_of(item, state, released)
    )


def awaits_the_users_merge(
    item: dict[str, object], state: dict[str, object]
) -> bool:
    return (
        item["status"] == "blocked"
        and not item.get("merge_as_it_stands")
        and has_a_standing_wait(item, state)
        and may_be_watched_again(item, state)
    )


def awaits_a_merge_nobody_asked_for(
    item: dict[str, object], state: dict[str, object]
) -> bool:
    return item["status"] == "blocked" and any(
        wait.get("kind") == USER_MERGE and not wait.get("asked_at")
        for wait in _waits_of(item, state)
    )


def is_being_watched(item: dict[str, object]) -> bool:
    return item["status"] == "running" and item.get("next") == WATCH_STEP


def has_an_open_live_session(item: dict[str, object]) -> bool:
    return item["status"] == "paused" and bool(item.get("paused_for"))


def is_overtaken_by_its_deferral(item: dict[str, object]) -> bool:
    waits_for_a_go_ahead = item[
        "status"
    ] == "paused" and not has_an_open_live_session(item)
    return item.get("on_hold") in DEFERRAL_HOLDS and (
        waits_for_a_go_ahead or item.get("next") not in STEPS_A_DEFERRAL_NEEDS
    )


def waits_for_an_answer(item: dict[str, object]) -> bool:
    return (
        item["status"] in {"needs-user", "paused"}
        and not has_an_open_live_session(item)
        and not is_overtaken_by_its_deferral(item)
    )


def waits_for_a_decision_before_its_watch(item: dict[str, object]) -> bool:
    return item.get("next") == WATCH_STEP and bool(item.get("open_decision"))


def depends_on_a_deferred_item(
    item: dict[str, object], items: dict[str, object]
) -> bool:
    if item.get("next") in STEPS_NO_DEPENDENCY_HOLDS:
        return False
    lower_items = [*item.get("depends_on", []), item.get("stacked_on")]
    return any(
        lower is not None and is_deferred(lower)
        for lower in (item_named(name, items) for name in lower_items)
    )


def is_released(item: dict[str, object], items: dict[str, object]) -> bool:
    if item.get("next") in STEPS_NO_DEPENDENCY_HOLDS:
        return True
    if depends_on_a_deferred_item(item, items):
        return False
    base = item_named(item.get("stacked_on"), items)
    if base is not None and not _base_allows(item.get("next"), base):
        return False
    dependencies = (
        item_named(name, items) for name in item.get("depends_on", [])
    )
    return all(
        dependency is None or dependency is base or is_settled(dependency)
        for dependency in dependencies
    )


def _base_allows(step: object, base: dict[str, object]) -> bool:
    return has_merged(base) or (bool(base.get("pr")) and step != WATCH_STEP)


def has_a_post_landing_step(item: dict[str, object]) -> bool:
    return item["status"] == "landed" and item.get("next") in POST_LANDING_STEPS


def is_stuck(item: dict[str, object], state: dict[str, object]) -> bool:
    if item.get("on_hold") or item.get("open_decision"):
        return False
    if item["status"] == "failed":
        return True
    if item["status"] == "blocked":
        return not has_a_standing_wait(item, state)
    return item["status"] == "ready" and (
        not item.get("next") or depends_on_a_deferred_item(item, state["items"])
    )


def is_commit_id(value: object) -> bool:
    return isinstance(value, str) and bool(COMMIT_ID.fullmatch(value))


def _is_time(value: object) -> bool:
    try:
        datetime.fromisoformat(value)
    except TypeError, ValueError:
        return False
    return True


def approval_of(item: dict[str, object]) -> dict[str, object] | None:
    approval = item.get("approved")
    if (
        isinstance(approval, dict)
        and is_commit_id(approval.get("commit"))
        and is_commit_id(approval.get("seen"))
        and _is_time(approval.get("at"))
    ):
        return approval
    return None


def requires_approval(
    key: str, item: dict[str, object], settings: dict[str, object]
) -> bool:
    involvement = settings.get("involvement", {})
    level = item.get("level") or involvement.get("items", {}).get(
        key, involvement.get("run", HIGHEST_LEVEL)
    )
    return bool(settings.get("pr_review")) or level >= APPROVAL_LEVEL


def awaits_approval(
    key: str, item: dict[str, object], settings: dict[str, object]
) -> bool:
    return approval_of(item) is None and requires_approval(key, item, settings)


def commit_to_merge(
    key: str, item: dict[str, object], settings: dict[str, object]
) -> str | None:
    if not requires_approval(key, item, settings):
        return None
    return approval_of(item)["commit"]


def retests_of(item: dict[str, object]) -> int:
    return item.get("re_tests", 0)


def what_ends_the_watch(
    key: str, item: dict[str, object], settings: dict[str, object]
) -> str | None:
    if item["status"] != "running":
        return f"the item is {item['status']}"
    if item.get("next") != WATCH_STEP:
        return f"the item's next step is {item.get('next')}"
    if item.get("on_hold"):
        return f"the item is on hold ({item['on_hold']})"
    if item.get("open_decision"):
        return "a decision about the item is open"
    if awaits_approval(key, item, settings):
        return "the user has not approved it"
    return None
