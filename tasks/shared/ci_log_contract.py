import re
from enum import StrEnum
from typing import Final

LOGICAL_CPUS = "logical CPUs (psutil)"
LOGICAL_CPUS_LINE = re.compile(rf"{re.escape(LOGICAL_CPUS)}: (?P<count>\d+)")

LIBTEST_PASS = "libtest pass"  # noqa: S105 — a log label, not a credential
LIBTEST_PASS_LINE = re.compile(
    rf"{re.escape(LIBTEST_PASS)}: (?P<feature_set>\S+)"
)


class ProbePart(StrEnum):
    ALL_CORE = "all-core"
    SINGLE_CORE = "single-core"
    MEMORY = "memory"


PINNED_CHECKSUM: Final = "482fc653ee1595d1"

RUNNER_SPEED: Final = "runner speed"
RUNNER_SPEED_TASK: Final = "host:runner-speed"
RUNNER_SPEED_COMMAND: Final = f"mise run {RUNNER_SPEED_TASK}"

_PART_NAME = "|".join(re.escape(part) for part in ProbePart)
_SECONDS = r"\d+\.\d+"


def _part_group(*, captured: bool) -> str:
    def group(name: str, pattern: str) -> str:
        return f"(?P<{name}>{pattern})" if captured else f"(?:{pattern})"

    return (
        f"{group('part', _PART_NAME)} {group('figure', _SECONDS)} s"
        rf" \(lowest {group('lowest', _SECONDS)} s,"
        rf" highest {group('highest', _SECONDS)} s\)"
    )


RUNNER_SPEED_PART: Final = re.compile(_part_group(captured=True))
RUNNER_SPEED_LINE: Final = re.compile(
    rf"{re.escape(RUNNER_SPEED)}: "
    rf"(?P<parts>{_part_group(captured=False)}"
    rf"(?:; {_part_group(captured=False)})*)"
    r"; checksum (?P<checksum>[0-9a-f]{16})"
)
RUNNER_SPEED_NOT_MEASURED_LINE: Final = re.compile(
    rf"{re.escape(RUNNER_SPEED)}: not measured \((?P<why>.*)\)\s*$"
)


def runner_speed_not_measured_line(why: str) -> str:
    return f"{RUNNER_SPEED}: not measured ({why})"
