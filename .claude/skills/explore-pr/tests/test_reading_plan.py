import json

SOURCE = [
    "fn store(record: Record) {",
    "    let path = claim_path(record);",
    "    disk.write(path, record);",
    "    journal.append(record);",
    "}",
]
FIGURE = {
    "id": "f-drawing",
    "kind": "svg",
    "title": "Shape",
    "svg": "<svg viewBox='0 0 1 1'/>",
}
DESIGN = {
    "summary": "One port, two adapters.",
    "figures": [FIGURE],
    "article": [
        {
            "id": "shape",
            "heading": "One port, two adapters",
            "blocks": [
                {"kind": "figure", "figure": dict(FIGURE, id="f-article")}
            ],
        }
    ],
}
READINESS = {"recommendation": "comment", "summary": "s", "conditions": []}
DECISION = {
    "id": "d-port",
    "decision": "Reach the disk through a port",
    "alternatives": ["call std::fs directly"],
    "rationale": "Tests can record every call.",
}
ESSENTIAL = {
    "id": "c-p1",
    "file": "src/a.rs",
    "start": 1,
    "end": 5,
    "anchor": "fn store(",
    "title": "The store",
    "carries": ["d-port"],
    "fit": "Where the port decision is enforced for every writer.",
    "why": "A recorded write is the only way a test can see the order.",
}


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


SWAPPED_AT_SEVEN = modified(
    " l1", " l2", " l3", " l4", " l5", " l6", "-gone", "+came", " l8"
)


def passage(passage_id, start, end, file="src/a.rs", **fields):
    return {
        "id": passage_id,
        "file": file,
        "start": start,
        "end": end,
        "weight": "routine",
        **fields,
    }


def chapter(chapter_id="c", **fields):
    return {
        "id": chapter_id,
        "title": chapter_id,
        "figures": [dict(FIGURE, id=f"f-{chapter_id}")],
        "decisions": [DECISION] if chapter_id == "c" else [],
        "abstractions": []
        if chapter_id == "c"
        else [{"id": f"a-{chapter_id}", "name": chapter_id}],
        **fields,
    }


def workspace(root, diff, chapters, manifest=None, files=None, criteria=None):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "data/diff.json").write_text(json.dumps(diff))
    (root / "explore.json").write_text(
        json.dumps({"pr": {"number": 1}, **(manifest or {})})
    )
    summaries = files or [
        {"path": path, "summary": "s", "risk": "low"} for path in diff
    ]
    (root / "content/files.json").write_text(json.dumps(summaries))
    (root / "content/overview.json").write_text(
        json.dumps({"figures": [dict(FIGURE, id="f-over")]})
    )
    (root / "content/design.json").write_text(json.dumps(DESIGN))
    (root / "content/readiness.json").write_text(json.dumps(READINESS))
    if criteria is not None:
        (root / "content/criteria.json").write_text(json.dumps(criteria))
    for each in chapters:
        (root / f"content/chapter-{each['id']}.json").write_text(
            json.dumps(each)
        )
    return root


def assemble(root, script, diff, chapters, **options):
    return script("build").assemble(workspace(root, diff, chapters, **options))


def placement(warnings):
    return [w for w in warnings if w.startswith("placement")]


def owned_by(model, passage_id):
    return next(
        p["owns"]
        for c in model["chapters"]
        for p in c["passages"]
        if p["id"] == passage_id
    )


def test_a_passage_owns_the_added_lines_in_its_span(tmp_path, script):
    diff = {"src/a.rs": added(*SOURCE)}
    passages = [passage("c-p1", 1, 1), passage("c-p2", 2, 4)]

    model, _ = assemble(tmp_path, script, diff, [chapter(passages=passages)])

    assert owned_by(model, "c-p2") == ["new:2-4"]


