"""The nextest overrides name real tests, and never retry a rate check.

An override selects tests by name, so a renamed test silently leaves its
isolation or its retries. A retry rescues a timing assertion a busy runner
missed, but would equally rescue an intermittent pacing fault, so a test
that asserts a rate must never sit in a retried override.
"""

import re

from tasks.shared.paths import CLI_DIR, load_toml

NEXTEST = CLI_DIR / ".config/nextest.toml"
RATE_ASSERTION = "assert_at_most_per_second"

_BINARY = re.compile(r"binary\(=(\w+)\)")
_TEST = re.compile(r"test\((/[^)]*/|[^)]*)\)")


def _overrides() -> list[dict]:
    return load_toml(NEXTEST)["profile"]["default"]["overrides"]


def _source_of(binary: str) -> str:
    (source,) = CLI_DIR.glob(f"*/tests/{binary}.rs")
    return source.read_text()


def _functions(source: str) -> dict[str, str]:
    """Each top-level function's body, keyed by its name."""
    starts = list(re.finditer(r"^\s*fn (\w+)", source, re.MULTILINE))
    ends = [match.start() for match in starts[1:]] + [len(source)]
    return {
        match.group(1): source[match.start() : end]
        for match, end in zip(starts, ends, strict=True)
    }


def _tests(source: str) -> list[str]:
    return re.findall(r"#\[test\]\s*fn (\w+)", source)


def _selected(selector: str, names: list[str]) -> list[str]:
    if selector.startswith("/"):
        return [name for name in names if re.search(selector[1:-1], name)]
    return [name for name in names if selector in name]


def _named_tests() -> list[tuple[dict, str, str]]:
    return [
        (override, _BINARY.findall(override["filter"])[-1], selector)
        for override in _overrides()
        for selector in _TEST.findall(override["filter"])
    ]


def _asserting_a_rate(functions: dict[str, str]) -> set[str]:
    asserting = {RATE_ASSERTION}
    while True:
        callers = {
            name
            for name, body in functions.items()
            if any(f"{callee}(" in body for callee in asserting)
        }
        if callers <= asserting:
            return asserting
        asserting |= callers


def test_every_test_an_override_names_exists() -> None:
    for _, binary, selector in _named_tests():
        names = _tests(_source_of(binary))
        assert _selected(selector, names), (
            f"{NEXTEST.name} names test({selector}) in {binary}, which has "
            "no such test"
        )


def test_no_retried_override_selects_a_test_that_asserts_a_rate() -> None:
    for override, binary, selector in _named_tests():
        if not override.get("retries"):
            continue
        functions = _functions(_source_of(binary))
        asserting = _asserting_a_rate(functions)
        for name in _selected(selector, list(functions)):
            assert name not in asserting, (
                f"{binary}::{name} asserts a rate but is retried, so an "
                "intermittent pacing fault could pass as flaky"
            )


def test_only_a_function_marked_as_a_test_counts_as_one() -> None:
    source = (
        "fn sends(project: &Project) -> Vec<Duration> {}\n"
        "\n"
        "#[test]\n"
        "fn public_pool_calls_never_overlap_in_flight() {}\n"
    )

    assert _tests(source) == ["public_pool_calls_never_overlap_in_flight"]
