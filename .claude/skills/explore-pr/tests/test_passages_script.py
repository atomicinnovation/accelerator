import json
import shutil
from pathlib import Path

PLAN_DECK = Path(__file__).resolve().parent / "fixtures/plan-deck"
PLAN = "meta/plans/2026-11-21-pp-1-plan.md"
REVIEW = "meta/reviews/plans/2026-11-21-pp-1-plan-review-1.md"
PLAN_LINES = [
    "---",
    'type: "plan"',
    'id: "2026-11-21-pp-1-plan"',
    "---",
    "# Plan",
    "Do the thing.",
]
REVIEW_LINES = [
    "---",
    'type: "plan-review"',
    'target: "plan:2026-11-21-pp-1-plan"',
    'status: "complete"',
    'verdict: "APPROVE"',
    "---",
    "Fine.",
]


def added(*lines):
    return {
        "status": "added",
        "add": len(lines),
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+{line}" for line in lines]}],
    }


def modified(*rows):
    return {
        "status": "modified",
        "add": sum(row[0] == "+" for row in rows),
        "del": sum(row[0] == "-" for row in rows),
        "hunks": [{"o": 1, "n": 1, "l": list(rows)}],
    }


def unchanged(count, start=1):
    return [f" same {n}" for n in range(start, start + count)]


def workspace(
    root,
    diff,
    chapters=None,
    manifest=None,
    commits=None,
    decision_log=None,
    passages=None,
):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "data/diff.json").write_text(json.dumps(diff))
    (root / "explore.json").write_text(json.dumps(manifest or {}))
    summaries = [
        {"path": path, "chapter": (chapters or {}).get(path), "summary": "s"}
        for path in diff
    ]
    (root / "content/files-a.json").write_text(json.dumps(summaries))
    if commits is not None:
        (root / "data/commits.json").write_text(json.dumps(commits))
    if decision_log is not None:
        (root / "data/decision-log.json").write_text(json.dumps(decision_log))
    for chapter_id, written in (passages or {}).items():
        (root / f"content/chapter-{chapter_id}.json").write_text(
            json.dumps({"id": chapter_id, "passages": written})
        )
    return root


def candidates(script, root, *options):
    assert script("passages").main([str(root), *options]) == 0
    return json.loads((root / "data/passage-candidates.json").read_text())


def read_candidates(proposed):
    return [each for listed in proposed["chapters"].values() for each in listed]


def spans_of(proposed):
    return [
        (each["file"], each["side"], each["start"], each["end"])
        for each in read_candidates(proposed)
    ]


def regions_of(proposed, kind):
    return [
        region
        for region in proposed["regions"]
        if region["claim"]["kind"] == kind
    ]


def test_changes_within_eight_unchanged_lines_are_one_candidate(
    tmp_path, script
):
    rows = [
        "+first",
        *unchanged(8),
        "+second",
        *unchanged(9, start=9),
        "+third",
    ]
    root = workspace(tmp_path, {"src/a.rs": modified(*rows)})

    assert spans_of(candidates(script, root)) == [
        ("src/a.rs", "new", 1, 10),
        ("src/a.rs", "new", 20, 20),
    ]


def test_a_wider_gap_merges_further_changes(tmp_path, script):
    rows = ["+first", *unchanged(9), "+second"]
    root = workspace(tmp_path, {"src/a.rs": modified(*rows)})

    assert spans_of(candidates(script, root, "--gap", "9")) == [
        ("src/a.rs", "new", 1, 11)
    ]


def test_a_candidates_anchor_is_a_line_of_its_span_no_other_line_has(
    tmp_path, script
):
    rows = [" }", "+}", "+fn store(record: Record) {", "+}", " fn other() {"]
    root = workspace(tmp_path, {"src/a.rs": modified(*rows)})

    (candidate,) = read_candidates(candidates(script, root))

    assert candidate["anchor"] == "fn store(record: Record) {"
    assert candidate["anchorLine"] == 3
    assert candidate["lines"] == 3


