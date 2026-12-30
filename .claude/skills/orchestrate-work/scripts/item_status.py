"""What a run item's record means for the run."""

SETTLED = frozenset({"landed", "done"})
DEFERRED = "deferred"
WATCH_STEP = "L7"
POST_LANDING_STEPS = frozenset({"W13", "W14"})
DEFERRAL_HOLDS = frozenset({"deferral", "take-back"})
STEPS_A_DEFERRAL_NEEDS = frozenset({"W1", "W1.1", "W2"})


def is_settled(item: dict[str, object]) -> bool:
    return item["status"] in SETTLED


def is_deferred(item: dict[str, object]) -> bool:
    return item["status"] == DEFERRED


def is_closed_for_this_run(item: dict[str, object]) -> bool:
    return is_settled(item) or is_deferred(item)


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


def is_waited_for(
    item: dict[str, object],
    state: dict[str, object],
    released: str | None = None,
) -> bool:
    return any(
        item_named(wait.get("item"), state["items"]) is item
        for name, wait in state.get("waits", {}).items()
        if name != released
    )


def is_overtaken_by_its_deferral(item: dict[str, object]) -> bool:
    return (
        item.get("on_hold") in DEFERRAL_HOLDS
        and item.get("next") not in STEPS_A_DEFERRAL_NEEDS
    )


def waits_for_an_answer(item: dict[str, object]) -> bool:
    return (
        item["status"] in {"needs-user", "paused"}
        and not item.get("paused_for")
        and not is_overtaken_by_its_deferral(item)
    )
