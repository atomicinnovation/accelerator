import json

DIFF = {
    "src/a.rs": {
        "status": "added",
        "add": 10,
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+line {n}" for n in range(10)]}],
    },
    "tests/a_test.rs": {
        "status": "added",
        "add": 5,
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+check {n}" for n in range(5)]}],
    },
}
FILES = [
    {"path": "src/a.rs", "summary": "s", "risk": "high"},
    {"path": "tests/a_test.rs", "summary": "t", "risk": "low"},
]
DRAWING = {
    "id": "f-drawing",
    "kind": "svg",
    "title": "What is left behind",
    "svg": "<svg viewBox='0 0 1 1'/>",
}
DESIGN = {
    "decisions": [{"id": "d-short", "decision": "Keep locks short"}],
    "article": [
        {
            "id": "s-shape",
            "heading": "The shape",
            "blocks": [
                {"kind": "prose", "md": "One `two` **three** four."},
                {"kind": "figure", "figure": dict(DRAWING, id="f-design")},
                {"kind": "aside", "refs": ["d-short"]},
            ],
        }
    ],
}
DESIGN_WORDS = 2 + 4 + 3
CHAPTER_A = {
    "id": "a",
    "title": "Alpha",
    "oneLiner": "Does one thing well.",
    "purpose": "Why it exists here.",
    "mechanism": "How it works now.",
    "figures": [dict(DRAWING, id="f-a")],
    "passages": [
        {
            "id": "a-p1",
            "file": "src/a.rs",
            "start": 1,
            "end": 4,
            "title": "First passage",
            "why": "Because of this.",
        }
    ],
    "invariants": [{"id": "i-once", "text": "Never twice over."}],
}
CHAPTER_A_OPENING_WORDS = 1 + 4 + 4 + 4
CHAPTER_A_WORDS = CHAPTER_A_OPENING_WORDS + 2 + 3 + 3
CHAPTER_B = {
    "id": "b",
    "title": "Beta",
    "passages": [
        {"id": "b-p1", "file": "tests/a_test.rs", "start": 1, "end": 2}
    ],
}
BOTH_CHAPTERS = (CHAPTER_A, CHAPTER_B)
VIEW = """ExplorePR.registerView({
  id: 'sim-view',
  title: 'Simulator',
  render: () => '',
});
"""


def workspace(root, paths, design=None, chapters=BOTH_CHAPTERS):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "views").mkdir()
    (root / "data/diff.json").write_text(json.dumps(DIFF))
    (root / "explore.json").write_text(
        json.dumps({"pr": {"number": 1}, "chapters": ["a", "b"]})
    )
    (root / "content/files.json").write_text(json.dumps(FILES))
    for chapter in chapters:
        (root / f"content/chapter-{chapter['id']}.json").write_text(
            json.dumps(chapter)
        )
    (root / "content/design.json").write_text(json.dumps(design or DESIGN))
    (root / "content/overview.json").write_text(
        json.dumps({"figures": [DRAWING], "paths": paths})
    )
    (root / "views/sim.js").write_text(VIEW)
    return root


def assembled(
    tmp_path, script, paths, build=None, design=None, chapters=BOTH_CHAPTERS
):
    build = build or script("build")
    model, warnings = build.assemble(
        workspace(tmp_path, paths, design, chapters)
    )
    about_paths = [w for w in warnings if w.startswith("overview: path")]
    return model["overview"]["paths"], about_paths


def size_of(tmp_path, script, reads, build=None, chapters=BOTH_CHAPTERS):
    paths, _ = assembled(
        tmp_path,
        script,
        [{"title": "P", "body": "b", "reads": reads}],
        build,
        chapters=chapters,
    )
    return paths[0]["size"]


def test_a_path_is_sized_by_the_words_figures_and_lines_of_what_it_reads(
    tmp_path, script
):
    size = size_of(tmp_path, script, ["design", "chapter:a"])

    assert size == {
        "words": DESIGN_WORDS + CHAPTER_A_WORDS,
        "figures": 2,
        "minutes": 0,
        "lines": [{"layer": "prod", "risk": "high", "n": 4}],
    }


def test_a_passages_risk_and_the_why_of_its_focus_lines_are_words_read(
    tmp_path, script
):
    passage = dict(
        CHAPTER_A["passages"][0],
        risk="It leaks.",
        focus=[{"line": 2, "why": "The hold."}],
    )
    chapter = dict(CHAPTER_A, passages=[passage])

    size = size_of(tmp_path, script, ["chapter:a"], chapters=(chapter,))

    assert size["words"] == CHAPTER_A_WORDS + 2 + 2


def test_reading_a_chapters_figures_sizes_its_figures_and_opening_prose_alone(
    tmp_path, script
):
    size = size_of(tmp_path, script, ["chapter:a:figures"])

    assert size == {
        "words": CHAPTER_A_OPENING_WORDS,
        "figures": 1,
        "minutes": 0,
        "lines": [],
    }


def test_reading_a_layer_sizes_its_changed_lines_that_no_chapter_covers(
    tmp_path, script
):
    size = size_of(tmp_path, script, ["layer:tests"])

    assert size["lines"] == [{"layer": "tests", "risk": "low", "n": 3}]


