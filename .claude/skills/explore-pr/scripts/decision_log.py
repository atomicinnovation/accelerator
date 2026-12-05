"""Read the decision log implement-plan keeps at the end of a plan.

Usage: decision_log.py PLAN_PATH WORKSPACE

PLAN_PATH is the plan's repository path. Its head copy under WORKSPACE/head/
is read when the pull request changes the plan, and the working tree's copy
otherwise. WORKSPACE/data/decision-log.json is written only when the plan
has a `## Decision Log` section: a plan without one is the normal case, and
any earlier file is removed.
"""

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

USAGE = "Usage: decision_log.py PLAN_PATH WORKSPACE"
LOG_HEADING = "## Decision Log"
OPENING_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
NEXT_SECTION = re.compile(r"^## ")
NEXT_HEADING = re.compile(r"^#{1,3} ")
ENTRY_HEADING = re.compile(r"^### (D\d+): (.+?)\s*$")
FIELD = re.compile(r"^- \*\*([A-Za-z ]+)\*\*:\s*(.*?)\s*$")
NESTED_VALUE = re.compile(r"^ {2,}- (.+?)\s*$")
CONTINUATION = re.compile(r"^ {2,}(\S.*?)\s*$")
CODE_SPAN = re.compile(r"^(`+) ?(.*?) ?\1$")
LOCATION_JOIN = re.compile(r"\s+(?:—|--)\s+")
SUPERSEDED = re.compile(r"^superseded by (D\d+)$")
ENTRY_ID = re.compile(r"D\d+")
DECIDED_IN = ("plan", "implementation")
REQUIRED = ("Decided in", "Status", "Why", "Enforced at")
NONE = "none"


def plan_text(plan: str, workspace: Path) -> tuple[str, bool]:
    head = workspace / "head" / plan
    if head.is_file():
        return head.read_text(encoding="utf-8"), True
    return Path(plan).read_text(encoding="utf-8"), False


def closes(line: str, fence: str) -> bool:
    stripped = line.strip()
    return stripped.startswith(fence) and stripped == stripped[0] * len(
        stripped
    )


def outside_fences(lines: list[str]) -> list[int]:
    """Return the indices of the lines outside fenced code blocks.

    A fence closes only on a bare run of its own character at least as long
    as the one that opened it, so a longer fence can quote a shorter one.
    """
    fence = None
    indices = []
    for index, line in enumerate(lines):
        if fence:
            if closes(line, fence):
                fence = None
        elif opening := OPENING_FENCE.match(line):
            fence = opening[1]
        else:
            indices.append(index)
    return indices


def log_lines(lines: list[str]) -> list[int] | None:
    prose = outside_fences(lines)
    headings = [i for i in prose if lines[i].rstrip() == LOG_HEADING]
    if not headings:
        return None
    start = headings[-1] + 1
    end = next(
        (i for i in prose if i >= start and NEXT_SECTION.match(lines[i])),
        len(lines),
    )
    return [i for i in prose if start <= i < end]


def entry_blocks(
    lines: list[str], section: list[int]
) -> Iterator[tuple[str, str, int, list[str]]]:
    headings = [i for i in section if NEXT_HEADING.match(lines[i])]
    for position, first in enumerate(headings):
        heading = ENTRY_HEADING.match(lines[first])
        if not heading:
            continue
        following = headings[position + 1 : position + 2]
        last = following[0] if following else section[-1] + 1
        yield heading[1], heading[2], first, lines[first:last]


