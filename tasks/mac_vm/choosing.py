"""Picks the machine of each macOS test job. Any doubt means GitHub's."""

import json
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta
from pathlib import Path

from . import allowed
from .answers import found_at, moment, number
from .github import Asker, GitHubError
from .readers import run_in_event
from .rules import Admitted, Reason, admission_of
from .switch import VARIABLE, serving_until

type LabelTest = Callable[[Iterable[str]], bool]
_HOLDS_A_PLACE_FOR = timedelta(minutes=8)
_ACTIVE = ("in_progress", "queued")
_UNREADABLE = (OSError, ValueError, KeyError)


def _holds_a_place(job: object, now: datetime) -> bool:
    match found_at(job, "status"):
        case "completed":
            return False
        case "in_progress":
            return True
    queued = moment(found_at(job, "created_at"))
    return queued is None or now - queued < _HOLDS_A_PLACE_FOR


def _is_a_mac_vm_job(job: object, asks_for_a_mac_vm: LabelTest) -> bool:
    labels = found_at(job, "labels")
    return isinstance(labels, list) and asks_for_a_mac_vm(map(str, labels))


def _active_runs(ask: Asker) -> set[int]:
    runs = f"repos/{allowed.REPOSITORY}/actions/runs"
    found = [
        number(found_at(run, "id"))
        for status in _ACTIVE
        for run in ask(
            f"{runs}?event=pull_request&status={status}&per_page=100",
            "workflow_runs",
        )
    ]
    if None in found:
        raise GitHubError("a run has no number")
    return {run for run in found if run is not None}


def _places_taken(
    ask: Asker, asks_for_a_mac_vm: LabelTest, now: datetime
) -> int:
    return sum(
        _is_a_mac_vm_job(job, asks_for_a_mac_vm) and _holds_a_place(job, now)
        for run in _active_runs(ask)
        for job in ask(
            f"repos/{allowed.REPOSITORY}/actions/runs/{run}/jobs?per_page=100",
            "jobs",
        )
    )


def _reasons_against(
    environment: Mapping[str, str],
    asks_for_a_mac_vm: LabelTest,
    ask: Asker,
    now: datetime,
) -> dict[str, str | None]:
    names = [job.name for job in allowed.LONGEST_FIRST]
    if serving_until(environment.get(VARIABLE), now) is None:
        return dict.fromkeys(names, "the switch is off")
    try:
        event = json.loads(Path(environment["GITHUB_EVENT_PATH"]).read_text())
    except _UNREADABLE:
        return dict.fromkeys(names, Reason.UNREADABLE.value)
    reasons: dict[str, str | None] = {}
    for job in allowed.LONGEST_FIRST:
        admission = admission_of(run_in_event(event, environment, job.id))
        is_admitted = isinstance(admission, Admitted)
        reasons[job.name] = None if is_admitted else admission.reason.value
    if None not in reasons.values():
        return reasons
    try:
        free = allowed.MOST_JOB_VMS - _places_taken(ask, asks_for_a_mac_vm, now)
    except GitHubError:
        return dict.fromkeys(names, "GitHub gave no answer")
    for name, reason in reasons.items():
        if reason is None and free <= 0:
            reasons[name] = "no virtual machine is free"
        elif reason is None:
            free -= 1
    return reasons


def main(
    environment: Mapping[str, str],
    asks_for_a_mac_vm: LabelTest,
    ask: Asker,
    now: datetime,
) -> None:
    reasons = _reasons_against(environment, asks_for_a_mac_vm, ask, now)
    with Path(environment["GITHUB_OUTPUT"]).open("a") as output:
        for name, reason in reasons.items():
            machine = "mac" if reason is None else "github"
            print(f"{name}: {machine} ({reason or 'a place is free'})")
            output.write(f"{name}={machine}\n")
