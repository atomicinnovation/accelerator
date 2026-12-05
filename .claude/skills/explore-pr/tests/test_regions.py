import json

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
REVIEW_FRONT = {
    "type": "plan-review",
    "target": "plan:2026-11-21-pp-1-plan",
    "status": "complete",
    "verdict": "APPROVE",
    "last_updated": "2026-11-22T01:23:52+00:00",
}
FIGURE = {
    "id": "f-drawing",
    "kind": "svg",
    "title": "Shape",
    "svg": "<svg viewBox='0 0 1 1'/>",
}
READINESS = {"recommendation": "comment", "summary": "s", "conditions": []}
DESIGN = {"summary": "One port.", "figures": [dict(FIGURE, id="f-design")]}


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


def review_text(**changes):
    front = {**REVIEW_FRONT, **changes}
    return ["---", *(f'{k}: "{v}"' for k, v in front.items()), "---", "Fine."]


def commit(sha, date, *changes):
    return {
        "sha": sha,
        "subject": sha,
        "date": date,
        "files": [
            {"path": path, "headPath": path, "fate": fates, "hunks": []}
            for path, fates in changes
        ],
    }


def keys(side, first, last):
    return [f"{side}:{n}" for n in range(first, last + 1)]


REVIEWED_THEN_CHANGED = {
    "commits": [
        commit(
            "a1",
            "2026-11-22T01:26:03Z",
            (PLAN, keys("new", 1, 4)),
            (REVIEW, keys("new", 1, 8)),
        ),
        commit("b2", "2026-11-22T09:41:24Z", (PLAN, keys("new", 5, 6))),
    ]
}


def bulk(passage_id, claim, *spans, **fields):
    return {
        "id": passage_id,
        "weight": "bulk",
        "title": "The plan, as reviewed",
        "note": "Approved in review 1.",
        "claim": claim,
        "spans": list(spans) or [{"file": PLAN}],
        **fields,
    }


def reviewed(passage_id="r-b1", review=REVIEW, *spans):
    return bulk(
        passage_id, {"kind": "reviewed-record", "review": review}, *spans
    )


def records(*passages, chapter_id="r", **fields):
    return {
        "id": chapter_id,
        "title": "Records",
        "passages": list(passages),
        **fields,
    }


def workspace(
    root,
    diff,
    chapters,
    commits=None,
    ci=None,
    decision_log=None,
    design=None,
):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "data/diff.json").write_text(json.dumps(diff))
    if commits is not None:
        (root / "data/commits.json").write_text(json.dumps(commits))
    if decision_log is not None:
        (root / "data/decision-log.json").write_text(json.dumps(decision_log))
    (root / "explore.json").write_text(json.dumps({"pr": {"number": 1}}))
    summaries = [{"path": path, "summary": "s", "risk": "low"} for path in diff]
    (root / "content/files.json").write_text(json.dumps(summaries))
    (root / "content/overview.json").write_text(
        json.dumps({"figures": [dict(FIGURE, id="f-over")]})
    )
    (root / "content/design.json").write_text(json.dumps(design or DESIGN))
    (root / "content/readiness.json").write_text(json.dumps(READINESS))
    if ci is not None:
        (root / "content/ci.json").write_text(json.dumps(ci))
    for each in chapters:
        (root / f"content/chapter-{each['id']}.json").write_text(
            json.dumps(each)
        )
    return root


def assemble(root, script, diff, chapters, **options):
    return script("build").assemble(workspace(root, diff, chapters, **options))


def the_passage(model, passage_id):
    return next(
        p
        for c in model["chapters"]
        for p in c["passages"]
        if p["id"] == passage_id
    )


def regions(model, passage_id):
    passage = the_passage(model, passage_id)
    return {k: passage[k] for k in ("owns", "covers", "toRead")}


def about(warnings, passage_id):
    return [w for w in warnings if f"passage {passage_id}" in w]


