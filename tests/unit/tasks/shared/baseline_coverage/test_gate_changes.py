from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from tasks.shared.baseline_coverage.errors import UnreadableLedgerError
from tasks.shared.baseline_coverage.gate_changes import (
    CheckMove,
    CheckRemoval,
    GateChange,
    GateChangeLedger,
    LaneRemoval,
    LaneRemovalExtent,
    ReferenceRemoval,
    ReferenceReplacement,
    parse_gate_changes,
    read_gate_changes,
)
from tasks.shared.baseline_coverage.ledger_entries import MalformedLedgerEntry
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tests.unit.tasks.ledger_templates import gate_change_example_entry
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    MACOS,
    RUNTIME_PIN_GUARD,
    TASKS,
    UBUNTU,
    baseline_check,
    baseline_test,
    check_key,
    inventory,
    lane_key,
    not_run_in,
    reference,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
BOTH = frozenset(Pipeline)

INTEGRATION = "test:integration:example"
ONE = "tests/unit/tasks/test_example.py::test_one"
TWO = "tests/unit/tasks/test_example.py::test_two"
NEW = "tests/unit/tasks/test_example.py::test_new"

UBUNTU_ONE = f"{TASKS}|ubuntu|{ONE}"
MACOS_ONE = f"{TASKS}|macos|{ONE}"
MACOS_TWO = f"{TASKS}|macos|{TWO}"
INTEGRATION_ONE = f"{INTEGRATION}|ubuntu|example%20one"
UBUNTU_NEW = f"{TASKS}|ubuntu|{NEW}"
LINT_EXAMPLE = "ubuntu|task|lint:example"
LINT_CHECK = "macos|task|lint:check"
POLICY = "policy-schedule.yml"

INVENTORY = inventory(
    tests=[
        baseline_test(TASKS, ONE, UBUNTU, MACOS),
        baseline_test(TASKS, TWO, UBUNTU, MACOS),
        baseline_test(INTEGRATION, "example one", UBUNTU),
    ],
    checks=[
        baseline_check(LINT_EXAMPLE, PR, MAIN),
        baseline_check(
            LINT_CHECK,
            PR,
            MAIN,
            scheduled_workflows=[RUNTIME_PIN_GUARD],
            not_run=[not_run_in(MAIN)],
        ),
    ],
)

REFERENCES_REMOVED = "Baseline references removed"
REFERENCES_REPLACED = "Baseline references replaced"
LANES_REMOVED = "Lanes removed from a pipeline"
CHECKS_REMOVED = "Baseline checks removed"
CHECKS_MOVED = "Baseline checks moved"
LIST_FIELDS = (
    REFERENCES_REMOVED,
    REFERENCES_REPLACED,
    LANES_REMOVED,
    CHECKS_REMOVED,
    CHECKS_MOVED,
)

type FieldValue = str | Sequence[str]


def _field(name: str, value: FieldValue) -> str:
    if isinstance(value, str):
        return f"- **{name}**:{' ' if value else ''}{value}\n"
    return f"- **{name}**:\n" + "".join(f"  - {item}\n" for item in value)


def entry(
    heading: str,
    fields: Mapping[str, FieldValue] = {},
    *,
    omit: Sequence[str] = (),
) -> str:
    values: dict[str, FieldValue] = {
        "Gate": "the gate",
        "Replaced by": "its replacement",
        **dict.fromkeys(LIST_FIELDS, "none"),
        **fields,
    }
    body = "".join(
        _field(name, value)
        for name, value in values.items()
        if name not in omit
    )
    return f"#### {heading}\n\n{body}"


def ledger(*entries: str) -> str:
    return (
        "# PP-1014 experiment ledger\n\n"
        "## Templates\n\n"
        "### Gate change\n\n"
        "```markdown\n"
        f"{entry('<gate>: <one-line summary>')}"
        "```\n\n"
        "## Iterations\n\n"
        "## Gate changes\n\n"
        + "\n".join(entries)
        + "\n## Closures below target\n\n"
        "#### a stage: closed below target\n\n"
        "## Abandoned children\n"
    )


def parsed(*entries: str) -> GateChangeLedger:
    return parse_gate_changes(
        ledger(*entries), INVENTORY, source=Path("ledger.md")
    )


FULL = "gate-a: replace the integration lane"


