"""The commit whose workflow file a run executed.

``checkout-ubuntu.log`` and ``checkout-macos.log`` are excerpts of the
``actions/checkout`` step in run 49881498629's ``Check cli`` and ``Run unit
tests (macos-latest)`` job logs, captured with ``gh api
repos/atomicinnovation/accelerator/actions/runs/49881498629/attempts/1/logs``
and trimmed to the lines around ``git log -1``.
"""

from datetime import UTC, datetime

import pytest

from tasks.shared.ci_timing.api_resources import RunAttempt
from tasks.shared.ci_timing.workflow_commit import (
    WorkflowCommit,
    WorkflowCommitSource,
    workflow_commit,
)
from tasks.shared.sources import repo_root

_FIXTURES = repo_root() / "tests/unit/tasks/fixtures/ci-timing"
MERGE = "f5eb83afb5397c85ec7d6652f05bb9d11f2eb2d6"
HEAD = "bc81a3e86374322468e5ec44e01ee990f8dae193"


def _attempt(event: str) -> RunAttempt:
    return RunAttempt(
        run_id=49881498629,
        attempt=1,
        event=event,
        status="completed",
        conclusion="success",
        head_sha=HEAD,
        head_branch="feature",
        workflow_id=261512609,
        workflow_path=".github/workflows/main.yml",
        created_at=datetime(2026, 12, 16, 19, 12, 47, tzinfo=UTC),
        run_started_at=datetime(2026, 12, 16, 19, 12, 47, tzinfo=UTC),
    )


def _log(name: str) -> str:
    return (_FIXTURES / name).read_text()


@pytest.mark.parametrize("log", ["checkout-ubuntu.log", "checkout-macos.log"])
def test_a_pull_request_runs_the_merge_commit_its_checkout_logged(log):
    assert workflow_commit(_attempt("pull_request"), [_log(log)]) == (
        WorkflowCommit(MERGE, WorkflowCommitSource.MERGE_COMMIT)
    )


def test_a_quoted_commit_is_read_without_its_quotes():
    log = _log("checkout-ubuntu.log").replace(MERGE, f"'{MERGE}'")

    assert workflow_commit(_attempt("pull_request"), [log]).sha == MERGE


def test_the_first_log_holding_a_checkout_names_the_commit():
    no_checkout = "2026-12-16T19:13:00.0000000Z ##[group]Run echo hi\n"
    other = _log("checkout-ubuntu.log").replace(MERGE, "a" * 40)

    commit = workflow_commit(
        _attempt("pull_request"),
        [no_checkout, _log("checkout-macos.log"), other],
    )

    assert commit.sha == MERGE


def test_a_pull_request_with_no_checkout_logged_runs_its_head_commit():
    cancelled_before_checkout = (
        "2026-12-16T19:13:00.0000000Z ##[group]Run actions/checkout@abc\n"
        "2026-12-16T19:13:01.0000000Z ##[error]The operation was canceled.\n"
    )

    assert workflow_commit(
        _attempt("pull_request"), [cancelled_before_checkout]
    ) == WorkflowCommit(HEAD, WorkflowCommitSource.NO_MERGE_COMMIT_IN_LOGS)


def test_a_push_runs_its_head_commit():
    assert workflow_commit(
        _attempt("push"), [_log("checkout-ubuntu.log")]
    ) == WorkflowCommit(HEAD, WorkflowCommitSource.HEAD_COMMIT)
