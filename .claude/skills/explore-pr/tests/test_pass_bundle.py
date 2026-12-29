import json
import re

import pytest

PRELUDE = [f"use crate::part_{n};" for n in range(1, 20)]
SHORT_BLOCK = [
    "fn short() {",
    "    let a = 1;",
    "    let b = 2;",
    "    let c = a + b;",
    "    report(c);",
    "}",
]
LONG_BODY = [f"    let value_{n} = {n};" for n in range(1, 301)]
LONG_BLOCK = ["fn long() {", *LONG_BODY, "}"]
TRAILER = [f"const LIMIT_{n}: u32 = {n};" for n in range(1, 200)]
MOVED = [f"    fetch_with_retry(host_{n}, budget);" for n in range(1, 11)]


def engine_lines(*, changed):
    short = list(SHORT_BLOCK)
    long = list(LONG_BLOCK)
    if changed:
        short[3] = "    let c = a * b;"
        long[150] = "    let value_150 = slowest(150);"
    return [*PRELUDE, *short, *long, *TRAILER, *(MOVED if changed else [])]


OLD_FILE_BASE = [
    "fn kept() {}",
    "fn also_kept() {}",
    "fn gone() {",
    "    begin();",
    *MOVED,
    "}",
    "fn last() {}",
]
OLD_FILE_HEAD = ["fn kept() {}", "fn also_kept() {}", "fn last() {}"]
LOCK_BASE = [f'name = "crate-{n}"' for n in range(1, 101)]
LOCK_HEAD = [
    'version = "2.0.0"' if n in (10, 80) else line
    for n, line in enumerate(LOCK_BASE, 1)
]
TEST_FILE = [
    "#[test]",
    "fn slowest_value_is_kept() {",
    "    assert_eq!(slowest(150), 150);",
    "}",
]
PLAN = ["# The plan", "", "Reach the disk through a port.", "Then retry."]


def entry(script, base, head, *, full=True, status="modified"):
    extract = script("extract_diff")
    context = extract.WHOLE_FILE if full else extract.BULK_CONTEXT
    hunks = extract.hunks_of(base, head, context)
    rows = [line for hunk in hunks for line in hunk["l"]]
    return {
        "status": status,
        "binary": False,
        "full": full,
        "add": sum(1 for row in rows if row.startswith("+")),
        "del": sum(1 for row in rows if row.startswith("-")),
        "hunks": hunks,
    }


def moved_in_at():
    start = len(engine_lines(changed=True)) - len(MOVED) + 1
    return start, start + len(MOVED) - 1


def moved():
    start, end = moved_in_at()
    return {
        "claim": {"kind": "moved", "from": "src/old.rs:5-14"},
        "spans": [{"file": "src/engine.rs", "start": start, "end": end}],
        "covers": 20,
        "toRead": 0,
        "problems": [],
    }


def diff_of(script):
    engine = entry(
        script, engine_lines(changed=False), engine_lines(changed=True)
    )
    start, end = moved_in_at()
    engine["moves"] = [
        {
            "start": start,
            "end": end,
            "from": {"path": "src/old.rs", "start": 5, "end": 14},
            "runs": [[start, 5, 10]],
        }
    ]
    return {
        "src/engine.rs": engine,
        "src/old.rs": entry(script, OLD_FILE_BASE, OLD_FILE_HEAD),
        "Cargo.lock": entry(script, LOCK_BASE, LOCK_HEAD, full=False),
        "tests/engine_test.rs": entry(script, [], TEST_FILE, status="added"),
        "tests/fixtures/crates.json": entry(
            script, [], FIXTURE, status="added"
        ),
        "meta/plans/p.md": entry(script, [], PLAN, status="added"),
        "src/other.rs": entry(
            script, ["fn other() {}"], ["fn other() { work(); }"]
        ),
    }


