import json

import pytest

A, B, C, D = "a" * 40, "b" * 40, "c" * 40, "d" * 40
AT = "2026-03-04T05:06:07+00:00"
LATER = "2026-03-04T06:06:07+00:00"


class Run:
    def __init__(self, module, run_dir, capsys):
        self.module = module
        self.dir = run_dir
        self.capsys = capsys

    def record(self, **fields):
        item = {"status": "paused", "next": "L7", "pr": 17, "level": 3}
        item["questions"] = str(self.dir / "question.md")
        self.save(item | fields)

    def save(self, item):
        state = {"settings": {}, "items": {"a": item}}
        (self.dir / "state.json").write_text(json.dumps(state))

    @property
    def item(self):
        return json.loads((self.dir / "state.json").read_text())["items"]["a"]

    def ask(self, text):
        (self.dir / "question.md").write_text(text)

    def __call__(self, command, *arguments, key="a"):
        status = self.module.main([command, str(self.dir), key, *arguments])
        return status, self.capsys.readouterr()

    def answer(self, commit, at=AT):
        return self("give", commit, "--as", "coordinator", "--at", at)

    def give(self, commit=A):
        self.ask(f"Asked: {AT}\nCommit: {commit}\n")
        status, said = self.answer(commit)
        assert status == 0
        return said.out.strip()

    def lapse(self, head, approved):
        line = f"head {head} is not the approved commit {approved}"
        return self("lapse", line, "--as", "coordinator", "--at", LATER)


@pytest.fixture
def approval(script):
    for name in ("item_status", "run_state"):
        script(name)
    return script("approval")


@pytest.fixture
def run(approval, tmp_path, capsys):
    run = Run(approval, tmp_path, capsys)
    run.record()
    return run


def test_an_approval_holds_the_commit_that_the_question_named(run):
    assert run.give(A) == f"approved {A}"

    assert run.item["approved"] == {"commit": A, "seen": A, "at": AT}


def test_a_new_approval_ends_the_lapse_that_its_question_was_about(run):
    run.record(lapsed_approval={"seen": C})

    run.give(A)

    assert "lapsed_approval" not in run.item


@pytest.mark.parametrize(
    "text",
    [
        "Asked: now\n",
        "Commit: abc123\n",
        f"Commit: {A}\nCommit: {B}\n",
        f"Asked: 1\nCommit: {A}\nAsked: 2\nCommit: {B}\n",
        f"Asked: 1\nCommit: {A}\nAsked: 2\n",
    ],
    ids=["none", "shortened", "two", "an-earlier-round", "a-later-round"],
)
def test_a_commit_that_the_last_question_does_not_name_is_not_approved(
    run, text
):
    run.ask(text)

    status, said = run.answer(A)

    assert status == 1
    assert "nothing changed: the last question in" in said.err
    assert "approved" not in run.item


def test_the_last_round_of_the_questions_is_the_one_answered(run):
    run.ask(f"Asked: 1\nCommit: {A}\n\nAsked: 2\nCommit: {B}\n")

    run.answer(B)

    assert run.item["approved"]["seen"] == B


@pytest.mark.parametrize("missing", ["questions", "pr"])
def test_an_item_without_a_question_or_a_pull_request_gets_none(run, missing):
    run.ask(f"Commit: {A}\n")
    run.save({k: v for k, v in run.item.items() if k != missing})

    status, said = run.answer(A)

    assert status == 1
    assert "no question or pull request" in said.err
    assert "approved" not in run.item


def test_a_question_that_cannot_be_read_gives_no_approval(run):
    assert run.answer(A)[0] == 1
    assert "approved" not in run.item


@pytest.mark.parametrize(
    "arguments",
    [(A,), (A[:7], "--as", "coordinator")],
    ids=["by-nobody", "short-commit"],
)
def test_an_approval_given_wrongly_is_refused(run, arguments):
    run.ask(f"Commit: {A}\n")

    with pytest.raises(SystemExit) as refusal:
        run("give", *arguments)

    assert refusal.value.code == 2
    assert "approved" not in run.item