def test_a_full_entry_parses_into_its_gate_change():
    result = parsed(
        entry(
            FULL,
            {
                REFERENCES_REMOVED: [
                    f"{UBUNTU_ONE} everywhere",
                    f"{MACOS_ONE} in pull request",
                ],
                REFERENCES_REPLACED: [
                    f"{INTEGRATION_ONE} by {UBUNTU_NEW} everywhere",
                    f"{MACOS_TWO} by {UBUNTU_NEW} in {PR}, {MAIN}",
                ],
                LANES_REMOVED: [
                    f"{TASKS}|macos on some runs in pull request",
                    f"{INTEGRATION}|ubuntu on every run everywhere",
                ],
                CHECKS_REMOVED: [
                    f"{LINT_EXAMPLE} in pull request",
                    f"{LINT_CHECK} everywhere",
                ],
                CHECKS_MOVED: [
                    f"{LINT_EXAMPLE} to {RUNTIME_PIN_GUARD} on ubuntu",
                    f"{LINT_EXAMPLE} to push to main on macos",
                ],
            },
        )
    )

    assert result == GateChangeLedger(
        gate_changes=(
            GateChange(
                entry=FULL,
                reference_removals=(
                    ReferenceRemoval(reference(UBUNTU_ONE), BOTH, FULL),
                    ReferenceRemoval(reference(MACOS_ONE), {PR}, FULL),
                ),
                reference_replacements=(
                    ReferenceReplacement(
                        reference(INTEGRATION_ONE),
                        reference(UBUNTU_NEW),
                        BOTH,
                        FULL,
                    ),
                    ReferenceReplacement(
                        reference(MACOS_TWO), reference(UBUNTU_NEW), BOTH, FULL
                    ),
                ),
                lane_removals=(
                    LaneRemoval(
                        lane_key(TASKS, MACOS),
                        LaneRemovalExtent.SOME_RUNS,
                        {PR},
                        FULL,
                    ),
                    LaneRemoval(
                        lane_key(INTEGRATION, UBUNTU),
                        LaneRemovalExtent.EVERY_RUN,
                        BOTH,
                        FULL,
                    ),
                ),
                check_removals=(
                    CheckRemoval(check_key(LINT_EXAMPLE), {PR}, FULL),
                    CheckRemoval(
                        check_key(LINT_CHECK), {PR, RUNTIME_PIN_GUARD}, FULL
                    ),
                ),
                check_moves=(
                    CheckMove(
                        check_key(LINT_EXAMPLE), RUNTIME_PIN_GUARD, UBUNTU, FULL
                    ),
                    CheckMove(check_key(LINT_EXAMPLE), MAIN, MACOS, FULL),
                ),
            ),
        ),
        malformed=(),
    )


def test_a_ledger_with_two_entries_gives_both_by_heading():
    result = parsed(entry("gate-a: first"), entry("gate-b: second"))

    assert [change.entry for change in result.gate_changes] == [
        "gate-a: first",
        "gate-b: second",
    ]


def test_an_entry_with_every_field_none_maps_nothing():
    (change,) = parsed(entry("gate-a: nothing")).gate_changes

    assert change == GateChange("gate-a: nothing", (), (), (), (), ())


def test_only_the_gate_changes_section_holds_entries():
    assert [change.entry for change in parsed().gate_changes] == []


def test_the_template_example_parses_with_no_malformed_finding():
    text = f"## Gate changes\n\n{gate_change_example_entry()}\n## Next\n"

    result = parse_gate_changes(text, INVENTORY, source=Path("ledger.md"))

    assert result.malformed == ()
    (change,) = result.gate_changes
    assert change.reference_removals
    assert change.reference_replacements
    assert change.lane_removals
    assert change.check_removals
    assert change.check_moves


_KEPT_LANE = f"{TASKS}|macos on some runs in pull request"
_KEPT_CHECK = f"{LINT_EXAMPLE} in pull request"

