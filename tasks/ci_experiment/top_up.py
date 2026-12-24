import dataclasses
from collections.abc import Callable, Mapping
from typing import Protocol

from tasks.shared.ci_timing.comparison import MINIMUM_RUNS_PER_ARM

from .branches import Arm
from .history import ArmHistory, RepetitionTally
from .refusals import ChangeRequiredError, ExperimentRefusedError
from .speed_class_counts import ClassCounts, UnplaceableRepetitions

AA_COUNTING = "A/A experiment: counting landed repetitions, not speed classes"

type TargetCommand = Callable[[int], str]


def too_thin_to_judge(target: int) -> tuple[str, ...]:
    if target >= MINIMUM_RUNS_PER_ARM:
        return ()
    return (
        f"warning: measure:compare-ci judges a speed class only with "
        f"{MINIMUM_RUNS_PER_ARM} runs per arm, so at a target of {target} it "
        f"will call every class too thin; give --repetitions "
        f"{MINIMUM_RUNS_PER_ARM} or more",
    )


def target_lines(target: int, cap: int, *, aa: bool) -> tuple[str, ...]:
    if aa:
        return (f"target: {target} landed repetitions per arm", AA_COUNTING)
    return (
        f"target: {target} landed repetitions per arm in one speed class of "
        f"each stratum, at most {cap} per arm",
        *too_thin_to_judge(target),
    )


@dataclasses.dataclass(frozen=True)
class LandedStanding:
    target: int
    tallies: Mapping[Arm, RepetitionTally]


@dataclasses.dataclass(frozen=True)
class NothingToPush:
    standing: LandedStanding | ClassCounts
    raised: str


@dataclasses.dataclass(frozen=True)
class AnotherArmCanPush:
    named: tuple[Arm, ...]
    other: Arm
    push: int
    command: str


@dataclasses.dataclass(frozen=True)
class ClassesTooThin:
    counts: ClassCounts
    raised: str


type FinalState = NothingToPush | AnotherArmCanPush | ClassesTooThin


class RepetitionsCannotBePlacedError(ChangeRequiredError):
    def __init__(
        self, unplaceable: UnplaceableRepetitions, resume: str
    ) -> None:
        super().__init__(
            f"the {unplaceable.arm} arm's last {unplaceable.count} landed "
            f"repetitions on {unplaceable.stratum} could not be placed in a "
            "speed class, so pushing more would not judge the experiment; "
            f"most are left out because {unplaceable.reason}: "
            f"{unplaceable.remedy}; then, unless that starts a new slug, "
            f"re-run: {resume}"
        )


class TopUpTarget(Protocol):
    def actual_push(self, arm: Arm) -> int: ...
    def final_state(self) -> FinalState | None: ...
    def refusal(self) -> ExperimentRefusedError | None: ...
    def progress_lines(self) -> tuple[str, ...]: ...


@dataclasses.dataclass(frozen=True)
class LandedCountTarget:
    target: int
    histories: Mapping[Arm, ArmHistory]
    named: tuple[Arm, ...]
    command: TargetCommand

    def actual_push(self, arm: Arm) -> int:
        return self.histories[arm].lacking_toward(self.target)

    def final_state(self) -> FinalState | None:
        if any(self.actual_push(arm) for arm in self.named):
            return None
        tallies = {arm: self.histories[arm].tally for arm in Arm}
        return NothingToPush(
            LandedStanding(self.target, tallies), self.command(self.target + 1)
        )

    def refusal(self) -> ExperimentRefusedError | None:
        return None

    def progress_lines(self) -> tuple[str, ...]:
        return ()


@dataclasses.dataclass(frozen=True)
class SpeedClassTarget:
    counts: ClassCounts
    named: tuple[Arm, ...]
    command: TargetCommand
    command_for: Callable[[Arm], str]

    def actual_push(self, arm: Arm) -> int:
        return self.counts.actual_push(arm)

    def final_state(self) -> FinalState | None:
        if any(self.actual_push(arm) for arm in self.named):
            return None
        if self.counts.target_met:
            return NothingToPush(
                self.counts, self.command(self.counts.target + 1)
            )
        other = next(
            (arm for arm in Arm if self.actual_push(arm) > 0),
            None,
        )
        if other is not None:
            return AnotherArmCanPush(
                self.named,
                other,
                self.actual_push(other),
                self.command_for(other),
            )
        return ClassesTooThin(
            self.counts, self.command(self.counts.target_with_room)
        )

    def refusal(self) -> ExperimentRefusedError | None:
        unplaceable = self.counts.unplaceable
        if unplaceable is None:
            return None
        return RepetitionsCannotBePlacedError(
            unplaceable, self.command(self.counts.target)
        )

    def progress_lines(self) -> tuple[str, ...]:
        return tuple(
            f"speed classes in {line}" for line in self.counts.described
        )
