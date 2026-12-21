import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum, unique
from itertools import pairwise

from tasks.shared.ci_timing.api_resources import COMMIT_SHA_PATTERN, RunAttempt

PULL_REQUEST = "pull_request"
_STAMP = r"\S+ "
_CHECKOUT_COMMIT_QUERY = re.compile(
    rf"^{_STAMP}\[command\]\S*git log -1 --format=\S*%H\S*$"
)
_LOGGED_COMMIT = re.compile(rf"^{_STAMP}'?(?P<sha>{COMMIT_SHA_PATTERN})'?$")


@unique
class WorkflowCommitSource(StrEnum):
    MERGE_COMMIT = "merge commit"
    HEAD_COMMIT = "head commit"
    NO_MERGE_COMMIT_IN_LOGS = "head commit (no merge commit in logs)"
    MERGE_COMMIT_NO_LONGER_SERVED = (
        "head commit (merge commit no longer served)"
    )


@dataclass(frozen=True, slots=True)
class WorkflowCommit:
    sha: str
    source: WorkflowCommitSource


def workflow_commit(
    attempt: RunAttempt, job_logs: Iterable[str]
) -> WorkflowCommit:
    if attempt.event != PULL_REQUEST:
        return WorkflowCommit(
            attempt.head_sha, WorkflowCommitSource.HEAD_COMMIT
        )
    for log in job_logs:
        if (merge := _checked_out_commit(log)) is not None:
            return WorkflowCommit(merge, WorkflowCommitSource.MERGE_COMMIT)
    return WorkflowCommit(
        attempt.head_sha, WorkflowCommitSource.NO_MERGE_COMMIT_IN_LOGS
    )


def _checked_out_commit(log: str) -> str | None:
    lines = log.splitlines()
    for query, answer in pairwise(lines):
        if _CHECKOUT_COMMIT_QUERY.match(query) and (
            logged := _LOGGED_COMMIT.match(answer)
        ):
            return logged["sha"]
    return None
