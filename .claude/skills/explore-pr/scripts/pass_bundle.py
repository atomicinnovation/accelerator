"""Gather what one reading pass reads into a bundle it can read in a few calls.

Usage: pass_bundle.py WORKSPACE --pass ID --chapters ID[,ID...]
       [--files PATH ...] [--part production|tests]

Writes WORKSPACE/briefs/bundle-ID-1.md ... and WORKSPACE/briefs/bundle-ID.json.
The pass's files are those `data/passage-candidates.json` proposes for its
chapters, those `content/files*.json` assigns to them, and any named with
--files. A bundle opens with the pass, the decisions and decision-log
entries that touch it, the prior findings, the commits and the description,
then lists each file, production first, then tests, then records: its
candidates and moves, and its changed lines with the block around each
change, folding the rest. With --part production, only production files
are listed; with --part tests, only tests and records.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from build import (
    DEFAULT_LAYERS,
    RECORDS_LAYER,
    TESTS_LAYER,
    clusters_of,
    concatenated,
    counted,
    layer_of,
    load_json,
    read_content,
)

PART_LINES = 1_800
PART_BYTES = 80_000
CONTEXT_LINES = 30
WHOLE_BLOCK_LINES = 120
TITLE_LINES = 2
TITLE_BYTES = 120
CANDIDATES = "data/passage-candidates.json"
UNASSIGNED = ""
LINE_CHARS = 400
CROSS_CUTTING = "d-design-"
CLOSERS = (")", "]", "}", "end")
LISTING_ORDER = {TESTS_LAYER: 1, RECORDS_LAYER: 2}
PRODUCTION_PART, TESTS_PART = "production", "tests"
MINUS = "\u2212"
HEADING = re.compile(r"^#{1,4} ")
PASS_ID = re.compile(r"[0-9A-Za-z_-]+")
OWN_HEADING_LEVELS = "##"


@dataclass(frozen=True)
class Row:
    mark: str
    base: int | None
    head: int | None
    text: str

    @property
    def changed(self) -> bool:
        return self.mark != " "

    def line(self) -> str:
        number = self.base if self.mark == "-" else self.head
        return f"{number:>5}{self.mark} {readable(self.text)}"


def readable(text: str) -> str:
    left_out = len(text) - LINE_CHARS
    if left_out <= 0:
        return text
    return f"{text[:LINE_CHARS]} ⋯ {left_out:,} more characters"


@dataclass(frozen=True)
class Gap:
    first: int
    last: int


@dataclass(frozen=True)
class Move:
    source: str
    source_start: int
    source_end: int
    destination: str
    start: int
    end: int

    def holds_removed(self, path: str, row: Row) -> bool:
        return (
            row.mark == "-"
            and path == self.source
            and self.source_start <= (row.base or 0) <= self.source_end
        )


@dataclass(frozen=True)
class Fold:
    first: int
    last: int
    side: str
    moved_to: Move | None = None

    def line(self) -> str:
        count = self.last - self.first + 1
        if self.moved_to:
            move = self.moved_to
            return (
                f"      ⋯ {count} removed lines moved to "
                f"{move.destination}:{move.start}-{move.end}"
            )
        return (
            f"      ⋯ {count} unchanged lines "
            f"({self.side} {self.first}-{self.last})"
        )


@dataclass(frozen=True)
class Section:
    heading: str
    lead: tuple[str, ...] = ()
    rows: tuple[str, ...] = ()
    fenced: bool = False

    def fence(self) -> str:
        longest = max(
            (len(run) for row in self.rows for run in re.findall("`+", row)),
            default=0,
        )
        return "`" * max(3, longest + 1)

    def rendered(self, rows: tuple[str, ...], continued: bool) -> str:
        heading = f"{self.heading} (continued)" if continued else self.heading
        lines = [heading, ""]
        if not continued and self.lead:
            lines += [*self.lead, ""]
        if self.fenced:
            lines += [self.fence(), *rows, self.fence()]
        else:
            lines += list(rows)
        return "\n".join(lines) + "\n\n"

    def chunks(self, lines: int, size: int) -> list[str]:
        whole = self.rendered(self.rows, continued=False)
        if fits(whole, lines, size):
            return [whole]
        pieces: list[str] = []
        taken: list[str] = []
        for row in self.rows:
            trial = self.rendered((*taken, row), continued=bool(pieces))
            if taken and not fits(trial, lines, size):
                pieces.append(self.rendered(tuple(taken), bool(pieces)))
                taken = []
            taken.append(row)
        if taken or not pieces:
            pieces.append(self.rendered(tuple(taken), bool(pieces)))
        return pieces


def fits(text: str, lines: int, size: int) -> bool:
    return text.count("\n") <= lines and len(text.encode()) <= size


@dataclass
class Context:
    root: Path
    pass_id: str
    chapters: list[str]
    diff: dict
    layers: list[dict]
    candidates: dict | None
    files: list[str] = field(default_factory=list)

    def entry(self, path: str) -> dict:
        return self.diff[path]

    def layer(self, path: str) -> str:
        return layer_of(path, self.layers)

    def changed(self, path: str) -> int:
        entry = self.entry(path)
        return entry.get("add", 0) + entry.get("del", 0)

    def moves(self) -> list[Move]:
        return [
            Move(
                move["from"]["path"],
                move["from"]["start"],
                move["from"]["end"],
                path,
                move["start"],
                move["end"],
            )
            for path, entry in self.diff.items()
            for move in entry.get("moves", [])
        ]

    def read_candidates(self, path: str) -> list[dict]:
        chapters = (self.candidates or {}).get("chapters", {})
        return [
            candidate
            for chapter in [*self.chapters, UNASSIGNED]
            for candidate in chapters.get(chapter, [])
            if candidate.get("file") == path
        ]

    def regions(self, path: str) -> list[dict]:
        return [
            region
            for region in (self.candidates or {}).get("regions", [])
            if any(span.get("file") == path for span in region["spans"])
        ]


def rows_of(entry: dict) -> list[Row | Gap]:
    rows: list[Row | Gap] = []
    next_head = 1
    for hunk in entry.get("hunks", []):
        base, head = hunk["o"], hunk["n"]
        if head > next_head:
            rows.append(Gap(next_head, head - 1))
        for line in hunk["l"]:
            mark, text = line[0], line[1:]
            if mark == "-":
                rows.append(Row(mark, base, None, text))
                base += 1
            elif mark == "+":
                rows.append(Row(mark, None, head, text))
                head += 1
            else:
                rows.append(Row(" ", base, head, text))
                base, head = base + 1, head + 1
        next_head = head
    return rows


def indentation(text: str) -> int:
    expanded = text.expandtabs(4)
    return len(expanded) - len(expanded.lstrip())


def enclosing_block(texts: list[str], at: int) -> tuple[int, int] | None:
    """Return the first and last row of the block holding a row, by indent."""
    level = indentation(texts[at])
    opener = next(
        (
            j
            for j in range(at - 1, -1, -1)
            if texts[j].strip() and indentation(texts[j]) < level
        ),
        None,
    )
    if opener is None:
        return None
    floor = indentation(texts[opener])
    last = len(texts) - 1
    for k in range(at + 1, len(texts)):
        if texts[k].strip() and indentation(texts[k]) <= floor:
            closes = texts[k].strip().startswith(CLOSERS)
            last = k if closes else k - 1
            break
    while last > at and not texts[last].strip():
        last -= 1
    return opener, last


@dataclass(frozen=True)
class Kept:
    rows: set[int]
    breadcrumbs: dict[int, int]


def kept_rows(rows: list[Row], moved_away: dict[int, Move]) -> Kept:
    texts = [row.text for row in rows]
    kept: set[int] = set()
    breadcrumbs: dict[int, int] = {}
    for at, row in enumerate(rows):
        if not row.changed or at in moved_away:
            continue
        enclosing = enclosing_block(texts, at)
        first, last = enclosing or (0, len(rows) - 1)
        if last - first + 1 <= WHOLE_BLOCK_LINES:
            kept.update(range(first, last + 1))
            continue
        near = range(
            max(first, at - CONTEXT_LINES), min(last, at + CONTEXT_LINES) + 1
        )
        kept.update(near)
        if enclosing and near.start > first:
            breadcrumbs.setdefault(near.start, first)
    kept -= moved_away.keys()
    for start in list(breadcrumbs):
        if start - 1 in kept:
            del breadcrumbs[start]
    return Kept(kept, breadcrumbs)


def breadcrumb(row: Row) -> str:
    where = f"base {row.base}" if row.mark == "-" else f"head {row.head}"
    return f"      ⋮ in `{row.text.strip()}` ({where})"


def folded(rows: list[Row], moved_away: dict[int, Move]) -> list[str]:
    kept = kept_rows(rows, moved_away)
    listing: list[str] = []
    at = 0
    while at < len(rows):
        if at in kept.rows:
            if at in kept.breadcrumbs:
                listing.append(breadcrumb(rows[kept.breadcrumbs[at]]))
            listing.append(rows[at].line())
            at += 1
            continue
        move = moved_away.get(at)
        end = at
        while (
            end + 1 < len(rows)
            and end + 1 not in kept.rows
            and moved_away.get(end + 1) == move
        ):
            end += 1
        if move:
            fold = Fold(rows[at].base or 0, rows[end].base or 0, "base", move)
        else:
            fold = Fold(rows[at].head or 0, rows[end].head or 0, "head")
        listing.append(fold.line())
        at = end + 1
    return listing


def hunks_only(rows: list[Row | Gap]) -> list[str]:
    return [
        Fold(row.first, row.last, "head").line()
        if isinstance(row, Gap)
        else row.line()
        for row in rows
    ]


def file_rows(path: str, context: Context) -> list[str]:
    entry = context.entry(path)
    rows = rows_of(entry)
    if entry.get("full") is False:
        return hunks_only(rows)
    lines = [row for row in rows if isinstance(row, Row)]
    moves = context.moves()
    moved_away = {
        at: move
        for at, row in enumerate(lines)
        for move in moves
        if move.holds_removed(path, row)
    }
    return folded(lines, moved_away)


def summary_line(path: str, context: Context) -> str:
    entry = context.entry(path)
    facts = [entry.get("status", "modified")]
    if entry.get("renamedFrom"):
        facts.append(f"renamed from `{entry['renamedFrom']}`")
    facts += [
        f"layer {context.layer(path)}",
        f"+{entry.get('add', 0)} {MINUS}{entry.get('del', 0)}",
    ]
    return " · ".join(facts)


def candidate_line(candidate: dict) -> str:
    span = f"`{candidate['side']}:{candidate['start']}-{candidate['end']}`"
    if candidate.get("anchor"):
        span += f" at `{candidate['anchor']}`"
    span += f", {counted(candidate.get('lines', 0), 'line')}"
    return f"- {span}, test" if candidate.get("test") else f"- {span}"


def evidence_words(value: object) -> str:
    if isinstance(value, list):
        return ", ".join(map(evidence_words, value))
    if isinstance(value, dict):
        return ", ".join(f"{k} {evidence_words(v)}" for k, v in value.items())
    return f"`{value}`"


def claim_words(claim: dict) -> str:
    evidence = "; ".join(
        f"{name} {evidence_words(value)}"
        for name, value in claim.items()
        if name != "kind"
    )
    return f"{claim.get('kind')} ({evidence})" if evidence else claim["kind"]


def region_line(region: dict) -> str:
    standing = (
        f"; does not hold: {'; '.join(region['problems'])}"
        if region.get("problems")
        else ""
    )
    return (
        f"- region: {claim_words(region['claim'])}, "
        f"{region.get('covers', 0)} lines covered, "
        f"{region.get('toRead', 0)} left to read{standing}"
    )


def move_lines(path: str, context: Context) -> list[str]:
    moves = context.moves()
    return [
        f"- moved in: `new:{move.start}-{move.end}` from "
        f"`{move.source}:{move.source_start}-{move.source_end}`"
        for move in moves
        if move.destination == path
    ] + [
        f"- moved out: `old:{move.source_start}-{move.source_end}` to "
        f"`{move.destination}:{move.start}-{move.end}`"
        for move in moves
        if move.source == path
    ]


def spans_whole(region: dict, path: str) -> bool:
    return any(
        span.get("file") == path and "start" not in span
        for span in region["spans"]
    )


def confirmed_whole(path: str, context: Context) -> bool:
    return any(
        not region.get("problems")
        and spans_whole(region, path)
        and (context.layer(path) == RECORDS_LAYER or not region.get("toRead"))
        for region in context.regions(path)
    )


def planned_lines(path: str, context: Context) -> list[str]:
    candidates = [
        *map(candidate_line, context.read_candidates(path)),
        *map(region_line, context.regions(path)),
    ]
    planned = ["Candidates:", *candidates] if candidates else []
    return planned + move_lines(path, context)


def file_listing(path: str, context: Context) -> Section:
    lead = [summary_line(path, context)]
    planned = planned_lines(path, context)
    if planned:
        lead += ["", *planned]
    if confirmed_whole(path, context):
        lead += ["", f"Its lines are the claim's to confirm: `head/{path}`."]
        return Section(f"## `{path}`", tuple(lead))
    rows = tuple(file_rows(path, context))
    return Section(f"## `{path}`", tuple(lead), rows, fenced=True)


def pass_section(context: Context) -> Section:
    changed = sum(context.changed(path) for path in context.files)
    return Section(
        "## The pass",
        rows=(
            f"Pass `{context.pass_id}` reads chapters "
            f"{', '.join(context.chapters)}: {len(context.files)} files, "
            f"{changed:,} changed lines.",
            "",
            *(
                f"- `{path}` {summary_line(path, context)}"
                for path in context.files
            ),
        ),
    )


def register_lines(context: Context) -> list[str]:
    design = read_content(context.root / "content/design.json", dict, [])
    return [
        f"- `{decision['id']}`"
        + (f" ({decision['chapter']})" if decision.get("chapter") else "")
        + f": {decision.get('decision', '')}"
        for decision in (design or {}).get("decisions", [])
        if isinstance(decision, dict)
        and isinstance(decision.get("id"), str)
        and (
            decision.get("chapter") in context.chapters
            or decision["id"].startswith(CROSS_CUTTING)
        )
    ]


def logged_lines(context: Context) -> list[str]:
    log = read_content(context.root / "data/decision-log.json", dict, [])
    lines = []
    for entry in (log or {}).get("entries", []):
        places = [
            place
            for place in entry.get("enforcedAt", [])
            if place.get("file") in context.files
        ]
        if not places:
            continue
        facts = [f"- **{entry['id']}** {entry.get('decision', '')}"]
        facts.append(f"({entry.get('status') or 'no status'}).")
        if entry.get("why"):
            facts.append(f"Why: {entry['why']}")
        if entry.get("cost"):
            facts.append(f"Cost: {entry['cost']}")
        anchors = "; ".join(
            f"`{place['file']}` at `{place.get('anchor', '')}`"
            for place in places
        )
        facts.append(f"Enforced at: {anchors}.")
        lines.append(" ".join(facts))
    return lines


def decisions_section(context: Context) -> Section:
    register = register_lines(context) or ["None declared yet."]
    logged = logged_lines(context) or ["None enforced in these files."]
    return Section(
        "## Decisions",
        rows=(
            "The register:",
            "",
            *register,
            "",
            "Decision-log entries enforced in these files:",
            "",
            *logged,
        ),
    )


def place_of(finding: dict) -> str:
    return (
        f"`{finding.get('file')}:{finding.get('start')}-{finding.get('end')}`"
    )


def finding_title(finding: dict) -> str:
    return finding.get("title") or finding.get("summary") or ""


def finding_in_full(finding: dict, role: str) -> list[str]:
    lenses = ", ".join(finding.get("lenses", []))
    return [
        f"### {role}{finding['id']}: {finding_title(finding)}",
        "",
        f"{place_of(finding)} · {lenses}",
        "",
        *beneath_the_bundles_headings(
            str(finding.get("body", "")).splitlines()
        ),
        "",
    ]


def role_in(finding: dict, leader: str, cluster: list[dict]) -> str:
    if len(cluster) == 1:
        return ""
    return "Leader " if finding["id"] == leader else "Member "


def findings_section(context: Context) -> Section | None:
    findings = read_content(context.root / "content/findings.json", list, [])
    if not findings:
        return None
    leader_of, _ = clusters_of(findings, [])
    clusters: dict[str, list[dict]] = {}
    for finding in findings:
        clusters.setdefault(
            leader_of.get(finding["id"], finding["id"]), []
        ).append(finding)
    rows: list[str] = []
    others: list[str] = []
    for leader, members in clusters.items():
        if any(member.get("file") in context.files for member in members):
            for member in members:
                rows += finding_in_full(
                    member, role_in(member, leader, members)
                )
        else:
            others += [
                f"- {member['id']} {finding_title(member)} ({place_of(member)})"
                for member in members
            ]
    if others:
        rows += ["### Elsewhere", "", *others]
    return Section("## Prior findings", rows=tuple(rows))


def commits_section(context: Context) -> Section | None:
    commits = load_json(context.root / "data/commits.json", {})
    rows = []
    for commit in commits.get("commits", []):
        touched = [
            path
            for file in commit.get("files", [])
            if (path := file.get("headPath") or file.get("path"))
            in context.files
        ]
        if touched:
            files = ", ".join(f"`{path}`" for path in touched)
            rows.append(
                f"- `{commit['sha'][:7]}` {commit.get('subject', '')} — {files}"
            )
    return Section("## Commits", rows=tuple(rows)) if rows else None


def description_section(context: Context) -> Section | None:
    described = context.root / "data/pr-description.md"
    if not described.exists():
        return None
    return Section(
        "## The description",
        rows=beneath_the_bundles_headings(described.read_text().splitlines()),
    )


def beneath_the_bundles_headings(lines: list[str]) -> tuple[str, ...]:
    return tuple(
        OWN_HEADING_LEVELS + line if HEADING.match(line) else line
        for line in lines
    )


def preamble(context: Context) -> list[Section]:
    sections = [
        pass_section(context),
        decisions_section(context),
        findings_section(context),
        commits_section(context),
        description_section(context),
    ]
    return [section for section in sections if section]


def parts(sections: list[Section]) -> list[str]:
    """Pack sections into parts, splitting at section boundaries if they can."""
    lines, size = PART_LINES - TITLE_LINES, PART_BYTES - TITLE_BYTES
    packed: list[list[str]] = [[]]
    for section in sections:
        for chunk in section.chunks(lines, size):
            trial = "".join([*packed[-1], chunk])
            if packed[-1] and not fits(trial, lines, size):
                packed.append([])
            packed[-1].append(chunk)
    return ["".join(chunks).rstrip("\n") + "\n" for chunks in packed]


def titled(pass_id: str, bodies: list[str]) -> list[str]:
    return [
        f"# Bundle for pass {pass_id}, part {n} of {len(bodies)}\n\n{body}"
        for n, body in enumerate(bodies, 1)
    ]


def listing_order(path: str, context: Context) -> int:
    return LISTING_ORDER.get(context.layer(path), 0)


def files_of_the_pass(context: Context, named: list[str]) -> list[str]:
    chosen = set(named)
    chapters = (context.candidates or {}).get("chapters", {})
    chosen |= {
        candidate["file"]
        for chapter in context.chapters
        for candidate in chapters.get(chapter, [])
    }
    summaries = concatenated(
        context.root / "content", "files*.json", "file summary", []
    )
    chosen |= {
        summary["path"]
        for summary in summaries
        if summary.get("chapter") in context.chapters
    }
    in_diff = [path for path in context.diff if path in chosen]
    return sorted(in_diff, key=lambda path: listing_order(path, context))


def listed_in_part(path: str, context: Context, part: str | None) -> bool:
    in_production = listing_order(path, context) == 0
    if part == PRODUCTION_PART:
        return in_production
    return part != TESTS_PART or not in_production


def context_at(root: Path, pass_id: str, chapters: list[str]) -> Context:
    manifest = read_content(root / "explore.json", dict, []) or {}
    candidates = root / CANDIDATES
    return Context(
        root,
        pass_id,
        chapters,
        load_json(root / "data/diff.json", {}),
        list(manifest.get("layers") or DEFAULT_LAYERS),
        load_json(candidates, {}) if candidates.exists() else None,
    )


def bundle(
    root: Path,
    pass_id: str,
    chapters: list[str],
    files: list[str],
    part: str | None,
) -> dict:
    """Write the bundle's parts and return its manifest."""
    context = context_at(root, pass_id, chapters)
    context.files = [
        path
        for path in files_of_the_pass(context, files)
        if listed_in_part(path, context, part)
    ]
    sections = preamble(context) + [
        file_listing(path, context) for path in context.files
    ]
    written = titled(pass_id, parts(sections))
    briefs = root / "briefs"
    briefs.mkdir(exist_ok=True)
    names = [f"bundle-{pass_id}-{n}.md" for n in range(1, len(written) + 1)]
    for name, text in zip(names, written, strict=True):
        (briefs / name).write_text(text)
    manifest = {
        "pass": pass_id,
        "chapters": chapters,
        "files": [
            {"path": path, "changed": context.changed(path)}
            for path in context.files
        ],
        "parts": names,
        "changedLines": sum(context.changed(path) for path in context.files),
    }
    (briefs / f"bundle-{pass_id}.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    return manifest


def ids_in(given: list[str]) -> list[str]:
    return [
        ident.strip()
        for each in given
        for ident in each.split(",")
        if ident.strip()
    ]


def pass_id(given: str) -> str:
    """Accept a pass id only as a plain name, since it names the files."""
    if not PASS_ID.fullmatch(given):
        message = f"{given!r} is not a plain name"
        raise argparse.ArgumentTypeError(message)
    return given


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--pass", dest="pass_id", type=pass_id, required=True)
    parser.add_argument("--chapters", action="append", required=True)
    parser.add_argument("--files", nargs="*", action="extend", default=[])
    parser.add_argument("--part", choices=[PRODUCTION_PART, TESTS_PART])
    args = parser.parse_args(argv)
    manifest = bundle(
        args.workspace,
        args.pass_id,
        ids_in(args.chapters),
        args.files,
        args.part,
    )
    print(
        f"wrote {len(manifest['parts'])} parts to {args.workspace / 'briefs'}: "
        f"{len(manifest['files'])} files, "
        f"{manifest['changedLines']:,} changed lines"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
