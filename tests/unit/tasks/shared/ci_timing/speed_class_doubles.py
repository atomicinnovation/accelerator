from fractions import Fraction

from tasks.shared.ci_log_contract import PINNED_CHECKSUM, ProbePart
from tasks.shared.ci_timing.calibration_file import (
    CalibrationEntry,
    CalibrationOutcome,
    EntryClass,
    Span,
)
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.ci_timing.speed_calibration import SPEED_GROUPING_TASK
from tasks.shared.ci_timing.speed_classes import (
    CalibratedClassification,
    CalibrationSource,
    NearestSpan,
)
from tasks.shared.ci_timing.stratum import Stratum

UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)
MACOS_ON_3 = Stratum(os=OperatingSystem.MACOS, cpus=3)
LABEL = "ubuntu-latest"
GUARD_BAND = Fraction("0.1")
FAST = EntryClass(
    name="fast",
    observed=Span(Fraction("1.0"), Fraction("1.2")),
    class_span=Span(Fraction("0.9"), Fraction("1.3")),
)
SLOW = EntryClass(
    name="slow",
    observed=Span(Fraction("1.5"), Fraction("1.7")),
    class_span=Span(Fraction("1.4"), Fraction("1.8")),
)
FAST_SPAN = NearestSpan(name="fast", lowest_seconds=0.9, highest_seconds=1.3)
SLOW_SPAN = NearestSpan(name="slow", lowest_seconds=1.4, highest_seconds=1.8)


def fast_and_slow_entry(
    probe_checksum: str = PINNED_CHECKSUM,
) -> CalibrationEntry:
    return CalibrationEntry(
        stratum=UBUNTU,
        runner_label=LABEL,
        probe_checksum=probe_checksum,
        outcome=CalibrationOutcome.HOLDS,
        classifying_part=ProbePart.ALL_CORE,
        why_this_part="all-core is the only part that separates the groups",
        guard_band_seconds=GUARD_BAND,
        grouping_task=SPEED_GROUPING_TASK,
        experiment="speed-calibration-ubuntu-1",
        runs=("1000/1", "1001/1"),
        classes=(FAST, SLOW),
    )


SOURCE = CalibrationSource(
    path="calibration.toml",
    sha256="0" * 64,
    runner_label=LABEL,
    classifying_part=ProbePart.ALL_CORE,
)


def fast_and_slow(
    entry: CalibrationEntry | None = None,
) -> CalibratedClassification:
    """Classes `fast` (0.9 to 1.3 s) and `slow` (1.4 to 1.8 s), all-core."""
    return CalibratedClassification(entry or fast_and_slow_entry(), SOURCE)
