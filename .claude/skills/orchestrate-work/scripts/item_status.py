"""What a run item's status means for the run."""

SETTLED = frozenset({"landed", "done"})


def is_settled(item: dict[str, object]) -> bool:
    return item["status"] in SETTLED
