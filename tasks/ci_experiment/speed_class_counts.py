import dataclasses
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from enum import StrEnum, unique
from typing import Protocol, Self

from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import JobRecord, NotReportedReason
from tasks.shared.ci_timing.speed_classes import (
    LeftOutForSpeed,
    Placed,
    RunnerSpeedClassification,
    SpeedClassification,
    SpeedLeftOutReason,
    SpeedNotReported,
)
from tasks.shared.ci_timing.stratum import Stratum

from .branches import Arm, ExperimentBranch
from .run_plan import ExperimentRunPlan

TOP_UP_CAP_MULTIPLE = 3
RECALIBRATE = "mise run measure:calibrate-speed"
FIX_THE_PROBE = (
    "the probe printed no figures: look in a repetition job's log for "
    "'runner speed: not measured (...)' and fix the probe"
)
BEGUN_BEFORE_THE_PROBE = (
    "arms begun before the probe print no runner speed line: finish the "
    "slug from a workspace at its base, whose generator does not require "
    "the probe, or start a new slug; if the arms do run the probe, look "
    "in a repetition job's log for why its probe step printed nothing"
)


@unique
class RepetitionNotPlaced(StrEnum):
    NO_JOB_ON_THE_STRATUMS_OS = "the repetition has no job on the stratum's OS"


type UnplacedReason = (
    LeftOutReason | SpeedLeftOutReason | NotReportedReason | RepetitionNotPlaced
)


@dataclasses.dataclass(frozen=True)
class RepetitionOnOs:
    os: str
    repetition: int


class RepetitionSpeeds(Protocol):
    def repetition_jobs(
        self, branch: ExperimentBranch, plan: ExperimentRunPlan, run_id: int
    ) -> Mapping[RepetitionOnOs, JobRecord]: ...


@dataclasses.dataclass(frozen=True)
class LandedRepetition:
    arm: Arm
    number: int
    jobs: Mapping[str, JobRecord]


def experiment_strata(oses: Iterable[str]) -> dict[Stratum, tuple[str, ...]]:
    strata: dict[Stratum, tuple[str, ...]] = {}
    for os in oses:
        stratum = Stratum.of_runner_os(os)
        strata[stratum] = (*strata.get(stratum, ()), os)
    return strata


def remedy_for(
    reason: UnplacedReason, classification: RunnerSpeedClassification
) -> str:
    match reason:
        case (
            SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE
            | SpeedLeftOutReason.BEYOND_CLASS_SPANS
        ):
            return f"recalibrate the stratum with {RECALIBRATE}"
        case SpeedLeftOutReason.UNCLASSIFIED:
            return (
                "the runners fall between the class spans; recalibrate the "
                f"stratum with {RECALIBRATE} if it persists"
            )
        case NotReportedReason.RUNNER_SPEED_CHECKSUM_DIFFERS:
            return (
                "the arms ran another probe than this workspace's: push from "
                "a workspace whose probe matches the arms', or start a new "
                "slug from a base that runs the current probe"
            )
        case NotReportedReason.NO_RUNNER_SPEED_LINE:
            return BEGUN_BEFORE_THE_PROBE
        case NotReportedReason.PROBE_DID_NOT_MEASURE:
            return FIX_THE_PROBE
        case SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED:
            calibrated = classification.calibration
            label = (
                "<the calibrated label>"
                if calibrated is None
                else (calibrated.runner_label)
            )
            return (
                "that runner label is not calibrated: start a new slug with "
                f"--os {label}"
            )
        case LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT:
            return (
                "the runners ran off the stratum's CPU count: start a new "
                "slug once runners of the stratum's CPU count are back"
            )
        case RepetitionNotPlaced.NO_JOB_ON_THE_STRATUMS_OS:
            return (
                "the repetition's run holds no job of the stratum's OS: read "
                "the run with mise run measure:ci-run <run> to see why"
            )
        case LeftOutReason.CPU_COUNT_NOT_REPORTED:
            return (
                "the jobs report no CPU count: look in a repetition job's "
                "log for its logical CPUs line"
            )
        case _:
            return (
                "read a repetition job's run with mise run measure:ci-run "
                "<run> to see why"
            )


