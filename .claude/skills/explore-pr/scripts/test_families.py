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
DETECTED = "detected"
DECLARED = "declared"
TESTS_PART = "tests"
BY_OUTCOME = "outcomes"
AS_SCENARIOS = "scenarios"
QUOTED = re.compile(r"`([^`]+)`")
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
    every_case: list[str]
    view: str | None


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


def spans_of(tokens: tuple[Token, ...] | list[Token]) -> list[list[int]]:
    by_line: dict[int, list[int]] = {}
    for token in tokens:
        span = by_line.setdefault(token.line, [token.line, token.start, 0])
        span[2] = token.end
    return list(by_line.values())


def differences(first: Case, other: Case) -> list[list[int]]:
    """Return `[line, from, to]` for each line of each run that differs."""
    spans: list[list[int]] = []
    for tag, _, _, j1, j2 in alignment(first, other):
        if tag in ("replace", "insert"):
            spans += spans_of(other.tokens[j1:j2])
    return spans


def differences_in_first(first: Case, other: Case) -> list[list[int]]:
    spans: list[list[int]] = []
    for tag, i1, i2, _, _ in alignment(first, other):
        if tag in ("replace", "delete"):
            spans += spans_of(first.tokens[i1:i2])
    return spans


def value_tokens(text: str) -> list[str]:
    return TOKEN.findall(text)


def fine_tokens(case: Case) -> list[Token]:
    return [
        Token(
            found.group(),
            token.line,
            token.start + found.start(),
            token.start + found.end(),
        )
        for token in case.tokens
        for found in TOKEN.finditer(token.text)
    ]


def found_at(case: Case, value: str) -> list[list[int]]:
    """Return the spans of each run of the case's tokens that spell `value`.

    Strings are split into tokens too, so a value is found inside a message
    as well as in code, but never as part of a longer token.
    """
    wanted = value_tokens(value)
    tokens = fine_tokens(case)
    texts = [token.text for token in tokens]
    width = len(wanted)
    spans: list[list[int]] = []
    if not width:
        return spans
    for at in range(len(texts) - width + 1):
        if texts[at : at + width] == wanted:
            spans += spans_of(tokens[at : at + width])
    return spans


def body_of(case: Case) -> range:
    return range(case.line + 1, case.end + 1)


def bounds(numbers: range) -> list[int]:
    return [numbers[0], numbers[-1]] if numbers else []


def runs_of(first: Case, other: Case) -> list[dict]:
    mine, theirs = body_of(first), body_of(other)
    matcher = SequenceMatcher(
        None,
        [first.source[n - 1].strip() for n in mine],
        [other.source[n - 1].strip() for n in theirs],
        autojunk=False,
    )
    return [
        {
            "kind": "same" if tag == "equal" else "differs",
            "lines": bounds(theirs[j1:j2]),
            "first": bounds(mine[i1:i2]),
        }
        for tag, i1, i2, j1, j2 in joined(matcher.get_opcodes())
    ]


def described(first: Case, case: Case, after: int) -> dict:
    if case is first:
        return {
            "name": case.name,
            "line": case.line,
            "end": case.end,
            "likeness": 1.0,
            "differs": [],
        }
    return {
        "name": case.name,
        "line": case.line,
        "end": case.end,
        "likeness": round(likeness(first, case), 2),
        "differs": differences(first, case),
        "head": [after + 1, case.line],
        "runs": runs_of(first, case),
        "firstDiffers": differences_in_first(first, case),
    }


def echoed_lines(cases: list[dict]) -> set[int]:
    echoed: set[int] = set()
    for case in cases[1:]:
        start, end = case["head"]
        echoed.update(range(start, end + 1))
        for run in case["runs"]:
            if run["kind"] == "same":
                echoed.update(range(run["lines"][0], run["lines"][1] + 1))
    return echoed


CONTINUING = frozenset(
    ("=", "(", "[", "{", ",", ".", "+", "-", "*", "/", "&&", "||")
)
BLOCK_OPENER = ":"
OPENERS = {")": "(", "]": "[", "}": "{"}


def depth_after(texts: list[str], depth: int) -> int | None:
    for text in texts:
        depth += text in OPENERS.values()
        depth -= text in OPENERS
        if depth < 0:
            return None
    return depth


