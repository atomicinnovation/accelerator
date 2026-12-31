import fcntl
import json
import os
import subprocess
from contextlib import contextmanager

import pytest

HEAD = "abc123"


def check(name, conclusion="SUCCESS", status="COMPLETED", run=100):
    return {
        "__typename": "CheckRun",
        "name": name,
        "status": status,
        "conclusion": conclusion if status == "COMPLETED" else "",
        "detailsUrl": f"https://github.com/o/r/actions/runs/{run}/job/9",
    }


def status_context(context, state):
    return {"__typename": "StatusContext", "context": context, "state": state}


def view(checks=(), state="OPEN", merge_state="CLEAN", review="", head=HEAD):
    return {
        "state": state,
        "mergeStateStatus": merge_state,
        "reviewDecision": review,
        "headRefOid": head,
        "baseRefName": "main",
        "statusCheckRollup": list(checks),
    }


EVERY_REPORTED_CHECK = object()


def names_reported_in(views):
    return {
        entry.get("name") or entry.get("context")
        for each in views
        for entry in each["statusCheckRollup"]
    }


class FakeGitHub:
    def __init__(
        self,
        views,
        busy=(),
        logs=None,
        merge_result=(True, ""),
        required=EVERY_REPORTED_CHECK,
    ):
        self.views = list(views)
        self.required = (
            names_reported_in(views)
            if required is EVERY_REPORTED_CHECK
            else required
        )
        self.outages = 0
        self.busy = list(busy)
        self.logs = logs or {}
        self.merge_result = merge_result
        self.reruns = []
        self.merges = []

    def view(self, pr):
        if self.outages:
            self.outages -= 1
            raise OSError("network down")
        return self.views.pop(0) if len(self.views) > 1 else self.views[0]

    def rerun(self, run_id):
        self.reruns.append(run_id)

    def failed_log(self, run_id):
        return self.logs.get(run_id, "")

    def required_checks(self, base):
        return self.required

    def base_busy(self, base):
        return self.busy.pop(0) if self.busy else False

    def merge(self, pr, method, head, lock):
        self.merges.append((pr, method, head))
        return self.merge_result


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def watch_pr(script):
    return script("watch_pr")


@pytest.fixture
def watch(watch_pr, capsys):
    def run(github, *arguments):
        clock = FakeClock()
        status = watch_pr.main(
            ["17", "--interval", "10", "--timeout", "1000", *arguments],
            github=github,
            clock=clock,
            stamp=lambda: "2026-03-04T05:06:07+00:00",
        )
        return status, capsys.readouterr().out.splitlines()

    return run


def test_a_merged_pull_request_is_reported_as_merged(watch, watch_pr):
    status, lines = watch(FakeGitHub([view(state="MERGED")]))

    assert (status, lines) == (watch_pr.MERGED, ["merged"])


def test_a_closed_pull_request_is_a_failure(watch, watch_pr):
    status, lines = watch(FakeGitHub([view(state="CLOSED")]))

    assert (status, lines) == (watch_pr.CLOSED, ["closed without merging"])


def test_passing_checks_without_merge_authority_end_at_ready(watch, watch_pr):
    github = FakeGitHub(
        [
            view([check("build", status="IN_PROGRESS")], merge_state="BLOCKED"),
            view([check("build")]),
        ]
    )

    status, lines = watch(github)

    assert status == watch_pr.READY
    assert lines == ["checks pending: build", "ready to merge"]
    assert github.merges == []


def test_a_state_seen_again_is_not_printed_again(watch):
    pending = view([check("build", status="QUEUED")], merge_state="BLOCKED")
    github = FakeGitHub([pending, pending, pending, view([check("build")])])

    _, lines = watch(github)

    assert lines == ["checks pending: build", "ready to merge"]


def test_with_merge_authority_the_head_that_passed_is_merged(watch, watch_pr):
    github = FakeGitHub([view([check("build")]), view(state="MERGED")])

    status, lines = watch(github, "--merge", "--method", "squash")

    assert status == watch_pr.MERGED
    assert github.merges == [("17", "squash", HEAD)]
    assert lines == ["merge requested", "merged"]