def test_a_candidate_anchored_on_its_first_line_names_no_anchor_line(
    tmp_path, script
):
    root = workspace(tmp_path, {"src/a.rs": added("fn store() {", "}")})

    (candidate,) = read_candidates(candidates(script, root))

    assert candidate["anchor"] == "fn store() {"
    assert "anchorLine" not in candidate


def test_a_long_line_is_anchored_on_the_start_of_it_alone(tmp_path, script):
    record = '{"items": {"PP-100": "' + "0" * 200 + '"}}'
    root = workspace(tmp_path, {"state.json": added(record)})

    (candidate,) = read_candidates(candidates(script, root))

    assert candidate["anchor"] == record[:60]


def test_a_long_line_whose_start_is_shared_is_anchored_whole(tmp_path, script):
    shared = "x" * 70
    root = workspace(tmp_path, {"a.txt": added(shared + "one", shared + "two")})

    first, _ = read_candidates(candidates(script, root, "--gap", "-1"))

    assert first["anchor"] == shared + "one"


def test_a_candidate_with_no_line_of_its_own_widens_to_the_nearest(
    tmp_path, script
):
    rows = [
        "+x += 1;",
        " fn unique() {",
        "+    x += 1;",
        "+    x += 1;",
        " }",
    ]
    root = workspace(tmp_path, {"src/a.rs": modified(*rows)})

    (candidate,) = read_candidates(candidates(script, root))

    assert (candidate["start"], candidate["end"]) == (1, 4)
    assert (candidate["anchor"], candidate["anchorLine"]) == (
        "fn unique() {",
        2,
    )


def test_a_candidate_widens_no_further_than_its_neighbours(tmp_path, script):
    rows = [" fn unique() {", "+x;", *[" y;"] * 9, "+x;"]
    root = workspace(tmp_path, {"src/a.rs": modified(*rows)})

    first, second = read_candidates(candidates(script, root))

    assert (first["start"], first["end"], first["anchor"]) == (
        1,
        2,
        "fn unique() {",
    )
    assert (second["start"], second["end"]) == (12, 12)
    assert "anchor" not in second


def test_a_candidates_chapter_comes_from_the_files_summary(tmp_path, script):
    diff = {"src/a.rs": added("fn a() {}"), "README.md": added("Read me")}
    root = workspace(tmp_path, diff, chapters={"src/a.rs": "store"})

    proposed = candidates(script, root)

    assert [each["file"] for each in proposed["chapters"]["store"]] == [
        "src/a.rs"
    ]
    assert [each["file"] for each in proposed["chapters"][""]] == ["README.md"]


def test_a_candidate_in_the_tests_layer_is_marked_as_a_test_candidate(
    tmp_path, script
):
    diff = {"src/a.rs": added("fn a() {}"), "tests/a.rs": added("fn t() {}")}
    root = workspace(tmp_path, diff)

    tested = {
        each["file"]: each["test"]
        for each in read_candidates(candidates(script, root))
    }

    assert tested == {"src/a.rs": False, "tests/a.rs": True}


def test_a_test_candidate_whose_tests_form_a_family_is_marked_as_one(
    tmp_path, script
):
    greetings = [
        "#[test]",
        "fn greets_ada() {",
        '    assert!(greet("Ada"));',
        "}",
        "#[test]",
        "fn greets_bob() {",
        '    assert!(greet("Bob"));',
        "}",
    ]
    diff = {
        "src/a.rs": added("fn a() {}"),
        "tests/a.rs": added(*greetings),
        "tests/b.rs": added(*greetings[:4]),
    }
    root = workspace(tmp_path, diff)

    marked = {
        each["file"]: each.get("family")
        for each in read_candidates(candidates(script, root))
    }

    assert marked == {
        "src/a.rs": None,
        "tests/a.rs": "detected",
        "tests/b.rs": None,
    }


