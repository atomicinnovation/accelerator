"""Compare two decks' tests parts against criteria fixed in advance.

Usage: compare_passes.py TREATMENT CONTROL --chapters ID[,ID…]
       [--sample DIR] [--seed N] [--scores FILE]
       [--cost TREATMENT.json CONTROL.json]

TREATMENT and CONTROL are snapshots of one deck whose tests passes ran on
different models over the same production parts. `--sample` writes a blind
sample, `sample.md`, and its key, `key.json`, to DIR. `--scores` reads the
reviewer's scores of that sample, with `key.json` beside them. `--cost`
reads `build_cost.py --json` for each side; both reports must have the
same price date, and TREATMENT's must have every tests pass that
CONTROL's has. The verdict holds only when every criterion is measured
and holds.
"""

import argparse
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from build import (
    EVIDENCED_KEYS,
    PROSE_OF_WEIGHT,
    TESTS_PART,
    WORD_BUDGETS,
    Note,
    assemble,
    files_read_in,
    passage_words,
    remarks_about,
    weight_of,
)
from pass_bundle import Gap, Row, rows_of


@dataclass(frozen=True)
class Criterion:
    name: str
    at_least: float | None = None
    at_most: float | None = None

    def holds(self, value: float | None) -> bool:
        if value is None:
            return False
        if self.at_least is not None and value < self.at_least:
            return False
        return self.at_most is None or value <= self.at_most


PINS_AGREE = "pins agree"
WARNINGS_ABOVE = "warnings above the control"
MORE_INACCURATE = "more inaccurate notes in ten"
DOLLARS_BELOW = "pass dollars below the control"
CRITERIA = (
    Criterion(PINS_AGREE, at_least=0.85),
    Criterion(WARNINGS_ABOVE, at_most=0.20),
    Criterion(MORE_INACCURATE, at_most=1),
    Criterion(DOLLARS_BELOW, at_least=0.60),
)
TREATMENT, CONTROL = "treatment", "control"
SAMPLED_PER_DECK = 10
SHOWN_LINES = 80
SAID_BY = ("statement", "text", "decision", "name", "title", "summary")
TESTS_ROLE = "tests"
INACCURATE = "no"
DIFF = "data/diff.json"


@dataclass(frozen=True)
class Deck:
    root: Path
    model: dict
    diff: dict

    @classmethod
    def of(cls, root: Path) -> Deck:
        return cls(root, assemble(root)[0], read_json(root / DIFF))

    def lines_of(self, tree: str, path: str) -> list[str]:
        held = self.root / tree / path
        return held.read_text().splitlines() if held.exists() else []

    def chapters(self, chapters: list[str]) -> list[dict]:
        return [c for c in self.model["chapters"] if c["id"] in chapters]

    def passages(self, chapters: list[str]) -> list[dict]:
        return [p for c in self.chapters(chapters) for p in c["passages"]]

    def tests_part(self, chapters: list[str]) -> list[dict]:
        return [p for p in self.passages(chapters) if p["part"] == TESTS_PART]

    def said_of(self, ident: str) -> str:
        holders = [self.model["design"], *self.model["chapters"]]
        for holder in holders:
            for key in EVIDENCED_KEYS:
                for item in holder.get(key, []):
                    if item.get("id") == ident:
                        return next(
                            (str(item[f]) for f in SAID_BY if item.get(f)), ""
                        )
        return ""


def keys_of(span: str) -> list[str]:
    side, _, lines = span.partition(":")
    first, _, last = lines.partition("-")
    return [f"{side}:{n}" for n in range(int(first), int(last or first) + 1)]


def owned_lines(passage: dict) -> set[tuple[str, str]]:
    owns = passage.get("owns", [])
    by_file = owns if isinstance(owns, dict) else {passage.get("file"): owns}
    return {
        (path, key)
        for path, spans in by_file.items()
        for span in spans
        for key in keys_of(span)
    }


def pin_agreement(
    treatment: Deck, control: Deck, chapters: list[str]
) -> float | None:
    """Share of the control's pinned test lines whose owners share a pin."""
    pinned_by: dict[tuple[str, str], set[str]] = {}
    for passage in treatment.passages(chapters):
        for line in owned_lines(passage):
            pinned_by.setdefault(line, set()).update(passage.get("pins", []))
    lines = agreeing = 0
    for passage in control.tests_part(chapters):
        pins = set(passage.get("pins", []))
        if not pins:
            continue
        for line in owned_lines(passage):
            lines += 1
            agreeing += bool(pins & pinned_by.get(line, set()))
    return agreeing / lines if lines else None