def test_a_queued_merge_is_requested_once(watch):
    ready = view([check("build")])
    github = FakeGitHub([ready, ready, ready, view(state="MERGED")])

    _, lines = watch(github, "--merge")

    assert len(github.merges) == 1
    assert lines == ["merge requested", "merged"]


def test_a_refused_merge_is_a_failure(watch, watch_pr):
    github = FakeGitHub(
        [view([check("build")])],
        merge_result=(False, "Required status check is expected\nmore"),
    )

    status, lines = watch(github, "--merge")

    assert status == watch_pr.MERGE_REFUSED
    assert lines == ["merge refused: Required status check is expected"]


def test_a_failing_check_ends_the_watch(watch, watch_pr):
    github = FakeGitHub(
        [view([check("lint", "FAILURE"), check("build")], "OPEN", "BLOCKED")]
    )

    status, lines = watch(github)

    assert (status, lines) == (watch_pr.CHECKS_FAILED, ["checks failing: lint"])


def test_a_failing_status_context_ends_the_watch(watch, watch_pr):
    github = FakeGitHub([view([status_context("ci/deploy", "ERROR")])])

    status, lines = watch(github)

    assert (status, lines) == (
        watch_pr.CHECKS_FAILED,
        ["checks failing: ci/deploy"],
    )


def test_a_check_named_as_transient_is_rerun(watch, watch_pr):
    github = FakeGitHub(
        [
            view([check("e2e", "FAILURE", run=555)], merge_state="BLOCKED"),
            view([check("e2e")]),
        ]
    )

    status, lines = watch(github, "--transient", "^e2e$")

    assert status == watch_pr.READY
    assert github.reruns == [555]
    assert lines == ["rerunning e2e (1 of 2)", "ready to merge"]


def test_an_infrastructure_failure_is_rerun(watch):
    github = FakeGitHub(
        [
            view([check("build", "STARTUP_FAILURE", run=7)], "OPEN", "BLOCKED"),
            view([check("build")]),
        ]
    )

    watch(github)

    assert github.reruns == [7]


def test_a_failure_whose_log_matches_a_transient_pattern_is_rerun(watch):
    github = FakeGitHub(
        [
            view([check("test", "FAILURE", run=8)], merge_state="BLOCKED"),
            view([check("test")]),
        ],
        logs={8: "error: connection reset by peer"},
    )

    watch(github, "--transient-log", "connection reset")

    assert github.reruns == [8]


def test_reruns_stop_at_the_limit(watch, watch_pr):
    failing = view([check("e2e", "FAILURE", run=5)], merge_state="BLOCKED")
    github = FakeGitHub([failing])

    status, lines = watch(github, "--transient", "e2e", "--max-reruns", "1")

    assert status == watch_pr.CHECKS_FAILED
    assert github.reruns == [5]
    assert lines == ["rerunning e2e (1 of 1)", "checks failing: e2e"]


def test_a_branch_behind_its_base_needs_an_update(watch, watch_pr):
    github = FakeGitHub([view([check("build")], merge_state="BEHIND")])

    status, lines = watch(github)

    assert (status, lines) == (watch_pr.NEEDS_UPDATE, ["behind its base"])


def test_a_branch_in_conflict_needs_an_update(watch, watch_pr):
    github = FakeGitHub([view([check("build")], merge_state="DIRTY")])

    status, lines = watch(github)

    assert (status, lines) == (
        watch_pr.NEEDS_UPDATE,
        ["conflicts with its base"],
    )


def test_requested_changes_end_the_watch(watch, watch_pr):
    github = FakeGitHub(
        [view([check("build")], "OPEN", "BLOCKED", "CHANGES_REQUESTED")]
    )

    status, lines = watch(github)

    assert (status, lines) == (
        watch_pr.CHANGES_REQUESTED,
        ["changes requested"],
    )


