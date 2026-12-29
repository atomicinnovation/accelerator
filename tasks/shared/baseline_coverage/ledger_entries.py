import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from tasks.shared.baseline_coverage.errors import UnreadableLedgerError
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineInventory,
    TestReference,
)
from tasks.shared.ci_timing.errors import UnreadableTestReferenceError

FIELD_MISSING: Final = "field missing"
OUTSIDE_THE_FIELDS: Final = "text outside its fields"

_NEXT_SECTION: Final = "\n## "
_ENTRY_HEADING = re.compile(r"^#### (.+)$", re.MULTILINE)
_FIELD_LINE = re.compile(r"^- \*\*(?P<name>[^*]+)\*\*:(?P<text>.*)$")
_ITEM_LINE = re.compile(r"^  - (?P<item>.*)$")
_TOP_LEVEL_BULLET: Final = "- "
_NONE: Final = "none"


@dataclass(frozen=True, slots=True)
class MalformedLedgerEntry:
    section: str
    entry: str
    field: str
    problem: str


class UnreadableItemError(Exception):
    pass


def reference_written_as(text: str) -> TestReference:
    try:
        return TestReference.parse(text)
    except UnreadableTestReferenceError as error:
        raise UnreadableItemError(str(error)) from error


@dataclass(frozen=True, slots=True)
class InventoryHoldings:
    references: frozenset[TestReference]

    @classmethod
    def of(cls, inventory: BaselineInventory) -> InventoryHoldings:
        return cls(
            references=frozenset(s.reference for s in inventory.references())
        )

    def reference(self, text: str) -> TestReference:
        reference = reference_written_as(text)
        if reference not in self.references:
            raise UnreadableItemError(
                f"the baseline inventory holds no reference {text}; name one "
                f"of its references as its text form writes it"
            )
        return reference


@dataclass(slots=True)
class ItemLines:
    text: str
    continued: bool = False


@dataclass(slots=True)
class FieldLines:
    text: str
    items: list[ItemLines]


@dataclass(slots=True)
class EntryLines:
    fields: dict[str, FieldLines]
    outside: list[str]


def _is_unindented(line: str) -> bool:
    return not line[:1].isspace()


def entry_lines(body: str) -> EntryLines:
    entry = EntryLines({}, [])
    current: FieldLines | None = None
    after_blank = False
    for line in body.splitlines():
        if starts := _FIELD_LINE.match(line):
            current = entry.fields.setdefault(
                starts["name"], FieldLines(starts["text"].strip(), [])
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
            current.items.append(ItemLines(item["item"].strip()))
        elif current.items:
            current.items[-1].continued = True
        else:
            current.text = f"{current.text} {line.strip()}".strip()
    return entry


def shape_problem(lines: FieldLines) -> str | None:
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
class EntryReading[H]:
    section: str
    entry: str
    fields: dict[str, FieldLines]
    holdings: H
    malformed: list[MalformedLedgerEntry]

    def require(self, name: str) -> None:
        if name not in self.fields:
            self.report(name, FIELD_MISSING)

    def items[T](
        self, name: str, read: Callable[[str, H, str], T]
    ) -> tuple[T, ...]:
        lines = self.fields.get(name)
        if lines is None:
            self.report(name, FIELD_MISSING)
            return ()
        if (problem := shape_problem(lines)) is not None:
            self.report(name, problem)
        return tuple(
            item
            for each in lines.items
            if (item := self._item(name, each, read)) is not None
        )

    def _item[T](
        self,
        name: str,
        lines: ItemLines,
        read: Callable[[str, H, str], T],
    ) -> T | None:
        if lines.continued:
            self.report(
                name,
                f"`{lines.text}` continues onto the next line; write each "
                f"item on a single line, however long",
            )
            return None
        try:
            return read(lines.text, self.holdings, self.entry)
        except UnreadableItemError as error:
            self.report(name, f"`{lines.text}`: {error}")
            return None

    def report_outside(self, text: str) -> None:
        self.report(
            OUTSIDE_THE_FIELDS,
            f"`{text}` follows the entry's fields; move it above the first "
            f"field, or remove it",
        )

    def report(self, name: str, problem: str) -> None:
        self.malformed.append(
            MalformedLedgerEntry(self.section, self.entry, name, problem)
        )


def section_body(text: str, heading: str, source: Path) -> str:
    ledger = f"\n{text}"
    marker = f"\n## {heading}\n"
    start = ledger.find(marker)
    if start == -1:
        raise UnreadableLedgerError(
            f"{source} has no '## {heading}' section; restore the section "
            f"the experiment ledger's template gives, or name the ledger "
            f"with --ledger"
        )
    body = start + len(marker) - 1
    end = ledger.find(_NEXT_SECTION, body)
    return ledger[body : end if end != -1 else len(ledger)]


def entries_of(body: str) -> Iterator[tuple[str, str]]:
    parts = _ENTRY_HEADING.split(body)
    yield from zip(parts[1::2], parts[2::2], strict=True)