def finding_verdicts(deck: Deck, chapters: list[str]) -> dict[str, str]:
    return {
        check["id"]: check.get("verdict")
        for chapter in deck.chapters(chapters)
        for check in chapter.get("findingChecks", [])
    }


def finding_check_agreement(
    treatment: Deck, control: Deck, chapters: list[str]
) -> dict:
    ours = finding_verdicts(treatment, chapters)
    theirs = finding_verdicts(control, chapters)
    compared = sorted(set(ours) & set(theirs))
    differ = [ident for ident in compared if ours[ident] != theirs[ident]]
    return {
        "compared": len(compared),
        "agree": len(compared) - len(differ),
        "differ": differ,
    }


def warnings_for(workspace: Path, chapters: list[str]) -> int:
    model, remarks = assemble(workspace)
    about = remarks_about(remarks, chapters, files_read_in(model, chapters))
    return sum(not isinstance(remark, Note) for remark in about)


def warnings_rise(treatment: int, control: int) -> float:
    return (treatment - control) / max(control, 1)


def words_by_weight(deck: Deck, chapters: list[str]) -> dict:
    counted: dict[str, list[int]] = {}
    for passage in deck.tests_part(chapters):
        counted.setdefault(weight_of(passage), []).append(
            passage_words(passage)
        )
    return {
        weight: {
            "passages": len(words),
            "words": sum(words),
            "average": round(sum(words) / len(words), 1),
            "budget": WORD_BUDGETS[weight],
            "over": sum(count > WORD_BUDGETS[weight] for count in words),
        }
        for weight, words in counted.items()
    }


@dataclass(frozen=True)
class SampleItem:
    label: str
    place: str
    said: tuple[tuple[str, str], ...]
    pins: tuple[tuple[str, str], ...]
    code: tuple[str, ...]


@dataclass(frozen=True)
class Sample:
    items: tuple[SampleItem, ...]
    key: dict[str, dict]


def said_in(value: object) -> str:
    if isinstance(value, dict):
        return " — ".join(said_in(v) for v in value.values() if v)
    if isinstance(value, list):
        return "; ".join(said_in(each) for each in value)
    return str(value)


def unchanged(lines: list[str], first: int, last: int) -> list[str]:
    return [
        f"{number:>5}  {lines[number - 1]}"
        for number in range(first, last + 1)
        if number <= len(lines)
    ]


def old_side_rows(rows: list, first: int, last: int) -> list[str]:
    return [
        row.line()
        for row in rows
        if isinstance(row, Row)
        and row.mark != "+"
        and first <= row.base <= last
    ]


def head_side_rows(
    rows: list, lines: list[str], first: int, last: int
) -> list[str]:
    shown, removed, reached = [], [], first - 1
    for row in rows:
        if isinstance(row, Gap):
            shown += unchanged(
                lines, max(row.first, first), min(row.last, last)
            )
            reached = max(reached, min(row.last, last))
            removed = []
        elif row.mark == "-":
            removed.append(row.line())
        else:
            if first <= row.head <= last:
                shown += [*removed, row.line()]
                reached = row.head
            removed = []
    return shown + unchanged(lines, reached + 1, last)


def code_of(deck: Deck, passage: dict) -> tuple[str, ...]:
    first, last = passage["start"], passage["end"]
    rows = rows_of(deck.diff.get(passage["file"], {}))
    if passage.get("side") == "old":
        shown = old_side_rows(rows, first, last)
    else:
        lines = deck.lines_of("head", passage["file"])
        shown = head_side_rows(rows, lines, first, last)
    hidden = len(shown) - SHOWN_LINES
    if hidden <= 0:
        return tuple(shown)
    return (*shown[:SHOWN_LINES], f"  ⋯ {hidden} more lines")


def sampled_item(label: str, deck: Deck, passage: dict) -> SampleItem:
    said = tuple(
        (field, said_in(passage[field]))
        for field in PROSE_OF_WEIGHT[weight_of(passage)]
        if passage.get(field)
    )
    return SampleItem(
        label,
        f"{passage['file']}:{passage['start']}-{passage['end']}",
        said,
        tuple((pin, deck.said_of(pin)) for pin in passage.get("pins", [])),
        code_of(deck, passage),
    )