def test_an_isolated_removal_is_an_old_side_candidate(tmp_path, script):
    rows = ["+kept", *unchanged(9), "-gone one", "-gone two", " after"]
    root = workspace(tmp_path, {"src/a.rs": modified(*rows)})

    (_, removal) = read_candidates(candidates(script, root))

    assert (removal["side"], removal["start"], removal["end"]) == (
        "old",
        10,
        11,
    )
    assert removal["anchor"] == "gone one"


def test_a_deleted_file_is_read_on_its_base_side(tmp_path, script):
    deleted = {
        "status": "removed",
        "add": 0,
        "del": 2,
        "hunks": [{"o": 1, "n": 0, "l": ["-fn gone() {", "-}"]}],
    }
    root = workspace(tmp_path, {"src/old.rs": deleted})

    assert spans_of(candidates(script, root)) == [("src/old.rs", "old", 1, 2)]


REVIEWED = {
    "commits": [
        {
            "sha": "a1",
            "files": [
                {
                    "path": path,
                    "headPath": path,
                    "fate": [f"new:{n}" for n in range(1, 9)],
                }
                for path in (PLAN, REVIEW)
            ],
        }
    ]
}


def test_a_changed_record_with_an_approving_review_in_the_pr_is_a_region(
    tmp_path, script
):
    diff = {PLAN: added(*PLAN_LINES), REVIEW: added(*REVIEW_LINES)}
    root = workspace(tmp_path, diff, commits=REVIEWED)

    proposed = candidates(script, root)

    (region,) = regions_of(proposed, "reviewed-record")
    assert region["claim"]["review"] == REVIEW
    assert region["spans"] == [{"file": PLAN}]
    assert (region["covers"], region["toRead"]) == (6, 0)
    assert region["problems"] == []
    assert [each["file"] for each in read_candidates(proposed)] == [REVIEW]


def test_a_reviewed_record_without_commits_names_what_to_export(
    tmp_path, script
):
    diff = {PLAN: added(*PLAN_LINES), REVIEW: added(*REVIEW_LINES)}
    root = workspace(tmp_path, diff)

    (region,) = regions_of(candidates(script, root), "reviewed-record")

    assert (region["covers"], region["toRead"]) == (0, 6)
    assert any("export_commits.py" in each for each in region["problems"])


def test_a_review_that_does_not_approve_proposes_no_region(tmp_path, script):
    changes = [line.replace("APPROVE", "REVISE") for line in REVIEW_LINES]
    diff = {PLAN: added(*PLAN_LINES), REVIEW: added(*changes)}
    root = workspace(tmp_path, diff, commits=REVIEWED)

    assert candidates(script, root)["regions"] == []


def test_a_non_source_file_under_tests_named_by_a_changed_test_is_a_fixture(
    tmp_path, script
):
    test = ["#[test]", "fn reads_a_record() {", '    load("record.json");', "}"]
    diff = {
        "tests/store.rs": added(*test),
        "tests/fixtures/record.json": added("{}"),
        "tests/fixtures/unused.json": added("{}"),
    }
    root = workspace(tmp_path, diff)

    (region,) = regions_of(candidates(script, root), "fixture")

    assert region["claim"]["loadedBy"] == ["tests/store.rs::reads_a_record"]
    assert region["spans"] == [{"file": "tests/fixtures/record.json"}]
    assert region["covers"] == 1


def test_a_file_matching_an_explore_json_generated_rule_is_generated(
    tmp_path, script
):
    rule = {
        "match": r"^api/.*\.txt$",
        "generator": "cargo public-api",
        "checkedBy": {"ci": "public-api"},
    }
    diff = {"api/public.txt": added("pub fn a()"), "src/a.rs": added("a")}
    root = workspace(tmp_path, diff, manifest={"generated": [rule]})

    (region,) = regions_of(candidates(script, root), "generated")

    assert region["claim"] == {
        "kind": "generated",
        "generator": "cargo public-api",
        "checkedBy": {"ci": "public-api"},
    }
    assert region["spans"] == [{"file": "api/public.txt"}]
    assert region["problems"] == [
        "CI check public-api is not in ci.json; read its lines"
    ]


