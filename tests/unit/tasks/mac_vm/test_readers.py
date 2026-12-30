import copy
from dataclasses import dataclass, field
from typing import Any

import pytest

from tasks.ci_experiment.mac_vm_label import MAC_VM_LABEL_PREFIX
from tasks.mac_vm.readers import ApiAnswers, run_in_api, run_in_event
from tasks.mac_vm.rules import Admitted, Reason, Refused, admission_of
from tests.unit.tasks.mac_vm.recorded import (
    COMMIT,
    DEPENDABOT,
    JOB,
    LABEL,
    RUN,
    SOMEBODY_ELSE,
    mac_vm_job,
    recorded,
    runner_environment,
)

LATER = "2026-12-30T19:00:00Z"


@dataclass
class EventSource:
    event: Any = field(default_factory=lambda: recorded("event"))
    environment: dict[str, str] = field(default_factory=runner_environment)

    def admission(self):
        return admission_of(
            run_in_event(
                self.event, self.environment, self.environment["GITHUB_JOB"]
            )
        )


@dataclass
class ApiSource:
    run: Any = field(default_factory=lambda: recorded("run"))
    pull_request: Any = field(default_factory=lambda: recorded("pull-request"))
    activity: Any = field(
        default_factory=lambda: recorded("branch-activity")[-1:]
    )
    job: Any = field(default_factory=mac_vm_job)

    def __post_init__(self):
        self.pull_request["head"]["sha"] = COMMIT

    def read(self):
        return run_in_api(
            ApiAnswers(self.run, self.pull_request, self.job, self.activity),
            MAC_VM_LABEL_PREFIX,
        )

    def admission(self):
        return admission_of(self.read())


def _fork(source):
    fork = {"id": 1, "full_name": "somebody/accelerator", "fork": True}
    if isinstance(source, EventSource):
        source.event["pull_request"]["head"]["repo"] = fork
    else:
        source.run["head_repository"] = fork
        source.pull_request["head"]["repo"] = fork


def _deleted_fork(source):
    if isinstance(source, EventSource):
        source.event["pull_request"]["head"]["repo"] = None
    else:
        source.run["head_repository"] = None
        source.pull_request["head"]["repo"] = None


def _author(person):
    def change(source):
        if isinstance(source, EventSource):
            source.event["pull_request"]["user"]["id"] = person
        else:
            source.pull_request["user"]["id"] = person

    return change


def _sender(person):
    def change(source):
        if isinstance(source, EventSource):
            source.event["sender"]["id"] = person
        else:
            source.run["triggering_actor"]["id"] = person

    return change


def _actor(person):
    def change(source):
        if isinstance(source, EventSource):
            source.environment["GITHUB_ACTOR_ID"] = str(person)
        else:
            source.run["actor"]["id"] = person

    return change


def _dependabot(source):
    for change in (_author, _sender, _actor):
        change(DEPENDABOT)(source)


def _push(source):
    if isinstance(source, EventSource):
        source.environment["GITHUB_EVENT_NAME"] = "push"
        source.event = {"ref": "refs/heads/main", "sender": {"id": 16415}}
    else:
        source.run["event"] = "push"
        source.pull_request = None


def _pull_request_target(source):
    if isinstance(source, EventSource):
        source.environment["GITHUB_EVENT_NAME"] = "pull_request_target"
    else:
        source.run["event"] = "pull_request_target"


def _action(action):
    def change(source):
        if isinstance(source, EventSource):
            source.event["action"] = action
        else:
            source.run["created_at"] = LATER

    return change


def _another_workflow(source):
    if isinstance(source, EventSource):
        source.environment["GITHUB_WORKFLOW_REF"] = (
            "atomicinnovation/accelerator/.github/workflows/other.yml"
            "@refs/pull/395/merge"
        )
    else:
        source.run["path"] = ".github/workflows/other.yml"


def _second_attempt(source):
    if isinstance(source, EventSource):
        source.environment["GITHUB_RUN_ATTEMPT"] = "2"
    else:
        source.run["run_attempt"] = 2


def _unknown_job(source):
    if isinstance(source, EventSource):
        source.environment["GITHUB_JOB"] = "prerelease"
    else:
        source.job["labels"] = [f"{MAC_VM_LABEL_PREFIX}{RUN}-prerelease"]


def _no_run_number(source):
    if isinstance(source, EventSource):
        source.environment["GITHUB_RUN_ID"] = "seven"
    else:
        source.run["id"] = None


def _no_commit(source):
    if isinstance(source, EventSource):
        source.event["pull_request"]["head"]["sha"] = "main"
    else:
        source.run["head_sha"] = source.pull_request["head"]["sha"] = "main"


