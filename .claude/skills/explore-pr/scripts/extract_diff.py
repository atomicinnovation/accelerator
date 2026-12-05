"""Build the per-file diff that the explore-pr page renders.

Usage: extract_diff.py BASE_DIR HEAD_DIR CHANGED_FILES OUT_JSON

BASE_DIR and HEAD_DIR hold the base and head copies of the changed files at
their repository paths; a path missing from one side was added or deleted.
CHANGED_FILES lists the repository paths, one per line. Source files keep
their whole body as context, so the page can show any line of them; bulk
files (lockfiles, minified or generated output, very long files) keep five
lines either side of each change.

Blocks moved within or between source files are found as git's
`--color-moved` finds them, ignoring spacing, and given to the file they
moved into as `moves`; a file renamed in `renames.json`, beside the listing,
names its old path in `renamedFrom`.
"""

import difflib
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

WHOLE_FILE = 1_000_000
BULK_CONTEXT = 5
BULK_LINE_THRESHOLD = 20_000
BULK_PATTERNS = (
    "*.lock",
    "*-lock.json",
    "*-lock.yaml",
    "*.lock.json",
    "go.sum",
    "*.min.js",
    "*.min.css",
    "*.map",
    "*.snap",
    "*.svg",
    "*.csv",
)
LEAST_MOVED_LINES = 3
LEAST_MOVED_CHARACTERS = 20
LARGEST_EDIT_INSIDE_A_MOVE = 8
LEAST_SHARE_UNCHANGED = 0.5


def read_lines(path: Path) -> list[str] | None:
    """Return the file's lines, or None for a binary file."""
    data = path.read_bytes()
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return None


def is_bulk(path: str, longest: int) -> bool:
    name = path.rsplit("/", 1)[-1]
    matches_pattern = any(fnmatch(name, pattern) for pattern in BULK_PATTERNS)
    return matches_pattern or longest > BULK_LINE_THRESHOLD


def hunks_of(old: list[str], new: list[str], context: int) -> list[dict]:
    matcher = difflib.SequenceMatcher(
        None, old, new, autojunk=len(old) > BULK_LINE_THRESHOLD
    )
    hunks = []
    for group in matcher.get_grouped_opcodes(context):
        _, first_old, _, first_new, _ = group[0]
        lines: list[str] = []
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                lines += [" " + line for line in old[i1:i2]]
                continue
            lines += ["-" + line for line in old[i1:i2]]
            lines += ["+" + line for line in new[j1:j2]]
        hunks.append({"o": first_old + 1, "n": first_new + 1, "l": lines})
    return hunks


def status_of(base: Path, head: Path) -> str:
    if not base.exists():
        return "added"
    if not head.exists():
        return "deleted"
    return "modified"


def file_diff(base: Path, head: Path, path: str) -> dict:
    status = status_of(base, head)
    old = read_lines(base) if base.exists() else []
    new = read_lines(head) if head.exists() else []
    if old is None or new is None:
        return {
            "status": status,
            "binary": True,
            "add": 0,
            "del": 0,
            "hunks": [],
        }
    bulk = is_bulk(path, max(len(old), len(new)))
    hunks = hunks_of(old, new, BULK_CONTEXT if bulk else WHOLE_FILE)
    lines = [line for hunk in hunks for line in hunk["l"]]
    return {
        "status": status,
        "binary": False,
        "full": not bulk,
        "add": sum(1 for line in lines if line.startswith("+")),
        "del": sum(1 for line in lines if line.startswith("-")),
        "hunks": hunks,
    }


def diff_tree(
    base_dir: Path,
    head_dir: Path,
    paths: list[str],
    renames: dict[str, str] | None = None,
) -> dict:
    renames = renames or {}
    diff = {}
    for path in paths:
        entry = file_diff(base_dir / path, head_dir / path, path)
        if path in renames:
            entry["renamedFrom"] = renames[path]
        diff[path] = entry
    return diff


@dataclass(frozen=True)
class Run:
    destination: int
    source: int
    length: int

    @property
    def destination_end(self) -> int:
        return self.destination + self.length - 1

    @property
    def source_end(self) -> int:
        return self.source + self.length - 1


@dataclass(frozen=True)
class MovedBlock:
    path: str
    source: str
    runs: tuple[Run, ...]

    @property
    def start(self) -> int:
        return self.runs[0].destination

    @property
    def end(self) -> int:
        return self.runs[-1].destination_end

    @property
    def source_start(self) -> int:
        return self.runs[0].source

    @property
    def source_end(self) -> int:
        return self.runs[-1].source_end

    def lines_unchanged(self) -> int:
        return sum(run.length for run in self.runs)

    def unchanged_share(self) -> float:
        return self.lines_unchanged() / (self.end - self.start + 1)

    def followed_by(self, later: MovedBlock) -> MovedBlock:
        return MovedBlock(self.path, self.source, self.runs + later.runs)

    def joins(self, later: MovedBlock) -> bool:
        if (later.path, later.source) != (self.path, self.source):
            return False
        edited = later.start - self.end - 1
        rewritten = later.source_start - self.source_end - 1
        return (
            0 <= edited <= LARGEST_EDIT_INSIDE_A_MOVE
            and 0 <= rewritten <= LARGEST_EDIT_INSIDE_A_MOVE
            and self.followed_by(later).unchanged_share()
            >= LEAST_SHARE_UNCHANGED
        )

    def as_hint(self) -> dict:
        return {
            "start": self.start,
            "end": self.end,
            "from": {
                "path": self.source,
                "start": self.source_start,
                "end": self.source_end,
            },
            "runs": [[r.destination, r.source, r.length] for r in self.runs],
        }


