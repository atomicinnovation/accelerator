"""What a run item's status means for the run."""

SETTLED = frozenset({"landed", "done"})
DEFERRED = "deferred"


def is_settled(item: dict[str, object]) -> bool:
    return item["status"] in SETTLED


def is_deferred(item: dict[str, object]) -> bool:
    return item["status"] == DEFERRED


def is_closed_for_this_run(item: dict[str, object]) -> bool:
    return is_settled(item) or is_deferred(item)