def test_a_passage_owns_the_removed_lines_that_sit_before_its_head_lines(
    tmp_path, script
):
    diff = {"src/a.rs": SWAPPED_AT_SEVEN}

    model, _ = assemble(
        tmp_path, script, diff, [chapter(passages=[passage("c-p1", 7, 7)])]
    )

    assert owned_by(model, "c-p1") == ["new:7", "old:7"]


def test_removed_lines_after_the_last_head_line_belong_to_the_passage_holding_that_line(  # noqa: E501
    tmp_path, script
):
    diff = {"src/a.rs": modified(" a", " b", "-c", "-d")}
    passages = [passage("c-p1", 1, 1), passage("c-p2", 2, 2)]

    model, _ = assemble(tmp_path, script, diff, [chapter(passages=passages)])

    assert owned_by(model, "c-p1") == []
    assert owned_by(model, "c-p2") == ["old:3-4"]


def test_an_old_side_passage_owns_its_base_lines_ahead_of_a_head_line_passage(
    tmp_path, script
):
    diff = {"src/a.rs": SWAPPED_AT_SEVEN}
    passages = [passage("c-p1", 7, 7), passage("c-p2", 7, 7, side="old")]

    model, warnings = assemble(
        tmp_path, script, diff, [chapter(passages=passages)]
    )

    assert owned_by(model, "c-p1") == ["new:7"]
    assert owned_by(model, "c-p2") == ["old:7"]
    assert placement(warnings) == []


def test_a_line_in_no_passage_is_reported_grouped_into_ranges(tmp_path, script):
    diff = {
        "src/a.rs": modified(
            " a", " b", " c", "-d", " e", "+f", "+g", "+h", "+i", "+j"
        )
    }

    _, warnings = assemble(
        tmp_path, script, diff, [chapter(passages=[passage("c-p1", 5, 5)])]
    )

    assert placement(warnings) == [
        "placement: src/a.rs: new:6-9, old:4 in no passage"
    ]


def test_a_line_in_two_passages_is_reported(tmp_path, script):
    diff = {"src/a.rs": added(*SOURCE)}
    passages = [passage("c-p1", 1, 3), passage("c-p2", 3, 5)]

    _, warnings = assemble(tmp_path, script, diff, [chapter(passages=passages)])

    assert placement(warnings) == [
        "placement: src/a.rs: new:3 owned by both c-p1 and c-p2"
    ]


def test_a_binary_file_no_passage_names_is_reported(tmp_path, script):
    diff = {
        "src/a.rs": added(*SOURCE),
        "img/logo.png": {"status": "added", "binary": True, "hunks": []},
    }

    _, warnings = assemble(
        tmp_path, script, diff, [chapter(passages=[passage("c-p1", 1, 5)])]
    )

    assert placement(warnings) == [
        "placement: img/logo.png is named by no passage"
    ]


def test_a_deck_of_stops_alone_is_noted_not_warned(tmp_path, script):
    build = script("build")
    stop = dict(ESSENTIAL, end=3)
    root = workspace(
        tmp_path, {"src/a.rs": added(*SOURCE)}, [chapter(stops=[stop])]
    )

    _, remarks = build.assemble(root)
    status = build.main([str(root), "--out", str(tmp_path / "page.html")])

    unplaced = [r for r in remarks if "in no passage" in r]
    assert unplaced == [
        "2 changed lines in 1 file are in no passage; the tour leaves them "
        "to All files"
    ]
    assert isinstance(unplaced[0], build.Note)
    assert status == 0


def test_a_deck_with_no_tour_has_no_passage_to_leave_lines_out_of(
    tmp_path, script
):
    _, remarks = assemble(
        tmp_path, script, {"src/a.rs": added(*SOURCE)}, [chapter(stops=[])]
    )

    assert [r for r in remarks if "in no passage" in r] == []