@dataclasses.dataclass(frozen=True)
class UnplaceableRepetitions:
    stratum: Stratum
    arm: Arm
    count: int
    reason: UnplacedReason
    remedy: str


@dataclasses.dataclass(frozen=True)
class StratumCounts:
    stratum: Stratum
    classification: RunnerSpeedClassification
    placed: Mapping[str, Mapping[Arm, frozenset[int]]]
    unplaced: Mapping[Arm, Mapping[int, UnplacedReason]]

    @classmethod
    def of(
        cls,
        stratum: Stratum,
        oses: Sequence[str],
        classification: RunnerSpeedClassification,
        landed: Iterable[LandedRepetition],
    ) -> Self:
        placed: dict[str, dict[Arm, set[int]]] = {
            name: {arm: set() for arm in Arm}
            for name in classification.speed_classes
        }
        unplaced: dict[Arm, dict[int, UnplacedReason]] = {
            arm: {} for arm in Arm
        }
        for repetition in landed:
            jobs = [
                job
                for os in oses
                if (job := repetition.jobs.get(os)) is not None
            ]
            if not jobs:
                unplaced[repetition.arm][repetition.number] = (
                    RepetitionNotPlaced.NO_JOB_ON_THE_STRATUMS_OS
                )
            for job in jobs:
                placement = _placement_of(job, stratum, classification)
                if isinstance(placement, Placed):
                    placed[placement.speed_class][repetition.arm].add(
                        repetition.number
                    )
                else:
                    unplaced[repetition.arm][repetition.number] = placement
        return cls(
            stratum,
            classification,
            {
                name: {arm: frozenset(numbers) for arm, numbers in arms.items()}
                for name, arms in placed.items()
            },
            unplaced,
        )

    @property
    def speed_classes(self) -> tuple[str, ...]:
        return self.classification.speed_classes

    def count(self, speed_class: str, arm: Arm) -> int:
        return len(self.placed[speed_class][arm])

    def target_met(self, target: int) -> bool:
        return any(
            all(self.count(name, arm) >= target for arm in Arm)
            for name in self.speed_classes
        )

    def shortfall(self, target: int, arm: Arm, speed_class: str) -> int:
        return max(0, target - self.count(speed_class, arm))

    def class_to_top_up(self, target: int) -> str:
        return min(
            self.speed_classes,
            key=lambda name: sum(
                self.shortfall(target, arm, name) for arm in Arm
            ),
        )

    def wanted_push(self, target: int, arm: Arm) -> int:
        if self.target_met(target):
            return 0
        return self.shortfall(target, arm, self.class_to_top_up(target))

    def _last_placed(self, arm: Arm) -> int:
        return max(
            (number for arms in self.placed.values() for number in arms[arm]),
            default=0,
        )

    def unplaced_reasons(self, arm: Arm) -> tuple[UnplacedReason, ...]:
        return tuple(self.unplaced[arm].values())

    def unplaced_since_the_last_placed(
        self, arm: Arm
    ) -> tuple[UnplacedReason, ...]:
        last_placed = self._last_placed(arm)
        return tuple(
            reason
            for number, reason in self.unplaced[arm].items()
            if number > last_placed
        )

    def unplaceable(
        self, target: int, arm: Arm
    ) -> UnplaceableRepetitions | None:
        reasons = self.unplaced_since_the_last_placed(arm)
        if len(reasons) < target:
            return None
        [(commonest, _)] = Counter(reasons).most_common(1)
        return UnplaceableRepetitions(
            stratum=self.stratum,
            arm=arm,
            count=len(reasons),
            reason=commonest,
            remedy=remedy_for(commonest, self.classification),
        )

    @property
    def described(self) -> str:
        calibration = self.classification.calibration
        source = (
            "not calibrated"
            if calibration is None
            else f"calibration {calibration.path}, sha256 {calibration.sha256}"
        )
        classes = "; ".join(
            f"{name} "
            + ", ".join(f"{arm} {self.count(name, arm)}" for arm in Arm)
            for name in self.speed_classes
        )
        return f"{self.stratum} ({source}): {classes}"


