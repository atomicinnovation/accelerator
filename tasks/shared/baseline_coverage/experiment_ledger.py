from dataclasses import dataclass, replace
from pathlib import Path

from tasks.shared.baseline_coverage.errors import UnreadableLedgerError
from tasks.shared.baseline_coverage.gate_changes import (
    GateChangeLedger,
    parse_gate_changes,
)
from tasks.shared.baseline_coverage.ledger_entries import MalformedLedgerEntry
from tasks.shared.baseline_coverage.named_commits import NamedCommit
from tasks.shared.baseline_coverage.ordinary_change_records import (
    ORDINARY_CHANGES,
    REFERENCES_REMOVED,
    REFERENCES_RENAMED,
    OrdinaryChangeRecord,
    parse_ordinary_change_records,
)
from tasks.shared.baseline_coverage.places import baseline_pipelines
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineInventory,
    TestReference,
)


@dataclass(frozen=True, slots=True)
class ExperimentLedger:
    gate_changes: GateChangeLedger
    ordinary_changes: tuple[OrdinaryChangeRecord, ...]
    malformed: tuple[MalformedLedgerEntry, ...]

    def recorded_commits(self) -> tuple[NamedCommit, ...]:
        return tuple(
            named
            for record in self.ordinary_changes
            for named in record.named_commits()
        )


@dataclass(frozen=True, slots=True)
class _GateChangeAccounting:
    gate_changes: GateChangeLedger
    inventory: BaselineInventory

    def entries_accounting_for(
        self, reference: TestReference
    ) -> tuple[str, ...]:
        items = (
            *self.gate_changes.removals_of(reference),
            *self.gate_changes.replacements_of(reference),
        )
        covered = frozenset().union(*(item.pipelines for item in items))
        ran_in = baseline_pipelines(reference, self.inventory)
        if not items or not ran_in <= covered:
            return ()
        return tuple(dict.fromkeys(item.entry for item in items))

    def records_beside_it(
        self,
        records: tuple[OrdinaryChangeRecord, ...],
        malformed: list[MalformedLedgerEntry],
    ) -> tuple[OrdinaryChangeRecord, ...]:
        return tuple(
            replace(
                record,
                removed=self._unaccounted(
                    record, REFERENCES_REMOVED, record.removed, malformed
                ),
                renamed=self._unaccounted(
                    record, REFERENCES_RENAMED, record.renamed, malformed
                ),
            )
            for record in records
        )

    def _unaccounted(
        self,
        record: OrdinaryChangeRecord,
        field: str,
        references: tuple[TestReference, ...],
        malformed: list[MalformedLedgerEntry],
    ) -> tuple[TestReference, ...]:
        unaccounted: list[TestReference] = []
        for reference in references:
            if entries := self.entries_accounting_for(reference):
                malformed.append(
                    MalformedLedgerEntry(
                        ORDINARY_CHANGES,
                        record.entry,
                        field,
                        f"`{reference.text}` is accounted for in every "
                        f"pipeline it ran in by the gate change "
                        f"{', '.join(map(repr, entries))}; record it in one "
                        f"place only",
                    )
                )
            else:
                unaccounted.append(reference)
        return tuple(unaccounted)


def parse_experiment_ledger(
    text: str, inventory: BaselineInventory, *, source: Path
) -> ExperimentLedger:
    gate_changes, gate_changes_malformed = parse_gate_changes(
        text, inventory, source=source
    )
    records, records_malformed = parse_ordinary_change_records(
        text, inventory, source=source
    )
    malformed = [*gate_changes_malformed, *records_malformed]
    ordinary_changes = _GateChangeAccounting(
        gate_changes, inventory
    ).records_beside_it(records, malformed)
    return ExperimentLedger(gate_changes, ordinary_changes, tuple(malformed))


def read_experiment_ledger(
    path: Path, inventory: BaselineInventory
) -> ExperimentLedger:
    try:
        text = path.read_text()
    except OSError as error:
        raise UnreadableLedgerError(
            f"{path} could not be read: {error.strerror}; name the experiment "
            f"ledger with --ledger"
        ) from error
    return parse_experiment_ledger(text, inventory, source=path)