def test_lines_of_a_file_assigned_to_a_pending_chapter_are_noted_not_warned(
    tmp_path, script
):
    build = script("build")
    diff = {"src/a.rs": added(*SOURCE), "src/b.rs": added("x")}
    files = [
        {"path": "src/a.rs", "summary": "s", "risk": "low", "chapter": "c"},
        {"path": "src/b.rs", "summary": "s", "risk": "low", "chapter": "d"},
    ]

    root = workspace(
        tmp_path,
        diff,
        [chapter(passages=[passage("c-p1", 1, 2)]), chapter("d")],
        manifest={"pending": ["c"]},
        files=files,
    )

    _, warnings = build.assemble(root)

    remarks = placement(warnings)
    assert remarks == [
        "placement: src/a.rs: new:3-5 in no passage",
        "placement: src/b.rs: new:1 in no passage",
    ]
    assert [isinstance(r, build.Note) for r in remarks] == [True, False]


def test_lines_a_pending_chapter_shares_are_noted_not_warned(tmp_path, script):
    build = script("build")
    files = [
        {"path": "src/a.rs", "summary": "s", "risk": "low", "chapter": "d"}
    ]
    chapters = [
        chapter(passages=[passage("c-p1", 1, 5)]),
        chapter("d", passages=[passage("d-p1", 1, 5)]),
    ]

    root = workspace(
        tmp_path,
        {"src/a.rs": added(*SOURCE)},
        chapters,
        manifest={"pending": ["c"]},
        files=files,
    )
    _, warnings = build.assemble(root)

    (shared,) = placement(warnings)
    assert shared == "placement: src/a.rs: new:1-5 owned by both c-p1 and d-p1"
    assert isinstance(shared, build.Note)


def test_a_pending_chapters_tests_part_is_noted_not_warned(tmp_path, script):
    build = script("build")
    tests = passage(
        "c-p1", 1, 1, file="tests/a.rs", weight="supporting", note="n"
    )

    root = workspace(
        tmp_path,
        {"tests/a.rs": added("fn t() {}")},
        [chapter(passages=[tests])],
        manifest={"pending": ["c"]},
    )
    _, warnings = build.assemble(root)

    (pins,) = [w for w in warnings if "pins nothing" in w]
    assert isinstance(pins, build.Note)


def test_a_passage_that_reaches_across_another_passages_lines_is_reported(
    tmp_path, script
):
    diff = {"src/a.rs": modified(" a", "-gone", "+came", "-went", " b")}
    removals = passage("c-p1", 2, 3, side="old", anchor="gone")
    passages = [removals, passage("c-p2", 2, 2, anchor="came")]

    _, warnings = assemble(tmp_path, script, diff, [chapter(passages=passages)])

    assert placement(warnings) == [
        "placement: src/a.rs: c-p1 reaches across the lines of c-p2; split "
        "it there, so each passage's lines run unbroken"
    ]


def test_unchanged_lines_inside_a_passage_are_owned_by_nothing(
    tmp_path, script
):
    diff = {"src/a.rs": modified(" a", "+b", " c")}

    model, warnings = assemble(
        tmp_path, script, diff, [chapter(passages=[passage("c-p1", 1, 3)])]
    )

    assert owned_by(model, "c-p1") == ["new:2"]
    assert placement(warnings) == []


def test_each_passage_carries_its_number_chapter_part_and_owned_lines(
    tmp_path, script
):
    diff = {"src/a.rs": added(*SOURCE), "src/b.rs": added("x", "y")}
    chapters = [
        chapter(passages=[passage("c-p1", 1, 2), passage("c-p2", 3, 5)]),
        chapter("d", passages=[passage("d-p1", 1, 2, file="src/b.rs")]),
    ]

    model, _ = assemble(tmp_path, script, diff, chapters)

    second, third = (
        model["chapters"][0]["passages"][1],
        model["chapters"][1]["passages"][0],
    )
    assert {k: second[k] for k in ("number", "chapter", "part", "owns")} == {
        "number": "1.2",
        "chapter": "c",
        "part": "production",
        "owns": ["new:3-5"],
    }
    assert (third["number"], third["chapter"]) == ("2.1", "d")