RECORD_DIFF = {PLAN: added(*PLAN_LINES), REVIEW: added(*review_text())}


def test_a_record_approved_by_a_review_in_the_pr_is_covered_up_to_the_review(
    tmp_path, script
):
    history = {
        "commits": [
            commit("a1", "2026-11-20T10:00:00Z", (PLAN, keys("new", 1, 6))),
            commit("b2", "2026-11-22T10:00:00Z", (REVIEW, keys("new", 1, 8))),
        ]
    }

    model, _ = assemble(
        tmp_path,
        script,
        RECORD_DIFF,
        [records(reviewed(), reviewed("r-b2", REVIEW, {"file": REVIEW}))],
        commits=history,
    )

    assert regions(model, "r-b1") == {
        "owns": {PLAN: ["new:1-6"]},
        "covers": {PLAN: ["new:1-6"]},
        "toRead": {PLAN: []},
    }


def test_a_record_committed_with_its_review_is_covered(tmp_path, script):
    together = {
        "commits": [
            commit(
                "a1",
                "2026-11-22T01:26:03Z",
                (PLAN, keys("new", 1, 6)),
                (REVIEW, keys("new", 1, 8)),
            )
        ]
    }

    model, _ = assemble(
        tmp_path, script, RECORD_DIFF, [records(reviewed())], commits=together
    )

    assert regions(model, "r-b1")["covers"] == {PLAN: ["new:1-6"]}


def test_lines_a_commit_changed_after_the_review_are_left_to_read(
    tmp_path, script
):
    model, warnings = assemble(
        tmp_path,
        script,
        RECORD_DIFF,
        [records(reviewed())],
        commits=REVIEWED_THEN_CHANGED,
    )

    assert regions(model, "r-b1") == {
        "owns": {PLAN: ["new:1-6"]},
        "covers": {PLAN: ["new:1-4"]},
        "toRead": {PLAN: ["new:5-6"]},
    }
    assert about(warnings, "r-b1") == []


def test_a_record_that_grows_after_its_review_leaves_the_growth_to_read(
    tmp_path, script
):
    grown = {**RECORD_DIFF, PLAN: added(*PLAN_LINES, "## Later", "More.")}
    history = {
        "commits": [
            *REVIEWED_THEN_CHANGED["commits"],
            commit("c3", "2026-11-23T09:00:00Z", (PLAN, keys("new", 7, 8))),
        ]
    }

    model, _ = assemble(
        tmp_path, script, grown, [records(reviewed())], commits=history
    )

    assert regions(model, "r-b1")["toRead"] == {PLAN: ["new:5-8"]}


def claim_warnings(tmp_path, script, diff, passage, commits=None):
    _, warnings = assemble(
        tmp_path,
        script,
        diff,
        [records(passage)],
        commits=REVIEWED_THEN_CHANGED if commits is None else commits,
    )
    return about(warnings, passage["id"])


def test_a_review_that_does_not_approve_is_reported(tmp_path, script):
    diff = {**RECORD_DIFF, REVIEW: added(*review_text(verdict="REVISE"))}

    assert claim_warnings(tmp_path, script, diff, reviewed()) == [
        f"passage r-b1: review {REVIEW} does not approve (verdict REVISE); "
        "read the record"
    ]


def test_an_incomplete_review_is_reported(tmp_path, script):
    diff = {**RECORD_DIFF, REVIEW: added(*review_text(status="draft"))}

    assert claim_warnings(tmp_path, script, diff, reviewed()) == [
        f"passage r-b1: review {REVIEW} is not complete (status draft); "
        "read the record"
    ]


def test_a_review_whose_target_names_another_record_is_reported(
    tmp_path, script
):
    diff = {**RECORD_DIFF, REVIEW: added(*review_text(target="plan:other"))}

    assert claim_warnings(tmp_path, script, diff, reviewed()) == [
        f"passage r-b1: review {REVIEW} targets plan:other, not "
        f"plan:2026-11-21-pp-1-plan of {PLAN}; read the record"
    ]


