import re
from pathlib import Path

import pytest

REVIEW = """---
type: "pr-review"
---

## Code Review: #9 - Example

### Additional Findings

- noise

## Inline Comments

### `src/core/store.rs:10-14` — Store drops writes (correctness)
**Severity**: major | **Confidence**: high | **Lens**: correctness

The store drops a write when the queue is full.

---

## Per-Lens Results

### Correctness

**Comments**:
- `core/store.rs:10-14` (RIGHT), major/high: writes are dropped when full.\
 *(Merged inline.)*
- `core/load.rs:3` (RIGHT), minor/medium: the loader retries forever.

**General Findings**:
- suggestion: add a property test for the queue.

### Code Quality

**Comments**:
- `core/store.rs:12` (RIGHT), minor/high: the drop path is untested.\
 *(Merged into the correctness inline.)*

**General Findings**: none.
"""

CHANGED = ["src/core/store.rs", "src/core/load.rs"]


def test_lens_comments_merge_into_the_inline_comment_they_belong_to(script):
    findings = script("parse_review").parse(REVIEW, CHANGED, prefix="R1")

    store = [f for f in findings if f["file"] == "src/core/store.rs"]
    assert len(store) == 1
    assert store[0]["lenses"] == ["correctness", "code-quality"]
    assert store[0]["summary"] == "writes are dropped when full."
    assert "queue is full" in store[0]["body"]


def test_findings_are_ordered_by_severity_and_numbered(script):
    findings = script("parse_review").parse(REVIEW, CHANGED, prefix="R1")

    assert [(f["id"], f["severity"]) for f in findings] == [
        ("R1-01", "major"),
        ("R1-02", "minor"),
        ("R1-03", "suggestion"),
    ]


def test_short_paths_expand_to_the_changed_file_they_name(script):
    findings = script("parse_review").parse(REVIEW, CHANGED, prefix="R1")

    loader = next(f for f in findings if f["severity"] == "minor")
    assert (loader["file"], loader["start"]) == ("src/core/load.rs", 3)


def test_a_general_finding_has_no_location(script):
    findings = script("parse_review").parse(REVIEW, CHANGED, prefix="R1")

    general = findings[-1]
    assert general["kind"] == "general"
    assert general["file"] is None


SEVERITY_FIRST_REVIEW = """## Inline Comments

### `src/core/store.rs:10-14` — Store drops writes
**Severity**: major | **Confidence**: high | **Lens**: Correctness

The store drops a write when the queue is full.

---

## Per-Lens Results

### Correctness

**Strengths**:
- `src/core/load.rs:1` is tidy.

**Comments**:
- `src/core/store.rs:10-14` (major, high) — Writes are dropped when full.\
 See inline comment.
- `core/load.rs:3` (minor, medium) — The loader retries forever; cap it.

**General Findings**:
- 🔵 (suggestion) Add a property test for the queue.

### Code Quality

**Comments**:
- `src/core/store.rs:12` (RIGHT) — minor, high — The drop path is untested.\
 Inline above.

**General Findings**:
- minor — The queue type has two names.
"""


def test_a_comment_written_severity_first_is_read(script):
    findings = script("parse_review").parse(
        SEVERITY_FIRST_REVIEW, CHANGED, prefix="R1"
    )

    loader = next(f for f in findings if f["file"] == "src/core/load.rs")
    assert (loader["severity"], loader["start"], loader["kind"]) == (
        "minor",
        3,
        "comment",
    )
    assert loader["summary"] == "The loader retries forever; cap it."


def test_a_comment_that_points_at_its_inline_merges_into_it(script):
    findings = script("parse_review").parse(
        SEVERITY_FIRST_REVIEW, CHANGED, prefix="R1"
    )

    store = [f for f in findings if f["file"] == "src/core/store.rs"]
    assert len(store) == 1
    assert store[0]["lenses"] == ["correctness", "code-quality"]
    assert store[0]["summary"] == "Writes are dropped when full."


