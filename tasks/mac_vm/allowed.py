"""Who and what may use a virtual machine on the maintainer's Mac."""

from dataclasses import dataclass

REPOSITORY = "atomicinnovation/accelerator"
BASE = (REPOSITORY, "main")
WORKFLOW = ".github/workflows/main.yml"
ACTIONS = frozenset({"opened", "synchronize"})
# GitHub's account numbers, because an account's name can change hands.
PEOPLE = frozenset({16415})
MOST_JOB_VMS = 1


@dataclass(frozen=True)
class MacVmJob:
    id: str
    name: str
    test_step: str


LONGEST_FIRST = (
    MacVmJob(id="test-unit-mac-vm", name="unit", test_step="Run unit tests"),
)
JOB_IDS = frozenset(job.id for job in LONGEST_FIRST)
