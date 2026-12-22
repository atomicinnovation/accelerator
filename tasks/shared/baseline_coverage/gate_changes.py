import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, unique
from pathlib import Path
from typing import Final
from urllib.parse import unquote

from tasks.shared.baseline_coverage.errors import UnreadableLedgerError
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
from tasks.shared.ci_timing.errors import (
    UnreadableCheckKeyError,
    UnreadableTestReferenceError,
)
from tasks.shared.ci_timing.record import OperatingSystem

LEDGER_FILE_NAME: Final = "PP-1014-experiment-ledger.md"

GATE: Final = "Gate"
REPLACED_BY: Final = "Replaced by"
REFERENCES_REMOVED: Final = "Baseline references removed"
REFERENCES_REPLACED: Final = "Baseline references replaced"
LANES_REMOVED: Final = "Lanes removed from a pipeline"
CHECKS_REMOVED: Final = "Baseline checks removed"
CHECKS_MOVED: Final = "Baseline checks moved"
FIELD_MISSING: Final = "field missing"
OUTSIDE_THE_FIELDS: Final = "text outside its fields"

_GATE_CHANGES: Final = "\n## Gate changes\n"
_NEXT_SECTION: Final = "\n## "
_ENTRY_HEADING = re.compile(r"^#### (.+)$", re.MULTILINE)
_FIELD_LINE = re.compile(r"^- \*\*(?P<name>[^*]+)\*\*:(?P<text>.*)$")
_ITEM_LINE = re.compile(r"^  - (?P<item>.*)$")
_TOP_LEVEL_BULLET: Final = "- "
_NONE: Final = "none"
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
class MalformedEntry:
    entry: str
    field: str
    problem: str


@dataclass(frozen=True, slots=True)
class GateChangeLedger:
    gate_changes: tuple[GateChange, ...]
    malformed: tuple[MalformedEntry, ...]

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


class _UnreadableItemError(Exception):
    pass


def _operating_system(text: str) -> OperatingSystem:
    try:
        return OperatingSystem(text)
    except ValueError as error:
        raise _UnreadableItemError(
            f"{text!r} is no operating system; write one of "
            f"{', '.join(OperatingSystem)}"
        ) from error


def _place(text: str) -> Place:
    try:
        return place_named(text)
    except NotAPlaceError as error:
        raise _UnreadableItemError(str(error)) from error