MALFORMED = {
    "a field missing": (REFERENCES_REMOVED, None, "field missing", False),
    "text and items": (
        REFERENCES_REMOVED,
        f"see below\n  - {UBUNTU_ONE} everywhere",
        "after its colon",
        False,
    ),
    "none and items": (
        REFERENCES_REMOVED,
        f"none\n  - {UBUNTU_ONE} everywhere",
        "both none and items",
        False,
    ),
    "neither none nor items": (REFERENCES_REMOVED, "", "none", False),
    "text and no items": (
        REFERENCES_REMOVED,
        "the old ones",
        "the old ones",
        False,
    ),
    "no scope": (REFERENCES_REMOVED, [UBUNTU_ONE], "has no scope", True),
    "an unknown scope": (
        REFERENCES_REMOVED,
        [f"{UBUNTU_ONE} somewhere"],
        "is no scope",
        True,
    ),
    "an unknown place": (
        REFERENCES_REMOVED,
        [f"{UBUNTU_ONE} in nightly"],
        "'nightly' is no place",
        True,
    ),
    "a scheduled workflow for a reference": (
        REFERENCES_REMOVED,
        [f"{UBUNTU_ONE} in {RUNTIME_PIN_GUARD}"],
        "pipelines only",
        True,
    ),
    "a scheduled workflow for a lane": (
        LANES_REMOVED,
        [f"{TASKS}|macos on some runs in {RUNTIME_PIN_GUARD}"],
        "pipelines only",
        True,
    ),
    "a reference the inventory does not hold": (
        REFERENCES_REMOVED,
        [f"{TASKS}|ubuntu|tests/gone.py::test_gone everywhere"],
        "holds no reference",
        True,
    ),
    "an unreadable reference": (
        REFERENCES_REMOVED,
        [f"{TASKS}|ubuntu everywhere"],
        "not a test reference",
        True,
    ),
    "a check the inventory does not hold": (
        CHECKS_REMOVED,
        ["ubuntu|task|lint:gone everywhere"],
        "holds no check",
        True,
    ),
    "a lane the inventory does not hold": (
        LANES_REMOVED,
        ["test:unit:cli|ubuntu on every run everywhere"],
        "holds no lane",
        True,
    ),
    "a lane with no operating system": (
        LANES_REMOVED,
        [f"{TASKS} on every run everywhere"],
        f"'{TASKS}' is no lane; write it as <leaf>|<os>",
        True,
    ),
    "a lane removal with no on": (
        LANES_REMOVED,
        [f"{TASKS}|macos every run everywhere"],
        "write it as <leaf>|<os> on every run or on some runs",
        True,
    ),
    "a lane whose leaf is not as escaped_field writes it": (
        LANES_REMOVED,
        ["test%3Aunit%3Atasks|macos on every run everywhere"],
        "test:unit:tasks|macos",
        True,
    ),
    "a replacement with no identity": (
        REFERENCES_REPLACED,
        [f"{INTEGRATION_ONE} by {TASKS}|ubuntu everywhere"],
        "not a test reference",
        True,
    ),
    "a replacement with an unknown operating system": (
        REFERENCES_REPLACED,
        [f"{INTEGRATION_ONE} by {TASKS}|windows|{NEW} everywhere"],
        "no operating system",
        True,
    ),
    "a replacement with no by": (
        REFERENCES_REPLACED,
        [f"{INTEGRATION_ONE} with {UBUNTU_NEW} everywhere"],
        "by <replacement",
        True,
    ),
    "most runs": (
        LANES_REMOVED,
        [f"{TASKS}|macos on most runs everywhere"],
        "every run or some runs",
        True,
    ),
    "a move with no operating system": (
        CHECKS_MOVED,
        [f"{LINT_EXAMPLE} to {RUNTIME_PIN_GUARD}"],
        "on <os>",
        True,
    ),
    "a move to an unknown operating system": (
        CHECKS_MOVED,
        [f"{LINT_EXAMPLE} to {RUNTIME_PIN_GUARD} on windows"],
        "no operating system",
        True,
    ),
    "a move with no to": (
        CHECKS_MOVED,
        [f"{LINT_EXAMPLE} {RUNTIME_PIN_GUARD} on ubuntu"],
        "to <place>",
        True,
    ),
    "main.yml as a scheduled workflow": (
        CHECKS_REMOVED,
        [f"{LINT_EXAMPLE} in main.yml"],
        "pull request or push to main",
        True,
    ),
    "an item continued onto a second line": (
        REFERENCES_REMOVED,
        f"\n  - {UBUNTU_ONE}\n    everywhere",
        "single line",
        True,
    ),
}


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [case[:3] for case in MALFORMED.values()],
    ids=MALFORMED,
)
def test_a_malformed_field_is_named_and_the_others_still_parse(
    field, value, problem
):
    heading = "gate-a: malformed"
    fields = {LANES_REMOVED: [_KEPT_LANE], CHECKS_REMOVED: [_KEPT_CHECK]}
    if value is not None:
        fields[field] = value
    result = parsed(
        entry(heading, fields, omit=[field] if value is None else [])
    )

    (malformed,) = result.malformed
    assert (malformed.section, malformed.entry, malformed.field) == (
        "Gate changes",
        heading,
        field,
    )
    assert problem in malformed.problem
    (change,) = result.gate_changes
    if field != LANES_REMOVED:
        assert [r.lane for r in change.lane_removals] == [
            lane_key(TASKS, MACOS)
        ]
    if field != CHECKS_REMOVED:
        assert [r.check for r in change.check_removals] == [
            check_key(LINT_EXAMPLE)
        ]


