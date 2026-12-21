"""Every figure of the CI pipeline speed research's reference-runs appendix is
claimed.

The appendix is tokenised mechanically: every number, every backticked cache
key fragment, a backticked ``full match`` flag and a table cell's ``yes`` or
``no``, in table cells, bullets and paragraphs alike. A number of ten or
more digits is a run or job ID, not a figure. Headings are titles.
"""

import re
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction

import pytest

from tasks.shared.ci_timing.accuracy import (
    REFERENCE_FIGURES_FILE,
    Allowance,
    CellClaim,
    LeftOut,
    Measured,
    PassageClaim,
    ReferenceFigure,
    Unmapped,
    load_reference_figures,
)
from tasks.shared.ci_timing.errors import UnreadableReferenceFiguresError
from tasks.shared.paths import REPO_ROOT

RESEARCH = (
    REPO_ROOT / "meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md"
)
APPENDIX_HEADING = "## Appendix: Reference runs"

NOT_FIGURES = {
    ("GitHub keeps a public repository's logs for 90 days", 0): "retention",
    ("GitHub keeps a public repository's logs for 90 days", 1): "year",
    ("GitHub keeps a public repository's logs for 90 days", 2): "year",
    ("Ten complete attempt-1 runs", 0): "attempt",
    ("the macOS re-runs 49655686661 (attempt 4)", 0): "attempt",
    ("the macOS re-runs 49655686661 (attempt 4)", 1): "attempt",
    ("The last 8 successful prereleases.", 0): "the table's rows",
    ("created from 16 September to 16 December 2026", 0): "date",
    ("created from 16 September to 16 December 2026", 1): "date",
    ("created from 16 September to 16 December 2026", 2): "year",
}

_BACKTICKED = re.compile(r"`([^`]*)`")
_CACHE_KEY_FRAGMENT = re.compile(r"[0-9a-f]{8}")
_FULL_MATCH = re.compile(r"full match: (?P<flag>true|false)")
_NUMBER = re.compile(
    r"(?<![A-Za-z0-9.])"
    r"(?:(?P<hours>\d+)h(?P<minutes>\d+)m"
    r"|(?P<grouped>\d{1,3}(?:,\d{3})+)"
    r"|(?P<plain>\d+(?:\.\d+)?))"
    r"(?![A-Za-z0-9])"
)
_IDENTIFIER_DIGITS = 10
_CELL_FLAG = re.compile(r"(?P<flag>yes|no)\b")


type TokenValue = Fraction | str | bool


@dataclass(frozen=True, slots=True)
class Token:
    text: str
    value: TokenValue


@dataclass(frozen=True, slots=True)
class Block:
    """A paragraph, bullet or table cell of the appendix, and its tokens."""

    text: str
    tokens: tuple[Token, ...]
    identifiers: tuple[int, ...]
    row: str | None = None
    column: str | None = None


def _number(match: re.Match[str]) -> Token:
    if match["hours"] is not None:
        minutes = int(match["hours"]) * 60 + int(match["minutes"])
        return Token(match[0], Fraction(minutes))
    if match["grouped"] is not None:
        return Token(match[0], Fraction(match["grouped"].replace(",", "")))
    return Token(match[0], Fraction(match["plain"]))


def _scan(text: str) -> tuple[list[Token], list[int]]:
    tokens: list[Token] = []
    identifiers: list[int] = []
    position = 0
    for backticked in [*_BACKTICKED.finditer(text), None]:
        end = len(text) if backticked is None else backticked.start()
        for number in _NUMBER.finditer(text, position, end):
            if number["plain"] and len(number["plain"]) >= _IDENTIFIER_DIGITS:
                identifiers.append(int(number["plain"]))
            else:
                tokens.append(_number(number))
        if backticked is None:
            break
        inside = backticked[1]
        if _CACHE_KEY_FRAGMENT.fullmatch(inside):
            tokens.append(Token(inside, inside))
        elif full_match := _FULL_MATCH.fullmatch(inside):
            tokens.append(Token(inside, full_match["flag"] == "true"))
        position = backticked.end()
    return tokens, identifiers


def _block(text: str, row: str | None = None, column: str | None = None):
    tokens, identifiers = _scan(text)
    if column is not None and (flag := _CELL_FLAG.match(text)):
        tokens.insert(0, Token(flag["flag"], flag["flag"] == "yes"))
    return Block(text, tuple(tokens), tuple(identifiers), row, column)


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _table_blocks(lines: list[str]) -> list[Block]:
    header = _cells(lines[0])
    blocks = []
    for line in lines[2:]:
        cells = _cells(line)
        blocks.extend(
            _block(cell, row=cells[0], column=column)
            for column, cell in zip(header, cells, strict=True)
        )
    return blocks


