import json
from dataclasses import replace
from pathlib import Path

import pytest

from tasks.shared.baseline_inventory.choices import (
    ChildrenChecked,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import (
    ImprovementNamedInPullRequestError,
    UnattributedPullRequestRunError,
    UnconfirmedUnverifiableHeadError,
    UnverifiablePullRequestHeadError,
)
from tasks.shared.baseline_inventory.pull_requests import (
    improvement_patterns,
    names_an_improvement,
    refuse_improvements_named_in_pull_requests,
    refuse_unattributed_pull_request_runs,
    refuse_unverifiable_pull_request_heads,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    EVERY_WORKFLOW,
    PullRequest,
    PullRequestCommit,
    SavedPullRequest,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
    MAIN_RUN,
    PULL_REQUEST_RUN,
    choices_document,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedRun,
    listed_run,
    loaded_listing,
    recorded,
    saved_evidence,
)

PULL_REQUEST_HEAD = "2" * 40
LEFT_OUT_HEAD = "4" * 40
BRANCH = "feature/lanes"
IMPROVEMENTS = [
    {"item": "PP-1039", "number": 1, "pull_request": None},
    {"item": "PP-1033", "number": 2, "pull_request": None},
    {"item": "PP-1018", "number": 5, "pull_request": None},
    {"item": "PP-1024", "number": 16, "pull_request": None},
]
CHILDREN = ChildrenChecked.model_validate_json(
    json.dumps(
        {
            "items": ["PP-1018", "PP-1024"],
            "improvements": IMPROVEMENTS,
            "checked_at": "2026-12-21T09:30:00Z",
        }
    )
)


def _choices(
    *, left_out_red_as="does-not-qualify", evidence=None
) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(
            choices_document(
                children_checked=CHILDREN.model_dump(mode="json"),
                runs_left_out=[
                    {
                        "run": LEFT_OUT_MACOS_5_CPUS,
                        "reason": "does-not-qualify",
                    },
                    {"run": LEFT_OUT_RED, "reason": left_out_red_as},
                ],
                pull_request_evidence=evidence
                if evidence is not None
                else [
                    {
                        "run": PULL_REQUEST_RUN,
                        "pull_request": 250,
                        "evidence": "e",
                    },
                    {"run": LEFT_OUT_RED, "pull_request": 248, "evidence": "e"},
                ],
            )
        )
    )


def _pull_request(
    number: int = 250,
    *,
    head_branch: str = BRANCH,
    title: str = "Report the lanes",
    body: str | None = "Reports each lane.",
    commits=((PULL_REQUEST_HEAD, "Report the lanes"),),
) -> PullRequest:
    return PullRequest(
        number=number,
        title=title,
        body=body,
        head_branch=head_branch,
        merged_at=None,
        merge_commit=None,
        commits=tuple(
            PullRequestCommit(sha, message) for sha, message in commits
        ),
    )


def _records(root: Path) -> CopiedRuns:
    runs = {
        MAIN_RUN: SavedRun(run_id=101, workflow="name: Main\n", jobs=()),
        PULL_REQUEST_RUN: SavedRun(
            run_id=102,
            attempt=2,
            workflow="name: Main\n",
            jobs=(),
            event="pull_request",
            head_sha=PULL_REQUEST_HEAD,
        ),
        LEFT_OUT_RED: SavedRun(
            run_id=104,
            workflow="name: Main\n",
            jobs=(),
            event="pull_request",
            head_sha=LEFT_OUT_HEAD,
        ),
    }
    return CopiedRuns(
        records={run: recorded(saved, root) for run, saved in runs.items()},
        set_jobs={},
        workflow_texts={},
        derived=None,
        ancestry=None,
    )


def _evidence(root: Path, *, listed_numbers=(), pull_requests=None):
    listing = loaded_listing(
        root,
        "all-runs-1",
        [
            listed_run(
                102,
                attempt=2,
                head_branch=BRANCH,
                head_sha=PULL_REQUEST_HEAD,
                event="pull_request",
                pull_requests=listed_numbers,
            ),
            listed_run(
                104,
                head_branch="feature/old",
                head_sha=LEFT_OUT_HEAD,
                event="pull_request",
            ),
        ],
        scope=EVERY_WORKFLOW,
    )
    saved = pull_requests or [
        _pull_request(),
        _pull_request(
            248,
            head_branch="feature/old",
            commits=((LEFT_OUT_HEAD, "Old"),),
        ),
    ]
    return saved_evidence(
        listings={listing.name: listing},
        pull_requests={
            each.number: SavedPullRequest(
                each, root / f"pull-requests/{each.number}/pull.json", None
            )
            for each in saved
        },
    )