def test_a_required_review_is_waited_for(watch):
    github = FakeGitHub(
        [
            view([check("build")], "OPEN", "BLOCKED", "REVIEW_REQUIRED"),
            view([check("build")], review="APPROVED"),
        ]
    )

    _, lines = watch(github)

    assert lines == ["waiting for a required review", "ready to merge"]


def test_a_busy_base_branch_holds_the_merge(watch):
    ready = view([check("build")])
    github = FakeGitHub(
        [ready, ready, view(state="MERGED")], busy=[True, False]
    )

    _, lines = watch(github, "--merge", "--hold-while-busy")

    assert lines == [
        "holding: main has runs in progress",
        "merge requested",
        "merged",
    ]


def test_the_watch_gives_up_at_its_timeout(watch, watch_pr):
    github = FakeGitHub(
        [view([check("build", status="IN_PROGRESS")], "OPEN", "BLOCKED")]
    )

    status, lines = watch(github)

    assert status == watch_pr.TIMED_OUT
    assert lines[-1] == "timed out with checks pending: build"


def test_state_changes_are_appended_to_the_events_log(watch, tmp_path):
    events = tmp_path / "events.log"

    watch(
        FakeGitHub([view(state="MERGED")]),
        "--events",
        str(events),
        "--subject",
        "0042",
    )

    assert events.read_text() == (
        "2026-03-04T05:06:07+00:00\t0042\tPR #17 merged\n"
    )


def test_a_reported_line_stays_one_events_log_line(watch, tmp_path):
    events = tmp_path / "events.log"

    watch(
        FakeGitHub(
            [view([check("build\tx\nforged", "FAILURE")])],
            required=None,
        ),
        "--events",
        str(events),
    )

    assert "forged" in events.read_text()
    assert all(
        line.count("\t") == 2 for line in events.read_text().splitlines()
    )


def test_an_unreachable_host_is_retried(watch, watch_pr):
    github = FakeGitHub([view(state="MERGED")])
    github.outages = 1

    status, lines = watch(github)

    assert status == watch_pr.MERGED
    assert lines == ["GitHub unreachable: network down", "merged"]


def test_a_failing_check_outside_branch_protection_does_not_block(
    watch, watch_pr
):
    github = FakeGitHub(
        [
            view(
                [check("build"), check("docs", "FAILURE")],
                merge_state="UNSTABLE",
            )
        ],
        required={"build"},
    )

    status, lines = watch(github)

    assert status == watch_pr.READY
    assert lines == ["optional checks failing: docs", "ready to merge"]


def test_a_pending_check_outside_branch_protection_does_not_block(
    watch, watch_pr
):
    github = FakeGitHub(
        [view([check("build"), check("docs", status="IN_PROGRESS")])],
        required={"build"},
    )

    status, lines = watch(github)

    assert (status, lines) == (watch_pr.READY, ["ready to merge"])


def test_a_required_check_not_yet_reported_is_waited_for(watch):
    github = FakeGitHub(
        [view([check("build")]), view([check("build"), check("lint")])],
        required={"build", "lint"},
    )

    _, lines = watch(github)

    assert lines == [
        "waiting for required checks to report: lint",
        "ready to merge",
    ]


def test_unknown_required_checks_fail_closed(watch, watch_pr):
    github = FakeGitHub(
        [
            view(
                [check("build"), check("docs", "FAILURE")],
                merge_state="UNSTABLE",
            )
        ],
        required=None,
    )

    status, lines = watch(github)

    assert status == watch_pr.CHECKS_FAILED
    assert lines == [
        "required checks unknown: treating every check as required",
        "checks failing: docs",
    ]


def test_a_base_that_requires_no_checks_merges_past_a_failing_check(
    watch, watch_pr
):
    github = FakeGitHub(
        [
            view(
                [check("build"), check("docs", "FAILURE")],
                merge_state="UNSTABLE",
            ),
            view(state="MERGED"),
        ],
        required=set(),
    )

    status, lines = watch(github, "--merge")

    assert status == watch_pr.MERGED
    assert github.merges == [("17", "merge", HEAD)]
    assert lines == [
        "no checks required on main: not waiting for any check",
        "optional checks failing: docs",
        "merge requested",
        "merged",
    ]


