"""Find the families of near-identical tests a test passage holds.

Each case after the first is aligned against the first by its tokens. A
family is detected when every case is at least `DETECTED_LIKENESS` alike to
the first; a pass may declare a looser one, which holds when every case
shares at least `DECLARED_CALL_LIKENESS` of the first case's calls. A
declared family that does not hold is ignored.
"""

import re
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import pairwise

import symbols

DETECTED_LIKENESS = 0.7
DECLARED_CALL_LIKENESS = 0.6
MAX_TABLE_COLUMNS = 6
DETECTED = "detected"
DECLARED = "declared"
TESTS_PART = "tests"
NOTHING = "—"
HOLE = "…"
ADDED = "+ "
TOKEN = re.compile(r"[A-Za-z_]\w*|\d\w*(?:\.\d\w*)?|::|->|=>|\S")
IDENTIFIER = re.compile(r"[A-Za-z_]\w*")
MACRO_OPENERS = ("(", "[", "{")
KEYWORDS = frozenset(
    (
        "and",
        "assert",
        "await",
        "catch",
        "elif",
        "for",
        "function",
        "if",
        "in",
        "is",
        "match",
        "not",
        "or",
        "return",
        "switch",
        "typeof",
        "while",
        "with",
        "yield",
    )
)


@dataclass(frozen=True)
class Token:
    text: str
    line: int
    start: int
    end: int


@dataclass(frozen=True)
class Case:
    name: str
    line: int
    end: int
    tokens: tuple[Token, ...]
    source: tuple[str, ...]

    @property
    def texts(self) -> list[str]:
        return [token.text for token in self.tokens]

    def text_of(self, first: int, last: int) -> str:
        if first >= last:
            return ""
        opening, closing = self.tokens[first], self.tokens[last - 1]
        if opening.line == closing.line:
            return self.source[opening.line - 1][opening.start : closing.end]
        pieces = [self.source[opening.line - 1][opening.start :]]
        pieces += self.source[opening.line : closing.line - 1]
        pieces.append(self.source[closing.line - 1][: closing.end])
        return " ".join(piece.strip() for piece in pieces if piece.strip())


@dataclass(frozen=True)
class Family:
    kind: str
    cases: list[dict]
    table: dict | None


def is_comment(opener: str, lexicon: symbols.Lexicon) -> bool:
    return opener in lexicon.line_comments or any(
        opener == opens for opens, _ in lexicon.block_comments
    )


def masked_runs(
    text: str, lexicon: symbols.Lexicon
) -> Iterator[tuple[int, int, bool]]:
    openers = symbols.openers(lexicon)
    at = 0
    while (found := openers.search(text, at)) is not None:
        end = symbols.masked_end(text, found.start(), found.group(), lexicon)
        if end is None:
            at = found.start() + 1
            continue
        yield found.start(), end, is_comment(found.group(), lexicon)
        at = end


def code_pieces(text: str, start: int, end: int) -> Iterator[tuple[int, int]]:
    for found in TOKEN.finditer(text, start, end):
        yield found.start(), found.end()


def string_pieces(text: str, start: int, end: int) -> Iterator[tuple[int, int]]:
    at = start
    for piece in text[start:end].split("\n"):
        stripped = len(piece) - len(piece.lstrip())
        if piece.strip():
            yield at + stripped, at + len(piece.rstrip())
        at += len(piece) + 1


def pieces_of(text: str, lexicon: symbols.Lexicon) -> Iterator[tuple[int, int]]:
    at = 0
    for start, end, comment in masked_runs(text, lexicon):
        yield from code_pieces(text, at, start)
        if not comment:
            yield from string_pieces(text, start, end)
        at = end
    yield from code_pieces(text, at, len(text))


def tokens_of(
    lines: list[str], first: int, last: int, lexicon: symbols.Lexicon
) -> tuple[Token, ...]:
    """Lines are numbered from one, and `last` is included."""
    body = lines[first - 1 : last]
    text = "\n".join(body)
    line_starts = [0]
    for line in body[:-1]:
        line_starts.append(line_starts[-1] + len(line) + 1)
    tokens = []
    for start, end in pieces_of(text, lexicon):
        row = bisect_right(line_starts, start) - 1
        column = start - line_starts[row]
        tokens.append(
            Token(text[start:end], first + row, column, column + end - start)
        )
    return tuple(tokens)