def test_a_review_that_is_not_a_changed_file_is_reported(tmp_path, script):
    diff = {PLAN: added(*PLAN_LINES)}

    assert claim_warnings(tmp_path, script, diff, reviewed()) == [
        f"passage r-b1: review {REVIEW} is not a changed file; read the record"
    ]


def test_without_commit_history_the_claim_is_reported_naming_the_export_commands(  # noqa: E501
    tmp_path, script
):
    model, warnings = assemble(
        tmp_path, script, RECORD_DIFF, [records(reviewed())]
    )

    assert about(warnings, "r-b1") == [
        "passage r-b1: a reviewed-record claim needs the PR's commits; run "
        "scripts/export_commits.py and scripts/extract_commits.py"
    ]
    assert regions(model, "r-b1")["covers"] == {PLAN: []}


def test_a_claim_kind_outside_the_vocabulary_is_reported(tmp_path, script):
    passage = bulk("r-b1", {"kind": "trusted"})

    model, warnings = assemble(
        tmp_path,
        script,
        RECORD_DIFF,
        [records(passage)],
        commits=REVIEWED_THEN_CHANGED,
    )

    assert (
        'chapter r: passages[r-b1].claim: kind "trusted" is not one of '
        "reviewed-record, generated, fixture, moved, decision-log" in warnings
    )
    assert regions(model, "r-b1")["covers"] == {PLAN: []}


def test_a_bulk_passage_without_spans_is_reported(tmp_path, script):
    passage = reviewed()
    del passage["spans"]

    _, warnings = assemble(
        tmp_path,
        script,
        RECORD_DIFF,
        [records(passage)],
        commits=REVIEWED_THEN_CHANGED,
    )

    assert "chapter r: bulk passage r-b1 has no spans; left out" in warnings


SOURCE = ["fn a() {", "    b();", "}", "fn c() {", "    d();", "}"]


def test_a_whole_file_span_yields_to_a_ranged_passage_on_the_same_file(
    tmp_path, script
):
    read = {
        "id": "r-p1",
        "file": PLAN,
        "start": 5,
        "end": 6,
        "anchor": "# Plan",
        "weight": "routine",
    }

    model, warnings = assemble(
        tmp_path,
        script,
        RECORD_DIFF,
        [records(reviewed(), read)],
        commits=REVIEWED_THEN_CHANGED,
    )

    assert regions(model, "r-b1")["owns"] == {PLAN: ["new:1-4"]}
    assert the_passage(model, "r-p1")["owns"] == ["new:5-6"]
    assert [w for w in warnings if w.startswith("placement")] == [
        f"placement: {REVIEW}: new:1-8 in no passage"
    ]


def test_two_whole_file_spans_on_one_file_are_reported(tmp_path, script):
    _, warnings = assemble(
        tmp_path,
        script,
        RECORD_DIFF,
        [
            records(
                reviewed(),
                reviewed("r-b2"),
                reviewed("r-b3", REVIEW, {"file": REVIEW}),
            )
        ],
        commits=REVIEWED_THEN_CHANGED,
    )

    assert [w for w in warnings if w.startswith("placement")] == [
        f"placement: {PLAN}: new:1-6 owned by both r-b1 and r-b2"
    ]


def test_a_ranged_span_needs_an_anchor(tmp_path, script):
    passage = reviewed("r-b1", REVIEW, {"file": PLAN, "start": 5, "end": 6})

    warnings = claim_warnings(tmp_path, script, RECORD_DIFF, passage)

    assert warnings == [
        "passage r-b1 span 1: no anchor; quote the code on line 5"
    ]


