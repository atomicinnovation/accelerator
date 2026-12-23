import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final

from tasks.shared.baseline_inventory.choices import (
    ChildrenChecked,
    LeftOutReason,
    PullRequestEvidence,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import (
    ImprovementNamedInPullRequestError,
    UnattributedPullRequestRunError,
    UnconfirmedUnverifiableHeadError,
    UnverifiablePullRequestHeadError,
)
from tasks.shared.baseline_inventory.improvement_merges import (
    IMPROVEMENTS_BEFORE_THE_BASELINE,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    PullRequest,
    SavedEvidence,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    run_and_attempt,
)
from tasks.shared.ci_timing.record import RunEvent

_ATTRIBUTED_WHEN_LEFT_OUT: Final = frozenset(
    {
        LeftOutReason.PULL_REQUEST_NAMES_AN_IMPROVEMENT,
        LeftOutReason.UNVERIFIABLE_PULL_REQUEST_HEAD,
    }
)


@dataclass(frozen=True, slots=True)
class ImprovementPattern:
    text: str
    expression: re.Pattern[str]

    @classmethod
    def of_item(cls, item: str) -> ImprovementPattern:
        expression = rf"(?<![A-Za-z0-9]){re.escape(item)}(?!\d)"
        return cls(item, re.compile(expression, re.IGNORECASE))

    @classmethod
    def of_number(cls, number: int) -> ImprovementPattern:
        text = f"[{number}]"
        return cls(text, re.compile(re.escape(text)))


@dataclass(frozen=True, slots=True)
class PatternMatch:
    source: str
    pattern: ImprovementPattern


def improvement_patterns(
    children_checked: ChildrenChecked,
) -> tuple[ImprovementPattern, ...]:
    return tuple(
        pattern
        for improvement in sorted(
            children_checked.improvements,
            key=lambda improvement: improvement.number,
        )
        if improvement.number not in IMPROVEMENTS_BEFORE_THE_BASELINE
        for pattern in (
            ImprovementPattern.of_item(improvement.item),
            ImprovementPattern.of_number(improvement.number),
        )
    )


def _sources(pull_request: PullRequest) -> Iterator[tuple[str, str]]:
    yield "title", pull_request.title
    yield "body", pull_request.body or ""
    yield "head branch", pull_request.head_branch
    for commit in pull_request.commits:
        yield f"commit {commit.sha} message", commit.message


def names_an_improvement(
    pull_request: PullRequest, patterns: tuple[ImprovementPattern, ...]
) -> PatternMatch | None:
    for source, text in _sources(pull_request):
        for pattern in patterns:
            if pattern.expression.search(text):
                return PatternMatch(source, pattern)
    return None


def _evidence_of(
    choices: RecordedChoices, run: AttemptId
) -> PullRequestEvidence | None:
    for evidence in choices.pull_request_evidence:
        if evidence.run == run:
            return evidence
    return None


_IN_THE_SET: Final = "a pull-request run in the_set"


def _set_pull_request_runs(
    choices: RecordedChoices, copied_runs: CopiedRuns
) -> list[AttemptId]:
    return [
        run
        for run in choices.the_set
        if copied_runs.records[run].event is RunEvent.PULL_REQUEST
    ]


def _attributed_runs(
    choices: RecordedChoices, copied_runs: CopiedRuns
) -> Iterator[tuple[AttemptId, str]]:
    for run in _set_pull_request_runs(choices, copied_runs):
        yield run, _IN_THE_SET
    for left_out in choices.runs_left_out:
        if left_out.reason in _ATTRIBUTED_WHEN_LEFT_OUT:
            yield left_out.run, f"left out as {left_out.reason}"


def _recorded_evidence_of(
    choices: RecordedChoices, run: AttemptId, place: str
) -> PullRequestEvidence:
    recorded = _evidence_of(choices, run)
    if recorded is None:
        raise UnattributedPullRequestRunError(
            f"run {run}, {place}, has no pull_request_evidence; record the "
            f"pull request whose saved head branch is the run's"
        )
    return recorded


def _refuse_unattributed(
    run: AttemptId,
    place: str,
    choices: RecordedChoices,
    evidence: SavedEvidence,
) -> None:
    recorded = _recorded_evidence_of(choices, run, place)
    listed = evidence.listed_runs().get(run_and_attempt(run)[0])
    if listed is None:
        raise UnattributedPullRequestRunError(
            f"run {run}, {place}, is in no listing that listing.files names, "
            f"so its head branch cannot tie it to pull request "
            f"#{recorded.pull_request}; name in listing.files a slice that "
            f"lists it"
        )
    if (
        listed.pull_requests
        and recorded.pull_request not in listed.pull_requests
    ):
        raise UnattributedPullRequestRunError(
            f"run {run}, {place}, is recorded with pull request "
            f"#{recorded.pull_request}, but its listing gives "
            f"{', '.join(f'#{each}' for each in listed.pull_requests)}; record "
            f"the pull request its listing gives"
        )
    saved = evidence.pull_requests[recorded.pull_request].pull_request
    if saved.head_branch != listed.head_branch:
        raise UnattributedPullRequestRunError(
            f"run {run}, {place}, ran on {listed.head_branch!r}, but its "
            f"recorded pull request #{saved.number} is of "
            f"{saved.head_branch!r}; record the pull request of the run's "
            f"head branch"
        )


def refuse_unattributed_pull_request_runs(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for run, place in _attributed_runs(choices, copied_runs):
        _refuse_unattributed(run, place, choices, evidence)


def _saved_pull_request_of(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    run: AttemptId,
    place: str,
) -> PullRequest:
    recorded = _recorded_evidence_of(choices, run, place)
    return evidence.pull_requests[recorded.pull_request].pull_request


def refuse_unverifiable_pull_request_heads(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for run in _set_pull_request_runs(choices, copied_runs):
        head = copied_runs.records[run].head_sha
        saved = _saved_pull_request_of(choices, evidence, run, _IN_THE_SET)
        if not saved.holds_commit(head):
            raise UnverifiablePullRequestHeadError(
                f"run {run} in the_set ran on head commit {head}, which the "
                f"saved commits of pull request #{saved.number} do not hold, "
                f"so whether its commit message names an improvement cannot "
                f"be checked; leave it out as "
                f"{LeftOutReason.UNVERIFIABLE_PULL_REQUEST_HEAD}, or with the "
                f"window rule it breaks"
            )
    for left_out in choices.runs_left_out:
        if left_out.reason is not LeftOutReason.UNVERIFIABLE_PULL_REQUEST_HEAD:
            continue
        head = copied_runs.records[left_out.run].head_sha
        saved = _saved_pull_request_of(
            choices, evidence, left_out.run, f"left out as {left_out.reason}"
        )
        if saved.holds_commit(head):
            raise UnconfirmedUnverifiableHeadError(
                f"run {left_out.run} is left out as {left_out.reason}, but "
                f"the saved commits of pull request #{saved.number} hold its "
                f"head commit {head}; record it in the_set, or with the reason "
                f"it is left out for"
            )


def refuse_improvements_named_in_pull_requests(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    patterns = improvement_patterns(choices.children_checked)
    for run in _set_pull_request_runs(choices, copied_runs):
        saved = _saved_pull_request_of(choices, evidence, run, _IN_THE_SET)
        match = names_an_improvement(saved, patterns)
        if match is not None:
            raise ImprovementNamedInPullRequestError(
                f"run {run} in the_set has pull request #{saved.number}, whose "
                f"{match.source} names an improvement as "
                f"{match.pattern.text!r}; leave it out as "
                f"{LeftOutReason.PULL_REQUEST_NAMES_AN_IMPROVEMENT}"
            )
