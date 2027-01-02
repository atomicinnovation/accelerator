import json
import os
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from watch_support import (
    FakeClock,
    FakeGitHub,
    check,
    held,
    is_held,
    view,
)

AFTER = "2026-03-04T06:00:00Z"
READY = view([check("build")])
MERGED = view(state="MERGED")
FAILED = view([check("build", "FAILURE")], merge_state="BLOCKED")
PENDING_AT_A_NEW_HEAD = view(
    [check("build", status="QUEUED")], merge_state="BLOCKED", head="new"
)
WAITING = "waiting for its turn to merge"
STALE_LINE = "stale: #17 changed shared"
TURN = "merge-turn"


class Forge(FakeGitHub):
    def __init__(self):
        super().__init__([READY])
        self.next_views = {}
        self.shows_merges = True
        self.asked_about = []
        self.during_a_merge = lambda: None
        self.during_a_check = lambda: None
        self.add("17", ["shared"])
        self.add("18", ["shared"])

    def view(self, pr):
        if self.next_views.get(pr):
            return self.next_views[pr].pop(0)
        merged = pr in {number for number, _, _ in self.merges}
        return MERGED if merged and self.shows_merges else READY

    def pull_request(self, number):
        self.asked_about.append(number)
        self.during_a_check()
        return super().pull_request(number)

    def merge(self, pr, method, head, lock):
        self.during_a_merge()
        answer = super().merge(pr, method, head, lock)
        if answer[0]:
            self.add(pr, ["shared"], AFTER)
        return answer


@pytest.fixture
def forge():
    return Forge()


@pytest.fixture
def run_dir(record):
    return record(others={"b": {"status": "running", "next": "L7", "pr": 18}})


@pytest.fixture
def start(watch_pr, forge, run_dir, monkeypatch):
    monkeypatch.setattr(watch_pr, "PATIENCE_WITH_THE_RECORD", 0.01)

    def begin(number="17", key="a", merging=True):
        args = watch_pr.parse_arguments(
            [
                *(number, "--run", str(run_dir), "--subject", key),
                *("--interval", "10", "--timeout", "100"),
                *(["--merge"] if merging else []),
            ]
        )
        lines = []
        reporter = watch_pr.Reporter(number, None, key, str)
        say = reporter.say
        reporter.say = lambda line: (lines.append(line), say(line))
        watch = watch_pr.Watch(args, forge, FakeClock(), reporter)
        watch.lines = lines
        return watch

    return begin


def turn_is_taken(run_dir):
    turn = run_dir / TURN
    return turn.exists() and is_held(turn)


@contextmanager
def turn_of_another_watch(run_dir):
    turn = run_dir / TURN
    turn.touch()
    with held(turn):
        yield


def test_of_two_ready_watches_one_merges_and_the_other_is_stale(
    watch_pr, forge, start
):
    first, second = start("17", "a"), start("18", "b")
    forge.during_a_merge = second.poll

    assert first.run() == watch_pr.MERGED
    assert second.lines == [WAITING]
    assert second.run() == watch_pr.STALE_RESULT
    assert second.lines == [WAITING, STALE_LINE]
    assert [number for number, _, _ in forge.merges] == ["17"]


def test_nobody_checks_or_merges_until_the_merge_shows(
    watch_pr, forge, start, run_dir
):
    forge.shows_merges = False
    first, second = start("17", "a"), start("18", "b")
    first.poll()
    forge.asked_about.clear()

    assert second.poll() is None
    assert second.lines == [WAITING]
    assert forge.asked_about == []

    forge.shows_merges = True
    assert first.run() == watch_pr.MERGED
    assert not turn_is_taken(run_dir)
    assert second.run() == watch_pr.STALE_RESULT
    assert len(forge.merges) == 1


@pytest.mark.parametrize("merging", [True, False])
def test_a_watch_has_the_turn_while_it_checks(forge, start, run_dir, merging):
    taken = []
    forge.during_a_check = lambda: taken.append(turn_is_taken(run_dir))

    start(merging=merging).poll()

    assert taken == [True]


def test_the_record_can_be_written_while_a_watch_checks(forge, start, run_dir):
    locked = []
    forge.during_a_check = lambda: locked.append(is_held(run_dir))

    start().poll()

    assert locked == [False]


def test_a_refused_merge_frees_the_turn(watch_pr, forge, start, run_dir):
    forge.merge_result = (False, "not allowed")

    assert start().run() == watch_pr.MERGE_REFUSED
    assert not turn_is_taken(run_dir)


def test_a_watch_that_only_reports_ready_frees_the_turn(
    watch_pr, forge, start, run_dir
):
    watch = start(merging=False)

    assert watch.run() == watch_pr.READY
    assert watch.lines == ["ready to merge"]
    assert not turn_is_taken(run_dir)


def test_a_time_out_frees_the_turn_though_the_merge_never_showed(
    watch_pr, forge, start, run_dir
):
    forge.shows_merges = False

    assert start().run() == watch_pr.TIMED_OUT
    assert len(forge.merges) == 1
    assert not turn_is_taken(run_dir)


def test_a_check_that_takes_too_long_frees_the_turn_until_the_next_poll(
    watch_pr, forge, start, run_dir
):
    def take_too_long():
        raise watch_pr.HostError("timed out after 60.0 seconds")

    forge.during_a_check = take_too_long
    watch = start()

    assert watch.poll() is None
    assert watch.lines == [
        "staleness not checked: timed out after 60.0 seconds"
    ]
    assert not turn_is_taken(run_dir)

    forge.during_a_check = lambda: None
    assert watch.run() == watch_pr.MERGED