def fields(block: list[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    values: list[str] = []
    for line in block[1:]:
        if field := FIELD.match(line):
            values = found.setdefault(field[1], [])
            if field[2]:
                values.append(field[2])
        elif nested := NESTED_VALUE.match(line):
            values.append(nested[1])
        elif (more := CONTINUATION.match(line)) and values:
            values[-1] = f"{values[-1]} {more[1]}"
    return found


def unquoted(text: str) -> str:
    span = CODE_SPAN.match(text.strip())
    return span[2] if span else text.strip()


def location(text: str) -> dict | None:
    parts = LOCATION_JOIN.split(text, maxsplit=1)
    if len(parts) != 2:
        return None
    path, anchor = parts
    return {"file": unquoted(path), "anchor": unquoted(anchor)}


def text_of(found: dict[str, list[str]], label: str) -> str | None:
    return " ".join(found[label]) if found.get(label) else None


def standing(status: str | None) -> tuple[str | None, str | None]:
    superseded = SUPERSEDED.match(status or "")
    if superseded:
        return "superseded", superseded[1]
    return status, None


def span(plan: str, first: int, block: list[str]) -> dict:
    written = [offset for offset, line in enumerate(block) if line.strip()]
    return {
        "file": plan,
        "side": "new",
        "start": first + 1,
        "end": first + written[-1] + 1,
        "anchor": block[0].rstrip(),
    }


def entry_problems(entry_id: str, found: dict, entry: dict) -> list[str]:
    problems = [
        f"{entry_id}: no {label}" for label in REQUIRED if not found.get(label)
    ]
    if entry["decidedIn"] not in (None, *DECIDED_IN):
        problems.append(
            f'{entry_id}: Decided in "{entry["decidedIn"]}" is neither '
            "plan nor implementation"
        )
    if entry["status"] not in (None, "active", "superseded"):
        problems.append(
            f'{entry_id}: Status "{entry["status"]}" is neither active nor '
            "superseded by D<n>"
        )
    problems += [
        f'{entry_id}: Enforced at "{value}" names no anchor'
        for value in found.get("Enforced at", [])
        if location(value) is None
    ]
    return problems


def entry(
    plan: str, entry_id: str, decision: str, first: int, block: list[str]
) -> tuple[dict, list[str]]:
    found = fields(block)
    status, superseded_by = standing(text_of(found, "Status"))
    pinned = [unquoted(value) for value in found.get("Pinned by", [])]
    built = {
        "id": entry_id,
        "decision": decision,
        "decidedIn": text_of(found, "Decided in"),
        "status": status,
        "supersededBy": superseded_by,
        "supersedes": ENTRY_ID.findall(text_of(found, "Supersedes") or ""),
        "alternatives": found.get("Alternatives", []),
        "why": text_of(found, "Why"),
        "cost": text_of(found, "Cost"),
        "enforcedAt": [
            place
            for value in found.get("Enforced at", [])
            if (place := location(value))
        ],
        "pinnedBy": [] if pinned == [NONE] else pinned,
        "span": span(plan, first, block),
    }
    return built, entry_problems(entry_id, found, built)


def cross_entry_problems(entries: list[dict]) -> list[str]:
    ids = [each["id"] for each in entries]
    problems = [
        f"{entry_id}: {ids.count(entry_id)} entries share this id"
        for entry_id in dict.fromkeys(ids)
        if ids.count(entry_id) > 1
    ]
    for each in entries:
        named = [each["supersededBy"], *each["supersedes"]]
        problems += [
            f"{each['id']}: names {other}, which is not in the log"
            for other in named
            if other and other not in ids
        ]
    return problems


def decision_log(plan: str, text: str, in_pull_request: bool) -> dict | None:
    """Return the plan's decision log as data, or None when it keeps none."""
    lines = text.splitlines()
    section = log_lines(lines)
    if section is None:
        return None
    entries, problems = [], []
    for entry_id, decision, first, block in entry_blocks(lines, section):
        built, found = entry(plan, entry_id, decision, first, block)
        entries.append(built)
        problems += found
    return {
        "plan": plan,
        "inPullRequest": in_pull_request,
        "entries": entries,
        "problems": problems + cross_entry_problems(entries),
    }


def counted(number: int, noun: str, plural: str) -> str:
    return f"{number} {noun if number == 1 else plural}"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    plan, workspace = argv[0], Path(argv[1])
    try:
        text, in_pull_request = plan_text(plan, workspace)
    except OSError as error:
        print(
            f"{plan}: cannot read the plan: {error.strerror}", file=sys.stderr
        )
        return 2
    out = workspace / "data/decision-log.json"
    log = decision_log(plan, text, in_pull_request)
    if log is None:
        out.unlink(missing_ok=True)
        print(f"{plan}: no decision log; the passes reconstruct the reasons")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(log, indent=1, ensure_ascii=False))
    entries = log["entries"]
    active = sum(1 for each in entries if each["status"] == "active")
    print(
        f"{plan}: {counted(len(entries), 'entry', 'entries')}, {active} active"
    )
    for problem in log["problems"]:
        print(f"note: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
