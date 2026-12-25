from dataclasses import dataclass

from tasks.shared.ci_timing.record import CiRunRecord
from tasks.shared.ci_timing.workflow import Workflow


@dataclass(frozen=True, slots=True)
class RunUnderItsWorkflow:
    record: CiRunRecord
    workflow: Workflow
