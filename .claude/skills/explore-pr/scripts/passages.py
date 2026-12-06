"""Propose the passages and bulk regions a reading plan can be written from.

Usage: passages.py WORKSPACE [--unplaced] [--gap N]

Writes WORKSPACE/data/passage-candidates.json. `chapters` maps each chapter
`files*.json` assigns files to ("" for files it assigns to none) to read
candidates over its files' changed lines: changes at most N unchanged lines
apart (8 by default) are one candidate, anchored on a line of its span that
no other line of the file holds. `regions` lists the bulk regions the build
could confirm: records approved by a review in the PR, a plan's decision
log, files matching `explore.json`'s `generated` rules, fixtures named by a
changed test, and the moves `diff.json` records. A region's lines are left
out of the read candidates, so the two together place every changed line
once. With `--unplaced`, only the lines no passage in `content/` owns are
proposed, and no region.
"""

import argparse
import json
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import symbols
import test_families
from build import (
    APPROVED,
    BULK,
    DEFAULT_LAYERS,
    TESTS_LAYER,
    ChangedLine,
    Evidence,
    changed_lines,
    claim_of,
    claim_problems,
    concatenated,
    decisions_declared,
    frontmatter_of,
    head_text,
    layer_of,
    lines_holding,
    lines_owned_by,
    load_json,
    ordered_chapters,
    owners,
    read_content,
    record_named,
    review_commit,
    side_lines,
)

DEFAULT_GAP = 8
ANCHOR_WIDTH = 60
CANDIDATES = "data/passage-candidates.json"
UNASSIGNED = ""
SOURCE_SUFFIXES = frozenset(
    (
        ".c",
        ".cc",
        ".cpp",
        ".cs",
        ".go",
        ".h",
        ".java",
        ".js",
        ".jsx",
        ".kt",
        ".mjs",
        ".php",
        ".py",
        ".rb",
        ".rs",
        ".scala",
        ".sh",
        ".swift",
        ".ts",
        ".tsx",
    )
)
TEST_DECLARATION = re.compile(
    r"\b(?:fn|def|function)\s+(\w+)|\b(?:it|test)\(\s*['\"]([^'\"]+)"
)
Owned = dict[str, set[str]]


@dataclass(frozen=True)
class Workspace:
    root: Path
    manifest: dict
    diff: dict

    @classmethod
    def at(cls, root: Path) -> Workspace:
        manifest = read_content(root / "explore.json", dict, []) or {}
        return cls(root, manifest, load_json(root / "data/diff.json", {}))

    @property
    def content(self) -> Path:
        return self.root / "content"

    @property
    def layers(self) -> list[dict]:
        return list(self.manifest.get("layers") or DEFAULT_LAYERS)

    def chapter_of(self) -> dict[str, str]:
        summaries = concatenated(
            self.content, "files*.json", "file summary", []
        )
        return {
            summary["path"]: summary.get("chapter") or UNASSIGNED
            for summary in summaries
        }

    def chapters(self) -> list[dict]:
        return ordered_chapters(self.manifest, self.content, [])[0]

    def evidence(self) -> Evidence:
        design = read_content(self.content / "design.json", dict, []) or {}
        model = {"design": design, "chapters": self.chapters()}
        commits = load_json(self.root / "data/commits.json", {})
        return Evidence(
            self.diff,
            commits.get("commits", []),
            read_content(self.content / "ci.json", dict, []) or {"checks": []},
            read_content(self.root / "data/decision-log.json", dict, []),
            [item for _, item in decisions_declared(model)],
        )


def unique_line(lines: dict[int, str], number: int) -> str | None:
    text = lines.get(number, "").strip()
    pieces = dict.fromkeys((text[:ANCHOR_WIDTH].rstrip(), text))
    return next(
        (
            piece
            for piece in pieces
            if piece and lines_holding(piece, lines) == [number]
        ),
        None,
    )


def outward(start: int, end: int, floor: int, ceiling: int) -> Iterator[int]:
    yield from range(start, end + 1)
    for step in range(1, max(start - floor, ceiling - end) + 1):
        yield from (
            n for n in (start - step, end + step) if floor <= n <= ceiling
        )


def anchored(
    entry: dict, side: str, start: int, end: int, *bounds: int
) -> dict:
    """Return the span widened, if it must be, to a line no other line has."""
    lines = side_lines(entry, side)
    floor, ceiling = bounds or (start, end)
    ceiling = min(ceiling, max(lines, default=end))
    for number in outward(start, end, floor, ceiling):
        anchor = unique_line(lines, number)
        if anchor:
            first, last = min(start, number), max(end, number)
            return {"start": first, "end": last, "anchor": anchor} | (
                {} if number == first else {"anchorLine": number}
            )
    return {"start": start, "end": end}


