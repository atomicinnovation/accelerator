import re
from collections.abc import Collection
from pathlib import Path

_EXACT_PIN = re.compile(
    r"Exact pin: (?P<check>\S+):\s+(?P<reason>.+)", re.DOTALL
)


def comment_above(text: str, needle: str) -> str:
    """The contiguous run of `#` lines immediately above the line matching."""
    lines = text.splitlines()
    index = next(
        (
            position
            for position, line in enumerate(lines)
            if line.strip().startswith(needle)
        ),
        None,
    )
    if index is None:
        raise AssertionError(f"no line starts with {needle!r}")
    comment = []
    cursor = index - 1
    while cursor >= 0 and lines[cursor].lstrip().startswith("#"):
        comment.append(lines[cursor].lstrip().lstrip("#").strip())
        cursor -= 1
    return "\n".join(reversed(comment)).strip()


def names_the_check_behind_a_pin(
    comment: str, repository: Path, declared_tasks: Collection[str]
) -> bool:
    pin = _EXACT_PIN.fullmatch(comment)
    if pin is None:
        return False
    check = pin["check"]
    return (
        check in declared_tasks and _is_a_checking_task(check)
    ) or _is_a_test_file(check, repository)


def _is_a_checking_task(name: str) -> bool:
    return name.endswith(":check") or name.startswith("test:")


def _is_a_test_file(check: str, repository: Path) -> bool:
    path = (repository / check).resolve()
    return (
        path.is_relative_to((repository / "tests").resolve())
        and path.match("test_*.py")
        and path.is_file()
    )