REWRITTEN_TEST = {
    "status": "modified",
    "add": 1,
    "del": 2,
    "hunks": [
        {"o": 1, "n": 1, "l": [" keep", "-gone 1", "-gone 2", "+new", " keep"]}
    ],
}
TESTS_PART = [
    {"id": "b-p1", "file": "src/a.rs", "start": 5, "end": 6},
    {
        "id": "b-p2",
        "file": "tests/b_test.rs",
        "start": 1,
        "end": 3,
        "weight": "supporting",
        "note": "Checks it twice.",
        "pins": ["i-once"],
    },
]


def with_tests_part(tmp_path, reads):
    root = workspace(tmp_path, [{"title": "P", "body": "b", "reads": reads}])
    diff = dict(DIFF, **{"tests/b_test.rs": REWRITTEN_TEST})
    (root / "data/diff.json").write_text(json.dumps(diff))
    chapter = dict(CHAPTER_B, passages=TESTS_PART)
    (root / "content/chapter-b.json").write_text(json.dumps(chapter))
    return root


def test_a_path_may_read_one_passage(tmp_path, script):
    size = size_of(tmp_path, script, ["passage:a-p1"])

    assert size == {
        "words": 2 + 3,
        "figures": 0,
        "minutes": 0,
        "lines": [{"layer": "prod", "risk": "high", "n": 4}],
    }


def test_a_path_may_read_a_chapters_tests_part(tmp_path, script):
    model, _ = script("build").assemble(
        with_tests_part(tmp_path, ["chapter:b:tests"])
    )

    assert model["overview"]["paths"][0]["size"] == {
        "words": 3,
        "figures": 0,
        "minutes": 0,
        "lines": [{"layer": "tests", "risk": "skim", "n": 3}],
    }


def test_reading_a_layer_leaves_out_the_removed_lines_a_passage_owns(
    tmp_path, script
):
    model, _ = script("build").assemble(
        with_tests_part(tmp_path, ["layer:tests"])
    )

    assert model["overview"]["paths"][0]["size"]["lines"] == [
        {"layer": "tests", "risk": "low", "n": 5}
    ]


def test_the_designs_code_excerpts_are_lines_it_reads(tmp_path, script):
    excerpt = {
        "kind": "code",
        "file": "src/a.rs",
        "start": 2,
        "end": 3,
        "anchor": "line 1",
    }
    design = {"article": [{"id": "s", "heading": "Code", "blocks": [excerpt]}]}
    paths, _ = assembled(
        tmp_path,
        script,
        [{"title": "P", "body": "b", "reads": ["design"]}],
        design=design,
    )

    assert paths[0]["size"]["lines"] == [
        {"layer": "prod", "risk": "high", "n": 2}
    ]


def test_a_catalogue_is_sized_by_the_words_of_what_it_lists(tmp_path, script):
    size = size_of(tmp_path, script, ["decisions", "invariants"])

    assert size["words"] == 3 + 3


def test_a_view_is_sized_by_the_minutes_the_path_gives_it(tmp_path, script):
    size = size_of(tmp_path, script, [{"ref": "view:sim", "minutes": 10}])

    assert size == {"words": 0, "figures": 0, "minutes": 10, "lines": []}


def test_a_view_is_known_by_its_file_or_the_id_it_registers(tmp_path, script):
    _, warnings = assembled(
        tmp_path,
        script,
        [
            {
                "title": "P",
                "body": "b",
                "reads": [
                    {"ref": "view:sim", "minutes": 1},
                    {"ref": "view:sim-view", "minutes": 1},
                ],
            }
        ],
    )

    assert warnings == []


def test_the_same_reference_read_twice_is_sized_once(tmp_path, script):
    once = size_of(tmp_path / "once", script, ["chapter:a"])
    twice = size_of(tmp_path / "twice", script, ["chapter:a", "chapter:a"])

    assert twice == once


def test_a_part_read_with_its_whole_chapter_is_sized_as_the_whole(
    tmp_path, script
):
    whole = size_of(tmp_path / "whole", script, ["chapter:a"])
    both = size_of(
        tmp_path / "both", script, ["chapter:a:figures", "chapter:a"]
    )

    assert both == whole


def test_a_path_that_reads_something_nothing_declares_is_a_warning(
    tmp_path, script
):
    unknown = [
        "chapter:missing",
        "chapter:a:missing",
        "layer:missing",
        "passage:missing",
        {"ref": "view:missing", "minutes": 5},
        "mystery",
        "design:part",
    ]
    _, warnings = assembled(
        tmp_path, script, [{"title": "Odd", "body": "b", "reads": unknown}]
    )

    named = ["chapter:missing", "chapter:a:missing", "layer:missing"]
    named += ["passage:missing", "view:missing", "mystery", "design:part"]
    assert len(warnings) == len(named)
    for ref, warning in zip(named, warnings, strict=True):
        assert warning.startswith(f'overview: path "Odd" reads {ref}: ')


