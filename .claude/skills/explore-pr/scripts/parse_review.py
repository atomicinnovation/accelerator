"""Turn a review-pr review into the explore-pr findings list.

Usage: parse_review.py REVIEW_MD CHANGED_FILES OUT_JSON [--prefix R1]

Each lens's comments merge into the inline comment they belong to, the
summary's General Findings and Additional Findings are read beside them, general
findings are kept without a location, and the result is ordered by severity
and numbered PREFIX-01, PREFIX-02, ... Findings that repeat one another are
marked duplicateOf the first of them. CHANGED_FILES lists the PR's paths, one
per line, so the short paths a review uses expand to repository paths.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wording import content_words, likeness, overlap

SEVERITY_ORDER = {"critical": 0, "major": 1, "minor": 2, "suggestion": 3}
SEVERITY = r"(critical|major|minor|suggestion)"
SEVERITY_SIGNS = {"🔴": "critical", "🟡": "major", "🔵": "minor"}
SIGN = f"(?P<sign>[{''.join(SEVERITY_SIGNS)}])"
LENSES = {
    "architecture",
    "clarity",
    "code-quality",
    "compatibility",
    "completeness",
    "correctness",
    "database",
    "dependency",
    "documentation",
    "performance",
    "portability",
    "safety",
    "scope",
    "security",
    "standards",
    "test-coverage",
    "testability",
    "usability",
}
INLINE_HEADING = re.compile(r"`([^`]+)`(?:(?:\s+[—-]|:)\s+(.*))?$")
SEVERITY_LINE = re.compile(
    r"\*\*Severity\*\*: (\w+) \| "
    r"(?:\*\*Confidence\*\*: ([\w-]+) \| )?"
    r"\*\*Lens\*\*: ([^\n]+)"
)
SIGNED_TITLE = re.compile(
    rf"\s*{SIGN} \*\*(?P<lenses>[^*]+)\*\*\s*[:—-]\s*(?P<title>[^\n]*)"
)
FIRST_SENTENCE = re.compile(r".+?[.!?](?=\s|$)|.+", re.DOTALL)
SUMMARY_LIST = re.compile(
    r"^### (?:General|Additional) Findings\n(.*?)(?=^#{1,3} |^---$|\Z)",
    re.MULTILINE | re.DOTALL,
)
SUMMARY_ENTRY = re.compile(
    rf"^- {SIGN} (?P<text>.*(?:\n[ \t]+\S.*)*)", re.MULTILINE
)
PLACED_ENTRY = re.compile(r"`(?P<location>[^`]+)`(?: —|:| -)\s+(?P<said>.*)")
LENS_LED_ENTRY = re.compile(
    rf"\*\*(?P<lenses>[^*]+)\*\*(?: \({SEVERITY}\))?:?\s+(?P<said>.*)"
)
LEADING_SEVERITY = re.compile(rf"\({SEVERITY}\b")
BRACKET = re.compile(r"\s*\(([^()]*)\)")
ENDS_AT_INLINE = re.compile(r"\bSee (?:the )?inline comments?\.?$")
LENS_COMMENT = re.compile(
    r"^- `(?P<location>[^`]+)`(?: \((?:RIGHT|LEFT)\))?"
    rf"(?:, {SEVERITY}/(\w+): | \({SEVERITY}, (\w+)\) — "
    rf"| — {SEVERITY}, (\w+) — )(?P<text>.*)$",
    re.MULTILINE,
)
GENERAL_FINDING = re.compile(
    rf"^- (?:[^\w\s(`*]+\s+)?(?:\({SEVERITY}\)|{SEVERITY}(?::| —))\s+(.*)$",
    re.MULTILINE,
)
MERGE_NOTE = re.compile(
    r"\*\((Merged inline|Inline|Merged into the ([\w -]+) inline)\.?\)\*"
)
POINTS_AT_INLINE = re.compile(
    r"[\s;,]*\b(?:See (?:the )?inline comments?|Inline above"
    r"|folded into the inline comment|Merged into the inline)\b.*$",
    re.IGNORECASE | re.DOTALL,
)
ANY_NOTE = re.compile(r"\s*\*\([^)]*\)\*\.?")
TRAILING_LENSES = re.compile(r"\s*\([a-z, -]+\)$")
LOCATION = re.compile(r":(\d+)(?:-(\d+))?$")
SAME_PLACE_OVERLAP = 0.5
SAME_WORDING = 0.8
FEWEST_WORDS_TO_COMPARE = 4


def lens_key(name: str) -> str:
    return name.strip().lower().replace(" ", "-")


def lens_keys(names: str) -> list[str]:
    return [lens_key(name) for name in re.split(r"[,/+]", names)]


def expand(location: str, changed: list[str]) -> str:
    short = location.rpartition(": ")[2].partition(":")[0]
    hits = [p for p in changed if p == short or p.endswith("/" + short)]
    return hits[0] if hits else short


def lines_of(location: str) -> tuple[int | None, int | None]:
    match = LOCATION.search(location)
    if not match:
        return None, None
    start = int(match[1])
    return start, int(match[2] or start)


def section(text: str, start: str, end: str | None = None) -> str:
    if start not in text:
        return ""
    tail = text.split(start, 1)[1]
    return tail.split(end, 1)[0] if end else tail


def severity_of(sign: str, words: str | None) -> str:
    return words if words in SEVERITY_ORDER else SEVERITY_SIGNS[sign]


def described_by_severity_line(title: str | None, body: str) -> dict | None:
    line = SEVERITY_LINE.search(body)
    return line and {
        "title": title,
        "severity": line[1],
        "confidence": line[2],
        "lenses": lens_keys(line[3]),
        "body": SEVERITY_LINE.sub("", body),
    }


def described_by_sign(title: str | None, body: str) -> dict | None:
    in_heading = SIGNED_TITLE.match(title or "")
    signed = in_heading or SIGNED_TITLE.match(body)
    if not signed:
        return None
    said = signed["title"].strip()
    return {
        "title": title if title and not in_heading else said,
        "severity": severity_of(signed["sign"], said),
        "confidence": None,
        "lenses": lens_keys(signed["lenses"]),
        "body": body if in_heading else body[signed.end() :],
    }


def titled(description: dict) -> dict:
    """Name a comment after its first sentence when it has no title."""
    body = description["body"].strip().removesuffix("---").strip()
    title = description["title"]
    if not title or title in SEVERITY_ORDER:
        title = " ".join(FIRST_SENTENCE.match(body)[0].split()) if body else ""
    return {**description, "title": title, "body": body}


def inline_comments(text: str, changed: list[str]) -> list[dict]:
    part = section(text, "## Inline Comments", "## Per-Lens Results")
    comments = []
    for block in re.split(r"\n### ", "\n" + part)[1:]:
        heading, _, body = block.partition("\n")
        match = INLINE_HEADING.match(heading)
        if not match:
            continue
        location, title = match.groups()
        description = described_by_severity_line(
            title, body
        ) or described_by_sign(title, body)
        if not description:
            continue
        description = titled(description)
        start, end = lines_of(location)
        comments.append(
            {
                "file": expand(location, changed),
                "start": start,
                "end": end,
                **description,
                "title": TRAILING_LENSES.sub("", description["title"]),
                "kind": "inline",
                "summary": None,
            }
        )
    return comments


def bracketed_lenses(said: str) -> tuple[list[str], str | None, str]:
    """Return the lenses and severity named in brackets, and the rest."""
    lenses, severity = [], None

    def read(bracket: re.Match) -> str:
        nonlocal severity
        names = [lens_key(name) for name in re.split(r"[,/+;]", bracket[1])]
        if names[0] not in LENSES:
            return bracket[0]
        lenses.extend(
            name for name in names if name in LENSES and name not in lenses
        )
        severity = severity or next(
            (name for name in names if name in SEVERITY_ORDER), None
        )
        only_names = LENSES.union(SEVERITY_ORDER).issuperset(names)
        return "" if only_names else bracket[0]

    rest = BRACKET.sub(read, said)
    return lenses, severity, rest


def summary_entry(sign: str, text: str, changed: list[str]) -> dict:
    location = ""
    if led := LENS_LED_ENTRY.match(text):
        said, lenses = led["said"], lens_keys(led["lenses"])
        remark = LEADING_SEVERITY.match(said)
        severity = led[2] or (remark and remark[1])
    else:
        lenses, severity, said = bracketed_lenses(text)
        if placed := PLACED_ENTRY.match(said):
            location, said = placed["location"], placed["said"]
    start, end = lines_of(location)
    return {
        "file": expand(location, changed) if location else None,
        "start": start,
        "end": end,
        "severity": severity_of(sign, severity),
        "confidence": None,
        "lenses": lenses,
        "summary": said,
        "kind": "comment" if location else "general",
        "merge_into": (
            lenses[0] if lenses and ENDS_AT_INLINE.search(said) else None
        ),
    }


def summary_findings(text: str, changed: list[str]) -> list[dict]:
    return [
        summary_entry(entry["sign"], " ".join(entry["text"].split()), changed)
        for listed in SUMMARY_LIST.findall(text)
        for entry in SUMMARY_ENTRY.finditer(listed)
    ]


def merged_lens(raw: str, lens: str) -> str | None:
    """Return the lens whose inline comment `raw` belongs to, if any."""
    note = MERGE_NOTE.search(raw)
    if note:
        return lens_key(note[2] or lens)
    return lens if POINTS_AT_INLINE.search(raw) else None


def without_merge_notes(raw: str) -> str:
    return POINTS_AT_INLINE.sub("", ANY_NOTE.sub("", raw)).strip()


def lens_findings(text: str, changed: list[str]) -> list[dict]:
    findings = []
    lenses = section(text, "## Per-Lens Results")
    for block in re.split(r"\n### ", lenses)[1:]:
        name, _, body = block.partition("\n")
        lens = lens_key(name)
        comments = section(body, "**Comments**:", "**General Findings**")
        for comment in LENS_COMMENT.finditer(comments):
            severity, confidence = [
                group for group in comment.groups()[1:7] if group
            ]
            raw = comment["text"]
            start, end = lines_of(comment["location"])
            findings.append(
                {
                    "file": expand(comment["location"], changed),
                    "start": start,
                    "end": end,
                    "severity": severity,
                    "confidence": confidence,
                    "lenses": [lens],
                    "summary": without_merge_notes(raw),
                    "kind": "comment",
                    "merge_into": merged_lens(raw, lens),
                }
            )
        general = section(body, "**General Findings**:")
        for paren, bare, raw in GENERAL_FINDING.findall(general):
            severity = paren or bare
            if "*(Merged" in raw:
                continue
            findings.append(
                {
                    "file": None,
                    "start": None,
                    "end": None,
                    "severity": severity,
                    "confidence": None,
                    "lenses": [lens],
                    "summary": raw.strip(),
                    "kind": "general",
                    "merge_into": None,
                }
            )
    return findings


def merge_target(finding: dict, inlines: list[dict]) -> dict | None:
    if finding["file"] is None:
        sharing = [i for i in inlines if finding["merge_into"] in i["lenses"]]
        return sharing[0] if len(sharing) == 1 else None
    candidates = [i for i in inlines if i["file"] == finding["file"]]
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda i: (
            finding["merge_into"] not in i["lenses"],
            abs((i["start"] or 0) - (finding["start"] or 0)),
        ),
    )


def wording_of(finding: dict) -> str:
    return finding.get("title") or finding.get("summary") or ""


def lines_overlap(one: dict, other: dict) -> bool:
    if not (one.get("start") and other.get("start")):
        return False
    first = max(one["start"], other["start"])
    last = min(
        one.get("end") or one["start"], other.get("end") or other["start"]
    )
    return first <= last


def same_place(one: dict, other: dict) -> bool:
    return (
        bool(one.get("file"))
        and one["file"] == other.get("file")
        and lines_overlap(one, other)
        and overlap(wording_of(one), wording_of(other)) > SAME_PLACE_OVERLAP
    )


def same_wording(one: dict, other: dict) -> bool:
    ours, theirs = wording_of(one), wording_of(other)
    return (
        min(len(content_words(ours)), len(content_words(theirs)))
        >= FEWEST_WORDS_TO_COMPARE
        and likeness(ours, theirs) >= SAME_WORDING
    )


def clustered(findings: list[dict]) -> list[dict]:
    """Mark each finding that repeats an earlier one duplicateOf the first."""
    leader = list(range(len(findings)))

    def first_of(position: int) -> int:
        while leader[position] != position:
            position = leader[position]
        return position

    for later, finding in enumerate(findings):
        for earlier in range(later):
            other = findings[earlier]
            if same_place(other, finding) or same_wording(other, finding):
                one, two = sorted((first_of(earlier), first_of(later)))
                leader[two] = one
    for position, finding in enumerate(findings):
        first = first_of(position)
        if first != position:
            finding["duplicateOf"] = findings[first]["id"]
    return findings


def parse(text: str, changed: list[str], prefix: str) -> list[dict]:
    """Return the review's findings, merged, ordered and numbered."""
    inlines = inline_comments(text, changed)
    result = list(inlines)
    for finding in (
        *summary_findings(text, changed),
        *lens_findings(text, changed),
    ):
        target = (
            merge_target(finding, inlines) if finding["merge_into"] else None
        )
        if target is None:
            result.append(finding)
            continue
        if target["summary"] is None:
            target["summary"] = without_merge_notes(finding["summary"])
        target["lenses"] += [
            lens for lens in finding["lenses"] if lens not in target["lenses"]
        ]
    result.sort(
        key=lambda f: (
            SEVERITY_ORDER.get(f["severity"], 9),
            f["kind"] != "inline",
            f["file"] or "~",
            f["start"] or 0,
        )
    )
    for number, finding in enumerate(result, 1):
        finding["id"] = f"{prefix}-{number:02d}"
        finding.pop("merge_into", None)
        finding["summary"] = finding["summary"] or finding.get("title")
    return clustered(result)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("review", type=Path)
    parser.add_argument("changed_files", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--prefix", default="R1")
    args = parser.parse_args(argv)
    changed = [
        line.strip()
        for line in args.changed_files.read_text().splitlines()
        if line.strip()
    ]
    findings = parse(args.review.read_text(), changed, args.prefix)
    args.out.write_text(json.dumps(findings, indent=1, ensure_ascii=False))
    print(f"{len(findings)} findings")


if __name__ == "__main__":
    main()
