import fcntl
import os
from contextlib import contextmanager

import pytest

AT = "2026-03-04T05:06:07+00:00"
LINE_SEPARATOR = chr(0x2028)
LATER = "2026-03-04T09:00:00+00:00"
REASON = "#18 changed shared"
STALE_LINE = f"PR #17 stale: {REASON}"
QUESTION = (
    f"{AT}, after 2 re-tests: re-test once more, merge it as it stands, "
    "or pause it?"
)
AT_THE_LIMIT = {"status": "ready", "re_tests": 2, "open_decision": QUESTION}


@pytest.fixture
def item_status(script):
    return script("item_status")


@pytest.fixture
def run_state(item_status, script):
    return script("run_state")


@pytest.fixture
def retest(run_state, script):
    return script("retest")


class Run:
    def __init__(self, directory, run_state, retest, capsys):
        self.directory = directory
        self.run_state = run_state
        self.retest = retest
        self.capsys = capsys
        run_state.initialise(directory, "run-1", AT)
        run_state.update(
            directory,
            "settings",
            {"involvement": {"run": 2}},
            AT,
            by="coordinator",
        )

    def record(self, **fields):
        item = {"status": "running", "next": "L7", "pr": 17, **fields}
        self.run_state.update(
            self.directory, "items/a", item, AT, by="coordinator"
        )
        return self

    def log(self, *entries, subject="a"):
        with (self.directory / "events.log").open("a") as log:
            log.writelines(f"{AT}\t{subject}\t{entry}\n" for entry in entries)
        return self

    @property
    def item(self):
        return self.run_state.read(self.directory, "items/a")

    @property
    def state_file(self):
        return (self.directory / "state.json").read_bytes()

    def count(self, *options, key="a", at=AT):
        status = self.retest.main(
            [
                *(str(self.directory), key, "--as", "coordinator"),
                *("--at", at, *options),
            ]
        )
        return status, self.capsys.readouterr()

    def line(self, *options, **more):
        status, printed = self.count(*options, **more)
        assert status == 0
        return printed.out.strip()

    def tick(self):
        return self.run_state.tick(self.directory, AT)[:-1]


@pytest.fixture
def run(tmp_path, run_state, retest, capsys):
    return Run(tmp_path / "run", run_state, retest, capsys)


def test_an_item_without_a_count_had_no_re_test(run, item_status):
    assert item_status.retests_of(run.record().item) == 0


def test_a_stored_count_is_read_back_the_same(run, item_status):
    assert item_status.retests_of(run.record(re_tests=2).item) == 2


@pytest.mark.parametrize("before", [0, 1])
def test_a_stale_end_below_the_limit_sends_the_item_to_its_update(run, before):
    run.record(**({"re_tests": before} if before else {})).log(STALE_LINE)

    assert run.line() == f"update a: re-test {before + 1}"
    assert run.item == {
        "status": "ready",
        "next": "update",
        "pr": 17,
        "stale_because": REASON,
        "re_tests": before + 1,
    }
    assert run.tick() == ["dispatch a update"]


def test_a_re_test_is_recorded_in_one_write(run, run_state, monkeypatch):
    run.record().log(STALE_LINE)
    writes = []
    write = run_state._write

    def counted(*arguments):
        writes.append(arguments)
        write(*arguments)

    monkeypatch.setattr(run_state, "_write", counted)

    run.line()

    assert len(writes) == 1


def test_a_stale_end_at_the_limit_is_put_to_the_user(run):
    run.record(re_tests=2).log(STALE_LINE)

    assert run.line() == "ask a: 2 re-tests were made"
    assert run.item == {
        "status": "ready",
        "next": "L7",
        "pr": 17,
        "stale_because": REASON,
        "re_tests": 2,
        "open_decision": QUESTION,
    }
    assert run.tick() == []


def test_a_re_test_that_the_user_allowed_counts_and_ends_the_question(run):
    run.record(**AT_THE_LIMIT).log(STALE_LINE)

    assert run.line("--allowed") == "update a: re-test 3"
    assert "open_decision" not in run.item
    assert (run.item["re_tests"], run.item["next"]) == (3, "update")
    assert run.tick() == ["dispatch a update"]


def test_an_allowed_re_test_leaves_another_question_open(run):
    question = f"Defer it? {QUESTION}"
    run.record(**AT_THE_LIMIT | {"open_decision": question}).log(STALE_LINE)

    assert run.line("--allowed") == "update a: re-test 3"
    assert run.item["open_decision"] == "Defer it?"


