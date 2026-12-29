from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from tasks.shared.baseline_coverage.errors import UnreadableLedgerError
from tasks.shared.baseline_coverage.named_commits import (
    FromRecord,
    NamedCommit,
    OrdinaryChange,
)
from tasks.shared.baseline_coverage.ordinary_change_records import (
    OrdinaryChangeRecord,
    parse_ordinary_change_records,
)
from tests.unit.tasks.ledger_templates import ordinary_change_example_entry
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    MACOS,
    TASKS,
    UBUNTU,
    baseline_test,
    inventory,
    reference,
)

SECTION = "Ordinary removals and renames"
COMMIT = "Commit"
REMOVED = "Baseline references removed"
RENAMED = "Baseline references renamed"

ONE = "tests/unit/tasks/test_example.py::test_one"
TWO = "tests/unit/tasks/test_example.py::test_two"
ESCAPED = "tests/unit/tasks/test_example.py::test_escaped[a|b=c\nd]"

UBUNTU_ONE = f"{TASKS}|ubuntu|{ONE}"
MACOS_ONE = f"{TASKS}|macos|{ONE}"
UBUNTU_TWO = f"{TASKS}|ubuntu|{TWO}"
UBUNTU_ESCAPED = (
    f"{TASKS}|ubuntu|tests/unit/tasks/test_example.py::"
    f"test_escaped[a%7Cb=c%0Ad]"
)

SHA = "e94535710672" + "0" * 28
OTHER_SHA = "f62118f57738" + "1" * 28

INVENTORY = inventory(
    tests=[
        baseline_test(TASKS, ONE, UBUNTU, MACOS),
        baseline_test(TASKS, TWO, UBUNTU),
        baseline_test(TASKS, ESCAPED, UBUNTU),
    ]
)

type FieldValue = str | Sequence[str]


def _field(name: str, value: FieldValue) -> str:
    if isinstance(value, str):
        return f"- **{name}**:{' ' if value else ''}{value}\n"
    return f"- **{name}**:\n" + "".join(f"  - {item}\n" for item in value)


def heading_of(commit: str, subject: str = "Guard the gate's tools") -> str:
    return f"{commit[:12]}: {subject}"


def record(
    heading: str,
    fields: Mapping[str, FieldValue] = {},
    *,
    omit: Sequence[str] = (),
) -> str:
    values: dict[str, FieldValue] = {
        COMMIT: SHA,
        REMOVED: "none",
        RENAMED: "none",
        **fields,
    }
    body = "".join(
        _field(name, value)
        for name, value in values.items()
        if name not in omit
    )
    return f"#### {heading}\n\n{body}"


def ledger(*records: str) -> str:
    return (
        "# PP-1014 experiment ledger\n\n"
        "## Gate changes\n\n"
        "#### gate-a: a gate change\n\n"
        f"- **{REMOVED}**:\n"
        f"  - {UBUNTU_ONE} everywhere\n\n"
        f"## {SECTION}\n\n"
        + "\n".join(records)
        + "\n## Closures below target\n\n"
        "#### a stage: closed below target\n"
    )


def parsed(
    *records: str,
) -> tuple[tuple[OrdinaryChangeRecord, ...], tuple]:
    return parse_ordinary_change_records(
        ledger(*records), INVENTORY, source=Path("ledger.md")
    )


HEADING = heading_of(SHA)


def test_a_record_names_one_commit_for_each_reference_it_lists():
    (result,), malformed = parsed(
        record(
            HEADING,
            {REMOVED: [UBUNTU_ONE, MACOS_ONE], RENAMED: [UBUNTU_TWO]},
        )
    )

    assert malformed == ()
    assert result == OrdinaryChangeRecord(
        entry=HEADING,
        commit=SHA,
        removed=(reference(UBUNTU_ONE), reference(MACOS_ONE)),
        renamed=(reference(UBUNTU_TWO),),
    )
    assert [
        (named.kind, named.reference, named.commit, named.origin)
        for named in result.named_commits()
    ] == [
        (
            OrdinaryChange.REMOVED,
            reference(UBUNTU_ONE),
            SHA,
            FromRecord(HEADING),
        ),
        (
            OrdinaryChange.REMOVED,
            reference(MACOS_ONE),
            SHA,
            FromRecord(HEADING),
        ),
        (
            OrdinaryChange.RENAMED,
            reference(UBUNTU_TWO),
            SHA,
            FromRecord(HEADING),
        ),
    ]


