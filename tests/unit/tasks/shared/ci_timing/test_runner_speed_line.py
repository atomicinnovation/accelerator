from datetime import UTC, datetime

from tasks.shared.ci_log_contract import PINNED_CHECKSUM, ProbePart
from tasks.shared.ci_timing.job_log import read_job_log
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    ProbeDidNotMeasure,
    ProbePartFigure,
    Reported,
    RunnerSpeed,
)
from tasks.shared.ci_timing.runner_speed_line import runner_speed_reading
from tasks.shared.runner_speed_probe import (
    PartMeasurement,
    ProbeMeasurement,
    not_measured_line,
    probe_line,
)

STARTED_AT = datetime(2026, 12, 16, 19, 18, 0, tzinfo=UTC)
PREFIX = "\x1b[35m\x1b[2m[host:runner-speed]\x1b[0m "
ALL_CORE_LINE = (
    "runner speed: all-core 0.5103 s (lowest 0.4471 s, highest 0.5615 s); "
    f"checksum {PINNED_CHECKSUM}"
)
ALL_CORE = ProbePartFigure(
    part=ProbePart.ALL_CORE,
    figure_seconds=0.5103,
    lowest_seconds=0.4471,
    highest_seconds=0.5615,
)
NO_LINE = NotReported(reason=NotReportedReason.NO_RUNNER_SPEED_LINE)


def _lines(*texts: str):
    return read_job_log(
        "".join(f"2026-12-16T19:19:50.1927110Z {text}\n" for text in texts),
        STARTED_AT,
    )


def test_a_bare_line_reports_every_parts_figures():
    assert runner_speed_reading(_lines(ALL_CORE_LINE)) == Reported(
        value=RunnerSpeed(parts=(ALL_CORE,))
    )


def test_a_line_under_the_tasks_coloured_prefix_reports_its_figures():
    assert runner_speed_reading(_lines(PREFIX + ALL_CORE_LINE)) == Reported(
        value=RunnerSpeed(parts=(ALL_CORE,))
    )


def test_a_three_part_line_reports_each_part_in_workload_order():
    line = (
        "runner speed: "
        "all-core 1.0000 s (lowest 0.9000 s, highest 1.1000 s); "
        "single-core 2.0000 s (lowest 1.9000 s, highest 2.1000 s); "
        "memory 3.0000 s (lowest 2.9000 s, highest 3.1000 s); "
        f"checksum {PINNED_CHECKSUM}"
    )

    assert runner_speed_reading(_lines(line)) == Reported(
        value=RunnerSpeed(
            parts=tuple(
                ProbePartFigure(
                    part=part,
                    figure_seconds=figure,
                    lowest_seconds=lowest,
                    highest_seconds=highest,
                )
                for part, figure, lowest, highest in (
                    (ProbePart.ALL_CORE, 1.0, 0.9, 1.1),
                    (ProbePart.SINGLE_CORE, 2.0, 1.9, 2.1),
                    (ProbePart.MEMORY, 3.0, 2.9, 3.1),
                )
            )
        )
    )


def test_the_probes_own_line_reads_back_to_its_measurements():
    measurement = ProbeMeasurement(
        parts=(
            PartMeasurement(ProbePart.ALL_CORE, 0.5103, 0.4471, 0.5615),
            PartMeasurement(ProbePart.SINGLE_CORE, 1.25, 1.2, 1.3),
            PartMeasurement(ProbePart.MEMORY, 0.0751, 0.07, 0.0802),
        ),
        checksum=PINNED_CHECKSUM,
    )

    reading = runner_speed_reading(_lines(PREFIX + probe_line(measurement)))

    assert reading == Reported(
        value=RunnerSpeed(
            parts=tuple(
                ProbePartFigure(
                    part=part.part,
                    figure_seconds=part.figure,
                    lowest_seconds=part.lowest,
                    highest_seconds=part.highest,
                )
                for part in measurement.parts
            )
        )
    )


def test_a_line_naming_a_part_the_probe_lacks_is_no_runner_speed_line():
    line = ALL_CORE_LINE.replace("all-core", "disk")

    assert runner_speed_reading(_lines(line)) == NO_LINE


def test_of_two_lines_the_first_is_read():
    later = ALL_CORE_LINE.replace("0.5103", "0.9999")

    assert runner_speed_reading(_lines(ALL_CORE_LINE, later)) == Reported(
        value=RunnerSpeed(parts=(ALL_CORE,))
    )


def test_a_line_whose_checksum_differs_from_the_pinned_one_is_not_reported():
    line = ALL_CORE_LINE.replace(PINNED_CHECKSUM, "0" * 16)

    assert runner_speed_reading(_lines(line)) == NotReported(
        reason=NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS
    )


def test_a_probe_that_did_not_measure_is_not_reported_saying_why():
    line = PREFIX + "runner speed: not measured (timed out after 60 s)"

    assert runner_speed_reading(_lines(line)) == ProbeDidNotMeasure(
        why="timed out after 60 s"
    )


def test_a_why_holding_brackets_is_read_whole():
    line = "runner speed: not measured (worker 2's digest (0a1b) differs)"

    assert runner_speed_reading(_lines(line)) == ProbeDidNotMeasure(
        why="worker 2's digest (0a1b) differs"
    )


def test_the_probes_own_not_measured_line_reads_back_to_its_why():
    line = PREFIX + not_measured_line(TimeoutError("timed out after 60 s"))

    assert runner_speed_reading(_lines(line)) == ProbeDidNotMeasure(
        why="timed out after 60 s"
    )


def test_a_probe_that_did_not_measure_names_its_why_in_its_reason():
    assert str(ProbeDidNotMeasure(why="timed out after 60 s")) == (
        "the runner speed probe did not measure: timed out after 60 s"
    )


def test_a_log_without_the_line_gives_no_runner_speed_line():
    assert runner_speed_reading(_lines("logical CPUs (psutil): 4")) == NO_LINE