def test_a_base_that_requires_no_checks_does_not_wait_for_pending_checks(
    watch, watch_pr
):
    github = FakeGitHub(
        [view([check("build", status="IN_PROGRESS")], merge_state="UNSTABLE")],
        required=set(),
    )

    status, lines = watch(github)

    assert status == watch_pr.READY
    assert lines == [
        "no checks required on main: not waiting for any check",
        "ready to merge",
    ]


def test_an_optional_failure_is_reported_once(watch, watch_pr):
    failing = view(
        [check("build", status="IN_PROGRESS"), check("docs", "FAILURE")],
        merge_state="UNSTABLE",
    )
    github = FakeGitHub(
        [failing, failing, view([check("build"), check("docs", "FAILURE")])],
        required={"build"},
    )

    _, lines = watch(github)

    assert lines == [
        "optional checks failing: docs",
        "checks pending: build",
        "ready to merge",
    ]


def test_an_unexpected_error_ends_the_watch_with_its_own_status(
    watch, watch_pr
):
    class BrokenGitHub(FakeGitHub):
        def view(self, pr):
            raise ValueError("unexpected answer")

    status, lines = watch(BrokenGitHub([view([check("build")])]))

    assert status == watch_pr.WATCH_ERROR
    assert lines == ["watch error: unexpected answer"]


def test_required_checks_join_branch_protection_and_rulesets(watch_pr):
    protection = (
        True,
        '{"contexts": ["build"], "checks": [{"context": "lint"}]}',
    )
    rules = (
        True,
        '[{"type": "required_status_checks", "parameters": '
        '{"required_status_checks": [{"context": "e2e"}]}},'
        ' {"type": "deletion"}]',
    )

    assert watch_pr.required_checks_from(protection, rules) == {
        "build",
        "lint",
        "e2e",
    }


def test_an_unprotected_branch_requires_only_its_rulesets(watch_pr):
    protection = (False, "gh: Branch not protected (HTTP 404)")

    assert watch_pr.required_checks_from(protection, (True, "[]")) == set()


def test_unreadable_branch_protection_leaves_required_checks_unknown(
    watch_pr,
):
    protection = (False, "gh: Resource not accessible (HTTP 403)")

    assert watch_pr.required_checks_from(protection, (True, "[]")) is None


def test_unreadable_rulesets_leave_required_checks_unknown(watch_pr):
    protection = (True, '{"contexts": ["build"]}')

    assert (
        watch_pr.required_checks_from(protection, (False, "HTTP 500")) is None
    )


@pytest.mark.parametrize("pr", ["--repo=evil/x", "17; rm -rf /", "abc"])
def test_a_pull_request_that_is_not_a_number_is_refused(watch_pr, pr):
    with pytest.raises(SystemExit):
        watch_pr.parse_arguments([pr])


@pytest.mark.parametrize("repo", ["--jq=.", "owner", "a/b/c", "o/r;x"])
def test_a_repository_that_is_not_owner_and_name_is_refused(watch_pr, repo):
    with pytest.raises(SystemExit):
        watch_pr.parse_arguments(["17", "--repo", repo])


def test_an_owner_and_name_repository_is_accepted(watch_pr):
    assert watch_pr.parse_arguments(["17", "--repo", "o-1/r.x_2"]).repo == (
        "o-1/r.x_2"
    )


SETTINGS = {"involvement": {"run": 2}, "merge_authority": True}


@pytest.fixture
def record(tmp_path):
    def write(settings=None, **fields):
        item = {"status": "running", "next": "L7", "pr": 17, **fields}
        state = {"settings": SETTINGS | (settings or {}), "items": {"a": item}}
        (tmp_path / "state.json").write_text(json.dumps(state))
        return tmp_path

    return write


def watch_of_an_item(run_dir):
    return ("--merge", "--run", str(run_dir), "--subject", "a")