def test_a_record_held_by_somebody_else_frees_the_turn(forge, start, run_dir):
    watch = start()

    with held(run_dir):
        assert watch.poll() is None

    assert forge.merges == []
    assert not turn_is_taken(run_dir)


@pytest.fixture
def unanswered(forge, start):
    def never_answer():
        raise subprocess.TimeoutExpired("gh", 60)

    forge.during_a_merge = never_answer
    watch = start()
    assert watch.poll() is None
    forge.during_a_merge = lambda: None
    return watch


def test_a_merge_without_an_answer_keeps_the_turn(
    watch_pr, forge, start, run_dir, unanswered
):
    other = start("18", "b")

    assert turn_is_taken(run_dir)
    assert other.poll() is None
    assert other.lines == [WAITING]
    assert unanswered.run() == watch_pr.MERGED
    assert not turn_is_taken(run_dir)


def test_the_turn_ends_when_the_next_reading_no_longer_allows_the_merge(
    forge, run_dir, unanswered
):
    forge.next_views["17"] = [PENDING_AT_A_NEW_HEAD]

    assert unanswered.poll() is None
    assert not turn_is_taken(run_dir)


def test_an_outage_after_a_merge_without_an_answer_keeps_the_turn(
    watch_pr, forge, run_dir, unanswered, monkeypatch
):
    def fail(pr):
        raise watch_pr.HostError("network down")

    monkeypatch.setattr(forge, "view", fail)

    assert unanswered.poll() is None
    assert turn_is_taken(run_dir)


def test_a_check_that_failed_before_the_turn_came_ends_the_watch(
    watch_pr, forge, start, run_dir
):
    watch = start()
    with turn_of_another_watch(run_dir):
        watch.poll()
    forge.next_views["17"] = [READY, FAILED]

    assert watch.run() == watch_pr.CHECKS_FAILED
    assert watch.lines == [WAITING, "checks failing: build"]
    assert forge.merges == []


def test_a_new_head_before_the_turn_came_is_waited_for(
    watch_pr, forge, start, run_dir
):
    watch = start()
    forge.next_views["17"] = [READY, PENDING_AT_A_NEW_HEAD]

    assert watch.poll() is None
    assert forge.merges == []
    assert not turn_is_taken(run_dir)
    assert watch.run() == watch_pr.MERGED


def test_a_watch_whose_turn_never_comes_times_out(
    watch_pr, forge, start, run_dir
):
    watch = start()

    with turn_of_another_watch(run_dir):
        status = watch.run()

    assert status == watch_pr.TIMED_OUT
    assert watch.lines[-1] == f"timed out with {WAITING}"
    assert forge.merges == []


def next_free_descriptor():
    descriptor = os.open(os.devnull, os.O_RDONLY)
    os.close(descriptor)
    return descriptor


def test_waiting_for_the_turn_keeps_no_file_open(start, run_dir):
    watch = start()

    with turn_of_another_watch(run_dir):
        before = next_free_descriptor()
        watch.poll()
        watch.poll()
        assert next_free_descriptor() == before


def test_a_base_that_requires_no_check_needs_no_turn(
    watch_pr, forge, start, run_dir
):
    forge.required = set()

    with turn_of_another_watch(run_dir):
        status = start().run()

    assert status == watch_pr.MERGED


WATCH = Path(__file__).resolve().parents[1] / "scripts" / "watch_pr.py"
GH_THAT_HANGS = f"""#!{sys.executable}
import json, os, sys, time
from pathlib import Path

here = Path(__file__).parent
step = (here / "hangs-at").read_text()
words = sys.argv[1:]


def hang():
    (here / "process").write_text(str(os.getpid()))
    (here / "hangs").touch()
    time.sleep(60)


if words[:2] == ["pr", "view"]:
    print(json.dumps({json.dumps(READY)!s}))
elif words[:2] == ["pr", "merge"]:
    hang()
elif "actions/runs" in words[-1]:
    if step == "check":
        hang()
    print(json.dumps({{"created_at": "2026-03-04T05:06:07Z"}}))
elif "rules/" in words[-1]:
    print("[]")
else:
    print(json.dumps({{"contexts": ["build"]}}))
"""


def wait_for(file):
    deadline = time.monotonic() + 20
    while not file.exists():
        assert time.monotonic() < deadline, f"no {file.name}"
        time.sleep(0.01)


@pytest.mark.parametrize("step", ["check", "merge"])
def test_a_watch_that_is_killed_frees_the_turn(
    record, tmp_path, monkeypatch, step
):
    run_dir = record()
    folder = tmp_path / "bin"
    folder.mkdir()
    gh = folder / "gh"
    gh.write_text(GH_THAT_HANGS)
    gh.chmod(0o755)
    (folder / "hangs-at").write_text(step)
    monkeypatch.setenv("PATH", str(folder), prepend=os.pathsep)

    with subprocess.Popen(
        [
            *(sys.executable, WATCH, "17", "--merge"),
            *("--run", run_dir, "--subject", "a"),
        ],
        stdout=subprocess.DEVNULL,
    ) as watch:
        try:
            wait_for(folder / "hangs")
            assert turn_is_taken(run_dir)
        finally:
            watch.kill()

    command = int((folder / "process").read_text())
    try:
        os.kill(command, 0)
        assert not turn_is_taken(run_dir)
        assert is_held(run_dir) is (step == "merge")
    finally:
        os.kill(command, signal.SIGKILL)