def unchanged_between(earlier: ChangedLine, later: ChangedLine) -> int:
    if earlier.head_line is None or later.head_line is None:
        return 0
    return later.head_line - earlier.head_line - (earlier.side == "new")


def runs_of_changes(
    lines: list[ChangedLine], held: set[str], gap: int
) -> list[list[ChangedLine]]:
    runs: list[list[ChangedLine]] = []
    previous = None
    for line in lines:
        if line.key in held:
            previous = None
            continue
        if previous and unchanged_between(previous, line) <= gap:
            runs[-1].append(line)
        else:
            runs.append([line])
        previous = line
    return runs


def sides_of(
    run: list[ChangedLine], read_elsewhere: set[int]
) -> Iterator[tuple[str, list[ChangedLine]]]:
    if all(line.side == "old" for line in run):
        yield "old", run
        return
    stranded = [
        line
        for line in run
        if line.side == "old" and line.head_line in read_elsewhere
    ]
    kept = [line for line in run if line not in stranded]
    if kept:
        yield "new", kept
    if stranded:
        yield "old", stranded


def place_on(side: str, line: ChangedLine) -> int | None:
    return line.number if side == "old" else line.head_line


def candidate(
    path: str, entry: dict, side: str, run: list, lines: list
) -> dict:
    mine = {line.key for line in run}
    numbers = [place_on(side, line) for line in run]
    start, end = min(numbers), max(numbers)
    others = [
        place
        for line in lines
        if line.key not in mine and (side == "new" or line.side == "old")
        if (place := place_on(side, line)) is not None
    ]
    floor = max((n for n in others if n < start), default=0) + 1
    ceiling = min((n for n in others if n > end), default=sys.maxsize) - 1
    return {
        "file": path,
        "side": side,
        **anchored(entry, side, start, end, floor, ceiling),
        "lines": len(run),
    }


def read_candidates_in(
    path: str, entry: dict, held: set[str], gap: int
) -> list[dict]:
    lines = changed_lines(entry)
    proposed = []
    for run in runs_of_changes(lines, held, gap):
        added_here = {line.number for line in run if line.side == "new"}
        read_elsewhere = {
            line.number
            for line in lines
            if line.side == "new" and line.number not in added_here
        }
        proposed += [
            candidate(path, entry, side, lines_of_side, lines)
            for side, lines_of_side in sides_of(run, read_elsewhere)
        ]
    return proposed


def region(claim: dict, *spans: dict) -> dict:
    return {"claim": claim, "spans": list(spans)}


def reviewed_records(workspace: Workspace, commits: list) -> Iterator[dict]:
    diff = workspace.diff
    records = {record_named(path, diff): path for path in diff}
    approving: dict[str, list[str]] = {}
    for path in diff:
        front = frontmatter_of(head_text(diff[path]))
        record = records.get(front.get("target", ""))
        if front.get("verdict") == APPROVED and record not in (None, path):
            approving.setdefault(record, []).append(path)
    for record, reviews in approving.items():
        latest = max(
            reviews, key=lambda review: review_commit(review, commits) or 0
        )
        yield region(
            {"kind": "reviewed-record", "review": latest}, {"file": record}
        )


def decision_log(workspace: Workspace) -> Iterator[dict]:
    log = read_content(workspace.root / "data/decision-log.json", dict, [])
    if log and log.get("plan") in workspace.diff:
        yield region({"kind": "decision-log"}, {"file": log["plan"]})


def generated_files(workspace: Workspace) -> Iterator[dict]:
    for rule in workspace.manifest.get("generated", []):
        if not isinstance(rule, dict) or not isinstance(rule.get("match"), str):
            continue
        matching = [p for p in workspace.diff if re.search(rule["match"], p)]
        if matching:
            evidence = {k: v for k, v in rule.items() if k != "match"}
            yield region(
                {"kind": "generated", **evidence},
                *({"file": path} for path in matching),
            )


def test_naming(entry: dict, name: str) -> str | None:
    lines = side_lines(entry, "new")
    named = [n for n, text in sorted(lines.items()) if name in text]
    if not named:
        return None
    for number in range(named[0], 0, -1):
        declared = TEST_DECLARATION.search(lines.get(number, ""))
        if declared:
            return declared[1] or declared[2]
    return None


