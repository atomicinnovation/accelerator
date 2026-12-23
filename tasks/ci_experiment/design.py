import dataclasses
from collections.abc import Sequence
from enum import StrEnum, unique

from .branches import Arm, ExperimentBranch
from .run_plan import RepetitionRange, is_macos

PUSH_COMMAND = "mise run ci-experiment:push --"
NEW_SLUG = "<new-slug>"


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

    @property
    def runs_on_macos(self) -> bool:
        return any(map(is_macos, self.oses))

    def revision_of(self, arm: Arm) -> str:
        return self.base if arm is Arm.BASELINE else self.candidate

    def new_slug_command(self, repetitions: int) -> str:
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
        return (
            f"{PUSH_COMMAND} --slug {NEW_SLUG} --base {self.base} "
            f"--candidate {self.candidate} --job {self.job_id}{oses}{timeout}"
            f"{saving} --repetitions {repetitions}"
        )