Lines = dict[int, str]


def comparable(text: str) -> str:
    return "".join(text.split())


def letters_and_digits(text: str) -> int:
    return sum(1 for character in text if character.isalnum())


def changed_text(entry: dict) -> tuple[Lines, Lines]:
    """Return the removed and the added lines' comparable text by number."""
    removed: Lines = {}
    added: Lines = {}
    for hunk in entry["hunks"]:
        old, new = hunk["o"], hunk["n"]
        for line in hunk["l"]:
            kind, text = line[0], comparable(line[1:])
            if kind == "-":
                removed[old] = text
                old += 1
            elif kind == "+":
                added[new] = text
                new += 1
            else:
                old, new = old + 1, new + 1
    return removed, added


def can_move(entry: dict) -> bool:
    return not entry["binary"] and entry["full"]


class RemovedLines:
    def __init__(self, removed_by_path: dict[str, Lines]) -> None:
        self.by_path = removed_by_path
        self.used: set[tuple[str, int]] = set()
        self.by_text: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for path, removed in removed_by_path.items():
            for line, text in removed.items():
                if letters_and_digits(text):
                    self.by_text[text].append((path, line))

    def unused(self, path: str, line: int) -> str | None:
        if (path, line) in self.used:
            return None
        return self.by_path[path].get(line)

    def lines_matching(
        self, source: str, source_line: int, added: Lines, line: int
    ) -> int:
        length = 0
        while (
            line + length in added
            and self.unused(source, source_line + length)
            == added[line + length]
        ):
            length += 1
        return length

    def longest_move(
        self, path: str, added: Lines, line: int
    ) -> MovedBlock | None:
        candidates = [
            (self.lines_matching(source, start, added, line), source, start)
            for source, start in self.by_text.get(added[line], ())
        ]
        if not candidates:
            return None
        length, source, start = min(
            candidates,
            key=lambda c: (-c[0], c[1] != path, c[1], c[2]),
        )
        if not length:
            return None
        return MovedBlock(path, source, (Run(line, start, length),))

    def use(self, block: MovedBlock) -> None:
        for run in block.runs:
            for offset in range(run.length):
                self.used.add((block.source, run.source + offset))


def is_moved(block: MovedBlock, added: Lines) -> bool:
    [run] = block.runs
    lines = [added[run.destination + n] for n in range(run.length)]
    return (
        run.length >= LEAST_MOVED_LINES
        and sum(map(letters_and_digits, lines)) >= LEAST_MOVED_CHARACTERS
    )


def verbatim_runs(diff: dict) -> list[MovedBlock]:
    changed = {
        path: changed_text(entry)
        for path, entry in diff.items()
        if can_move(entry)
    }
    removed = RemovedLines({path: lines[0] for path, lines in changed.items()})
    blocks = []
    for path, (_, added) in changed.items():
        lines = sorted(added)
        position = 0
        while position < len(lines):
            block = removed.longest_move(path, added, lines[position])
            if block and is_moved(block, added):
                removed.use(block)
                blocks.append(block)
                position += block.runs[0].length
            else:
                position += 1
    return blocks


def joined_across_edits(blocks: list[MovedBlock]) -> list[MovedBlock]:
    joined: list[MovedBlock] = []
    for block in sorted(blocks, key=lambda block: (block.path, block.start)):
        if joined and joined[-1].joins(block):
            joined[-1] = joined[-1].followed_by(block)
        else:
            joined.append(block)
    return joined


def moved_blocks(diff: dict) -> list[MovedBlock]:
    return joined_across_edits(verbatim_runs(diff))


def with_moves(diff: dict) -> dict:
    moved = {path: dict(entry) for path, entry in diff.items()}
    for block in moved_blocks(diff):
        moved[block.path].setdefault("moves", []).append(block.as_hint())
    return moved


def lines_moved(diff: dict) -> int:
    return sum(
        length
        for entry in diff.values()
        for move in entry.get("moves", ())
        for _, _, length in move["runs"]
    )


def renames_beside(listing: Path) -> dict[str, str]:
    renames = listing.parent / "renames.json"
    return json.loads(renames.read_text()) if renames.exists() else {}


def main(argv: list[str]) -> None:
    base_dir, head_dir, listing, out = (Path(arg) for arg in argv)
    paths = [line.strip() for line in listing.read_text().splitlines()]
    diff = with_moves(
        diff_tree(
            base_dir,
            head_dir,
            [path for path in paths if path],
            renames_beside(listing),
        )
    )
    out.write_text(json.dumps(diff, separators=(",", ":")))
    added = sum(entry["add"] for entry in diff.values())
    removed = sum(entry["del"] for entry in diff.values())
    print(
        f"{len(diff)} files, +{added} -{removed}, "
        f"{lines_moved(diff)} lines moved"
    )


if __name__ == "__main__":
    main(sys.argv[1:])