def test_a_chapter_of_bulk_passages_alone_needs_no_figure_and_no_decision(
    tmp_path, script
):
    _, warnings = assemble(
        tmp_path,
        script,
        RECORD_DIFF,
        [records(reviewed(), reviewed("r-b2", REVIEW, {"file": REVIEW}))],
        commits=REVIEWED_THEN_CHANGED,
    )

    assert [w for w in warnings if w.startswith("chapter r")] == []


def test_a_chapter_of_bulk_passages_and_records_needs_no_figure_or_decision(
    tmp_path, script
):
    review = {
        "id": "r-p1",
        "file": REVIEW,
        "start": 1,
        "end": 8,
        "anchor": "---",
        "anchorLine": 1,
        "weight": "supporting",
        "note": "The review that approves the plan.",
    }

    _, warnings = assemble(
        tmp_path,
        script,
        RECORD_DIFF,
        [records(reviewed(), review)],
        commits=REVIEWED_THEN_CHANGED,
    )

    assert [w for w in warnings if w.startswith("chapter r")] == []


def test_a_chapter_reading_code_still_needs_a_figure(tmp_path, script):
    diff = {**RECORD_DIFF, "src/a.rs": added("fn a() {}")}
    code = {
        "id": "r-p1",
        "file": "src/a.rs",
        "start": 1,
        "end": 1,
        "anchor": "fn a() {}",
        "weight": "supporting",
        "note": "A stub.",
    }

    _, warnings = assemble(
        tmp_path,
        script,
        diff,
        [records(reviewed(), code)],
        commits=REVIEWED_THEN_CHANGED,
    )

    assert "chapter r: no figure; lead every chapter with one" in warnings


SNAPSHOT = "cli/tests/snapshots/api.txt"
SNAPSHOT_TEST = "cli/tests/api.rs"
FIXTURE = "cli/tests/fixtures/crossref.json"
UNLOADED = "cli/tests/fixtures/openalex.json"
CODE_DIFF = {
    SNAPSHOT: added("pub fn a()", "pub fn b()"),
    SNAPSHOT_TEST: added(
        "fn the_api_is_unchanged() {",
        '    check("snapshots/api.txt");',
        "}",
        "fn a_venue_is_read() {",
        '    load("fixtures/crossref.json");',
        "}",
    ),
    FIXTURE: added("{", '  "venue": "WWW"', "}"),
    UNLOADED: added("{}"),
}
CI_PASSED = {"checks": [{"name": "public api", "status": "pass"}]}


def generated(checked_by, file=SNAPSHOT):
    return bulk(
        "g-b1",
        {"kind": "generated", "generator": "cargo public-api", **checked_by},
        {"file": file},
    )


def fixture(*loaded_by, file=FIXTURE):
    return bulk(
        "g-b2",
        {"kind": "fixture", "loadedBy": list(loaded_by)},
        {"file": file},
    )


def code_regions(tmp_path, script, passage, ci=None):
    return assemble(
        tmp_path, script, CODE_DIFF, [records(passage, chapter_id="g")], ci=ci
    )


def test_a_generated_file_checked_by_a_passing_ci_check_is_covered(
    tmp_path, script
):
    passage = generated({"checkedBy": {"ci": "public api"}})

    model, warnings = code_regions(tmp_path, script, passage, ci=CI_PASSED)

    assert regions(model, "g-b1")["covers"] == {SNAPSHOT: ["new:1-2"]}
    assert about(warnings, "g-b1") == []


def test_a_failing_or_missing_ci_check_is_reported(tmp_path, script):
    failed = {"checks": [{"name": "public api", "status": "fail"}]}
    passage = generated({"checkedBy": {"ci": "public api"}})

    model, failing = code_regions(tmp_path, script, passage, ci=failed)
    _, missing = code_regions(tmp_path / "2", script, passage)

    assert about(failing, "g-b1") == [
        "passage g-b1: CI check public api did not pass (status fail); "
        "read its lines"
    ]
    assert about(missing, "g-b1") == [
        "passage g-b1: CI check public api is not in ci.json; read its lines"
    ]
    assert regions(model, "g-b1")["toRead"] == {SNAPSHOT: ["new:1-2"]}


