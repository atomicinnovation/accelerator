import json

SOURCE = ["fn store() {", "    disk.write();", "}"]
TESTS = ["#[test]", "fn stores() {", "    store();", "}"]
FIGURE = {
    "id": "f-engine",
    "kind": "svg",
    "title": "Shape",
    "svg": "<svg viewBox='0 0 1 1'/>",
}
INVARIANT = {"id": "i-written", "statement": "Every store is written."}


def added(*lines):
    return {
        "status": "added",
        "add": len(lines),
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+{line}" for line in lines]}],
    }


DIFF = {"src/a.rs": added(*SOURCE), "tests/a.rs": added(*TESTS)}


def production_passage(**fields):
    return {
        "id": "engine-p1",
        "file": "src/a.rs",
        "start": 1,
        "end": 3,
        "anchor": "fn store()",
        "weight": "supporting",
        "note": "Where every store reaches the disk.",
        "carries": ["i-written"],
        **fields,
    }


def pinning_passage(passage_id="engine-t1", **fields):
    return {
        "id": passage_id,
        "file": "tests/a.rs",
        "start": 1,
        "end": 4,
        "anchor": "fn stores()",
        "anchorLine": 2,
        "weight": "supporting",
        "note": "One store, read back.",
        "pins": ["i-written"],
        **fields,
    }


def chapter(**fields):
    return {
        "id": "engine",
        "title": "Engine",
        "figures": [FIGURE],
        "abstractions": [{"id": "a-engine", "name": "Engine"}],
        "invariants": [INVARIANT],
        "passages": [production_passage()],
        "tests": [{"file": "tests/a.rs", "name": "stores"}],
        **fields,
    }


def part_of_tests(chapter_id="engine", **fields):
    return {
        "chapter": chapter_id,
        "passages": [pinning_passage()],
        "tests": [{"file": "tests/a.rs", "name": "stores"}],
        **fields,
    }


def workspace(root, chapters, tests=(), manifest=None):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "data/diff.json").write_text(json.dumps(DIFF))
    (root / "explore.json").write_text(
        json.dumps(
            {
                "pr": {"number": 1},
                "depth": "standard",
                "chapters": ["engine"],
                **(manifest or {}),
            }
        )
    )
    (root / "content/files.json").write_text(
        json.dumps(
            [{"path": path, "summary": "s", "risk": "low"} for path in DIFF]
        )
    )
    (root / "content/readiness.json").write_text(
        json.dumps({"recommendation": "comment", "summary": "s"})
    )
    for each in chapters:
        (root / f"content/chapter-{each['id']}.json").write_text(
            json.dumps(each)
        )
    for each in tests:
        (root / f"content/tests-{each['chapter']}.json").write_text(
            json.dumps(each)
        )
    return root


def assembled(tmp_path, script, chapters, tests=(), **options):
    return script("build").assemble(
        workspace(tmp_path, chapters, tests, **options)
    )


def engine_of(model):
    return next(c for c in model["chapters"] if c["id"] == "engine")


def test_a_tests_files_passages_follow_its_chapters_own(tmp_path, script):
    model, _ = assembled(tmp_path, script, [chapter()], [part_of_tests()])

    passages = engine_of(model)["passages"]
    assert [(p["id"], p["number"], p["part"]) for p in passages] == [
        ("engine-p1", "1.1", "production"),
        ("engine-t1", "1.2", "tests"),
    ]


def test_a_tests_files_tests_join_its_chapters_tests_list(tmp_path, script):
    more = {"file": "tests/a.rs", "name": "stores_twice"}

    model, _ = assembled(
        tmp_path,
        script,
        [chapter()],
        [part_of_tests(tests=[more])],
    )

    assert [test["name"] for test in engine_of(model)["tests"]] == [
        "stores",
        "stores_twice",
    ]