def test_only_an_item_of_the_run_is_approved(run):
    with pytest.raises(SystemExit) as refusal:
        run("give", A, "--as", "coordinator", "--at", AT, key="b")

    assert refusal.value.code == 2


def test_a_lapse_keeps_what_the_next_question_needs(run):
    run.give()
    run.save(run.item | {"status": "running"})

    status, said = run.lapse(B, A)

    lapsed = "the head is not the approved commit"
    assert (status, said.out.strip()) == (0, f"lapsed: {lapsed}")
    assert "approved" not in run.item
    assert run.item["status"] == "ready"
    assert run.item["lapsed_approval"] == {
        "commit": A,
        "seen": A,
        "at": AT,
        "head": B,
        "reason": lapsed,
    }


def test_a_lapse_recorded_twice_changes_nothing_more(run):
    run.give()
    run.save(run.item | {"status": "running"})
    run.lapse(B, A)
    once = run.item

    _, said = run.lapse(B, A)

    assert said.out.strip() == "no approval"
    assert run.item == once


def test_a_lapse_leaves_an_approval_of_another_commit(run):
    run.give()
    run.save(run.item | {"status": "running"})
    held = run.item["approved"]

    _, said = run.lapse(C, B)

    assert said.out.strip() == f"approved {A}"
    assert run.item["approved"] == held
    assert run.item["status"] == "ready"


def test_a_lapse_can_name_the_last_line_as_the_events_log_holds_it(run):
    run.give()

    line = f"PR #17 head {B} is not the approved commit {A}"
    status, _ = run("lapse", line, "--as", "coordinator", "--at", LATER)

    assert status == 0
    assert "approved" not in run.item


@pytest.mark.parametrize(
    "line",
    [
        "merged",
        f"head {B[:7]} is not the approved commit {A}",
        f"head {B} is not the approved commit {A}\nmerged",
        f"head {B} is not the approved commit {A} yet",
    ],
    ids=["another-ending", "short-commit", "two-lines", "more-text"],
)
def test_no_other_line_ends_an_approval(run, line):
    run.give()

    status, said = run("lapse", line, "--as", "coordinator", "--at", LATER)

    assert status == 1
    assert "nothing changed: not the last line of such a watch" in said.err
    assert "approved" in run.item


@pytest.mark.parametrize(
    "record",
    [{"status": "paused"}, {"status": "running", "next": "repair"}],
    ids=["paused", "at-another-step"],
)
def test_a_lapse_leaves_an_item_that_is_not_watched_where_it_is(run, record):
    run.give()
    run.save(run.item | record)

    run.lapse(B, A)

    assert run.item["status"] == record["status"]
    assert "approved" not in run.item


def test_only_the_coordinator_ends_an_approval(run):
    run.give()

    with pytest.raises(SystemExit):
        run("lapse", f"head {B} is not the approved commit {A}")

    assert "approved" in run.item


@pytest.mark.parametrize(
    ("fields", "answer"),
    [
        ({}, "approval needed"),
        ({"approved": True}, "approval needed"),
        ({"level": 2}, "approval not needed"),
        (
            {"level": 2, "approved": {"commit": A, "seen": A, "at": AT}},
            "approval not needed",
        ),
    ],
    ids=["none", "true", "level-2", "level-2-approved"],
)
def test_the_status_says_whether_the_user_must_be_asked(run, fields, answer):
    run.record(**fields)

    status, said = run("status")

    assert (status, said.out.strip()) == (0, answer)


def test_the_status_names_the_approved_commit(run):
    run.give()

    assert run("status")[1].out.strip() == f"approved {A}"


def test_reading_the_status_asks_for_no_time(run, approval, monkeypatch):
    monkeypatch.setattr(approval, "utc_now", lambda: pytest.fail("asked"))

    assert run("status")[0] == 0