def test_a_test_whose_file_names_the_generated_file_is_evidence(
    tmp_path, script
):
    test = f"{SNAPSHOT_TEST}::the_api_is_unchanged"
    passage = generated({"checkedBy": {"test": test}})

    model, warnings = code_regions(tmp_path, script, passage)

    assert regions(model, "g-b1")["covers"] == {SNAPSHOT: ["new:1-2"]}
    assert about(warnings, "g-b1") == []


def test_a_fixture_named_by_its_loading_test_is_covered(tmp_path, script):
    passage = fixture(f"{SNAPSHOT_TEST}::a_venue_is_read")

    model, warnings = code_regions(tmp_path, script, passage)

    assert regions(model, "g-b2")["covers"] == {FIXTURE: ["new:1-3"]}
    assert about(warnings, "g-b2") == []


def test_a_test_whose_file_does_not_name_the_fixture_is_reported(
    tmp_path, script
):
    test = f"{SNAPSHOT_TEST}::a_venue_is_read"
    passage = fixture(test, file=UNLOADED)

    model, warnings = code_regions(tmp_path, script, passage)

    assert about(warnings, "g-b2") == [
        f"passage g-b2: no test in {test} names openalex.json; read its lines"
    ]
    assert regions(model, "g-b2")["covers"] == {UNLOADED: []}


def test_an_unknown_test_is_reported(tmp_path, script):
    passage = fixture(f"{SNAPSHOT_TEST}::no_such_test")

    _, warnings = code_regions(tmp_path, script, passage)

    assert about(warnings, "g-b2") == [
        f"passage g-b2: test no_such_test not found in {SNAPSHOT_TEST}; "
        "read its lines"
    ]


FETCH = "cli/research/src/sources/fetch.rs"
SERVING = "cli/research/src/sources/serving.rs"
BLOCK = ["fn serve(slot: Slot) {", "    slot.hold();", "    respond();", "}"]


def moved_out(*kept):
    return modified(" use a;", *(f"-{line}" for line in BLOCK), *kept)


def moved(destination_end=4, **span):
    return bulk(
        "m-b1",
        {"kind": "moved", "from": f"{FETCH}:2-5"},
        {
            "file": SERVING,
            "start": 1,
            "end": destination_end,
            "anchor": "fn serve(",
            **span,
        },
    )


def moved_regions(tmp_path, script, destination, *others):
    diff = {FETCH: moved_out(), SERVING: added(*destination)}
    return assemble(
        tmp_path, script, diff, [records(moved(), *others, chapter_id="m")]
    )


def test_a_block_moved_unchanged_covers_both_sides(tmp_path, script):
    model, warnings = moved_regions(tmp_path, script, BLOCK)

    assert regions(model, "m-b1") == {
        "owns": {SERVING: ["new:1-4"], FETCH: ["old:2-5"]},
        "covers": {SERVING: ["new:1-4"], FETCH: ["old:2-5"]},
        "toRead": {SERVING: [], FETCH: []},
    }
    assert about(warnings, "m-b1") == []
    assert [w for w in warnings if w.startswith("placement")] == []


def test_a_moved_block_with_edits_covers_the_matching_lines_and_leaves_the_edits_to_read(  # noqa: E501
    tmp_path, script
):
    edited = [BLOCK[0], "    slot.hold_until(deadline);", BLOCK[2], BLOCK[3]]

    model, warnings = moved_regions(tmp_path, script, edited)

    assert regions(model, "m-b1")["toRead"] == {
        SERVING: ["new:2"],
        FETCH: ["old:3"],
    }
    assert about(warnings, "m-b1") == []


def test_matching_ignores_spacing(tmp_path, script):
    respaced = [BLOCK[0], "\tslot.hold();", *BLOCK[2:]]

    model, _ = moved_regions(tmp_path, script, respaced)

    assert regions(model, "m-b1")["toRead"] == {SERVING: [], FETCH: []}


