from collections.abc import Sequence
from pathlib import Path

import pytest

from tasks.shared.baseline_coverage.errors import UnreadableLedgerError
from tasks.shared.baseline_coverage.experiment_ledger import (
    parse_experiment_ledger,
    read_experiment_ledger,
)
from tasks.shared.baseline_coverage.named_commits import (
    NamedCommit,
    OrdinaryChange,
)
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    MACOS,
    TASKS,
    UBUNTU,
    baseline_test,
    inventory,
    lane_key,
    reference,
)

ONE = "tests/unit/tasks/test_example.py::test_one"
TWO = "tests/unit/tasks/test_example.py::test_two"
UBUNTU_ONE = f"{TASKS}|ubuntu|{ONE}"
MACOS_ONE = f"{TASKS}|macos|{ONE}"
UBUNTU_TWO = f"{TASKS}|ubuntu|{TWO}"

SHA = "e94535710672" + "0" * 28
RECORD = f"{SHA[:12]}: Remove the example tests"
GATE_CHANGE = "gate-a: drop the example tests"

INVENTORY = inventory(
    tests=[
        baseline_test(TASKS, ONE, UBUNTU, MACOS),
        baseline_test(TASKS, TWO, UBUNTU),
    ]
)


def _items(items: Sequence[str]) -> str:
    if not items:
        return " none\n"
    return "\n" + "".join(f"  - {item}\n" for item in items)


def gate_change(
    heading: str = GATE_CHANGE,
    *,
    removed: Sequence[str] = (),
    replaced: Sequence[str] = (),
    gate: str = "the gate",
) -> str:
    return (
        f"#### {heading}\n\n"
        f"- **Gate**: {gate}\n"
        "- **Replaced by**: nothing\n"
        f"- **Baseline references removed**:{_items(removed)}"
        f"- **Baseline references replaced**:{_items(replaced)}"
        "- **Lanes removed from a pipeline**: none\n"
        "- **Baseline checks removed**: none\n"
        "- **Baseline checks moved**: none\n"
    )


def ordinary_record(
    *,
    removed: Sequence[str] = (),
    renamed: Sequence[str] = (),
    commit: str = SHA,
) -> str:
    return (
        f"#### {RECORD}\n\n"
        f"- **Commit**: {commit}\n"
        f"- **Baseline references removed**:{_items(removed)}"
        f"- **Baseline references renamed**:{_items(renamed)}"
    )


def ledger(*, gate_changes: str = "", records: str = "") -> str:
    return (
        "# PP-1014 experiment ledger\n\n"
        "## Iterations\n\n"
        f"## Gate changes\n\n{gate_changes}\n"
        f"## Ordinary removals and renames\n\n{records}\n"
        "## Closures below target\n"
    )


def parsed(text: str, baseline=INVENTORY):
    return parse_experiment_ledger(text, baseline, source=Path("ledger.md"))


def test_both_sections_are_read_from_the_one_ledger():
    result = parsed(
        ledger(
            gate_changes=gate_change(removed=[f"{UBUNTU_TWO} everywhere"]),
            records=ordinary_record(removed=[UBUNTU_ONE]),
        )
    )

    assert result.malformed == ()
    assert [c.entry for c in result.gate_changes.gate_changes] == [GATE_CHANGE]
    assert [r.entry for r in result.ordinary_changes] == [RECORD]
    assert result.recorded_commits() == (
        NamedCommit(OrdinaryChange.REMOVED, reference(UBUNTU_ONE), SHA),
    )


def test_the_malformed_entries_of_both_sections_are_held_together():
    result = parsed(
        ledger(
            gate_changes=gate_change().replace("- **Gate**: the gate\n", ""),
            records=ordinary_record(commit="not-a-sha"),
        )
    )

    assert [
        (finding.section, finding.entry, finding.field)
        for finding in result.malformed
    ] == [
        ("Gate changes", GATE_CHANGE, "Gate"),
        ("Ordinary removals and renames", RECORD, "Commit"),
    ]
    assert result.recorded_commits() == ()


