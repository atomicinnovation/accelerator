import json
from dataclasses import replace
from pathlib import Path

import pytest
from watch_support import (
    CREATED,
    FakeGitHub,
    check,
    status_context,
    view,
    watch_of_an_item,
)

RECORDED = json.loads(
    (Path(__file__).parent / "recorded_merges.json").read_text()
)
TOO_EARLY = "2026-03-04T05:05:06Z"
JUST_BEFORE = "2026-03-04T05:05:30Z"
AFTER = "2026-03-04T06:00:00Z"
LATER = "2026-03-04T07:00:00Z"
MERGED = view(state="MERGED")
READY = view([check("build")])
SHARED = ["shared"]
STALE_LINE = "stale: #18 changed shared"
OTHER = {"b": {"status": "landed", "pr": 18}}
MERGE_OR_NOT = pytest.mark.parametrize(
    "merging", [True, False], ids=["merging", "not-merging"]
)


def github_with(
    ready=READY, paths=SHARED, merged_at=AFTER, fake=FakeGitHub, **other
):
    github = fake([ready, ready, MERGED])
    github.add("17", ["own", *SHARED])
    github.add("18", ["theirs", *paths], merged_at, **other)
    return github


def options_of(run_dir, merging=True):
    options = watch_of_an_item(run_dir)
    return options if merging else options[1:]


@MERGE_OR_NOT
def test_a_related_merge_since_the_run_ends_the_watch_as_stale(
    watch, watch_pr, record, merging
):
    github = github_with()

    status, lines = watch(github, *options_of(record(others=OTHER), merging))

    assert watch_pr.STALE_RESULT == 10
    assert (status, lines) == (watch_pr.STALE_RESULT, [STALE_LINE])
    assert github.merges == []


def test_the_clash_that_once_reached_the_merge_is_found(
    watch_pr, record, capsys
):
    own, other = RECORDED["371"], RECORDED["374"]
    github = FakeGitHub([READY])
    github.runs[100] = own["run_created_at"]
    github.add("371", own["paths"])
    github.add("374", other["paths"], other["merged_at"])
    run_dir = record(pr=371, others={"b": {"status": "landed", "pr": 374}})

    status = watch_pr.main(
        [
            *("371", *watch_of_an_item(run_dir)),
            *("--ignore-prefix", "meta/"),
            *("--ignore-prefix", ".accelerator/state/"),
        ],
        github=github,
    )

    assert (len(own["paths"]), len(other["paths"])) == (21, 17)
    assert status == watch_pr.STALE_RESULT
    assert capsys.readouterr().out == (
        "stale: #374 changed tests/unit/tasks/task_source_scan.py, "
        "tests/unit/tasks/test_task_source_scan.py\n"
    )


@pytest.mark.parametrize(
    ("other", "options", "others"),
    [
        ({"merged_at": TOO_EARLY}, (), OTHER),
        ({"paths": ["another"]}, (), OTHER),
        ({}, ("--ignore-prefix", "sh"), OTHER),
        ({}, (), {}),
        ({}, (), {"b": {"status": "ready"}}),
        ({"base": "release"}, (), OTHER),
        ({"merged_at": None}, (), OTHER),
    ],
    ids=[
        "merged-before-the-run",
        "no-shared-path",
        "ignored-prefix",
        "no-item-of-the-run",
        "item-without-a-pull-request",
        "another-base",
        "still-open",
    ],
)
def test_any_other_pull_request_lets_the_merge_go_ahead(
    watch, watch_pr, record, other, options, others
):
    github = github_with(**other)

    status, lines = watch(
        github, *watch_of_an_item(record(others=others)), *options
    )

    assert (status, lines) == (watch_pr.MERGED, ["merge requested", "merged"])


