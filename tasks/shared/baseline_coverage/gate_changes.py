from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, unique
from pathlib import Path
from typing import Final
from urllib.parse import unquote

from tasks.shared.baseline_coverage.errors import UnreadableLedgerError
from tasks.shared.baseline_coverage.ledger_entries import (
    EntryReading,
    InventoryHoldings,
    MalformedLedgerEntry,
    UnreadableItemError,
    entries_of,
    entry_lines,
    reference_written_as,
    section_body,
)
from tasks.shared.baseline_coverage.places import (
    NotAPlaceError,
    Place,
    baseline_places,
    place_named,
)
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineCheck,
    BaselineInventory,
    CheckKey,
    LaneKey,
    Pipeline,
    TestReference,
    escaped_field,
)
from tasks.shared.ci_timing.errors import UnreadableCheckKeyError
from tasks.shared.ci_timing.record import OperatingSystem

LEDGER_FILE_NAME: Final = "PP-1014-experiment-ledger.md"

GATE: Final = "Gate"
REPLACED_BY: Final = "Replaced by"
REFERENCES_REMOVED: Final = "Baseline references removed"
REFERENCES_REPLACED: Final = "Baseline references replaced"
LANES_REMOVED: Final = "Lanes removed from a pipeline"
CHECKS_REMOVED: Final = "Baseline checks removed"
CHECKS_MOVED: Final = "Baseline checks moved"

GATE_CHANGES: Final = "Gate changes"
_EVERYWHERE: Final = "everywhere"
_IN: Final = "in "
_PLACE_SEPARATOR: Final = ", "
_PIPELINES: Final = " or ".join(Pipeline)


@dataclass(frozen=True, slots=True)
class ReferenceRemoval:
    reference: TestReference
    pipelines: frozenset[Pipeline]
    entry: str


@dataclass(frozen=True, slots=True)
class ReferenceReplacement:
    reference: TestReference
    replacement: TestReference
    pipelines: frozenset[Pipeline]
    entry: str


@unique
class LaneRemovalExtent(StrEnum):
    EVERY_RUN = "every run"
    SOME_RUNS = "some runs"


@dataclass(frozen=True, slots=True)
class LaneRemoval:
    lane: LaneKey
    extent: LaneRemovalExtent
    pipelines: frozenset[Pipeline]
    entry: str


@dataclass(frozen=True, slots=True)
class CheckRemoval:
    check: CheckKey
    places: frozenset[Place]
    entry: str


@dataclass(frozen=True, slots=True)
class CheckMove:
    check: CheckKey
    destination: Place
    os: OperatingSystem
    entry: str


@dataclass(frozen=True, slots=True)
class GateChange:
    entry: str
    reference_removals: tuple[ReferenceRemoval, ...]
    reference_replacements: tuple[ReferenceReplacement, ...]
    lane_removals: tuple[LaneRemoval, ...]
    check_removals: tuple[CheckRemoval, ...]
    check_moves: tuple[CheckMove, ...]


@dataclass(frozen=True, slots=True)
class GateChangeLedger:
    gate_changes: tuple[GateChange, ...]
    malformed: tuple[MalformedLedgerEntry, ...]

    def removals_of(
        self, reference: TestReference
    ) -> tuple[ReferenceRemoval, ...]:
        return tuple(
            removal
            for change in self.gate_changes
            for removal in change.reference_removals
            if removal.reference == reference
        )

    def replacements_of(
        self, reference: TestReference
    ) -> tuple[ReferenceReplacement, ...]:
        return tuple(
            replacement
            for replacement in self._replacements()
            if replacement.reference == reference
        )

    def replacements_into(
        self, lane: LaneKey, pipeline: Pipeline
    ) -> frozenset[TestReference]:
        return frozenset(
            each.replacement
            for each in self._replacements()
            if _lane_of(each.replacement) == lane and pipeline in each.pipelines
        )

    def lane_removals_of(
        self, lane: LaneKey, pipeline: Pipeline
    ) -> tuple[LaneRemoval, ...]:
        return tuple(
            removal
            for change in self.gate_changes
            for removal in change.lane_removals
            if removal.lane == lane and pipeline in removal.pipelines
        )

    def check_removals_of(self, check: CheckKey) -> tuple[CheckRemoval, ...]:
        return tuple(
            removal
            for change in self.gate_changes
            for removal in change.check_removals
            if removal.check == check
        )

    def moves_of(self, check: CheckKey) -> tuple[CheckMove, ...]:
        return tuple(
            move
            for change in self.gate_changes
            for move in change.check_moves
            if move.check == check
        )

    def _replacements(self) -> Iterator[ReferenceReplacement]:
        for change in self.gate_changes:
            yield from change.reference_replacements


