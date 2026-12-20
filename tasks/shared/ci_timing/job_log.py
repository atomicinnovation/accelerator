import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from tasks.shared.build_measurement.timeline import StampedLine

_BYTE_ORDER_MARK = "\ufeff"
_STAMPED = re.compile(
    r"(?P<second>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(?P<fraction>\d+))?Z"
    r"(?: (?P<text>.*))?",
    re.DOTALL,
)
RUN_HEADER = "##[group]Run "
POST_STEP_OPENING = "Post job cleanup."
STEP_OPENING = re.compile(
    rf"{re.escape(RUN_HEADER)}.*|{re.escape(POST_STEP_OPENING)}", re.DOTALL
)


def _seconds_since(started_at: datetime, second: str, fraction: str) -> float:
    whole = (
        datetime.fromisoformat(second).replace(tzinfo=UTC) - started_at
    ).total_seconds()
    return float(Decimal(int(whole)) + Decimal(f"0.{fraction or 0}"))


def read_job_log(text: str, started_at: datetime) -> tuple[StampedLine, ...]:
    raw_lines = text.split("\n")
    if raw_lines[-1] == "":
        raw_lines.pop()
    lines: list[StampedLine] = []
    at = 0.0
    for raw in raw_lines:
        line = raw.removeprefix(_BYTE_ORDER_MARK).removesuffix("\r")
        stamped = _STAMPED.fullmatch(line)
        if stamped is None:
            lines.append(StampedLine(at=at, text=line))
            continue
        at = _seconds_since(
            started_at, stamped["second"], stamped["fraction"] or ""
        )
        lines.append(StampedLine(at=at, text=stamped["text"] or ""))
    return tuple(lines)


@dataclass(frozen=True, slots=True)
class LoggedStep:
    name: str
    ran: bool
    started_at: int
    completed_at: int
    opened_by: str | None
    failed: bool = False

    def is_opened_by(self, line: StampedLine) -> bool:
        return (
            self.opened_by is not None
            and line.text.rstrip() == self.opened_by.rstrip()
            and math.floor(line.at) >= self.started_at
        )


@dataclass(frozen=True, slots=True)
class StepLines:
    step: LoggedStep
    lines: tuple[StampedLine, ...]


def _step_opened_by(
    line: StampedLine, ran: Sequence[LoggedStep], current: int
) -> int | None:
    if not STEP_OPENING.fullmatch(line.text):
        return None
    second = math.floor(line.at)
    for later in range(current + 1, len(ran)):
        if ran[later].is_opened_by(line):
            return later
        if ran[later].completed_at > second:
            return None
    return None


def _step_of(line: StampedLine, ran: Sequence[LoggedStep], current: int) -> int:
    while (opened := _step_opened_by(line, ran, current)) is None:
        if (
            current + 1 == len(ran)
            or math.floor(line.at) <= ran[current].completed_at
        ):
            return current
        current += 1
    return opened


def lines_by_step(
    lines: Sequence[StampedLine], steps: Sequence[LoggedStep]
) -> tuple[StepLines, ...]:
    ran = [step for step in steps if step.ran]
    attributed: list[list[StampedLine]] = [[] for _ in ran]
    current = 0
    for line in lines if ran else ():
        current = _step_of(line, ran, current)
        attributed[current].append(line)
    ran_lines = iter(attributed)
    return tuple(
        StepLines(step, tuple(next(ran_lines)) if step.ran else ())
        for step in steps
    )