def weighed(tmp_path, script, *passages, diff=None):
    diff = diff or {"src/a.rs": added(*SOURCE)}
    return assemble(tmp_path, script, diff, [chapter(passages=list(passages))])


def test_a_weight_outside_the_vocabulary_is_reported(tmp_path, script):
    _, warnings = weighed(tmp_path, script, passage("c-p1", 1, 5, weight="key"))

    assert any(
        'weight "key" is not one of essential, supporting, routine, bulk' in w
        for w in warnings
    )


def test_a_supporting_passage_without_a_note_is_reported(tmp_path, script):
    _, warnings = weighed(
        tmp_path, script, passage("c-p1", 1, 5, weight="supporting")
    )

    assert (
        "passage c-p1: a supporting passage needs a note; say in one line "
        "what it shows" in warnings
    )


def test_a_supporting_passage_needs_no_why_and_carries_nothing(
    tmp_path, script
):
    supporting = passage(
        "c-p2", 2, 5, weight="supporting", anchor="let path", note="Writes."
    )

    _, warnings = weighed(tmp_path, script, dict(ESSENTIAL, end=1), supporting)

    assert [w for w in warnings if "c-p2" in w] == []


def test_a_routine_passage_with_a_note_is_reported(tmp_path, script):
    _, warnings = weighed(
        tmp_path, script, passage("c-p1", 1, 5, note="Imports.")
    )

    assert (
        "passage c-p1: a routine passage says nothing; make it supporting"
        in warnings
    )


def test_a_routine_passage_that_carries_something_is_reported(tmp_path, script):
    _, warnings = weighed(
        tmp_path, script, passage("c-p1", 1, 5, carries=["d-port"])
    )

    assert (
        "passage c-p1: a routine passage says nothing; make it supporting"
        in warnings
    )


def test_a_decision_carried_only_by_a_supporting_passage_counts_as_carried(
    tmp_path, script
):
    supporting = passage(
        "c-p1",
        1,
        5,
        weight="supporting",
        anchor="fn store(",
        note="The store.",
        carries=["d-port"],
    )

    _, warnings = weighed(tmp_path, script, supporting)

    assert not [w for w in warnings if "no passage carries it" in w]


TESTS = ["fn a_store_journals_once() {", "    store(r);", "}"]
WITH_TESTS = {"src/a.rs": added(*SOURCE), "tests/store.rs": added(*TESTS)}


def a_test_passage(passage_id="c-t1", **fields):
    return passage(
        passage_id,
        1,
        3,
        file="tests/store.rs",
        weight="supporting",
        note="One case.",
        **fields,
    )


def test_a_test_passage_without_pins_is_reported(tmp_path, script):
    _, warnings = weighed(
        tmp_path, script, ESSENTIAL, a_test_passage(), diff=WITH_TESTS
    )

    assert (
        "passage c-t1: a test passage pins nothing; name in pins what it "
        "holds in place" in warnings
    )


def test_a_routine_test_passage_needs_no_pins(tmp_path, script):
    routine = passage("c-t1", 1, 3, file="tests/store.rs")

    _, warnings = weighed(tmp_path, script, ESSENTIAL, routine, diff=WITH_TESTS)

    assert [w for w in warnings if "c-t1" in w and "pins" in w] == []


def test_a_deck_of_stops_alone_is_not_held_to_the_tests_part(tmp_path, script):
    test_stop = dict(ESSENTIAL, id="c-s2", file="tests/store.rs", end=3)
    stops = [test_stop, dict(ESSENTIAL, id="c-s1")]

    _, warnings = assemble(tmp_path, script, WITH_TESTS, [chapter(stops=stops)])

    assert [w for w in warnings if "test passage" in w] == []