def test_a_missing_fields_problem_is_that_it_is_missing():
    result = parsed(entry("gate-a: no gate", omit=["Gate"]))

    assert result.malformed == (
        MalformedLedgerEntry(
            "Gate changes", "gate-a: no gate", "Gate", "field missing"
        ),
    )


@pytest.mark.parametrize(
    ("field", "item"),
    [
        (field, item)
        for field, item, _, quotes_item in MALFORMED.values()
        if quotes_item and not isinstance(item, str)
    ],
)
def test_every_malformed_item_is_quoted(field, item):
    result = parsed(entry("gate-a: malformed", {field: item}))

    (malformed,) = result.malformed
    assert f"`{item[0]}`" in malformed.problem


def test_the_well_formed_items_of_a_malformed_field_still_apply():
    result = parsed(
        entry(
            "gate-a: partly",
            {
                REFERENCES_REMOVED: [
                    f"{UBUNTU_ONE} in nightly",
                    f"{MACOS_ONE} everywhere",
                ]
            },
        )
    )

    assert len(result.malformed) == 1
    (change,) = result.gate_changes
    assert [r.reference for r in change.reference_removals] == [
        reference(MACOS_ONE)
    ]


def test_an_item_continued_onto_a_second_line_is_not_applied():
    result = parsed(
        entry(
            "gate-a: continued",
            {REFERENCES_REMOVED: f"\n  - {UBUNTU_ONE} in\n    pull request"},
        )
    )

    (malformed,) = result.malformed
    assert f"`{UBUNTU_ONE} in`" in malformed.problem
    (change,) = result.gate_changes
    assert change.reference_removals == ()


def test_an_item_with_trailing_spaces_applies_as_written_without_them():
    result = parsed(
        entry(
            "gate-a: trailing spaces",
            {
                REFERENCES_REMOVED: [
                    f"{UBUNTU_ONE} in pull request ",
                    f"{MACOS_ONE} everywhere  ",
                ]
            },
        )
    )

    assert result.malformed == ()
    (change,) = result.gate_changes
    assert change.reference_removals == (
        ReferenceRemoval(
            reference(UBUNTU_ONE), frozenset({PR}), "gate-a: trailing spaces"
        ),
        ReferenceRemoval(reference(MACOS_ONE), BOTH, "gate-a: trailing spaces"),
    )


_MOVE = f"{LINT_EXAMPLE} to {RUNTIME_PIN_GUARD} on ubuntu"


@pytest.mark.parametrize("last_field", [[_MOVE], "none"], ids=["items", "none"])
@pytest.mark.parametrize(
    "text", ["Moved because the schedule is enough.", "### Notes"]
)
def test_text_after_an_entrys_fields_is_reported_as_outside_them(
    last_field, text
):
    heading = "gate-a: with a note"
    result = parsed(entry(heading, {CHECKS_MOVED: last_field}) + f"\n{text}\n")

    assert result.malformed == (
        MalformedLedgerEntry(
            "Gate changes",
            heading,
            "text outside its fields",
            f"`{text}` follows the entry's fields; move it above the first "
            f"field, or remove it",
        ),
    )
    (change,) = result.gate_changes
    moves = [] if last_field == "none" else [check_key(LINT_EXAMPLE)]
    assert [move.check for move in change.check_moves] == moves


def test_everywhere_for_a_check_is_every_place_it_ran_at_the_baseline():
    (change,) = parsed(
        entry("gate-a: checks", {CHECKS_REMOVED: [f"{LINT_CHECK} everywhere"]})
    ).gate_changes

    assert change.check_removals[0].places == {PR, RUNTIME_PIN_GUARD}


def test_a_check_may_be_removed_from_a_scheduled_workflow():
    (change,) = parsed(
        entry(
            "gate-a: checks",
            {
                CHECKS_REMOVED: [
                    f"{LINT_CHECK} in {RUNTIME_PIN_GUARD}, {POLICY}"
                ]
            },
        )
    ).gate_changes

    assert change.check_removals[0].places == {RUNTIME_PIN_GUARD, POLICY}