def _check(check, root, choices=None, **evidence) -> None:
    check(
        choices or _choices(), _evidence(root, **evidence), _records(root), None
    )


class TestUnattributedPullRequestRuns:
    def test_a_run_tied_by_its_listed_number_and_branch_passes(self, tmp_path):
        _check(
            refuse_unattributed_pull_request_runs,
            tmp_path,
            listed_numbers=[250],
        )

    def test_a_run_listed_with_no_numbers_is_tied_by_its_branch(self, tmp_path):
        _check(refuse_unattributed_pull_request_runs, tmp_path)

    @pytest.mark.parametrize(
        ("choices", "evidence", "run"),
        [
            (
                {
                    "evidence": [
                        {
                            "run": LEFT_OUT_RED,
                            "pull_request": 248,
                            "evidence": "e",
                        }
                    ]
                },
                {},
                PULL_REQUEST_RUN,
            ),
            (
                {
                    "left_out_red_as": "pull-request-names-an-improvement",
                    "evidence": [
                        {
                            "run": PULL_REQUEST_RUN,
                            "pull_request": 250,
                            "evidence": "e",
                        }
                    ],
                },
                {},
                LEFT_OUT_RED,
            ),
            (
                {
                    "left_out_red_as": "unverifiable-pull-request-head",
                    "evidence": [
                        {
                            "run": PULL_REQUEST_RUN,
                            "pull_request": 250,
                            "evidence": "e",
                        }
                    ],
                },
                {},
                LEFT_OUT_RED,
            ),
            ({}, {"listed_numbers": [251]}, PULL_REQUEST_RUN),
            (
                {},
                {
                    "pull_requests": [
                        _pull_request(head_branch="feature/other"),
                        _pull_request(248, head_branch="feature/old"),
                    ]
                },
                PULL_REQUEST_RUN,
            ),
        ],
        ids=[
            "a set run with no evidence",
            "a run left out as naming an improvement with none",
            "a run left out as unverifiable with none",
            "a number its listing does not hold",
            "a pull request of another branch",
        ],
    )
    def test_an_unattributed_run_is_refused_naming_it(
        self, tmp_path, choices, evidence, run
    ):
        with pytest.raises(UnattributedPullRequestRunError) as refused:
            _check(
                refuse_unattributed_pull_request_runs,
                tmp_path,
                _choices(**choices),
                **evidence,
            )

        assert run in str(refused.value)


def test_a_run_no_named_listing_holds_is_unattributed(tmp_path):
    evidence = _evidence(tmp_path)
    unlisted = replace(
        evidence,
        listings={
            name: replace(
                listing,
                runs=tuple(run for run in listing.runs if run.run_id != 102),
            )
            for name, listing in evidence.listings.items()
        },
    )

    with pytest.raises(UnattributedPullRequestRunError) as refused:
        refuse_unattributed_pull_request_runs(
            _choices(), unlisted, _records(tmp_path), None
        )

    assert f"run {PULL_REQUEST_RUN}" in str(refused.value)
    assert "no listing" in str(refused.value)


@pytest.mark.parametrize(
    ("check", "choices", "run"),
    [
        (
            refuse_unverifiable_pull_request_heads,
            _choices(evidence=[]),
            PULL_REQUEST_RUN,
        ),
        (
            refuse_unverifiable_pull_request_heads,
            _choices(
                left_out_red_as="unverifiable-pull-request-head",
                evidence=[
                    {
                        "run": PULL_REQUEST_RUN,
                        "pull_request": 250,
                        "evidence": "e",
                    }
                ],
            ),
            LEFT_OUT_RED,
        ),
        (
            refuse_improvements_named_in_pull_requests,
            _choices(evidence=[]),
            PULL_REQUEST_RUN,
        ),
    ],
    ids=[
        "an unverifiable head of a set run",
        "an unverifiable head of a run left out",
        "an improvement named for a set run",
    ],
)
def test_a_check_run_alone_refuses_a_run_with_no_pull_request_evidence(
    tmp_path, check, choices, run
):
    with pytest.raises(UnattributedPullRequestRunError) as refused:
        _check(check, tmp_path, choices)

    assert f"run {run}" in str(refused.value)
    assert "has no pull_request_evidence" in str(refused.value)