def test_a_block_that_mostly_does_not_match_is_reported(tmp_path, script):
    rewritten = ["fn serve(slot: Slot) {", "    a();", "    b();", "    c();"]

    model, warnings = moved_regions(tmp_path, script, rewritten)

    assert about(warnings, "m-b1") == [
        f"passage m-b1: only 1 of 4 lines match {FETCH}:2-5; read its lines"
    ]
    assert regions(model, "m-b1")["covers"] == {SERVING: [], FETCH: []}


def test_a_moves_base_lines_are_owned_ahead_of_the_base_files_passages(
    tmp_path, script
):
    base_file = {
        "id": "m-p1",
        "file": FETCH,
        "start": 1,
        "end": 1,
        "anchor": "use a;",
        "weight": "routine",
    }

    model, warnings = moved_regions(tmp_path, script, BLOCK, base_file)

    assert the_passage(model, "m-p1")["owns"] == []
    assert [w for w in warnings if w.startswith("placement")] == []


def test_a_move_must_name_its_base_lines(tmp_path, script):
    passage = moved()
    passage["claim"]["from"] = FETCH
    diff = {FETCH: moved_out(), SERVING: added(*BLOCK)}

    _, warnings = assemble(
        tmp_path, script, diff, [records(passage, chapter_id="m")]
    )

    assert about(warnings, "m-b1") == [
        f"passage m-b1: from {FETCH} names no base lines; write it as "
        "path:start-end; read its lines"
    ]


def test_a_block_moved_within_one_file_covers_both_of_its_places(
    tmp_path, script
):
    within = modified(
        " use a;",
        *(f"-{line}" for line in BLOCK),
        " fn b() {}",
        *(f"+{line}" for line in BLOCK),
    )
    passage = bulk(
        "m-b1",
        {"kind": "moved", "from": f"{FETCH}:2-5"},
        {"file": FETCH, "start": 3, "end": 6, "anchor": "fn serve("},
    )

    model, warnings = assemble(
        tmp_path, script, {FETCH: within}, [records(passage, chapter_id="m")]
    )

    assert regions(model, "m-b1")["covers"] == {FETCH: ["new:3-6", "old:2-5"]}
    assert about(warnings, "m-b1") == []


LOGGED_PLAN = [
    *PLAN_LINES,
    "## Decision Log",
    "Not a phase.",
    "### D1: Cache tokens",
    "- **Status**: active",
    "### D2: Refresh early",
    "- **Status**: active",
]


def log_entry(entry_id, start, end, heading):
    return {
        "id": entry_id,
        "status": "active",
        "span": {
            "file": PLAN,
            "side": "new",
            "start": start,
            "end": end,
            "anchor": heading,
        },
    }


DECISION_LOG = {
    "plan": PLAN,
    "inPullRequest": True,
    "entries": [
        log_entry("D1", 9, 10, "### D1: Cache tokens"),
        log_entry("D2", 11, 12, "### D2: Refresh early"),
    ],
    "problems": [],
}
ADOPTING = {
    **DESIGN,
    "decisions": [
        {
            "id": "d-cache",
            "decision": "Cache tokens",
            "logged": "D1",
            "logCheck": "holds",
        }
    ],
}
LOG_DIFF = {PLAN: added(*LOGGED_PLAN), REVIEW: added(*review_text())}
LOGGED_TOGETHER = {
    "commits": [
        commit(
            "a1",
            "2026-11-22T01:26:03Z",
            (PLAN, keys("new", 1, 12)),
            (REVIEW, keys("new", 1, 8)),
        )
    ]
}


def logged(passage_id="r-b2"):
    return bulk(passage_id, {"kind": "decision-log"}, {"file": PLAN})