CANDIDATES = {
    "chapters": {
        "engine": [
            {
                "file": "src/engine.rs",
                "side": "new",
                "start": 176,
                "end": 176,
                "anchor": "    let value_150 = slowest(150);",
                "lines": 2,
                "test": False,
            },
            {
                "file": "tests/engine_test.rs",
                "side": "new",
                "start": 1,
                "end": 4,
                "anchor": "fn slowest_value_is_kept() {",
                "lines": 4,
                "test": True,
            },
        ],
        "other": [
            {
                "file": "src/other.rs",
                "side": "new",
                "start": 1,
                "end": 1,
                "anchor": "fn other() { work(); }",
                "lines": 1,
                "test": False,
            }
        ],
    },
    "regions": [
        {
            "claim": {
                "kind": "reviewed-record",
                "review": "meta/reviews/p-review-1.md",
            },
            "spans": [{"file": "meta/plans/p.md"}],
            "covers": 3,
            "toRead": 1,
            "problems": [],
        }
    ],
}
FIXTURE = [f'{{"crate": "crate-{n}"}}' for n in range(1, 30)]
FIXTURE_REGION = {
    "claim": {
        "kind": "fixture",
        "loadedBy": ["tests/engine_test.rs::slowest_value_is_kept"],
    },
    "spans": [{"file": "tests/fixtures/crates.json"}],
    "covers": len(FIXTURE),
    "toRead": 0,
    "problems": [],
}
FILES = [
    {"path": "src/engine.rs", "chapter": "engine"},
    {"path": "src/old.rs", "chapter": "engine"},
    {"path": "Cargo.lock", "chapter": "engine"},
    {"path": "tests/engine_test.rs", "chapter": "engine"},
    {"path": "tests/fixtures/crates.json", "chapter": "engine"},
    {"path": "meta/plans/p.md", "chapter": "engine"},
    {"path": "src/other.rs", "chapter": "other"},
]
FINDINGS = [
    {
        "id": "R1-01",
        "file": "src/engine.rs",
        "start": 176,
        "end": 176,
        "title": "The slowest value is never bounded",
        "lenses": ["correctness"],
        "body": "Nothing caps what `slowest` may return.",
    },
    {
        "id": "R1-02",
        "file": "src/other.rs",
        "start": 1,
        "end": 1,
        "title": "Unbounded slowest value",
        "lenses": ["performance"],
        "body": "The same unbounded value, seen from its caller.",
        "duplicateOf": "R1-01",
    },
    {
        "id": "R1-03",
        "file": "src/other.rs",
        "start": 1,
        "end": 1,
        "title": "Other does work at load",
        "lenses": ["architecture"],
        "body": "Loading other now does work it did not do before.",
    },
]
COMMITS = {
    "commits": [
        {
            "sha": "a1b2c3d4e5f6a7b8c9d0",
            "subject": "Bound the slowest value",
            "files": [{"path": "src/engine.rs", "headPath": "src/engine.rs"}],
        },
        {
            "sha": "0f9e8d7c6b5a49382716",
            "subject": "Make other do work",
            "files": [{"path": "src/other.rs", "headPath": "src/other.rs"}],
        },
    ]
}
DESIGN = {
    "decisions": [
        {"id": "d-engine-cap", "chapter": "engine", "decision": "Cap it"},
        {"id": "d-design-port", "decision": "One port for the disk"},
        {"id": "d-other-load", "chapter": "other", "decision": "Load eagerly"},
    ]
}
DECISION_LOG = {
    "plan": "meta/plans/p.md",
    "entries": [
        {
            "id": "D1",
            "decision": "Retry the slowest host",
            "status": "active",
            "why": "Hosts recover.",
            "cost": "A slower run.",
            "enforcedAt": [{"file": "src/engine.rs", "anchor": "slowest("}],
            "span": {"start": 3, "end": 4},
        },
        {
            "id": "D2",
            "decision": "Load other eagerly",
            "status": "active",
            "why": "Simpler.",
            "cost": None,
            "enforcedAt": [{"file": "src/other.rs", "anchor": "work()"}],
            "span": {"start": 4, "end": 4},
        },
    ],
}


