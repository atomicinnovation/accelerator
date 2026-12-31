from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from . import allowed
from .answers import commit, found_at, moment, number, number_in, text
from .pushers import KINDS_OF_MOVE
from .rules import JobRun

_GITHUB_STARTS_A_RUN_WITHIN = timedelta(minutes=2)


def _workflow_in(reference: str | None) -> str | None:
    path, at, _ = (reference or "").partition("@")
    beginning = f"{allowed.REPOSITORY}/"
    if not at or not path.startswith(beginning):
        return None
    return path.removeprefix(beginning)


def run_in_event(
    event: object, environment: Mapping[str, str], job: str | None
) -> JobRun:
    pull_request = found_at(event, "pull_request")
    return JobRun(
        event=environment.get("GITHUB_EVENT_NAME"),
        action=text(found_at(event, "action")),
        run=number_in(environment.get("GITHUB_RUN_ID")),
        commit=commit(found_at(pull_request, "head", "sha")),
        head_repository=text(
            found_at(pull_request, "head", "repo", "full_name")
        ),
        base_repository=text(
            found_at(pull_request, "base", "repo", "full_name")
        ),
        base_branch=text(found_at(pull_request, "base", "ref")),
        workflow=_workflow_in(environment.get("GITHUB_WORKFLOW_REF")),
        job=job,
        attempt=number_in(environment.get("GITHUB_RUN_ATTEMPT")),
        people=frozenset(
            {
                number(found_at(pull_request, "user", "id")),
                number(found_at(event, "sender", "id")),
                number_in(environment.get("GITHUB_ACTOR_ID")),
            }
        ),
    )


@dataclass(frozen=True)
class ApiAnswers:
    run: object
    pull_request: object
    job: object
    activity: object


def job_named_by(labels: object, run: object, prefix: str) -> str | None:
    for job in allowed.LONGEST_FIRST:
        if labels == [f"{prefix}{run}-{job.name}"]:
            return job.id
    return None


def _is_the_one_run_for(run: object, pull_request: object) -> bool:
    listed = found_at(run, "pull_requests")
    ones: list[object] = listed if isinstance(listed, list) else []
    numbers = [number(found_at(each, "number")) for each in ones]
    this_one = number(found_at(pull_request, "number"))
    return this_one is not None and numbers == [this_one]


def _commit_of_both(run: object, pull_request: object) -> str | None:
    same_branch = found_at(run, "head_branch") == found_at(
        pull_request, "head", "ref"
    )
    same_commit = found_at(run, "head_sha") == found_at(
        pull_request, "head", "sha"
    )
    is_its_run = _is_the_one_run_for(run, pull_request)
    if not (is_its_run and same_branch and same_commit):
        return None
    return commit(found_at(run, "head_sha"))


def _followed(started: datetime | None, cause: datetime | None) -> bool:
    if started is None or cause is None:
        return False
    return timedelta() <= started - cause <= _GITHUB_STARTS_A_RUN_WITHIN


def _action_behind(answers: ApiAnswers) -> str | None:
    """Tell what started a run, because the API does not say it."""
    started = moment(found_at(answers.run, "created_at"))
    listed = answers.activity
    changes: list[object] = listed if isinstance(listed, list) else []
    has_moved = any(
        text(found_at(change, "activity_type")) in KINDS_OF_MOVE
        and found_at(change, "after") == found_at(answers.run, "head_sha")
        and _followed(started, moment(found_at(change, "timestamp")))
        for change in changes
    )
    if has_moved:
        return "synchronize"
    opened = moment(found_at(answers.pull_request, "created_at"))
    return "opened" if _followed(started, opened) else None


def run_in_api(answers: ApiAnswers, label_prefix: str) -> JobRun:
    run, pull_request = answers.run, answers.pull_request
    run_number = number(found_at(run, "id"))
    return JobRun(
        event=text(found_at(run, "event")),
        action=_action_behind(answers),
        run=run_number,
        commit=_commit_of_both(run, pull_request),
        head_repository=text(found_at(run, "head_repository", "full_name")),
        base_repository=text(
            found_at(pull_request, "base", "repo", "full_name")
        ),
        base_branch=text(found_at(pull_request, "base", "ref")),
        workflow=text(found_at(run, "path")),
        job=job_named_by(
            found_at(answers.job, "labels"), run_number, label_prefix
        ),
        attempt=number(found_at(run, "run_attempt")),
        people=frozenset(
            {
                number(found_at(pull_request, "user", "id")),
                number(found_at(run, "actor", "id")),
                number(found_at(run, "triggering_actor", "id")),
            }
        ),
    )
