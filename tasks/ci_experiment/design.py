import dataclasses
from collections.abc import Collection, Sequence
from enum import StrEnum, unique

from .branches import Arm, ExperimentBranch
from .measured_lanes import MeasuredLanes
from .run_plan import RepetitionRange, is_macos

PUSH_COMMAND = "mise run ci-experiment:push --"
NEW_SLUG = "<new-slug>"
FIXED_BASE = "<fixed-base>"
FIXED_CANDIDATE = "<fixed-candidate>"
CANDIDATE_ON_FIXED_BASE = "<candidate-on-fixed-base>"


@unique
class CachePolicy(StrEnum):
    RESTORE_ONLY = "restore-only"
    SAVE_UNDER_PREFIX = "save-under-prefix"


@dataclasses.dataclass(frozen=True)
class ExperimentDesign:
    branch: ExperimentBranch
    job_id: str
    oses: tuple[str, ...]
    repetitions: RepetitionRange
    max_parallel: int
    timeout_minutes: int | None
    cache_policy: CachePolicy


def default_max_parallel(oses: Sequence[str], cache_policy: CachePolicy) -> int:
    repetitions_can_overlap = cache_policy is CachePolicy.RESTORE_ONLY and not (
        any(map(is_macos, oses))
    )
    return 2 if repetitions_can_overlap else 1


@dataclasses.dataclass(frozen=True)
class ExperimentSettings:
    base: str
    candidate: str
    job_id: str
    oses: tuple[str, ...]
    timeout_minutes: int | None
    cache_policy: CachePolicy
    measured_lanes: MeasuredLanes = dataclasses.field(
        default_factory=MeasuredLanes
    )

    @property
    def measures_one_commit_against_itself(self) -> bool:
        return self.base == self.candidate

    def revision_of(self, arm: Arm) -> str:
        return self.base if arm is Arm.BASELINE else self.candidate

    def new_slug_command(
        self, repetitions: int, failed: Collection[Arm]
    ) -> str:
        base, candidate = self._revisions_after_fixing(failed)
        oses = "".join(f" --os {os}" for os in self.oses)
        timeout = (
            ""
            if self.timeout_minutes is None
            else f" --timeout-minutes {self.timeout_minutes}"
        )
        saving = (
            " --save-caches"
            if self.cache_policy is CachePolicy.SAVE_UNDER_PREFIX
            else ""
        )
        lanes = "".join(
            f" --measured-lane {lane}" for lane in self.measured_lanes
        )
        return (
            f"{PUSH_COMMAND} --slug {NEW_SLUG} --base {base} "
            f"--candidate {candidate} --job {self.job_id}{oses}{timeout}"
            f"{saving}{lanes} --repetitions {repetitions}"
        )

    def _revisions_after_fixing(
        self, failed: Collection[Arm]
    ) -> tuple[str, str]:
        if Arm.BASELINE in failed:
            return FIXED_BASE, CANDIDATE_ON_FIXED_BASE
        return self.base, FIXED_CANDIDATE