def workspace(tmp_path, script, *, candidates=True):
    root = tmp_path / "ws"
    (root / "data").mkdir(parents=True)
    (root / "content").mkdir()
    write = lambda path, value: (root / path).write_text(json.dumps(value))  # noqa: E731
    write("data/diff.json", diff_of(script))
    if candidates:
        write(
            "data/passage-candidates.json",
            CANDIDATES
            | {"regions": [*CANDIDATES["regions"], FIXTURE_REGION, moved()]},
        )
    write("content/files.json", FILES)
    write("content/findings.json", FINDINGS)
    write("content/design.json", DESIGN)
    write("data/commits.json", COMMITS)
    write("data/decision-log.json", DECISION_LOG)
    write("explore.json", {"pr": {"number": 1}, "chapters": ["engine"]})
    (root / "data/pr-description.md").write_text(
        "## Summary\n\nBounds the slowest value.\n"
    )
    return root


def bundled(tmp_path, script, *arguments, candidates=True, **limits):
    module = script("pass_bundle")
    for name, value in limits.items():
        setattr(module, name, value)
    root = workspace(tmp_path, script, candidates=candidates)
    module.main([str(root), "--pass", "a", *arguments])
    manifest = json.loads((root / "briefs/bundle-a.json").read_text())
    parts = [(root / "briefs" / name).read_text() for name in manifest["parts"]]
    return manifest, parts


@pytest.fixture
def engine_bundle(tmp_path, script):
    _, parts = bundled(tmp_path, script, "--chapters", "engine")
    return "".join(parts)


def listed(text, path):
    start = text.index(f"## `{path}`")
    following = text.find("\n## ", start + 1)
    return text[start : following if following >= 0 else len(text)]


def test_a_bundle_holds_every_changed_line_of_the_passs_files(
    script, engine_bundle
):
    diff = diff_of(script)
    for path in ("src/engine.rs", "tests/engine_test.rs", "src/old.rs"):
        rows = [
            row[1:]
            for hunk in diff[path]["hunks"]
            for row in hunk["l"]
            if row[0] in "+-" and row[1:] not in MOVED
        ]
        listing = listed(engine_bundle, path)
        assert rows
        assert all(row in listing for row in rows), path


def test_a_change_keeps_its_enclosing_block_whole_when_it_is_short(
    engine_bundle,
):
    listing = listed(engine_bundle, "src/engine.rs")

    for line in [*SHORT_BLOCK[:3], *SHORT_BLOCK[4:]]:
        assert line in listing
    assert "    let c = a * b;" in listing


def test_a_change_in_a_long_block_keeps_thirty_lines_either_side_under_its_enclosing_line(  # noqa: E501
    engine_bundle,
):
    listing = listed(engine_bundle, "src/engine.rs")

    assert "    let value_120 = 120;" in listing
    assert "    let value_180 = 180;" in listing
    assert "    let value_119 = 119;" not in listing
    assert "    let value_181 = 181;" not in listing
    assert re.search(r"in `fn long\(\) \{` \(head 26\)", listing)


def test_unchanged_code_beyond_that_folds_to_a_line_saying_how_much_and_where(
    engine_bundle,
):
    listing = listed(engine_bundle, "src/engine.rs")

    assert "⋯ 19 unchanged lines (head 1-19)" in listing
    assert "    let value_10 = 10;" not in listing


def test_removed_lines_that_moved_away_fold_to_where_they_went(engine_bundle):
    listing = listed(engine_bundle, "src/old.rs")
    start, end = moved_in_at()

    assert f"⋯ 10 removed lines moved to src/engine.rs:{start}-{end}" in listing
    assert MOVED[0] not in listing
    assert "    begin();" in listing


def test_a_bulk_file_shows_only_its_hunks(engine_bundle):
    listing = listed(engine_bundle, "Cargo.lock")

    assert 'version = "2.0.0"' in listing
    assert 'name = "crate-5"' in listing
    assert 'name = "crate-45"' not in listing
    assert "⋯ 59 unchanged lines (head 16-74)" in listing


