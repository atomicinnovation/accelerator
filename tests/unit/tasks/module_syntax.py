import ast
import functools
from collections.abc import Callable
from typing import Protocol

_MEMO_FORGETTERS: list[Callable[[], None]] = []


class _Forgettable(Protocol):
    def cache_clear(self) -> None: ...


def per_source[R](function: Callable[[str], R]) -> Callable[[str], R]:
    return forgotten_with_per_source_memos(functools.cache(function))


def forgotten_with_per_source_memos[M: _Forgettable](memo: M) -> M:
    _MEMO_FORGETTERS.append(memo.cache_clear)
    return memo


def forget_per_source_memos() -> None:
    for forget in _MEMO_FORGETTERS:
        forget()


@per_source
def syntax_tree(source: str) -> ast.Module:
    return ast.parse(source)


@per_source
def syntax_nodes(source: str) -> tuple[ast.AST, ...]:
    return tuple(ast.walk(syntax_tree(source)))