def test_a_general_finding_led_by_a_severity_marker_is_read(script):
    findings = script("parse_review").parse(
        SEVERITY_FIRST_REVIEW, CHANGED, prefix="R1"
    )

    general = [
        (f["severity"], f["summary"])
        for f in findings
        if f["kind"] == "general"
    ]
    assert general == [
        ("minor", "The queue type has two names."),
        ("suggestion", "Add a property test for the queue."),
    ]


def test_a_pointer_to_the_inline_comments_in_the_plural_merges(script):
    review = SEVERITY_FIRST_REVIEW.replace(
        "See inline comment.", "See the inline comments."
    )

    findings = script("parse_review").parse(review, CHANGED, prefix="R1")

    store = [f for f in findings if f["file"] == "src/core/store.rs"]
    assert len(store) == 1
    assert store[0]["summary"] == "Writes are dropped when full."


REPEATED_REVIEW = """## Inline Comments

### `src/core/serving.rs:207-216` — Serving slot held through retry backoff \
stalls the pool's only slot
**Severity**: major | **Confidence**: high | **Lens**: Performance

The slot stays held while the fetch backs off.

---

### `src/core/services.rs:98-107` — A DOI ticket re-presented after the \
Crossref pool changes silently joins afresh
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

The ticket is keyed by pool.

---

### `src/cli/fetch_command.rs:108-119` — DoiAdapters restates the service \
ServiceAdapters was built to name once
**Severity**: minor | **Confidence**: medium | **Lens**: Code Quality

Name the service once.

---

## Per-Lens Results

### Performance

**Comments**:
- `core/serving.rs:207-216` (minor, high) — The serving slot is held \
through retry backoff.

**General Findings**:
- (suggestion) `Service::code()` doubles as the persistence key and the \
diagnostic label.

### Architecture

**Comments**:
- `core/services.rs:98-107` (suggestion, low) — Pool-keyed queues orphan a \
DOI ticket when `crossref.mailto` changes.
- `cli/main.rs:400` (suggestion, medium) — `DoiAdapters` restates the \
service `ServiceAdapters` was built to name once.
- `core/store.rs:1` (minor, high) — Store drops writes.
- `core/load.rs:5` (minor, high) — Store drops writes.

**General Findings**:
- (suggestion) `Service::code()` doubles as the persistence key and the \
diagnostic label.
"""

REPEATED_CHANGED = [
    "src/core/serving.rs",
    "src/core/services.rs",
    "src/core/store.rs",
    "src/core/load.rs",
    "src/cli/fetch_command.rs",
    "src/cli/main.rs",
]


def repeated_findings(script):
    return script("parse_review").parse(
        REPEATED_REVIEW, REPEATED_CHANGED, prefix="R1"
    )


def located(findings, path, start=None):
    return next(
        f for f in findings if f["file"] == path and start in {None, f["start"]}
    )


def duplicates_of(findings):
    return {f["id"]: f["duplicateOf"] for f in findings if "duplicateOf" in f}


def test_a_lens_comment_repeating_its_inline_comment_is_its_duplicate(
    script,
):
    findings = repeated_findings(script)

    inline = located(findings, "src/core/serving.rs")
    repeat = next(
        f
        for f in findings
        if f["file"] == "src/core/serving.rs" and f["kind"] == "comment"
    )
    assert repeat["duplicateOf"] == inline["id"]


def test_a_duplicate_keeps_its_own_id_clustering_never_renumbers(
    script, monkeypatch
):
    parser = script("parse_review")
    clustered = parser.parse(REPEATED_REVIEW, REPEATED_CHANGED, prefix="R1")
    monkeypatch.setattr(parser, "clustered", lambda findings: findings)

    unclustered = parser.parse(REPEATED_REVIEW, REPEATED_CHANGED, prefix="R1")

    assert [(f["id"], f["summary"]) for f in clustered] == [
        (f["id"], f["summary"]) for f in unclustered
    ]


def test_the_leader_is_the_first_of_the_cluster_in_numbered_order(script):
    findings = repeated_findings(script)

    leader = located(findings, "src/core/serving.rs")
    assert (leader["id"], leader["severity"]) == ("R1-01", "major")
    assert "duplicateOf" not in leader


def test_findings_at_overlapping_lines_that_say_different_things_stay_apart(
    script,
):
    findings = repeated_findings(script)

    at_services = [f for f in findings if f["file"] == "src/core/services.rs"]
    assert len(at_services) == 2
    assert all("duplicateOf" not in f for f in at_services)


