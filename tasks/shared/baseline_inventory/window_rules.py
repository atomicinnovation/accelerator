from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from tasks.shared.baseline_inventory.choices import (
    LeftOutReason,
    LeftOutRun,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.contending_runs import (
    is_experiment_branch,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.derived_runs import attempt_time
from tasks.shared.baseline_inventory.errors import UnconfirmedWindowRuleError
from tasks.shared.baseline_inventory.pull_requests import (
    improvement_patterns,
    names_an_improvement,
)
from tasks.shared.baseline_inventory.saved_evidence import SavedEvidence
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import run_and_attempt


@dataclass(frozen=True, slots=True)
class _RuleEvidence:
    choices: RecordedChoices
    evidence: SavedEvidence
    copied_runs: CopiedRuns
    window: BaselineWindow


type _Confirmation = Callable[[LeftOutRun, _RuleEvidence], str | None]


def _before_the_opening_marker(
    left_out: LeftOutRun, facts: _RuleEvidence
) -> str | None:
    marker = facts.choices.window_opening.opening_marker
    ancestry = facts.choices.ancestry_of(left_out.run)
    contained = ancestry is not None and any(
        each.marker == marker and each.contained for each in ancestry.contains
    )
    if contained:
        return f"its recorded ancestry contains the opening marker {marker!r}"
    return None


def _after_the_first_improvement_merge(
    left_out: LeftOutRun, facts: _RuleEvidence
) -> str | None:
    merge = facts.window.first_improvement_merge
    if merge is None:
        return "no improvement has merged"
    started = attempt_time(facts.copied_runs.records[left_out.run])
    if started < merge:
        return (
            f"it started at {started.isoformat()}, before the first "
            f"improvement merged at {merge.isoformat()}"
        )
    return None


def _after_the_cut_off(
    left_out: LeftOutRun, facts: _RuleEvidence
) -> str | None:
    started = attempt_time(facts.copied_runs.records[left_out.run])
    if started <= facts.window.cut_off:
        return (
            f"it started at {started.isoformat()}, not after the cut-off "
            f"{facts.window.cut_off.isoformat()}"
        )
    return None


def _on_an_experiment_branch(
    left_out: LeftOutRun, facts: _RuleEvidence
) -> str | None:
    listed = facts.evidence.listed_runs().get(run_and_attempt(left_out.run)[0])
    if listed is None:
        return "no listing that listing.files names holds it"
    if not is_experiment_branch(listed.head_branch):
        return f"its listed head branch is {listed.head_branch!r}"
    return None


def _naming_an_improvement(
    left_out: LeftOutRun, facts: _RuleEvidence
) -> str | None:
    recorded = next(
        (
            evidence
            for evidence in facts.choices.pull_request_evidence
            if evidence.run == left_out.run
        ),
        None,
    )
    if recorded is None:
        return "it has no pull_request_evidence"
    saved = facts.evidence.pull_requests[recorded.pull_request].pull_request
    patterns = improvement_patterns(facts.choices.children_checked)
    if names_an_improvement(saved, patterns) is None:
        return f"its saved pull request #{saved.number} names no improvement"
    return None


_CONFIRMATIONS: Final[dict[LeftOutReason, _Confirmation]] = {
    LeftOutReason.BEFORE_OPENING_MARKER: _before_the_opening_marker,
    LeftOutReason.AFTER_FIRST_IMPROVEMENT_MERGE: (
        _after_the_first_improvement_merge
    ),
    LeftOutReason.AFTER_THE_CUT_OFF: _after_the_cut_off,
    LeftOutReason.EXPERIMENT_BRANCH: _on_an_experiment_branch,
    LeftOutReason.PULL_REQUEST_NAMES_AN_IMPROVEMENT: _naming_an_improvement,
}


def refuse_unconfirmed_window_rules(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    facts = _RuleEvidence(choices, evidence, copied_runs, window)
    for left_out in choices.runs_left_out:
        if not left_out.reason.is_window_rule:
            continue
        contradiction = _CONFIRMATIONS[left_out.reason](left_out, facts)
        if contradiction is not None:
            raise UnconfirmedWindowRuleError(
                f"run {left_out.run} is left out as {left_out.reason}, but "
                f"{contradiction}; record the reason its evidence confirms, "
                f"or record it in the_set"
            )