def saying_something(deck: Deck, chapters: list[str]) -> list[dict]:
    return sorted(
        (
            passage
            for passage in deck.tests_part(chapters)
            if "file" in passage and passage_words(passage)
        ),
        key=lambda passage: passage["id"],
    )


def blind_sample(
    treatment: Deck, control: Deck, chapters: list[str], seed: int
) -> Sample:
    """Shuffle ten tests-part passages of each deck under unrevealing labels."""
    chance = random.Random(seed)  # noqa: S311 - a reproducible sample
    drawn = []
    for name, deck in ((TREATMENT, treatment), (CONTROL, control)):
        candidates = saying_something(deck, chapters)
        picked = chance.sample(
            candidates, min(SAMPLED_PER_DECK, len(candidates))
        )
        drawn += [(name, deck, passage) for passage in picked]
    chance.shuffle(drawn)
    items, key = [], {}
    for number, (name, deck, passage) in enumerate(drawn, 1):
        label = f"S{number}"
        items.append(sampled_item(label, deck, passage))
        key[label] = {
            "deck": name,
            "passage": passage["id"],
            "chapter": passage["chapter"],
        }
    return Sample(tuple(items), key)


SAMPLE_LEAD = """# Blind sample

Each item is a note from a tests part, beside the code it describes. For
each, score in `scores.json`:

- `accurate`: `yes`, `partly` or `no`: is what it says, and what it pins,
  true of the code?
- `beyondTheCode`: `true` if it says something the lines alone do not.

```json
{"S1": {"accurate": "yes", "beyondTheCode": true}}
```
"""


def item_markdown(item: SampleItem) -> str:
    parts = [f"## {item.label}", f"`{item.place}`"]
    if item.pins:
        pins = "; ".join(
            f"`{pin}` ({said})" if said else f"`{pin}`"
            for pin, said in item.pins
        )
        parts.append(f"**Pins**: {pins}")
    parts += [f"**{field.capitalize()}**: {said}" for field, said in item.said]
    parts.append("```\n" + "\n".join(item.code) + "\n```")
    return "\n\n".join(parts)


def sample_markdown(sample: Sample) -> str:
    items = "\n\n".join(item_markdown(item) for item in sample.items)
    return f"{SAMPLE_LEAD}\n{items}\n"


def inaccurate_notes(key: dict[str, dict], scores: dict[str, dict]) -> dict:
    counted = {
        name: {"scored": 0, "inaccurate": 0, "partly": 0, "beyondTheCode": 0}
        for name in (TREATMENT, CONTROL)
    }
    for label, score in scores.items():
        tally = counted[key[label]["deck"]]
        tally["scored"] += 1
        tally["inaccurate"] += score.get("accurate") == INACCURATE
        tally["partly"] += score.get("accurate") == "partly"
        tally["beyondTheCode"] += bool(score.get("beyondTheCode"))
    return counted


def more_inaccurate_in_ten(counted: dict) -> float | None:
    rates = [
        counted[name]["inaccurate"] * 10 / counted[name]["scored"]
        for name in (TREATMENT, CONTROL)
        if counted[name]["scored"]
    ]
    return rates[0] - rates[1] if len(rates) == 2 else None


def tests_dollars(cost: dict, passes: set[str]) -> float:
    return sum(
        agent["dollars"]
        for agent in cost["agents"]
        if agent["role"] == TESTS_ROLE and agent["pass"] in passes
    )


class IncomparablePricesError(ValueError):
    def __init__(self, dates: dict[str, str | None]) -> None:
        described = "; ".join(
            f"the {side}'s prices were read on {date}"
            if date
            else f"the {side}'s report has no price date"
            for side, date in dates.items()
        )
        super().__init__(
            f"cannot compare costs at different prices: {described}. "
            "Run build_cost.py again for the older report"
        )


def price_date(cost: dict) -> str | None:
    return cost.get("prices", {}).get("readOn")


def require_the_same_prices(treatment: dict, control: dict) -> None:
    dates = {TREATMENT: price_date(treatment), CONTROL: price_date(control)}
    if None in dates.values() or len(set(dates.values())) > 1:
        raise IncomparablePricesError(dates)