def test_a_merge_its_record_allows_goes_ahead(watch, watch_pr, record):
    github = FakeGitHub([view([check("build")]), view(state="MERGED")])

    status, _ = watch(github, *watch_of_an_item(record()))

    assert status == watch_pr.MERGED
    assert len(github.merges) == 1


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"open_decision": "Defer it?"}, "a decision about the item is open"),
        ({"on_hold": "deferral"}, "the item is on hold (deferral)"),
        ({"level": 3}, "the user has not approved it"),
        ({"settings": {"pr_review": True}}, "the user has not approved it"),
        ({"next": "repair"}, "the item's next step is repair"),
        ({"status": "ready"}, "the item is ready"),
        (
            {"settings": {"merge_authority": False}},
            "the run has no merge authority",
        ),
    ],
    ids=[
        "decision",
        "hold",
        "level",
        "review",
        "repair",
        "stopped",
        "authority",
    ],
)
def test_a_change_of_the_record_ends_a_running_watch_at_its_next_poll(
    watch, watch_pr, record, change, reason
):
    class UserWhoDecidesDuringTheWatch(FakeGitHub):
        def view(self, pr):
            pull_request = super().view(pr)
            if len(self.views) == 1:
                record(**change)
            return pull_request

    pending = view([check("build", status="QUEUED")], merge_state="BLOCKED")
    github = UserWhoDecidesDuringTheWatch(
        [pending, pending, view([check("build", "FAILURE")])]
    )

    status, lines = watch(github, *watch_of_an_item(record()))

    assert status == watch_pr.WITHHELD
    assert lines == ["checks pending: build", f"merge withheld: {reason}"]
    assert github.merges == []


def test_a_decision_made_while_the_base_is_busy_withholds_the_merge(
    watch, watch_pr, record
):
    class UserWhoDecidesLast(FakeGitHub):
        def base_busy(self, base):
            record(open_decision="Defer it?")
            return False

    github = UserWhoDecidesLast([view([check("build")])])

    status, _ = watch(github, *watch_of_an_item(record()), "--hold-while-busy")

    assert status == watch_pr.WITHHELD
    assert github.merges == []


def test_a_merge_that_already_happened_is_reported_whatever_the_record_says(
    watch, watch_pr, record
):
    run_dir = record(on_hold="deferral")

    status, _ = watch(
        FakeGitHub([view(state="MERGED")]), *watch_of_an_item(run_dir)
    )

    assert status == watch_pr.MERGED


def test_a_watch_that_does_not_merge_needs_no_merge_authority(
    watch, watch_pr, record
):
    run_dir = record(settings={"merge_authority": False})

    status, lines = watch(
        FakeGitHub([view([check("build")])]),
        "--run",
        str(run_dir),
        "--subject",
        "a",
    )

    assert (status, lines) == (watch_pr.READY, ["ready to merge"])


def test_a_record_that_cannot_be_read_never_merges(watch, watch_pr, tmp_path):
    github = FakeGitHub([view([check("build")])])

    status, _ = watch(github, *watch_of_an_item(tmp_path))

    assert status == watch_pr.WATCH_ERROR
    assert github.merges == []


def test_a_merge_already_requested_is_watched_to_its_end(
    watch, watch_pr, record
):
    class UserWhoDecidesTooLate(FakeGitHub):
        def merge(self, pr, method, head, lock):
            record(open_decision="Defer it?")
            return super().merge(pr, method, head, lock)

    ready = view([check("build")])
    github = UserWhoDecidesTooLate([ready, ready, view(state="MERGED")])

    status, _ = watch(github, *watch_of_an_item(record()))

    assert status == watch_pr.MERGED


APPROVED = "a" * 40
OUTSIDE = "b" * 40
ANOTHER_HEAD = f"head {OUTSIDE} is not the approved commit {APPROVED}"
MERGE_OR_NOT = pytest.mark.parametrize(
    "merging", [True, False], ids=["merging", "not-merging"]
)