@pytest.mark.parametrize("held", [True, False])
def test_a_merge_that_the_branch_already_holds_does_not_count(
    watch, watch_pr, record, held
):
    github = github_with(merged_at=JUST_BEFORE)
    if held:
        github.held = {"merge-of-18"}

    status, _ = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert status == (watch_pr.MERGED if held else watch_pr.STALE_RESULT)


def test_the_earliest_run_behind_a_required_check_counts(
    watch, watch_pr, record
):
    ready = view([check("build", run=200), check("lint", run=100)])
    github = github_with(ready)
    github.runs = {100: CREATED, 200: LATER}

    status, lines = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert (status, lines) == (watch_pr.STALE_RESULT, [STALE_LINE])


def test_a_job_that_ran_again_still_tests_the_first_base(
    watch, watch_pr, record
):
    github = github_with(view([check("build", started=LATER)]))

    status, _ = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert status == watch_pr.STALE_RESULT


@pytest.mark.parametrize(
    ("recorded_at", "expected"), [(CREATED, "STALE_RESULT"), (LATER, "MERGED")]
)
def test_an_external_status_counts_from_when_it_was_recorded(
    watch, watch_pr, record, recorded_at, expected
):
    github = github_with(view([status_context("ci", "SUCCESS", recorded_at)]))

    status, _ = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert status == getattr(watch_pr, expected)


@pytest.mark.parametrize("recorded_at", [None, "0001-01-01T00:00:00Z"])
def test_a_check_without_a_time_leaves_the_staleness_unchecked(
    watch, watch_pr, record, recorded_at
):
    untimed = view([status_context("ci", "SUCCESS", recorded_at)])
    github = FakeGitHub([untimed])

    status, lines = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert status == watch_pr.TIMED_OUT
    assert lines[0] == "staleness not checked: GitHub gave a check no time"
    assert github.merges == []


def test_every_related_merge_is_named_with_its_own_paths(
    watch, watch_pr, record
):
    github = github_with()
    github.add("19", ["own", "elsewhere"], LATER)
    others = OTHER | {"c": {"status": "landed", "pr": 19}}

    status, lines = watch(github, *watch_of_an_item(record(others=others)))

    assert status == watch_pr.STALE_RESULT
    assert lines == ["stale: #18 changed shared; #19 changed own"]


def test_a_list_that_github_cut_short_makes_the_merge_related(
    watch, watch_pr, record
):
    github = github_with(paths=[], count=3001)

    status, lines = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert (status, lines) == (
        watch_pr.STALE_RESULT,
        ["stale: #18 (file list incomplete)"],
    )


def test_an_item_recorded_during_the_watch_counts_before_it_has_landed(
    watch, watch_pr, record
):
    class RunThatGrows(FakeGitHub):
        def base_busy(self, base):
            record(others={"b": {"status": "running", "pr": 18}})
            return False

    github = github_with(fake=RunThatGrows)

    status, lines = watch(
        github, *watch_of_an_item(record()), "--hold-while-busy"
    )

    assert (status, lines) == (watch_pr.STALE_RESULT, [STALE_LINE])


class GitHubAskedAboutNobody(FakeGitHub):
    def pull_request(self, number):
        raise AssertionError(number)


def test_a_base_that_requires_no_check_merges_without_a_staleness_check(
    watch, watch_pr, record
):
    github = github_with(fake=GitHubAskedAboutNobody)
    github.views = [READY, MERGED]
    github.required = set()

    status, _ = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert status == watch_pr.MERGED


def test_a_watch_outside_a_run_makes_no_staleness_check(watch, watch_pr):
    github = GitHubAskedAboutNobody([READY, MERGED])

    status, _ = watch(github, "--merge")

    assert status == watch_pr.MERGED


def test_a_pull_request_moved_to_a_base_without_checks_is_not_stale(
    watch, watch_pr, record
):
    class TwoBases(GitHubAskedAboutNobody):
        def required_checks(self, base):
            return {"build"} if base == "main" else set()

    github = TwoBases([READY, READY | {"baseRefName": "release"}, MERGED])

    status, _ = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert status == watch_pr.MERGED