@pytest.mark.parametrize("make", [EventSource, ApiSource])
class TestBothReaders:
    def test_the_allowed_case_is_admitted(self, make):
        assert make().admission() == Admitted()

    @pytest.mark.parametrize(
        ("change", "reason"),
        [
            pytest.param(change, reason, id=name)
            for name, change, reason in [
                ("fork", _fork, Reason.ANOTHER_REPOSITORY),
                ("deleted-fork", _deleted_fork, Reason.ANOTHER_REPOSITORY),
                ("author", _author(SOMEBODY_ELSE), Reason.NOT_ALLOWED),
                ("sender", _sender(SOMEBODY_ELSE), Reason.NOT_ALLOWED),
                ("actor", _actor(SOMEBODY_ELSE), Reason.NOT_ALLOWED),
                ("no-author", _author(None), Reason.UNKNOWN_PERSON),
                ("no-sender", _sender(None), Reason.UNKNOWN_PERSON),
                ("no-actor", _actor(None), Reason.UNKNOWN_PERSON),
                ("number-as-text", _author("16415"), Reason.UNKNOWN_PERSON),
                ("dependabot", _dependabot, Reason.NOT_ALLOWED),
                ("push", _push, Reason.NOT_A_PULL_REQUEST),
                (
                    "pull-request-target",
                    _pull_request_target,
                    Reason.NOT_A_PULL_REQUEST,
                ),
                ("reopened", _action("reopened"), Reason.ANOTHER_ACTION),
                ("edited", _action("edited"), Reason.ANOTHER_ACTION),
                ("workflow", _another_workflow, Reason.ANOTHER_WORKFLOW),
                ("attempt", _second_attempt, Reason.ANOTHER_ATTEMPT),
                ("job", _unknown_job, Reason.UNKNOWN_JOB),
                ("no-run", _no_run_number, Reason.UNREADABLE),
                ("no-commit", _no_commit, Reason.UNREADABLE),
            ]
        ],
    )
    def test_any_other_case_is_refused_with_its_reason(
        self, make, change, reason
    ):
        source = make()
        change(source)

        assert source.admission() == Refused(reason)


class TestEveryMissingFieldRefuses:
    def test_in_the_event(self):
        for path in _paths(recorded("event")):
            source = EventSource()
            _remove(source.event, path)
            if path[-1] in _READ_FROM_THE_EVENT:
                assert isinstance(source.admission(), Refused), path

    def test_in_the_environment(self):
        for name in runner_environment():
            if name in {"GITHUB_JOB", "GITHUB_SHA", "GITHUB_REPOSITORY"}:
                continue
            source = EventSource()
            del source.environment[name]
            assert isinstance(source.admission(), Refused), name

    @pytest.mark.parametrize("event", [None, [], "text", 7, {}])
    def test_with_a_document_of_another_shape(self, event):
        assert isinstance(EventSource(event).admission(), Refused)

    @pytest.mark.parametrize("answer", ["run", "pull_request", "activity"])
    @pytest.mark.parametrize("shape", [None, [], "text", 7, {}])
    def test_in_the_api(self, answer, shape):
        source = ApiSource()
        setattr(source, answer, shape)
        if answer == "activity":
            source.pull_request["created_at"] = None

        assert isinstance(source.admission(), Refused)


_READ_FROM_THE_EVENT = {"action", "head", "sha", "pull_request", "sender"}


def _paths(document, before=()):
    for name, value in document.items():
        yield (*before, name)
        if isinstance(value, dict) and name not in {"base", "repository"}:
            yield from _paths(value, (*before, name))


def _remove(document, path):
    *parents, last = path
    for name in parents:
        document = document[name]
    del document[last]


class TestTheApiReader:
    def test_a_push_to_an_open_pull_request_is_a_synchronize(self):
        head = recorded("branch-activity")[1]
        source = ApiSource(activity=recorded("branch-activity")[1:])
        source.run["head_sha"] = source.pull_request["head"]["sha"] = head[
            "after"
        ]
        source.run["created_at"] = "2026-12-30T16:59:49Z"

        assert source.read().action == "synchronize"
        assert source.admission() == Admitted()

    def test_a_run_long_after_the_last_push_is_neither(self):
        source = ApiSource(activity=recorded("branch-activity")[1:])
        source.run["created_at"] = LATER

        assert source.read().action is None

    def test_a_run_before_the_push_was_not_started_by_it(self):
        source = ApiSource()
        source.pull_request["created_at"] = LATER
        source.run["created_at"] = "2026-12-30T16:00:00Z"

        assert source.read().action is None

    def test_answers_about_two_branches_are_refused(self):
        source = ApiSource()
        source.pull_request["head"]["ref"] = "another-branch"

        assert source.admission() == Refused(Reason.UNREADABLE)

    def test_a_branch_that_moved_on_is_refused(self):
        source = ApiSource()
        source.pull_request["head"]["sha"] = "a" * 40

        assert source.admission() == Refused(Reason.UNREADABLE)

    @pytest.mark.parametrize(
        "labels",
        [
            [],
            None,
            ["macos-latest"],
            [LABEL, "macos-latest"],
            [f"{MAC_VM_LABEL_PREFIX}7-unit"],
            [7],
        ],
    )
    def test_only_the_one_label_of_this_run_names_a_job(self, labels):
        source = ApiSource(job=mac_vm_job(labels=labels))

        assert source.admission() == Refused(Reason.UNKNOWN_JOB)

    def test_the_label_names_the_job_whatever_its_name_is(self):
        assert ApiSource(job=mac_vm_job(name="Anything")).read().job == JOB

    def test_the_answers_stay_as_they_were(self):
        source = ApiSource()
        before = copy.deepcopy(source)
        source.admission()

        assert source == before
