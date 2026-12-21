from collections.abc import Callable, Sequence

PER_PAGE = 100


def entries_up_to_a_short_page[T](
    entries_on: Callable[[int], Sequence[T] | None],
) -> list[T] | None:
    entries: list[T] = []
    page = 1
    while (on_page := entries_on(page)) is not None:
        entries.extend(on_page)
        if len(on_page) < PER_PAGE:
            return entries
        page += 1
    return None