READS = pytest.mark.parametrize(
    "read", ["run_created_at", "pull_request", "changed_files", "holds", "view"]
)


def failing(github, watch_pr, read, times):
    answer = getattr(github, read)
    calls = []

    def fail(*arguments):
        calls.append(arguments)
        first = 2 if read == "view" else 1
        if first <= len(calls) < first + times:
            raise watch_pr.HostError("network down")
        return answer(*arguments)

    setattr(github, read, fail)


@READS
def test_a_check_that_github_did_not_answer_is_tried_at_the_next_poll(
    watch, watch_pr, record, read
):
    github = github_with(paths=["another"])
    github.views = [READY] * (3 if read == "view" else 4) + [MERGED]
    failing(github, watch_pr, read, times=1)

    status, lines = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert status == watch_pr.MERGED
    assert lines == [
        "staleness not checked: network down",
        "merge requested",
        "merged",
    ]


@MERGE_OR_NOT
def test_a_check_that_is_never_answered_ends_at_the_time_limit(
    watch, watch_pr, record, merging
):
    github = github_with()
    github.views = [READY]
    failing(github, watch_pr, "pull_request", times=1000)

    status, lines = watch(github, *options_of(record(others=OTHER), merging))

    assert status == watch_pr.TIMED_OUT
    assert lines == [
        "staleness not checked: network down",
        "timed out with staleness not checked: network down",
    ]
    assert github.merges == []


def test_a_run_state_lost_during_the_watch_ends_it_with_its_own_status(
    watch, watch_pr, record
):
    run_dir = record(others=OTHER)

    class RunThatLosesItsState(FakeGitHub):
        def base_busy(self, base):
            (run_dir / "state.json").unlink()
            return False

    github = github_with(fake=RunThatLosesItsState)

    status, lines = watch(
        github, *watch_of_an_item(run_dir), "--hold-while-busy"
    )

    assert status == watch_pr.WATCH_ERROR
    assert len(lines) == 1
    assert lines[0].startswith("watch error: ")
    assert github.merges == []


@pytest.mark.parametrize(
    ("present", "expected", "line"),
    [
        (
            view([check("build", "FAILURE")], merge_state="BLOCKED"),
            "CHECKS_FAILED",
            "checks failing: build",
        ),
        (
            view([check("build")], merge_state="DIRTY"),
            "NEEDS_UPDATE",
            "conflicts with its base",
        ),
    ],
    ids=["failed-check", "conflict"],
)
def test_the_pull_request_is_judged_afresh_before_its_staleness_check(
    watch, watch_pr, record, present, expected, line
):
    github = github_with(fake=GitHubAskedAboutNobody)
    github.views = [READY, present]

    status, lines = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert (status, lines) == (getattr(watch_pr, expected), [line])
    assert github.merges == []


def test_a_path_cannot_add_a_line_of_its_own(watch, watch_pr, record):
    path = f"a\nmerged\r\x85{chr(0x2028)}b"
    github = github_with(paths=[path])
    github.add("17", [path])

    status, lines = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert (status, lines) == (
        watch_pr.STALE_RESULT,
        ["stale: #18 changed a merged b"],
    )


def test_an_empty_ignored_prefix_is_refused(watch, record):
    github = github_with()

    with pytest.raises(SystemExit) as refusal:
        watch(github, *watch_of_an_item(record()), "--ignore-prefix", "")

    assert refusal.value.code == 2
    assert github.merges == []


def test_a_merge_without_a_known_commit_counts(watch, watch_pr, record):
    github = github_with()
    github.pull_requests["18"] = replace(
        github.pull_requests["18"], merge_commit=None
    )

    status, lines = watch(github, *watch_of_an_item(record(others=OTHER)))

    assert (status, lines) == (watch_pr.STALE_RESULT, [STALE_LINE])