def _lane_of(reference: TestReference) -> LaneKey:
    return LaneKey(leaf=reference.leaf, os=reference.os)


def _operating_system(text: str) -> OperatingSystem:
    try:
        return OperatingSystem(text)
    except ValueError as error:
        raise UnreadableItemError(
            f"{text!r} is no operating system; write one of "
            f"{', '.join(OperatingSystem)}"
        ) from error


def _place(text: str) -> Place:
    try:
        return place_named(text)
    except NotAPlaceError as error:
        raise UnreadableItemError(str(error)) from error


def _places(
    words: Sequence[str], everywhere: frozenset[Place]
) -> frozenset[Place]:
    scope = " ".join(words)
    if not scope:
        raise UnreadableItemError(
            f"it has no scope; end it with {_EVERYWHERE}, or with in and the "
            f"places it applies to"
        )
    if scope == _EVERYWHERE:
        return everywhere
    if not scope.startswith(_IN):
        raise UnreadableItemError(
            f"{scope!r} is no scope; write {_EVERYWHERE}, or in and the "
            f"places it applies to, separated by commas"
        )
    return frozenset(
        _place(place)
        for place in scope.removeprefix(_IN).split(_PLACE_SEPARATOR)
    )


def _pipelines(words: Sequence[str]) -> frozenset[Pipeline]:
    places = _places(words, frozenset(Pipeline))
    pipelines = frozenset(p for p in places if isinstance(p, Pipeline))
    if pipelines != places:
        raise UnreadableItemError(
            f"references and lanes run in pipelines only; write {_PIPELINES}"
        )
    return pipelines


@dataclass(frozen=True, slots=True)
class GateChangeHoldings:
    inventory: InventoryHoldings
    lanes: frozenset[LaneKey]
    checks: Mapping[str, BaselineCheck]

    @classmethod
    def of(cls, inventory: BaselineInventory) -> GateChangeHoldings:
        return cls(
            inventory=InventoryHoldings.of(inventory),
            lanes=frozenset(lane.lane for lane in inventory.lanes),
            checks={check.key.text: check for check in inventory.checks},
        )

    def reference(self, text: str) -> TestReference:
        return self.inventory.reference(text)

    def lane(self, text: str) -> LaneKey:
        fields = text.split("|")
        if len(fields) != 2:
            raise UnreadableItemError(
                f"{text!r} is no lane; write it as <leaf>|<os>"
            )
        written_leaf, os = fields
        leaf = unquote(written_leaf)
        canonical = f"{escaped_field(leaf)}|{os}"
        if canonical != text:
            raise UnreadableItemError(f"write the lane as {canonical}")
        lane = LaneKey(leaf=leaf, os=_operating_system(os))
        if lane not in self.lanes:
            raise UnreadableItemError(
                f"the baseline inventory holds no lane {text}; name one of "
                f"its lanes as <leaf>|<os>"
            )
        return lane

    def check(self, text: str) -> BaselineCheck:
        try:
            key = CheckKey.parse(text)
        except UnreadableCheckKeyError as error:
            raise UnreadableItemError(str(error)) from error
        check = self.checks.get(key.text)
        if check is None:
            raise UnreadableItemError(
                f"the baseline inventory holds no check {text}; name one of "
                f"its checks by its key text"
            )
        return check


