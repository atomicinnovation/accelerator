"""Find the declarations in the files a pull request changes.

A stdlib heuristic, not a parser: each language's declarations are matched
line by line, outside its strings and comments, and a declaration's block
ends at its matching brace or, in Python, before the first line indented no
deeper than its `def`.
"""

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True)
class Declaration:
    line: int
    end: int
    kind: str
    name: str
    qualifier: str


@dataclass(frozen=True)
class Quote:
    opens: str
    closes: str
    spans_lines: bool
    escapes: bool


def one_line(mark: str) -> Quote:
    return Quote(mark, mark, spans_lines=False, escapes=True)


def many_lines(mark: str) -> Quote:
    return Quote(mark, mark, spans_lines=True, escapes=True)


def many_lines_raw(mark: str) -> Quote:
    return Quote(mark, mark, spans_lines=True, escapes=False)


@dataclass(frozen=True)
class Lexicon:
    line_comments: tuple[str, ...]
    block_comments: tuple[tuple[str, str], ...]
    quotes: tuple[Quote, ...]
    raw_strings: bool = False
    char_literals: bool = False
    comments_start_words: bool = False

    def as_json(self) -> dict:
        return {
            "lineComments": list(self.line_comments),
            "blockComments": [list(pair) for pair in self.block_comments],
            "quotes": [
                [q.opens, q.closes, q.spans_lines, q.escapes]
                for q in self.quotes
            ],
            "rawStrings": self.raw_strings,
            "charLiterals": self.char_literals,
            "commentsStartWords": self.comments_start_words,
        }


Blocks = Callable[[list[str], int], int]


@dataclass(frozen=True)
class Language:
    name: str
    suffixes: tuple[str, ...]
    lexicon: Lexicon
    declarations: tuple[tuple[re.Pattern, str], ...]
    qualifiers: tuple[re.Pattern, ...]
    tests: tuple[re.Pattern, ...]
    blocks: Blocks


RAW_STRING = re.compile(r'(?<![\w])b?r(#*)"')
TEXT = re.compile(r"[^\n]")


def blanked(text: str) -> str:
    return TEXT.sub(" ", text)


def openers(lexicon: Lexicon) -> re.Pattern:
    starts = [
        *(opens for opens, _ in lexicon.block_comments),
        *lexicon.line_comments,
        *(quote.opens for quote in lexicon.quotes),
        *(["'"] if lexicon.char_literals else []),
    ]
    alternatives = [re.escape(s) for s in sorted(starts, key=len, reverse=True)]
    if lexicon.raw_strings:
        alternatives.insert(0, RAW_STRING.pattern)
    return re.compile("|".join(alternatives))


def quoted_end(text: str, start: int, quote: Quote) -> int:
    at = start + len(quote.opens)
    while at < len(text):
        if quote.escapes and text[at] == "\\":
            at += 2
        elif text.startswith(quote.closes, at):
            return at + len(quote.closes)
        elif text[at] == "\n" and not quote.spans_lines:
            return at
        else:
            at += 1
    return len(text)


def until(text: str, closes: str, start: int) -> int:
    found = text.find(closes, start)
    return len(text) if found < 0 else found + len(closes)


def char_literal_end(text: str, start: int) -> int | None:
    if text.startswith("\\", start + 1):
        found = text.find("'", start + 3)
        return None if found < 0 else found + 1
    return start + 3 if text.startswith("'", start + 2) else None


def masked_end(
    text: str, start: int, opener: str, lexicon: Lexicon
) -> int | None:
    if lexicon.raw_strings and (raw := RAW_STRING.match(text, start)):
        return until(text, '"' + raw.group(1), raw.end())
    for opens, closes in lexicon.block_comments:
        if opener == opens:
            return until(text, closes, start + len(opens))
    if opener in lexicon.line_comments:
        word_start = start == 0 or text[start - 1] in " \t\n"
        if lexicon.comments_start_words and not word_start:
            return None
        found = text.find("\n", start)
        return len(text) if found < 0 else found
    if lexicon.char_literals and opener == "'":
        return char_literal_end(text, start)
    quote = next(q for q in lexicon.quotes if q.opens == opener)
    return quoted_end(text, start, quote)


def code_of(lines: list[str], lexicon: Lexicon) -> list[str]:
    """Return the lines with their strings and comments blanked out."""
    text = "\n".join(lines)
    starts = openers(lexicon)
    code: list[str] = []
    at = 0
    while (found := starts.search(text, at)) is not None:
        end = masked_end(text, found.start(), found.group(), lexicon)
        if end is None:
            code.append(text[at : found.start() + 1])
            at = found.start() + 1
            continue
        code.append(text[at : found.start()])
        code.append(blanked(text[found.start() : end]))
        at = end
    code.append(text[at:])
    return "".join(code).split("\n")


