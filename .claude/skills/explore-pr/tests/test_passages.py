import json

HEAD = [
    "fn store(record: Record) {",
    "    let path = claim_path(record);",
    "    disk.write(path, record);",
    "    journal.append(record);",
    "}",
]
DIFF = {
    "src/a.rs": {
        "status": "added",
        "add": len(HEAD),
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+{line}" for line in HEAD]}],
    }
}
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
STOP = {
    "id": "c-s1",
    "file": "src/a.rs",
    "start": 1,
    "end": 5,
    "anchor": "fn store(",
    "title": "The store",
    "carries": ["d-port"],
    "fit": "Where the port decision is enforced for every writer.",
    "why": "A recorded write is the only way a test can see the order.",
}
PASSAGE = dict(
    STOP,
    id="c-p1",
    start=2,
    end=2,
    anchor="let path",
    title="The claimed path",
)


def chapter(chapter_id="c", **fields):
    return {
        "id": chapter_id,
        "title": chapter_id,
        "figures": [dict(FIGURE, id=f"f-{chapter_id}")],
        "decisions": [DECISION],
        **fields,
    }


def assemble(root, script, chapters, readiness=READINESS, rechecks=None):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "data/diff.json").write_text(json.dumps(DIFF))
    (root / "explore.json").write_text(json.dumps({"pr": {"number": 1}}))
    (root / "content/files.json").write_text(
        json.dumps([{"path": "src/a.rs", "summary": "s", "risk": "low"}])
    )
    (root / "content/overview.json").write_text(
        json.dumps({"figures": [dict(FIGURE, id="f-over")]})
    )
    (root / "content/design.json").write_text(json.dumps(DESIGN))
    (root / "content/readiness.json").write_text(json.dumps(readiness))
    if rechecks is not None:
        (root / "content/rechecks.json").write_text(json.dumps(rechecks))
    for each in chapters:
        (root / f"content/chapter-{each['id']}.json").write_text(
            json.dumps(each)
        )
    return script("build").assemble(root)


def test_a_chapter_of_stops_is_read_as_essential_passages_with_the_same_ids(
    tmp_path, script
):
    model, _ = assemble(tmp_path, script, [chapter(stops=[STOP])])

    [read] = model["chapters"]
    assert read["passages"] == [
        dict(
            STOP,
            weight="essential",
            number="1.1",
            chapter="c",
            part="production",
            owns=["new:1-5"],
        )
    ]
    assert "stops" not in read


def test_a_chapter_s_passages_keep_their_order(tmp_path, script):
    written = [PASSAGE, STOP]

    model, _ = assemble(tmp_path, script, [chapter(passages=written)])

    assert [p["id"] for p in model["chapters"][0]["passages"]] == [
        "c-p1",
        "c-s1",
    ]


def test_a_chapter_with_both_stops_and_passages_is_reported(tmp_path, script):
    both = chapter(stops=[STOP], passages=[PASSAGE])

    model, warnings = assemble(tmp_path, script, [both])

    assert "chapter c: write its stops as passages; stops left out" in warnings
    assert [p["id"] for p in model["chapters"][0]["passages"]] == ["c-p1"]


def test_a_passage_without_a_weight_is_essential(tmp_path, script):
    model, _ = assemble(tmp_path, script, [chapter(passages=[PASSAGE])])

    assert model["chapters"][0]["passages"][0]["weight"] == "essential"


def test_a_passage_missing_what_places_it_is_reported_and_left_out(
    tmp_path, script
):
    unplaced = {"id": "c-p2", "file": "src/a.rs", "end": 3}

    model, warnings = assemble(
        tmp_path, script, [chapter(passages=[PASSAGE, unplaced])]
    )

    assert [p["id"] for p in model["chapters"][0]["passages"]] == ["c-p1"]
    assert "chapter c: passage c-p2 has no start; left out" in warnings


def test_every_stop_verdict_is_renamed_to_its_passage(tmp_path, script):
    model, _ = assemble(
        tmp_path, script, [chapter(passages=[PASSAGE]), chapter("d")]
    )

    renames = model["targetRenames"]
    assert renames["stop:c-p1"] == "passage:c-p1"
    assert "passage:c-p1" not in renames


def test_a_recheck_of_a_stop_is_a_recheck_of_its_passage(tmp_path, script):
    recheck = {
        "target": "stop:c-s1",
        "outcome": "addressed",
        "said": "The bound is checked now.",
        "head": "abc",
    }

    model, _ = assemble(
        tmp_path, script, [chapter(stops=[STOP])], rechecks=[recheck]
    )

    assert model["rechecks"] == [dict(recheck, target="passage:c-s1")]


def test_prose_may_name_a_passage_by_its_id(tmp_path, script):
    named = chapter(
        passages=[STOP, PASSAGE],
        purpose="See `c-p1` after `c-s1`, but not `c-p9`.",
    )

    _, warnings = assemble(tmp_path, script, [named])

    unknown = [w for w in warnings if "names unknown passage" in w]
    assert len(unknown) == 1
    assert "names unknown passage c-p9" in unknown[0]


def test_a_readiness_condition_may_cite_a_passage(tmp_path, script):
    readiness = dict(
        READINESS,
        conditions=[
            {"when": "before-merge", "text": "t", "refs": ["c-p1", "c-p9"]}
        ],
    )

    _, warnings = assemble(
        tmp_path, script, [chapter(passages=[PASSAGE])], readiness
    )

    cited = [w for w in warnings if "refs names unknown" in w]
    assert cited == ["readiness conditions[0]: refs names unknown c-p9"]


def test_duplicate_passage_ids_are_reported(tmp_path, script):
    twice = chapter(passages=[PASSAGE, PASSAGE])

    _, warnings = assemble(tmp_path, script, [twice])

    assert "duplicate passage id c-p1" in warnings