def _reference_removal(
    item: str, baseline: GateChangeHoldings, entry: str
) -> ReferenceRemoval:
    reference, *scope = item.split(" ")
    return ReferenceRemoval(
        baseline.reference(reference), _pipelines(scope), entry
    )


def _reference_replacement(
    item: str, baseline: GateChangeHoldings, entry: str
) -> ReferenceReplacement:
    words = item.split(" ")
    if len(words) < 3 or words[1] != "by":
        raise UnreadableItemError(
            "write it as <reference> by <replacement reference>, then its scope"
        )
    reference, _, replacement, *scope = words
    return ReferenceReplacement(
        baseline.reference(reference),
        reference_written_as(replacement),
        _pipelines(scope),
        entry,
    )


def _lane_removal(
    item: str, baseline: GateChangeHoldings, entry: str
) -> LaneRemoval:
    words = item.split(" ")
    if len(words) < 2 or words[1] != "on":
        raise UnreadableItemError(
            "write it as <leaf>|<os> on every run or on some runs, then its "
            "scope"
        )
    lane, _, *rest = words
    extent = " ".join(rest[:2])
    try:
        removed_on = LaneRemovalExtent(extent)
    except ValueError as error:
        raise UnreadableItemError(
            f"it removes the lane on {extent!r}; write on every run or some "
            f"runs"
        ) from error
    return LaneRemoval(
        baseline.lane(lane), removed_on, _pipelines(rest[2:]), entry
    )


def _check_removal(
    item: str, baseline: GateChangeHoldings, entry: str
) -> CheckRemoval:
    key, *scope = item.split(" ")
    check = baseline.check(key)
    return CheckRemoval(
        check.key, _places(scope, baseline_places(check)), entry
    )


def _check_move(
    item: str, baseline: GateChangeHoldings, entry: str
) -> CheckMove:
    words = item.split(" ")
    if len(words) < 2 or words[1] != "to":
        raise UnreadableItemError("write it as <check key> to <place> on <os>")
    destination, on, os = " ".join(words[2:]).rpartition(" on ")
    if not on:
        raise UnreadableItemError(
            "it names no operating system; end it with on <os>"
        )
    return CheckMove(
        baseline.check(words[0]).key,
        _place(destination),
        _operating_system(os),
        entry,
    )


def _gate_change(
    entry: str,
    body: str,
    baseline: GateChangeHoldings,
    malformed: list[MalformedLedgerEntry],
) -> GateChange:
    lines = entry_lines(body)
    reading = EntryReading(
        GATE_CHANGES, entry, lines.fields, baseline, malformed
    )
    reading.require(GATE)
    reading.require(REPLACED_BY)
    for text in lines.outside:
        reading.report_outside(text)
    return GateChange(
        entry=entry,
        reference_removals=reading.items(
            REFERENCES_REMOVED, _reference_removal
        ),
        reference_replacements=reading.items(
            REFERENCES_REPLACED, _reference_replacement
        ),
        lane_removals=reading.items(LANES_REMOVED, _lane_removal),
        check_removals=reading.items(CHECKS_REMOVED, _check_removal),
        check_moves=reading.items(CHECKS_MOVED, _check_move),
    )


def parse_gate_changes(
    text: str, inventory: BaselineInventory, *, source: Path
) -> GateChangeLedger:
    baseline = GateChangeHoldings.of(inventory)
    malformed: list[MalformedLedgerEntry] = []
    changes = tuple(
        _gate_change(entry, body, baseline, malformed)
        for entry, body in entries_of(section_body(text, GATE_CHANGES, source))
    )
    return GateChangeLedger(changes, tuple(malformed))


def read_gate_changes(
    path: Path, inventory: BaselineInventory
) -> GateChangeLedger:
    try:
        text = path.read_text()
    except OSError as error:
        raise UnreadableLedgerError(
            f"{path} could not be read: {error.strerror}; name the experiment "
            f"ledger with --ledger"
        ) from error
    return parse_gate_changes(text, inventory, source=path)