def test_findings_worded_alike_are_duplicates_wherever_they_are(script):
    findings = repeated_findings(script)

    inline = located(findings, "src/cli/fetch_command.rs")
    repeat = located(findings, "src/cli/main.rs")
    assert repeat["duplicateOf"] == inline["id"]


def test_findings_worded_alike_but_too_short_to_compare_stay_apart(script):
    findings = repeated_findings(script)

    for path in ("src/core/store.rs", "src/core/load.rs"):
        assert "duplicateOf" not in located(findings, path)


def test_clusters_are_transitive(script):
    def finding(finding_id, start, end, title):
        return {
            "id": finding_id,
            "file": "src/a.rs",
            "start": start,
            "end": end,
            "title": title,
            "summary": title,
        }

    findings = [
        finding("R1-01", 1, 5, "The lease is dropped before the reap"),
        finding("R1-02", 4, 8, "The lease is dropped before the reap check"),
        finding("R1-03", 7, 10, "Dropped before the reap check, untested"),
    ]

    clustered = script("parse_review").clustered(findings)

    assert duplicates_of(clustered) == {"R1-02": "R1-01", "R1-03": "R1-01"}


def test_general_findings_are_clustered_by_wording_alone(script):
    findings = repeated_findings(script)

    general = [f for f in findings if f["kind"] == "general"]
    assert len(general) == 2
    assert general[1]["duplicateOf"] == general[0]["id"]


SUMMARISED_REVIEW = """## Code Review: #9 - Example

**Verdict:** COMMENT

### Strengths

- ✅ The queue is small.

### General Findings

- 🔵 **Safety**: A crash between the write
  and the sync is not covered.
- 🟡 **Test Coverage / Code Quality** (note, outside this change): No test
  fills the queue.
- 🔵 **Test Coverage** (suggestion): Add a property test.
- None beyond these.

### Additional Findings

Below the limit of ten inline comments:

- 🟡 `core/store.rs:12` — The path is worked out
  twice (Correctness + Code Quality)
- 🔵 `core/load.rs:3-5`: The loader retries (for ever) (test-coverage)
- 🔵 `src/core/load.rs` - The module has no order (Standards, suggestion)
- 🔵 Smaller: `store.rs:9` and `load.rs:8` repeat a word (documentation)

---
*Review generated by /review-pr*

## Inline Comments

## Per-Lens Results

### Correctness

**Summary**: Sound.
"""


def summarised_findings(script):
    findings = script("parse_review").parse(
        SUMMARISED_REVIEW, CHANGED, prefix="R1"
    )
    return {finding["summary"]: finding for finding in findings}


def test_every_entry_of_the_summary_lists_is_a_finding(script):
    findings = summarised_findings(script)

    assert {said: f["severity"] for said, f in findings.items()} == {
        "A crash between the write and the sync is not covered.": "minor",
        "(note, outside this change): No test fills the queue.": "major",
        "Add a property test.": "suggestion",
        "The path is worked out twice": "major",
        "The loader retries (for ever)": "minor",
        "The module has no order": "suggestion",
        "Smaller: `store.rs:9` and `load.rs:8` repeat a word": "minor",
    }


def test_an_additional_finding_keeps_its_place_and_lenses(script):
    findings = summarised_findings(script)

    path = findings["The path is worked out twice"]
    assert (path["file"], path["start"], path["end"]) == (
        "src/core/store.rs",
        12,
        12,
    )
    assert path["lenses"] == ["correctness", "code-quality"]
    module = findings["The module has no order"]
    assert (module["file"], module["start"]) == ("src/core/load.rs", None)
    assert module["lenses"] == ["standards"]


def test_a_general_finding_of_the_summary_keeps_its_lenses(script):
    findings = summarised_findings(script)

    crash = findings["A crash between the write and the sync is not covered."]
    assert (crash["kind"], crash["file"]) == ("general", None)
    assert crash["lenses"] == ["safety"]
    queue = findings["(note, outside this change): No test fills the queue."]
    assert queue["lenses"] == ["test-coverage", "code-quality"]


