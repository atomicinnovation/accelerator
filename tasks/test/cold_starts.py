import re
import statistics

from tasks.shared.workflow_annotations import Annotation, Severity

SLOW_MEDIAN_COLD_START_MS = 10_000

_FINISHED_COLD_START = re.compile(r"^# cold start (\d+)ms ", re.MULTILINE)


def finished_cold_starts_ms(tap: str) -> list[int]:
    return [int(ms) for ms in _FINISHED_COLD_START.findall(tap)]


def slow_cold_starts_warning(tap: str) -> Annotation | None:
    cold_starts = finished_cold_starts_ms(tap)
    if not cold_starts:
        return None
    median = statistics.median(cold_starts)
    if median <= SLOW_MEDIAN_COLD_START_MS:
        return None
    return Annotation(
        Severity.WARNING,
        "Chromium cold starts are slow in the design-automation lane",
        f"The median of {len(cold_starts)} cold starts was {median:g}ms, "
        f"above {SLOW_MEDIAN_COLD_START_MS}ms.",
    )
