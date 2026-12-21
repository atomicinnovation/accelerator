from collections.abc import Iterable

from tasks.shared import ci_log_contract
from tasks.shared.build_measurement.timeline import ANSI_CSI, StampedLine
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reading,
    Reported,
)


def cpu_count(lines: Iterable[StampedLine]) -> Reading[int]:
    for line in lines:
        reported = ci_log_contract.LOGICAL_CPUS_LINE.search(
            ANSI_CSI.sub("", line.text)
        )
        if reported is not None:
            return Reported(value=int(reported["count"]))
    return NotReported(reason=NotReportedReason.NO_CPU_COUNT_LINE)