def _places(
    words: Sequence[str], everywhere: frozenset[Place]
) -> frozenset[Place]:
    scope = " ".join(words)
    if not scope:
        raise _UnreadableItemError(
            f"it has no scope; end it with {_EVERYWHERE}, or with in and the "
            f"places it applies to"
        )
    if scope == _EVERYWHERE:
        return everywhere
    if not scope.startswith(_IN):
        raise _UnreadableItemError(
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
        raise _UnreadableItemError(
            f"references and lanes run in pipelines only; write {_PIPELINES}"
        )
    return pipelines


def _test_reference(text: str) -> TestReference:
    try:
        return TestReference.parse(text)
    except UnreadableTestReferenceError as error:
        raise _UnreadableItemError(str(error)) from error


@dataclass(frozen=True, slots=True)
class _InventoryHoldings:
    references: frozenset[TestReference]
    lanes: frozenset[LaneKey]
    checks: Mapping[str, BaselineCheck]

    @classmethod
    def of(cls, inventory: BaselineInventory) -> _InventoryHoldings:
        return cls(
            references=frozenset(s.reference for s in inventory.references()),
            lanes=frozenset(lane.lane for lane in inventory.lanes),
            checks={check.key.text: check for check in inventory.checks},
        )

    def reference(self, text: str) -> TestReference:
        reference = _test_reference(text)
        if reference not in self.references:
            raise _UnreadableItemError(
                f"the baseline inventory holds no reference {text}; name one "
                f"of its references as its text form writes it"
            )
        return reference

    def lane(self, text: str) -> LaneKey:
        fields = text.split("|")
        if len(fields) != 2:
            raise _UnreadableItemError(
                f"{text!r} is no lane; write it as <leaf>|<os>"
            )
        written_leaf, os = fields
        leaf = unquote(written_leaf)
        canonical = f"{escaped_field(leaf)}|{os}"
        if canonical != text:
            raise _UnreadableItemError(f"write the lane as {canonical}")
        lane = LaneKey(leaf=leaf, os=_operating_system(os))
        if lane not in self.lanes:
            raise _UnreadableItemError(
                f"the baseline inventory holds no lane {text}; name one of "
                f"its lanes as <leaf>|<os>"
            )
        return lane

    def check(self, text: str) -> BaselineCheck:
        try:
            key = CheckKey.parse(text)
        except UnreadableCheckKeyError as error:
            raise _UnreadableItemError(str(error)) from error
        check = self.checks.get(key.text)
        if check is None:
            raise _UnreadableItemError(
                f"the baseline inventory holds no check {text}; name one of "
                f"its checks by its key text"
            )
        return check


def _reference_removal(
    item: str, baseline: _InventoryHoldings, entry: str
) -> ReferenceRemoval:
    reference, *scope = item.split(" ")
    return ReferenceRemoval(
        baseline.reference(reference), _pipelines(scope), entry
    )


def _reference_replacement(
    item: str, baseline: _InventoryHoldings, entry: str
) -> ReferenceReplacement:
    words = item.split(" ")
    if len(words) < 3 or words[1] != "by":
        raise _UnreadableItemError(
            "write it as <reference> by <replacement reference>, then its scope"
        )
    reference, _, replacement, *scope = words
    return ReferenceReplacement(
        baseline.reference(reference),
        _test_reference(replacement),
        _pipelines(scope),
        entry,
    )


def _lane_removal(
    item: str, baseline: _InventoryHoldings, entry: str
) -> LaneRemoval:
    words = item.split(" ")
    if len(words) < 2 or words[1] != "on":
        raise _UnreadableItemError(
            "write it as <leaf>|<os> on every run or on some runs, then its "
            "scope"
        )
    lane, _, *rest = words
    extent = " ".join(rest[:2])
    try:
        removed_on = LaneRemovalExtent(extent)
    except ValueError as error:
        raise _UnreadableItemError(
            f"it removes the lane on {extent!r}; write on every run or some "
            f"runs"
        ) from error
    return LaneRemoval(
        baseline.lane(lane), removed_on, _pipelines(rest[2:]), entry
    )


def _check_removal(
    item: str, baseline: _InventoryHoldings, entry: str
) -> CheckRemoval:
    key, *scope = item.split(" ")
    check = baseline.check(key)
    return CheckRemoval(
        check.key, _places(scope, baseline_places(check)), entry
    )


def _check_move(
    item: str, baseline: _InventoryHoldings, entry: str
) -> CheckMove:
    words = item.split(" ")
    if len(words) < 2 or words[1] != "to":
        raise _UnreadableItemError("write it as <check key> to <place> on <os>")
    destination, on, os = " ".join(words[2:]).rpartition(" on ")
    if not on:
        raise _UnreadableItemError(
            "it names no operating system; end it with on <os>"
        )
    return CheckMove(
        baseline.check(words[0]).key,
        _place(destination),
        _operating_system(os),
        entry,
    )


@dataclass(slots=True)
class _ItemLines:
    text: str
    continued: bool = False


@dataclass(slots=True)
class _FieldLines:
    text: str
    items: list[_ItemLines]


@dataclass(slots=True)
class _EntryLines:
    fields: dict[str, _FieldLines]
    outside: list[str]


def _is_unindented(line: str) -> bool:
    return not line[:1].isspace()


def _lines_of(body: str) -> _EntryLines:
    entry = _EntryLines({}, [])
    current: _FieldLines | None = None
    after_blank = False
    for line in body.splitlines():
        if starts := _FIELD_LINE.match(line):
            current = entry.fields.setdefault(
                starts["name"], _FieldLines(starts["text"].strip(), [])
            )
            after_blank = False
        elif line.startswith(_TOP_LEVEL_BULLET):
            current = None
        elif not line.strip():
            after_blank = True
        elif entry.fields and after_blank and _is_unindented(line):
            entry.outside.append(line.strip())
            current = None
        elif current is None:
            continue
        elif item := _ITEM_LINE.match(line):
            current.items.append(_ItemLines(item["item"].strip()))
        elif current.items:
            current.items[-1].continued = True
        else:
            current.text = f"{current.text} {line.strip()}".strip()
    return entry


def _shape_problem(lines: _FieldLines) -> str | None:
    if lines.text == _NONE and lines.items:
        return "it holds both none and items; remove none, or the items"
    if lines.text == _NONE:
        return None
    if lines.items and lines.text:
        return (
            f"it holds {lines.text!r} after its colon as well as items; "
            f"leave nothing after the colon when the field has items"
        )
    if lines.items:
        return None
    held = f"{lines.text!r}" if lines.text else "nothing"
    return (
        f"it holds {held}, which is neither items nor none; give one item a "
        f"line, or write none after the colon"
    )


@dataclass(slots=True)
class _EntryReading:
    entry: str
    fields: dict[str, _FieldLines]
    baseline: _InventoryHoldings
    malformed: list[MalformedEntry]

    def require(self, name: str) -> None:
        if name not in self.fields:
            self._malformed(name, FIELD_MISSING)

    def items[T](
        self, name: str, read: Callable[[str, _InventoryHoldings, str], T]
    ) -> tuple[T, ...]:
        lines = self.fields.get(name)
        if lines is None:
            self._malformed(name, FIELD_MISSING)
            return ()
        if (problem := _shape_problem(lines)) is not None:
            self._malformed(name, problem)
        return tuple(
            item
            for each in lines.items
            if (item := self._item(name, each, read)) is not None
        )

    def _item[T](
        self,
        name: str,
        lines: _ItemLines,
        read: Callable[[str, _InventoryHoldings, str], T],
    ) -> T | None:
        if lines.continued:
            self._malformed(
                name,
                f"`{lines.text}` continues onto the next line; write each "
                f"item on a single line, however long",
            )
            return None
        try:
            return read(lines.text, self.baseline, self.entry)
        except _UnreadableItemError as error:
            self._malformed(name, f"`{lines.text}`: {error}")
            return None

    def report_outside(self, text: str) -> None:
        self._malformed(
            OUTSIDE_THE_FIELDS,
            f"`{text}` follows the entry's fields; move it above the first "
            f"field, or remove it",
        )

    def _malformed(self, name: str, problem: str) -> None:
        self.malformed.append(MalformedEntry(self.entry, name, problem))


def _gate_change(
    entry: str,
    body: str,
    baseline: _InventoryHoldings,
    malformed: list[MalformedEntry],
) -> GateChange:
    lines = _lines_of(body)
    reading = _EntryReading(entry, lines.fields, baseline, malformed)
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


def _gate_changes_section(text: str, source: Path) -> str:
    ledger = f"\n{text}"
    start = ledger.find(_GATE_CHANGES)
    if start == -1:
        raise UnreadableLedgerError(
            f"{source} has no '## Gate changes' section; restore the section "
            f"the experiment ledger's template gives, or name the ledger "
            f"with --ledger"
        )
    body = start + len(_GATE_CHANGES) - 1
    end = ledger.find(_NEXT_SECTION, body)
    return ledger[body : end if end != -1 else len(ledger)]


def parse_gate_changes(
    text: str, inventory: BaselineInventory, *, source: Path
) -> GateChangeLedger:
    parts = _ENTRY_HEADING.split(_gate_changes_section(text, source))
    baseline = _InventoryHoldings.of(inventory)
    malformed: list[MalformedEntry] = []
    changes = tuple(
        _gate_change(entry, body, baseline, malformed)
        for entry, body in zip(parts[1::2], parts[2::2], strict=True)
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