def test_pins_naming_nothing_declared_are_reported(tmp_path, script):
    pinning = a_test_passage(pins=["d-port", "c-x9", "ac-1", "ac-9"])
    criteria = [{"n": 1, "label": "Journals once", "tests": []}]

    _, warnings = assemble(
        tmp_path,
        script,
        WITH_TESTS,
        [chapter(passages=[ESSENTIAL, pinning])],
        criteria=criteria,
    )

    assert [w for w in warnings if "pins unknown" in w] == [
        "passage c-t1: pins unknown c-x9",
        "passage c-t1: pins unknown ac-9",
    ]


SPLIT = {
    "src/a.rs": added(*SOURCE),
    "src/b.rs": added("fn other() {}"),
    "tests/store.rs": added(*TESTS),
}
LATER = passage(
    "c-p2",
    1,
    1,
    file="src/b.rs",
    weight="supporting",
    anchor="fn other",
    note="Other.",
)
EARLY_TEST = (
    "passage c-t1: a test passage before the chapter's last production "
    "passage; move it to the tests part, or straight after the passage "
    "that carries what it pins"
)


def test_a_test_passage_before_the_chapter_s_production_part_ends_is_reported(
    tmp_path, script
):
    pinning = a_test_passage(pins=["d-port"])

    _, warnings = weighed(
        tmp_path, script, pinning, ESSENTIAL, LATER, diff=SPLIT
    )

    assert EARLY_TEST in warnings


def test_a_test_passage_may_sit_straight_after_a_passage_carrying_what_it_pins(
    tmp_path, script
):
    pinning = a_test_passage(pins=["d-port"])

    model, warnings = weighed(
        tmp_path, script, ESSENTIAL, pinning, LATER, diff=SPLIT
    )

    assert EARLY_TEST not in warnings
    assert model["chapters"][0]["passages"][1]["part"] == "tests"


def test_inline_tests_are_test_passages_when_they_carry_pins(tmp_path, script):
    inline = passage(
        "c-p2",
        2,
        5,
        weight="supporting",
        note="The inline test.",
        pins=["d-port"],
    )

    model, _ = weighed(tmp_path, script, dict(ESSENTIAL, end=1), inline)

    assert model["chapters"][0]["passages"][1]["part"] == "tests"


INVARIANT = {"id": "c-i1", "text": "Every record is journalled once."}


def pinned_in(model, collection, item_id):
    holders = [model["design"], *model["chapters"]]
    return next(
        item["pinnedIn"]
        for holder in holders
        for item in holder.get(collection, [])
        if item["id"] == item_id
    )


def test_each_item_a_test_passage_pins_lists_that_passage_in_pinned_in(
    tmp_path, script
):
    pinning = dict(a_test_passage(pins=["d-port", "c-i1"]), end=2)
    also = dict(a_test_passage("c-t2", pins=["c-i1"]), start=3)
    pinned = chapter(
        invariants=[INVARIANT], passages=[ESSENTIAL, pinning, also]
    )

    model, _ = assemble(tmp_path, script, WITH_TESTS, [pinned])

    assert pinned_in(model, "decisions", "d-port") == ["c-t1"]
    assert pinned_in(model, "invariants", "c-i1") == ["c-t1", "c-t2"]


def test_a_criterion_pinned_as_ac_n_lists_its_passages(tmp_path, script):
    pinning = a_test_passage(pins=["ac-1"])
    criteria = [
        {"n": 1, "label": "Journals once", "tests": []},
        {"n": 2, "label": "Never twice", "tests": []},
    ]

    model, _ = assemble(
        tmp_path,
        script,
        WITH_TESTS,
        [chapter(passages=[ESSENTIAL, pinning])],
        criteria=criteria,
    )

    assert [c["pinnedIn"] for c in model["acs"]] == [["c-t1"], []]


