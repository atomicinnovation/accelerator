"""Assemble an explore-pr page from a workspace.

Usage: build.py WORKSPACE [--out FILE] [--hosted DIR] [--page FILE]
       [--reanchor] [--check [--about ID ...]]

WORKSPACE holds `explore.json` (the manifest), `content/*.json`,
`data/diff.json`, `data/commits.json`, `data/outside-definitions.json` and
`views/*.js`. By default the
result is one self-contained HTML file, with the libraries, data and custom
views inlined, that opens from `file://`. `--hosted DIR` writes the split
layout a static host or a claude.ai artifact serves instead: `index.html`,
`content.json`, `diff.json`, `symbols.json` and, when the workspace has
them, `commits.json`, with the libraries loaded from their CDNs. `--page`
replaces the bundled page shell with a workspace copy. `--reanchor` first
moves every passage and ledger row whose anchor now sits on one other line
of its file, rewriting the content files that hold them. `--check` writes
no page and keeps no head: it prints the remarks, with `--about` only those
naming the chapters, passages or ledger prefixes given, and their words.
"""

import argparse
import base64
import hashlib
import html
import itertools
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import cached_property
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import symbols
import test_families
from wording import content_words, overlap

ASSETS = Path(__file__).resolve().parent.parent / "assets"
DATA_MARKER = "<!-- explore-pr:data -->"
VIEWS_MARKER = "<!-- explore-pr:views -->"
MODELS_MARKER = "<!-- explore-pr:models -->"
KIT = ASSETS.parent.parent / "diagram-kit"
KIT_MODULES = (
    "lib/font-metrics.js",
    "lib/text.js",
    "lib/shapes.js",
    "lib/render.js",
    "lib/trace.js",
    "lib/html.js",
    "../draw-matrix/notation.js",
    "../draw-tree/notation.js",
    "../draw-timeline/notation.js",
)
KIT_FONT_FAMILIES = {
    "ibm-plex-sans": "IBM Plex Sans",
    "jetbrains-mono": "JetBrains Mono",
}
COVERAGE_MODEL = ASSETS / "review-coverage.js"
PROSE_REFERENCES_MODEL = ASSETS / "prose-references.js"
PASSAGE_EVIDENCE_MODEL = ASSETS / "passage-evidence.js"
REVIEW_SECTIONS_MODEL = ASSETS / "review-sections.js"
CATALOGUE_MODEL = ASSETS / "catalogue.js"
REVIEW_NOTES_MODEL = ASSETS / "review-notes.js"
TARGET_RENAMES_MODEL = ASSETS / "target-renames.js"
READINESS_MODEL = ASSETS / "readiness.js"
FILE_NAVIGATOR_MODEL = ASSETS / "file-navigator.js"
BULK_VERDICTS_MODEL = ASSETS / "bulk-verdicts.js"
REVIEW_KEYS_MODEL = ASSETS / "review-keys.js"
ITEM_ADDRESSES_MODEL = ASSETS / "item-addresses.js"
VERDICT_MARKS_MODEL = ASSETS / "verdict-marks.js"
PASSAGE_TERMS_MODEL = ASSETS / "passage-terms.js"
PEEK_PLACEMENT_MODEL = ASSETS / "peek-placement.js"
SAVING_MODEL = ASSETS / "saving.js"
REVIEW_PACE_MODEL = ASSETS / "review-pace.js"
REVIEW_ACTIVITY_MODEL = ASSETS / "review-activity.js"
RECHECKS_MODEL = ASSETS / "rechecks.js"
READING_FRAMES_MODEL = ASSETS / "reading-frames.js"
MOVED_LINES_MODEL = ASSETS / "moved-lines.js"
SYMBOL_INDEX_MODEL = ASSETS / "symbol-index.js"
TEST_PINS_MODEL = ASSETS / "test-pins.js"
TEST_FAMILIES_MODEL = ASSETS / "test-families.js"
DECK_RELEASE_MODEL = ASSETS / "deck-release.js"
PLACE_MEMORY_MODEL = ASSETS / "place-memory.js"
ASKING_MODEL = ASSETS / "asking.js"
SKELETONS_MODEL = ASSETS / "skeletons.js"
TITLE_PLACEHOLDER = "__EXPLORE_PR_TITLE__"
LIBRARIES = {
    "marked": (
        '<script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/'
        'marked.min.js"></script>',
        "vendor/marked.min.js",
    ),
    "highlight": (
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/'
        '11.9.0/highlight.min.js"></script>',
        "vendor/highlight.min.js",
    ),
}
DEFAULT_LAYERS = (
    {"id": "prod", "label": "Production code", "fallback": True},
    {
        "id": "tests",
        "label": "Tests",
        "match": (
            r"(^|/)(tests?|specs?|__tests__)/",
            r"(^|/)test_[^/]+$",
            r"[._-](test|spec)\.[^/.]+$",
        ),
    },
    {
        "id": "build",
        "label": "Build, CI and config",
        "match": (
            r"(^|/)\.github/",
            r"(^|/)(Makefile|Dockerfile|Justfile)$",
            r"\.(lock|toml|ya?ml|json|cfg|ini|gradle)$",
            r"(^|/)go\.(mod|sum)$",
        ),
    },
    {
        "id": "records",
        "label": "Docs and records",
        "match": (r"\.(md|mdx|rst|adoc|txt)$", r"^(docs?|meta)/"),
    },
)
SKELETON_HEAD = (
    '<!doctype html><html lang="en-GB"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1,'
    'viewport-fit=cover"><style>:root{color-scheme:light;'
    "padding-top:env(safe-area-inset-top);"
    "padding-bottom:env(safe-area-inset-bottom)}"
    "body{margin:0;font:14px system-ui}img{max-width:100%}"
    "[hidden]{display:none!important}</style>"
)
SKELETON_TAIL = "</body></html>\n"


class Note(str):
    """A remark that may stand: unlike a warning, it does not fail the build."""

    __slots__ = ()


def load_json(path: Path, default: object) -> object:
    return json.loads(path.read_text()) if path.exists() else default


JSON_KINDS = {dict: "object", list: "array"}


def read_content(path: Path, kind: type, faults: list[str]) -> object | None:
    """Return a content file's value, or None when it is absent or unusable."""
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text())
    except json.JSONDecodeError as error:
        faults.append(
            f"{path.name}: not valid JSON: {error.msg} at line "
            f"{error.lineno} column {error.colno}"
        )
        return None
    if not isinstance(value, kind):
        faults.append(f"{path.name}: must be a JSON {JSON_KINDS[kind]}")
        return None
    return value


REQUIRED = {
    "passage": {"id": str},
    "read passage": {"id": str, "file": str, "start": int, "end": int},
    "bulk passage": {"id": str, "claim": dict, "spans": list},
    "span": {"file": str},
    "ledger row": {"id": str, "file": str, "line": int},
    "file summary": {"path": str},
    "finding": {"id": str},
    "finding check": {"id": str},
    "observation": {"id": str},
    "accepted risk": {"id": str},
    "re-check": {"target": str, "outcome": str, "said": str, "head": str},
    "check": {"question": str, "problem": str},
    "focus": {"line": int},
    "article section": {"id": str, "heading": str, "blocks": list},
    "prose block": {"md": str},
    "figure block": {"figure": dict},
    "code block": {"file": str, "start": int, "end": int, "anchor": str},
    "aside block": {"refs": list},
    "answer": {
        "ask": str,
        "target": str,
        "question": str,
        "answer": str,
        "head": str,
    },
    "cite": {"where": str, "anchor": str},
}
PASSAGE_PARTS = (("checks", "check"), ("focus", "focus"))
OPTIONAL = {
    "passage": {"start": int, "end": int, "anchorLine": int, "figure": dict},
    "span": {"start": int, "end": int, "anchorLine": int},
    "ledger row": {"start": int, "end": int},
    "code block": {"anchorLine": int},
    "answer": {
        "cites": list,
        "answeredAt": str,
        "folded": str,
        "outdated": str,
    },
    "cite": {"anchorLine": int},
}
DESCRIBED = {
    str: "text",
    int: "a whole number",
    dict: "an object",
    list: "a list",
}
BLOCK_KINDS = ("prose", "figure", "code", "aside")
OBJECT_LISTS = {
    "chapter": (
        "figures",
        "abstractions",
        "decisions",
        "beforeAfter",
        "domain",
        "invariants",
        "risks",
        "stops",
        "passages",
        "tests",
        "findingChecks",
        "observations",
        "ownNotes",
    ),
    "design": (
        "figures",
        "abstractions",
        "decisions",
        "principles",
        "extension",
        "article",
        "observations",
    ),
    "overview": ("figures", "paths"),
    "readiness": ("conditions",),
}


def is_a(value: object, expected: type) -> bool:
    is_flag = isinstance(value, bool)
    return isinstance(value, expected) and not (expected is int and is_flag)


def shape_problem(kind: str, item: object) -> str | None:
    if not isinstance(item, dict):
        return "is not an object"
    missing = [field for field in REQUIRED[kind] if field not in item]
    if missing:
        return f"has no {missing[0]}"
    expected = {**REQUIRED[kind], **OPTIONAL.get(kind, {})}
    mistyped = [
        field
        for field, wanted in expected.items()
        if field in item and not is_a(item[field], wanted)
    ]
    if mistyped:
        return f"{mistyped[0]} must be {DESCRIBED[expected[mistyped[0]]]}"
    return None


def well_formed(
    kind: str, items: list, where: str, faults: list[str]
) -> list[dict]:
    """Keep the items a view can use; report each one that it cannot."""
    kept = []
    for position, item in enumerate(items, 1):
        problem = shape_problem(kind, item)
        if not problem:
            kept.append(item)
            continue
        named = isinstance(item, dict) and isinstance(item.get("id"), str)
        name = item["id"] if named else position
        faults.append(f"{where}: {kind} {name} {problem}; left out")
    return kept


def entries_with(
    name: str | None, entries: object, where: str, faults: list[str]
) -> list:
    """Keep a list's objects, and only those that carry the name it needs."""
    if not isinstance(entries, list):
        faults.append(f"{where} must be a list; left out")
        return []
    kept = []
    for position, entry in enumerate(entries, 1):
        if isinstance(entry, str) and name == "name":
            kept.append(entry)
        elif not isinstance(entry, dict):
            faults.append(
                f"{where} entry {position} is not an object; left out"
            )
        elif name and not isinstance(entry.get(name), str):
            faults.append(f"{where} entry {position} has no {name}; left out")
        else:
            kept.append(entry)
    return kept


def with_lists_of_objects(
    holder: dict, kind: str, where: str, faults: list[str]
) -> dict:
    for field in OBJECT_LISTS[kind]:
        if field in holder:
            holder[field] = entries_with(
                None, holder[field], f"{where}: {field}", faults
            )
    return holder


def well_formed_chapter(chapter: dict, faults: list[str]) -> dict:
    where = f"chapter {chapter['id']}"
    with_lists_of_objects(chapter, "chapter", where, faults)
    for field, kind in (
        ("findingChecks", "finding check"),
        ("observations", "observation"),
    ):
        if field in chapter:
            chapter[field] = well_formed(kind, chapter[field], where, faults)
    chapter["passages"] = passages_of(chapter, faults)
    chapter.pop("stops", None)
    for passage in chapter["passages"]:
        well_formed_passage_parts(passage, faults)
    return chapter


ESSENTIAL, BULK = "essential", "bulk"


def written_passages(chapter: dict) -> list:
    return chapter.get("passages", chapter.get("stops", []))


def passages_of(chapter: dict, faults: list[str]) -> list[dict]:
    """Return a chapter's passages, reading a list of stops as essential."""
    where = f"chapter {chapter['id']}"
    if "stops" in chapter and "passages" in chapter:
        faults.append(f"{where}: write its stops as passages; stops left out")
    passages = well_formed("passage", written_passages(chapter), where, faults)
    return [
        {"weight": ESSENTIAL, **passage}
        for passage in passages
        if names_its_lines(passage, where, faults)
    ]


def is_bulk(passage: dict) -> bool:
    return passage.get("weight") == BULK


def confirmed_in_bulk(chapter: dict) -> bool:
    passages = chapter.get("passages", [])
    return bool(passages) and all(map(is_bulk, passages))


RECORDS_LAYER = "records"


def needs_no_design(chapter: dict, layers: dict[str, str]) -> bool:
    passages = chapter.get("passages", [])
    return bool(passages) and all(
        is_bulk(passage)
        or all(layers.get(path) == RECORDS_LAYER for path in files_of(passage))
        for passage in passages
    )


def names_its_lines(passage: dict, where: str, faults: list[str]) -> bool:
    kind = "bulk passage" if is_bulk(passage) else "read passage"
    problem = shape_problem(kind, passage)
    if problem:
        name = "bulk passage" if is_bulk(passage) else "passage"
        faults.append(f"{where}: {name} {passage['id']} {problem}; left out")
        return False
    if is_bulk(passage):
        passage["spans"] = well_formed(
            "span", passage["spans"], f"passage {passage['id']}", faults
        )
    return True


def essential_passages(chapter: dict) -> list[dict]:
    return [
        passage
        for passage in chapter.get("passages", [])
        if passage.get("weight", ESSENTIAL) == ESSENTIAL
    ]


def well_formed_passage_parts(passage: dict, faults: list[str]) -> None:
    where = f"passage {passage['id']}"
    for field, kind in PASSAGE_PARTS:
        if field in passage:
            entries = entries_with(
                None, passage[field], f"{where}: {field}", faults
            )
            passage[field] = well_formed(kind, entries, where, faults)


def usable_block(
    block: dict, position: int, where: str, faults: list[str]
) -> bool:
    kind = block.get("kind")
    if kind not in BLOCK_KINDS:
        faults.append(
            f'{where}: block {position}: kind "{kind}" is not one of '
            f"{', '.join(BLOCK_KINDS)}; left out"
        )
        return False
    problem = shape_problem(f"{kind} block", block)
    if problem:
        faults.append(f"{where}: {kind} block {position} {problem}; left out")
    return not problem


def well_formed_design(design: dict, faults: list[str]) -> dict:
    """Keep the observations and the article parts a view can use."""
    if "observations" in design:
        design["observations"] = well_formed(
            "observation", design["observations"], "design", faults
        )
    if "article" not in design:
        return design
    sections = well_formed(
        "article section", design["article"], "design", faults
    )
    for section in sections:
        where = f"design article {section['id']}"
        blocks = entries_with(
            None, section["blocks"], f"{where}: blocks", faults
        )
        section["blocks"] = [
            block
            for position, block in enumerate(blocks, 1)
            if usable_block(block, position, where, faults)
        ]
    design["article"] = sections
    return design


def article_blocks(design: dict) -> Iterator[tuple[str, dict]]:
    """Yield the name and the block of every block in the design's article."""
    for section in design.get("article", []):
        for position, block in enumerate(section.get("blocks", []), 1):
            kind = block.get("kind")
            yield f"article {section.get('id')} {kind} block {position}", block


def excerpts(design: dict) -> Iterator[tuple[str, dict]]:
    for name, block in article_blocks(design):
        if block.get("kind") == "code" and not shape_problem(
            "code block", block
        ):
            yield name, block


def layer_of(path: str, layers: list[dict]) -> str:
    for layer in layers:
        if layer.get("fallback"):
            continue
        if any(re.search(rule, path) for rule in layer.get("match", ())):
            return layer["id"]
    return next(layer["id"] for layer in layers if layer.get("fallback"))


def last_line(entry: dict, side: str) -> int:
    last = 0
    for hunk in entry.get("hunks", []):
        old, new = hunk["o"], hunk["n"]
        for line in hunk["l"]:
            old += line[0] != "+"
            new += line[0] != "-"
        last = max(last, (new if side == "new" else old) - 1)
    return last


TESTS_FILE = re.compile(r"tests-(?P<chapter>[a-z0-9-]+)\.json")
TESTS_FILE_LISTS = ("passages", "tests")


def tests_parts(content: Path, faults: list[str]) -> dict[str, dict]:
    """Return each tests file a tests pass wrote, by the chapter it ends."""
    parts = {}
    for path in sorted(content.glob("tests-*.json")):
        named = TESTS_FILE.fullmatch(path.name)
        part = read_content(path, dict, faults) if named else None
        if part is None:
            continue
        for field in TESTS_FILE_LISTS:
            if not isinstance(part.get(field, []), list):
                faults.append(f"{path.name}: {field} must be a list; left out")
                part[field] = []
        parts[named["chapter"]] = part
    return parts


def with_tests_part(chapter: dict, part: dict) -> dict:
    holds_stops = "stops" in chapter and "passages" not in chapter
    written = "stops" if holds_stops else "passages"
    for field, extra in ((written, "passages"), ("tests", "tests")):
        held = chapter.get(field, [])
        if isinstance(held, list):
            chapter[field] = [*held, *part.get(extra, [])]
    return chapter


def unclaimed_tests_parts(
    parts: dict[str, dict], pending: set[str]
) -> list[str]:
    return [
        (Note if name in pending else str)(
            f"tests-{name}.json: no chapter {name}"
        )
        for name in parts
    ]


PLACEHOLDER_FIELDS = ("id", "title", "oneLiner")


def placeholder(chapter_id: str, path: Path | None) -> tuple[dict, list[str]]:
    """Return what the page shows of a pending chapter, and any note on it."""
    try:
        written = json.loads(path.read_text()) if path else None
    except json.JSONDecodeError:
        written = None
    if not isinstance(written, dict):
        state = "has no file yet" if path is None else "is not readable yet"
        note = f"chapter {chapter_id} is pending and {state}; listed by its id"
        return {"id": chapter_id, "title": chapter_id}, [Note(note)]
    shown = {
        field: written[field]
        for field in PLACEHOLDER_FIELDS
        if isinstance(written.get(field), str)
    }
    return {"title": chapter_id, **shown, "id": chapter_id}, []


class Chapters(NamedTuple):
    ready: list[dict]
    reading_plan: bool
    pending: list[dict]


def ordered_chapters(
    manifest: dict,
    content: Path,
    faults: list[str],
    pending: frozenset[str] = frozenset(),
) -> Chapters:
    """Return the chapters in reading order."""
    available = {
        path.stem.removeprefix("chapter-"): path
        for path in sorted(content.glob("chapter-*.json"))
    }
    known = available.keys() | pending
    order = [name for name in manifest.get("chapters", []) if name in known]
    order += [name for name in available if name not in order]
    order += sorted(pending.difference(order))
    parts = tests_parts(content, faults)
    chapters, placeholders, reading_plan = [], [], False
    for name in order:
        if name in pending:
            shown, notes = placeholder(name, available.get(name))
            placeholders.append(shown)
            faults += notes
            continue
        chapter = read_content(available[name], dict, faults)
        if chapter is None:
            continue
        if not isinstance(chapter.get("id"), str):
            faults.append(
                f"{available[name].name}: chapter has no id; left out"
            )
            continue
        if chapter["id"] in parts:
            with_tests_part(chapter, parts.pop(chapter["id"]))
        reading_plan = reading_plan or "passages" in chapter
        chapters.append(well_formed_chapter(chapter, faults))
    faults += unclaimed_tests_parts(parts, pending_chapters(manifest))
    return Chapters(chapters, reading_plan, placeholders)


def concatenated(
    content: Path, pattern: str, kind: str, faults: list[str]
) -> list[dict]:
    rows: list[dict] = []
    for path in sorted(content.glob(pattern)):
        listed = read_content(path, list, faults) or []
        rows += well_formed(kind, listed, path.name, faults)
    return rows


def page_name(number: object) -> str:
    """Name the standalone page after the pull request's number, if any."""
    digits = str(number)
    return (
        f"explore-pr-{digits}.html" if digits.isdecimal() else "explore-pr.html"
    )


def pr_details(manifest: dict, diff: dict) -> dict:
    pr = dict(manifest.get("pr", {}))
    if pr.get("repo"):
        pr.setdefault("repoUrl", f"https://github.com/{pr['repo']}")
        pr.setdefault("url", f"{pr['repoUrl']}/pull/{pr.get('number')}")
    pr["files"] = len(diff)
    pr["additions"] = sum(entry.get("add", 0) for entry in diff.values())
    pr["deletions"] = sum(entry.get("del", 0) for entry in diff.values())
    return pr


def file_entries(diff: dict, summaries: list[dict], layers: list) -> list:
    by_path = {entry["path"]: entry for entry in summaries}
    files = []
    for path, entry in diff.items():
        summary = by_path.get(path, {"risk": "skim", "summary": ""})
        files.append(
            {
                "chapter": None,
                **summary,
                "path": path,
                "layer": layer_of(path, layers),
                "status": entry.get("status", "modified"),
                "binary": entry.get("binary", False),
                "add": entry.get("add", 0),
                "del": entry.get("del", 0),
            }
            | (
                {"renamedFrom": entry["renamedFrom"]}
                if "renamedFrom" in entry
                else {}
            )
        )
    return files


COMMIT_SUMMARY = ("sha", "subject", "message", "author", "date", "merge")


def commit_summaries(commits: dict) -> list[dict]:
    return [
        {key: commit.get(key) for key in COMMIT_SUMMARY}
        | {
            "files": len(commit["files"]),
            "add": sum(f.get("add", 0) for f in commit["files"]),
            "del": sum(f.get("del", 0) for f in commit["files"]),
        }
        for commit in commits.get("commits", [])
    ]