def appendix_section() -> str:
    text = RESEARCH.read_text()
    start = text.index(f"\n{APPENDIX_HEADING}\n")
    end = text.find("\n## ", start + 1)
    return text[start : None if end == -1 else end]


def appendix_blocks() -> list[Block]:
    blocks: list[Block] = []
    pending: list[str] = []
    table: list[str] = []

    def close() -> None:
        if pending:
            blocks.append(_block(" ".join(pending)))
            pending.clear()
        if table:
            blocks.extend(_table_blocks(table))
            table.clear()

    for line in appendix_section().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            close()
        elif stripped.startswith("|"):
            if pending:
                close()
            table.append(stripped)
        elif stripped.startswith("- "):
            close()
            pending.append(stripped.removeprefix("- "))
        else:
            if table:
                close()
            pending.append(stripped)
    close()
    return blocks


BLOCKS = appendix_blocks()
FIGURES = load_reference_figures(REFERENCE_FIGURES_FILE)


def _claimed_block(figure: ReferenceFigure) -> Block:
    claim = figure.claim
    if isinstance(claim, CellClaim):
        found = [
            block
            for block in BLOCKS
            if (block.row, block.column) == (claim.row, claim.column)
        ]
    else:
        found = [
            block
            for block in BLOCKS
            if block.column is None and claim.passage in block.text
        ]
    assert len(found) == 1, (figure.figure_id, len(found))
    return found[0]


def _not_figure_block(quote: str) -> Block:
    [block] = [
        block
        for block in BLOCKS
        if block.column is None and quote in block.text
    ]
    return block


def _place(block: Block, index: int) -> tuple[str, int]:
    return (
        block.text if block.column is None else f"{block.row} | {block.column}",
        index,
    )


def test_the_appendix_is_found_by_its_heading_with_its_figures():
    texts = {token.text for block in BLOCKS for token in block.tokens}

    assert {"385", "243", "88.8", "0a1b5451"} <= texts


def test_every_figure_has_a_unique_id():
    ids = Counter(figure.figure_id for figure in FIGURES)

    assert [name for name, count in ids.items() if count > 1] == []


def _unwrapped(text: str) -> str:
    return " ".join(text.split())


def test_every_figure_quotes_the_appendix_verbatim():
    section = _unwrapped(appendix_section())

    assert [
        figure.figure_id
        for figure in FIGURES
        if _unwrapped(figure.appendix) not in section
    ] == []


def test_every_figure_is_measured_or_left_out():
    assert [
        figure.figure_id
        for figure in FIGURES
        if isinstance(figure.reproduction, Unmapped)
    ] == []


def test_every_measured_figure_names_the_runs_it_reads():
    assert [
        figure.figure_id
        for figure in FIGURES
        if isinstance(figure.reproduction, Measured) and not figure.runs
    ] == []


def test_the_allowances_are_exactly_the_reasons_a_figure_may_be_left_out():
    assert {str(allowance) for allowance in Allowance} == {
        "batched-column",
        "not-batched-median",
        "prerelease-race-window",
        "release-upload-within-step",
        "window-figure",
    }
    assert {
        figure.reproduction.allowance
        for figure in FIGURES
        if isinstance(figure.reproduction, LeftOut)
    } == {str(allowance) for allowance in Allowance}


def test_every_claim_resolves_to_a_token_holding_the_expected_value():
    for figure in FIGURES:
        block = _claimed_block(figure)
        tokens = [block.tokens[index] for index in figure.claim.indices]
        reproduction = figure.reproduction
        if not isinstance(reproduction, Measured):
            continue
        expected = reproduction.expected
        values = expected if isinstance(expected, tuple) else (expected,)
        assert tuple(token.value for token in tokens) == values, (
            figure.figure_id,
            [token.text for token in tokens],
        )


def test_every_figure_token_is_claimed_exactly_once_or_is_no_figure():
    claims: Counter[tuple[str, int]] = Counter()
    for figure in FIGURES:
        block = _claimed_block(figure)
        claims.update(_place(block, index) for index in figure.claim.indices)
    not_figures = {
        _place(_not_figure_block(quote), index) for quote, index in NOT_FIGURES
    }
    every_token = {
        _place(block, index)
        for block in BLOCKS
        for index in range(len(block.tokens))
    }

    assert not_figures <= every_token
    assert set(claims) <= every_token
    assert [place for place, count in claims.items() if count > 1] == []
    assert not not_figures & set(claims)
    assert sorted(every_token - set(claims) - not_figures) == []


