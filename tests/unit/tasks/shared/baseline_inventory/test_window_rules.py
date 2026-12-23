import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import UnconfirmedWindowRuleError
from tasks.shared.baseline_inventory.saved_evidence import (
    EVERY_WORKFLOW,
    PullRequest,
    SavedPullRequest,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.baseline_inventory.window_rules import (
    refuse_unconfirmed_window_rules,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
    MAIN_RUN,
    PULL_REQUEST_RUN,
    choices_document,
    run_ancestry,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedRun,
    listed_run,
    loaded_listing,
    recorded,
    saved_evidence,
)

FIRST_MERGE = datetime(2026, 12, 21, 9, tzinfo=UTC)
WINDOW = BaselineWindow(
    start=datetime(2026, 12, 18, 10, tzinfo=UTC),
    cut_off=datetime(2026, 12, 20, 9, tzinfo=UTC),
    first_improvement_merge=FIRST_MERGE,
    horizon_end=datetime(2026, 12, 20, 11, tzinfo=UTC),
    baseline_main_attempt=datetime(2026, 12, 20, 8, tzinfo=UTC),
)
IN_THE_WINDOW = "2026-12-19T00:00:00Z"
AT_THE_MERGE = "2026-12-21T09:00:00Z"
A_SECOND_AFTER_THE_CUT_OFF = "2026-12-20T09:00:01Z"
AT_THE_CUT_OFF = "2026-12-20T09:00:00Z"


def _choices(
    rule: str, *, contains_the_marker: bool = False, first_merge=True
) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(
            choices_document(
                runs_left_out=[
                    {
                        "run": LEFT_OUT_MACOS_5_CPUS,
                        "reason": "does-not-qualify",
                    },
                    {"run": LEFT_OUT_RED, "reason": rule},
                ],
                first_improvement_merge={
                    "item": "PP-1024",
                    "commit": "d" * 40,
                    "merged_at": FIRST_MERGE.isoformat(),
                }
                if first_merge
                else None,
                children_checked={
                    "items": ["PP-1024"],
                    "improvements": [
                        {"item": "PP-1024", "number": 16, "pull_request": None}
                    ],
                    "checked_at": "2026-12-21T09:30:00Z",
                },
                pull_request_evidence=[
                    {
                        "run": PULL_REQUEST_RUN,
                        "pull_request": 250,
                        "evidence": "e",
                    },
                    {"run": LEFT_OUT_RED, "pull_request": 248, "evidence": "e"},
                ],
                ancestry=[
                    run_ancestry(MAIN_RUN, "2026-12-21T09:40:00Z"),
                    run_ancestry(PULL_REQUEST_RUN, "2026-12-21T09:41:00Z"),
                    run_ancestry(
                        LEFT_OUT_RED,
                        "2026-12-21T09:41:00Z",
                        contains_the_opening_marker=contains_the_marker,
                    ),
                ],
            )
        )
    )


def _copied(root: Path, created_at: str) -> CopiedRuns:
    left_out = SavedRun(
        run_id=104,
        workflow="name: Main\n",
        jobs=(),
        event="pull_request",
        created_at=created_at,
    )
    return CopiedRuns(
        records={LEFT_OUT_RED: recorded(left_out, root)},
        set_jobs={},
        workflow_texts={},
        derived=None,
        ancestry=None,
    )


def _evidence(root: Path, *, branch="feature/old", listed=True, body="Old."):
    runs = [listed_run(104, head_branch=branch, event="pull_request")]
    listing = loaded_listing(
        root, "all-runs-1", runs if listed else [], scope=EVERY_WORKFLOW
    )
    pull_request = PullRequest(
        number=248,
        title="Old work",
        body=body,
        head_branch=branch,
        merged_at=None,
        merge_commit=None,
        commits=(),
    )
    return saved_evidence(
        listings={listing.name: listing},
        pull_requests={
            248: SavedPullRequest(pull_request, root / "pull.json", None)
        },
    )


def _confirm(root, choices, created_at=IN_THE_WINDOW, **evidence) -> None:
    merge = choices.first_improvement_merge
    window = replace(
        WINDOW,
        first_improvement_merge=None if merge is None else merge.merged_at,
    )
    refuse_unconfirmed_window_rules(
        choices, _evidence(root, **evidence), _copied(root, created_at), window
    )


@pytest.mark.parametrize(
    ("rule", "choices", "created_at", "evidence"),
    [
        ("before-opening-marker", {}, IN_THE_WINDOW, {}),
        ("after-first-improvement-merge", {}, AT_THE_MERGE, {}),
        ("after-the-cut-off", {}, A_SECOND_AFTER_THE_CUT_OFF, {}),
        (
            "experiment-branch",
            {},
            IN_THE_WINDOW,
            {"branch": "ci-experiment/e1"},
        ),
        (
            "pull-request-names-an-improvement",
            {},
            IN_THE_WINDOW,
            {"body": "Builds on PP-1024."},
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_each_rule_its_evidence_confirms_passes(
    tmp_path, rule, choices, created_at, evidence
):
    _confirm(tmp_path, _choices(rule, **choices), created_at, **evidence)


@pytest.mark.parametrize(
    ("rule", "choices", "created_at", "evidence"),
    [
        (
            "before-opening-marker",
            {"contains_the_marker": True},
            IN_THE_WINDOW,
            {},
        ),
        ("after-first-improvement-merge", {}, "2026-12-21T08:59:59Z", {}),
        (
            "after-first-improvement-merge",
            {"first_merge": False},
            AT_THE_MERGE,
            {},
        ),
        ("after-the-cut-off", {}, AT_THE_CUT_OFF, {}),
        ("experiment-branch", {}, IN_THE_WINDOW, {}),
        (
            "experiment-branch",
            {},
            IN_THE_WINDOW,
            {"branch": "ci-experiment/e1", "listed": False},
        ),
        ("pull-request-names-an-improvement", {}, IN_THE_WINDOW, {}),
    ],
    ids=[
        "before the marker, but containing it",
        "after the merge, but started before it",
        "after the merge, when none merged",
        "after the cut-off, but at it",
        "an experiment branch, but on another",
        "an experiment branch, but listed nowhere",
        "naming an improvement, but naming none",
    ],
)
def test_each_rule_its_evidence_contradicts_is_refused(
    tmp_path, rule, choices, created_at, evidence
):
    with pytest.raises(UnconfirmedWindowRuleError) as refused:
        _confirm(tmp_path, _choices(rule, **choices), created_at, **evidence)

    assert LEFT_OUT_RED in str(refused.value)
    assert rule in str(refused.value)


def test_a_run_left_out_for_no_window_rule_is_not_confirmed_here(tmp_path):
    _confirm(tmp_path, _choices("does-not-qualify"), AT_THE_CUT_OFF)
