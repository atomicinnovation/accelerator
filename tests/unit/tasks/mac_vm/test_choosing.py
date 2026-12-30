import json
from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.mac_vm_label import (
    MAC_VM_LABEL_PREFIX,
    asks_for_a_mac_vm,
)
from tasks.mac_vm.choosing import main
from tasks.mac_vm.github import GitHubError
from tests.unit.tasks.mac_vm.recorded import (
    DEPENDABOT,
    SOMEBODY_ELSE,
    mac_vm_job,
    recorded,
    runner_environment,
)

NOW = datetime(2026, 12, 30, 17, tzinfo=UTC)


def _text(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class PretendGitHub:
    def __init__(self) -> None:
        self.jobs: dict[int, list[object]] = {}
        self.asked: list[str] = []
        self.fails = False

    def __call__(self, path: str, key: str) -> list[object]:
        self.asked.append(path)
        if self.fails:
            raise GitHubError
        if key == "workflow_runs":
            return [{"id": run} for run in self.jobs]
        run = int(path.partition("/runs/")[2].partition("/")[0])
        return self.jobs[run]


class ChoosingJob:
    def __init__(self, folder) -> None:
        self.folder = folder
        self.github = PretendGitHub()
        self.event = recorded("event")
        self.output = folder / "output"
        self.environment = runner_environment(
            GITHUB_JOB="choose-mac",
            GITHUB_EVENT_PATH=str(folder / "event.json"),
            GITHUB_OUTPUT=str(self.output),
            ACCELERATOR_MAC_VM_UNTIL=_text(NOW + timedelta(hours=8)),
        )

    def choose(self) -> str:
        (self.folder / "event.json").write_text(json.dumps(self.event))
        self.output.write_text("")
        main(self.environment, asks_for_a_mac_vm, self.github, NOW)
        return self.output.read_text()


@pytest.fixture
def choosing(tmp_path) -> ChoosingJob:
    return ChoosingJob(tmp_path)


MAC = "unit=mac\n"
GITHUB = "unit=github\n"


def test_an_allowed_job_goes_to_the_mac_while_the_switch_is_on(choosing):
    assert choosing.choose() == MAC


@pytest.mark.parametrize(
    "until",
    [
        None,
        "",
        "on",
        _text(NOW - timedelta(hours=1)),
        _text(NOW),
        _text(NOW + timedelta(hours=12, seconds=1)),
    ],
)
def test_with_the_switch_off_every_job_goes_to_github(choosing, until):
    if until is None:
        del choosing.environment["ACCELERATOR_MAC_VM_UNTIL"]
    else:
        choosing.environment["ACCELERATOR_MAC_VM_UNTIL"] = until

    assert choosing.choose() == GITHUB
    assert choosing.github.asked == []


def _push(choosing):
    choosing.environment["GITHUB_EVENT_NAME"] = "push"


def _fork(choosing):
    choosing.event["pull_request"]["head"]["repo"]["full_name"] = "a/fork"


def _stacked(choosing):
    choosing.event["pull_request"]["base"]["ref"] = "another-branch"


def _bot(choosing):
    choosing.event["pull_request"]["user"]["id"] = DEPENDABOT


def _another_author(choosing):
    choosing.event["pull_request"]["user"]["id"] = SOMEBODY_ELSE


def _second_attempt(choosing):
    choosing.environment["GITHUB_RUN_ATTEMPT"] = "2"


@pytest.mark.parametrize(
    "change",
    [_push, _fork, _stacked, _bot, _another_author, _second_attempt],
)
def test_a_job_that_the_rules_refuse_goes_to_github(choosing, change):
    change(choosing)

    assert choosing.choose() == GITHUB
    assert choosing.github.asked == []


def _queued(minutes: float, **changes) -> dict:
    return mac_vm_job(
        created_at=_text(NOW - timedelta(minutes=minutes)), **changes
    )


@pytest.mark.parametrize(
    "job",
    [
        pytest.param(mac_vm_job(status="in_progress"), id="running"),
        pytest.param(_queued(7.9), id="waiting"),
        pytest.param(_queued(1, status="waiting"), id="another-waiting-word"),
        pytest.param(
            mac_vm_job(created_at=None), id="waiting-for-an-unknown-time"
        ),
    ],
)
def test_without_a_free_place_the_job_goes_to_github(choosing, job):
    choosing.github.jobs = {7: [recorded("jobs")[1], job]}

    assert choosing.choose() == GITHUB


@pytest.mark.parametrize(
    "job",
    [
        pytest.param(_queued(8), id="waits-too-long"),
        pytest.param(mac_vm_job(status="completed"), id="done"),
        pytest.param(
            _queued(1, labels=["macos-latest"]), id="on-githubs-machine"
        ),
    ],
)
def test_a_job_that_holds_no_place_leaves_it_free(choosing, job):
    choosing.github.jobs = {7: [job]}

    assert choosing.choose() == MAC


def test_the_running_and_the_waiting_runs_are_read_once(choosing):
    choosing.github.jobs = {7: []}
    choosing.choose()

    runs = "repos/atomicinnovation/accelerator/actions/runs"
    assert choosing.github.asked == [
        f"{runs}?event=pull_request&status=in_progress&per_page=100",
        f"{runs}?event=pull_request&status=queued&per_page=100",
        f"{runs}/7/jobs?per_page=100",
    ]


def test_an_error_of_github_gives_githubs_machines(choosing):
    choosing.github.fails = True

    assert choosing.choose() == GITHUB


@pytest.mark.parametrize("event", ["{", "[]"])
def test_an_unreadable_event_gives_githubs_machines(choosing, event):
    choosing.output.write_text("")
    (choosing.folder / "event.json").write_text(event)

    main(choosing.environment, asks_for_a_mac_vm, choosing.github, NOW)

    assert choosing.output.read_text() == GITHUB


def test_the_log_gives_the_reason(choosing, capsys):
    _another_author(choosing)
    choosing.choose()

    assert capsys.readouterr().out == (
        "unit: github (a person behind the job is not on the list)\n"
    )


def test_the_labels_beginning_is_the_one_that_is_looked_for(choosing):
    other = _queued(1, labels=[f"{MAC_VM_LABEL_PREFIX}9-anything"])
    choosing.github.jobs = {9: [other]}

    assert choosing.choose() == GITHUB