def _placement_of(
    job: JobRecord,
    stratum: Stratum,
    classification: RunnerSpeedClassification,
) -> Placed | UnplacedReason:
    admission = stratum.reason_to_leave_out(job)
    if admission is not None:
        return admission
    placement = classification.place(job)
    match placement:
        case Placed():
            return placement
        case LeftOutForSpeed(speed=SpeedNotReported() as not_reported):
            return not_reported.not_reported
        case LeftOutForSpeed(speed=speed):
            return speed.reason


@dataclasses.dataclass(frozen=True)
class ClassCounts:
    target: int
    strata: tuple[StratumCounts, ...]
    landed: Mapping[Arm, frozenset[int]]

    @classmethod
    def of(
        cls,
        *,
        target: int,
        oses: Iterable[str],
        classification: SpeedClassification,
        landed: Iterable[LandedRepetition],
    ) -> Self:
        repetitions = tuple(landed)
        return cls(
            target=target,
            strata=tuple(
                StratumCounts.of(
                    stratum, labels, classification(stratum), repetitions
                )
                for stratum, labels in experiment_strata(oses).items()
            ),
            landed={
                arm: frozenset(
                    repetition.number
                    for repetition in repetitions
                    if repetition.arm is arm
                )
                for arm in Arm
            },
        )

    def _of(self, stratum: Stratum) -> StratumCounts:
        [counts] = [each for each in self.strata if each.stratum == stratum]
        return counts

    def count(self, stratum: Stratum, speed_class: str, arm: Arm) -> int:
        return self._of(stratum).count(speed_class, arm)

    def class_to_top_up(self, stratum: Stratum) -> str:
        return self._of(stratum).class_to_top_up(self.target)

    def unplaced_reasons(
        self, stratum: Stratum, arm: Arm
    ) -> tuple[UnplacedReason, ...]:
        return self._of(stratum).unplaced_reasons(arm)

    @property
    def target_met(self) -> bool:
        return all(counts.target_met(self.target) for counts in self.strata)

    @property
    def cap(self) -> int:
        return TOP_UP_CAP_MULTIPLE * self.target

    def room_under_cap(self, arm: Arm) -> int:
        return max(0, self.cap - len(self.landed[arm]))

    def wanted_push(self, arm: Arm) -> int:
        return max(
            (counts.wanted_push(self.target, arm) for counts in self.strata),
            default=0,
        )

    def actual_push(self, arm: Arm) -> int:
        return min(self.wanted_push(arm), self.room_under_cap(arm))

    @property
    def unplaceable(self) -> UnplaceableRepetitions | None:
        return next(
            (
                found
                for counts in self.strata
                for arm in Arm
                if (found := counts.unplaceable(self.target, arm)) is not None
            ),
            None,
        )

    def _target_with_room_for(self, arm: Arm) -> int:
        landed_once_topped_up = len(self.landed[arm]) + self.wanted_push(arm)
        return math.ceil(
            (landed_once_topped_up - self.target) / (TOP_UP_CAP_MULTIPLE - 1)
        )

    @property
    def target_with_room(self) -> int:
        return max(
            self.target + 1,
            *(
                self._target_with_room_for(arm)
                for arm in Arm
                if self.wanted_push(arm) > 0
            ),
        )

    @property
    def described(self) -> tuple[str, ...]:
        return tuple(counts.described for counts in self.strata)