def changed_keys(entry: dict) -> set[str]:
    keys, old, new = set(), 0, 0
    for hunk in entry.get("hunks", []):
        old, new = hunk["o"], hunk["n"]
        for line in hunk["l"]:
            if line[0] == "+":
                keys.add(f"new:{new}")
            elif line[0] == "-":
                keys.add(f"old:{old}")
            old += line[0] != "+"
            new += line[0] != "-"
    return keys


def commit_warnings(commits: dict, diff: dict) -> list[str]:
    """Return a warning for every traced line the whole diff leaves alone."""
    warnings = []
    for commit in commits.get("commits", []):
        for file in commit["files"]:
            whole = changed_keys(diff.get(file["headPath"], {}))
            warnings += [
                f"commit {commit['sha'][:12]}: {file['headPath']} {fate} "
                "is not a changed line of the whole diff"
                for fate in file.get("fate", [])
                if ":" in fate and fate not in whole
            ]
    return warnings


def held(content: Path, name: str, kind: str, faults: list[str]) -> dict:
    value = read_content(content / f"{name}.json", dict, faults) or {}
    return with_lists_of_objects(value, kind, name, faults)


RECHECK_OUTCOMES = ("addressed", "partly", "open")
STOP_TARGET, PASSAGE_TARGET = "stop:", "passage:"


def naming_its_passage(recheck: dict) -> dict:
    target = recheck["target"]
    if not target.startswith(STOP_TARGET):
        return recheck
    return {**recheck, "target": PASSAGE_TARGET + target[len(STOP_TARGET) :]}


def rechecks_in(content: Path, faults: list[str]) -> list[dict]:
    """Keep each re-check of a raised item that the page can show."""
    kept = []
    outcomes = ", ".join(RECHECK_OUTCOMES)
    for recheck in listed(content, "rechecks", "re-check", faults):
        if recheck["outcome"] in RECHECK_OUTCOMES:
            kept.append(naming_its_passage(recheck))
            continue
        faults.append(
            f"rechecks.json: re-check of {recheck['target']} has outcome "
            f"{recheck['outcome']!r}, not one of {outcomes}; left out"
        )
    return kept


def renamed_rechecks(rechecks: list[dict], renames: dict[str, str]) -> list:
    """Carry each re-check to its target's new name, unless one is there."""
    named = {recheck["target"] for recheck in rechecks}
    carried = []
    for recheck in rechecks:
        now = renames.get(recheck["target"])
        if now and now not in named:
            named.add(now)
            carried.append({**recheck, "target": now})
        else:
            carried.append(recheck)
    return carried


def listed(content: Path, name: str, kind: str, faults: list[str]) -> list:
    path = content / f"{name}.json"
    rows = read_content(path, list, faults) or []
    return well_formed(kind, rows, path.name, faults) if kind else rows


FINDING_CHECKS = "finding-checks"
FINDING_CHECK_LINKS = (("chapter", str, "text"), ("decisions", list, "ids"))


def finding_checks_in(content: Path, faults: list[str]) -> list[dict]:
    """Return the design-level finding checks, dropping links they mistype."""
    checks = listed(content, FINDING_CHECKS, "finding check", faults)
    for check in checks:
        for field, kind, described in FINDING_CHECK_LINKS:
            value = check.get(field)
            if value is None or (
                is_text_list(value) if kind is list else isinstance(value, kind)
            ):
                continue
            del check[field]
            faults.append(
                f"{FINDING_CHECKS}.json: {check['id']}: {field} must be "
                f"{described}; ignored"
            )
    return checks


ANSWERS = "answers"


def answers_in(content: Path, faults: list[str]) -> list[dict]:
    answers = listed(content, ANSWERS, "answer", faults)
    for answer in answers:
        if "cites" not in answer:
            continue
        where = f"{ANSWERS}.json: answer {answer['ask']}"
        cites = entries_with(None, answer["cites"], where, faults)
        answer["cites"] = well_formed("cite", cites, where, faults)
    return answers


def assemble(
    workspace: Path,
    index: dict | None = None,
    in_full: frozenset[str] = frozenset(),
) -> tuple[dict, list[str]]:
    """Merge the workspace's content model; return it and its warnings."""
    faults: list[str] = []
    manifest = read_content(workspace / "explore.json", dict, faults) or {}
    content = workspace / "content"
    diff = load_json(workspace / "data/diff.json", {})
    commits = load_json(workspace / "data/commits.json", {})
    layers = list(manifest.get("layers") or DEFAULT_LAYERS)
    summaries = concatenated(content, "files*.json", "file summary", faults)
    pr = pr_details(manifest, diff)
    chapters = ordered_chapters(
        manifest, content, faults, pending_chapters(manifest) - in_full
    )
    model = {
        "title": manifest.get("title") or f"PR {pr.get('number')} explorer",
        "pr": pr,
        "overview": held(content, "overview", "overview", faults),
        "design": well_formed_design(
            held(content, "design", "design", faults), faults
        ),
        "chapters": chapters.ready,
        "pending": chapters.pending,
        "readingPlan": chapters.reading_plan,
        "ledger": concatenated(content, "ledger*.json", "ledger row", faults),
        "ledgerMeta": manifest.get("ledger", {}),
        "files": file_entries(diff, summaries, layers),
        "findings": listed(content, "findings", "finding", faults),
        "findingsMeta": manifest.get("findings", {}),
        "tourMeta": manifest.get("tour", {}),
        "breaking": listed(content, "breaking", "", faults),
        "ci": read_content(content / "ci.json", dict, faults) or {"checks": []},
        "acceptedRisks": listed(
            content, "accepted-risks", "accepted risk", faults
        ),
        "acs": listed(content, "criteria", "", faults),
        "moduleMap": read_content(content / "modmap.json", dict, faults),
        "layers": [
            {
                key: layer[key]
                for key in ("id", "label", "match", "fallback")
                if key in layer
            }
            for layer in layers
        ],
        "pathAliases": manifest.get("pathAliases", []),
        "commits": commit_summaries(commits),
        "lineage": lineage_from_earlier_heads(
            workspace, pr.get("head", ""), diff
        ),
        "commitRenames": commit_renames(workspace, pr.get("head", ""), commits),
        "readiness": held(content, "readiness", "readiness", faults),
        "rechecks": rechecks_in(content, faults),
        "findingChecks": finding_checks_in(content, faults),
        "answers": answers_in(content, faults),
        "decisionLog": read_content(
            workspace / "data/decision-log.json", dict, faults
        ),
    }
    if not (content / "readiness.json").exists():
        remark = Note if model["pending"] else str
        faults.append(
            remark("no readiness assessment; write content/readiness.json")
        )
    faults += mistyped_fields(model)
    faults += malformed_parts(model)
    registered = findings_register(
        model["findings"],
        model["chapters"],
        model["design"],
        diff,
        pending_ids(model),
    )
    model["findings"] = registered["findings"]
    model["findingAliases"] = registered["aliases"]
    faults += with_target_renames(model, registered["renames"])
    for _, decision in decisions_declared(model):
        decision["digest"] = decision_digest(decision)
    faults += registered["warnings"]
    owned = owners(model["chapters"], diff)
    numbered(model["chapters"], owned, layers_by_path(model["files"]))
    with_pinned_in(model["chapters"], model["design"], model["acs"])
    faults += with_tests_described(
        model["chapters"], diff, index or symbols.index(diff)
    )
    evidence = Evidence(
        diff,
        commits.get("commits", []),
        model["ci"],
        model["decisionLog"],
        [item for _, item in decisions_declared(model)],
    )
    faults += claimed_regions(model["chapters"], evidence)
    with_logged_lines(model, diff)
    model["keyAbstractions"] = key_abstractions(
        model["design"], model["chapters"]
    )
    model["collaboratorKinds"] = collaborator_kinds(
        model["design"], model["chapters"]
    )
    related, disagreements = collaborator_relations(
        model["design"], model["chapters"]
    )
    faults += disagreements
    relations = abstraction_relations(model, related)
    if relations:
        model["design"]["relations"] = relations
    if model["moduleMap"]:
        model["moduleMap"] = module_map_graph(model["moduleMap"])
    faults += kit_warnings(model)
    if (content / "design.json").exists() and not model["design"].get(
        "article"
    ):
        faults.append("design: no article; write the design as one")
    faults += size_overview_paths(
        model, diff, view_ids(view_files(workspace, manifest))
    )
    model["depth"] = manifest.get("depth")
    model["words"] = words_of_the_deck(model, model["depth"])
    summarised = {entry["path"] for entry in summaries}
    warnings = faults + check(model, diff) + commit_warnings(commits, diff)
    warnings += placement_warnings(model, diff, owned, pending_ids(model))
    warnings += tests_part_warnings(model)
    warnings += [
        Note(f"{path}: no summary in files*.json; shown as skim")
        for path in diff
        if path not in summarised
    ]
    return model, warnings + partial_deck_note(model)


FINDING_LINKS = ("sameAs", "extends", "distinctFrom")


def placed_at(where: object, diff: dict) -> dict:
    located_at = LOCATION.match(where) if isinstance(where, str) else None
    if not located_at:
        return {"kind": "general"}
    named = changed_files_named(located_at[1], diff)
    start = int(located_at[2])
    return {
        "kind": "inline",
        "file": named[0] if len(named) == 1 else located_at[1],
        "start": start,
        "end": int(located_at[3] or start),
    }


def links_of(finding: dict, key: str) -> list[str]:
    value = finding.get(key)
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def observed(
    chapters: list[dict], design: dict, diff: dict
) -> tuple[list[dict], dict[str, str], list[str]]:
    """Return every observation as a finding, with any old notes renamed."""
    findings, renames, notes = [], {}, []
    holders = [(c["id"], "reading-pass", c) for c in chapters]
    holders.append((None, "design-pass", design))
    for chapter_id, source, holder in holders:
        findings += [
            {
                **item,
                "source": source,
                "chapter": chapter_id,
                **placed_at(item.get("where"), diff),
            }
            for item in holder.get("observations", [])
        ]
        old = holder.get("ownNotes", []) if chapter_id else []
        if old:
            notes.append(
                Note(
                    f"chapter {chapter_id}: ownNotes is the old name for "
                    "observations; write new ones as observations"
                )
            )
        for position, note in enumerate(old, 1):
            finding_id = f"N-{chapter_id}-{position}"
            renames[f"own:{chapter_id}-{position}"] = f"finding:{finding_id}"
            findings.append(
                {
                    "id": finding_id,
                    "severity": note.get("level"),
                    "summary": note.get("text", ""),
                    "where": note.get("where"),
                    "source": source,
                    "chapter": chapter_id,
                    **placed_at(note.get("where"), diff),
                }
            )
    return findings, renames, notes


def merged_repeats(
    observations: list[dict],
) -> tuple[list[dict], dict[str, str]]:
    """Merge each sameAs group into its first observation in tour order."""
    position = {o["id"]: n for n, o in enumerate(observations)}
    leader = {name: name for name in position}

    def group_of(name: str) -> str:
        while leader[name] != name:
            name = leader[name]
        return name

    for item in observations:
        for other in links_of(item, "sameAs"):
            if other in position:
                first, second = sorted(
                    (group_of(item["id"]), group_of(other)), key=position.get
                )
                leader[second] = first
    aliases = {
        name: group_of(name) for name in position if group_of(name) != name
    }
    kept = [dict(o) for o in observations if o["id"] not in aliases]
    for item in kept:
        raised = [
            o["chapter"] or "design"
            for o in observations
            if aliases.get(o["id"]) == item["id"]
        ]
        if raised:
            item["alsoRaisedIn"] = list(dict.fromkeys(raised))
    return kept, aliases


def link_problems(
    observations: list[dict],
    reviewed: set[str],
    known: set[str],
    pending: set[str],
) -> list[str]:
    problems = []
    for item in observations:
        name = f"finding {item['id']}"
        for key in FINDING_LINKS:
            for ref in links_of(item, key):
                if key == "sameAs" and ref in reviewed:
                    problems.append(
                        f"{name}: sameAs names {ref}, a prior finding; "
                        "record a repeat in that finding's findingChecks"
                    )
                elif ref not in known:
                    problems.append(
                        unknown_unless_pending(
                            f"{name}: {key} names unknown finding {ref}",
                            ref,
                            pending,
                        )
                    )
    return problems


def are_linked(one: dict, other: dict, aliases: dict[str, str]) -> bool:
    def named_by(item: dict) -> set[str]:
        links = [ref for key in FINDING_LINKS for ref in links_of(item, key)]
        return {aliases.get(ref, ref) for ref in links}

    return other["id"] in named_by(one) or one["id"] in named_by(other)


def overlap_warnings(findings: list[dict], aliases: dict[str, str]) -> list:
    placed = [f for f in findings if f.get("file") and f.get("start")]
    warnings = []
    for n, one in enumerate(placed):
        for other in placed[n + 1 :]:
            if {one["source"], other["source"]} == {"review"}:
                continue
            first = max(one["start"], other["start"])
            last = min(
                one.get("end", one["start"]), other.get("end", other["start"])
            )
            if one["file"] != other["file"] or first > last:
                continue
            if not are_linked(one, other, aliases):
                warnings.append(
                    f"{one['id']} and {other['id']} cite overlapping lines of "
                    f"{one['file']} ({first}-{last}); link them with sameAs, "
                    "extends or distinctFrom"
                )
    return warnings


def stop_renames(chapters: list[dict]) -> dict[str, str]:
    return {
        STOP_TARGET + passage["id"]: PASSAGE_TARGET + passage["id"]
        for chapter in chapters
        for passage in chapter["passages"]
    }


DUPLICATE_FIELDS = (
    "id",
    "lenses",
    "file",
    "start",
    "end",
    "severity",
    "summary",
)


def duplicate_claims(
    reviewed: list[dict], chapters: list[dict]
) -> Iterator[tuple[str, str, str]]:
    for finding in reviewed:
        if finding.get("duplicateOf"):
            name = f"finding {finding['id']}"
            yield name, finding["id"], finding["duplicateOf"]
    for chapter in chapters:
        for check in chapter.get("findingChecks", []):
            if check.get("duplicateOf"):
                name = f"finding check {check['id']}"
                yield name, check["id"], check["duplicateOf"]


def clusters_of(
    reviewed: list[dict], chapters: list[dict]
) -> tuple[dict[str, str], list[str]]:
    """Map each duplicate prior finding to the leader of its cluster."""
    prior = {finding["id"] for finding in reviewed}
    repeats, warnings = {}, []
    for name, member, original in duplicate_claims(reviewed, chapters):
        if original not in prior:
            warnings.append(
                f"{name}: duplicateOf names {original}, "
                "which is not a prior finding"
            )
        elif member in prior:
            repeats[member] = original
    leader_of, cycles = {}, set()
    for member in repeats:
        chain = [member]
        while chain[-1] in repeats and repeats[chain[-1]] not in chain:
            chain.append(repeats[chain[-1]])
        if chain[-1] in repeats:
            cycles.add(tuple(sorted(chain[chain.index(repeats[chain[-1]]) :])))
        else:
            leader_of[member] = chain[-1]
    warnings += [
        f"findings {', '.join(cycle)}: duplicateOf makes a cycle; left apart"
        for cycle in sorted(cycles)
    ]
    return leader_of, warnings


def merged_duplicates(
    reviewed: list[dict], leader_of: dict[str, str]
) -> list[dict]:
    """Show each cluster as its leader, carrying every member's place."""
    members: dict[str, list[dict]] = {}
    for finding in reviewed:
        if finding["id"] in leader_of:
            members.setdefault(leader_of[finding["id"]], []).append(finding)
    return [
        with_its_duplicates(finding, members.get(finding["id"], []))
        for finding in reviewed
        if finding["id"] not in leader_of
    ]


def with_its_duplicates(leader: dict, duplicates: list[dict]) -> dict:
    if not duplicates:
        return leader
    cluster = [leader, *duplicates]
    lenses = [lens for one in cluster for lens in one.get("lenses", [])]
    return {
        **leader,
        "lenses": list(dict.fromkeys(lenses)),
        "duplicates": [
            {key: one.get(key) for key in DUPLICATE_FIELDS}
            for one in duplicates
        ],
    }


def cluster_problems(
    chapters: list[dict], leader_of: dict[str, str]
) -> list[str]:
    """Note each cluster whose finding checks reach different conclusions."""
    concluded: dict[str, dict[str, str]] = {}
    for chapter in chapters:
        for check in chapter.get("findingChecks", []):
            leader = leader_of.get(check["id"], check["id"])
            if leader not in leader_of.values():
                continue
            conclusion = "/".join(
                check[key] for key in ("verdict", "triage") if check.get(key)
            )
            if conclusion:
                concluded.setdefault(leader, {})[check["id"]] = conclusion
    return [
        Note(
            f"finding checks on {', '.join(sorted(by_finding))} disagree: "
            + ", ".join(
                f"{finding} {conclusion}"
                for finding, conclusion in sorted(by_finding.items())
            )
            + f"; the card shows {leader}'s"
        )
        for leader, by_finding in concluded.items()
        if len(set(by_finding.values())) > 1
    ]


def findings_register(
    findings: list[dict],
    chapters: list[dict],
    design: dict,
    diff: dict,
    pending: set[str] = frozenset(),
) -> dict:
    """Return one findings set from the review and every reading pass."""
    reviewed = [{**finding, "source": "review"} for finding in findings]
    observations, renames, notes = observed(chapters, design, diff)
    reviewed_ids = {finding["id"] for finding in reviewed}
    known = reviewed_ids | {o["id"] for o in observations}
    leader_of, cluster_warnings = clusters_of(reviewed, chapters)
    kept, aliases = merged_repeats(observations)
    aliases = {**leader_of, **aliases}
    register = merged_duplicates(reviewed, leader_of) + kept
    renames = {
        **renames,
        **{
            f"finding:{member}": f"finding:{leader}"
            for member, leader in leader_of.items()
        },
    }
    warnings = notes + link_problems(observations, reviewed_ids, known, pending)
    warnings += cluster_warnings + cluster_problems(chapters, leader_of)
    return {
        "findings": register,
        "aliases": aliases,
        "renames": renames,
        "warnings": warnings + overlap_warnings(register, aliases),
    }


def without_blanks(item: dict) -> dict:
    return {key: value for key, value in item.items() if value is not None}


def abstraction_relations(
    model: dict, related: dict[tuple[str, str], str]
) -> dict | None:
    """Return the class diagram of how the key abstractions relate, if any."""
    declared = {
        abstraction_name(entry["item"]): entry
        for entry in model["keyAbstractions"]
    }
    if not 2 <= len(declared) <= MOST_ABSTRACTIONS_DRAWN:
        return None
    classes = {
        name: without_blanks(
            {
                "id": name,
                "stereotype": entry["item"].get("kind"),
                "status": entry["item"].get("status"),
                "link": f"{CHAPTER_LINK}{entry['chapters'][0]}"
                if entry["chapters"]
                else entry["item"].get("where"),
            }
        )
        for name, entry in declared.items()
    }
    relationships: dict[tuple[str, str], dict] = {}
    for name, entry in declared.items():
        for collaborator in entry["item"]["collaborators"]:
            used = collaborator.replace("`", "").strip()
            others = len(classes) - len(declared)
            if used not in classes and others >= MOST_OTHERS_DRAWN:
                continue
            classes.setdefault(
                used,
                without_blanks(
                    {
                        "id": used,
                        "stereotype": model["collaboratorKinds"].get(used),
                        "status": "existing",
                    }
                ),
            )
            relationships[name, used] = {
                "from": name,
                "to": used,
                "kind": DRAWN_AS.get(related.get((name, used)), "dependency"),
            }
    if not relationships:
        return None
    return {
        "id": "design-relations",
        "kind": "class-diagram",
        "title": "How the abstractions work together",
        "caption": "Drawn from each abstraction's collaborators, as a class "
        "diagram: a hollow triangle points at what is implemented or "
        "extended, a diamond sits on what owns or holds, and a dashed arrow "
        "points at what is used. Each box's border says whether it is new, "
        "changed, removed or unchanged; ↗ on a box opens the chapter that "
        "explains it.",
        "wide": True,
        "classes": list(classes.values()),
        "relationships": list(relationships.values()),
    }


MOST_ABSTRACTIONS_DRAWN = 16
MOST_OTHERS_DRAWN = 6


MODULE_MAP_CAPTION = (
    "Arrows point from a module to what it depends on. Outlined boxes are "
    "new in this PR. ↗ on a box opens its chapter."
)


def module_map_graph(modmap: dict) -> dict:
    """Return a module map as the dependency graph that draws it."""

    def module(node: dict) -> dict:
        chapter = node.get("chapter")
        return without_blanks(
            {
                "id": node.get("id"),
                "label": node.get("label"),
                "detail": node.get("sub"),
                "status": "new" if node.get("isNew") else None,
                "link": f"{CHAPTER_LINK}{chapter}" if chapter else None,
            }
        )

    nodes = [n for n in modmap.get("nodes", []) if isinstance(n, dict)]
    layers = [x for x in modmap.get("layers", []) if isinstance(x, dict)]
    layered = {layer.get("id") for layer in layers}
    groups = [
        {
            "id": f"layer:{layer.get('id')}",
            "label": layer.get("label") or layer.get("id"),
            "modules": [
                module(n) for n in nodes if n.get("layer") == layer.get("id")
            ],
        }
        for layer in layers
    ]
    loose = [module(n) for n in nodes if n.get("layer") not in layered]
    pairs = [e for e in modmap.get("edges", []) if isinstance(e, list)]
    return without_blanks(
        {
            "id": "module-map",
            "kind": "dependency-graph",
            "title": modmap.get("title") or "How the modules fit",
            "caption": modmap.get("caption") or MODULE_MAP_CAPTION,
            "wide": True,
            "modules": [g for g in groups if g["modules"]] + loose,
            "dependencies": [
                {"from": pair[0], "to": pair[1]}
                for pair in pairs
                if len(pair) == len(("from", "to"))
            ],
        }
    )