def test_records_are_read_in_the_order_the_section_gives_them():
    records, malformed = parsed(
        record(HEADING, {REMOVED: [UBUNTU_ONE]}),
        record(
            heading_of(OTHER_SHA), {COMMIT: OTHER_SHA, RENAMED: [UBUNTU_TWO]}
        ),
    )

    assert malformed == ()
    assert [each.entry for each in records] == [HEADING, heading_of(OTHER_SHA)]


def test_a_section_with_no_records_names_no_commit():
    assert parsed() == ((), ())


def test_a_ledger_with_no_records_section_is_refused_naming_it():
    with pytest.raises(UnreadableLedgerError) as refused:
        parse_ordinary_change_records(
            "# A ledger\n\n## Gate changes\n",
            INVENTORY,
            source=Path("ledger.md"),
        )

    message = str(refused.value)
    assert "ledger.md" in message
    assert f"## {SECTION}" in message
    assert "restore the section" in message
    assert "--ledger" in message


WHOLE_RECORD_PROBLEMS = {
    "no commit": ({}, [COMMIT], "field missing"),
    "a short commit": ({COMMIT: SHA[:12]}, [], "full 40-character"),
    "an upper-case commit": ({COMMIT: SHA.upper()}, [], "full 40-character"),
    "a heading naming another commit": (
        {COMMIT: OTHER_SHA},
        [],
        "at least the first 12 characters",
    ),
}


@pytest.mark.parametrize(
    ("fields", "omit", "problem"),
    WHOLE_RECORD_PROBLEMS.values(),
    ids=WHOLE_RECORD_PROBLEMS,
)
def test_a_record_whose_commit_cannot_be_trusted_names_no_commit(
    fields, omit, problem
):
    records, malformed = parsed(
        record(HEADING, {REMOVED: [UBUNTU_ONE], **fields}, omit=omit)
    )

    assert records == ()
    (finding,) = malformed
    assert (finding.section, finding.entry, finding.field) == (
        SECTION,
        HEADING,
        COMMIT,
    )
    assert problem in finding.problem


@pytest.mark.parametrize("length", [12, 20, 40])
def test_a_heading_may_begin_with_any_prefix_of_twelve_or_more(length):
    records, malformed = parsed(
        record(f"{SHA[:length]}: a subject", {REMOVED: [UBUNTU_ONE]})
    )

    assert malformed == ()
    assert len(records) == 1


def test_a_heading_beginning_with_fewer_than_twelve_characters_is_malformed():
    records, malformed = parsed(
        record(f"{SHA[:11]}: a subject", {REMOVED: [UBUNTU_ONE]})
    )

    assert records == ()
    assert [finding.field for finding in malformed] == [COMMIT]


ITEM_PROBLEMS = {
    "a reference the inventory does not hold": (
        [f"{TASKS}|ubuntu|tests/gone.py::test_gone", UBUNTU_TWO],
        "holds no reference",
    ),
    "an unreadable reference": (
        [f"{TASKS}|ubuntu", UBUNTU_TWO],
        "not a test reference",
    ),
    "an item continued onto a second line": (
        f"\n  - {TASKS}|ubuntu|tests/unit/tasks/\n    test_example.py"
        f"\n  - {UBUNTU_TWO}",
        "single line",
    ),
}