@pytest.mark.parametrize(
    "gate_item",
    [
        {"removed": [f"{UBUNTU_ONE} everywhere"]},
        {"replaced": [f"{UBUNTU_ONE} by {UBUNTU_TWO} everywhere"]},
        {
            "removed": [f"{UBUNTU_ONE} in pull request"],
            "replaced": [f"{UBUNTU_ONE} by {UBUNTU_TWO} in push to main"],
        },
    ],
    ids=["removed", "replaced", "removed in one, replaced in the other"],
)
def test_a_record_of_a_reference_a_gate_change_accounts_for_is_malformed(
    gate_item,
):
    result = parsed(
        ledger(
            gate_changes=gate_change(**gate_item),
            records=ordinary_record(removed=[UBUNTU_ONE], renamed=[UBUNTU_TWO]),
        )
    )

    (finding,) = result.malformed
    assert (finding.section, finding.entry, finding.field) == (
        "Ordinary removals and renames",
        RECORD,
        "Baseline references removed",
    )
    assert UBUNTU_ONE in finding.problem
    assert GATE_CHANGE in finding.problem
    assert result.recorded_commits() == (
        NamedCommit(OrdinaryChange.RENAMED, reference(UBUNTU_TWO), SHA),
    )
    (record,) = result.ordinary_changes
    assert record.removed == ()


def test_a_recorded_rename_a_gate_change_accounts_for_is_malformed():
    result = parsed(
        ledger(
            gate_changes=gate_change(removed=[f"{UBUNTU_TWO} everywhere"]),
            records=ordinary_record(removed=[UBUNTU_ONE], renamed=[UBUNTU_TWO]),
        )
    )

    (finding,) = result.malformed
    assert (finding.section, finding.entry, finding.field) == (
        "Ordinary removals and renames",
        RECORD,
        "Baseline references renamed",
    )
    assert UBUNTU_TWO in finding.problem
    assert result.recorded_commits() == (
        NamedCommit(OrdinaryChange.REMOVED, reference(UBUNTU_ONE), SHA),
    )
    (record,) = result.ordinary_changes
    assert record.renamed == ()


def test_a_gate_change_in_only_some_of_a_references_pipelines_leaves_it():
    result = parsed(
        ledger(
            gate_changes=gate_change(removed=[f"{UBUNTU_ONE} in pull request"]),
            records=ordinary_record(removed=[UBUNTU_ONE]),
        )
    )

    assert result.malformed == ()
    assert result.recorded_commits() == (
        NamedCommit(OrdinaryChange.REMOVED, reference(UBUNTU_ONE), SHA),
    )


def test_a_gate_change_covers_the_pipelines_the_reference_ran_in():
    pull_requests_only = inventory(
        tests=[baseline_test(TASKS, ONE, UBUNTU)],
        pipelines={Pipeline.PULL_REQUEST: [lane_key(TASKS, UBUNTU)]},
    )

    result = parsed(
        ledger(
            gate_changes=gate_change(removed=[f"{UBUNTU_ONE} in pull request"]),
            records=ordinary_record(removed=[UBUNTU_ONE]),
        ),
        pull_requests_only,
    )

    assert [finding.field for finding in result.malformed] == [
        "Baseline references removed"
    ]
    assert result.recorded_commits() == ()


def test_a_gate_change_on_the_other_os_leaves_the_record():
    result = parsed(
        ledger(
            gate_changes=gate_change(removed=[f"{MACOS_ONE} everywhere"]),
            records=ordinary_record(removed=[UBUNTU_ONE]),
        )
    )

    assert result.malformed == ()


def test_a_ledger_is_read_from_its_file(tmp_path):
    path = tmp_path / "ledger.md"
    path.write_text(ledger(records=ordinary_record(removed=[UBUNTU_ONE])))

    result = read_experiment_ledger(path, INVENTORY)

    assert [r.entry for r in result.ordinary_changes] == [RECORD]


def test_a_ledger_that_cannot_be_read_is_refused_naming_it(tmp_path):
    path = tmp_path / "ledger.md"

    with pytest.raises(UnreadableLedgerError, match=str(path)) as refused:
        read_experiment_ledger(path, INVENTORY)

    assert "--ledger" in str(refused.value)


@pytest.mark.parametrize(
    "section", ["Gate changes", "Ordinary removals and renames"]
)
def test_a_ledger_missing_either_section_is_refused_naming_it(section):
    text = ledger().replace(f"## {section}\n", "")

    with pytest.raises(UnreadableLedgerError) as refused:
        parsed(text)

    assert f"## {section}" in str(refused.value)