def fixtures(workspace: Workspace) -> Iterator[dict]:
    in_tests = [
        path
        for path in workspace.diff
        if layer_of(path, workspace.layers) == TESTS_LAYER
    ]
    tests = [path for path in in_tests if Path(path).suffix in SOURCE_SUFFIXES]
    for path in in_tests:
        if path in tests:
            continue
        loaded_by = [
            f"{test}::{name}"
            for test in tests
            if (name := test_naming(workspace.diff[test], Path(path).name))
        ]
        if loaded_by:
            yield region(
                {"kind": "fixture", "loadedBy": loaded_by}, {"file": path}
            )


def moves(workspace: Workspace) -> Iterator[dict]:
    for path, entry in workspace.diff.items():
        for move in entry.get("moves", []):
            source = move["from"]
            yield region(
                {
                    "kind": "moved",
                    "from": f"{source['path']}:{source['start']}-"
                    f"{source['end']}",
                },
                {"file": path}
                | anchored(entry, "new", move["start"], move["end"]),
            )


def regions_in(workspace: Workspace, evidence: Evidence) -> list[dict]:
    return [
        *reviewed_records(workspace, evidence.commits),
        *decision_log(workspace),
        *generated_files(workspace),
        *fixtures(workspace),
        *moves(workspace),
    ]


def as_bulk_passage(place: int, proposed: dict) -> dict:
    return {"id": f"region-{place}", "weight": BULK, **proposed}


def line_count(owned: Owned) -> int:
    return sum(len(keys) for keys in owned.values())


def measured(proposed: dict, owned: Owned, evidence: Evidence) -> dict:
    problems = claim_problems(proposed, evidence)
    covered = (
        {}
        if problems
        else claim_of(proposed).covered(proposed, owned, evidence)
    )
    covers = {
        path: keys & covered.get(path, set()) for path, keys in owned.items()
    }
    return {
        "claim": proposed["claim"],
        "spans": proposed["spans"],
        "covers": line_count(covers),
        "toRead": line_count(owned) - line_count(covers),
        "problems": problems,
    }


def held_lines(owned: dict) -> Owned:
    return {path: set(keys) for path, keys in owned.items()}


def ownership(chapters: list[dict], diff: dict) -> tuple[Owned, dict]:
    owned = owners(chapters, diff)
    by_passage = {
        passage_id: {path: set(keys) for path, keys in paths.items()}
        for passage_id, paths in lines_owned_by(owned).items()
    }
    return held_lines(owned), by_passage


def proposals(workspace: Workspace, gap: int, unplaced: bool) -> dict:
    if unplaced:
        held, _ = ownership(workspace.chapters(), workspace.diff)
        regions: list[dict] = []
    else:
        evidence = workspace.evidence()
        passages = [
            as_bulk_passage(place, proposed)
            for place, proposed in enumerate(regions_in(workspace, evidence), 1)
        ]
        held, by_passage = ownership([{"passages": passages}], workspace.diff)
        regions = [
            measured(passage, by_passage.get(passage["id"], {}), evidence)
            for passage in passages
        ]
    return {
        "chapters": read_candidates(workspace, held, gap),
        "regions": regions,
    }


def family_mark(proposed: dict, entry: dict, index: dict) -> dict:
    lines = symbols.side_lines(entry, "-")
    found = test_families.family_of(proposed, lines, index)
    return {"family": found.kind} if found else {}


def read_candidates(
    workspace: Workspace, held: Owned, gap: int
) -> dict[str, list[dict]]:
    chapter_of = workspace.chapter_of()
    listed = [
        name
        for name in workspace.manifest.get("chapters", [])
        if isinstance(name, str)
    ]
    chapters: dict[str, list[dict]] = {name: [] for name in listed}
    index = symbols.index(workspace.diff)
    for path, entry in workspace.diff.items():
        tested = layer_of(path, workspace.layers) == TESTS_LAYER
        chapter = chapters.setdefault(chapter_of.get(path, UNASSIGNED), [])
        chapter += [
            {**proposed, "test": tested}
            | (family_mark(proposed, entry, index) if tested else {})
            for proposed in read_candidates_in(
                path, entry, held.get(path, set()), gap
            )
        ]
    chapters.setdefault(UNASSIGNED, [])
    return chapters


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--unplaced", action="store_true")
    parser.add_argument("--gap", type=int, default=DEFAULT_GAP)
    args = parser.parse_args(argv)
    workspace = Workspace.at(args.workspace)
    proposed = proposals(workspace, args.gap, args.unplaced)
    out = args.workspace / CANDIDATES
    out.write_text(json.dumps(proposed, indent=2, ensure_ascii=False) + "\n")
    count = sum(map(len, proposed["chapters"].values()))
    print(
        f"wrote {out}: {count} read candidates, "
        f"{len(proposed['regions'])} regions"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
