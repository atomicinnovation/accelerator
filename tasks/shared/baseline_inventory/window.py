from dataclasses import dataclass
from datetime import datetime
from typing import Self

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.derived_runs import attempt_time


@dataclass(frozen=True, slots=True)
class BaselineWindow:
    start: datetime
    cut_off: datetime
    first_improvement_merge: datetime | None
    horizon_end: datetime

    @classmethod
    def of(cls, choices: RecordedChoices, copied_runs: CopiedRuns) -> Self:
        opening = copied_runs.records[choices.window_opening.opening_run]
        merge = choices.first_improvement_merge
        return cls(
            start=attempt_time(opening),
            cut_off=choices.cut_off,
            first_improvement_merge=None if merge is None else merge.merged_at,
            horizon_end=copied_runs.latest_set_job_completion(),
        )

    def contains(self, attempt_time: datetime) -> bool:
        return self.start <= attempt_time <= self.cut_off
