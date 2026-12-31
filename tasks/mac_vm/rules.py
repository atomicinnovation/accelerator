from dataclasses import dataclass
from enum import StrEnum

from . import allowed


class Reason(StrEnum):
    UNREADABLE = "what GitHub says about the job cannot be read"
    NOT_A_PULL_REQUEST = "the event is not a pull request"
    ANOTHER_ACTION = "the pull request was not opened or pushed to"
    ANOTHER_REPOSITORY = "the branch is not in this repository"
    ANOTHER_BASE = "it does not go into the main branch of this repository"
    ANOTHER_WORKFLOW = "it is another workflow"
    UNKNOWN_JOB = "the job is not on the list"
    ANOTHER_ATTEMPT = "it is not the first attempt"
    UNKNOWN_PERSON = "a person behind the job is not known"
    NOT_ALLOWED = "a person behind the job is not on the list"
    NOT_THE_CHOSEN_JOB = "it is not the job that this machine was made for"
    SOMEBODY_ELSE_PUSHED = "somebody who is not on the list changed the branch"
    UNKNOWN_CHANGE = "the branch has an unknown kind of change"
    INCOMPLETE_HISTORY = "the list of the branch's changes is not complete"


@dataclass(frozen=True)
class Admitted:
    pass


@dataclass(frozen=True)
class Refused:
    reason: Reason


@dataclass(frozen=True)
class JobRun:
    event: str | None
    action: str | None
    run: int | None
    commit: str | None
    head_repository: str | None
    base_repository: str | None
    base_branch: str | None
    workflow: str | None
    job: str | None
    attempt: int | None
    people: frozenset[int | None]


def _refusal_of_its_pull_request(job: JobRun) -> Reason | None:
    if job.event != "pull_request":
        return Reason.NOT_A_PULL_REQUEST
    if job.run is None or job.commit is None:
        return Reason.UNREADABLE
    if job.action not in allowed.ACTIONS:
        return Reason.ANOTHER_ACTION
    if job.head_repository != allowed.REPOSITORY:
        return Reason.ANOTHER_REPOSITORY
    if (job.base_repository, job.base_branch) != allowed.BASE:
        return Reason.ANOTHER_BASE
    return None


def _refusal_of_itself(job: JobRun) -> Reason | None:
    if job.workflow != allowed.WORKFLOW:
        return Reason.ANOTHER_WORKFLOW
    if job.job not in allowed.JOB_IDS:
        return Reason.UNKNOWN_JOB
    if job.attempt != 1:
        return Reason.ANOTHER_ATTEMPT
    if not job.people or None in job.people:
        return Reason.UNKNOWN_PERSON
    if not job.people <= allowed.PEOPLE:
        return Reason.NOT_ALLOWED
    return None


def admission_of(job: JobRun) -> Admitted | Refused:
    reason = _refusal_of_its_pull_request(job) or _refusal_of_itself(job)
    return Admitted() if reason is None else Refused(reason)
