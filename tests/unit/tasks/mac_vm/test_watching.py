from datetime import UTC, datetime, timedelta

import pytest

from tasks.ci_experiment.mac_vm_label import MAC_VM_LABEL_PREFIX
from tasks.mac_vm.github import GitHubError
from tasks.mac_vm.watching import Verdict, main, verdict_on
from tests.unit.tasks.mac_vm.recorded import (
    RUN,
    mac_vm_job,
    recorded,
    runner_environment,
)

NOW = datetime(2026, 12, 30, 17, tzinfo=UTC)
TESTS = "Run unit tests"


def _ago(minutes: float) -> str:
    moment = NOW - timedelta(minutes=minutes)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _done(tests: str | None, job: str | None) -> dict:
    steps = [
        {"name": "Checkout code", "conclusion": "success"},
        {"name": TESTS, "conclusion": tests},
        {"name": "Raise the job's annotations", "conclusion": "success"},
    ]
    return mac_vm_job(status="completed", conclusion=job, steps=steps)


@pytest.mark.parametrize(
    ("job", "verdict"),
    [
        (mac_vm_job(created_at=_ago(11.9)), None),
        (mac_vm_job(created_at=_ago(12)), Verdict.MOVED),
        (mac_vm_job(created_at=_ago(12), status="waiting"), Verdict.MOVED),
        (mac_vm_job(status="in_progress", started_at=_ago(64.9)), None),
        (mac_vm_job(status="in_progress", started_at=_ago(65)), Verdict.MOVED),
        (_done("success", "success"), Verdict.PASSED),
        (_done("success", "failure"), Verdict.MOVED),
        (_done("failure", "failure"), Verdict.FAILED),
        (_done("cancelled", "cancelled"), Verdict.MOVED),
        (_done("skipped", "failure"), Verdict.MOVED),
        (_done(None, "failure"), Verdict.MOVED),
        (_done(None, "success"), Verdict.MOVED),
        (
            mac_vm_job(status="completed", conclusion="failure", steps=[]),
            Verdict.MOVED,
        ),
        (
            mac_vm_job(status="completed", conclusion="success", steps=None),
            Verdict.MOVED,
        ),
    ],
)
def test_the_verdict_follows_what_github_shows(job, verdict):
    assert verdict_on(job, TESTS, NOW, watching_since=NOW) == verdict


@pytest.mark.parametrize(
    "job",
    [
        None,
        mac_vm_job(created_at=None),
        mac_vm_job(status="in_progress", started_at=None),
    ],
)
def test_without_a_moment_the_watch_itself_is_the_clock(job):
    assert verdict_on(job, TESTS, NOW, watching_since=NOW) is None
    assert (
        verdict_on(job, TESTS, NOW, watching_since=NOW - timedelta(minutes=65))
        == Verdict.MOVED
    )


class Watch:
    def __init__(self, folder) -> None:
        self.now = NOW
        self.output = folder / "output"
        self.output.write_text("")
        self.answers: list[object] = []
        self.asked: list[str] = []
        self.environment = runner_environment(
            GITHUB_OUTPUT=str(self.output), ACCELERATOR_MAC_VM_CHOICE="mac"
        )

    def ask(self, path: str, key: str) -> list[object]:
        self.asked.append(path)
        answer = (
            self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        )
        if answer is GitHubError:
            raise GitHubError
        return [recorded("jobs")[1], answer]

    def sleep(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)

    def run(self) -> int:
        return main(
            self.environment,
            MAC_VM_LABEL_PREFIX,
            self.ask,
            now=lambda: self.now,
            sleep=self.sleep,
        )

    @property
    def said(self) -> str:
        return self.output.read_text()


@pytest.fixture
def watch(tmp_path) -> Watch:
    return Watch(tmp_path)


@pytest.mark.parametrize("choice", ["github", "", None])
def test_a_job_that_was_not_chosen_needs_no_question(watch, choice):
    if choice is None:
        del watch.environment["ACCELERATOR_MAC_VM_CHOICE"]
    else:
        watch.environment["ACCELERATOR_MAC_VM_CHOICE"] = choice

    assert watch.run() == 0
    assert watch.said == "verdict=none\n"
    assert watch.asked == []


def test_a_second_attempt_needs_no_question(watch):
    watch.environment["GITHUB_RUN_ATTEMPT"] = "2"

    assert watch.run() == 0
    assert watch.said == "verdict=none\n"


def test_it_asks_once_a_minute_until_there_is_a_verdict(watch):
    running = mac_vm_job(status="in_progress", started_at=_ago(0))
    watch.answers = [running, GitHubError, running, _done("success", "success")]

    assert watch.run() == 0
    assert watch.said == "verdict=passed\n"
    assert watch.now - NOW == timedelta(minutes=3)


def test_it_asks_for_the_jobs_of_its_own_run_and_first_attempt(watch):
    watch.answers = [_done("success", "success")]
    watch.run()

    assert watch.asked == [
        f"repos/atomicinnovation/accelerator/actions/runs/{RUN}/attempts/1"
        "/jobs?per_page=100"
    ]


def test_a_failed_job_fails_the_watch_too(watch):
    watch.answers = [_done("failure", "failure")]

    assert watch.run() == 1
    assert watch.said == "verdict=failed\n"


def test_a_job_that_never_starts_moves(watch):
    watch.answers = [mac_vm_job(created_at=_ago(0))]

    assert watch.run() == 0
    assert watch.said == "verdict=moved\n"
    assert watch.now - NOW == timedelta(minutes=12)


def test_a_github_that_never_answers_moves_the_job(watch):
    watch.answers = [GitHubError]

    assert watch.run() == 0
    assert watch.said == "verdict=moved\n"
    assert watch.now - NOW < timedelta(minutes=80)