def logged_regions(tmp_path, script, *passages, decision_log=DECISION_LOG):
    return assemble(
        tmp_path,
        script,
        LOG_DIFF,
        [records(*passages, reviewed("r-b3", REVIEW, {"file": REVIEW}))],
        commits=LOGGED_TOGETHER,
        decision_log=decision_log,
        design=ADOPTING,
    )


def test_the_log_section_of_a_plan_is_owned_by_its_decision_log_passage(
    tmp_path, script
):
    model, _ = logged_regions(tmp_path, script, logged())

    assert regions(model, "r-b2")["owns"] == {PLAN: ["new:7-12"]}


def test_entries_a_decision_adopts_are_covered_and_the_others_left_to_read(
    tmp_path, script
):
    model, warnings = logged_regions(tmp_path, script, logged())

    assert regions(model, "r-b2")["covers"] == {PLAN: ["new:9-10"]}
    assert regions(model, "r-b2")["toRead"] == {PLAN: ["new:7-8", "new:11-12"]}
    assert about(warnings, "r-b2") == []


def test_a_reviewed_plan_and_its_decision_log_compose_without_double_ownership(
    tmp_path, script
):
    model, warnings = logged_regions(tmp_path, script, reviewed(), logged())

    assert regions(model, "r-b1")["owns"] == {PLAN: ["new:1-6"]}
    assert regions(model, "r-b1")["covers"] == {PLAN: ["new:1-6"]}
    assert regions(model, "r-b2")["owns"] == {PLAN: ["new:7-12"]}
    assert [w for w in warnings if w.startswith("placement")] == []


def test_an_entry_whose_start_line_is_not_its_heading_is_reported(
    tmp_path, script
):
    shifted = {
        **DECISION_LOG,
        "entries": [
            log_entry("D1", 8, 10, "### D1: Cache tokens"),
            DECISION_LOG["entries"][1],
        ],
    }

    model, warnings = logged_regions(
        tmp_path, script, logged(), decision_log=shifted
    )

    assert about(warnings, "r-b2") == [
        "passage r-b2: decision log D1 does not start at its heading on line "
        "8; run scripts/decision_log.py again; read its lines"
    ]
    assert regions(model, "r-b2")["covers"] == {PLAN: []}


def test_overlapping_entries_are_reported(tmp_path, script):
    overlapping = {
        **DECISION_LOG,
        "entries": [
            log_entry("D1", 9, 11, "### D1: Cache tokens"),
            DECISION_LOG["entries"][1],
        ],
    }

    _, warnings = logged_regions(
        tmp_path, script, logged(), decision_log=overlapping
    )

    assert about(warnings, "r-b2") == [
        "passage r-b2: decision log entries D1 and D2 overlap; run "
        "scripts/decision_log.py again; read its lines"
    ]


def test_a_decision_log_claim_without_data_decision_log_json_is_reported(
    tmp_path, script
):
    model, warnings = logged_regions(
        tmp_path, script, logged(), decision_log=None
    )

    assert about(warnings, "r-b2") == [
        "passage r-b2: a decision-log claim needs data/decision-log.json; "
        "run scripts/decision_log.py; read its lines"
    ]
    assert regions(model, "r-b2")["owns"] == {PLAN: ["new:7-12"]}


def test_a_decision_log_claim_on_another_file_is_reported(tmp_path, script):
    elsewhere = bulk("r-b2", {"kind": "decision-log"}, {"file": REVIEW})

    _, warnings = logged_regions(tmp_path, script, reviewed(), elsewhere)

    assert about(warnings, "r-b2") == [
        f"passage r-b2: the decision log is kept in {PLAN}, not {REVIEW}; "
        "read its lines"
    ]


def test_a_decision_that_logs_an_entry_carries_its_lines(tmp_path, script):
    model, _ = logged_regions(tmp_path, script, reviewed(), logged())

    (decision,) = model["design"]["decisions"]
    assert decision["logLines"] == ["new:9-10"]
