import dataclasses
from collections.abc import Sequence
from enum import StrEnum, unique

from .branches import ExperimentBranch
from .run_plan import RepetitionRange, is_macos


@unique
class CachePolicy(StrEnum):
    RESTORE_ONLY = "restore-only"


@dataclasses.dataclass(frozen=True)
class ExperimentDesign:
    branch: ExperimentBranch
    job_id: str
    oses: tuple[str, ...]
    repetitions: RepetitionRange
    max_parallel: int
    timeout_minutes: int
    cache_policy: CachePolicy


def default_max_parallel(oses: Sequence[str], cache_policy: CachePolicy) -> int:
    repetitions_can_overlap = cache_policy is CachePolicy.RESTORE_ONLY and not (
        any(map(is_macos, oses))
    )
    return 2 if repetitions_can_overlap else 1