def cases_in(passage: dict, lines: list[str], index: dict) -> list[Case]:
    path = passage.get("file")
    language = symbols.language_of(path or "")
    side = passage.get("side") or "new"
    if language is None or side != "new" or path not in index["files"]:
        return []
    number = index["files"].index(path)
    source = tuple(lines)
    return [
        Case(
            name,
            line,
            end,
            tokens_of(lines, line + 1, end, language.lexicon),
            source,
        )
        for file, side, line, end, kind, name, _ in index["declarations"]
        if file == number and side == "new" and kind == "test"
        if passage["start"] <= line <= passage["end"]
    ]


def ratio(one: list[str], other: list[str]) -> float:
    return SequenceMatcher(None, one, other, autojunk=False).ratio()


def likeness(first: Case, other: Case) -> float:
    return ratio(first.texts, other.texts)


def calls_of(case: Case) -> list[str]:
    texts = [*case.texts, "", ""]
    return [
        text
        for at, text in enumerate(case.texts)
        if IDENTIFIER.fullmatch(text)
        and text not in KEYWORDS
        and (
            texts[at + 1] == "("
            or (texts[at + 1] == "!" and texts[at + 2] in MACRO_OPENERS)
        )
    ]


def call_likeness(first: Case, other: Case) -> float:
    return ratio(calls_of(first), calls_of(other))


Opcode = tuple[str, int, int, int, int]


def line_starts(case: Case) -> list[int]:
    tokens = case.tokens
    return [
        at
        for at, token in enumerate(tokens)
        if at == 0 or tokens[at - 1].line != token.line
    ] + [len(tokens)]


def token_lines(case: Case, starts: list[int]) -> list[tuple[str, ...]]:
    texts = case.texts
    return [tuple(texts[a:b]) for a, b in pairwise(starts)]


def opcodes_within(
    first: Case, other: Case, i1: int, i2: int, j1: int, j2: int
) -> list[Opcode]:
    matcher = SequenceMatcher(
        None, first.texts[i1:i2], other.texts[j1:j2], autojunk=False
    )
    return [
        (tag, i1 + a1, i1 + a2, j1 + b1, j1 + b2)
        for tag, a1, a2, b1, b2 in matcher.get_opcodes()
    ]


def joined(opcodes: list[Opcode]) -> list[Opcode]:
    together: list[Opcode] = []
    for opcode in opcodes:
        if together and together[-1][0] == opcode[0]:
            tag, i1, _, j1, _ = together[-1]
            together[-1] = (tag, i1, opcode[2], j1, opcode[4])
        else:
            together.append(opcode)
    return together


def alignment(first: Case, other: Case) -> list[Opcode]:
    """Align whole lines first, then the tokens of the lines that differ."""
    mine, theirs = line_starts(first), line_starts(other)
    matcher = SequenceMatcher(
        None,
        token_lines(first, mine),
        token_lines(other, theirs),
        autojunk=False,
    )
    opcodes: list[Opcode] = []
    for tag, a1, a2, b1, b2 in matcher.get_opcodes():
        i1, i2, j1, j2 = mine[a1], mine[a2], theirs[b1], theirs[b2]
        if tag == "replace":
            opcodes += opcodes_within(first, other, i1, i2, j1, j2)
        else:
            opcodes.append((tag, i1, i2, j1, j2))
    return joined(opcodes)


def differences(first: Case, other: Case) -> list[list[int]]:
    """Return `[line, from, to]` for each line of each run that differs."""
    spans: list[list[int]] = []
    for tag, _, _, j1, j2 in alignment(first, other):
        if tag not in ("replace", "insert"):
            continue
        by_line: dict[int, list[int]] = {}
        for token in other.tokens[j1:j2]:
            span = by_line.setdefault(token.line, [token.line, token.start, 0])
            span[2] = token.end
        spans += by_line.values()
    return spans


@dataclass(frozen=True)
class Hole:
    start: int
    end: int
    lines: frozenset[int]
    marked: bool
    added_after: int | None = None

    @property
    def is_added_line(self) -> bool:
        return self.added_after is not None

    @property
    def is_empty(self) -> bool:
        return self.start == self.end