_PULL_REQUESTS = "gate-a: pull requests"
_MAIN = "gate-b: main"
_SHARED_LANE = lane_key(TASKS, MACOS)
_INTO_LANE = lane_key(TASKS, UBUNTU)
_OTHER_NEW = f"{TASKS}|ubuntu|tests/unit/tasks/test_example.py::test_other"


def _scoped_entry(heading: str, scope: str, replacement: str) -> str:
    return entry(
        heading,
        {
            REFERENCES_REMOVED: [f"{MACOS_ONE} {scope}"],
            REFERENCES_REPLACED: [f"{MACOS_TWO} by {replacement} {scope}"],
            LANES_REMOVED: [f"{TASKS}|macos on some runs {scope}"],
            CHECKS_REMOVED: [f"{LINT_EXAMPLE} {scope}"],
            CHECKS_MOVED: [f"{LINT_EXAMPLE} to {RUNTIME_PIN_GUARD} on ubuntu"],
        },
    )


def _two_scoped_entries() -> GateChangeLedger:
    return parsed(
        _scoped_entry(_PULL_REQUESTS, "in pull request", UBUNTU_NEW),
        _scoped_entry(_MAIN, "in push to main", _OTHER_NEW),
    )


def test_each_query_gives_every_entrys_items_naming_their_entries():
    result = _two_scoped_entries()
    both = [_PULL_REQUESTS, _MAIN]

    assert [r.entry for r in result.removals_of(reference(MACOS_ONE))] == both
    assert [
        r.entry for r in result.replacements_of(reference(MACOS_TWO))
    ] == both
    assert [
        r.entry for r in result.check_removals_of(check_key(LINT_EXAMPLE))
    ] == both
    assert [r.entry for r in result.moves_of(check_key(LINT_EXAMPLE))] == both


def test_the_lane_queries_give_every_entrys_items_in_a_shared_pipeline():
    result = parsed(
        _scoped_entry(_PULL_REQUESTS, "everywhere", UBUNTU_NEW),
        _scoped_entry(_MAIN, "in pull request", _OTHER_NEW),
    )

    assert [r.entry for r in result.lane_removals_of(_SHARED_LANE, PR)] == [
        _PULL_REQUESTS,
        _MAIN,
    ]
    assert result.replacements_into(_INTO_LANE, PR) == {
        reference(UBUNTU_NEW),
        reference(_OTHER_NEW),
    }


def test_the_queries_find_nothing_for_what_no_entry_touches():
    result = _two_scoped_entries()

    assert result.removals_of(reference(UBUNTU_ONE)) == ()
    assert result.replacements_of(reference(UBUNTU_ONE)) == ()
    assert result.check_removals_of(check_key(LINT_CHECK)) == ()
    assert result.moves_of(check_key(LINT_CHECK)) == ()
    assert result.lane_removals_of(lane_key(INTEGRATION, UBUNTU), PR) == ()
    assert result.replacements_into(_SHARED_LANE, PR) == frozenset()


@pytest.mark.parametrize(
    ("pipeline", "heading", "replacement"),
    [(PR, _PULL_REQUESTS, UBUNTU_NEW), (MAIN, _MAIN, _OTHER_NEW)],
)
def test_lane_queries_give_only_the_items_scoped_to_the_pipeline(
    pipeline, heading, replacement
):
    result = _two_scoped_entries()

    assert [
        r.entry for r in result.lane_removals_of(_SHARED_LANE, pipeline)
    ] == [heading]
    assert result.replacements_into(_INTO_LANE, pipeline) == {
        reference(replacement)
    }


def test_a_ledger_is_read_from_its_file(tmp_path):
    path = tmp_path / "ledger.md"
    path.write_text(ledger(entry("gate-a: from a file")))

    result = read_gate_changes(path, INVENTORY)

    assert [change.entry for change in result.gate_changes] == [
        "gate-a: from a file"
    ]


def test_a_missing_ledger_is_refused_naming_it(tmp_path):
    path = tmp_path / "ledger.md"

    with pytest.raises(UnreadableLedgerError, match=str(path)) as refused:
        read_gate_changes(path, INVENTORY)

    assert "; " in str(refused.value)


def test_a_ledger_with_no_gate_changes_section_is_refused_naming_it(tmp_path):
    path = tmp_path / "ledger.md"
    path.write_text("# A ledger\n\n## Iterations\n")

    with pytest.raises(UnreadableLedgerError, match=str(path)) as refused:
        read_gate_changes(path, INVENTORY)

    assert "## Gate changes" in str(refused.value)
    assert "; " in str(refused.value)