def approval(commit):
    return {"commit": commit, "seen": commit, "at": "2026-03-04T05:06:07+00:00"}


APPROVAL = approval(APPROVED)


def watch_of_an_approved_item(run_dir, merging=True):
    options = watch_of_an_item(run_dir)
    return options if merging else options[1:]


def ready_at(head):
    return view([check("build")], head=head)


def waiting_at(head):
    return view(
        [check("build", status="QUEUED")], merge_state="BLOCKED", head=head
    )


@pytest.fixture
def approved_record(record):
    def write(approved=APPROVAL, **fields):
        return record(level=3, approved=approved, **fields)

    return write


def test_the_approved_commit_is_the_one_merged(
    watch, watch_pr, approved_record
):
    github = FakeGitHub([ready_at(APPROVED), view(state="MERGED")])

    status, _ = watch(github, *watch_of_an_approved_item(approved_record()))

    assert status == watch_pr.MERGED
    assert github.merges == [("17", "merge", APPROVED)]


@MERGE_OR_NOT
def test_no_other_head_is_merged_or_called_ready(
    watch, watch_pr, approved_record, merging
):
    github = FakeGitHub([ready_at(OUTSIDE)])

    status, lines = watch(
        github, *watch_of_an_approved_item(approved_record(), merging)
    )

    assert (status, lines) == (
        watch_pr.NOT_THE_APPROVED_COMMIT,
        [ANOTHER_HEAD],
    )
    assert github.merges == []


@pytest.mark.parametrize(
    "pushed",
    [
        waiting_at(OUTSIDE),
        ready_at(OUTSIDE),
        view([check("build", "FAILURE")], "OPEN", "BLOCKED", head=OUTSIDE),
        view([check("build")], merge_state="BEHIND", head=OUTSIDE),
        view([check("build")], merge_state="DIRTY", head=OUTSIDE),
    ],
    ids=["waiting", "passed", "failed", "behind", "conflict"],
)
def test_a_push_during_the_watch_ends_it_at_the_next_poll(
    watch, watch_pr, approved_record, pushed
):
    github = FakeGitHub([waiting_at(APPROVED), pushed])

    status, lines = watch(github, *watch_of_an_approved_item(approved_record()))

    assert status == watch_pr.NOT_THE_APPROVED_COMMIT
    assert lines == ["checks pending: build", ANOTHER_HEAD]
    assert github.merges == []


OTHER_APPROVALS = pytest.mark.parametrize(
    ("approved", "status", "line"),
    [
        (
            approval(OUTSIDE),
            "NOT_THE_APPROVED_COMMIT",
            f"head {APPROVED} is not the approved commit {OUTSIDE}",
        ),
        (True, "WITHHELD", "merge withheld: the user has not approved it"),
        (None, "WITHHELD", "merge withheld: the user has not approved it"),
    ],
    ids=["another-commit", "true", "none"],
)


@OTHER_APPROVALS
def test_a_changed_approval_ends_a_waiting_watch_at_its_next_poll(
    watch, watch_pr, approved_record, approved, status, line
):
    class UserWhoDecidesDuringTheWatch(FakeGitHub):
        def view(self, pr):
            pull_request = super().view(pr)
            if len(self.views) == 1:
                approved_record(approved)
            return pull_request

    github = UserWhoDecidesDuringTheWatch([waiting_at(APPROVED)] * 3)

    ended, lines = watch(github, *watch_of_an_approved_item(approved_record()))

    assert ended == getattr(watch_pr, status)
    assert lines == ["checks pending: build", line]


def test_a_withheld_merge_is_named_before_another_head(
    watch, watch_pr, approved_record
):
    run_dir = approved_record(open_decision="Defer it?")

    status, lines = watch(
        FakeGitHub([ready_at(OUTSIDE)]), *watch_of_an_approved_item(run_dir)
    )

    assert status == watch_pr.WITHHELD
    assert lines == ["merge withheld: a decision about the item is open"]