@pytest.mark.parametrize(
    ("written", "read"),
    [
        (
            "`src/core/store.rs:10` — Drops writes\n"
            "**Severity**: major | **Lens**: Correctness, Safety\n\nBody.",
            ("major", None, ["correctness", "safety"], "Drops writes", "Body."),
        ),
        (
            "`src/core/store.rs:10` - Drops writes\n\n"
            "**Severity**: minor | **Confidence**: medium-high"
            " | **Lens**: Safety\n\nBody.",
            ("minor", "medium-high", ["safety"], "Drops writes", "Body."),
        ),
        (
            "`src/core/store.rs:10`: Drops writes\n"
            "**Severity**: minor | **Confidence**: high"
            " | **Lens**: Test Coverage\n\nBody.",
            ("minor", "high", ["test-coverage"], "Drops writes", "Body."),
        ),
        (
            "`src/core/store.rs:10`\n\n"
            "🟡 **Correctness / Safety** — Drops writes\n\nBody.",
            ("major", None, ["correctness", "safety"], "Drops writes", "Body."),
        ),
        (
            "`src/core/store.rs:10`\n\n🔵 **Safety**: Drops writes\n\nBody.",
            ("minor", None, ["safety"], "Drops writes", "Body."),
        ),
        (
            "`src/core/store.rs:10` — 🟡 **Safety** — Drops writes\n\nBody.",
            ("major", None, ["safety"], "Drops writes", "Body."),
        ),
        (
            "`src/core/store.rs:10`\n\n🔵 **Safety** — suggestion\n\n"
            "It drops writes. The rest follows.",
            (
                "suggestion",
                None,
                ["safety"],
                "It drops writes.",
                "It drops writes. The rest follows.",
            ),
        ),
    ],
)
def test_an_inline_comment_is_read_however_its_severity_is_written(
    script, written, read
):
    review = f"## Inline Comments\n\n### {written}\n\n---\n"

    [finding] = script("parse_review").parse(review, CHANGED, prefix="R1")

    fields = ("severity", "confidence", "lenses", "title", "body")
    assert tuple(finding[field] for field in fields) == read
    assert (finding["file"], finding["start"]) == ("src/core/store.rs", 10)


@pytest.mark.parametrize(
    ("written", "severity", "lenses", "summary"),
    [
        (
            "**It drops writes** (Correctness, Architecture). Block instead.",
            "minor",
            ["correctness", "architecture"],
            "**It drops writes**. Block instead.",
        ),
        (
            "**It drops writes** (code quality; suggestion). Block instead.",
            "suggestion",
            ["code-quality"],
            "**It drops writes**. Block instead.",
        ),
        (
            "It drops writes (Test Coverage, minor). Block (see below).",
            "minor",
            ["test-coverage"],
            "It drops writes. Block (see below).",
        ),
        (
            "It drops writes (safety; see cross-cutting theme)",
            "minor",
            ["safety"],
            "It drops writes (safety; see cross-cutting theme)",
        ),
        (
            "It drops writes (not tried) (Correctness)",
            "minor",
            ["correctness"],
            "It drops writes (not tried)",
        ),
        (
            "It drops writes (not tried)",
            "minor",
            [],
            "It drops writes (not tried)",
        ),
    ],
)
def test_an_entry_names_its_lenses_and_severity_in_any_bracket(
    script, written, severity, lenses, summary
):
    review = f"### Additional Findings\n\n- 🔵 `core/store.rs:12` — {written}\n"

    [finding] = script("parse_review").parse(review, CHANGED, prefix="R1")

    assert (finding["severity"], finding["lenses"], finding["summary"]) == (
        severity,
        lenses,
        summary,
    )


def test_a_severity_with_a_remark_leads_a_general_finding(script):
    review = (
        "### General Findings\n\n"
        "- 🔵 **Safety** (suggestion, no action needed): No test fills it.\n"
    )

    [finding] = script("parse_review").parse(review, CHANGED, prefix="R1")

    assert finding["severity"] == "suggestion"
    assert finding["summary"] == (
        "(suggestion, no action needed): No test fills it."
    )


