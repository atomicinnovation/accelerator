import ast
import functools
from collections.abc import Callable

_MEMO_FORGETTERS: list[Callable[[], None]] = []


def per_source[R](function: Callable[[str], R]) -> Callable[[str], R]:
    memo = functools.cache(function)
    _MEMO_FORGETTERS.append(memo.cache_clear)
    return memo


def forget_per_source_memos() -> None:
    for forget in _MEMO_FORGETTERS:
        forget()


@per_source
def syntax_tree(source: str) -> ast.Module:
    return ast.parse(source)