CONTINUES = re.compile(r"^\s*(?:[)\]{>=+|&.]|where\b|->)")
OPENING = {"(": 1, "[": 1, ")": -1, "]": -1}


def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip())


def body_start(code: list[str], start: int) -> tuple[int, int] | None:
    nesting = 0
    for number in range(start, len(code)):
        line = code[number]
        if number > start and line.strip() and nesting == 0:
            ends_statement = not CONTINUES.match(line)
            if ends_statement and indent_of(line) <= indent_of(code[start]):
                return None
        for column, char in enumerate(line):
            nesting += OPENING.get(char, 0)
            if nesting == 0 and char == "{":
                return number, column
            if nesting == 0 and char == ";":
                return None
    return None


def brace_block_end(code: list[str], start: int) -> int:
    opened = body_start(code, start)
    if opened is None:
        return start
    number, column = opened
    depth = 0
    for at in range(number, len(code)):
        for char in code[at][column if at == number else 0 :]:
            depth += {"{": 1, "}": -1}.get(char, 0)
            if depth == 0:
                return at
    return start


BRACKETS = {**OPENING, "{": 1, "}": -1}


def header_end(code: list[str], start: int) -> tuple[int, bool]:
    nesting = 0
    for number in range(start, len(code)):
        line = code[number]
        for column, char in enumerate(line):
            nesting += BRACKETS.get(char, 0)
            if nesting == 0 and char == ":":
                return number, bool(line[column + 1 :].strip())
        if nesting == 0:
            break
    return start, True


def indented_block_end(code: list[str], start: int) -> int:
    header, inline_body = header_end(code, start)
    if inline_body:
        return header
    margin = indent_of(code[start])
    end = header
    for number in range(header + 1, len(code)):
        line = code[number]
        if not line.strip():
            continue
        if indent_of(line) <= margin:
            break
        end = number
    return end


OPTIONAL_VISIBILITY = r"^\s*(?:pub(?:\([^)]*\))?\s+)?"
RUST_FUNCTION = re.compile(
    OPTIONAL_VISIBILITY
    + r'(?:(?:const|async|unsafe|extern(?:\s+"[^"]*")?)\s+)*fn\s+(?P<name>\w+)'
)
RUST = Language(
    name="rust",
    suffixes=(".rs",),
    lexicon=Lexicon(
        line_comments=("//",),
        block_comments=(("/*", "*/"),),
        quotes=(many_lines('"'),),
        raw_strings=True,
        char_literals=True,
    ),
    declarations=(
        (RUST_FUNCTION, "function"),
        (
            re.compile(
                OPTIONAL_VISIBILITY
                + r"(?:struct|enum|union|type)\s+(?P<name>\w+)"
            ),
            "type",
        ),
        (
            re.compile(
                OPTIONAL_VISIBILITY + r"(?:unsafe\s+)?trait\s+(?P<name>\w+)"
            ),
            "trait",
        ),
        (
            re.compile(
                OPTIONAL_VISIBILITY
                + r"(?:const|static)\s+(?:mut\s+)?(?P<name>\w+)\s*:"
            ),
            "constant",
        ),
        (
            re.compile(OPTIONAL_VISIBILITY + r"mod\s+(?P<name>\w+)"),
            "module",
        ),
        (re.compile(r"^\s*macro_rules!\s*(?P<name>\w+)"), "macro"),
    ),
    qualifiers=(
        re.compile(
            r"^\s*(?:unsafe\s+)?impl\b(?:\s*<.*?>)?\s+(?:.*?\bfor\s+)?"
            r"&?(?:\w+::)*(?P<name>\w+)"
        ),
        re.compile(
            OPTIONAL_VISIBILITY + r"(?:unsafe\s+)?trait\s+(?P<name>\w+)"
        ),
    ),
    tests=(re.compile(r"^\s*#\[(?:(?:\w+::)*test|rstest)\b"),),
    blocks=brace_block_end,
)

PYTHON = Language(
    name="python",
    suffixes=(".py",),
    lexicon=Lexicon(
        line_comments=("#",),
        block_comments=(),
        quotes=(
            many_lines('"""'),
            many_lines("'''"),
            one_line('"'),
            one_line("'"),
        ),
    ),
    declarations=(
        (re.compile(r"^\s*(?:async\s+)?def\s+(?P<name>test_\w*)"), "test"),
        (re.compile(r"^\s*(?:async\s+)?def\s+(?P<name>\w+)"), "function"),
        (re.compile(r"^\s*class\s+(?P<name>\w+)"), "class"),
        (
            re.compile(r"^(?P<name>[A-Z][A-Z0-9_]*)\s*(?::[^=]*)?=(?!=)"),
            "constant",
        ),
    ),
    qualifiers=(re.compile(r"^\s*class\s+(?P<name>\w+)"),),
    tests=(),
    blocks=indented_block_end,
)

