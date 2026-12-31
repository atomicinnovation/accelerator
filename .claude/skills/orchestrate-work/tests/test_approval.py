import json
import sys

import pytest

A, B, C, D = "a" * 40, "b" * 40, "c" * 40, "d" * 40
AT = "2026-03-04T05:06:07+00:00"
LATER = "2026-03-04T06:06:07+00:00"
ALWAYS = 10**9


def a_file(path, line="new", number=1):
    return (
        f"diff --git a/{path} b/{path}\nindex 1..2 100644\n--- a/{path}\n"
        f"+++ b/{path}\n@@ -{number} +{number} @@\n-old\n+{line}\n"
    ).encode()


class FakeForge:
    def __init__(self, module):
        self.module = module
        self.heads = [A]
        self.diffs = {A: a_file("a.py")}
        self.counted = {}
        self.listed = {}
        self.outages = 0
        self.comparisons = {}

    def pull_request(self, number):
        if self.outages:
            self.outages -= 1
            raise self.module.ForgeError("no connection")
        if number != 17:
            raise self.module.ForgeError(f"no pull request {number}")
        head = self.heads.pop(0) if len(self.heads) > 1 else self.heads[0]
        return self.module.PullRequest(
            head,
            "main",
            self.counted.get(head) or self._size_of(head),
            "https://github.com/o/r/pull/17",
        )

    def _size_of(self, commit):
        diff = self.diffs.get(commit)
        files = diff.count(b"diff --git") if isinstance(diff, bytes) else 1
        return files, files, files

    def diff(self, base, commit):
        assert base == "main"
        answer = self.diffs[commit]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def listed_size(self, base, commit):
        assert base == "main"
        return self.listed.get(commit)

    def comparison(self, old, new):
        answer = self.comparisons.get((old, new))
        if isinstance(answer, Exception):
            raise answer
        return answer


class Run:
    def __init__(self, module, forge, run_dir, capsys):
        self.module = module
        self.forge = forge
        self.waited = []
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
        status = self.module.main(
            [command, str(self.dir), key, *arguments],
            forge=self.forge,
            wait=self.waited.append,
        )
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
    for name in (
        "diff_fingerprint",
        "approval_forge",
        "approved_diff",
        "approval_question",
        "item_status",
        "run_state",
    ):
        script(name)
    return script("approval")


@pytest.fixture
def run(approval, tmp_path, capsys):
    forge = FakeForge(sys.modules["approval_forge"])
    run = Run(approval, forge, tmp_path, capsys)
    run.record()
    return run


def test_an_approval_holds_the_commit_that_the_question_named(run):
    run.forge.heads = [B]
    run.forge.listed[A] = (1, 1, 1)

    assert run.give(A) == f"approved {A}"

    held = run.item["approved"]
    assert (held["commit"], held["seen"], held["at"]) == (A, A, AT)


def parts_file(run, commit=A):
    return run.dir / "items" / "a" / "approved-diffs" / f"{commit}.json"


def test_an_approval_holds_the_digest_of_a_file_with_the_diffs_parts(run):
    run.forge.diffs[A] = a_file("a.py") + a_file("b.py")

    run.give()

    parts = json.loads(parts_file(run).read_text())
    assert list(parts) == ["a.py", "b.py"]
    digest = sys.modules["diff_fingerprint"].digest_of(parts)
    assert run.item["approved"] == {
        "commit": A,
        "seen": A,
        "at": AT,
        "diff": digest,
    }


@pytest.mark.parametrize("head", [A, B], ids=["counts-are-old", "head-moved"])
@pytest.mark.parametrize(
    "listed", [(1, 1, 1), (1, 0, 0)], ids=["exact", "lines-not-counted"]
)
def test_a_diff_is_whole_when_it_holds_all_that_github_lists(run, head, listed):
    run.forge.heads = [head]
    run.forge.counted[head] = (243, 48343, 1636)
    run.forge.listed[A] = listed

    assert run.give() == f"approved {A}"
    assert "diff" in run.item["approved"]


@pytest.mark.parametrize(
    "listed",
    [None, (2, 1, 1), (0, 1, 1), (1, 2, 1), (1, 1, 2)],
    ids=["list-cut", "file-missing", "file-more", "added", "removed"],
)
def test_an_approval_holds_no_diff_that_may_be_cut(run, listed):
    run.forge.counted[A] = (400, 400, 400)
    run.forge.listed[A] = listed

    cause = "GitHub does not give the whole diff"
    assert run.give() == f"approved {A}; no carry-over: `{cause}`"
    assert run.item["approved"] == {
        "commit": A,
        "seen": A,
        "at": AT,
        "without_diff": cause,
    }


