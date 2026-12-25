from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum, unique
from itertools import pairwise
from typing import Annotated, Final, Literal, Protocol

from pydantic import Field

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.ci_log_contract import PINNED_CHECKSUM, ProbePart
from tasks.shared.ci_timing.calibration_file import (
    CalibrationEntry,
    CalibrationFile,
    EntryClass,
)
from tasks.shared.ci_timing.exact_arithmetic import exactly
from tasks.shared.ci_timing.record import (
    JobRecord,
    NotReported,
    NotReportedReason,
    ProbeDidNotMeasure,
    Reported,
    RunnerSpeed,
)
from tasks.shared.ci_timing.stratum import Stratum

UNCALIBRATED_CLASS: Final = "every runner (uncalibrated)"


@unique
class SpeedLeftOutReason(StrEnum):
    SPEED_NOT_REPORTED = "the job's runner speed is not reported"
    CALIBRATED_ON_ANOTHER_PROBE = (
        "the stratum's speed classes were calibrated on another probe"
    )
    RUNNER_LABEL_NOT_CALIBRATED = (
        "the job's runner label is not the one the speed classes were "
        "calibrated on"
    )
    UNCLASSIFIED = "the job's runner speed falls between two speed classes"
    BEYOND_CLASS_SPANS = "the job's runner speed is beyond every speed class"

    @property
    def sets_recalibration_needed(self) -> bool:
        return self in {
            SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE,
            SpeedLeftOutReason.BEYOND_CLASS_SPANS,
        }


class SpeedNotReported(RecordModel):
    reason: Literal[SpeedLeftOutReason.SPEED_NOT_REPORTED] = (
        SpeedLeftOutReason.SPEED_NOT_REPORTED
    )
    not_reported: NotReportedReason
    probe_said: str | None = None


class NotCalibratedFor(RecordModel):
    reason: Literal[
        SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE,
        SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED,
    ]


class NearestSpan(RecordModel):
    name: str
    lowest_seconds: float
    highest_seconds: float


class NotPlaceable(RecordModel):
    reason: Literal[
        SpeedLeftOutReason.UNCLASSIFIED,
        SpeedLeftOutReason.BEYOND_CLASS_SPANS,
    ]
    classifying_part: ProbePart
    classifying_figure_seconds: float
    nearest_spans: tuple[NearestSpan, ...]


type SpeedLeftOut = Annotated[
    SpeedNotReported | NotCalibratedFor | NotPlaceable,
    Field(discriminator="reason"),
]


@dataclass(frozen=True, slots=True)
class Placed:
    speed_class: str


@dataclass(frozen=True, slots=True)
class LeftOutForSpeed:
    speed: SpeedNotReported | NotCalibratedFor | NotPlaceable


type Placement = Placed | LeftOutForSpeed


class CalibrationSource(RecordModel):
    path: str
    sha256: str
    runner_label: str
    classifying_part: ProbePart


class RunnerSpeedClassification(Protocol):
    @property
    def speed_classes(self) -> tuple[str, ...]: ...

    @property
    def calibration(self) -> CalibrationSource | None: ...

    def place(self, job: JobRecord) -> Placement: ...


type SpeedClassification = Callable[[Stratum], RunnerSpeedClassification]


def _speed_not_reported(
    speed: NotReported | ProbeDidNotMeasure,
) -> LeftOutForSpeed:
    return LeftOutForSpeed(
        SpeedNotReported(
            not_reported=speed.reason,
            probe_said=speed.why
            if isinstance(speed, ProbeDidNotMeasure)
            else None,
        )
    )


def _nearest(speed_class: EntryClass) -> NearestSpan:
    return NearestSpan(
        name=speed_class.name,
        lowest_seconds=float(speed_class.class_span.lowest),
        highest_seconds=float(speed_class.class_span.highest),
    )


@dataclass(frozen=True, slots=True)
class CalibratedClassification:
    entry: CalibrationEntry
    source: CalibrationSource

    @property
    def speed_classes(self) -> tuple[str, ...]:
        return self.entry.class_names

    @property
    def calibration(self) -> CalibrationSource:
        return self.source

    def place(self, job: JobRecord) -> Placement:
        speed = job.runner_speed
        if not isinstance(speed, Reported):
            return _speed_not_reported(speed)
        if self.entry.probe_checksum != PINNED_CHECKSUM:
            return LeftOutForSpeed(
                NotCalibratedFor(
                    reason=SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE
                )
            )
        if job.runner_labels != (self.entry.runner_label,):
            return LeftOutForSpeed(
                NotCalibratedFor(
                    reason=SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED
                )
            )
        return self._placed_by_figure(speed.value)

    def _placed_by_figure(self, speed: RunnerSpeed) -> Placement:
        [shown] = [
            part.figure_seconds
            for part in speed.parts
            if part.part is self.entry.classifying_part
        ]
        figure = exactly(shown)
        classes = self.entry.classes
        for speed_class in classes:
            span = speed_class.class_span
            if span.lowest <= figure <= span.highest:
                return Placed(speed_class.name)
        between = [
            (faster, slower)
            for faster, slower in pairwise(classes)
            if faster.class_span.highest < figure < slower.class_span.lowest
        ]
        if between:
            [(faster, slower)] = between
            return self._not_placeable(
                SpeedLeftOutReason.UNCLASSIFIED, shown, (faster, slower)
            )
        outermost = (
            classes[0]
            if figure < classes[0].class_span.lowest
            else (classes[-1])
        )
        return self._not_placeable(
            SpeedLeftOutReason.BEYOND_CLASS_SPANS, shown, (outermost,)
        )

    def _not_placeable(
        self,
        reason: Literal[
            SpeedLeftOutReason.UNCLASSIFIED,
            SpeedLeftOutReason.BEYOND_CLASS_SPANS,
        ],
        shown: float,
        nearest: tuple[EntryClass, ...],
    ) -> LeftOutForSpeed:
        return LeftOutForSpeed(
            NotPlaceable(
                reason=reason,
                classifying_part=self.entry.classifying_part,
                classifying_figure_seconds=shown,
                nearest_spans=tuple(_nearest(each) for each in nearest),
            )
        )


@dataclass(frozen=True, slots=True)
class UncalibratedClassification:
    @property
    def speed_classes(self) -> tuple[str, ...]:
        return (UNCALIBRATED_CLASS,)

    @property
    def calibration(self) -> None:
        return None

    def place(self, job: JobRecord) -> Placement:
        if isinstance(job.runner_speed, Reported):
            return Placed(UNCALIBRATED_CLASS)
        return _speed_not_reported(job.runner_speed)


def classification_for(
    stratum: Stratum, calibration_file: CalibrationFile
) -> RunnerSpeedClassification:
    entry = calibration_file.entry_for(stratum)
    if entry is None or calibration_file.sha256 is None:
        return UncalibratedClassification()
    return CalibratedClassification(
        entry,
        CalibrationSource(
            path=calibration_file.path,
            sha256=calibration_file.sha256,
            runner_label=entry.runner_label,
            classifying_part=entry.classifying_part,
        ),
    )