class MissingPassesError(ValueError):
    def __init__(self, passes: set[str]) -> None:
        super().__init__(
            "cannot compare the cost of different passes: the treatment's "
            f"report has no tests pass {', '.join(sorted(map(str, passes)))}"
        )


def tests_passes(cost: dict) -> set[str]:
    return {
        agent["pass"] for agent in cost["agents"] if agent["role"] == TESTS_ROLE
    }


def require_the_controls_passes(treatment: dict, control: dict) -> None:
    missing = tests_passes(control) - tests_passes(treatment)
    if missing:
        raise MissingPassesError(missing)


def pass_dollars(treatment: dict, control: dict) -> dict:
    """Compare the tests passes the control ran with the treatment's."""
    require_the_controls_passes(treatment, control)
    passes = tests_passes(control)
    ours, theirs = (
        tests_dollars(treatment, passes),
        tests_dollars(control, passes),
    )
    return {
        TREATMENT: ours,
        CONTROL: theirs,
        "below": 1 - ours / theirs if theirs else None,
    }


def verdict(measures: dict) -> dict:
    judged = [
        {
            "name": criterion.name,
            "value": measures.get(criterion.name),
            "atLeast": criterion.at_least,
            "atMost": criterion.at_most,
            "holds": criterion.holds(measures.get(criterion.name)),
        }
        for criterion in CRITERIA
    ]
    return {
        "criteria": judged,
        "holds": all(each["holds"] for each in judged),
    }


def read_json(path: Path) -> object:
    return json.loads(path.read_text())


def chapters_named(given: list[str]) -> list[str]:
    return [
        ident.strip()
        for each in given
        for ident in each.split(",")
        if ident.strip()
    ]


def measured(arguments: argparse.Namespace) -> dict:
    costs = [read_json(path) for path in arguments.cost or ()]
    if costs:
        require_the_same_prices(*costs)
        require_the_controls_passes(*costs)
    chapters = chapters_named(arguments.chapters)
    treatment = Deck.of(arguments.treatment)
    control = Deck.of(arguments.control)
    warnings = {
        TREATMENT: warnings_for(arguments.treatment, chapters),
        CONTROL: warnings_for(arguments.control, chapters),
    }
    measures = {
        PINS_AGREE: pin_agreement(treatment, control, chapters),
        "warnings": warnings,
        WARNINGS_ABOVE: warnings_rise(**warnings),
        "findingChecks": finding_check_agreement(treatment, control, chapters),
        "words": {
            TREATMENT: words_by_weight(treatment, chapters),
            CONTROL: words_by_weight(control, chapters),
        },
    }
    if arguments.sample:
        sample = blind_sample(treatment, control, chapters, arguments.seed)
        arguments.sample.mkdir(parents=True, exist_ok=True)
        (arguments.sample / "sample.md").write_text(sample_markdown(sample))
        (arguments.sample / "key.json").write_text(
            json.dumps(sample.key, indent=1) + "\n"
        )
    if arguments.scores:
        key = read_json(arguments.scores.parent / "key.json")
        counted = inaccurate_notes(key, read_json(arguments.scores))
        measures["notes"] = counted
        measures[MORE_INACCURATE] = more_inaccurate_in_ten(counted)
    if costs:
        dollars = pass_dollars(*costs)
        measures["passDollars"] = dollars
        measures[DOLLARS_BELOW] = dollars["below"]
    return measures


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="compare_passes.py",
        description="Compare two decks' tests parts against fixed criteria.",
    )
    parser.add_argument("treatment", type=Path)
    parser.add_argument("control", type=Path)
    parser.add_argument("--chapters", action="append", required=True)
    parser.add_argument("--sample", type=Path)
    parser.add_argument("--seed", type=int, default=258)
    parser.add_argument("--scores", type=Path)
    parser.add_argument("--cost", type=Path, nargs=2)
    arguments = parser.parse_args(argv)
    try:
        measures = measured(arguments)
    except (IncomparablePricesError, MissingPassesError) as error:
        print(f"compare_passes.py: {error}", file=sys.stderr)
        return 2
    print(
        json.dumps(
            {"measures": measures, "verdict": verdict(measures)}, indent=1
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