def starts_a_line(tokens: tuple[Token, ...], at: int) -> bool:
    return at in (0, len(tokens)) or tokens[at - 1].line != tokens[at].line


def hole_of(
    first: Case, other: Case, tag: str, i1: int, i2: int, j1: int
) -> Hole:
    tokens = first.tokens
    if tag != "insert":
        lines = frozenset(token.line for token in tokens[i1:i2])
        return Hole(i1, i2, lines, marked=tag == "replace")
    if starts_a_line(tokens, i1) and starts_a_line(other.tokens, j1):
        after = tokens[i1 - 1].line if i1 else first.line
        return Hole(i1, i1, frozenset(), marked=True, added_after=after)
    ending_a_line = starts_a_line(tokens, i1) and i1 > 0
    beside = tokens[i1 - 1] if ending_a_line else tokens[i1]
    return Hole(i1, i1, frozenset({beside.line}), marked=True)


def holes_of(first: Case, other: Case) -> list[Hole]:
    return [
        hole_of(first, other, tag, i1, i2, j1)
        for tag, i1, i2, j1, _ in alignment(first, other)
        if tag != "equal"
    ]


def within(added: Hole, hole: Hole) -> bool:
    return hole.start < added.start < hole.end


def same_place(one: Hole, other: Hole) -> bool:
    if one.is_added_line and other.is_added_line:
        return one.start == other.start
    if one.is_added_line:
        return within(one, other)
    if other.is_added_line:
        return within(other, one)
    return bool(one.lines & other.lines)


def overlaps(column: list[Hole], hole: Hole) -> bool:
    return any(same_place(each, hole) for each in column)


def merged(holes: list[Hole]) -> list[list[Hole]]:
    columns: list[list[Hole]] = []
    for hole in holes:
        joined = [column for column in columns if overlaps(column, hole)]
        rest = [column for column in columns if not overlaps(column, hole)]
        columns = [*rest, [hole, *(h for column in joined for h in column)]]
    return sorted(columns, key=column_place)


def inline(column: list[Hole]) -> list[Hole]:
    return [hole for hole in column if not hole.is_added_line]


def column_place(column: list[Hole]) -> tuple[int, int]:
    held = inline(column)
    if not held:
        return column[0].start, 0
    return min(hole.start for hole in held), 1


def span_of(column: list[Hole]) -> tuple[int, int]:
    held = inline(column)
    return min(h.start for h in held), max(h.end for h in held)


def start_in(opcodes: list, at: int, with_added: bool) -> int:
    for tag, i1, i2, j1, _ in opcodes:
        if tag == "insert" and i1 == at and with_added:
            return j1
        if i1 <= at < i2:
            return j1 + (at - i1) if tag == "equal" else j1
    return opcodes[-1][4]


def end_in(opcodes: list, at: int, with_added: bool) -> int:
    found = 0
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "insert" and i1 == at and with_added:
            return j2
        if i1 < at <= i2:
            found = j1 + (at - i1) if tag == "equal" else j2
    return found


def added_at(opcodes: list, at: int) -> tuple[int, int] | None:
    return next(
        (
            (j1, j2)
            for tag, i1, _, j1, j2 in opcodes
            if tag == "insert" and i1 == at
        ),
        None,
    )


def value_in(case: Case, opcodes: list | None, column: list[Hole]) -> str:
    if not inline(column):
        added = added_at(opcodes, column[0].start) if opcodes else None
        return case.text_of(*added) if added else NOTHING
    start, end = span_of(column)
    if opcodes is None:
        return case.text_of(start, end) or NOTHING
    zero_width = {h.start for h in inline(column) if h.is_empty}
    first = start_in(opcodes, start, start in zero_width)
    last = end_in(opcodes, end, end in zero_width)
    return case.text_of(first, last) or NOTHING


def cuts_on(first: Case, number: int, column: list[Hole]) -> list[list[int]]:
    tokens, line = first.tokens, first.source[number - 1]
    cuts = []
    for hole in inline(column):
        if not hole.marked:
            continue
        if hole.is_empty and number in hole.lines:
            beside = tokens[hole.start] if hole.start < len(tokens) else None
            on_this_line = beside is not None and beside.line == number
            at = beside.start if on_this_line else len(line.rstrip())
            cuts.append([at, at])
        mine = [t for t in tokens[hole.start : hole.end] if t.line == number]
        if mine:
            cuts.append([mine[0].start, mine[-1].end])
    return cuts


