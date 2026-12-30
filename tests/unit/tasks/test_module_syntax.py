from collections import Counter

from tests.unit.tasks import module_syntax
from tests.unit.tasks.module_syntax import (
    forget_per_source_memos,
    per_source,
    syntax_tree,
)


def test_a_source_is_parsed_once_however_often_its_tree_is_read(parses):
    first = syntax_tree("x = 1\n")
    second = syntax_tree("x = 1\n")

    assert first is second
    assert parses == Counter({"x = 1\n": 1})


def test_forgetting_per_source_memos_forgets_every_one(monkeypatch):
    monkeypatch.setattr(module_syntax, "_MEMO_FORGETTERS", [])
    computed = []

    @per_source
    def length(source: str) -> int:
        computed.append(f"length of {source}")
        return len(source)

    @per_source
    def upper(source: str) -> str:
        computed.append(f"upper of {source}")
        return source.upper()

    length("x")
    upper("x")
    forget_per_source_memos()
    length("x")
    upper("x")

    assert computed == [
        "length of x",
        "upper of x",
        "length of x",
        "upper of x",
    ]