def test_a_record_a_region_candidate_covers_shows_its_claim_not_its_lines(
    engine_bundle,
):
    listing = listed(engine_bundle, "meta/plans/p.md")

    assert "reviewed-record" in listing
    assert "meta/reviews/p-review-1.md" in listing
    assert "Reach the disk through a port." not in listing


def test_a_file_a_holding_region_covers_whole_shows_its_claim_not_its_lines(
    engine_bundle,
):
    listing = listed(engine_bundle, "tests/fixtures/crates.json")

    assert "fixture" in listing
    assert "tests/engine_test.rs::slowest_value_is_kept" in listing
    assert '{"crate": "crate-7"}' not in listing


def test_a_moved_regions_destination_still_shows_its_lines(engine_bundle):
    start, _ = moved_in_at()

    assert f"{start:>5}+     fetch_with_retry(host_1, budget);" in listed(
        engine_bundle, "src/engine.rs"
    )


def test_the_passs_candidates_are_listed_under_each_file(engine_bundle):
    listing = listed(engine_bundle, "src/engine.rs")
    tests = listed(engine_bundle, "tests/engine_test.rs")

    assert (
        "`new:176-176` at `    let value_150 = slowest(150);`, 2 lines"
        in listing
    )
    assert "`new:1-4` at `fn slowest_value_is_kept() {`, 4 lines, test" in (
        tests
    )
    start, end = moved_in_at()
    assert f"moved in: `new:{start}-{end}` from `src/old.rs:5-14`" in listing


def test_the_registers_decisions_for_the_passs_chapters_and_the_cross_cutting_ones_are_listed(  # noqa: E501
    engine_bundle,
):
    assert "d-engine-cap" in engine_bundle
    assert "d-design-port" in engine_bundle
    assert "d-other-load" not in engine_bundle


def test_decision_log_entries_enforced_in_the_passs_files_are_listed_and_others_are_not(  # noqa: E501
    engine_bundle,
):
    assert "D1" in engine_bundle
    assert "Retry the slowest host" in engine_bundle
    assert "Load other eagerly" not in engine_bundle


def test_prior_findings_in_the_passs_files_are_in_full_as_clusters_the_rest_one_line_each(  # noqa: E501
    engine_bundle,
):
    assert "Nothing caps what `slowest` may return." in engine_bundle
    assert "The same unbounded value, seen from its caller." in engine_bundle
    assert "performance" in engine_bundle
    assert "R1-03" in engine_bundle
    assert "Other does work at load" in engine_bundle
    assert "Loading other now does work" not in engine_bundle


def test_the_commits_touching_the_passs_files_and_the_description_are_listed(
    engine_bundle,
):
    assert "`a1b2c3d` Bound the slowest value" in engine_bundle
    assert "Make other do work" not in engine_bundle
    assert "Bounds the slowest value." in engine_bundle


def test_the_descriptions_headings_sit_below_the_bundles_own(engine_bundle):
    assert "#### Summary" in engine_bundle
    assert "\n## Summary" not in engine_bundle


def test_a_candidate_of_one_line_says_so(tmp_path, script):
    _, parts = bundled(tmp_path, script, "--chapters", "other")

    assert "`new:1-1` at `fn other() { work(); }`, 1 line\n" in "".join(parts)


def test_parts_stay_under_the_line_and_byte_limits_and_split_at_file_boundaries(
    tmp_path, script
):
    _, parts = bundled(
        tmp_path,
        script,
        "--chapters",
        "engine",
        PART_LINES=150,
        PART_BYTES=8_000,
    )

    assert len(parts) > 1
    for part in parts:
        assert len(part.splitlines()) <= 150
        assert len(part.encode()) <= 8_000
    for part in parts[1:]:
        body = part.split("\n", 2)[2]
        assert body.startswith("## ")


