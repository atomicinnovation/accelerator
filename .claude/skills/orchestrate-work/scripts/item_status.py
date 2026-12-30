"""What a run item's record means for the run."""

SETTLED = frozenset({"landed", "done"})
DEFERRED = "deferred"
WATCH_STEP = "L7"
POST_LANDING_STEPS = frozenset({"W13", "W14"})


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
