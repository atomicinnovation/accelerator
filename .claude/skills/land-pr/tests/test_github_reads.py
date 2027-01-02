import json
import subprocess
from datetime import UTC, datetime

import pytest

REPO = "repos/o/r"
COMMIT = "c" * 40
HEAD = "d" * 40


class Gh:
    def __init__(self):
        self.answers = {}
        self.commands = []
        self.limits = []

    def run(self, command, timeout, check=False, **_):
        self.commands.append(command)
        self.limits.append(timeout)
        answer = self.answers.get(tuple(command[1:3]), self.answers.get(None))
        if isinstance(answer, Exception):
            raise answer
        status, out, error = answer
        if check and status:
            raise subprocess.CalledProcessError(status, command, out, error)
        return subprocess.CompletedProcess(command, status, out, error)

    def answer(self, body, command=None):
        self.answers[command] = (0, json.dumps(body), "")


@pytest.fixture
def gh(watch_pr, monkeypatch):
    stand_in = Gh()
    monkeypatch.setattr(watch_pr.subprocess, "run", stand_in.run)
    return stand_in


@pytest.fixture
def github(watch_pr, gh):
    return watch_pr.GitHub("o/r")


def test_a_run_is_dated_by_its_creation_not_by_its_last_start(gh, github):
    gh.answer(
        {
            "created_at": "2026-03-04T05:06:07Z",
            "run_started_at": "2026-03-04T09:00:00Z",
        }
    )

    assert github.run_created_at(7) == "2026-03-04T05:06:07Z"
    assert gh.commands == [["gh", "api", f"{REPO}/actions/runs/7"]]


def test_a_merged_pull_request_is_read_with_its_merge(gh, github):
    gh.answer(
        {
            "mergedAt": "2026-03-04T05:06:07Z",
            "mergeCommit": {"oid": COMMIT},
            "baseRefName": "main",
            "changedFiles": 3,
        }
    )

    merged = github.pull_request("18")

    assert merged.number == "18"
    assert merged.base == "main"
    assert merged.merged_at == datetime(2026, 3, 4, 5, 6, 7, tzinfo=UTC)
    assert merged.changed_files == 3
    assert merged.merge_commit == COMMIT
    assert gh.commands == [
        [
            *("gh", "pr", "view", "18", "--json"),
            "mergedAt,mergeCommit,baseRefName,changedFiles",
            *("--repo", "o/r"),
        ]
    ]


def test_an_open_pull_request_has_no_merge(gh, github):
    gh.answer(
        {
            "mergedAt": None,
            "mergeCommit": None,
            "baseRefName": "main",
            "changedFiles": 3,
        }
    )

    still_open = github.pull_request("18")

    assert (still_open.merged_at, still_open.merge_commit) == (None, None)


def test_every_page_of_the_changed_files_is_read(gh, github):
    gh.answer([[{"filename": "a"}, {"filename": "b"}], [{"filename": "c"}]])

    assert github.changed_files("18") == [
        {"filename": "a"},
        {"filename": "b"},
        {"filename": "c"},
    ]
    assert gh.commands == [
        [
            *("gh", "api", "--paginate", "--slurp"),
            f"{REPO}/pulls/18/files?per_page=100",
        ]
    ]


@pytest.mark.parametrize(("behind_by", "held"), [(0, True), (1, False)])
def test_a_branch_holds_a_commit_it_is_not_behind(gh, github, behind_by, held):
    gh.answer({"behind_by": behind_by, "ahead_by": 4})

    assert github.holds(HEAD, COMMIT) is held
    assert gh.commands == [
        ["gh", "api", f"{REPO}/compare/{COMMIT}...{HEAD}?per_page=1"]
    ]


READS = pytest.mark.parametrize(
    "read",
    [
        lambda github: github.view("17"),
        lambda github: github.run_created_at(7),
        lambda github: github.pull_request("18"),
        lambda github: github.changed_files("18"),
        lambda github: github.holds(HEAD, COMMIT),
    ],
    ids=["view", "run", "pull-request", "files", "holds"],
)


@READS
@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ((1, "", "HTTP 502\n"), "HTTP 502"),
        ((1, "", ""), "gave no reason"),
        ((0, "<html>", ""), "no JSON"),
        (subprocess.TimeoutExpired("gh", 60), "timed out after 60 seconds"),
    ],
    ids=["failed", "failed-silently", "no-json", "too-slow"],
)
def test_a_read_without_an_answer_is_a_fault_of_the_host(
    watch_pr, gh, github, read, answer, reason
):
    gh.answers[None] = answer

    with pytest.raises(watch_pr.HostError, match=reason):
        read(github)

    assert gh.limits == [60]


def test_required_checks_that_take_too_long_stay_unknown(gh, github):
    gh.answers[None] = subprocess.TimeoutExpired("gh", 60)

    assert github.required_checks("main") is None


def view_with(conclusion):
    return {
        "state": "OPEN",
        "mergeStateStatus": "CLEAN",
        "reviewDecision": "",
        "headRefOid": HEAD,
        "baseRefName": "main",
        "statusCheckRollup": [
            {
                "__typename": "CheckRun",
                "name": "build",
                "status": "COMPLETED",
                "conclusion": conclusion,
                "detailsUrl": "https://github.com/o/r/actions/runs/7/job/9",
            }
        ],
    }


@pytest.mark.parametrize(
    ("conclusion", "slow", "limit", "options"),
    [
        ("FAILURE", ("run", "view"), 300.0, ["--transient-log", "reset"]),
        ("CANCELLED", ("run", "rerun"), 60.0, []),
        ("SUCCESS", ("run", "list"), 60.0, ["--merge", "--hold-while-busy"]),
    ],
    ids=["failed-log", "rerun", "base-busy"],
)
def test_a_command_that_takes_too_long_once_is_tried_again_at_the_next_poll(
    watch, watch_pr, gh, github, monkeypatch, conclusion, slow, limit, options
):
    gh.answer(view_with(conclusion), ("pr", "view"))
    gh.answer([], ("api", f"{REPO}/rules/branches/main"))
    gh.answer(
        {"contexts": ["build"]},
        (
            "api",
            f"{REPO}/branches/main/protection/required_status_checks",
        ),
    )

    def run(command, timeout, **keywords):
        if tuple(command[1:3]) == slow:
            assert timeout == limit
            gh.answer(
                {**view_with("SUCCESS"), "state": "MERGED"}, ("pr", "view")
            )
            raise subprocess.TimeoutExpired("gh", timeout)
        return gh.run(command, timeout, **keywords)

    monkeypatch.setattr(watch_pr.subprocess, "run", run)

    status, lines = watch(github, *options)

    assert status == watch_pr.MERGED
    assert lines == [
        f"GitHub unreachable: Command 'gh' timed out after {limit} seconds",
        "merged",
    ]


@pytest.mark.parametrize(
    "entry",
    [
        {"__typename": "StatusContext", "context": "ci", "state": "SUCCESS"},
        {"name": "build", "status": "COMPLETED", "conclusion": "SUCCESS"},
    ],
    ids=["status", "check-run"],
)
def test_a_check_keeps_the_time_at_which_it_was_recorded(watch_pr, entry):
    at = "2026-03-04T05:06:07Z"

    check = watch_pr.Check.from_rollup(entry | {"startedAt": at})

    assert check.recorded_at == at
    assert watch_pr.Check.from_rollup(entry).recorded_at is None
