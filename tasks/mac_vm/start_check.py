"""Runs in the VM before a job's first step and says "allowed" or why not."""

import json
import os
from collections.abc import Mapping
from pathlib import Path

from .readers import run_in_event
from .rules import Admitted, JobRun, Reason, Refused, admission_of

_CHOSEN = Path(__file__).parents[1] / "chosen.json"
_UNREADABLE = (OSError, ValueError, KeyError)


def _is_the_chosen(job: JobRun, chosen: object) -> bool:
    return chosen == {"run": job.run, "job": job.job, "commit": job.commit}


def answer_to(
    environment: Mapping[str, str], chosen: Path
) -> Admitted | Refused:
    try:
        event = json.loads(Path(environment["GITHUB_EVENT_PATH"]).read_text())
        chosen_job = json.loads(chosen.read_text())
    except _UNREADABLE:
        return Refused(Reason.UNREADABLE)
    job = run_in_event(event, environment, environment.get("GITHUB_JOB"))
    admission = admission_of(job)
    if isinstance(admission, Admitted) and not _is_the_chosen(job, chosen_job):
        return Refused(Reason.NOT_THE_CHOSEN_JOB)
    return admission


def main() -> None:
    match answer_to(os.environ, _CHOSEN):
        case Admitted():
            print("allowed")
        case Refused(reason):
            print(reason.value)