@pytest.mark.parametrize(
    ("items", "problem"), ITEM_PROBLEMS.values(), ids=ITEM_PROBLEMS
)
def test_an_unreadable_item_is_malformed_and_the_others_still_apply(
    items, problem
):
    (result,), malformed = parsed(
        record(HEADING, {RENAMED: items, REMOVED: [UBUNTU_ONE]})
    )

    (finding,) = malformed
    assert (finding.section, finding.entry, finding.field) == (
        SECTION,
        HEADING,
        RENAMED,
    )
    assert problem in finding.problem
    assert result.removed == (reference(UBUNTU_ONE),)
    assert result.renamed == (reference(UBUNTU_TWO),)


@pytest.mark.parametrize(
    ("value", "problem"),
    [("", "neither items nor none"), ("the old ones", "the old ones")],
    ids=["nothing", "text"],
)
def test_a_field_that_is_neither_none_nor_items_is_malformed(value, problem):
    (result,), malformed = parsed(
        record(HEADING, {REMOVED: value, RENAMED: [UBUNTU_TWO]})
    )

    (finding,) = malformed
    assert (finding.field, problem in finding.problem) == (REMOVED, True)
    assert result.renamed == (reference(UBUNTU_TWO),)


def test_a_missing_list_field_is_malformed():
    (result,), malformed = parsed(
        record(HEADING, {REMOVED: [UBUNTU_ONE]}, omit=[RENAMED])
    )

    (finding,) = malformed
    assert (finding.field, finding.problem) == (RENAMED, "field missing")
    assert result.removed == (reference(UBUNTU_ONE),)


def test_text_after_a_records_fields_is_reported_as_outside_them():
    (result,), malformed = parsed(
        record(HEADING, {REMOVED: [UBUNTU_ONE]}) + "\nA stray note.\n"
    )

    (finding,) = malformed
    assert (finding.section, finding.entry, finding.field) == (
        SECTION,
        HEADING,
        "text outside its fields",
    )
    assert "`A stray note.`" in finding.problem
    assert result.removed == (reference(UBUNTU_ONE),)


def test_a_reference_recorded_in_two_records_is_malformed_where_it_repeats():
    other = heading_of(OTHER_SHA)
    (first, second), malformed = parsed(
        record(HEADING, {REMOVED: [UBUNTU_ONE]}),
        record(other, {COMMIT: OTHER_SHA, RENAMED: [UBUNTU_ONE, UBUNTU_TWO]}),
    )

    (finding,) = malformed
    assert (finding.entry, finding.field) == (other, RENAMED)
    assert UBUNTU_ONE in finding.problem
    assert HEADING in finding.problem
    assert first.removed == (reference(UBUNTU_ONE),)
    assert second.renamed == (reference(UBUNTU_TWO),)


def test_a_reference_recorded_twice_in_a_record_is_malformed_the_second_time():
    (result,), malformed = parsed(
        record(HEADING, {REMOVED: [UBUNTU_ONE], RENAMED: [UBUNTU_ONE]})
    )

    (finding,) = malformed
    assert (finding.entry, finding.field) == (HEADING, RENAMED)
    assert HEADING in finding.problem
    assert result.removed == (reference(UBUNTU_ONE),)
    assert result.renamed == ()


def test_a_reference_is_read_in_its_text_form():
    (result,), malformed = parsed(record(HEADING, {REMOVED: [UBUNTU_ESCAPED]}))

    assert malformed == ()
    (removed,) = result.removed
    assert removed.test.name == ESCAPED
    assert removed.text == UBUNTU_ESCAPED


def test_a_named_commit_from_a_record_makes_the_claim_an_argument_would():
    (result,), _ = parsed(record(HEADING, {REMOVED: [UBUNTU_ONE]}))

    assert result.named_commits() == (
        NamedCommit(OrdinaryChange.REMOVED, reference(UBUNTU_ONE), SHA),
    )


def test_the_templates_example_record_parses_with_no_malformed_entry():
    (result,), malformed = parse_ordinary_change_records(
        f"## {SECTION}\n\n{ordinary_change_example_entry(SHA)}\n## Next\n",
        INVENTORY,
        source=Path("ledger.md"),
    )

    assert malformed == ()
    assert result.removed
    assert result.renamed