class TestTheImprovementPatterns:
    def test_they_are_each_improvement_but_the_first_and_second(self):
        assert [pattern.text for pattern in improvement_patterns(CHILDREN)] == [
            "PP-1018",
            "[5]",
            "PP-1024",
            "[16]",
        ]

    @pytest.mark.parametrize(
        ("pull_request", "source", "pattern"),
        [
            (_pull_request(body="Builds on pp-1024."), "body", "PP-1024"),
            (
                _pull_request(
                    commits=(
                        (PULL_REQUEST_HEAD, "Report the lanes"),
                        ("5" * 40, "Answer [16]'s review"),
                    )
                ),
                f"commit {'5' * 40} message",
                "[16]",
            ),
            (
                _pull_request(head_branch="PP-1018-cache"),
                "head branch",
                "PP-1018",
            ),
            (_pull_request(title="[PP-1024] Shard"), "title", "PP-1024"),
        ],
        ids=["body", "commit message", "branch", "title"],
    )
    def test_a_named_improvement_is_found_with_its_source(
        self, pull_request, source, pattern
    ):
        match = names_an_improvement(
            pull_request, improvement_patterns(CHILDREN)
        )

        assert match is not None
        assert (match.source, match.pattern.text) == (source, pattern)

    @pytest.mark.parametrize(
        "text",
        [
            "a lone 16",
            "step 1 of 6",
            "PP-10240",
            "PP-1039, [1], PP-1033 and [2]",
            "PP-1045",
        ],
    )
    def test_text_naming_no_improvement_matches_nothing(self, text):
        pull_request = _pull_request(title=text, body=text, head_branch=text)

        assert (
            names_an_improvement(pull_request, improvement_patterns(CHILDREN))
            is None
        )


class TestImprovementsNamedInPullRequests:
    def test_a_set_runs_pull_request_naming_an_improvement_is_refused(
        self, tmp_path
    ):
        with pytest.raises(ImprovementNamedInPullRequestError) as refused:
            _check(
                refuse_improvements_named_in_pull_requests,
                tmp_path,
                pull_requests=[
                    _pull_request(body="Builds on PP-1024."),
                    _pull_request(248, head_branch="feature/old"),
                ],
            )

        message = str(refused.value)
        assert PULL_REQUEST_RUN in message
        assert "body" in message
        assert "PP-1024" in message

    def test_a_left_out_runs_pull_request_is_not_judged(self, tmp_path):
        _check(
            refuse_improvements_named_in_pull_requests,
            tmp_path,
            pull_requests=[
                _pull_request(),
                _pull_request(248, head_branch="feature/old", body="PP-1024"),
            ],
        )


class TestUnverifiablePullRequestHeads:
    def test_a_set_run_whose_head_its_pull_request_holds_passes(self, tmp_path):
        _check(refuse_unverifiable_pull_request_heads, tmp_path)

    def test_a_set_run_whose_head_its_pull_request_lost_is_refused(
        self, tmp_path
    ):
        force_pushed = _pull_request(commits=(("9" * 40, "Rewritten"),))

        with pytest.raises(UnverifiablePullRequestHeadError) as refused:
            _check(
                refuse_unverifiable_pull_request_heads,
                tmp_path,
                pull_requests=[
                    force_pushed,
                    _pull_request(248, head_branch="feature/old"),
                ],
            )

        message = str(refused.value)
        assert PULL_REQUEST_RUN in message
        assert PULL_REQUEST_HEAD in message
        assert "unverifiable-pull-request-head" in message

    def test_a_run_left_out_whose_head_was_lost_passes(self, tmp_path):
        _check(
            refuse_unverifiable_pull_request_heads,
            tmp_path,
            _choices(left_out_red_as="unverifiable-pull-request-head"),
            pull_requests=[
                _pull_request(),
                _pull_request(248, head_branch="feature/old", commits=()),
            ],
        )

    def test_a_run_left_out_whose_head_is_held_is_refused(self, tmp_path):
        with pytest.raises(UnconfirmedUnverifiableHeadError) as refused:
            _check(
                refuse_unverifiable_pull_request_heads,
                tmp_path,
                _choices(left_out_red_as="unverifiable-pull-request-head"),
                pull_requests=[
                    _pull_request(),
                    _pull_request(
                        248,
                        head_branch="feature/old",
                        commits=((LEFT_OUT_HEAD, "Old"),),
                    ),
                ],
            )

        assert LEFT_OUT_RED in str(refused.value)
