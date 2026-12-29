import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from tasks.shared.baseline_coverage.ledger_entries import (
    EntryReading,
    InventoryHoldings,
    MalformedLedgerEntry,
    entries_of,
    entry_lines,
    section_body,
)
from tasks.shared.baseline_coverage.named_commits import (
    FromRecord,
    NamedCommit,
    OrdinaryChange,
)
from tasks.shared.ci_timing.api_resources import COMMIT_SHA_PATTERN
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineInventory,
    CommitSha,
    TestReference,
)

ORDINARY_CHANGES: Final = "Ordinary removals and renames"
COMMIT: Final = "Commit"
REFERENCES_REMOVED: Final = "Baseline references removed"
REFERENCES_RENAMED: Final = "Baseline references renamed"

_SHORTEST_HEADING_PREFIX: Final = 12
_HEADING_PREFIX = re.compile(r"[0-9a-f]+")


@dataclass(frozen=True, slots=True)
class OrdinaryChangeRecord:
    entry: str
    commit: CommitSha
    removed: tuple[TestReference, ...]
    renamed: tuple[TestReference, ...]

    def named_commits(self) -> tuple[NamedCommit, ...]:
        return tuple(
            NamedCommit(kind, reference, self.commit, FromRecord(self.entry))
            for kind, references in (
                (OrdinaryChange.REMOVED, self.removed),
                (OrdinaryChange.RENAMED, self.renamed),
            )
            for reference in references
        )


def _reference(
    item: str, baseline: InventoryHoldings, entry: str
) -> TestReference:
    del entry
    return baseline.reference(item)


def _commit_problem(entry: str, commit: str) -> str | None:
    if not re.fullmatch(COMMIT_SHA_PATTERN, commit):
        return (
            f"{commit!r} is no full commit SHA; write the full 40-character "
            f"lower-case SHA of the commit that removed or renamed the "
            f"references"
        )
    named = _HEADING_PREFIX.match(entry)
    prefix = named[0] if named else ""
    if len(prefix) < _SHORTEST_HEADING_PREFIX or not commit.startswith(prefix):
        return (
            f"the heading does not name {commit}; begin it with at least the "
            f"first {_SHORTEST_HEADING_PREFIX} characters of the commit, then "
            f"a colon and the commit's subject"
        )
    return None


@dataclass(slots=True)
class _RecordsReading:
    baseline: InventoryHoldings
    recorded_in: dict[TestReference, str]
    malformed: list[MalformedLedgerEntry]

    def record(self, entry: str, body: str) -> OrdinaryChangeRecord | None:
        lines = entry_lines(body)
        reading = EntryReading(
            ORDINARY_CHANGES, entry, lines.fields, self.baseline, self.malformed
        )
        for text in lines.outside:
            reading.report_outside(text)
        commit = lines.fields.get(COMMIT)
        if commit is None:
            reading.require(COMMIT)
            return None
        if (problem := _commit_problem(entry, commit.text)) is not None:
            reading.report(COMMIT, problem)
            return None
        return OrdinaryChangeRecord(
            entry=entry,
            commit=commit.text,
            removed=self._first_recordings(reading, REFERENCES_REMOVED),
            renamed=self._first_recordings(reading, REFERENCES_RENAMED),
        )

    def _first_recordings(
        self, reading: EntryReading[InventoryHoldings], name: str
    ) -> tuple[TestReference, ...]:
        first: list[TestReference] = []
        for reference in reading.items(name, _reference):
            if (earlier := self.recorded_in.get(reference)) is not None:
                reading.report(
                    name,
                    f"`{reference.text}` is already recorded in {earlier!r}; "
                    f"record each reference once",
                )
                continue
            self.recorded_in[reference] = reading.entry
            first.append(reference)
        return tuple(first)


def parse_ordinary_change_records(
    text: str, inventory: BaselineInventory, *, source: Path
) -> tuple[tuple[OrdinaryChangeRecord, ...], tuple[MalformedLedgerEntry, ...]]:
    reading = _RecordsReading(InventoryHoldings.of(inventory), {}, [])
    records = tuple(
        record
        for entry, body in entries_of(
            section_body(text, ORDINARY_CHANGES, source)
        )
        if (record := reading.record(entry, body)) is not None
    )
    return records, tuple(reading.malformed)