def test_a_place_led_by_a_word_names_its_file(script):
    review = "### Additional Findings\n\n- 🔵 `tests: load.rs:3` — Slow\n"

    [finding] = script("parse_review").parse(review, CHANGED, prefix="R1")

    assert (finding["file"], finding["start"]) == ("src/core/load.rs", 3)


INLINE_ON_THE_QUEUE = """### `src/core/store.rs:10` — Drops writes
**Severity**: major | **Confidence**: high | **Lens**: safety

Body.

---

"""


def pointing_review(entry, inline=INLINE_ON_THE_QUEUE):
    listed = f"### General Findings\n\n- 🟡 {entry}\n\n"
    return f"{listed}## Inline Comments\n\n{inline}"


def test_an_entry_that_points_at_the_inline_comment_merges_into_it(script):
    review = pointing_review(
        "**Safety**: A full queue loses writes. See the inline comment."
    )

    [finding] = script("parse_review").parse(review, CHANGED, prefix="R1")

    assert (finding["kind"], finding["title"]) == ("inline", "Drops writes")
    assert finding["summary"] == "A full queue loses writes."


@pytest.mark.parametrize(
    ("entry", "inline"),
    [
        (
            "**Usability**: A full queue is silent. See the inline comment.",
            INLINE_ON_THE_QUEUE,
        ),
        (
            "**Safety**: See the inline comment on `store.rs`, and log it.",
            INLINE_ON_THE_QUEUE,
        ),
        (
            "**Safety**: A full queue is silent. See the inline comment.",
            INLINE_ON_THE_QUEUE + INLINE_ON_THE_QUEUE.replace("10", "90"),
        ),
    ],
)
def test_an_entry_that_points_at_no_one_inline_comment_stays_whole(
    script, entry, inline
):
    findings = script("parse_review").parse(
        pointing_review(entry, inline), CHANGED, prefix="R1"
    )

    [general] = [f for f in findings if f["kind"] == "general"]
    assert entry.endswith(general["summary"])


LENS_CATALOGUE = Path(__file__).resolve().parents[4] / "skills/review/lenses"


def test_every_lens_of_the_catalogue_is_known(script):
    catalogue = {
        path.name.removesuffix("-lens")
        for path in LENS_CATALOGUE.glob("*-lens")
    }

    assert catalogue
    assert catalogue <= script("parse_review").LENSES


SAVED_REVIEWS = Path(__file__).resolve().parents[4] / "meta/reviews/prs"
SAVED_INLINE = re.compile(r"^### `[^`]+`", re.MULTILINE)
SAVED_ENTRY = re.compile(r"^- [🔴🟡🔵] ", re.MULTILINE)


def between(text, heading, end):
    _, _, tail = text.partition(f"\n{heading}\n")
    return re.split(end, tail, maxsplit=1, flags=re.MULTILINE)[0]


def test_every_finding_the_saved_reviews_posted_is_read(script):
    parser = script("parse_review")
    unread = {}
    for path in sorted(SAVED_REVIEWS.glob("*-review-*.md")):
        text = path.read_text()
        inline = between(text, "## Inline Comments", r"^## ")
        listed = [
            between(text, f"### {name} Findings", r"^(?:#|---)")
            for name in ("General", "Additional")
        ]
        expected = (
            len(SAVED_INLINE.findall(inline)),
            sum(len(SAVED_ENTRY.findall(entries)) for entries in listed),
        )
        read = (
            len(parser.inline_comments(text, [])),
            len(parser.summary_findings(text, [])),
        )
        if read != expected:
            unread[path.name] = (read, expected)
    assert unread == {}


BRACKET = re.compile(r"\(([^()]*)\)")


def test_no_saved_entry_that_names_a_lens_in_brackets_is_left_without(script):
    parser = script("parse_review")
    without = [
        (path.name, finding["summary"])
        for path in sorted(SAVED_REVIEWS.glob("*-review-*.md"))
        for finding in parser.summary_findings(path.read_text(), [])
        if not finding["lenses"]
        and any(
            re.split(r"[,;]", bracket)[0].lower().replace(" ", "-")
            in parser.LENSES
            for bracket in BRACKET.findall(finding["summary"])
        )
    ]
    assert without == []