def without_overlaps(cuts: list[list[int]]) -> list[list[int]]:
    kept: list[list[int]] = []
    for start, end in sorted(cuts):
        if kept and start <= kept[-1][1]:
            kept[-1][1] = max(kept[-1][1], end)
        else:
            kept.append([start, end])
    return kept


def cut_line(first: Case, number: int, column: list[Hole]) -> str:
    text = first.source[number - 1]
    for start, end in reversed(
        without_overlaps(cuts_on(first, number, column))
    ):
        text = text[:start] + HOLE + text[end:]
    return text.strip()


def says_something(text: str) -> bool:
    return re.search(r"\w", text.replace(HOLE, "")) is not None


def line_before(first: Case, number: int) -> str:
    earlier = (line.strip() for line in reversed(first.source[: number - 1]))
    return next((line for line in earlier if line), "")


def heading_of(first: Case, column: list[Hole]) -> str:
    """Return the first case's line where the column is, holes as ellipses.

    A column over several lines is headed by its first line; a line with
    nothing left once its holes are cut is headed by the line before it.
    """
    if not inline(column):
        return ADDED + first.source[column[0].added_after - 1].strip()
    lines = set().union(*(hole.lines for hole in inline(column)))
    opening = min(lines)
    cut = cut_line(first, opening, column)
    if not says_something(cut):
        return f"{line_before(first, opening)} {HOLE}"
    if len(lines) > 1:
        return f"{first.source[opening - 1].strip()} {HOLE}"
    return cut


def table_of(cases: list[Case]) -> dict | None:
    first, *others = cases
    columns = merged(
        [hole for other in others for hole in holes_of(first, other)]
    )
    if len(columns) > MAX_TABLE_COLUMNS:
        return None
    aligned = [None, *(alignment(first, other) for other in others)]
    return {
        "columns": [heading_of(first, column) for column in columns],
        "rows": [
            {
                "name": case.name,
                "values": [
                    value_in(case, opcodes, column) for column in columns
                ],
            }
            for case, opcodes in zip(cases, aligned, strict=True)
        ],
    }


def described(first: Case, case: Case) -> dict:
    same = case is first
    return {
        "name": case.name,
        "line": case.line,
        "end": case.end,
        "likeness": 1.0 if same else round(likeness(first, case), 2),
        "differs": [] if same else differences(first, case),
    }


def is_alike(first: Case, other: Case) -> bool:
    return likeness(first, other) >= DETECTED_LIKENESS


def belongs(first: Case, other: Case) -> bool:
    shares_calls = call_likeness(first, other) >= DECLARED_CALL_LIKENESS
    return shares_calls or is_alike(first, other)


def is_declared(passage: dict) -> bool:
    return passage.get("family") is True


def family_of(passage: dict, lines: list[str], index: dict) -> Family | None:
    cases = cases_in(passage, lines, index)
    if len(cases) < 2:
        return None
    first, *others = cases
    if is_declared(passage):
        if any(not belongs(first, other) for other in others):
            return None
        kind = DECLARED
    elif all(is_alike(first, other) for other in others):
        kind = DETECTED
    else:
        return None
    return Family(
        kind, [described(first, case) for case in cases], table_of(cases)
    )


def family_problems(passage: dict) -> list[str]:
    if is_declared(passage) and passage.get("part") != TESTS_PART:
        return [f"passage {passage['id']}: family is only for test passages"]
    return []


def unverified_family(
    passage: dict, lines: list[str], index: dict
) -> list[str]:
    if not is_declared(passage) or passage.get("part") != TESTS_PART:
        return []
    name = f"passage {passage['id']}"
    cases = cases_in(passage, lines, index)
    if len(cases) < 2:
        tests = "test" if len(cases) == 1 else "tests"
        return [
            f"{name}: declared family holds {len(cases)} {tests}; drop family"
        ]
    first, *others = cases
    return [
        f"{name}: declared family: case {other.name} shares "
        f"{round(call_likeness(first, other) * 100)}% of the first case's "
        "calls; split it out or drop family"
        for other in others
        if not belongs(first, other)
    ]
