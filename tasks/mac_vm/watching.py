"""Watches the Mac VM job of a run and says whether its result counts."""

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path

from . import allowed
from .answers import found_at, moment
from .github import Asker, GitHubError
from .readers import job_named_by

CHOICE = "ACCELERATOR_MAC_VM_CHOICE"
_STARTS_WITHIN = timedelta(minutes=12)
_ENDS_WITHIN = timedelta(minutes=65)
_BETWEEN_QUESTIONS = 60.0
_WATCHED = allowed.LONGEST_FIRST[0]


class Verdict(StrEnum):
    NONE = "none"
    PASSED = "passed"
    FAILED = "failed"
    MOVED = "moved"


def _result_of(job: object, test_step: str) -> Verdict:
    steps = found_at(job, "steps")
    tests = [
        found_at(step, "conclusion")
        for step in (steps if isinstance(steps, list) else ())
        if found_at(step, "name") == test_step
    ]
    if tests == ["failure"]:
        return Verdict.FAILED
    if tests == ["success"] and found_at(job, "conclusion") == "success":
        return Verdict.PASSED
    return Verdict.MOVED


def verdict_on(
    job: object, test_step: str, now: datetime, watching_since: datetime
) -> Verdict | None:
    status = found_at(job, "status")
    if status == "completed":
        return _result_of(job, test_step)
    field, limit = "created_at", _STARTS_WITHIN
    if status == "in_progress":
        field, limit = "started_at", _ENDS_WITHIN
    since = moment(found_at(job, field)) or watching_since
    return Verdict.MOVED if now - since >= limit else None


def _watch(
    run: str,
    label_prefix: str,
    ask: Asker,
    now: Callable[[], datetime],
    sleep: Callable[[float], None],
) -> Verdict:
    since = now()
    path = (
        f"repos/{allowed.REPOSITORY}/actions/runs/{run}/attempts/1/jobs"
        "?per_page=100"
    )
    while now() - since < _STARTS_WITHIN + _ENDS_WITHIN:
        try:
            jobs = ask(path, "jobs")
        except GitHubError:
            sleep(_BETWEEN_QUESTIONS)
            continue
        watched = next(
            (
                job
                for job in jobs
                if job_named_by(found_at(job, "labels"), run, label_prefix)
                == _WATCHED.id
            ),
            None,
        )
        verdict = verdict_on(watched, _WATCHED.test_step, now(), since)
        if verdict is not None:
            return verdict
        sleep(_BETWEEN_QUESTIONS)
    return Verdict.MOVED


def main(
    environment: Mapping[str, str],
    label_prefix: str,
    ask: Asker,
    now: Callable[[], datetime],
    sleep: Callable[[float], None],
) -> int:
    was_chosen = environment.get(CHOICE) == "mac"
    is_first = environment["GITHUB_RUN_ATTEMPT"] == "1"
    verdict = Verdict.NONE
    if was_chosen and is_first:
        run = environment["GITHUB_RUN_ID"]
        verdict = _watch(run, label_prefix, ask, now, sleep)
    print(f"The job in the Mac's virtual machine: {verdict.value}")
    with Path(environment["GITHUB_OUTPUT"]).open("a") as output:
        output.write(f"verdict={verdict.value}\n")
    return 1 if verdict is Verdict.FAILED else 0