def test_a_view_read_without_minutes_is_a_warning(tmp_path, script):
    _, warnings = assembled(
        tmp_path,
        script,
        [{"title": "Sim", "body": "b", "reads": ["view:sim"]}],
    )

    assert warnings == [
        'overview: path "Sim" reads view:sim: give the minutes it takes, '
        'as {"ref": "view:sim", "minutes": …}'
    ]


def test_a_path_that_says_nothing_of_what_it_reads_is_a_warning(
    tmp_path, script
):
    paths, warnings = assembled(
        tmp_path, script, [{"title": "Quiet", "body": "b"}]
    )

    assert warnings == [
        'overview: path "Quiet" names no reads; list what it has the '
        "reviewer read"
    ]
    assert "size" not in paths[0]


def test_a_path_that_still_gives_a_time_is_a_warning_the_page_works_it_out(
    tmp_path, script
):
    paths, warnings = assembled(
        tmp_path,
        script,
        [{"title": "Old", "body": "b", "time": "1 hour", "reads": ["design"]}],
    )

    assert warnings == [
        'overview: path "Old" gives a time; the page works it out from reads'
    ]
    assert "time" not in paths[0]


def test_a_new_kind_of_reference_can_be_registered_without_changing_the_sizing(
    tmp_path, script
):
    build = script("build")
    build.PATH_READS["probe"] = lambda reading, reference: build.PathSize(
        words=7, minutes=2
    )

    size = size_of(tmp_path, script, ["probe", "design"], build)

    assert size["words"] == 7 + DESIGN_WORDS
    assert size["minutes"] == 2


def test_a_new_part_of_a_chapter_can_be_registered_without_changing_the_sizing(
    tmp_path, script
):
    build = script("build")
    build.CHAPTER_PARTS["probe"] = lambda reading, chapter: build.PathSize(
        figures=len(chapter["id"])
    )

    size = size_of(tmp_path, script, ["chapter:b:probe"], build)

    assert size["figures"] == 1


def test_a_line_two_references_read_is_counted_once(tmp_path, script):
    ledger_row = {"id": "L1", "file": "src/a.rs", "line": 3, "start": 2}
    ledger_row["end"] = 6
    paths = [{"title": "P", "body": "b", "reads": ["chapter:a", "ledger"]}]
    root = workspace(tmp_path, paths)
    (root / "content/ledger.json").write_text(json.dumps([ledger_row]))

    model, _ = script("build").assemble(root)

    assert model["overview"]["paths"][0]["size"]["lines"] == [
        {"layer": "prod", "risk": "high", "n": 6}
    ]


GENERATED = {
    "id": "b-b1",
    "weight": "bulk",
    "title": "Generated checks",
    "note": "Written by the generator.",
    "claim": {
        "kind": "generated",
        "generator": "gen.py",
        "checkedBy": {"ci": "build"},
    },
    "spans": [{"file": "tests/a_test.rs"}],
}


def with_a_bulk_passage(tmp_path, reads, ci_status):
    root = workspace(tmp_path, [{"title": "P", "body": "b", "reads": reads}])
    chapter = dict(CHAPTER_B, passages=[*CHAPTER_B["passages"], GENERATED])
    (root / "content/chapter-b.json").write_text(json.dumps(chapter))
    checks = [{"name": "build", "status": ci_status}]
    (root / "content/ci.json").write_text(json.dumps({"checks": checks}))
    return root


def bulk_size(tmp_path, script, reads, ci_status):
    model, _ = script("build").assemble(
        with_a_bulk_passage(tmp_path, reads, ci_status)
    )
    return model["overview"]["paths"][0]["size"]


def test_a_path_reads_the_lines_a_bulk_passage_leaves_to_read(tmp_path, script):
    size = bulk_size(tmp_path, script, ["passage:b-b1"], "fail")

    assert size == {
        "words": 2 + 4,
        "figures": 0,
        "minutes": 0,
        "lines": [{"layer": "tests", "risk": "low", "n": 3}],
    }


def test_a_path_does_not_read_the_lines_a_bulk_claim_covers(tmp_path, script):
    size = bulk_size(tmp_path, script, ["passage:b-b1"], "pass")

    assert size["lines"] == []


def test_reading_a_layer_leaves_out_the_lines_a_bulk_passage_owns(
    tmp_path, script
):
    size = bulk_size(tmp_path, script, ["layer:tests"], "fail")

    assert size["lines"] == []


def test_a_familys_echoed_lines_take_no_reading_time(script):
    build = script("build")
    family = {
        "file": "tests/store.rs",
        "owns": ["new:1-14"],
        "cases": [
            {"name": "stores_a_record", "line": 2, "end": 6},
            {
                "name": "stores_a_record_twice",
                "line": 9,
                "end": 14,
                "head": [7, 9],
                "runs": [
                    {"kind": "same", "lines": [10, 10], "first": [3, 3]},
                    {"kind": "differs", "lines": [11, 11], "first": []},
                    {"kind": "same", "lines": [12, 14], "first": [4, 6]},
                ],
            },
        ],
    }

    spans = build.code_read_by(family)

    assert [(span.start, span.end) for span in spans] == [(1, 6), (11, 11)]