def continues(texts: list[str]) -> bool:
    return texts[-1] in CONTINUING or texts[-1].endswith("\\")


def statements_of(case: Case) -> list[str]:
    statements, depth, open_line = [], 0, False
    for first, last in pairwise(line_starts(case)):
        texts = case.texts[first:last]
        after = depth_after(texts, depth)
        if after is None:
            return statements
        if (
            depth == 0
            and after == 0
            and not open_line
            and not continues(texts)
            and texts[-1] != BLOCK_OPENER
            and any(IDENTIFIER.search(text) for text in texts)
        ):
            line = case.tokens[first].line
            statements.append(case.source[line - 1].strip())
        depth, open_line = after, continues(texts)
    return statements


def statements_in_every_case(cases: list[Case]) -> list[str]:
    first, *others = cases
    held = [set(statements_of(other)) for other in others]
    return list(
        dict.fromkeys(
            statement
            for statement in statements_of(first)
            if all(statement in each for each in held)
        )
    )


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
    ends = [passage["start"] - 1, *(case.end for case in cases)]
    described_cases = [
        described(first, case, after)
        for case, after in zip(cases, ends, strict=False)
    ]
    summary = summary_of(passage)
    if summary is not None:
        for case, entry in zip(cases, described_cases, strict=True):
            entry["values"] = checked_values(case, summary_entry(summary, case))
    return Family(
        kind,
        described_cases,
        statements_in_every_case(cases),
        None if summary is None else view_of(summary),
    )


def summary_of(passage: dict) -> dict | None:
    summary = passage.get("familySummary")
    return summary if isinstance(summary, dict) else None


def summarised_cases(summary: dict) -> dict:
    cases = summary.get("byTest")
    return cases if isinstance(cases, dict) else {}


def summary_entry(summary: dict, case: Case) -> dict:
    entry = summarised_cases(summary).get(case.name)
    return entry if isinstance(entry, dict) else {}


def view_of(summary: dict) -> str:
    outcomes = {
        entry.get("outcome")
        for entry in summarised_cases(summary).values()
        if isinstance(entry, dict)
    }
    return BY_OUTCOME if len(outcomes) > 1 else AS_SCENARIOS


def quoted_in(entry: dict) -> list[str]:
    outcome = entry.get("outcome")
    texts = [entry.get("summary"), *(entry.get("cells") or [])]
    quoted = [
        value
        for text in texts
        if isinstance(text, str)
        for value in QUOTED.findall(text)
    ]
    outcomes = [outcome] if isinstance(outcome, str) and outcome else []
    return list(dict.fromkeys([*outcomes, *quoted]))


def checked_values(case: Case, entry: dict) -> list[dict]:
    return [
        {"text": value, "at": found_at(case, value)}
        for value in quoted_in(entry)
    ]


def cell_count_notes(name: str, summary: dict) -> list[str]:
    columns = summary.get("columns") or []
    width = len(columns)
    noun = "column" if width == 1 else "columns"
    return [
        f"{name}: familySummary: case {case} gives {len(cells)} cells for "
        f"{width} {noun}"
        for case, entry in summarised_cases(summary).items()
        if isinstance(entry, dict)
        and isinstance(cells := entry.get("cells"), list)
        and len(cells) != width
    ]


def summary_notes(passage: dict, lines: list[str], index: dict) -> list[str]:
    summary = summary_of(passage)
    if summary is None:
        return []
    name = f"passage {passage['id']}"
    family = family_of(passage, lines, index)
    if family is None:
        return [
            f"{name}: familySummary is only for a family of tests; it is not "
            "shown"
        ]
    names = {case["name"] for case in family.cases}
    strangers = [
        f"{name}: familySummary names {case}, which is not a case of its family"
        for case in summarised_cases(summary)
        if case not in names
    ]
    unfound = [
        f"{name}: familySummary: case {case['name']} quotes "
        f"`{value['text']}`, which its code does not hold"
        for case in family.cases
        for value in case["values"]
        if not value["at"]
    ]
    return strangers + cell_count_notes(name, summary) + unfound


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