SCRIPT_START = r"^\s*(?:export\s+)?(?:default\s+)?"
SCRIPT = Language(
    name="script",
    suffixes=(".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts", ".cts"),
    lexicon=Lexicon(
        line_comments=("//",),
        block_comments=(("/*", "*/"),),
        quotes=(
            many_lines("`"),
            one_line('"'),
            one_line("'"),
        ),
    ),
    declarations=(
        (
            re.compile(
                r"^\s*(?:test|it)(?:\.\w+)?\s*\(\s*"
                r"(?P<quote>['\"`])(?P<name>(?:(?!(?P=quote)).)+)(?P=quote)"
            ),
            "test",
        ),
        (
            re.compile(
                SCRIPT_START + r"(?:async\s+)?function\s*\*?\s*(?P<name>\w+)"
            ),
            "function",
        ),
        (
            re.compile(SCRIPT_START + r"(?:abstract\s+)?class\s+(?P<name>\w+)"),
            "class",
        ),
        (
            re.compile(
                SCRIPT_START
                + r"(?:const|let|var)\s+(?P<name>\w+)\s*(?::[^=]*)?=\s*"
                r"(?:async\s+)?(?:function\b|\(|\w+\s*=>)"
            ),
            "function",
        ),
        (
            re.compile(
                SCRIPT_START + r"(?:declare\s+)?(?:interface|type|enum)\s+"
                r"(?P<name>\w+)"
            ),
            "type",
        ),
    ),
    qualifiers=(
        re.compile(SCRIPT_START + r"(?:abstract\s+)?class\s+(?P<name>\w+)"),
    ),
    tests=(),
    blocks=brace_block_end,
)

GO = Language(
    name="go",
    suffixes=(".go",),
    lexicon=Lexicon(
        line_comments=("//",),
        block_comments=(("/*", "*/"),),
        quotes=(
            many_lines_raw("`"),
            one_line('"'),
            one_line("'"),
        ),
    ),
    declarations=(
        (
            re.compile(
                r"^func\s+(?P<name>Test\w*)\s*\(\s*\w+\s+\*testing\.T\b"
            ),
            "test",
        ),
        (
            re.compile(
                r"^func\s+\(\s*(?:\w+\s+)?\*?\s*(?P<qualifier>\w+)[^)]*\)\s*"
                r"(?P<name>\w+)"
            ),
            "function",
        ),
        (re.compile(r"^func\s+(?P<name>\w+)"), "function"),
        (re.compile(r"^type\s+(?P<name>\w+)\s+interface\b"), "trait"),
        (re.compile(r"^type\s+(?P<name>\w+)"), "type"),
        (re.compile(r"^(?:const|var)\s+(?P<name>\w+)"), "constant"),
    ),
    qualifiers=(),
    tests=(),
    blocks=brace_block_end,
)

SHELL = Language(
    name="shell",
    suffixes=(".sh", ".bash"),
    lexicon=Lexicon(
        line_comments=("#",),
        block_comments=(),
        quotes=(many_lines('"'), many_lines_raw("'")),
        comments_start_words=True,
    ),
    declarations=(
        (re.compile(r"^\s*function\s+(?P<name>[\w-]+)"), "function"),
        (re.compile(r"^\s*(?P<name>[A-Za-z_][\w-]*)\s*\(\s*\)"), "function"),
    ),
    qualifiers=(),
    tests=(),
    blocks=brace_block_end,
)

LANGUAGES = (RUST, PYTHON, SCRIPT, GO, SHELL)


def language_of(path: str) -> Language | None:
    suffix = PurePosixPath(path).suffix
    return next((lang for lang in LANGUAGES if suffix in lang.suffixes), None)


def starts_in_code(line: str, code: str) -> bool:
    stripped = line.lstrip()
    return bool(stripped) and code[len(line) - len(stripped)] != " "


def declared_at(
    language: Language, line: str
) -> tuple[re.Match, str] | tuple[None, None]:
    for pattern, kind in language.declarations:
        if found := pattern.match(line):
            return found, kind
    return None, None