def test_an_item_that_needs_no_approval_is_merged_whatever_its_head(
    watch, watch_pr, record
):
    run_dir = record(level=2, approved=APPROVAL)
    github = FakeGitHub(
        [waiting_at(APPROVED), ready_at(OUTSIDE), view(state="MERGED")]
    )

    status, _ = watch(github, *watch_of_an_item(run_dir))

    assert status == watch_pr.MERGED
    assert github.merges == [("17", "merge", OUTSIDE)]


@MERGE_OR_NOT
@OTHER_APPROVALS
def test_the_approval_is_read_again_as_the_last_act_of_the_watch(
    watch, watch_pr, approved_record, merging, approved, status, line
):
    class UserWhoDecidesAfterTheLastPoll(FakeGitHub):
        def required_checks(self, base):
            approved_record(approved)
            return super().required_checks(base)

    github = UserWhoDecidesAfterTheLastPoll([ready_at(APPROVED)])

    ended, lines = watch(
        github, *watch_of_an_approved_item(approved_record(), merging)
    )

    assert (ended, lines) == (getattr(watch_pr, status), [line])
    assert github.merges == []


HEAD_WAS_MODIFIED = (False, "Head branch was modified. Review and try again")


def test_a_refused_merge_is_explained_by_a_head_that_moved(
    watch, watch_pr, approved_record
):
    github = FakeGitHub(
        [ready_at(APPROVED), ready_at(OUTSIDE)], merge_result=HEAD_WAS_MODIFIED
    )

    status, lines = watch(github, *watch_of_an_approved_item(approved_record()))

    assert (status, lines) == (
        watch_pr.NOT_THE_APPROVED_COMMIT,
        [ANOTHER_HEAD],
    )
    assert github.merges == [("17", "merge", APPROVED)]


@pytest.mark.parametrize(
    "fault",
    [None, OSError("network down"), ValueError("no JSON"), KeyError("head")],
    ids=["not-moved", "unreachable", "no-json", "no-head"],
)
def test_a_refusal_that_no_other_head_explains_stays_a_refusal(
    watch, watch_pr, approved_record, fault
):
    class GitHubThatFailsAfterTheMerge(FakeGitHub):
        def view(self, pr):
            if self.merges and fault:
                raise fault
            return super().view(pr)

    github = GitHubThatFailsAfterTheMerge(
        [ready_at(APPROVED)], merge_result=HEAD_WAS_MODIFIED
    )

    status, lines = watch(github, *watch_of_an_approved_item(approved_record()))

    assert status == watch_pr.MERGE_REFUSED
    assert lines == [f"merge refused: {HEAD_WAS_MODIFIED[1]}"]


def test_a_refusal_never_blames_the_head_when_no_approval_is_needed(
    watch, watch_pr, record
):
    run_dir = record(level=2, approved=APPROVAL)
    github = FakeGitHub(
        [ready_at(APPROVED), ready_at(OUTSIDE)], merge_result=HEAD_WAS_MODIFIED
    )

    status, _ = watch(github, *watch_of_an_item(run_dir))

    assert status == watch_pr.MERGE_REFUSED


def test_github_is_told_to_merge_no_other_commit(watch_pr, monkeypatch):
    commands = []
    limits = []

    def run(command, timeout, **_):
        commands.append(command)
        limits.append(timeout)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(watch_pr.subprocess, "run", run)

    watch_pr.GitHub("o/r").merge("17", "squash", APPROVED, None)

    assert limits == [60]
    assert commands == [
        [
            "gh",
            "pr",
            "merge",
            "17",
            "--squash",
            "--match-head-commit",
            APPROVED,
            "--repo",
            "o/r",
        ]
    ]


@contextmanager
def held(run_dir):
    holder = os.open(run_dir, os.O_RDONLY)
    fcntl.flock(holder, fcntl.LOCK_EX)
    try:
        yield
    finally:
        os.close(holder)


def is_held(run_dir):
    other = os.open(run_dir, os.O_RDONLY)
    try:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(other)
    return False