def test_a_moves_hint_in_the_diff_is_a_moved_candidate(tmp_path, script):
    block = ["fn tick() {", "    advance();", "}"]
    source = modified(*(f"-{line}" for line in block), " fn rest() {}")
    destination = added("use time;", *block)
    destination["moves"] = [
        {
            "start": 2,
            "end": 4,
            "from": {"path": "src/a.rs", "start": 1, "end": 3},
        }
    ]
    root = workspace(tmp_path, {"src/a.rs": source, "src/b.rs": destination})

    proposed = candidates(script, root)

    (region,) = regions_of(proposed, "moved")
    assert region["claim"] == {"kind": "moved", "from": "src/a.rs:1-3"}
    assert region["spans"] == [
        {"file": "src/b.rs", "start": 2, "end": 4, "anchor": "fn tick() {"}
    ]
    assert region["covers"] == 6
    assert spans_of(proposed) == [("src/b.rs", "new", 1, 1)]


def test_a_decision_log_in_data_makes_a_decision_log_candidate(
    tmp_path, script
):
    plan = [*PLAN_LINES, "## Decision Log", "### D1: Use a port", "Because."]
    log = {
        "plan": PLAN,
        "entries": [{"id": "D1", "span": {"start": 8, "end": 9}}],
    }
    root = workspace(tmp_path, {PLAN: added(*plan)}, decision_log=log)

    proposed = candidates(script, root)

    (region,) = regions_of(proposed, "decision-log")
    assert region["spans"] == [{"file": PLAN}]
    assert (region["covers"], region["toRead"]) == (0, 3)
    assert spans_of(proposed) == [(PLAN, "new", 1, 6)]


def as_passages(proposed):
    written = {}
    for chapter_id, listed in proposed["chapters"].items():
        written[chapter_id or "rest"] = [
            {
                "id": f"{chapter_id or 'rest'}-p{place}",
                "weight": "supporting",
                "note": "Stub.",
                **{k: v for k, v in each.items() if k not in ("lines", "test")},
            }
            for place, each in enumerate(listed, 1)
        ]
    written["records"] = [
        {
            "id": f"records-b{place}",
            "weight": "bulk",
            "title": "Stub",
            "claim": region["claim"],
            "spans": region["spans"],
        }
        for place, region in enumerate(proposed["regions"], 1)
    ]
    return written


def placement_warnings(script, root):
    _, warnings = script("build").assemble(root)
    return [w for w in warnings if w.startswith("placement")]


def test_the_candidates_of_a_workspace_build_with_no_placement_warning(
    tmp_path, script
):
    root = tmp_path / "deck"
    shutil.copytree(PLAN_DECK, root)
    proposed = candidates(script, root)
    for chapter in (root / "content").glob("chapter-*.json"):
        chapter.unlink()
    for chapter_id, written in as_passages(proposed).items():
        (root / f"content/chapter-{chapter_id}.json").write_text(
            json.dumps({"id": chapter_id, "passages": written})
        )

    assert {r["claim"]["kind"] for r in proposed["regions"]} >= {
        "reviewed-record",
        "fixture",
        "decision-log",
    }
    assert placement_warnings(script, root) == []


def test_with_unplaced_only_lines_no_passage_owns_are_proposed(
    tmp_path, script
):
    rows = ["+placed", *unchanged(9), "+added since", " after"]
    placed = {
        "id": "a-p1",
        "file": "src/a.rs",
        "start": 1,
        "end": 1,
        "anchor": "placed",
        "weight": "routine",
    }
    root = workspace(
        tmp_path,
        {"src/a.rs": modified(*rows)},
        chapters={"src/a.rs": "a"},
        passages={"a": [placed]},
    )

    proposed = candidates(script, root, "--unplaced")

    assert spans_of(proposed) == [("src/a.rs", "new", 11, 11)]
    assert proposed["regions"] == []