def test_an_item_nothing_pins_has_an_empty_pinned_in(tmp_path, script):
    unpinned = chapter(
        invariants=[INVARIANT],
        risks=[{"id": "c-r1", "level": "high", "text": "A record is lost."}],
        passages=[ESSENTIAL],
    )

    model, _ = assemble(tmp_path, script, WITH_TESTS, [unpinned])

    assert pinned_in(model, "invariants", "c-i1") == []
    assert pinned_in(model, "risks", "c-r1") == []
    assert pinned_in(model, "decisions", "d-port") == []


MARKED_TESTS = [
    "#[test]",
    "fn a_store_journals_once() {",
    "    store(r);",
    "}",
    "#[test]",
    "fn a_store_never_journals_twice() {",
    "    store(r);",
    "}",
    "fn a_helper() {}",
]


def test_a_test_passage_holds_the_tests_declared_in_its_span(tmp_path, script):
    diff = {"src/a.rs": added(*SOURCE), "tests/store.rs": added(*MARKED_TESTS)}
    first = dict(a_test_passage(pins=["d-port"]), end=4)
    rest = dict(a_test_passage("c-t2", pins=["d-port"]), start=5, end=9)

    model, _ = assemble(
        tmp_path, script, diff, [chapter(passages=[ESSENTIAL, first, rest])]
    )

    passages = model["chapters"][0]["passages"]
    assert [p.get("testsHeld") for p in passages] == [
        None,
        [{"name": "a_store_journals_once", "line": 2}],
        [{"name": "a_store_never_journals_twice", "line": 6}],
    ]


def test_a_test_passage_holds_the_helpers_declared_in_its_span(
    tmp_path, script
):
    diff = {"src/a.rs": added(*SOURCE), "tests/store.rs": added(*MARKED_TESTS)}
    tests = dict(a_test_passage(pins=["d-port"]), end=8)
    helpers = dict(a_test_passage("c-t2"), start=9, end=9)

    model, _ = assemble(
        tmp_path, script, diff, [chapter(passages=[ESSENTIAL, tests, helpers])]
    )

    passages = model["chapters"][0]["passages"]
    assert [p.get("helpersHeld") for p in passages] == [
        None,
        None,
        [{"name": "a_helper", "line": 9}],
    ]


def test_a_passage_of_helpers_alone_needs_no_pins(tmp_path, script):
    diff = {"src/a.rs": added(*SOURCE), "tests/store.rs": added(*MARKED_TESTS)}
    tests = dict(a_test_passage(pins=["d-port"]), end=8)
    helpers = dict(a_test_passage("c-t2"), start=9, end=9)

    _, warnings = weighed(
        tmp_path, script, ESSENTIAL, tests, helpers, diff=diff
    )

    assert [w for w in warnings if "pins nothing" in w] == []


FAMILY_TESTS = [
    "#[test]",
    "fn a_store_journals_ada() {",
    '    store(record("Ada"));',
    "}",
    "#[test]",
    "fn a_store_journals_bob() {",
    '    store(record("Bob"));',
    "}",
]
WITH_A_FAMILY = {
    "src/a.rs": added(*SOURCE),
    "tests/store.rs": added(*FAMILY_TESTS),
}


def test_a_test_passage_that_forms_a_family_carries_cases_and_its_kind(
    tmp_path, script
):
    family = dict(a_test_passage(pins=["d-port"]), end=8)

    model, _ = assemble(
        tmp_path, script, WITH_A_FAMILY, [chapter(passages=[ESSENTIAL, family])]
    )

    production, tests = model["chapters"][0]["passages"]
    assert "cases" not in production
    assert tests["familyKind"] == "detected"
    assert [(c["name"], c["line"], c["differs"]) for c in tests["cases"]] == [
        ("a_store_journals_ada", 2, []),
        ("a_store_journals_bob", 6, [[7, 17, 22]]),
    ]
    assert tests["cases"][1]["runs"] == [
        {"kind": "differs", "lines": [7, 7], "first": [3, 3]},
        {"kind": "same", "lines": [8, 8], "first": [4, 4]},
    ]
    assert tests["everyCase"] == []
    assert "familyView" not in tests
    assert "familyTable" not in tests


