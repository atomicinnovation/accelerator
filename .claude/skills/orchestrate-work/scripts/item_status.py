"""What a run item's status means for the run."""

SETTLED = frozenset({"landed", "done"})
DEFERRED = "deferred"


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
