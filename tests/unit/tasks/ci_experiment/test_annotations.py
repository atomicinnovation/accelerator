import pytest

from tasks.ci_experiment.annotations import Annotation, Severity
from tasks.ci_experiment.budget import BudgetLimit
from tasks.ci_experiment.gate_reasons import (
    MAXIMUM_ANNOTATIONS,
    GateFault,
    GateReason,
    reason_annotations,
)
from tasks.ci_experiment.guard import GuardRule

DETAIL = "5% of a: b, c\nnext"
ESCAPED_DETAIL = "5%25 of a: b, c%0Anext"


@pytest.mark.parametrize(
    ("annotation", "command"),
    [
        (
            Annotation(Severity.ERROR, "Stable release v1.0.0", "preserved"),
            "::error title=Stable release v1.0.0::preserved\n",
        ),
        (
            Annotation(Severity.WARNING, "a: b, c", "50%\nnext"),
            "::warning title=a%3A b%2C c::50%25%0Anext\n",
        ),
        (
            Annotation(Severity.ERROR, "100%\r", "carriage\rreturn"),
            "::error title=100%25%0D::carriage%0Dreturn\n",
        ),
    ],
)
def test_an_annotation_escapes_what_would_end_it(annotation, command):
    assert annotation.workflow_command() == command


WRITTEN_BY_THE_GATE = [
    *GuardRule,
    *BudgetLimit,
    *(fault for fault in GateFault if fault is not GateFault.NO_VERDICT),
]


@pytest.mark.parametrize("rule", WRITTEN_BY_THE_GATE)
def test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means(rule):
    reason = GateReason(rule)

    (annotation,) = reason_annotations([(reason, DETAIL)])

    assert annotation.workflow_command() == (
        f"::error title={rule.name}::{rule.value}: {ESCAPED_DETAIL}\n"
    )
    assert GateReason.from_title(annotation.title) == reason


def test_a_title_no_reason_has_maps_to_nothing():
    assert GateReason.from_title("NOT_A_REASON") is None


def test_no_verdict_is_inferred_by_the_harness_never_read_from_a_title():
    assert GateReason.from_title(GateFault.NO_VERDICT.name) is None


def test_more_reasons_maps_back_from_its_title():
    reason = GateReason(GateFault.MORE_REASONS)

    assert GateReason.from_title("MORE_REASONS") == reason


def test_no_two_reasons_share_a_title():
    titles = [member.name for member in (*GuardRule, *BudgetLimit, *GateFault)]

    assert len(titles) == len(set(titles))


def test_a_guard_rule_needs_a_change_rather_than_a_wait():
    assert not any(GateReason(rule).is_transient for rule in GuardRule)


def test_a_budget_limit_or_a_failed_read_clears_with_waiting():
    assert all(GateReason(limit).is_transient for limit in BudgetLimit)
    assert GateReason(GateFault.COULD_NOT_READ_GITHUB).is_transient


def test_more_reasons_never_decides_whether_waiting_would_help():
    assert GateReason(GateFault.MORE_REASONS).is_transient


def _reasons(count: int) -> list[tuple[GateReason, str]]:
    rules = list(GuardRule)
    return [
        (GateReason(rules[index % len(rules)]), f"finding {index}")
        for index in range(count)
    ]


def test_every_reason_is_annotated_while_github_keeps_them_all():
    reasons = _reasons(MAXIMUM_ANNOTATIONS)

    annotations = reason_annotations(reasons)

    assert [annotation.title for annotation in annotations] == [
        reason.title for reason, _ in reasons
    ]


def test_reasons_past_what_github_keeps_are_counted_in_the_last():
    reasons = _reasons(MAXIMUM_ANNOTATIONS + 1)

    annotations = reason_annotations(reasons)

    assert len(annotations) == MAXIMUM_ANNOTATIONS
    assert [annotation.title for annotation in annotations[:-1]] == [
        reason.title for reason, _ in reasons[: MAXIMUM_ANNOTATIONS - 1]
    ]
    assert annotations[-1].title == GateFault.MORE_REASONS.name
    assert "2 more" in annotations[-1].message


def test_guard_rules_are_annotated_before_any_other_reason():
    other = (GateReason(GateFault.MORE_REASONS), "listed first")
    reasons = [other, *_reasons(MAXIMUM_ANNOTATIONS)]

    annotations = reason_annotations(reasons)

    assert all(
        annotation.title in GuardRule.__members__
        for annotation in annotations[:-1]
    )
    assert "2 more" in annotations[-1].message
