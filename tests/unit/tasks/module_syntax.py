import ast
import functools
from collections.abc import Callable

_SOURCE_MEMOS: list[Callable[[], None]] = []


def per_source[R](function: Callable[[str], R]) -> Callable[[str], R]:
    memo = functools.cache(function)
    _SOURCE_MEMOS.append(memo.cache_clear)
    return memo


def forget_per_source_memos() -> None:
    for forget in _SOURCE_MEMOS:
        forget()


@per_source
def syntax_tree(source: str) -> ast.Module:
    return ast.parse(source)