def marked_as_test(
    language: Language, lines: list[str], code: list[str], number: int
) -> bool:
    above = number - 1
    while language.tests and above >= 0:
        attribute = code[above].strip()
        if attribute and not attribute.startswith("#["):
            return False
        if not lines[above].strip():
            return False
        if any(test.match(lines[above]) for test in language.tests):
            return True
        above -= 1
    return False


def qualifying_blocks(
    language: Language, lines: list[str], code: list[str]
) -> Iterator[tuple[int, int, str]]:
    for number, line in enumerate(lines):
        if not starts_in_code(line, code[number]):
            continue
        for pattern in language.qualifiers:
            if found := pattern.match(line):
                yield number, language.blocks(code, number), found["name"]
                break


def qualifier_at(blocks: list[tuple[int, int, str]], number: int) -> str:
    enclosing = [
        (start, name) for start, end, name in blocks if start < number <= end
    ]
    return max(enclosing)[1] if enclosing else ""


def declarations(path: str, lines: list[str]) -> list[Declaration]:
    language = language_of(path)
    if language is None:
        return []
    code = code_of(lines, language.lexicon)
    blocks = list(qualifying_blocks(language, lines, code))
    found = []
    for number, line in enumerate(lines):
        if not starts_in_code(line, code[number]):
            continue
        match, kind = declared_at(language, line)
        if match is None:
            continue
        if kind == "function" and marked_as_test(language, lines, code, number):
            kind = "test"
        groups = match.groupdict()
        found.append(
            Declaration(
                line=number + 1,
                end=language.blocks(code, number) + 1,
                kind=kind,
                name=match["name"],
                qualifier=groups.get("qualifier")
                or qualifier_at(blocks, number),
            )
        )
    return found


def impl_blocks(path: str, lines: list[str]) -> list[Declaration]:
    """Return the blocks that qualify what they hold but declare nothing."""
    language = language_of(path)
    if language is None:
        return []
    code = code_of(lines, language.lexicon)
    return [
        Declaration(start + 1, end + 1, "impl", name, "")
        for start, end, name in qualifying_blocks(language, lines, code)
        if declared_at(language, lines[start])[0] is None
    ]


def blocks_and_declarations(path: str, lines: list[str]) -> list[Declaration]:
    found = declarations(path, lines) + impl_blocks(path, lines)
    return sorted(found, key=lambda declaration: declaration.line)


def side_lines(entry: dict, dropped: str) -> list[str]:
    return [
        line[1:]
        for hunk in entry.get("hunks", [])
        for line in hunk["l"]
        if line[0] != dropped
    ]


def removed_lines(entry: dict) -> set[int]:
    removed = set()
    for hunk in entry.get("hunks", []):
        number = hunk["o"]
        for line in hunk["l"]:
            if line[0] == "-":
                removed.add(number)
            if line[0] != "+":
                number += 1
    return removed


def indexable(path: str, entry: dict) -> bool:
    whole = not entry.get("binary") and entry.get("full", True)
    return whole and language_of(path) is not None


def twin(declaration: Declaration) -> tuple[str, str, str]:
    return declaration.kind, declaration.name, declaration.qualifier


def base_worth_indexing(
    base: list[Declaration], head: list[Declaration], removed: set[int]
) -> list[Declaration]:
    kept_whole = set(map(twin, head))
    return [
        declaration
        for declaration in base
        if twin(declaration) not in kept_whole
        or any(declaration.line <= n <= declaration.end for n in removed)
    ]


def file_declarations(path: str, entry: dict) -> dict[str, list[Declaration]]:
    status = entry.get("status")
    head = (
        []
        if status == "deleted"
        else blocks_and_declarations(path, side_lines(entry, "-"))
    )
    base = (
        []
        if status == "added"
        else blocks_and_declarations(path, side_lines(entry, "+"))
    )
    return {
        "new": head,
        "old": base_worth_indexing(base, head, removed_lines(entry)),
    }


def index(diff: dict) -> dict:
    """Return the declarations of every changed file, on both sides.

    A base declaration is kept only where the head has no twin of it or it
    holds a removed line: elsewhere the head's twin answers for it.
    """
    files = [path for path, entry in diff.items() if indexable(path, entry)]
    rows = [
        [number, side, d.line, d.end, d.kind, d.name, d.qualifier]
        for number, path in enumerate(files)
        for side, found in file_declarations(path, diff[path]).items()
        for d in found
    ]
    return {
        "languages": {
            language.name: {
                "suffixes": list(language.suffixes),
                **language.lexicon.as_json(),
            }
            for language in LANGUAGES
        },
        "files": files,
        "declarations": rows,
        "outside": [],
        "dropped": {"outside": 0, "old": 0},
    }