def test_a_tests_file_for_no_chapter_is_a_warning(tmp_path, script):
    build = script("build")
    root = workspace(tmp_path, [chapter()], [part_of_tests("doi")])

    _, warnings = build.assemble(root)

    (orphan,) = [w for w in warnings if w.startswith("tests-doi.json")]
    assert orphan == "tests-doi.json: no chapter doi"
    assert not isinstance(orphan, build.Note)


def test_a_tests_file_is_not_read_as_a_chapter(tmp_path, script):
    model, warnings = assembled(
        tmp_path, script, [chapter()], [part_of_tests()]
    )

    assert [c["id"] for c in model["chapters"]] == ["engine"]
    assert [w for w in warnings if "tests-engine" in w] == []


def test_a_tests_file_names_its_chapter_and_holds_lists(tmp_path, script):
    _, warnings = assembled(
        tmp_path,
        script,
        [chapter()],
        [{"chapter": "engine", "passages": "none"}],
    )

    assert "tests-engine.json: passages must be a list; left out" in warnings


def test_a_passage_id_ending_t_n_is_a_passage_id(tmp_path, script):
    named = chapter(
        purpose="Read `engine-t1` last; `engine-t9` is not written.",
        invariants=[dict(INVARIANT, carriedBy=["engine-t1"])],
        passages=[production_passage(carries=[])],
    )

    _, warnings = assembled(tmp_path, script, [named], [part_of_tests()])

    unknown = [w for w in warnings if "unknown passage" in w]
    assert len(unknown) == 1
    assert "names unknown passage engine-t9" in unknown[0]


def test_a_tests_files_passages_are_held_to_the_tests_parts_rules(
    tmp_path, script
):
    unpinned = pinning_passage(pins=[])

    _, warnings = assembled(
        tmp_path,
        script,
        [chapter()],
        [part_of_tests(passages=[unpinned])],
    )

    assert (
        "passage engine-t1: a test passage pins nothing; name in pins what "
        "it holds in place" in warnings
    )


def test_a_chapter_of_stops_takes_a_tests_files_passages_as_stops(
    tmp_path, script
):
    stop = production_passage(id="engine-s1")
    stop.pop("weight")
    stops = chapter(stops=[stop])
    stops.pop("passages")

    model, _ = assembled(tmp_path, script, [stops], [part_of_tests()])

    assert [p["id"] for p in engine_of(model)["passages"]] == [
        "engine-s1",
        "engine-t1",
    ]


def test_a_pending_chapters_tests_file_is_not_checked(tmp_path, script):
    build = script("build")
    root = workspace(
        tmp_path,
        [chapter()],
        [part_of_tests(passages=[pinning_passage(pins=[])])],
        manifest={"pending": ["engine"]},
    )

    _, warnings = build.assemble(root)

    assert not [w for w in warnings if "pins nothing" in w]
    (waiting,) = [w for w in warnings if w.startswith("tests-engine.json")]
    assert isinstance(waiting, build.Note)


def test_a_tests_file_waiting_for_its_pending_chapter_is_noted(
    tmp_path, script
):
    build = script("build")
    root = workspace(
        tmp_path, [], [part_of_tests()], manifest={"pending": ["engine"]}
    )

    _, warnings = build.assemble(root)

    (waiting,) = [w for w in warnings if w.startswith("tests-engine.json")]
    assert waiting == "tests-engine.json: no chapter engine"
    assert isinstance(waiting, build.Note)


def test_reanchoring_moves_a_tests_files_passages_too(tmp_path, script):
    moved = pinning_passage(start=2, end=5, anchorLine=3)
    root = workspace(tmp_path, [chapter()], [part_of_tests(passages=[moved])])

    script("build").reanchor(root)

    rewritten = json.loads((root / "content/tests-engine.json").read_text())
    (passage,) = rewritten["passages"]
    assert (passage["start"], passage["end"]) == (1, 4)


def test_tests_part_passages_from_a_tests_file_pin_like_any_other(
    tmp_path, script
):
    model, _ = assembled(tmp_path, script, [chapter()], [part_of_tests()])

    invariant = engine_of(model)["invariants"][0]
    assert invariant["pinnedIn"] == ["engine-t1"]