def test_nobody_can_change_the_record_while_the_watch_merges(
    watch, watch_pr, approved_record
):
    run_dir = approved_record()
    seen = []

    class GitHubThatLooksAtTheRecord(FakeGitHub):
        def merge(self, pr, method, head, lock):
            seen.append(is_held(run_dir))
            return super().merge(pr, method, head, lock)

    github = GitHubThatLooksAtTheRecord(
        [ready_at(APPROVED), view(state="MERGED")]
    )

    status, _ = watch(github, *watch_of_an_approved_item(run_dir))

    assert status == watch_pr.MERGED
    assert seen == [True]
    assert not is_held(run_dir)


def test_a_watch_never_merges_while_somebody_else_holds_the_record(
    watch, watch_pr, approved_record, monkeypatch
):
    monkeypatch.setattr(watch_pr, "PATIENCE_WITH_THE_RECORD", 0.01)
    run_dir = approved_record()
    github = FakeGitHub([ready_at(APPROVED)])

    with held(run_dir):
        status, lines = watch(github, *watch_of_an_approved_item(run_dir))

    assert status == watch_pr.TIMED_OUT
    assert lines[0] == "waiting: another process is changing the run's record"
    assert github.merges == []


def test_a_merge_of_another_commit_by_somebody_else_is_named(
    watch, watch_pr, approved_record
):
    merged_elsewhere = view(state="MERGED", head=OUTSIDE)

    status, lines = watch(
        FakeGitHub([merged_elsewhere]),
        *watch_of_an_approved_item(approved_record()),
    )

    assert (status, lines) == (
        watch_pr.MERGED,
        [
            f"somebody merged {OUTSIDE}, not the approved commit {APPROVED}",
            "merged",
        ],
    )


class GitHubThatNeverAnswersTheMerge(FakeGitHub):
    def merge(self, pr, method, head, lock):
        super().merge(pr, method, head, lock)
        raise subprocess.TimeoutExpired("gh", 60)


def test_a_merge_without_an_answer_is_looked_up_before_anything_is_said(
    watch, watch_pr, approved_record
):
    github = GitHubThatNeverAnswersTheMerge(
        [ready_at(APPROVED), view(state="MERGED", head=APPROVED)]
    )

    status, lines = watch(github, *watch_of_an_approved_item(approved_record()))

    assert (status, lines) == (watch_pr.MERGED, ["merged"])


@pytest.mark.parametrize("readable", [True, False])
def test_a_merge_without_an_answer_leaves_the_watch_running(
    watch, watch_pr, approved_record, readable
):
    class GitHub(GitHubThatNeverAnswersTheMerge):
        def merge(self, pr, method, head, lock):
            self.outages = 0 if readable else 1
            super().merge(pr, method, head, lock)

    github = GitHub(
        [
            ready_at(APPROVED),
            *([ready_at(APPROVED)] if readable else []),
            view(state="MERGED", head=APPROVED),
        ]
    )

    status, lines = watch(github, *watch_of_an_approved_item(approved_record()))

    state = "is still open" if readable else "cannot be read"
    assert (status, lines) == (
        watch_pr.MERGED,
        [
            "GitHub did not answer the merge in time, and the pull request "
            f"{state}: it may still merge",
            "merged",
        ],
    )


@MERGE_OR_NOT
@pytest.mark.parametrize("held_back", [True, False])
def test_nothing_is_reported_while_the_record_is_held(
    watch_pr, approved_record, merging, held_back, capsys
):
    run_dir = approved_record()

    class UserWhoDecidesLast(FakeGitHub):
        def required_checks(self, base):
            if held_back:
                approved_record(None)
            return super().required_checks(base)

    seen = []

    def stamp():
        seen.append(is_held(run_dir))
        return "now"

    watch_pr.main(
        [
            "17",
            *watch_of_an_approved_item(run_dir, merging),
            "--events",
            str(run_dir / "events.log"),
            "--interval",
            "0",
        ],
        github=UserWhoDecidesLast([ready_at(APPROVED), view(state="MERGED")]),
        stamp=stamp,
    )

    assert seen
    assert not any(seen)
