from collections.abc import Iterable

from tasks.shared import ci_log_contract
from tasks.shared.build_measurement.timeline import ANSI_CSI, StampedLine
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    ProbeDidNotMeasure,
    ProbePartFigure,
    Reported,
    RunnerSpeed,
    RunnerSpeedReading,
)


def _part_figures(parts: str) -> tuple[ProbePartFigure, ...]:
    return tuple(
        ProbePartFigure(
            part=ci_log_contract.ProbePart(part["part"]),
            figure_seconds=float(part["figure"]),
            lowest_seconds=float(part["lowest"]),
            highest_seconds=float(part["highest"]),
        )
        for part in ci_log_contract.RUNNER_SPEED_PART.finditer(parts)
    )


def runner_speed_reading(
    lines: Iterable[StampedLine],
) -> RunnerSpeedReading:
    for line in lines:
        text = ANSI_CSI.sub("", line.text)
        not_measured = ci_log_contract.RUNNER_SPEED_NOT_MEASURED_LINE.search(
            text
        )
        if not_measured is not None:
            return ProbeDidNotMeasure(why=not_measured["why"])
        reported = ci_log_contract.RUNNER_SPEED_LINE.search(text)
        if reported is None:
            continue
        if reported["checksum"] != ci_log_contract.PINNED_CHECKSUM:
            return NotReported(
                reason=NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS
            )
        return Reported(
            value=RunnerSpeed(parts=_part_figures(reported["parts"]))
        )
    return NotReported(reason=NotReportedReason.NO_RUNNER_SPEED_LINE)