def test_every_id_names_a_run_or_job_a_figure_reads():
    named = {run.run_id for figure in FIGURES for run in figure.runs} | {
        figure.reproduction.output.job
        for figure in FIGURES
        if isinstance(figure.reproduction, Measured)
        and isinstance(figure.reproduction.output.job, int)
    }
    identifiers = {
        identifier for block in BLOCKS for identifier in block.identifiers
    }

    assert sorted(identifiers - named) == []


def test_the_multi_figure_cells_are_claimed_figure_by_figure():
    by_place = Counter(
        (figure.claim.row, figure.claim.column)
        for figure in FIGURES
        if isinstance(figure.claim, CellClaim)
    )
    stale = "49881498629 (stale)"

    assert (
        by_place["Unit ubuntu: `test:unit:cli` / `test:unit:visualiser`", stale]
        == 2
    )
    assert (
        by_place[
            "Integration ubuntu: `build:cli:dev` / `build:server:dev` / "
            "`test:integration:visualiser`",
            stale,
        ]
        == 3
    )
    assert (
        by_place["E2E macOS and visual regression: `build:server:dev`", stale]
        == 2
    )
    assert by_place["3", "Job (run) and minutes"] == 8


def test_an_unknown_selector_is_refused_on_loading(tmp_path):
    path = tmp_path / "reference_figures.toml"
    path.write_text(
        "[[figure]]\n"
        'id = "wall"\n'
        'runs = ["101/1"]\n'
        'appendix = "88.8"\n'
        'passage = "88.8"\n'
        "index = 0\n"
        'output = { selector = "critical-path.wall" }\n'
        "expected = 88.8\n"
        'tolerance = "duration"\n'
    )

    with pytest.raises(
        UnreadableReferenceFiguresError, match=r"'critical-path\.wall'"
    ):
        load_reference_figures(path)


@pytest.mark.parametrize(
    ("entry", "why"),
    [
        ('runs = ["101"]', "name no attempt"),
        ('runs = ["101/1", "102/1"]', "exactly one run"),
        ('runs = ["101/1"]\ntolerance = "exact"', "judged duration"),
    ],
)
def test_a_figure_that_cannot_be_read_is_refused_saying_why(
    tmp_path, entry, why
):
    lines = {
        "id": 'id = "wall"',
        "appendix": 'appendix = "88.8"',
        "passage": 'passage = "88.8"',
        "index": "index = 0",
        "output": (
            'output = { selector = "critical-path.wall-to-ci-passed.minutes" }'
        ),
        "expected": "expected = 88.8",
        "tolerance": 'tolerance = "duration"',
    }
    if "tolerance" in entry:
        del lines["tolerance"]
    path = tmp_path / "reference_figures.toml"
    path.write_text("[[figure]]\n" + "\n".join([*lines.values(), entry]))

    with pytest.raises(UnreadableReferenceFiguresError, match=why):
        load_reference_figures(path)


@pytest.mark.parametrize(
    ("output", "tolerance", "named"),
    [
        ('selector = "job.execution.minutes", job = 1.5', "duration", "job"),
        ('selector = "job.execution.minutes", job = true', "duration", "job"),
        (
            'selector = "task.finished-in.seconds", job = "a", task = 3',
            "duration",
            "task",
        ),
        (
            'selector = "step.execution.minutes", job = "a", step = ["b"]',
            "duration",
            "step",
        ),
        (
            'selector = "task.cargo-builds.minutes", job = "a", '
            'task = "b", compiling = 1',
            "duration",
            "compiling",
        ),
        (
            'selector = "job.failure.signature", job = "a", '
            'combination = "count", counting = 2',
            "exact",
            "counting",
        ),
    ],
)
def test_an_output_field_of_the_wrong_type_is_refused_naming_it(
    tmp_path, output, tolerance, named
):
    path = tmp_path / "reference_figures.toml"
    path.write_text(
        "[[figure]]\n"
        'id = "figure"\n'
        'runs = ["101/1"]\n'
        'appendix = "1"\n'
        'passage = "1"\n'
        "index = 0\n"
        f"output = {{ {output} }}\n"
        "expected = 1\n"
        f'tolerance = "{tolerance}"\n'
    )

    with pytest.raises(UnreadableReferenceFiguresError, match=f"its {named}"):
        load_reference_figures(path)


def test_a_passage_claim_and_a_cell_claim_load():
    assert {type(figure.claim) for figure in FIGURES} == {
        CellClaim,
        PassageClaim,
    }