def test_a_file_longer_than_a_part_is_split_with_a_continued_header(
    tmp_path, script
):
    _, parts = bundled(tmp_path, script, "--chapters", "engine", PART_LINES=60)

    assert any("## `src/engine.rs` (continued)" in part for part in parts)
    assert all(len(part.splitlines()) <= 60 for part in parts)


def test_candidates_no_chapter_holds_yet_are_listed_under_a_file_named(
    tmp_path, script
):
    root = workspace(tmp_path, script)
    unassigned = {
        "chapters": {"": CANDIDATES["chapters"]["other"]},
        "regions": [],
    }
    (root / "data/passage-candidates.json").write_text(json.dumps(unassigned))

    arguments = ["--pass", "a", "--chapters", "engine"]
    script("pass_bundle").main(
        [str(root), *arguments, "--files", "src/other.rs"]
    )

    text = (root / "briefs/bundle-a-1.md").read_text()
    assert "`new:1-1` at `fn other() { work(); }`, 1 line" in text


def test_without_candidates_the_bundle_is_built_from_the_files_named(
    tmp_path, script
):
    manifest, parts = bundled(
        tmp_path,
        script,
        "--chapters",
        "engine",
        "--files",
        "src/other.rs",
        candidates=False,
    )
    text = "".join(parts)

    assert "## `src/other.rs`" in text
    assert "Candidates" not in text
    assert "src/other.rs" in [file["path"] for file in manifest["files"]]


def test_the_tests_part_lists_only_tests_and_records(tmp_path, script):
    _, parts = bundled(
        tmp_path, script, "--chapters", "engine", "--part", "tests"
    )
    text = "".join(parts)

    assert "## `tests/engine_test.rs`" in text
    assert "## `meta/plans/p.md`" in text
    assert "## `src/engine.rs`" not in text
    assert "d-engine-cap" in text


def test_the_production_part_leaves_tests_and_records_to_the_tests_pass(
    tmp_path, script
):
    manifest, parts = bundled(
        tmp_path, script, "--chapters", "engine", "--part", "production"
    )
    text = "".join(parts)

    assert "## `src/engine.rs`" in text
    assert "## `tests/engine_test.rs`" not in text
    assert "## `meta/plans/p.md`" not in text
    assert "tests/engine_test.rs" not in [f["path"] for f in manifest["files"]]


def test_the_manifest_names_the_parts_and_the_passs_changed_lines(
    tmp_path, script
):
    manifest, _ = bundled(tmp_path, script, "--chapters", "engine")
    diff = diff_of(script)
    files = [
        "src/engine.rs",
        "src/old.rs",
        "Cargo.lock",
        "tests/engine_test.rs",
        "tests/fixtures/crates.json",
        "meta/plans/p.md",
    ]

    assert manifest["pass"] == "a"
    assert manifest["chapters"] == ["engine"]
    assert manifest["parts"][0] == "bundle-a-1.md"
    assert [file["path"] for file in manifest["files"]] == files
    assert manifest["changedLines"] == sum(
        diff[path]["add"] + diff[path]["del"] for path in files
    )
    assert all(
        file["changed"] == diff[file["path"]]["add"] + diff[file["path"]]["del"]
        for file in manifest["files"]
    )


def test_a_line_too_long_to_read_is_cut_saying_how_much_is_left_out(script):
    module = script("pass_bundle")
    long = "x" * (module.LINE_CHARS + 4_600)

    shown = module.Row("+", None, 7, long).line()

    assert shown.startswith(f"    7+ {'x' * module.LINE_CHARS}")
    assert shown.endswith(" ⋯ 4,600 more characters")


def test_a_pass_id_that_is_not_a_plain_name_is_refused(tmp_path, script):
    module = script("pass_bundle")
    root = workspace(tmp_path / "ws", script)
    (root / "briefs/bundle-x").mkdir(parents=True)

    with pytest.raises(SystemExit):
        module.main(
            [str(root), "--pass", "x/../../escaped", "--chapters", "engine"]
        )

    assert not (tmp_path / "ws/escaped.json").exists()
    assert not (tmp_path / "ws/escaped-1.md").exists()