def kit_figures(model: dict) -> list[tuple[str, dict]]:
    """Return every figure of a kind this page does not draw itself."""
    placed = [
        (where, figure)
        for where, top in placed_figures(model)
        for figure in flattened(top)
        if figure.get("kind") not in FIGURE_KINDS | set(NO_LONGER_DRAWN)
    ]
    generated = [
        ("design", model["design"].get("relations")),
        ("module map", model["moduleMap"]),
    ]
    return placed + [(where, f) for where, f in generated if f]


def prepared_by_the_kit(figures: list[dict]) -> dict:
    """Have the diagram kit check and lay out every figure."""
    node = shutil.which("node")
    if not node:
        return {"failure": "node is needed to lay out diagrams"}
    with tempfile.TemporaryDirectory() as scratch:
        specs = Path(scratch) / "diagrams.json"
        specs.write_text(json.dumps(figures))
        run = subprocess.run(
            [
                node,
                str(KIT / "bin/diagram.js"),
                "prepare",
                str(specs),
                "--legend",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    if run.returncode != 0:
        reason = (run.stderr.strip().splitlines() or ["no output"])[-1]
        return {"failure": f"the diagram kit failed: {reason}"}
    return json.loads(run.stdout)


def kit_warnings(model: dict) -> list[str]:
    """Lay out every kit diagram in place; return a warning for each problem."""
    figures = kit_figures(model)
    if not figures:
        return []
    answer = prepared_by_the_kit([figure for _, figure in figures])
    if "failure" in answer:
        return [f"diagrams: {answer['failure']}"]
    drawn = sorted([*FIGURE_KINDS, *answer["kinds"]])
    warnings = []
    for (where, figure), prepared in zip(
        figures, answer["diagrams"], strict=True
    ):
        if not prepared.get("selfDrawn"):
            figure["scene"] = prepared["scene"]
            figure["legend"] = prepared["legend"]
        figure["remarks"] = prepared["remarks"]
        figure["symbols"] = prepared.get("symbols", "")
        name = f"{where}: figure {figure.get('id', '?')}"
        if figure.get("kind") not in answer["kinds"]:
            warnings.append(
                f'{name}: no figure of kind "{figure.get("kind")}"; '
                f"kinds are: {', '.join(drawn)}"
            )
            continue
        warnings += [f"{name}: {problem}" for problem in prepared["problems"]]
    return warnings


def spans_read(passage: dict) -> Iterator[tuple[str, dict]]:
    """Yield the name and the lines of each span a passage reads."""
    name = f"passage {passage['id']}"
    if not is_bulk(passage):
        yield name, passage
        return
    for position, span in enumerate(passage["spans"], 1):
        yield f"{name} span {position}", span


def span_problem(span: dict, diff: dict) -> str | None:
    path = span["file"]
    if path not in diff:
        return f"{path} not in diff"
    if not is_ranged(span):
        return None
    last = last_line(diff[path], span.get("side", "new"))
    if not 1 <= span["start"] <= span["end"] <= last:
        return f"lines {span['start']}-{span['end']} outside 1-{last} of {path}"
    return None


def passage_warnings(chapter: dict, diff: dict) -> list[str]:
    return [
        f"{name}: {problem}"
        for passage in chapter.get("passages", [])
        for name, span in spans_read(passage)
        if (problem := span_problem(span, diff))
    ]


def ledger_warnings(row: dict, diff: dict) -> list[str]:
    name, path, call = f"ledger {row['id']}", row["file"], row["line"]
    if path not in diff:
        return [f"{name}: {path} not in diff"]
    last = last_line(diff[path], "new")
    start, end = row.get("start", call), row.get("end", call)
    if not 1 <= call <= last:
        return [f"{name}: line {call} outside"]
    if not 1 <= start <= end <= last:
        return [f"{name}: lines {start}-{end} outside 1-{last} of {path}"]
    if not start <= call <= end:
        return [f"{name}: lines {start}-{end} do not contain line {call}"]
    return []


def side_lines(entry: dict, side: str) -> dict[int, str]:
    """Return the text of every line the diff holds on one side of a file."""
    lines = {}
    for hunk in entry.get("hunks", []):
        old, new = hunk["o"], hunk["n"]
        for line in hunk["l"]:
            if side == "new" and line[0] != "-":
                lines[new] = line[1:]
            if side == "old" and line[0] != "+":
                lines[old] = line[1:]
            old += line[0] != "+"
            new += line[0] != "-"
    return lines


def spaced_evenly(text: str) -> str:
    return " ".join(text.split())


def lines_holding(anchor: str, lines: dict[int, str]) -> list[int]:
    sought = spaced_evenly(anchor)
    return [
        number
        for number, text in lines.items()
        if sought in spaced_evenly(text)
    ]


def passage_anchorage(passage: dict, name: str | None = None) -> dict:
    return {
        "name": name or f"passage {passage['id']}",
        "side": passage.get("side", "new"),
        "line": passage.get("anchorLine", passage["start"]),
        "moves": ("start", "end", "anchorLine"),
        "span": ("start", "end"),
    }


def ledger_anchorage(row: dict) -> dict:
    return {
        "name": f"ledger {row['id']}",
        "side": "new",
        "line": row["line"],
        "moves": ("line", "start", "end"),
        "span": ("line", "line"),
    }


def excerpt_anchorage(name: str, block: dict) -> dict:
    return {
        "name": name,
        "side": block.get("side", "new"),
        "line": block.get("anchorLine", block["start"]),
        "moves": ("start", "end", "anchorLine"),
        "span": ("start", "end"),
    }


def anchored_items(
    chapters: list[dict], ledger: list[dict], design: dict | None = None
) -> Iterator:
    for chapter in chapters:
        for passage in written_passages(chapter):
            yield from anchored_spans(passage)
    for row in ledger:
        yield row, ledger_anchorage(row)
    for name, block in excerpts(design or {}):
        yield block, excerpt_anchorage(name, block)


def anchored_spans(passage: dict) -> Iterator[tuple[dict, dict]]:
    if not is_bulk(passage):
        yield passage, passage_anchorage(passage)
        return
    for name, span in spans_read(passage):
        if isinstance(span, dict) and is_ranged(span) and "file" in span:
            yield span, passage_anchorage(span, name)


def new_home(item: dict, anchorage: dict, diff: dict) -> int | None:
    """Return the one line an anchor has moved to, if it has moved to one."""
    anchor = item.get("anchor", "")
    if not spaced_evenly(anchor) or item["file"] not in diff:
        return None
    lines = side_lines(diff[item["file"]], anchorage["side"])
    found = lines_holding(anchor, lines)
    moved = len(found) == 1 and found[0] != anchorage["line"]
    return found[0] if moved else None


def anchor_problem(item: dict, anchorage: dict, diff: dict) -> str | None:
    line, anchor = anchorage["line"], item.get("anchor", "")
    if not spaced_evenly(anchor):
        return f"no anchor; quote the code on line {line}"
    first, last = (item[key] for key in anchorage["span"])
    if not first <= line <= last:
        return f"anchor line {line} is outside its lines {first}-{last}"
    if item["file"] not in diff:
        return None
    lines = side_lines(diff[item["file"]], anchorage["side"])
    carried_whole = diff[item["file"]].get("full", True)
    if not carried_whole and any(
        n not in lines for n in range(first, last + 1)
    ):
        place = f"line {first}" if first == last else f"lines {first}-{last}"
        return (
            f"{place} of {item['file']} are not in the page: the file is too "
            "long to carry whole and these are far from any change; cite "
            "lines the diff holds"
        )
    found = lines_holding(anchor, lines)
    if line in found:
        return None
    if len(found) == 1:
        return (
            f"anchor moved from line {line} to line {found[0]} "
            f"({found[0] - line:+d}); re-anchor it"
        )
    if found:
        places = ", ".join(map(str, found))
        return (
            f"anchor is not on line {line} but on lines {places}; "
            "choose a line only it has"
        )
    return (
        f"anchor not found in {item['file']}; the code changed, so re-read it"
    )


def anchor_warnings(model: dict, diff: dict) -> list[str]:
    """Return a warning for every passage, row and excerpt its code has left."""
    problems = [
        (anchorage["name"], anchor_problem(item, anchorage, diff))
        for item, anchorage in anchored_items(
            model["chapters"], model["ledger"], model["design"]
        )
    ]
    return [f"{name}: {problem}" for name, problem in problems if problem]


def lines_in_focus(item: dict) -> list[dict]:
    focus = item.get("focus")
    if not isinstance(focus, list):
        return []
    return [
        entry
        for entry in focus
        if isinstance(entry, dict) and is_a(entry.get("line"), int)
    ]


def moved_with_its_anchor(
    item: dict, anchorage: dict, diff: dict
) -> str | None:
    """Shift an item onto its anchor's new line; return what was done."""
    home = new_home(item, anchorage, diff)
    if home is None:
        return None
    shift = home - anchorage["line"]
    for key in anchorage["moves"]:
        if key in item:
            item[key] += shift
    for focus in lines_in_focus(item):
        focus["line"] += shift
    first, last = (item[key] for key in anchorage["span"])
    place = f"line {first}" if first == last else f"lines {first}-{last}"
    return f"{anchorage['name']}: moved {shift:+d} to {place}"


def reanchor(workspace: Path) -> list[str]:
    """Move each passage, row and excerpt whose anchor has one new home."""
    diff = load_json(workspace / "data/diff.json", {})
    content = workspace / "content"
    report = []
    for path in [
        *sorted(content.glob("chapter-*.json")),
        *sorted(content.glob("tests-*.json")),
    ]:
        chapter = json.loads(path.read_text())
        moves = [
            moved_with_its_anchor(item, anchorage, diff)
            for item, anchorage in anchored_items([chapter], [])
        ]
        report += rewritten(path, chapter, moves)
    for path in sorted(content.glob("ledger*.json")):
        rows = json.loads(path.read_text())
        moves = [
            moved_with_its_anchor(item, anchorage, diff)
            for item, anchorage in anchored_items([], rows)
        ]
        report += rewritten(path, rows, moves)
    path = content / "design.json"
    design = json.loads(path.read_text()) if path.exists() else None
    if isinstance(design, dict):
        moves = [
            moved_with_its_anchor(item, anchorage, diff)
            for item, anchorage in anchored_items([], [], design)
        ]
        report += rewritten(path, design, moves)
    path = content / f"{ANSWERS}.json"
    answers = json.loads(path.read_text()) if path.exists() else None
    if isinstance(answers, list):
        report += rewritten(path, answers, reanchored_cites(answers, diff))
    return report


def reanchored_cites(answers: list, diff: dict) -> list[str | None]:
    moves = []
    for answer in answers:
        if not isinstance(answer, dict) or not is_a(answer.get("cites"), list):
            continue
        for position, cite in enumerate(answer["cites"], 1):
            if shape_problem("cite", cite):
                continue
            span = cite_span(cite, diff)
            if span is None:
                continue
            anchorage = cite_anchorage(answer.get("ask"), position, span)
            move = moved_with_its_anchor(span, anchorage, diff)
            if move:
                path = cite["where"].partition(":")[0]
                cite["where"] = f"{path}:{span['start']}-{span['end']}"
                if "anchorLine" in cite:
                    cite["anchorLine"] = span["anchorLine"]
            moves.append(move)
    return moves


def rewritten(path: Path, content: object, moves: list) -> list[str]:
    made = [move for move in moves if move]
    if made:
        path.write_text(
            json.dumps(content, indent=2, ensure_ascii=False) + "\n"
        )
    return made


WEIGHTS = (ESSENTIAL, "supporting", "routine", "bulk")
SUPPORTING, ROUTINE = "supporting", "routine"
SAYS_NOTHING = ("note", "carries")
SIDES = ("new", "old")
TESTS_LAYER = "tests"
PRODUCTION_PART, TESTS_PART = "production", "tests"


@dataclass(frozen=True)
class ChangedLine:
    side: str
    number: int
    sits_before: int | None = None

    @property
    def key(self) -> str:
        return f"{self.side}:{self.number}"

    @property
    def head_line(self) -> int | None:
        return self.number if self.side == "new" else self.sits_before


def changed_lines(entry: dict) -> list[ChangedLine]:
    """Return a file's changed lines, each removal with the line after it."""
    last_head = last_line(entry, "new")
    lines = []
    for hunk in entry.get("hunks", []):
        old, new = hunk["o"], hunk["n"]
        for row in hunk["l"]:
            if row[0] == "+":
                lines.append(ChangedLine("new", new))
            elif row[0] == "-":
                before = min(new, last_head) if last_head else None
                lines.append(ChangedLine("old", old, before))
            old += row[0] != "+"
            new += row[0] != "-"
    return lines


def spans(passage: dict, side: str, number: int | None) -> bool:
    if number is None or passage.get("side", "new") != side:
        return False
    return passage["start"] <= number <= passage["end"]


def is_ranged(span: dict) -> bool:
    return "start" in span and "end" in span


def ranged_spans(passage: dict) -> list[dict]:
    if not is_bulk(passage):
        return [passage]
    return [span for span in passage["spans"] if is_ranged(span)]


def whole_files(passage: dict) -> list[str]:
    if not is_bulk(passage) or not claim_of(passage).takes_whole_files:
        return []
    return [span["file"] for span in passage["spans"] if not is_ranged(span)]


LinesByPath = dict[str, list[ChangedLine]]
OwnedLines = Iterator[tuple[str, str]]


@dataclass(frozen=True)
class Changes:
    diff: dict
    lines: LinesByPath

    @classmethod
    def of(cls, diff: dict) -> Changes:
        return cls(diff, {path: changed_lines(e) for path, e in diff.items()})


def owned_explicitly(passage: dict, changes: Changes) -> OwnedLines:
    lines = changes.lines
    for span in ranged_spans(passage):
        for line in lines.get(span["file"], []):
            if line.side == "old" and spans(span, "old", line.number):
                yield span["file"], line.key
    if is_bulk(passage):
        explicit = claim_of(passage).explicit(passage, changes)
        for path, keys in explicit.items():
            yield from ((path, key) for key in sorted(keys))


def owned_by_range(passage: dict, changes: Changes) -> OwnedLines:
    for span in ranged_spans(passage):
        for line in changes.lines.get(span["file"], []):
            if spans(span, "new", line.head_line):
                yield span["file"], line.key


def owned_as_a_whole_file(passage: dict, changes: Changes) -> OwnedLines:
    for path in whole_files(passage):
        yield from ((path, line.key) for line in changes.lines.get(path, []))


OWNERSHIP_LEVELS = (owned_explicitly, owned_by_range, owned_as_a_whole_file)


def owners(chapters: list[dict], diff: dict) -> dict[str, dict[str, list]]:
    """Map each changed line of each file to the passages that own it."""
    changes = Changes.of(diff)
    owned: dict[str, dict[str, list[str]]] = {path: {} for path in diff}
    for level in OWNERSHIP_LEVELS:
        found: dict[str, dict[str, list[str]]] = defaultdict(
            lambda: defaultdict(list)
        )
        for chapter in chapters:
            for passage in chapter["passages"]:
                for path, key in level(passage, changes):
                    ids = found[path][key]
                    if passage["id"] not in ids:
                        ids.append(passage["id"])
        for path, keys in found.items():
            for key, ids in keys.items():
                if path in owned:
                    owned[path].setdefault(key, ids)
    return owned


def lines_owned_by(owned: dict) -> dict[str, dict[str, list[str]]]:
    by_passage: dict[str, dict[str, list[str]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for path, keys in owned.items():
        for key, ids in keys.items():
            for passage_id in ids:
                by_passage[passage_id][path].append(key)
    return by_passage


def files_of(passage: dict) -> list[str]:
    if not is_bulk(passage):
        return [passage["file"]]
    return list(dict.fromkeys(span["file"] for span in passage["spans"]))


def runs_of(numbers: Iterable[int]) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for number in sorted(set(numbers)):
        if runs and runs[-1][1] == number - 1:
            runs[-1] = (runs[-1][0], number)
        else:
            runs.append((number, number))
    return runs


def line_spans(keys: Iterable[str]) -> list[str]:
    """Write line keys as `side:start-end` spans, head lines first."""
    numbers: dict[str, list[int]] = {side: [] for side in SIDES}
    for key in keys:
        side, _, number = key.partition(":")
        numbers[side].append(int(number))
    return [
        f"{side}:{start}" if start == end else f"{side}:{start}-{end}"
        for side in SIDES
        for start, end in runs_of(numbers[side])
    ]


def layers_by_path(files: list[dict]) -> dict[str, str]:
    return {file["path"]: file["layer"] for file in files}


def is_test_passage(passage: dict, layers: dict[str, str]) -> bool:
    files = files_of(passage)
    in_tests = bool(files) and all(
        layers.get(path) == TESTS_LAYER for path in files
    )
    return in_tests or bool(passage.get("pins"))


def numbered(chapters: list[dict], owned: dict, layers: dict[str, str]) -> None:
    """Give each passage its place in the reading plan and the lines it owns."""
    held = lines_owned_by(owned)
    for position, chapter in enumerate(chapters, 1):
        for place, passage in enumerate(chapter["passages"], 1):
            passage["number"] = f"{position}.{place}"
            passage["chapter"] = chapter["id"]
            passage["part"] = (
                TESTS_PART
                if is_test_passage(passage, layers)
                else PRODUCTION_PART
            )
            mine = held.get(passage["id"], {})
            if not is_bulk(passage):
                passage["owns"] = line_spans(mine.get(passage["file"], []))
                continue
            paths = dict.fromkeys([*files_of(passage), *mine])
            passage["owns"] = {
                path: line_spans(mine.get(path, [])) for path in paths
            }


def pinning_passages(chapters: list[dict]) -> dict[str, list[str]]:
    pinning = defaultdict(list)
    for chapter in chapters:
        for passage in chapter["passages"]:
            for pin in passage.get("pins", []):
                pinning[pin].append(passage["id"])
    return pinning


def with_pinned_in(chapters: list[dict], design: dict, acs: list) -> None:
    pinning = pinning_passages(chapters)
    for holder in (design, *chapters):
        for key in EVIDENCED_KEYS:
            for item in holder.get(key, []):
                if isinstance(item, dict) and item.get("id"):
                    item["pinnedIn"] = pinning.get(item["id"], [])
    for criterion in acs:
        if isinstance(criterion, dict) and "n" in criterion:
            criterion["pinnedIn"] = pinning.get(f"ac-{criterion['n']}", [])


TEST_KINDS = frozenset({"test"})
NOT_HELPER_KINDS = frozenset({"test", "impl", "module"})


def declared_of(
    index: dict, kinds: Callable[[str], bool]
) -> dict[tuple[str, str], list[dict]]:
    declared = defaultdict(list)
    for number, side, line, _, kind, name, _ in index["declarations"]:
        if kinds(kind):
            declared[index["files"][number], side].append(
                {"name": name, "line": line}
            )
    return declared


def held_in(passage: dict, declared: dict) -> list[dict]:
    place = passage.get("file"), passage.get("side") or "new"
    return [
        each
        for each in declared.get(place, [])
        if passage["start"] <= each["line"] <= passage["end"]
    ]


def language_name(path: str) -> str | None:
    language = symbols.language_of(path)
    return language.name if language else None


def with_tests_held(chapters: list[dict], index: dict) -> None:
    tests = declared_of(index, lambda kind: kind in TEST_KINDS)
    helpers = declared_of(index, lambda kind: kind not in NOT_HELPER_KINDS)
    testing_languages = {language_name(path) for path, _ in tests}
    for chapter in chapters:
        for passage in chapter["passages"]:
            if passage["part"] != TESTS_PART or is_bulk(passage):
                continue
            if held := held_in(passage, tests):
                passage["testsHeld"] = held
            elif language_name(passage["file"]) not in testing_languages:
                continue
            elif held := held_in(passage, helpers):
                passage["helpersHeld"] = held


def family_lines(passage: dict, diff: dict) -> list[str]:
    entry = diff.get(passage.get("file") or "")
    return symbols.side_lines(entry, "-") if entry else []


def with_families(chapters: list[dict], diff: dict, index: dict) -> None:
    for chapter in chapters:
        for passage in chapter["passages"]:
            if passage["part"] != TESTS_PART or is_bulk(passage):
                continue
            lines = family_lines(passage, diff)
            if not (family := test_families.family_of(passage, lines, index)):
                continue
            passage["cases"] = family.cases
            passage["familyKind"] = family.kind
            passage["everyCase"] = family.every_case
            if family.view:
                passage["familyView"] = family.view


def family_warnings(chapters: list[dict], diff: dict, index: dict) -> list[str]:
    passages = [
        passage
        for chapter in chapters
        for passage in chapter["passages"]
        if not is_bulk(passage)
    ]
    misplaced = [
        problem
        for passage in passages
        for problem in test_families.family_problems(passage)
    ]
    ignored = [
        Note(reason)
        for passage in passages
        for reason in test_families.unverified_family(
            passage, family_lines(passage, diff), index
        )
    ]
    unsummarised = [
        Note(reason)
        for passage in passages
        if passage.get("part") == TESTS_PART
        for reason in test_families.summary_notes(
            passage, family_lines(passage, diff), index
        )
    ]
    return misplaced + ignored + unsummarised


def with_tests_described(
    chapters: list[dict], diff: dict, index: dict
) -> list[str]:
    with_tests_held(chapters, index)
    with_families(chapters, diff, index)
    return family_warnings(chapters, diff, index)


def pending_chapters(manifest: dict) -> frozenset[str]:
    pending = manifest.get("pending")
    return frozenset(pending) if is_text_list(pending) else frozenset()


def pending_ids(model: dict) -> set[str]:
    return {chapter["id"] for chapter in model.get("pending", [])}


KIND_PREFIXES = ("d-", "a-", "P-")


def pending_chapter_of(ident: str, pending: set[str]) -> str | None:
    """Return the pending chapter whose ids an id is named like, if any."""
    named = ident[2:] if ident[:2] in KIND_PREFIXES else ident
    return next(
        (
            chapter
            for chapter in sorted(pending, key=len, reverse=True)
            if named == chapter or named.startswith(f"{chapter}-")
        ),
        None,
    )


def unknown_unless_pending(remark: str, ident: str, pending: set[str]) -> str:
    chapter = pending_chapter_of(ident, pending)
    if chapter is None:
        return remark
    return Note(f"{remark}: chapter {chapter} is still being written")


def partial_deck_note(model: dict) -> list[str]:
    pending = len(model["pending"])
    if not pending:
        return []
    every = pending + len(model["chapters"])
    return [Note(f"{pending} of {every} chapters pending; the deck is partial")]


def owned_by_all(ids: tuple[str, ...]) -> str:
    if len(ids) == 2:
        return f"both {ids[0]} and {ids[1]}"
    return f"each of {', '.join(ids[:-1])} and {ids[-1]}"


Misplacement = tuple[str, tuple[str, ...]]


def placement_problems(
    path: str,
    lines: list[ChangedLine],
    held: dict,
    named: set[str],
    reads: set[str],
) -> list[Misplacement]:
    if not lines:
        return [] if path in named else [(f"{path} is named by no passage", ())]
    problems = []
    unowned = [line.key for line in lines if line.key not in held]
    if unowned:
        problems.append(
            (f"{path}: {', '.join(line_spans(unowned))} in no passage", ())
        )
    shared: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for line in lines:
        ids = tuple(held.get(line.key, ()))
        if len(ids) > 1:
            shared[ids].append(line.key)
    problems += [
        (
            f"{path}: {', '.join(line_spans(keys))} owned by "
            f"{owned_by_all(ids)}",
            ids,
        )
        for ids, keys in shared.items()
    ]
    problems += [
        (
            f"{path}: {crossing} reaches across the lines of "
            f"{', '.join(crossed)}; split it there, so each passage's lines "
            "run unbroken",
            (crossing, *crossed),
        )
        for crossing, crossed in passages_crossed(lines, held, reads).items()
    ]
    return problems


def passages_crossed(
    lines: list[ChangedLine], held: dict, reads: set[str]
) -> dict[str, list[str]]:
    """Map each read passage to the passages whose lines interrupt its own."""
    sole_owners = [
        ids[0] if len(ids := held.get(line.key, ())) == 1 else None
        for line in lines
    ]
    reach: dict[str, tuple[int, int]] = {}
    for at, owner in enumerate(sole_owners):
        if owner in reads:
            first, _ = reach.get(owner, (at, at))
            reach[owner] = (first, at)
    crossed = {
        owner: sorted(
            set(filter(None, sole_owners[first : last + 1])) - {owner}
        )
        for owner, (first, last) in reach.items()
    }
    return {owner: others for owner, others in crossed.items() if others}


def unplaced_note(diff: dict, owned: dict) -> list[str]:
    unplaced = {
        path: [
            line for line in changed_lines(entry) if line.key not in owned[path]
        ]
        for path, entry in diff.items()
    }
    count = sum(len(lines) for lines in unplaced.values())
    if not count:
        return []
    files = sum(1 for lines in unplaced.values() if lines)
    verb = "is" if count == 1 else "are"
    return [
        Note(
            f"{counted(count, 'changed line')} in {counted(files, 'file')} "
            f"{verb} in no passage; the tour leaves them to All files"
        )
    ]


def placement_warnings(
    model: dict, diff: dict, owned: dict, pending: set[str]
) -> list[str]:
    """Return a warning for each changed line not owned by just one passage."""
    named = {
        path
        for chapter in model["chapters"]
        for passage in chapter["passages"]
        for path in files_of(passage)
    }
    if not model["readingPlan"]:
        return unplaced_note(diff, owned) if named else []
    reads = {
        passage["id"]
        for chapter in model["chapters"]
        for passage in chapter["passages"]
        if not is_bulk(passage)
    }
    chapter_of = {file["path"]: file.get("chapter") for file in model["files"]}
    chapter_of |= {
        passage["id"]: chapter["id"]
        for chapter in model["chapters"]
        for passage in chapter["passages"]
    }
    warnings = []
    for path, entry in diff.items():
        for problem, ids in placement_problems(
            path, changed_lines(entry), owned[path], named, reads
        ):
            concerned = {chapter_of.get(each) for each in (path, *ids)}
            remark = Note if concerned & pending else str
            warnings.append(remark(f"placement: {problem}"))
    return warnings


def tests_part_warnings(model: dict) -> list[str]:
    if not model["readingPlan"]:
        return []
    pinnable = pinnable_ids(model)
    return [
        warning
        for chapter in model["chapters"]
        for warning in test_part_warnings(chapter, pinnable, pending_ids(model))
    ]


def weight_warnings(passage: dict) -> list[str]:
    name, weight = f"passage {passage['id']}", passage.get("weight")
    if weight == SUPPORTING and not passage.get("note"):
        return [
            f"{name}: a supporting passage needs a note; say in one line "
            "what it shows"
        ]
    if weight == ROUTINE and any(passage.get(f) for f in SAYS_NOTHING):
        return [f"{name}: a routine passage says nothing; make it supporting"]
    return []


def pinnable_ids(model: dict) -> set[str]:
    criteria = {
        f"ac-{entry['n']}"
        for entry in model["acs"]
        if isinstance(entry, dict) and "n" in entry
    }
    return declared_ids(model, EVIDENCED_KEYS) | criteria


def follows_what_it_pins(passages: list[dict], place: int) -> bool:
    pins = set(passages[place].get("pins", []))
    for earlier in reversed(passages[:place]):
        if earlier["part"] == PRODUCTION_PART:
            return bool(pins.intersection(earlier.get("carries", [])))
    return False


def test_part_warnings(
    chapter: dict, pinnable: set[str], pending: set[str]
) -> list[str]:
    """Return a warning for a test passage that pins nothing or sits early."""
    passages = chapter["passages"]
    production = [
        place
        for place, passage in enumerate(passages)
        if passage["part"] == PRODUCTION_PART
    ]
    last_production = production[-1] if production else -1
    warnings = []
    for place, passage in enumerate(passages):
        if passage["part"] != TESTS_PART:
            continue
        name, pins = f"passage {passage['id']}", passage.get("pins", [])
        needs_pins = passage.get("weight") not in (ROUTINE, BULK)
        if not pins and needs_pins and not passage.get("helpersHeld"):
            warnings.append(
                f"{name}: a test passage pins nothing; name in pins what it "
                "holds in place"
            )
        warnings += [
            unknown_unless_pending(f"{name}: pins unknown {pin}", pin, pending)
            for pin in pins
            if pin not in pinnable
        ]
        if place < last_production and not follows_what_it_pins(
            passages, place
        ):
            warnings.append(
                f"{name}: a test passage before the chapter's last "
                "production passage; move it to the tests part, or straight "
                "after the passage that carries what it pins"
            )
    return warnings


@dataclass(frozen=True)
class Evidence:
    diff: dict
    commits: list[dict]
    ci: dict
    decision_log: dict | None
    decisions: list[dict]

    @cached_property
    def line_commits(self) -> dict[str, dict[str, int]]:
        return line_commits(self.commits)


Regions = dict[str, set[str]]


@dataclass(frozen=True)
class Claim:
    problems: Callable[[dict, Evidence], list[str]]
    covered: Callable[[dict, Regions, Evidence], Regions]
    explicit: Callable[[dict, Changes], Regions] = lambda *_: {}
    takes_whole_files: bool = True


UNCLAIMED = Claim(problems=lambda *_: [], covered=lambda *_: {})
FRONTMATTER_FIELD = re.compile(r"^([A-Za-z_][\w-]*):\s*(.*?)\s*$")
READ_THE_RECORD = "read the record"
COMPLETE, APPROVED = "complete", "APPROVE"


def frontmatter_of(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    fields = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        field = FRONTMATTER_FIELD.match(line)
        if field:
            fields[field[1]] = field[2].strip('"')
    return fields


def line_commits(commits: list[dict]) -> dict[str, dict[str, int]]:
    """Map each changed line to the place of the last commit that changed it."""
    found: dict[str, dict[str, int]] = defaultdict(dict)
    for place, commit in enumerate(commits):
        for file in commit.get("files", []):
            for fate in file.get("fate", []):
                if fate.startswith(SIDES):
                    found[file["headPath"]][fate] = place
    return found


def review_commit(review: str, commits: list[dict]) -> int | None:
    changing = [
        place
        for place, commit in enumerate(commits)
        if any(
            review in (file.get("headPath"), file.get("path"))
            for file in commit.get("files", [])
        )
    ]
    return changing[-1] if changing else None


def record_named(path: str, diff: dict) -> str:
    front = frontmatter_of(head_text(diff.get(path, {})))
    return f"{front.get('type', '?')}:{front.get('id', '?')}"


def review_problems(review: str, passage: dict, evidence: Evidence) -> list:
    front = frontmatter_of(head_text(evidence.diff[review]))
    status, verdict = front.get("status"), front.get("verdict")
    problems = []
    if status != COMPLETE:
        problems.append(f"review {review} is not complete (status {status})")
    if verdict != APPROVED:
        problems.append(f"review {review} does not approve (verdict {verdict})")
    for path in files_of(passage):
        named = record_named(path, evidence.diff)
        if front.get("target") != named:
            problems.append(
                f"review {review} targets {front.get('target')}, not "
                f"{named} of {path}"
            )
    if evidence.commits and review_commit(review, evidence.commits) is None:
        problems.append(f"review {review} is changed by no commit")
    return [f"{problem}; {READ_THE_RECORD}" for problem in problems]


def reviewed_record_problems(passage: dict, evidence: Evidence) -> list[str]:
    review = passage["claim"].get("review")
    if not isinstance(review, str):
        return [f"a reviewed-record claim names no review; {READ_THE_RECORD}"]
    if review not in evidence.diff:
        return [f"review {review} is not a changed file; {READ_THE_RECORD}"]
    problems = review_problems(review, passage, evidence)
    if not evidence.commits:
        problems.append(
            "a reviewed-record claim needs the PR's commits; run "
            "scripts/export_commits.py and scripts/extract_commits.py"
        )
    return problems


def reviewed_lines(
    passage: dict, owned: Regions, evidence: Evidence
) -> Regions:
    reviewed_at = review_commit(passage["claim"]["review"], evidence.commits)
    return {
        path: {
            key
            for key in keys
            if evidence.line_commits[path].get(key, reviewed_at + 1)
            <= reviewed_at
        }
        for path, keys in owned.items()
    }


READ_ITS_LINES = "read its lines"
PASSED = "pass"


def every_line(_: dict, owned: Regions, __: Evidence) -> Regions:
    return owned


def ci_problems(name: object, evidence: Evidence) -> list[str]:
    checks = [c for c in evidence.ci.get("checks", []) if c.get("name") == name]
    if not checks:
        return [f"CI check {name} is not in ci.json"]
    status = checks[0].get("status")
    if status != PASSED:
        return [f"CI check {name} did not pass (status {status})"]
    return []


def test_file_of(test: str) -> str:
    return test.partition("::")[0]


def names_a_file(test: str, path: str, evidence: Evidence) -> bool:
    (changed,) = changed_files_named(test_file_of(test), evidence.diff)
    return Path(path).name in head_text(evidence.diff[changed])


def test_evidence_problems(
    tests: list, passage: dict, evidence: Evidence
) -> list[str]:
    problems = [
        test_problem(test, evidence.diff)
        if isinstance(test, str)
        else f"names a test as {test!r}, not path::name"
        for test in tests
    ]
    resolved = [
        test
        for test, problem in zip(tests, problems, strict=True)
        if not problem
    ]
    problems += [
        f"no test in {', '.join(map(str, tests))} names {Path(path).name}"
        for path in files_of(passage)
        if resolved
        and not any(names_a_file(test, path, evidence) for test in resolved)
    ]
    return [problem for problem in problems if problem]


def generated_problems(passage: dict, evidence: Evidence) -> list[str]:
    checked_by = passage["claim"].get("checkedBy")
    if isinstance(checked_by, dict) and "ci" in checked_by:
        problems = ci_problems(checked_by["ci"], evidence)
    elif isinstance(checked_by, dict) and "test" in checked_by:
        problems = test_evidence_problems(
            [checked_by["test"]], passage, evidence
        )
    else:
        problems = ["a generated claim names no ci check or test in checkedBy"]
    return [f"{problem}; {READ_ITS_LINES}" for problem in problems]


def fixture_problems(passage: dict, evidence: Evidence) -> list[str]:
    loaded_by = passage["claim"].get("loadedBy")
    tests = [loaded_by] if isinstance(loaded_by, str) else loaded_by
    if not isinstance(tests, list) or not tests:
        return [f"a fixture claim names no test in loadedBy; {READ_ITS_LINES}"]
    return [
        f"{problem}; {READ_ITS_LINES}"
        for problem in test_evidence_problems(tests, passage, evidence)
    ]


BASE_LINES = re.compile(r"^(.+):(\d+)-(\d+)$")


class Move(NamedTuple):
    path: str
    start: int
    end: int


def move_of(passage: dict) -> Move | None:
    named = BASE_LINES.match(str(passage["claim"].get("from", "")))
    return Move(named[1], int(named[2]), int(named[3])) if named else None


def moved_from(passage: dict, changes: Changes) -> Regions:
    move = move_of(passage)
    if move is None:
        return {}
    return {
        move.path: {
            line.key
            for line in changes.lines.get(move.path, [])
            if line.side == "old" and move.start <= line.number <= move.end
        }
    }


def text_between(entry: dict, side: str, start: int, end: int) -> list:
    lines = side_lines(entry, side)
    return [
        (n, spaced_evenly(lines[n]))
        for n in range(start, end + 1)
        if n in lines
    ]


def matching_lines(passage: dict, diff: dict) -> tuple[list, list]:
    move, (destination,) = move_of(passage), ranged_spans(passage)
    source = text_between(diff[move.path], "old", move.start, move.end)
    target = text_between(
        diff[destination["file"]],
        "new",
        destination["start"],
        destination["end"],
    )
    matcher = SequenceMatcher(
        None, [t for _, t in source], [t for _, t in target], autojunk=False
    )
    blocks = matcher.get_matching_blocks()
    return (
        [source[b.a + k][0] for b in blocks for k in range(b.size)],
        [target[b.b + k][0] for b in blocks for k in range(b.size)],
    )


def move_problems(passage: dict, evidence: Evidence) -> list[str]:
    move, named = move_of(passage), passage["claim"].get("from")
    destinations = ranged_spans(passage)
    if move is None:
        problems = [
            f"from {named} names no base lines; write it as path:start-end"
        ]
    elif move.path not in evidence.diff:
        problems = [f"from {move.path} is not a changed file"]
    elif len(destinations) != 1 or len(passage["spans"]) != 1:
        problems = ["a moved claim reads one ranged span, its destination"]
    else:
        _, matched = matching_lines(passage, evidence.diff)
        (destination,) = destinations
        size = destination["end"] - destination["start"] + 1
        problems = (
            [f"only {len(matched)} of {size} lines match {named}"]
            if 2 * len(matched) < size
            else []
        )
    return [f"{problem}; {READ_ITS_LINES}" for problem in problems]


def moved_lines(passage: dict, owned: Regions, evidence: Evidence) -> Regions:
    source, target = matching_lines(passage, evidence.diff)
    move, (destination,) = move_of(passage), ranged_spans(passage)
    matched: Regions = defaultdict(set)
    matched[move.path] |= {f"old:{n}" for n in source}
    matched[destination["file"]] |= {f"new:{n}" for n in target}
    return {path: keys & matched[path] for path, keys in owned.items()}


LOG_HEADING = "## Decision Log"
NEXT_SECTION = "## "
RUN_DECISION_LOG_AGAIN = "run scripts/decision_log.py again"


def log_headings(entry: dict) -> list[int]:
    lines = side_lines(entry, "new")
    return [n for n, text in lines.items() if text.rstrip() == LOG_HEADING]


def log_section(entry: dict) -> tuple[int, int] | None:
    headings = log_headings(entry)
    if len(headings) != 1:
        return None
    (start,) = headings
    lines = side_lines(entry, "new")
    after = [
        n for n in lines if n > start and lines[n].startswith(NEXT_SECTION)
    ]
    return start, (min(after) - 1 if after else max(lines))


def changed_between(entry: dict, start: int, end: int) -> set[str]:
    return {
        line.key
        for line in changed_lines(entry)
        if line.head_line is not None and start <= line.head_line <= end
    }


def log_file(passage: dict) -> str:
    return passage["spans"][0]["file"]


def log_lines_held(passage: dict, changes: Changes) -> Regions:
    path = log_file(passage)
    section = log_section(changes.diff.get(path, {}))
    if section is None:
        return {}
    return {path: changed_between(changes.diff[path], *section)}


def entry_problems(entries: list[dict], plan: dict) -> list[str]:
    section = log_section(plan) or (0, 0)
    lines = side_lines(plan, "new")
    problems = [
        f"decision log {entry['id']} does not start at its heading on line "
        f"{entry['span']['start']}; {RUN_DECISION_LOG_AGAIN}"
        for entry in entries
        if not lines.get(entry["span"]["start"], "").startswith(
            f"### {entry['id']}:"
        )
        or not section[0] < entry["span"]["start"] <= section[1]
    ]
    ordered = sorted(entries, key=lambda entry: entry["span"]["start"])
    problems += [
        f"decision log entries {one['id']} and {other['id']} overlap; "
        f"{RUN_DECISION_LOG_AGAIN}"
        for one, other in itertools.pairwise(ordered)
        if other["span"]["start"] <= one["span"]["end"]
    ]
    return problems


def decision_log_problems(passage: dict, evidence: Evidence) -> list[str]:
    log, path = evidence.decision_log, log_file(passage)
    if log is None:
        problems = [
            "a decision-log claim needs data/decision-log.json; run "
            "scripts/decision_log.py"
        ]
    elif len(passage["spans"]) != 1 or log.get("plan") != path:
        problems = [
            f"the decision log is kept in {log.get('plan')}, not {path}"
        ]
    elif len(headings := log_headings(evidence.diff.get(path, {}))) != 1:
        problems = [
            f"{path} holds {len(headings)} {LOG_HEADING} lines, not one"
        ]
    else:
        problems = entry_problems(log.get("entries", []), evidence.diff[path])
    return [f"{problem}; {READ_ITS_LINES}" for problem in problems]


def adopted_entries(evidence: Evidence) -> list[dict]:
    adopted = {decision.get("logged") for decision in evidence.decisions}
    return [
        entry
        for entry in (evidence.decision_log or {}).get("entries", [])
        if entry["id"] in adopted
    ]


def logged_lines(passage: dict, owned: Regions, evidence: Evidence) -> Regions:
    path = log_file(passage)
    adopted = {
        key
        for entry in adopted_entries(evidence)
        for key in changed_between(
            evidence.diff[path], entry["span"]["start"], entry["span"]["end"]
        )
    }
    return {path: owned.get(path, set()) & adopted}


def with_logged_lines(model: dict, diff: dict) -> None:
    """Give each decision that adopts a log entry the entry's changed lines."""
    log = model["decisionLog"] or {}
    plan = diff.get(log.get("plan"))
    if plan is None:
        return
    entries = {entry["id"]: entry for entry in log.get("entries", [])}
    for _, decision in decisions_declared(model):
        entry = entries.get(decision.get("logged"))
        if entry:
            span = entry["span"]
            decision["logLines"] = line_spans(
                changed_between(plan, span["start"], span["end"])
            )


def claim_of(passage: dict) -> Claim:
    return CLAIMS.get(passage["claim"].get("kind"), UNCLAIMED)


def claim_problems(passage: dict, evidence: Evidence) -> list[str]:
    if passage["claim"].get("kind") not in CLAIMS:
        return []
    return claim_of(passage).problems(passage, evidence)


def as_regions(spans_by_path: dict[str, list[str]]) -> Regions:
    return {
        path: {key for span in spans for key in keys_in(span)}
        for path, spans in spans_by_path.items()
    }


def keys_in(span: str) -> list[str]:
    side, _, numbers = span.partition(":")
    start, _, end = numbers.partition("-")
    return [f"{side}:{n}" for n in range(int(start), int(end or start) + 1)]


def claimed_regions(chapters: list[dict], evidence: Evidence) -> list[str]:
    """Set what each bulk passage's claim covers, and what it leaves to read."""
    warnings = []
    for chapter in chapters:
        for passage in filter(is_bulk, chapter["passages"]):
            problems = claim_problems(passage, evidence)
            warnings += [f"passage {passage['id']}: {p}" for p in problems]
            owned = as_regions(passage["owns"])
            covered = (
                {}
                if problems or passage["claim"].get("kind") not in CLAIMS
                else claim_of(passage).covered(passage, owned, evidence)
            )
            passage["covers"] = {
                path: line_spans(covered.get(path, set()) & keys)
                for path, keys in owned.items()
            }
            passage["toRead"] = {
                path: line_spans(keys - covered.get(path, set()))
                for path, keys in owned.items()
            }
    return warnings


CLAIMS: dict[str, Claim] = {
    "reviewed-record": Claim(reviewed_record_problems, reviewed_lines),
    "generated": Claim(generated_problems, every_line),
    "fixture": Claim(fixture_problems, every_line),
    "moved": Claim(move_problems, moved_lines, moved_from),
    "decision-log": Claim(
        decision_log_problems,
        logged_lines,
        log_lines_held,
        takes_whole_files=False,
    ),
}


WORD_BUDGETS = {ESSENTIAL: 120, SUPPORTING: 20, ROUTINE: 0, "bulk": 20}
PROSE_OF_WEIGHT = {
    ESSENTIAL: ("fit", "why", "risk", "checks", "focus"),
    SUPPORTING: ("note",),
    ROUTINE: ("note",),
    "bulk": ("note",),
}
BUDGETED_AS = {
    ESSENTIAL: "an essential passage",
    SUPPORTING: "a supporting note",
    "bulk": "a bulk passage's note",
}
DECK_WORDS = {"quick": 8_000, "standard": 20_000, "deep": 30_000}
RESTATING_OVERLAP = 0.6
FEWEST_WORDS_RESTATED = 6
RESTATING_FIELDS = ("fit", "why", "risk")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
NO_DEPTH = "explore.json gives no depth; the deck's word cap is not checked"


def weight_of(passage: dict) -> str:
    return passage.get("weight") or ESSENTIAL


def passage_words(passage: dict) -> int:
    fields = PROSE_OF_WEIGHT.get(weight_of(passage), ())
    return sum(words_in(passage.get(field)) for field in fields)


def deck_words(model: dict) -> dict[str, int]:
    return {
        "overview": words_in(model.get("overview")),
        "design": words_in(model.get("design")),
        **{
            chapter_part(chapter): words_in(chapter)
            for chapter in model["chapters"]
        },
        "ledger": words_in(model["ledger"]),
        "files": sum(words_in(f.get("summary")) for f in model["files"]),
        "readiness": words_in(model.get("readiness")),
    }


def words_of_the_deck(model: dict, depth: str | None) -> dict:
    by_part = deck_words(model)
    return {
        "total": sum(by_part.values()),
        "cap": DECK_WORDS.get(depth or ""),
        "byPart": by_part,
    }


def over_budget(passage: dict) -> list[str]:
    weight = weight_of(passage)
    words = passage_words(passage)
    if weight not in BUDGETED_AS or words <= WORD_BUDGETS[weight]:
        return []
    return [
        f"passage {passage['id']}: {words} words; {BUDGETED_AS[weight]} "
        f"keeps to {WORD_BUDGETS[weight]}"
    ]


def sentences_in(text: str) -> list[str]:
    return [each for each in SENTENCE_END.split(text.strip()) if each]


def decision_text(decision: dict) -> str:
    return " ".join(
        decision.get(field) or ""
        for field in ("decision", "rationale", "consequences")
    )


def restated_decisions(passage: dict, decisions: dict[str, dict]) -> list:
    carried = [
        ident for ident in passage.get("carries", []) if ident in decisions
    ]
    notes = []
    for field in RESTATING_FIELDS:
        for sentence in sentences_in(passage.get(field) or ""):
            if len(content_words(sentence)) < FEWEST_WORDS_RESTATED:
                continue
            notes += [
                Note(
                    f'passage {passage["id"]} restates {ident} ("{sentence}"); '
                    "the strip links it"
                )
                for ident in carried
                if overlap(sentence, decision_text(decisions[ident]))
                >= RESTATING_OVERLAP
            ]
    return notes


def decisions_by_id(model: dict) -> dict[str, dict]:
    declared = [*model["design"].get("decisions", [])]
    for chapter in model["chapters"]:
        declared += chapter.get("decisions", [])
    return {
        decision["id"]: decision
        for decision in declared
        if isinstance(decision, dict) and decision.get("id")
    }


def deck_cap_remarks(words: dict, depth: str | None) -> list[str]:
    if depth is None:
        return [Note(NO_DEPTH)]
    if words["cap"] is None:
        return [
            f"explore.json: unknown depth {depth}; give quick, standard or deep"
        ]
    if words["total"] <= words["cap"]:
        return []
    largest_first = sorted(
        words["byPart"].items(), key=lambda part: part[1], reverse=True
    )
    where = ", ".join(f"{part} {count:,}" for part, count in largest_first)
    return [
        f"deck: {words['total']:,} words; a {depth} deck keeps to "
        f"{words['cap']:,} ({where})"
    ]


def budget_warnings(model: dict, depth: str | None) -> list:
    remark = str if model["readingPlan"] else Note
    decisions = decisions_by_id(model)
    remarks = []
    for chapter in model["chapters"]:
        for passage in chapter["passages"]:
            remarks += [remark(each) for each in over_budget(passage)]
            remarks += restated_decisions(passage, decisions)
    remarks += [
        each if isinstance(each, Note) else remark(each)
        for each in deck_cap_remarks(model["words"], depth)
    ]
    return remarks


SYMBOLS_BUDGET = 300_000


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def without_outside_excerpts(index: dict) -> dict:
    cut = [d for d in index["outside"] if d["text"]]
    return {
        **index,
        "outside": [{**d, "text": ""} for d in index["outside"]],
        "dropped": {**index["dropped"], "outside": len(cut)},
    }


def without_base_declarations(index: dict) -> dict:
    head = [row for row in index["declarations"] if row[1] == "new"]
    return {
        **index,
        "declarations": head,
        "dropped": {
            **index["dropped"],
            "old": len(index["declarations"]) - len(head),
        },
    }


def within_budget(index: dict) -> dict:
    for cut in (without_outside_excerpts, without_base_declarations):
        if len(compact(index)) <= SYMBOLS_BUDGET:
            return index
        index = cut(index)
    return index


def symbol_index(diff: dict, outside: Iterable[dict] = ()) -> dict:
    """Cut outside excerpts before base declarations.

    An outside definition still links and opens on GitHub without its
    excerpt.
    """
    return within_budget({**symbols.index(diff), "outside": list(outside)})


OUTSIDE_DEFINITIONS = "data/outside-definitions.json"


def outside_definitions(
    workspace: Path, head: str
) -> tuple[list[dict], list[Note]]:
    exported = load_json(workspace / OUTSIDE_DEFINITIONS, None)
    if not isinstance(exported, dict):
        return [], []
    if exported.get("head") != head:
        return [], [
            Note(
                f"outside definitions are from {exported.get('head')}; "
                "re-run export_definitions.py"
            )
        ]
    return list(exported.get("definitions", [])), []


def symbols_note(index: dict) -> list[Note]:
    notes = []
    over = f"the symbol index is over {SYMBOLS_BUDGET // 1000} KB, so it"
    if cut := index["dropped"]["outside"]:
        notes.append(
            Note(
                f"{over} leaves out {counted(cut, 'outside excerpt')}: "
                "those definitions open on GitHub"
            )
        )
    if left_out := index["dropped"]["old"]:
        notes.append(
            Note(
                f"{over} leaves out "
                f"{counted(left_out, 'base-side declaration')}: "
                "identifiers on removed lines peek to the head's definitions"
            )
        )
    return notes


def changed_numbers(entry: dict, side: str) -> set[int]:
    return {
        int(key.partition(":")[2])
        for key in changed_keys(entry)
        if key.startswith(f"{side}:")
    }


def as_runs(pairs: list[tuple[int, int]]) -> list[list[int]]:
    runs: list[list[int]] = []
    for then, now in pairs:
        last = runs[-1] if runs else None
        if last and (last[0] + last[2], last[1] + last[2]) == (then, now):
            last[2] += 1
        else:
            runs.append([then, now, 1])
    return runs


def carried_lines(
    earlier: dict, current: dict, side: str
) -> tuple[list[list[int]], bool]:
    """Return where each changed line still stands, and whether all do."""
    then, now = side_lines(earlier, side), side_lines(current, side)
    then_numbers, now_numbers = sorted(then), sorted(now)
    aligned = SequenceMatcher(
        None,
        [then[number] for number in then_numbers],
        [now[number] for number in now_numbers],
        autojunk=False,
    )
    changed_then = changed_numbers(earlier, side)
    changed_now = changed_numbers(current, side)
    carried = [
        (then_numbers[start_then + step], now_numbers[start_now + step])
        for start_then, start_now, size in aligned.get_matching_blocks()
        for step in range(size)
        if then_numbers[start_then + step] in changed_then
        and now_numbers[start_now + step] in changed_now
    ]
    every_line_stands = len(carried) == len(changed_then) == len(changed_now)
    return as_runs(carried), every_line_stands


def file_lineage(earlier: dict, current: dict) -> str | dict:
    if earlier.get("hunks") == current.get("hunks"):
        return "same"
    new, new_stands = carried_lines(earlier, current, "new")
    old, old_stands = carried_lines(earlier, current, "old")
    return {"new": new, "old": old, "changed": not (new_stands and old_stands)}


def lineage_of(earlier: dict, current: dict) -> dict:
    """Map each file's changed lines at an earlier head onto this one."""
    return {
        path: file_lineage(earlier[path], entry)
        for path, entry in current.items()
        if path in earlier
    }


COMMIT_NAME = re.compile(r"[0-9A-Za-z._-]+")


def heads_dir(workspace: Path) -> Path:
    return workspace / "data/heads"


def commit_patch(commit: dict) -> str | None:
    """Name a commit's change by what it adds and removes, wherever it lands."""
    if commit.get("merge"):
        return None
    changes = [
        [
            file.get("path"),
            file.get("previous"),
            file.get("status"),
            [
                row
                for hunk in file.get("hunks", [])
                for row in hunk["l"]
                if row.startswith(("+", "-"))
            ],
        ]
        for file in commit.get("files", [])
    ]
    return hashlib.sha256(json.dumps(changes).encode()).hexdigest()


def commit_patches(commits: dict) -> dict[str, str]:
    patches = {
        commit["sha"]: commit_patch(commit)
        for commit in commits.get("commits", [])
    }
    return {sha: patch for sha, patch in patches.items() if patch}


def commit_patches_dir(workspace: Path) -> Path:
    return heads_dir(workspace) / "commits"


DIFF_ANNOTATIONS = ("moves", "renamedFrom")


def changes_in(diff: dict) -> dict:
    return {
        path: {
            key: value
            for key, value in entry.items()
            if key not in DIFF_ANNOTATIONS
        }
        for path, entry in diff.items()
    }


def remember_head(workspace: Path) -> list[str]:
    """Keep this head's diff, so a later head can carry verdicts over.

    A head is kept once and never overwritten: a diff exported for a later
    head but built under the earlier one would otherwise replace it, and
    every verdict from that head would then claim the wrong lines.
    """
    manifest = read_content(workspace / "explore.json", dict, []) or {}
    head = manifest.get("pr", {}).get("head")
    diff = workspace / "data/diff.json"
    if not (isinstance(head, str) and COMMIT_NAME.fullmatch(head)):
        return []
    if not diff.exists():
        return []
    kept = heads_dir(workspace) / f"{head}.json"
    if kept.exists():
        kept_changes = changes_in(json.loads(kept.read_text()))
        if kept_changes != changes_in(json.loads(diff.read_text())):
            fault = (
                f"data/diff.json is not the diff kept for {head}; set "
                "pr.head in explore.json to the head it was exported at"
            )
            return [fault]
    else:
        heads_dir(workspace).mkdir(parents=True, exist_ok=True)
        kept.write_text(diff.read_text())
    commits = workspace / "data/commits.json"
    patches = commit_patches_dir(workspace) / f"{head}.json"
    if commits.exists() and not patches.exists():
        patches.parent.mkdir(exist_ok=True)
        patches.write_text(
            json.dumps(
                commit_patches(json.loads(commits.read_text())), indent=1
            )
        )
    return []


def commit_renames(workspace: Path, head: str, commits: dict) -> dict[str, str]:
    """Map each commit a rewrite replaced to the one now carrying its patch."""
    present = {commit["sha"] for commit in commits.get("commits", [])}
    carriers: dict[str, list[str]] = {}
    for sha, patch in commit_patches(commits).items():
        carriers.setdefault(patch, []).append(sha)
    renames: dict[str, str] = {}
    for kept in sorted(commit_patches_dir(workspace).glob("*.json")):
        if kept.stem == head:
            continue
        for sha, patch in json.loads(kept.read_text()).items():
            carrier = carriers.get(patch, [])
            if sha not in present and len(carrier) == 1:
                renames.setdefault(sha, carrier[0])
    return renames


def lineage_from_earlier_heads(workspace: Path, head: str, diff: dict) -> dict:
    return {
        kept.stem: lineage_of(json.loads(kept.read_text()), diff)
        for kept in sorted(heads_dir(workspace).glob("*.json"))
        if kept.stem != head
    }


def finding_references(model: dict) -> list[tuple[str, str]]:
    references = []
    for chapter in model["chapters"]:
        where = f"chapter {chapter['id']}"
        references += [
            (where, c["id"]) for c in chapter.get("findingChecks", [])
        ]
        for item in chapter.get("passages", []) + chapter.get("risks", []):
            ids = item.get("findings", []) + item.get("refs", [])
            references += [(where, ref) for ref in ids]
    for row in model["ledger"]:
        references += [
            (f"ledger {row['id']}", r) for r in row.get("findings", [])
        ]
    for risk in model["acceptedRisks"]:
        references += [
            (f"risk {risk['id']}", r) for r in risk.get("findings", [])
        ]
    references += [
        (f"{FINDING_CHECKS}.json", check["id"])
        for check in model.get("findingChecks", [])
    ]
    return references


FIGURE_KINDS = frozenset({"compare", "svg"})
NO_LONGER_DRAWN = {
    "flow": "write it as a block-diagram, or as the kind "
    "draw-diagram/reference/choosing.md names for what it shows",
}


def placed_figures(model: dict) -> list[tuple[str, dict]]:
    placed = [("overview", f) for f in model["overview"].get("figures", [])]
    placed += [("design", f) for f in model["design"].get("figures", [])]
    placed += [
        ("design article", block["figure"])
        for _, block in article_blocks(model["design"])
        if block.get("kind") == "figure"
    ]
    for chapter in model["chapters"]:
        where = f"chapter {chapter['id']}"
        placed += [(where, f) for f in chapter.get("figures", [])]
        placed += [
            (f"passage {passage['id']}", passage["figure"])
            for passage in chapter.get("passages", [])
            if passage.get("figure")
        ]
    return placed


def flattened(figure: dict) -> list[dict]:
    if figure.get("kind") != "compare":
        return [figure]
    sides = [figure.get(side) for side in ("before", "after")]
    nested = [
        f for side in sides if isinstance(side, dict) for f in flattened(side)
    ]
    return [figure, *nested]


def figure_warnings(model: dict) -> list[str]:
    """Return warnings for missing, malformed or duplicated figures."""
    warnings = []
    ids = []
    for where, placed in placed_figures(model):
        for figure in flattened(placed):
            name, kind = figure.get("id", "?"), figure.get("kind")
            ids.append(name)
            if kind in NO_LONGER_DRAWN:
                warnings.append(
                    f"{where}: figure {name}: {kind} is no longer drawn; "
                    f"{NO_LONGER_DRAWN[kind]}"
                )
    warnings += [
        f"duplicate figure id {name}"
        for name in sorted(set(ids))
        if ids.count(name) > 1
    ]
    layers = layers_by_path(model["files"])
    warnings += [
        f"chapter {chapter['id']}: no figure; lead every chapter with one"
        for chapter in model["chapters"]
        if not chapter.get("figures") and not needs_no_design(chapter, layers)
    ]
    if not model["overview"].get("figures"):
        warnings.append("overview: no figure; open with the change at a glance")
    return warnings


DESIGN_KEYS = ("abstractions", "decisions")


def abstraction_name(item: dict) -> str:
    return item.get("name", "").replace("`", "").strip()


def collaborator_name(collaborator: str | dict) -> str:
    if isinstance(collaborator, dict):
        return collaborator.get("name", "")
    return collaborator


def declared_abstractions(design: dict, chapters: list[dict]) -> list[dict]:
    return design.get("abstractions", []) + [
        item for chapter in chapters for item in chapter.get("abstractions", [])
    ]


def collaborator_kinds(design: dict, chapters: list[dict]) -> dict[str, str]:
    """Return the kind of each collaborator that was given one."""
    return {
        collaborator["name"]: collaborator["kind"]
        for item in declared_abstractions(design, chapters)
        for collaborator in item.get("collaborators", [])
        if isinstance(collaborator, dict) and collaborator.get("kind")
    }


def collaborator_relations(
    design: dict, chapters: list[dict]
) -> tuple[dict[tuple[str, str], str], list[Note]]:
    """Return how each abstraction is related to each collaborator.

    The first declaration of a pair stands; a later one that says otherwise
    is noted.
    """
    related: dict[tuple[str, str], str] = {}
    disagreements = []
    for item in declared_abstractions(design, chapters):
        for collaborator in item.get("collaborators", []):
            pair = (
                abstraction_name(item),
                abstraction_name({"name": collaborator_name(collaborator)}),
            )
            said = (
                collaborator.get("relation")
                if isinstance(collaborator, dict)
                else None
            ) or "uses"
            stands = related.setdefault(pair, said)
            if stands != said:
                disagreements.append(
                    Note(
                        f"abstraction {pair[0]}: collaborator {pair[1]} is "
                        f"said to be both {stands} and {said}; drawn as "
                        f"{stands}"
                    )
                )
    return related, disagreements


def key_abstractions(design: dict, chapters: list[dict]) -> list[dict]:
    """Each abstraction once, as first declared, with every chapter it is in."""
    declarations = [
        (item, [item["chapter"]] if item.get("chapter") else [])
        for item in design.get("abstractions", [])
    ] + [
        (item, [chapter["id"]])
        for chapter in chapters
        for item in chapter.get("abstractions", [])
    ]
    merged: dict[str, dict] = {}
    for item, chapter_ids in declarations:
        entry = merged.setdefault(
            abstraction_name(item),
            {"item": dict(item, collaborators=[]), "chapters": []},
        )
        collaborators = entry["item"]["collaborators"]
        collaborators += [
            name
            for name in map(collaborator_name, item.get("collaborators", []))
            if name not in collaborators
        ]
        entry["chapters"] += [
            chapter_id
            for chapter_id in chapter_ids
            if chapter_id not in entry["chapters"]
        ]
    return list(merged.values())


def design_items(model: dict) -> list[tuple[str, dict]]:
    items = [
        ("design", item)
        for key in DESIGN_KEYS
        for item in model["design"].get(key, [])
    ]
    for chapter in model["chapters"]:
        items += [
            (f"chapter {chapter['id']}", item)
            for key in DESIGN_KEYS
            for item in chapter.get(key, [])
        ]
    return items


def declared_in_design_and_chapters(model: dict) -> dict[str, list[str]]:
    return {
        name: [where for where in declarers if where != "design"]
        for name, declarers in sorted(declarers_of_decisions(model).items())
        if "design" in declarers
        and any(where != "design" for where in declarers)
    }


def design_warnings(model: dict) -> list[str]:
    """Return warnings for a page that explains lines but not design."""
    warnings = []
    if not model["design"].get("summary"):
        warnings.append("design: no summary; explain the design first")
    layers = layers_by_path(model["files"])
    given_by_register = {
        decision.get("chapter")
        for decision in model["design"].get("decisions", [])
    }
    warnings += [
        f"chapter {chapter['id']}: no abstractions or decisions; "
        "say what it adds to the design"
        for chapter in model["chapters"]
        if not any(chapter.get(key) for key in DESIGN_KEYS)
        and chapter["id"] not in given_by_register
        and not needs_no_design(chapter, layers)
    ]
    warnings += [
        f"passage {passage['id']}: no fit; say what role it plays in the design"
        for chapter in model["chapters"]
        for passage in essential_passages(chapter)
        if not passage.get("fit")
    ]
    known = {
        abstraction_name(entry["item"]) for entry in model["keyAbstractions"]
    } | set(model["collaboratorKinds"])
    kindless = Note if model.get("pending") else str
    warnings += [
        kindless(
            f"abstraction {abstraction_name(entry['item'])}: collaborator "
            f'{name} has no kind; give it as {{"name", "kind"}}'
        )
        for entry in model["keyAbstractions"]
        for name in entry["item"]["collaborators"]
        if name.replace("`", "").strip() not in known
    ]
    in_both = declared_in_design_and_chapters(model)
    warnings += [
        f"decision {name} is declared in design.json and {where}; "
        "declare it once and carry it from the chapter"
        for name, chapters in in_both.items()
        for where in chapters
    ]
    ids = [item["id"] for _, item in design_items(model) if item.get("id")]
    warnings += [
        f"duplicate design id {name}"
        for name in sorted(set(ids))
        if ids.count(name) > 1 and name not in in_both
    ]
    return warnings


EVIDENCED_KEYS = (*DESIGN_KEYS, "invariants", "risks")
RETIRED_ESSENTIAL_FIELDS = {
    "note": "say why in why and what could go wrong in risk",
    "check": "ask each question in checks",
}
CODE_SPAN = re.compile(r"`([^`]+)`")
MOST_OF_ITS_OWN_LINES_NAMED = 3


def declared_ids(model: dict, keys: tuple[str, ...]) -> set[str]:
    holders = [model["design"], *model["chapters"]]
    return {
        item["id"]
        for holder in holders
        for key in keys
        for item in holder.get(key, [])
        if item.get("id")
    }


EVIDENCED_KINDS = {
    "decisions": "decision",
    "abstractions": "abstraction",
    "invariants": "invariant",
    "risks": "risk",
}
MUST_BE_CARRIED = (
    ("decisions", "show where it is enforced"),
    ("abstractions", "show where it lives"),
)


def passage_ids(chapters: list[dict]) -> set[str]:
    return {
        p["id"] for chapter in chapters for p in chapter.get("passages", [])
    }


def evidenced_items(model: dict) -> Iterator[tuple[str, str, dict]]:
    """Yield where each evidenced item is declared, its kind and the item."""
    holders = [("design", model["design"])] + [
        (f"chapter {chapter['id']}", chapter) for chapter in model["chapters"]
    ]
    for where, holder in holders:
        for key, kind in EVIDENCED_KINDS.items():
            for item in holder.get(key, []):
                yield where, kind, item


def carried_ids(model: dict) -> set[str]:
    """Return what a passage carries, or what names a passage carrying it."""
    passages = passage_ids(model["chapters"])
    carried = {
        carried
        for chapter in model["chapters"]
        for passage in chapter.get("passages", [])
        for carried in passage.get("carries", [])
    }
    return carried | {
        item["id"]
        for _, _, item in evidenced_items(model)
        if item.get("id") and passages.intersection(item.get("carriedBy", []))
    }


def unknown_carriers(model: dict) -> list[str]:
    passages = passage_ids(model["chapters"])
    pending = pending_ids(model)
    return [
        at(
            f"{where}: {kind} {item.get('id', '?')}",
            unknown_unless_pending(
                f"carriedBy names unknown passage {named}", named, pending
            ),
        )
        for where, kind, item in evidenced_items(model)
        for named in item.get("carriedBy", [])
        if named not in passages
    ]


def awaits_a_pending_chapter(item: dict, pending: set[str]) -> bool:
    return item.get("chapter") in pending or any(
        pending_chapter_of(named, pending)
        for named in item.get("carriedBy", [])
    )


def uncarried(
    holder: dict, carried: set[str], pending: set[str] = frozenset()
) -> list[str]:
    return [
        (Note if awaits_a_pending_chapter(item, pending) else str)(
            f"{EVIDENCED_KINDS[key]} {item['id']}: no passage carries it; "
            f"{instead}"
        )
        for key, instead in MUST_BE_CARRIED
        for item in holder.get(key, [])
        if item.get("id") and item["id"] not in carried
    ]


def own_lines(passage: dict, diff: dict) -> str:
    side = passage.get("side", "new")
    lines = side_lines(diff.get(passage["file"], {}), side)
    return "\n".join(
        text
        for number, text in lines.items()
        if passage["start"] <= number <= passage["end"]
    )


def restated(passage: dict, diff: dict) -> list[str]:
    """Return what a passage's why names that its own lines already show."""
    shown = own_lines(passage, diff)
    named = dict.fromkeys(CODE_SPAN.findall(passage.get("why") or ""))
    return [name for name in named if name in shown]


def passage_evidence_problems(
    passage: dict,
    declared: set[str],
    risks: set[str],
    diff: dict,
    pending: set[str],
) -> list[str]:
    carries = passage.get("carries", [])
    problems = []
    if not passage.get("why"):
        problems.append("no why; say why the code is shaped this way")
    problems += [
        f"{field} is no longer shown; {instead}"
        for field, instead in RETIRED_ESSENTIAL_FIELDS.items()
        if passage.get(field)
    ]
    if not carries:
        problems.append(
            "carries nothing; name the decision, abstraction, invariant "
            "or risk it is evidence for"
        )
    problems += [
        unknown_unless_pending(f"carries unknown {carried}", carried, pending)
        for carried in carries
        if carried not in declared
    ]
    at_risk = passage.get("risk") or risks.intersection(carries)
    if at_risk and not passage.get("checks"):
        problems.append("no checks; say how to tell whether its risk is real")
    problems += [
        f"focus line {focus['line']} outside its lines "
        f"{passage['start']}-{passage['end']}"
        for focus in passage.get("focus", [])
        if not passage["start"] <= focus["line"] <= passage["end"]
    ]
    named = restated(passage, diff)
    if len(named) > MOST_OF_ITS_OWN_LINES_NAMED:
        shown = ", ".join(f"`{name}`" for name in named)
        problems.append(
            Note(
                f"why restates its own lines ({shown}); say what they "
                "cannot show, and point at a line with focus"
            )
        )
    return problems


def unevidenced(
    chapter: dict, carried: set[str], pending: set[str]
) -> list[str]:
    """Return what a chapter declares that no passage was chosen to show."""
    if not chapter.get("passages") or confirmed_in_bulk(chapter):
        return []
    problems = uncarried(chapter, carried, pending)
    for position, risk in enumerate(chapter.get("risks", []), 1):
        if risk.get("level") != "high":
            continue
        if not risk.get("id"):
            problems.append(
                f"high risk {position} has no id; "
                "give it one so a passage can carry it"
            )
        elif risk["id"] not in carried:
            problems.append(
                f"risk {risk['id']} is high but no passage carries it; "
                "show where it could go wrong"
            )
    return problems


def evidence_warnings(model: dict, diff: dict) -> list[str]:
    """Return warnings for passages that narrate code, not explain it."""
    declared = declared_ids(model, EVIDENCED_KEYS)
    risks = declared_ids(model, ("risks",))
    carried = carried_ids(model)
    pending = pending_ids(model)
    warnings: list[str] = unknown_carriers(model)
    if passage_ids(model["chapters"]):
        warnings += [
            at("design", problem)
            for problem in uncarried(model["design"], carried, pending)
        ]
    for chapter in model["chapters"]:
        for passage in essential_passages(chapter):
            warnings += [
                type(problem)(f"passage {passage['id']}: {problem}")
                for problem in passage_evidence_problems(
                    passage, declared, risks, diff, pending
                )
            ]
        warnings += [
            at(f"chapter {chapter['id']}", problem)
            for problem in unevidenced(chapter, carried, pending)
        ]
    return warnings


LOCATION = re.compile(r"^([^:\s]+):(\d+)(?:-(\d+))?")
LOCATION_KEYS = ("where", "changelog")
CHAPTER_LINK = "chapter:"
CHAPTER_RUN = re.compile(
    r"\bchapters?\s+((?:`[^`]+`(?:\s*,\s*|\s*,?\s+(?:and|or|to|through)\s+)?)+)",
    re.IGNORECASE,
)
CHAPTER_NAMED = re.compile(r"`([^`]+)`\s+chapters?\b", re.IGNORECASE)
REFERENCE_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


LAID_OUT_BY_THE_KIT = ("scene", "legend", "remarks", "symbols")


def sources(model: dict) -> list[tuple[str, object]]:
    return [
        ("overview", model["overview"]),
        ("design", model["design"]),
        *((f"chapter {c['id']}", c) for c in model["chapters"]),
        ("ledger", model["ledger"]),
        ("breaking", model["breaking"]),
        ("accepted risks", model["acceptedRisks"]),
        ("module map", model["moduleMap"] or {}),
        ("ci", model["ci"]),
        ("readiness", model["readiness"]),
    ]


def located(value: object, trail: str = "") -> Iterator[tuple[str, object]]:
    """Yield every dict and string under a value, with the path to it."""
    if isinstance(value, dict):
        yield trail, value
        for key, child in value.items():
            if key not in LAID_OUT_BY_THE_KIT:
                yield from located(child, within(trail, key))
    elif isinstance(value, list):
        for position, child in enumerate(value):
            name = (
                child.get("id", position)
                if isinstance(child, dict)
                else position
            )
            yield from located(child, f"{trail}[{name}]")
    elif isinstance(value, str):
        yield trail, value


TEXT_FIELDS = (
    "id",
    "anchor",
    "file",
    "name",
    "layer",
    "chapter",
    "where",
    "changelog",
    "kind",
    "extends",
    "logged",
    "logCheck",
    "logNote",
    "duplicateOf",
)
WHOLE_NUMBER_FIELDS = ("line", "start", "end", "anchorLine")
TEXT_LIST_FIELDS = (
    "findings",
    "refs",
    "pinnedBy",
    "over",
    "carries",
    "carriedBy",
    "pins",
    "sameAs",
    "distinctFrom",
)
LIST_FIELDS = ("rows", "cols", "cells", "tests", "items")


def is_text_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


FIELD_KINDS = (
    (TEXT_FIELDS, "text", lambda value: isinstance(value, str)),
    (WHOLE_NUMBER_FIELDS, "a whole number", lambda value: is_a(value, int)),
    (TEXT_LIST_FIELDS, "a list of text", is_text_list),
    (LIST_FIELDS, "a list", lambda value: isinstance(value, list)),
)


def mistyped_fields(model: dict) -> list[str]:
    """Drop every field that is not the kind its name promises; report it."""
    faults = []
    for source, content in sources(model):
        for trail, item in list(located(content)):
            if not isinstance(item, dict):
                continue
            for fields, described, fits in FIELD_KINDS:
                for field in fields:
                    if field not in item or fits(item[field]):
                        continue
                    if item.pop(field) is None:
                        continue
                    problem = f"{field} must be {described}; ignored"
                    faults.append(at(source, at(trail, problem)))
    return faults


def malformed_parts(model: dict) -> list[str]:
    """Drop figure parts and collaborators the page cannot draw; report them."""
    faults: list[str] = []
    for source, content in sources(model):
        for trail, item in list(located(content)):
            if not isinstance(item, dict):
                continue
            where = at(source, trail)
            if "collaborators" in item:
                item["collaborators"] = entries_with(
                    "name",
                    item["collaborators"],
                    f"{where}: collaborators",
                    faults,
                )
    return faults


DRAWN_AS = {
    "implements": "realisation",
    "extends": "generalisation",
    "owns": "composition",
    "holds": "aggregation",
    "uses": "dependency",
}
LEVELS_OF_CONCERN = ("major", "minor", "question")
VOCABULARY = {
    ("passages", "side"): SIDES,
    ("passages", "weight"): WEIGHTS,
    ("spans", "side"): SIDES,
    ("claim", "kind"): tuple(CLAIMS),
    ("abstractions", "status"): ("new", "changed", "removed", "existing"),
    ("collaborators", "relation"): tuple(DRAWN_AS),
    ("decisions", "assessment"): ("sound", "questionable", "unsound"),
    ("decisions", "logCheck"): (
        "holds",
        "drifted",
        "not-enforced",
        "not-found",
    ),
    ("invariants", "holds"): ("yes", "partly", "unsure"),
    ("risks", "level"): ("high", "medium", "low"),
    ("findingChecks", "verdict"): (
        "confirmed",
        "partly",
        "disputed",
        "unverified",
    ),
    ("findingChecks", "triage"): ("block", "fix-now", "follow-up", "drop"),
    ("findingChecks", "level"): ("design", "implementation"),
    ("ownNotes", "level"): LEVELS_OF_CONCERN,
    ("observations", "severity"): (
        "critical",
        "major",
        "minor",
        "suggestion",
        "question",
    ),
    ("observations", "level"): ("design", "implementation"),
    ("concern", "level"): LEVELS_OF_CONCERN,
    ("principles", "verdict"): ("holds", "strained", "broken"),
    ("items", "state"): ("added", "removed", "changed", "kept"),
    ("checks", "status"): ("pass", "fail", "cancelled", "skipped"),
    ("readiness", "recommendation"): ("approve", "request-changes", "comment"),
    ("conditions", "when"): ("before-merge", "would-improve"),
}
TONES = (
    "new",
    "changed",
    "removed",
    "risk",
    "ok",
    "warn",
    "bad",
    "info",
    "none",
)
RISK_TIERS = ("high", "medium", "low", "skim")
SEVERITIES = ("critical", "major", "minor", "suggestion")
COLLECTION = re.compile(r"([A-Za-z]+)(?:\[[^\[\]]*\])?$")


def outside(field: str, value: object, allowed: tuple[str, ...]) -> str | None:
    if value is None or value in allowed:
        return None
    return f'{field} "{value}" is not one of {", ".join(allowed)}'


def vocabulary_of(trail: str, field: str) -> tuple[str, ...] | None:
    if field == "tone":
        return TONES
    collection = COLLECTION.search(trail)
    return VOCABULARY.get((collection[1], field)) if collection else None


def vocabulary_warnings(model: dict) -> list[str]:
    """Return a warning for every value its field has no word for."""
    problems = [
        (at(source, trail), outside(field, value, allowed))
        for source, content in sources(model)
        for trail, item in located(content)
        if isinstance(item, dict)
        for field, value in item.items()
        if (allowed := vocabulary_of(trail or source, field))
    ]
    problems += [
        (f"file {file['path']}", outside("risk", file.get("risk"), RISK_TIERS))
        for file in model["files"]
    ]
    problems += [
        (
            f"finding {finding['id']}",
            outside("severity", finding.get("severity"), SEVERITIES),
        )
        for finding in model["findings"]
        if finding.get("source", "review") == "review"
    ]
    return [at(where, problem) for where, problem in problems if problem]


def changed_files_named(path: str, diff: dict) -> list[str]:
    if path in diff:
        return [path]
    return [changed for changed in diff if changed.endswith(f"/{path}")]


def length_of(entry: dict) -> int:
    return last_line(entry, "new") or last_line(entry, "old")


def unresolved_file(reference: str, path: str, diff: dict) -> str | None:
    named = changed_files_named(path, diff)
    if not named:
        return Note(f"{reference} is in {path}, not a changed file; unverified")
    if len(named) > 1:
        return f"{reference} matches more than one changed file: " + ", ".join(
            named
        )
    return None


def location_problem(key: str, value: str, diff: dict) -> str | None:
    reference = f"{key} {value}"
    located_at = LOCATION.match(value)
    if not located_at:
        return f"{reference} is not path:line"
    path, start = located_at[1], int(located_at[2])
    end = int(located_at[3] or start)
    unresolved = unresolved_file(reference, path, diff)
    if unresolved:
        return unresolved
    (changed,) = changed_files_named(path, diff)
    last = length_of(diff[changed])
    if not 1 <= start <= end <= last:
        return f"{reference} is outside 1-{last} of {changed}"
    return None


def head_text(entry: dict) -> str:
    return "\n".join(
        line[1:]
        for hunk in entry.get("hunks", [])
        for line in hunk["l"]
        if line[0] != "-"
    )


def test_problem(test: str | dict, diff: dict) -> str | None:
    if isinstance(test, dict):
        path, name, line = (
            test.get("file", ""),
            test.get("name"),
            test.get("line"),
        )
    else:
        path, _, qualified = test.partition("::")
        name, line = qualified.rpartition("::")[2], None
    reference = f"test {name or path}"
    unresolved = unresolved_file(reference, path, diff)
    if unresolved:
        return unresolved
    (changed,) = changed_files_named(path, diff)
    if name and name not in head_text(diff[changed]):
        if not diff[changed].get("full", True):
            return Note(
                f"{reference} is not among the lines of {changed} the page "
                "holds: the file is too long to carry whole; unverified"
            )
        return f"{reference} not found in {changed}"
    last = length_of(diff[changed])
    if line is not None and not 1 <= line <= last:
        return f"{reference} line {line} is outside 1-{last} of {changed}"
    return None


def within(trail: str, part: str) -> str:
    return f"{trail}.{part}" if trail else part


def at(trail: str, problem: str) -> str:
    return type(problem)(f"{trail}: {problem}") if trail else problem


def tests_named_by(trail: str, item: dict) -> list[tuple[str, str | dict]]:
    named = [(trail, test) for test in item.get("pinnedBy", [])]
    tests = item.get("tests", [])
    for position, test in enumerate(tests if isinstance(tests, list) else []):
        if isinstance(test, str):
            named.append((trail, test))
        elif isinstance(test, dict) and "file" in test:
            named.append((within(trail, f"tests[{position}]"), test))
    return named


def chapters_named_in(prose: str) -> list[str]:
    named = CHAPTER_NAMED.findall(prose)
    for run in CHAPTER_RUN.findall(prose):
        named += re.findall(r"`([^`]+)`", run)
    return [name for name in named if REFERENCE_ID.fullmatch(name)]


def passages_named_in(prose: str, chapters: set[str]) -> list[str]:
    if not chapters:
        return []
    passage_shaped = re.compile(
        rf"(?<![\w-])(?:{'|'.join(map(re.escape, chapters))})-[spbt]\d+"
        r"(?![\w-])"
    )
    return passage_shaped.findall(prose)


DESIGN_ID = re.compile(r"`((d|a)-[a-z0-9]+(?:-[a-z0-9]+)*)`")
DESIGN_ID_KINDS = {"d": "decision", "a": "abstraction"}


def unknown_design_ids(
    prose: str, declared: set[str], pending: set[str]
) -> list[str]:
    return [
        unknown_unless_pending(
            f"names unknown {DESIGN_ID_KINDS[prefix]} {name}", name, pending
        )
        for name, prefix in DESIGN_ID.findall(prose)
        if name not in declared
    ]


def unknown_chapter(name: str, pending: set[str]) -> str:
    if name in pending:
        return Note(f"names chapter {name}, still being written")
    return f"names unknown chapter {name}"


def prose_problems(
    prose: str,
    chapters: set[str],
    passages: set[str],
    declared: set[str],
    pending: set[str] = frozenset(),
) -> list[str]:
    unknown_passages = [
        unknown_unless_pending(
            f"names unknown passage {passage}", passage, pending
        )
        for passage in passages_named_in(prose, chapters | pending)
        if passage not in passages
    ]
    unknown_chapters = [
        unknown_chapter(name, pending)
        for name in chapters_named_in(prose)
        if name not in chapters
    ]
    unknown_ids = unknown_design_ids(prose, declared, pending)
    return list(
        dict.fromkeys(unknown_passages + unknown_chapters + unknown_ids)
    )


def item_problems(
    trail: str, item: dict, diff: dict, chapters: set[str], pending: set[str]
) -> list[str]:
    problems = [
        (trail, location_problem(key, item[key], diff))
        for key in LOCATION_KEYS
        if isinstance(item.get(key), str)
    ]
    problems += [
        (where, test_problem(test, diff))
        for where, test in tests_named_by(trail, item)
    ]
    named = item.get("chapter")
    if isinstance(named, str) and named not in chapters | pending:
        problems.append((trail, f"names missing chapter {named}"))
    problems.append(
        (trail, link_problem(item.get("link"), diff, chapters, pending))
    )
    return [at(where, problem) for where, problem in problems if problem]


def link_problem(
    link: object, diff: dict, chapters: set[str], pending: set[str]
) -> str | None:
    if not isinstance(link, str):
        return None
    if link.startswith(CHAPTER_LINK):
        named = link.removeprefix(CHAPTER_LINK)
        if named in pending:
            return Note(f"links chapter {named}, still being written")
        return None if named in chapters else f"names missing chapter {named}"
    return (
        location_problem("link", link, diff) if LOCATION.match(link) else None
    )


def reference_warnings(model: dict, diff: dict) -> list[str]:
    """Return a warning for every citation the page could not open."""
    chapters = {chapter["id"] for chapter in model["chapters"]}
    pending = pending_ids(model)
    passages = passage_ids(model["chapters"])
    declared = declared_ids(model, DESIGN_KEYS)
    warnings = []
    for source, content in sources(model):
        for trail, value in located(content):
            if isinstance(value, dict):
                problems = item_problems(trail, value, diff, chapters, pending)
            else:
                problems = [
                    at(trail, problem)
                    for problem in prose_problems(
                        value, chapters, passages, declared, pending
                    )
                ]
            warnings += [at(source, problem) for problem in problems]
    warnings += [
        f"file {file['path']}: names missing chapter {file['chapter']}"
        for file in model["files"]
        if file.get("chapter") and file["chapter"] not in chapters | pending
    ]
    return warnings


MOST_EXCERPT_LINES = 15
MOST_PROSE_WORDS = 150


def article_block_problems(
    block: dict, declared: set[str], diff: dict, pending: set[str]
) -> list[str]:
    if block["kind"] == "prose":
        words = len(block["md"].split())
        return (
            [Note(f"prose block of {words} words; keep it to 150")]
            if words > MOST_PROSE_WORDS
            else []
        )
    if block["kind"] == "aside":
        return [
            unknown_unless_pending(f"aside names unknown {ref}", ref, pending)
            for ref in block["refs"]
            if ref not in declared
        ]
    if block["kind"] != "code":
        return []
    problems = []
    lines = block["end"] - block["start"] + 1
    if lines > MOST_EXCERPT_LINES:
        problems.append(
            f"excerpt of {lines} lines; keep it to 15 and show more at a "
            "passage"
        )
    if block["file"] not in diff:
        return [*problems, f"{block['file']} not in diff"]
    last = last_line(diff[block["file"]], block.get("side", "new"))
    if not 1 <= block["start"] <= block["end"] <= last:
        problems.append(
            f"lines {block['start']}-{block['end']} outside 1-{last} of "
            f"{block['file']}"
        )
    return problems


def article_warnings(model: dict, diff: dict) -> list[str]:
    """Return warnings for an article that cannot be shown or read well."""
    article = model["design"].get("article", [])
    if not article:
        return []
    declared = declared_ids(model, EVIDENCED_KEYS)
    blocks = list(article_blocks(model["design"]))
    warnings = [
        at(f"design {name}", problem)
        for name, block in blocks
        for problem in article_block_problems(
            block, declared, diff, pending_ids(model)
        )
    ]
    if not any(block["kind"] == "figure" for _, block in blocks):
        warnings.append(
            "design article: no figure; draw the shape it describes"
        )
    return warnings


def readiness_warnings(model: dict) -> list[str]:
    """Return a warning for every id a readiness condition cannot cite."""
    chapters = model["chapters"]
    citable = {finding["id"] for finding in model["findings"]}
    citable |= set(model.get("findingAliases", {}))
    citable |= declared_ids(model, EVIDENCED_KEYS) | passage_ids(chapters)
    citable |= {chapter["id"] for chapter in chapters}
    pending = pending_ids(model)
    return [
        at(
            f"readiness conditions[{position}]",
            unknown_unless_pending(f"refs names unknown {ref}", ref, pending),
        )
        for position, condition in enumerate(
            model.get("readiness", {}).get("conditions", [])
        )
        for ref in condition.get("refs", [])
        if ref not in citable
    ]


def rechecked_in_chapters(model: dict) -> dict[str, str]:
    return {
        check["id"]: chapter["id"]
        for chapter in model["chapters"]
        for check in chapter.get("findingChecks", [])
    }


def finding_check_problems(
    check: dict, model: dict, decisions: set[str]
) -> list[str]:
    chapters = {chapter["id"] for chapter in model["chapters"]}
    named = check.get("chapter")
    problems = [
        outside(field, check.get(field), VOCABULARY[("findingChecks", field)])
        for field in ("verdict", "triage", "level")
    ]
    if named in pending_ids(model):
        problems.append(Note(f"chapter {named} is still being written"))
    elif named and named not in chapters:
        problems.append(f"names missing chapter {named}")
    problems += [
        f"decisions names unknown decision {decision}"
        for decision in check.get("decisions", [])
        if decision not in decisions
    ]
    return [problem for problem in problems if problem]


def finding_check_warnings(model: dict) -> list[str]:
    checks = model.get("findingChecks", [])
    rechecked = rechecked_in_chapters(model)
    decisions = declared_ids(model, ("decisions",))
    warnings = [
        f"{FINDING_CHECKS}.json: {check['id']} is also re-checked in chapter "
        f"{rechecked[check['id']]}; re-check it once"
        for check in checks
        if check["id"] in rechecked
    ]
    for check in checks:
        warnings += [
            at(f"{FINDING_CHECKS}.json: {check['id']}", problem)
            for problem in finding_check_problems(check, model, decisions)
        ]
    return warnings


ANSWER_WORDS = 150
FOLDED_INTO = re.compile(r"^(?P<target>[a-z]+:[^#]+)#(?P<field>\w+)$")


def items_answerable(model: dict) -> dict[str, dict[str, dict]]:
    chapters = model["chapters"]
    return {
        "passage": {
            passage["id"]: passage
            for chapter in chapters
            for passage in chapter["passages"]
        },
        "design": {
            item["id"]: item
            for holder in (model["design"], *chapters)
            for key in ("decisions", "abstractions")
            for item in holder.get(key, [])
            if item.get("id")
        },
        "finding": {finding["id"]: finding for finding in model["findings"]},
        "chapter": {chapter["id"]: chapter for chapter in chapters},
    }


def answered_item(
    target: str, answerable: dict[str, dict[str, dict]]
) -> dict | None:
    kind, _, ident = target.partition(":")
    return answerable.get(kind, {}).get(ident)


def target_problem(
    target: str, answerable: dict[str, dict[str, dict]], pending: set[str]
) -> str | None:
    kind, _, ident = target.partition(":")
    if kind not in answerable:
        return f"target {target} is not a passage, decision, finding or chapter"
    if ident in answerable[kind]:
        return None
    named = "decision" if kind == "design" else kind
    return unknown_unless_pending(
        f"target {target} names no {named}", ident, pending
    )


def cite_span(cite: dict, diff: dict) -> dict | None:
    located_at = LOCATION.fullmatch(cite["where"])
    if not located_at or not located_at[3]:
        return None
    named = changed_files_named(located_at[1], diff)
    start, end = int(located_at[2]), int(located_at[3])
    return {
        "file": named[0] if len(named) == 1 else located_at[1],
        "start": start,
        "end": end,
        "anchor": cite["anchor"],
        **({"anchorLine": cite["anchorLine"]} if "anchorLine" in cite else {}),
    }


def cite_anchorage(answer_id: str, position: int, span: dict) -> dict:
    return excerpt_anchorage(f"answer {answer_id} cite {position}", span)


def cite_problem(cite: dict, diff: dict) -> str | None:
    span = cite_span(cite, diff)
    reference = f"cite {cite['where']}"
    if span is None:
        return f"{reference} is not path:start-end"
    if span["file"] not in diff:
        return (
            f"{reference} is not in a changed file; name code outside the "
            "change in prose"
        )
    last = length_of(diff[span["file"]])
    if not 1 <= span["start"] <= span["end"] <= last:
        return f"{reference} is outside 1-{last} of {span['file']}"
    problem = anchor_problem(span, excerpt_anchorage(reference, span), diff)
    return problem and f"{reference}: {problem}"


def anchor_has_left(cite: dict, diff: dict) -> bool:
    span = cite_span(cite, diff)
    if span is None or span["file"] not in diff:
        return False
    lines = side_lines(diff[span["file"]], "new")
    return not lines_holding(span["anchor"], lines)


def fold_problem(
    folded: str, answerable: dict[str, dict[str, dict]]
) -> str | None:
    into = FOLDED_INTO.match(folded)
    if not into:
        return "folded must be <target>#<field>"
    item = answered_item(into["target"], answerable)
    if item is None:
        return f"folded into {folded}, which names no item"
    if not item.get(into["field"]):
        return f"folded into {folded}, which has no {into['field']}"
    return None


def answer_problems(
    answer: dict,
    answerable: dict[str, dict[str, dict]],
    diff: dict,
    pending: set[str],
) -> list[str]:
    outdated = answer.get("outdated")
    problems = [target_problem(answer["target"], answerable, pending)]
    for cite in answer.get("cites", []):
        problem = cite_problem(cite, diff)
        excused = outdated and anchor_has_left(cite, diff)
        problems.append(Note(problem) if problem and excused else problem)
    if "folded" in answer:
        problems.append(fold_problem(answer["folded"], answerable))
    words = words_in(answer["answer"])
    if words > ANSWER_WORDS:
        problems.append(
            Note(f"{words} words; answer in at most {ANSWER_WORDS}")
        )
    if outdated:
        problems.append(Note(f"marked outdated: {outdated}"))
    return [problem for problem in problems if problem]


def answer_warnings(model: dict, diff: dict) -> list[str]:
    answerable = items_answerable(model)
    pending = pending_ids(model)
    return [
        at(f"{ANSWERS}.json: {answer['ask']}", problem)
        for answer in model.get("answers", [])
        for problem in answer_problems(answer, answerable, diff, pending)
    ]


NOTHING_FOUND = "not-found"


def decisions_declared(model: dict) -> list[tuple[str, dict]]:
    return [
        (f"{where}: decision {item.get('id', '?')}", item)
        for where, kind, item in evidenced_items(model)
        if kind == "decision"
    ]


DIGESTED = (
    "decision",
    "alternatives",
    "rationale",
    "consequences",
    "assessment",
    "logCheck",
)
DIGEST_LENGTH = 16


def decision_digest(decision: dict) -> str:
    judged = json.dumps(
        [decision.get(field) for field in DIGESTED],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(judged.encode()).hexdigest()[:DIGEST_LENGTH]


def declarers_of_decisions(model: dict) -> dict[str, list[str]]:
    declarers = defaultdict(list)
    for where, kind, item in evidenced_items(model):
        if kind == "decision" and item.get("id"):
            declarers[item["id"]].append(where)
    return declarers


def replaced_decisions(model: dict) -> tuple[dict[str, str], list[str]]:
    """Rename each replaced decision's verdict to the one that replaces it."""
    declarers = declarers_of_decisions(model)
    renames, warnings = {}, []
    for _, decision in decisions_declared(model):
        replaces = decision.get("replaces")
        if replaces is None:
            continue
        if not is_text_list(replaces):
            del decision["replaces"]
            warnings.append(
                f"decision {decision['id']}: replaces must be a list of "
                "decision ids; ignored"
            )
            continue
        for old in replaces:
            renames[f"design:{old}"] = f"design:{decision['id']}"
            warnings += [
                f"decision {decision['id']} replaces {old}, which {where} "
                f"still declares; declare only {decision['id']}"
                for where in declarers.get(old, [])
            ]
    return renames, warnings


def with_target_renames(model: dict, renames: dict[str, str]) -> list[str]:
    replaced, warnings = replaced_decisions(model)
    model["targetRenames"] = {
        **renames,
        **stop_renames(model["chapters"]),
        **replaced,
    }
    model["rechecks"] = renamed_rechecks(
        model["rechecks"], model["targetRenames"]
    )
    return warnings


def anchor_found(location: dict, diff: dict) -> bool | None:
    entry = diff.get(location["file"])
    if entry is None:
        return None
    return bool(lines_holding(location["anchor"], side_lines(entry, "new")))


def logged_without_a_log(model: dict) -> list[str]:
    return [
        f"{label}: logged names {item['logged']}, but the plan keeps no "
        "decision log"
        for label, item in decisions_declared(model)
        if item.get("logged")
    ]


def adopters_of(model: dict, entries: dict[str, dict]) -> dict[str, list]:
    adopters: dict[str, list[str]] = {name: [] for name in entries}
    for _, item in decisions_declared(model):
        if item.get("logged") in entries:
            adopters[item["logged"]].append(item.get("id", "?"))
    return adopters


def adoption_problem(label: str, item: dict, entries: dict) -> str | None:
    named = item["logged"]
    if named not in entries:
        return f"{label}: logged names unknown entry {named}"
    successor = entries[named].get("supersededBy")
    if successor:
        return f"{label}: {named} is superseded; adopt {successor}"
    if not item.get("logCheck"):
        return (
            f"{label}: logged without logCheck; say whether the code holds "
            "to it"
        )
    return None


def adoption_problems(model: dict, entries: dict[str, dict]) -> list[str]:
    problems = [
        adoption_problem(label, item, entries)
        for label, item in decisions_declared(model)
        if item.get("logged")
    ]
    adopters = adopters_of(model, entries)
    problems += [
        f"decision log {name}: no decision adopts it; verify it in the "
        "chapter that enforces it"
        for name, adopting in adopters.items()
        if not adopting and entries[name].get("status") == "active"
    ]
    problems += [
        f"decision log {name}: adopted by {', '.join(adopting)}; one "
        "decision verifies each entry"
        for name, adopting in adopters.items()
        if len(adopting) > 1
    ]
    return [problem for problem in problems if problem]


def contradicted_log_check(
    label: str, check: str, entry: dict, found: list[tuple[dict, bool]]
) -> str | None:
    missing = [location for location, there in found if not there]
    if check == NOTHING_FOUND and not missing:
        return (
            f"{label}: logCheck not-found, but every anchor of {entry['id']} "
            "is in its file at head"
        )
    if check != NOTHING_FOUND and missing:
        location = missing[0]
        return (
            f"{label}: logCheck {check}, but {entry['id']}'s anchor "
            f'"{location["anchor"]}" is not in {location["file"]} at head; '
            "say not-found"
        )
    return None


def log_check_problems(
    model: dict, entries: dict[str, dict], diff: dict
) -> list[str]:
    problems: list[str | None] = []
    for label, item in decisions_declared(model):
        entry = entries.get(item.get("logged"))
        if entry is None or not item.get("logCheck"):
            continue
        found = [
            (location, anchor_found(location, diff))
            for location in entry.get("enforcedAt", [])
        ]
        problems += [
            Note(
                f"decision log {entry['id']}: {location['file']} is not a "
                "changed file; its anchor is unverified"
            )
            for location, there in found
            if there is None
        ]
        if found and all(there is not None for _, there in found):
            problems.append(
                contradicted_log_check(label, item["logCheck"], entry, found)
            )
    return [problem for problem in problems if problem]


def unlogged_note(model: dict) -> list[str]:
    unlogged = [
        item.get("id", "?")
        for _, item in decisions_declared(model)
        if not item.get("logged")
    ]
    if not unlogged:
        return []
    are = "is" if len(unlogged) == 1 else "are"
    return [
        Note(
            f"{counted(len(unlogged), 'decision')} {are} not in the decision "
            f"log: {', '.join(unlogged)}"
        )
    ]


def stale_spans(decision_log: dict, diff: dict) -> list[str]:
    if not decision_log.get("inPullRequest"):
        return []
    lines = side_lines(diff.get(decision_log.get("plan"), {}), "new")
    return [
        f"decision log {entry['id']}: its lines in the plan moved; run "
        "decision_log.py again"
        for entry in decision_log.get("entries", [])
        if spaced_evenly(lines.get(entry["span"]["start"], ""))
        != spaced_evenly(entry["span"]["anchor"])
    ]


def decision_log_warnings(model: dict, diff: dict) -> list[str]:
    decision_log = model.get("decisionLog")
    if decision_log is None:
        return logged_without_a_log(model)
    entries = {entry["id"]: entry for entry in decision_log.get("entries", [])}
    return [
        *(
            Note(f"decision log {problem}")
            for problem in decision_log.get("problems", [])
        ),
        *adoption_problems(model, entries),
        *log_check_problems(model, entries, diff),
        *unlogged_note(model),
        *stale_spans(decision_log, diff),
    ]


def check(model: dict, diff: dict) -> list[str]:
    """Return a warning for every reference the page could not honour."""
    warnings = []
    for chapter in model["chapters"]:
        warnings += passage_warnings(chapter, diff)
        for passage in chapter["passages"]:
            warnings += weight_warnings(passage)
    known = {finding["id"] for finding in model["findings"]}
    known |= set(model.get("findingAliases", {}))
    warnings += [
        unknown_unless_pending(
            f"{where}: unknown finding {ref}", ref, pending_ids(model)
        )
        for where, ref in finding_references(model)
        if ref not in known
    ]
    for row in model["ledger"]:
        warnings += ledger_warnings(row, diff)
    warnings += anchor_warnings(model, diff)
    warnings += figure_warnings(model)
    warnings += design_warnings(model)
    warnings += article_warnings(model, diff)
    warnings += readiness_warnings(model)
    warnings += budget_warnings(model, model["depth"])
    warnings += evidence_warnings(model, diff)
    warnings += reference_warnings(model, diff)
    warnings += vocabulary_warnings(model)
    warnings += decision_log_warnings(model, diff)
    warnings += finding_check_warnings(model)
    warnings += answer_warnings(model, diff)
    passage_ids = [
        p["id"] for chapter in model["chapters"] for p in chapter["passages"]
    ]
    ledger_ids = [row["id"] for row in model["ledger"]]
    for ids, kind in ((passage_ids, "passage"), (ledger_ids, "ledger row")):
        warnings += [
            f"duplicate {kind} id {i}"
            for i in sorted(set(ids))
            if ids.count(i) > 1
        ]
    return warnings


WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\u2019-]*")
FIGURE_FIELDS = frozenset(("figure", "figures"))
NOT_PROSE = FIGURE_FIELDS | frozenset(
    (
        "id",
        "file",
        "side",
        "start",
        "end",
        "anchor",
        "where",
        "kind",
        "tone",
        "status",
        "severity",
        "level",
        "chapter",
        "carries",
        "refs",
        "findings",
        "pinnedBy",
        "lines",
        "source",
        "weight",
        "number",
        "part",
        "owns",
        "pins",
        "claim",
        "spans",
        "covers",
        "toRead",
        "reads",
        "familyKind",
        "familyView",
        "cases",
        "everyCase",
        "testsHeld",
        "helpersHeld",
        "pinnedIn",
        "digest",
        "replaces",
    )
)
CHAPTER_OPENING = ("title", "oneLiner", "purpose", "mechanism")
HEADLINE_FIELDS = ("decision", "name", "text")
SIDES = ("new", "old")


class LineRead(NamedTuple):
    layer: str
    risk: str
    path: str
    side: str
    number: int


@dataclass(frozen=True)
class PathSize:
    words: int = 0
    figures: int = 0
    minutes: float = 0
    lines: frozenset[LineRead] = frozenset()

    def __add__(self, other: PathSize) -> PathSize:
        return PathSize(
            self.words + other.words,
            self.figures + other.figures,
            self.minutes + other.minutes,
            self.lines | other.lines,
        )

    def as_json(self) -> dict:
        counted = Counter((line.layer, line.risk) for line in self.lines)
        return {
            "words": self.words,
            "figures": self.figures,
            "minutes": self.minutes,
            "lines": [
                {"layer": layer, "risk": risk, "n": n}
                for (layer, risk), n in sorted(counted.items())
            ],
        }


@dataclass(frozen=True)
class CodeSpan:
    path: str
    side: str
    start: int
    end: int

    @property
    def numbers(self) -> range:
        return range(self.start, self.end + 1)

    def without(self, numbers: set[int]) -> list[CodeSpan]:
        kept = [n for n in self.numbers if n not in numbers]
        runs: list[CodeSpan] = []
        for n in kept:
            if runs and runs[-1].end == n - 1:
                runs[-1] = CodeSpan(self.path, self.side, runs[-1].start, n)
            else:
                runs.append(CodeSpan(self.path, self.side, n, n))
        return runs

    @classmethod
    def owned(cls, path: str, span: str) -> CodeSpan:
        side, _, numbers = span.partition(":")
        start, _, end = numbers.partition("-")
        return cls(path, side, int(start), int(end or start))


@dataclass(frozen=True)
class PathReference:
    text: str
    minutes: float | None = None

    @property
    def kind(self) -> str:
        return self.text.partition(":")[0]

    @property
    def ident(self) -> str:
        return self.text.partition(":")[2]

    def holds(self, other: PathReference) -> bool:
        return bool(self.ident) and other.text.startswith(f"{self.text}:")


def words_in(value: object) -> int:
    if isinstance(value, str):
        return len(WORD.findall(value))
    if isinstance(value, dict):
        return sum(
            words_in(held)
            for field, held in value.items()
            if field not in NOT_PROSE
        )
    if isinstance(value, list):
        return sum(words_in(item) for item in value)
    return 0


def figures_held(field: str, value: object) -> int:
    if field == "figure":
        return int(isinstance(value, dict))
    if field == "figures":
        listed = value if isinstance(value, list) else []
        return sum(isinstance(figure, dict) for figure in listed)
    return figures_in(value)


def figures_in(value: object) -> int:
    if isinstance(value, dict):
        return sum(figures_held(field, held) for field, held in value.items())
    if isinstance(value, list):
        return sum(figures_in(item) for item in value)
    return 0


def code_spans(passage: dict, field: str) -> list[CodeSpan]:
    held = passage.get(field, [])
    by_path = held if is_bulk(passage) else {passage["file"]: held}
    return [
        CodeSpan.owned(path, span)
        for path, spans in by_path.items()
        for span in spans
    ]


def code_owned_by(passage: dict) -> list[CodeSpan]:
    return code_spans(passage, "owns")


def code_read_by(passage: dict) -> list[CodeSpan]:
    spans = code_spans(passage, "toRead" if is_bulk(passage) else "owns")
    echoed = test_families.echoed_lines(passage.get("cases") or [])
    if not echoed:
        return spans
    return [kept for span in spans for kept in span.without(echoed)]


def code_read_in(chapter: dict) -> list[CodeSpan]:
    return [
        span
        for passage in chapter.get("passages", [])
        for span in code_read_by(passage)
    ]


def code_owned_in(chapter: dict) -> list[CodeSpan]:
    return [
        span
        for passage in chapter.get("passages", [])
        for span in code_owned_by(passage)
    ]


def declared_items(model: dict, key: str) -> list[dict]:
    holders = [model["design"], *model["chapters"]]
    return [item for holder in holders for item in holder.get(key, [])]


class PathReading:
    def __init__(self, model: dict, diff: dict, view_ids: set[str]) -> None:
        self.model = model
        self.diff = diff
        self.view_ids = view_ids
        self.files = {file["path"]: file for file in model["files"]}
        self.chapters = {
            chapter["id"]: chapter for chapter in model["chapters"]
        }
        self.passages = {
            passage["id"]: passage
            for chapter in model["chapters"]
            for passage in chapter.get("passages", [])
        }
        self.layer_ids = [layer["id"] for layer in model["layers"]]
        self.covered = self.lines_in_chapters()

    def lines_in_chapters(self) -> dict[tuple[str, str], set[int]]:
        covered: dict[tuple[str, str], set[int]] = {}
        for chapter in self.model["chapters"]:
            for span in code_owned_in(chapter):
                covered.setdefault((span.path, span.side), set()).update(
                    span.numbers
                )
        return covered

    def line_read(self, path: str, side: str, number: int) -> LineRead:
        file = self.files[path]
        risk = file.get("risk", "skim")
        return LineRead(file["layer"], risk, path, side, number)

    def lines_of(self, spans: list[CodeSpan]) -> PathSize:
        return PathSize(
            lines=frozenset(
                self.line_read(span.path, span.side, number)
                for span in spans
                if span.path in self.files
                for number in span.numbers
            )
        )

    def headline_of(self, ident: str) -> str:
        for key in EVIDENCED_KEYS:
            for item in declared_items(self.model, key):
                if item.get("id") == ident:
                    return next(
                        (item[f] for f in HEADLINE_FIELDS if f in item), ""
                    )
        return ""


PathReader = Callable[[PathReading, PathReference], PathSize | str]


def whole_chapter(reading: PathReading, chapter: dict) -> PathSize:
    prose = PathSize(words=words_in(chapter), figures=figures_in(chapter))
    return prose + reading.lines_of(code_read_in(chapter))


def chapter_figures(_: PathReading, chapter: dict) -> PathSize:
    return PathSize(
        words=sum(words_in(chapter.get(field)) for field in CHAPTER_OPENING),
        figures=figures_held("figures", chapter.get("figures")),
    )


def passage_size(reading: PathReading, passage: dict) -> PathSize:
    prose = PathSize(words=words_in(passage), figures=figures_in(passage))
    return prose + reading.lines_of(code_read_by(passage))


def chapter_tests(reading: PathReading, chapter: dict) -> PathSize:
    return sum(
        (
            passage_size(reading, passage)
            for passage in chapter.get("passages", [])
            if passage.get("part") == TESTS_PART
        ),
        PathSize(),
    )


CHAPTER_PARTS: dict[str, Callable[[PathReading, dict], PathSize]] = {
    "": whole_chapter,
    "figures": chapter_figures,
    "tests": chapter_tests,
}


def passage_read(
    reading: PathReading, reference: PathReference
) -> PathSize | str:
    passage = reading.passages.get(reference.ident)
    if passage is None:
        named = reference.ident or "named"
        return unknown_unless_pending(
            f"no passage {named}; give one as passage:<id>",
            named,
            pending_ids(reading.model),
        )
    return passage_size(reading, passage)


def chapter_read(
    reading: PathReading, reference: PathReference
) -> PathSize | str:
    ident, _, part = reference.ident.partition(":")
    chapter = reading.chapters.get(ident)
    if chapter is None:
        return unknown_unless_pending(
            f"no chapter {ident or 'named'}; give one as chapter:<id>",
            ident,
            pending_ids(reading.model),
        )
    if part not in CHAPTER_PARTS:
        parts = ", ".join(f"chapter:{ident}:{p}" for p in CHAPTER_PARTS if p)
        return f"chapter {ident} has no part {part}; read {parts}"
    return CHAPTER_PARTS[part](reading, chapter)


def design_size(reading: PathReading) -> PathSize:
    design = reading.model["design"]
    article = design.get("article", [])
    words = words_in(design.get("summary")) + words_in(design.get("signOff"))
    words += sum(words_in(section.get("heading")) for section in article)
    for _, block in article_blocks(design):
        if block.get("kind") == "prose":
            words += words_in(block.get("md"))
        if block.get("kind") == "aside":
            words += sum(
                words_in(reading.headline_of(ref))
                for ref in block.get("refs", [])
            )
    figures = (
        figures_in(article)
        if article
        else figures_held("figures", design.get("figures"))
    )
    excerpted = [
        CodeSpan(
            block["file"],
            block.get("side", "new"),
            block["start"],
            block["end"],
        )
        for _, block in excerpts(design)
    ]
    figures += int(bool(reading.model.get("moduleMap")))
    return PathSize(words=words, figures=figures) + reading.lines_of(excerpted)


def decisions_size(reading: PathReading) -> PathSize:
    return PathSize(words=words_in(declared_items(reading.model, "decisions")))


def invariants_size(reading: PathReading) -> PathSize:
    return PathSize(words=words_in(declared_items(reading.model, "invariants")))


def findings_size(reading: PathReading) -> PathSize:
    return PathSize(words=words_in(reading.model["findings"]))


def ledger_size(reading: PathReading) -> PathSize:
    rows = reading.model["ledger"]
    called = [
        CodeSpan(
            row["file"],
            "new",
            row.get("start", row["line"]),
            row.get("end", row["line"]),
        )
        for row in rows
    ]
    return PathSize(words=words_in(rows)) + reading.lines_of(called)


def readiness_size(reading: PathReading) -> PathSize:
    return PathSize(words=words_in(reading.model["readiness"]))


def layer_read(
    reading: PathReading, reference: PathReference
) -> PathSize | str:
    layer = reference.ident
    if layer not in reading.layer_ids:
        known = ", ".join(reading.layer_ids)
        return f"no layer {layer or 'named'}; the layers are {known}"
    unread = frozenset(
        reading.line_read(file["path"], side, number)
        for file in reading.model["files"]
        if file["layer"] == layer and file["path"] in reading.diff
        for side in SIDES
        for number in uncovered_lines(reading, file["path"], side)
    )
    return PathSize(lines=unread)


def uncovered_lines(reading: PathReading, path: str, side: str) -> set[int]:
    changed = changed_numbers(reading.diff[path], side)
    return changed - reading.covered.get((path, side), set())


def view_read(reading: PathReading, reference: PathReference) -> PathSize | str:
    if reference.ident not in reading.view_ids:
        known = ", ".join(sorted(reading.view_ids)) or "none"
        return f"no view {reference.ident or 'named'}; the views are {known}"
    if reference.minutes is None:
        return (
            "give the minutes it takes, as "
            f'{{"ref": "{reference.text}", "minutes": …}}'
        )
    return PathSize(minutes=reference.minutes)


def whole_only(size_of: Callable[[PathReading], PathSize]) -> PathReader:
    def read(reading: PathReading, reference: PathReference) -> PathSize | str:
        if reference.ident:
            whole = reference.kind
            return f"{whole} is read whole; it has no part {reference.ident}"
        return size_of(reading)

    return read


PATH_READS: dict[str, PathReader] = {
    "design": whole_only(design_size),
    "chapter": chapter_read,
    "passage": passage_read,
    "decisions": whole_only(decisions_size),
    "invariants": whole_only(invariants_size),
    "findings": whole_only(findings_size),
    "ledger": whole_only(ledger_size),
    "readiness": whole_only(readiness_size),
    "layer": layer_read,
    "view": view_read,
}


def path_reference(read: object) -> PathReference | None:
    if isinstance(read, str):
        return PathReference(read)
    if isinstance(read, dict) and isinstance(read.get("ref"), str):
        minutes = read.get("minutes")
        timed = is_a(minutes, int) or isinstance(minutes, float)
        return PathReference(read["ref"], minutes if timed else None)
    return None


def size_read(reading: PathReading, reference: PathReference) -> PathSize | str:
    reader = PATH_READS.get(reference.kind)
    if reader is None:
        kinds = ", ".join(PATH_READS)
        return f"nothing of that kind; a path reads {kinds}"
    return reader(reading, reference)


def path_size(
    reading: PathReading, reads: list, named: str
) -> tuple[PathSize, list[str]]:
    warnings = []
    distinct: dict[str, PathReference] = {}
    for read in reads:
        reference = path_reference(read)
        if reference is None:
            warnings.append(
                f"{named} reads {json.dumps(read)}: give a reference, "
                'or {"ref": …, "minutes": …}'
            )
        else:
            distinct.setdefault(reference.text, reference)
    sized = {}
    for reference in distinct.values():
        size = size_read(reading, reference)
        if isinstance(size, str):
            warnings.append(at(f"{named} reads {reference.text}", size))
        else:
            sized[reference] = size
    total = PathSize()
    for reference, size in sized.items():
        if not any(whole.holds(reference) for whole in sized):
            total += size
    return total, warnings


def size_overview_paths(
    model: dict, diff: dict, view_ids: set[str]
) -> list[str]:
    reading = PathReading(model, diff, view_ids)
    warnings = []
    for position, path in enumerate(model["overview"].get("paths", []), 1):
        named = f'overview: path "{path.get("title") or position}"'
        if "time" in path:
            del path["time"]
            warnings.append(
                f"{named} gives a time; the page works it out from reads"
            )
        reads = path.get("reads")
        if not (isinstance(reads, list) and reads):
            warnings.append(
                f"{named} names no reads; list what it has the reviewer read"
            )
            continue
        size, problems = path_size(reading, reads, named)
        path["size"] = size.as_json()
        warnings += problems
    return warnings


def inline_script(code: str) -> str:
    safe = re.sub(r"</(script)", r"<\\/\1", code, flags=re.IGNORECASE)
    return f"<script>\n{safe}\n</script>"


def inline_json(name: str, value: object) -> str:
    text = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    text = text.replace("</", "<\\/").replace("<!--", "<\\!--")
    return f"<script>window.{name}={text};</script>"


def with_views(page: str, views: list[str]) -> str:
    return page.replace(VIEWS_MARKER, "".join(map(inline_script, views)))


ASKS_FOR_A_DIAGRAM = re.compile(r"\bapi\.(diagram|drawInto)\(")


def draws_diagrams(views: list[str]) -> bool:
    """Say whether any view lays a diagram out in the page."""
    return any(ASKS_FOR_A_DIAGRAM.search(view) for view in views)


def layout_engine() -> str:
    """Return the kit and its layout engine as one script, or nothing."""
    node = shutil.which("node")
    if not node:
        return ""
    run = subprocess.run(
        [node, str(KIT / "bin/diagram.js"), "bundle"],
        capture_output=True,
        text=True,
        check=False,
    )
    return run.stdout if run.returncode == 0 else ""


def with_page_models(page: str, views: list[str]) -> str:
    models = (
        *(KIT / module for module in KIT_MODULES),
        COVERAGE_MODEL,
        REVIEW_PACE_MODEL,
        REVIEW_ACTIVITY_MODEL,
        ITEM_ADDRESSES_MODEL,
        VERDICT_MARKS_MODEL,
        PROSE_REFERENCES_MODEL,
        PASSAGE_EVIDENCE_MODEL,
        PASSAGE_TERMS_MODEL,
        REVIEW_SECTIONS_MODEL,
        CATALOGUE_MODEL,
        REVIEW_NOTES_MODEL,
        TARGET_RENAMES_MODEL,
        READINESS_MODEL,
        FILE_NAVIGATOR_MODEL,
        BULK_VERDICTS_MODEL,
        REVIEW_KEYS_MODEL,
        PEEK_PLACEMENT_MODEL,
        SAVING_MODEL,
        RECHECKS_MODEL,
        READING_FRAMES_MODEL,
        MOVED_LINES_MODEL,
        SYMBOL_INDEX_MODEL,
        TEST_PINS_MODEL,
        TEST_FAMILIES_MODEL,
        DECK_RELEASE_MODEL,
        PLACE_MEMORY_MODEL,
        ASKING_MODEL,
        SKELETONS_MODEL,
    )
    styles = f"<style>{(KIT / 'lib/diagram.css').read_text()}</style>"
    scripts = "".join(inline_script(model.read_text()) for model in models)
    if draws_diagrams(views):
        scripts += inline_script(layout_engine())
    return page.replace(MODELS_MARKER, styles + scripts)


def embedded_fonts() -> str:
    """Return the faces diagrams are sized for, so they need no network."""
    faces = []
    for font in sorted((KIT / "vendor/fonts").glob("*.woff2")):
        family, weight = re.fullmatch(
            r"(.+)-latin-(\d+)-normal", font.stem
        ).groups()
        data = base64.b64encode(font.read_bytes()).decode()
        faces.append(
            f'@font-face{{font-family:"{KIT_FONT_FAMILIES[family]}";'
            f"font-weight:{weight};font-display:block;"
            f'src:url(data:font/woff2;base64,{data}) format("woff2")}}'
        )
    return f"<style>{''.join(faces)}</style>"


def complete_document(page: str) -> str:
    """Return the page inside the document head and body both layouts need."""
    head, separator, body = page.partition("</style>")
    if not separator:
        head, body = "", page
    return f"{SKELETON_HEAD}{head}{separator}</head><body>{body}{SKELETON_TAIL}"


def standalone(
    page: str,
    content: dict,
    diff: dict,
    views: list[str],
    vendor: dict[str, str],
    title: str,
    *,
    commits: dict | None = None,
    symbols: dict | None = None,
) -> str:
    """Return one HTML document that needs no server and no network."""
    page = page.replace(TITLE_PLACEHOLDER, html.escape(title))
    for name, (tag, _) in LIBRARIES.items():
        if name in vendor:
            page = page.replace(tag, inline_script(vendor[name]))
    data = inline_json("__EXPLORE_CONTENT", content)
    data += inline_json("__EXPLORE_DIFF", diff)
    if commits:
        data += inline_json("__EXPLORE_COMMITS", commits)
    if symbols:
        data += inline_json("__EXPLORE_SYMBOLS", symbols)
    page = with_views(page.replace(DATA_MARKER, data), views)
    page = with_page_models(
        page.replace(MODELS_MARKER, embedded_fonts() + MODELS_MARKER), views
    )
    return complete_document(page)


def hosted(
    page: str,
    out_dir: Path,
    content: dict,
    diff: dict,
    views: list[str],
    title: str,
    *,
    commits: dict | None = None,
    symbols: dict | None = None,
) -> list[str]:
    """Write the page and its data files; return the names it wrote."""
    out_dir.mkdir(parents=True, exist_ok=True)
    page = page.replace(TITLE_PLACEHOLDER, html.escape(title))
    page = with_views(page.replace(DATA_MARKER, ""), views)
    page = with_page_models(page, views)
    (out_dir / "index.html").write_text(complete_document(page))
    data = {
        "content.json": content,
        "diff.json": diff,
        "symbols.json": symbols,
        "commits.json": commits,
    }
    written = ["index.html"]
    for name, value in data.items():
        if value or name in ("content.json", "diff.json"):
            (out_dir / name).write_text(compact(value))
            written.append(name)
    return written


REGISTERED_VIEW = re.compile(
    r"registerView\(\s*\{\s*id:\s*['\"]([A-Za-z0-9-]+)['\"]"
)


def view_files(workspace: Path, manifest: dict) -> list[Path]:
    views = workspace / "views"
    named = manifest.get("views")
    paths = [views / name for name in named] if named else []
    return paths or sorted(views.glob("*.js"))


def view_sources(workspace: Path, manifest: dict) -> list[str]:
    return [path.read_text() for path in view_files(workspace, manifest)]


def view_ids(paths: list[Path]) -> set[str]:
    present = [path for path in paths if path.exists()]
    registered = {
        ident
        for path in present
        for ident in REGISTERED_VIEW.findall(path.read_text())
    }
    return {path.stem for path in present} | registered


def counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


NAMED_ID = re.compile(r"(?<![\w./-])[\w-]+(?![\w/-]|\.\w)")


def names_any(remark: str, about: list[str]) -> bool:
    prefixes = tuple(
        ident if ident.endswith("-") else f"{ident}-" for ident in about
    )
    return any(
        token in about or token.startswith(prefixes)
        for token in NAMED_ID.findall(remark)
    )


def names_a_path(remark: str, paths: set[str]) -> bool:
    return any(
        re.search(rf"(?<![\w./-]){re.escape(path)}(?![\w/-]|\.\w)", remark)
        for path in paths
    )


def files_read_in(model: dict, about: list[str]) -> set[str]:
    return {
        path
        for chapter in model["chapters"]
        if chapter["id"] in about
        for passage in chapter["passages"]
        for path in files_of(passage)
    } | {
        file["path"] for file in model["files"] if file.get("chapter") in about
    }


def remarks_about(remarks: list, about: list[str], paths: set[str]) -> list:
    if not about:
        return remarks
    return [
        remark
        for remark in remarks
        if names_any(remark, about) or names_a_path(remark, paths)
    ]


def weight_tally(passages: list[dict]) -> str:
    by_weight: dict[str, list[int]] = defaultdict(list)
    for passage in passages:
        by_weight[weight_of(passage)].append(passage_words(passage))
    tallies = []
    for weight in WEIGHTS:
        counted_words = by_weight.get(weight)
        if not counted_words:
            continue
        tally = f"{weight} {len(counted_words)}"
        if WORD_BUDGETS.get(weight):
            average = round(sum(counted_words) / len(counted_words))
            tally += f" (avg {average})"
        tallies.append(tally)
    return ", ".join(tallies)


def chapter_part(chapter: dict) -> str:
    return f"chapter {chapter['id']}"


def ledger_words(model: dict, prefix: str) -> int:
    return words_in(
        [row for row in model["ledger"] if row["id"].startswith(prefix)]
    )


def word_report(model: dict, about: list[str]) -> list[str]:
    words = model["words"]
    chapters = [c for c in model["chapters"] if c["id"] in about or not about]
    named_parts = [chapter_part(chapter) for chapter in chapters]
    report = [f"{part} {words['byPart'][part]:,}" for part in named_parts]
    report += [
        f"ledger {prefix} {ledger_words(model, prefix):,}"
        for prefix in about
        if prefix.endswith("-")
    ]
    passages = [p for chapter in chapters for p in chapter["passages"]]
    if passages:
        report.append(f"passages {weight_tally(passages)}")
    deck = f"deck {words['total']:,}"
    if words["cap"]:
        deck += f" of {words['cap']:,} ({model['depth']})"
    return [*report, deck]


def checked(workspace: Path, about: list[str]) -> int:
    model, remarks = assemble(workspace, in_full=frozenset(about))
    remarks = remarks_about(remarks, about, files_read_in(model, about))
    warnings = [remark for remark in remarks if not isinstance(remark, Note)]
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    for remark in remarks:
        if isinstance(remark, Note):
            print(f"note: {remark}", file=sys.stderr)
    print(f"words: {'; '.join(word_report(model, about))}")
    return 1 if warnings else 0


def ids_named(about: list[str] | None) -> list[str]:
    return [
        ident.strip()
        for given in about or []
        for ident in given.split(",")
        if ident.strip()
    ]


def main(argv: list[str] | None = None) -> int:
    """Build the page; return 1 while a warning remains, and 0 otherwise."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--hosted", type=Path)
    parser.add_argument("--page", type=Path)
    parser.add_argument("--reanchor", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--about", action="append")
    args = parser.parse_args(argv)
    workspace = args.workspace
    if args.about and not args.check:
        parser.error("--about needs --check")
    if args.check:
        return checked(workspace, ids_named(args.about))
    if args.reanchor:
        for move in reanchor(workspace):
            print(f"reanchored {move}")
    kept_head_faults = remember_head(workspace)
    manifest = read_content(workspace / "explore.json", dict, []) or {}
    diff = load_json(workspace / "data/diff.json", {})
    head = (manifest.get("pr") or {}).get("head")
    outside, stale = outside_definitions(workspace, head)
    index = symbol_index(diff, outside)
    content, remarks = assemble(workspace, index)
    remarks = [*kept_head_faults, *remarks, *stale, *symbols_note(index)]
    notes = [remark for remark in remarks if isinstance(remark, Note)]
    warnings = [remark for remark in remarks if not isinstance(remark, Note)]
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    for note in notes:
        print(f"note: {note}", file=sys.stderr)
    remaining = f"{counted(len(warnings), 'warning')}, "
    remaining += counted(len(notes), "note")
    status = 1 if warnings else 0
    page_path = args.page or workspace / "page.html"
    if not page_path.exists():
        page_path = ASSETS / "page.html"
    page = page_path.read_text()
    views = view_sources(workspace, manifest)
    commits = load_json(workspace / "data/commits.json", {})
    title = content["title"]
    if args.hosted:
        written = hosted(
            page,
            args.hosted,
            content,
            diff,
            views,
            title,
            commits=commits,
            symbols=index,
        )
        print(f"wrote {args.hosted}/{', '.join(written)}: {remaining}")
        return status
    vendor = {
        name: (ASSETS / path).read_text()
        for name, (_, path) in LIBRARIES.items()
    }
    out = args.out or workspace / page_name(content["pr"].get("number"))
    out.write_text(
        standalone(
            page,
            content,
            diff,
            views,
            vendor,
            title,
            commits=commits,
            symbols=index,
        )
    )
    passages = sum(len(c["passages"]) for c in content["chapters"])
    chapters = f"{len(content['chapters'])} chapters"
    if content["pending"]:
        chapters += f" and {len(content['pending'])} pending"
    print(
        f"wrote {out} ({out.stat().st_size / 1_048_576:.1f} MiB): "
        f"{chapters}, {passages} passages, "
        f"{len(content['ledger'])} ledger rows, "
        f"{len(content['findings'])} findings, {remaining}"
    )
    return status


if __name__ == "__main__":
    sys.exit(main())
