"""Finds the jobs that wait for this Mac, and says which one may have it."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import quote

from . import allowed
from .answers import found_at, moment, number, text
from .github import GitHub, GitHubError
from .pushers import admission_of_pushes
from .readers import ApiAnswers, run_in_api
from .registrar_words import NotServedError, Obstacle
from .rules import Reason, Refused, admission_of
from .runners import whole_list

_ROOT = f"repos/{allowed.REPOSITORY}"
_ACTIVE = ("queued", "in_progress")
_MOST_LISTED = 100
LONGEST_WAIT = timedelta(minutes=8)
_CLOCKS_DIFFER_BY = timedelta(minutes=1)

type Ask = Callable[[str], object]


@dataclass(frozen=True)
class WaitingJob:
    number: int
    run: int
    id: str
    commit: str
    label: str
    queued: datetime

    @property
    def request(self) -> dict[str, object]:
        return {
            "ask": "job",
            "number": self.number,
            "run": self.run,
            "job": self.id,
            "commit": self.commit,
        }


def _jobs_of(run: int) -> str:
    return f"{_ROOT}/actions/runs/{run}/jobs?per_page={_MOST_LISTED}"


def _label_of(job: object) -> str:
    labels = found_at(job, "labels")
    [label] = labels if isinstance(labels, list) else []
    return str(label)


def _is_still_open_at(pull_request: object, commit: object) -> bool:
    return (
        found_at(pull_request, "state") == "open"
        and found_at(pull_request, "head", "sha") == commit
    )


def _pull_request_of(run: object, ask: Ask) -> object:
    listed = found_at(run, "pull_requests")
    numbers = [
        number(found_at(each, "number"))
        for each in (listed if isinstance(listed, list) else [None])
    ]
    is_our_own = (
        found_at(run, "head_repository", "full_name") == allowed.REPOSITORY
    )
    # GitHub takes a pull request out of the list when it is closed.
    if is_our_own and not numbers:
        raise NotServedError(Obstacle.MOVED_ON)
    if len(numbers) != 1 or numbers[0] is None:
        raise NotServedError(Reason.UNREADABLE, is_a_refusal=True)
    pull_request = ask(f"{_ROOT}/pulls/{numbers[0]}")
    if not _is_still_open_at(pull_request, found_at(run, "head_sha")):
        raise NotServedError(Obstacle.MOVED_ON)
    return pull_request


class WaitingJobs:
    def __init__(
        self, github: GitHub, label_prefix: str, now: Callable[[], datetime]
    ) -> None:
        self._github = github
        self._prefix = label_prefix
        self._now = now

    def _active_runs(self) -> Iterator[int]:
        for status in _ACTIVE:
            document = self._github.read_if_changed(
                f"{_ROOT}/actions/runs?event=pull_request&status={status}"
                f"&per_page={_MOST_LISTED}"
            )
            runs = found_at(document, "workflow_runs")
            if not isinstance(runs, list):
                raise GitHubError("the answer has another shape")
            for run in runs:
                people = {
                    number(found_at(run, "actor", "id")),
                    number(found_at(run, "triggering_actor", "id")),
                }
                found = number(found_at(run, "id"))
                if found and people <= allowed.PEOPLE:
                    yield found

    def _asks_for_this_mac(self, job: object) -> bool:
        labels = found_at(job, "labels")
        return isinstance(labels, list) and any(
            str(label).lower().startswith(self._prefix) for label in labels
        )

    def found(self) -> list[tuple[int, int]]:
        """Give each waiting job with its run, the oldest first."""
        waiting: list[tuple[datetime, int, int]] = []
        for run in dict.fromkeys(self._active_runs()):
            document = self._github.read_if_changed(_jobs_of(run))
            jobs = found_at(document, "jobs")
            if not isinstance(jobs, list):
                raise GitHubError("the answer has another shape")
            for job in jobs:
                queued = moment(found_at(job, "created_at"))
                job_number = number(found_at(job, "id"))
                is_waiting = found_at(job, "status") == "queued"
                if (
                    is_waiting
                    and self._asks_for_this_mac(job)
                    and queued
                    and job_number
                ):
                    waiting.append((queued, run, job_number))
        return [(run, job) for _, run, job in sorted(waiting)]

    def require_an_age_of_at_most(
        self, limit: timedelta, queued: datetime
    ) -> None:
        if not -_CLOCKS_DIFFER_BY <= self._now() - queued <= limit:
            raise NotServedError(Obstacle.WAITED_TOO_LONG)

    def _the_one_that_waits(
        self, jobs: list[object], wanted: int
    ) -> tuple[object, datetime]:
        job = next(
            (each for each in jobs if found_at(each, "id") == wanted), None
        )
        queued = moment(found_at(job, "created_at"))
        if found_at(job, "status") != "queued" or queued is None:
            raise NotServedError(Obstacle.NO_LONGER_WAITS)
        self.require_an_age_of_at_most(LONGEST_WAIT, queued)
        if any(
            each is not job
            and self._asks_for_this_mac(each)
            and found_at(each, "status") != "completed"
            for each in jobs
        ):
            raise NotServedError(Obstacle.SEVERAL_JOBS, is_a_refusal=True)
        return job, queued

    def admitted_for_now(self, run: int, job: int) -> WaitingJob:
        """Judge a job by answers that may come from an earlier look."""
        return self._admitted(run, job, self._github.read_if_changed)

    def admitted_by_new_answers(self, run: int, job: int) -> WaitingJob:
        return self._admitted(run, job, self._github.read)

    def _admitted(self, run_number: int, wanted: int, ask: Ask) -> WaitingJob:
        run = ask(f"{_ROOT}/actions/runs/{run_number}")
        jobs = whole_list(ask(_jobs_of(run_number)), "jobs")
        job, queued = self._the_one_that_waits(jobs, wanted)
        pull_request = _pull_request_of(run, ask)
        branch = text(found_at(pull_request, "head", "ref")) or ""
        reference = quote(f"refs/heads/{branch}", safe="")
        activity = ask(
            f"{_ROOT}/activity?ref={reference}&per_page={_MOST_LISTED}"
        )
        read = run_in_api(
            ApiAnswers(run, pull_request, job, activity), self._prefix
        )
        admission = admission_of(read)
        if isinstance(admission, Refused):
            raise NotServedError(admission.reason, is_a_refusal=True)
        if read.run != run_number or read.commit is None or read.job is None:
            raise NotServedError(Reason.UNREADABLE, is_a_refusal=True)
        # One push by a colleague must not stop the service, so this is no
        # refusal that counts.
        pushes = admission_of_pushes(activity, read.commit)
        if isinstance(pushes, Refused):
            raise NotServedError(pushes.reason)
        return WaitingJob(
            number=wanted,
            run=run_number,
            id=read.job,
            commit=read.commit,
            label=_label_of(job),
            queued=queued,
        )