@pytest.mark.parametrize(
    "fields",
    [
        {"open_decision": "Defer it?"},
        {"status": "ready", "open_decision": None},
        {"next": "update"},
    ],
    ids=["another-question", "no-question", "another-step"],
)
def test_nothing_is_allowed_without_its_question(run, fields):
    run.record(**AT_THE_LIMIT | fields).log(STALE_LINE)
    before = run.state_file

    assert run.line("--allowed").startswith("withheld a: ")
    assert run.state_file == before


def test_a_repeated_answer_counts_once(run):
    run.record(**AT_THE_LIMIT).log(STALE_LINE)

    run.line("--allowed")

    assert run.line("--allowed").startswith("withheld a: ")
    assert run.item["re_tests"] == 3


def test_every_re_test_beyond_the_limit_is_asked_about_again(run):
    run.record(re_tests=3).log(STALE_LINE)

    assert run.line(at=LATER) == "ask a: 3 re-tests were made"
    assert run.item["open_decision"] == QUESTION.replace(AT, LATER).replace(
        "after 2", "after 3"
    )


@pytest.mark.parametrize(
    "fields",
    [{"on_hold": "deferral"}, {"open_decision": "Defer it?"}, {"level": 3}],
    ids=["hold", "decision", "approval"],
)
def test_what_came_first_withholds_the_re_test(run, fields):
    run.record(**fields).log(STALE_LINE)
    before = run.item

    assert run.line() == "withheld a: its watch no longer decides about it"
    assert run.item == before | {"status": "ready"}


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "ready"},
        {"status": "deferred"},
        {"next": "update"},
        {"next": "W9.1"},
    ],
)
def test_a_record_that_has_moved_on_is_left_alone(run, fields):
    run.record(**fields).log(STALE_LINE)
    before = run.state_file

    assert run.line().startswith("withheld a: ")
    assert run.state_file == before


def test_the_last_stale_line_of_the_items_own_pull_request_is_taken(run):
    hostile = "#18 changed $(touch x), \"a' b`, c" + LINE_SEPARATOR
    run.record().log("PR #17 stale: #16 changed old")
    run.log(f"PR #17 stale: {hostile}")
    run.log("PR #170 stale: #1 changed a", "PR #17 merged")
    run.log("PR #17 stale: #2 changed b", subject="b")
    with (run.directory / "events.log").open("ab") as log:
        log.write(f"{AT}\ta\tPR #17 sta".encode() + b"\xc3")

    run.line()

    assert run.item["stale_because"] == hostile


def assert_nothing_changed(run, reason, **options):
    before = run.state_file
    status, printed = run.count(**options)
    assert status == 1
    assert printed.out == ""
    assert printed.err.startswith("nothing changed: ")
    assert reason in printed.err
    assert run.state_file == before


def test_a_watch_that_did_not_end_as_stale_counts_nothing(run):
    run.record().log("PR #17 merged")

    assert_nothing_changed(run, "no watch of a ended as stale")


def test_an_unknown_item_counts_nothing(run):
    run.record().log(STALE_LINE)

    assert_nothing_changed(run, "b", key="b")


def test_a_missing_log_counts_nothing(run):
    run.record()
    (run.directory / "events.log").unlink()

    assert_nothing_changed(run, "events.log")


def test_a_missing_state_file_is_named(run):
    (run.directory / "state.json").unlink()

    status, printed = run.count()

    assert status == 1
    assert "state.json" in printed.err


@contextmanager
def held(run_dir):
    holder = os.open(run_dir, os.O_RDONLY)
    fcntl.flock(holder, fcntl.LOCK_EX)
    try:
        yield
    finally:
        os.close(holder)


def test_a_record_that_stays_held_counts_nothing(run, monkeypatch):
    run.record().log(STALE_LINE)
    monkeypatch.setattr(run.retest, "PATIENCE_WITH_A_MERGE", 0.01)

    with held(run.directory):
        assert_nothing_changed(run, "another process is changing")


def test_a_count_waits_longer_than_a_merge_may_take(run, monkeypatch):
    run.record().log(STALE_LINE)
    amend_item = run.retest.amend_item
    waits = []

    def amend(run_dir, key, decide, at, patience):
        waits.append(patience)
        return amend_item(run_dir, key, decide, at, patience)

    monkeypatch.setattr(run.retest, "amend_item", amend)

    run.line()

    assert len(waits) == 1
    assert waits[0] > 60


def test_only_the_coordinator_counts(run, retest):
    with pytest.raises(SystemExit):
        retest.main([str(run.directory), "a"])


def test_a_damaged_count_changes_nothing_and_says_so(run):
    run.record(re_tests="two").log(STALE_LINE)
    before = run.state_file

    status, printed = run.count()

    assert status == 1
    assert printed.err.startswith("nothing changed: ")
    assert run.state_file == before