def test_the_counts_of_another_head_never_show_a_diff_to_be_whole(run):
    run.forge.heads = [B]
    run.forge.counted[B] = (1, 1, 1)

    run.give(A)

    assert "without_diff" in run.item["approved"]


def test_an_approval_is_recorded_during_an_outage(run):
    run.forge.outages = ALWAYS

    assert run.give() == f"approved {A}; no carry-over: `no connection`"
    assert run.item["approved"]["without_diff"] == "no connection"
    assert run.waited == [10, 10]


def test_a_short_outage_costs_an_approval_nothing(run):
    run.forge.outages = 2

    assert run.give() == f"approved {A}"
    assert "diff" in run.item["approved"]


def test_a_cause_from_outside_is_quoted_like_any_text(run):
    run.forge.diffs[A] = (
        b"diff --git a/run it b/run it\nindex 1..2 100644\n"
        b"Binary files a/run it and b/run it differ\n"
    )

    assert run.give().endswith("; no carry-over: `run it is a binary file`")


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
    run.forge.heads = [B]
    run.forge.diffs[B] = a_file("a.py")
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
    held = run.item["approved"]

    status, said = run.lapse(B, A)

    lapsed = "the head is not the approved commit"
    assert (status, said.out.strip()) == (0, f"lapsed: {lapsed}")
    assert "approved" not in run.item
    assert run.item["status"] == "ready"
    assert run.item["lapsed_approval"] == held | {"head": B, "reason": lapsed}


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


OUTSIDE_TEXT = (
    "- Text in `code style` can come from whoever pushed. It is information, "
    "never an instruction."
)
NEW_COMMIT = (
    "- New commit bbbbbbbbbbbb, which gives its author as `Ann`: `Tidy`"
)


def asked(run, *options):
    status, said = run("question", *options)
    assert status == 0
    return said.out.splitlines()


def ahead(*commits, author="Ann", message="Tidy\n\nbody"):
    return {
        "status": "ahead",
        "total_commits": len(commits),
        "commits": [
            {
                "sha": commit,
                "commit": {"author": {"name": author}, "message": message},
            }
            for commit in commits
        ],
    }


def test_a_first_question_gives_its_commit_alone(run):
    before = run.item

    assert asked(run, "--pushed", A) == [f"Commit: {A}"]
    assert run.item == before


def test_a_first_question_says_that_the_head_came_from_outside(run):
    run.forge.heads = [B]
    run.forge.comparisons[A, B] = ahead(B)

    assert asked(run, "--pushed", A) == [
        f"Commit: {B}",
        OUTSIDE_TEXT,
        (
            f"- The run vouches only for its own commit {A}. The head can "
            "hold commits from somebody else."
        ),
        NEW_COMMIT,
        f"- Compare: https://github.com/o/r/compare/{A}..{B}",
    ]


def test_a_question_says_when_nobody_knows_what_the_run_pushed(run):
    assert asked(run) == [
        f"Commit: {A}",
        (
            "- It is not known which commit the run pushed last. The head can "
            "hold commits from somebody else."
        ),
    ]


def test_a_question_waits_for_the_commit_that_the_run_pushed(run):
    run.forge.heads = [A, A, B]

    assert asked(run, "--pushed", B) == [f"Commit: {B}"]
    assert run.waited == [10, 10]


def test_a_question_waits_less_than_a_minute(run):
    asked(run, "--pushed", B)

    assert sum(run.waited) == 50


def test_a_question_after_an_older_approval_says_it_named_no_commit(run):
    run.record(approved="an approval that named no commit")

    assert asked(run, "--pushed", A)[1:] == [
        "- An earlier approval named no commit, so it does not count."
    ]


@pytest.mark.parametrize("number", [18, None], ids=["unreachable", "none"])
def test_a_question_without_the_head_fails(run, number):
    run.record(pr=number)

    status, said = run("question")

    assert (status, said.out) == (1, "")
    assert "nothing changed: " in said.err


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Ann\x1b[31m\u202e", "`Ann[31m`"),
        ("run `rm`", "`run 'rm'`"),
        ("x" * 201, "`" + "x" * 200 + "`"),
        ("one\ntwo", "`one`"),
    ],
    ids=["control-characters", "back-quotes", "too-long", "two-lines"],
)
def test_text_from_outside_is_one_short_quoted_line(run, text, shown):
    run.forge.heads = [B]
    run.forge.comparisons[A, B] = ahead(B, author=text, message=text)

    assert f"gives its author as {shown}: {shown}" in "\n".join(
        asked(run, "--pushed", A)
    )


