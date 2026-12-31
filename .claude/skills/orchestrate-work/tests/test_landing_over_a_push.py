import importlib.util
import sys
from pathlib import Path

import pytest

A, B = "a" * 40, "b" * 40
AT = "2026-03-04T05:06:07+00:00"
WATCH = (
    Path(__file__).resolve().parents[2] / "land-pr" / "scripts" / "watch_pr.py"
)


def diff_that_adds(line):
    return (
        b"diff --git a/a.py b/a.py\nindex 1..2 100644\n--- a/a.py\n"
        b"+++ b/a.py\n@@ -1 +1 @@\n-old\n+%b\n" % line
    )


class Forge:
    def __init__(self, pull_request):
        self.as_pull_request = pull_request
        self.head = A
        self.diffs = {A: diff_that_adds(b"new")}
        self.merged = None

    def push(self, commit, diff):
        self.head = commit
        self.diffs[commit] = diff

    def pull_request(self, number):
        return self.as_pull_request(self.head, "main", (1, 1, 1), "")

    def diff(self, base, commit):
        return self.diffs[commit]

    def view(self, pr):
        return {
            "state": "MERGED" if self.merged else "OPEN",
            "mergeStateStatus": "CLEAN",
            "headRefOid": self.head,
            "baseRefName": "main",
            "statusCheckRollup": [],
        }

    def required_checks(self, base):
        return set()

    def merge(self, pr, method, head, lock):
        if head != self.head:
            return False, "head changed"
        self.merged = head
        return True, ""


class Landing:
    def __init__(self, script, run_dir, capsys):
        for name in (
            "diff_fingerprint",
            "approval_forge",
            "approved_diff",
            "approval_question",
            "item_status",
            "recovery",
        ):
            script(name)
        self.run_state = script("run_state")
        self.approval = script("approval")
        spec = importlib.util.spec_from_file_location("watch_pr", WATCH)
        self.watch_pr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.watch_pr)
        self.forge = Forge(sys.modules["approval_forge"].PullRequest)
        self.dir = run_dir
        self.capsys = capsys
        self._open_the_run()

    def _open_the_run(self):
        self.run_state.initialise(self.dir, "run-1", AT)
        self.run_state.update(
            self.dir,
            "settings",
            {"merge_authority": True},
            AT,
            by="coordinator",
        )
        question = self.dir / "question.md"
        question.write_text(f"Asked: {AT}\nCommit: {A}\n")
        item = {"status": "ready", "next": "L7", "pr": 17, "level": 3}
        self.run_state.update(
            self.dir,
            "items/a",
            item | {"questions": str(question)},
            AT,
            by="coordinator",
        )
        self.command("give", A, "--as", "coordinator")

    def command(self, name, *arguments):
        self.approval.main(
            [name, str(self.dir), "a", *arguments, "--at", AT],
            forge=self.forge,
            tracker=str,
        )
        return self.capsys.readouterr().out.strip()

    def recover(self):
        self.run_state.recover(self.dir, AT)

    def tick(self):
        return self.run_state.tick(self.dir, AT)[0]

    def watch(self):
        self.run_state.update(self.dir, "items/a/status", "running", AT)
        options = ["--merge", "--run", str(self.dir), "--subject", "a"]
        status = self.watch_pr.main(
            ["17", *options, "--interval", "0"], github=self.forge
        )
        return status, self.capsys.readouterr().out.splitlines()[-1]


@pytest.fixture
def landing(script, tmp_path, capsys):
    return Landing(script, tmp_path / "run", capsys)


def test_an_interruption_after_another_head_costs_one_more_watch(landing):
    landing.forge.push(B, diff_that_adds(b"new"))
    first, _ = landing.watch()
    landing.recover()

    assert (first, landing.tick()) == (9, "watch a")
    second, last_line = landing.watch()
    landing.command("lapse", last_line, "--as", "coordinator")

    assert (second, landing.tick()) == (9, "approval a")
    assert landing.forge.merged is None


def test_a_pushed_rebase_merges_only_after_its_carry_over(landing):
    landing.forge.push(B, diff_that_adds(b"new"))
    status, last_line = landing.watch()
    assert (status, landing.forge.merged) == (9, None)

    landing.command("carry-over", B, "--from", A)
    landing.command("lapse", last_line, "--as", "coordinator")

    assert landing.tick() == "watch a"
    assert landing.watch() == (0, "merged")
    assert landing.forge.merged == B


def test_a_pushed_change_is_asked_about_and_never_merged(landing):
    landing.forge.push(B, diff_that_adds(b"newer"))
    landing.command("carry-over", B, "--from", A)

    assert landing.tick() == "approval a"
    assert landing.watch()[0] == landing.watch_pr.WITHHELD
    assert landing.forge.merged is None