def test_a_family_summary_is_read_by_the_view_its_outcomes_choose(
    tmp_path, script
):
    summary = {
        "columns": ["Journaled"],
        "byTest": {
            "a_store_journals_ada": {"outcome": "store", "cells": ["`Ada`"]},
            "a_store_journals_bob": {"outcome": "store", "cells": ["`Bob`"]},
        },
    }
    family = dict(a_test_passage(pins=["d-port"], familySummary=summary), end=8)

    model, warnings = assemble(
        tmp_path, script, WITH_A_FAMILY, [chapter(passages=[ESSENTIAL, family])]
    )

    tests = model["chapters"][0]["passages"][1]
    assert tests["familyView"] == "scenarios"
    assert tests["cases"][1]["values"] == [
        {"text": "store", "at": [[7, 4, 9]]},
        {"text": "Bob", "at": [[7, 18, 21]]},
    ]
    assert [w for w in warnings if "familySummary" in w] == []


def test_a_value_a_case_does_not_hold_is_a_note(tmp_path, script):
    build = script("build")
    summary = {
        "byTest": {
            "a_store_journals_ada": {"summary": "journals `Ada`"},
            "a_store_journals_bob": {"summary": "journals `Bobby`"},
        },
    }
    family = dict(a_test_passage(pins=["d-port"], familySummary=summary), end=8)
    root = workspace(
        tmp_path, WITH_A_FAMILY, [chapter(passages=[ESSENTIAL, family])]
    )

    model, warnings = build.assemble(root)

    unfound = [w for w in warnings if "familySummary" in w]
    assert unfound == [
        "passage c-t1: familySummary: case a_store_journals_bob quotes "
        "`Bobby`, which its code does not hold"
    ]
    assert isinstance(unfound[0], build.Note)
    assert "cases" in model["chapters"][0]["passages"][1]


def test_a_test_passage_of_one_test_is_no_family(tmp_path, script):
    one = dict(a_test_passage(pins=["d-port"]), end=4)
    rest = dict(a_test_passage("c-t2", pins=["d-port"]), start=5, end=8)

    model, _ = assemble(
        tmp_path,
        script,
        WITH_A_FAMILY,
        [chapter(passages=[ESSENTIAL, one, rest])],
    )

    assert [
        "cases" in passage for passage in model["chapters"][0]["passages"]
    ] == [False, False, False]


def test_family_on_a_passage_that_is_not_a_test_passage_fails_the_build(
    tmp_path, script
):
    build = script("build")
    production = dict(ESSENTIAL, family=True)
    tests = dict(a_test_passage(pins=["d-port"]), end=8)
    root = workspace(
        tmp_path, WITH_A_FAMILY, [chapter(passages=[production, tests])]
    )

    _, warnings = build.assemble(root)

    misplaced = [w for w in warnings if "family" in w]
    assert misplaced == ["passage c-p1: family is only for test passages"]
    assert not isinstance(misplaced[0], build.Note)


def test_a_declared_family_that_fails_verification_is_a_note_and_no_family(
    tmp_path, script
):
    build = script("build")
    one = dict(a_test_passage(pins=["d-port"], family=True), end=4)
    rest = dict(a_test_passage("c-t2", pins=["d-port"]), start=5, end=8)
    root = workspace(
        tmp_path, WITH_A_FAMILY, [chapter(passages=[ESSENTIAL, one, rest])]
    )

    model, warnings = build.assemble(root)

    ignored = [w for w in warnings if "family" in w]
    assert ignored == [
        "passage c-t1: declared family holds 1 test; drop family"
    ]
    assert isinstance(ignored[0], build.Note)
    assert "cases" not in model["chapters"][0]["passages"][1]