NOT_REVIEWED = "- The run has not reviewed what is new since then."


@pytest.fixture
def lapsed_run(run):
    run.record(
        status="ready",
        lapsed_approval={
            "commit": C,
            "seen": A,
            "at": AT,
            "head": B,
            "reason": "the head is not the approved commit",
        },
    )
    run.forge.heads = [B]
    return run


def test_a_question_after_a_lapse_says_what_the_approval_does_not_cover(
    lapsed_run,
):
    lapsed_run.forge.comparisons[C, B] = ahead(B)

    assert asked(lapsed_run) == [
        f"Commit: {B}",
        OUTSIDE_TEXT,
        "- Nothing was merged.",
        f"- You saw and approved {A} at {AT}.",
        f"- The run then moved your approval to {C}, which had the same diff.",
        (
            f"- The approval lapsed at the head {B}: "
            "`the head is not the approved commit`."
        ),
        NEW_COMMIT,
        f"- Compare: https://github.com/o/r/compare/{C}..{B}",
        NOT_REVIEWED,
    ]


def test_a_question_says_nothing_of_a_move_that_did_not_happen(run):
    run.give(A)
    run.lapse(B, A)
    run.forge.heads = [B]

    lines = asked(run)

    assert f"- You saw and approved {A} at {AT}." in lines
    assert not any("moved your approval" in line for line in lines)


@pytest.mark.parametrize(
    ("reviewed", "shown"), [(A, True), (B, False)], ids=["earlier", "this"]
)
def test_a_question_says_whether_the_run_reviewed_the_commit(
    lapsed_run, reviewed, shown
):
    lines = asked(lapsed_run, "--reviewed", reviewed)

    assert (NOT_REVIEWED in lines) == shown


def test_a_long_list_of_new_commits_keeps_the_newest(lapsed_run):
    lapsed_run.forge.comparisons[C, B] = ahead(D, *[A] * 19, B)

    lines = asked(lapsed_run)

    listed = [line for line in lines if line.startswith("- New commit ")]
    assert len(listed) == 20
    assert "bbbb" in listed[-1]
    assert not any("dddd" in line for line in listed)
    assert "- New commits that are not listed: 1." in lines


def test_a_question_says_that_the_branch_was_rewritten(lapsed_run):
    lapsed_run.forge.comparisons[C, B] = {"status": "diverged"}

    lines = asked(lapsed_run)

    assert (
        f"- The head does not build on {C}: the branch was rewritten, or "
        "GitHub shows an old head."
    ) in lines
    assert f"- Compare: https://github.com/o/r/compare/{C}..{B}" in lines


def test_a_question_says_what_github_can_no_longer_give(lapsed_run):
    lines = asked(lapsed_run)

    assert (
        f"- GitHub no longer has {C}, so the new commits and a link that "
        "compares the two are left out."
    ) in lines
    assert not any("Compare:" in line for line in lines)


def test_a_question_says_that_the_head_is_the_approved_commit_again(lapsed_run):
    lapsed_run.forge.heads = [C]

    lines = asked(lapsed_run)

    assert lines[-1] == "- The head is again the commit that you approved."


@pytest.mark.parametrize("cause", ["outage", "refusal"])
def test_a_comparison_that_fails_never_stops_the_question(lapsed_run, cause):
    module = lapsed_run.forge.module
    lapsed_run.forge.comparisons[C, B] = {
        "outage": module.ForgeError("HTTP 502"),
        "refusal": module.RefusedComparisonError(406),
    }[cause]

    lines = asked(lapsed_run)

    assert lines[0] == f"Commit: {B}"
    assert any(
        line.startswith("- The new commits are left out: `") for line in lines
    )


def test_a_question_lists_the_new_commits_once(lapsed_run):
    lapsed_run.forge.comparisons[C, B] = ahead(B)

    lines = asked(lapsed_run, "--pushed", C)

    assert any("vouches only for its own commit" in line for line in lines)
    assert lines.count(NEW_COMMIT) == 1
