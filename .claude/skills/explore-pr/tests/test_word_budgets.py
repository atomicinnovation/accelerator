import json

SOURCE = [f"let line_{n} = {n};" for n in range(1, 41)]
DECISION = {
    "id": "d-engine-slot",
    "decision": "Hold the fetch slot until the response body is read",
    "rationale": "Releasing the slot early lets a slow body starve the "
    "politeness budget of the host.",
    "consequences": "A slow body holds its host's slot for longer.",
}


def words(count, word="word"):
    return " ".join([word] * count)


def essential(passage_id="engine-p1", start=1, end=5, **fields):
    return {
        "id": passage_id,
        "file": "src/a.rs",
        "start": start,
        "end": end,
        "anchor": SOURCE[start - 1],
        "weight": "essential",
        "title": "Hold the slot",
        "carries": ["d-engine-slot"],
        "fit": "Where the slot is held.",
        "why": "A short why.",
        **fields,
    }


def light(passage_id, weight, start, end, **fields):
    return {
        "id": passage_id,
        "file": "src/a.rs",
        "start": start,
        "end": end,
        "anchor": SOURCE[start - 1],
        "weight": weight,
        **fields,
    }


def chapter(chapter_id="engine", passages=(), stops=None, **fields):
    held = {"stops": list(stops)} if stops is not None else {}
    return {
        "id": chapter_id,
        "title": chapter_id,
        "decisions": [DECISION] if chapter_id == "engine" else [],
        **({"passages": list(passages)} if stops is None else held),
        **fields,
    }


def workspace(root, chapters, depth="standard", ledger=(), summary="s"):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    diff = {
        "src/a.rs": {
            "status": "added",
            "add": len(SOURCE),
            "del": 0,
            "hunks": [{"o": 0, "n": 1, "l": [f"+{line}" for line in SOURCE]}],
        }
    }
    (root / "data/diff.json").write_text(json.dumps(diff))
    manifest = {"pr": {"number": 1}}
    if depth is not None:
        manifest["depth"] = depth
    (root / "explore.json").write_text(json.dumps(manifest))
    (root / "content/files.json").write_text(
        json.dumps([{"path": "src/a.rs", "summary": summary, "risk": "low"}])
    )
    (root / "content/ledger.json").write_text(json.dumps(list(ledger)))
    (root / "content/readiness.json").write_text(
        json.dumps({"recommendation": "comment", "summary": "s"})
    )
    for each in chapters:
        (root / f"content/chapter-{each['id']}.json").write_text(
            json.dumps(each)
        )
    return root


def remarks(tmp_path, build, chapters, **options):
    return build.assemble(workspace(tmp_path, chapters, **options))


def test_an_essential_passage_over_120_words_is_a_warning_naming_its_words_and_budget(  # noqa: E501
    tmp_path, script
):
    build = script("build")
    passage = essential("engine-p3", why=words(160))

    _, found = remarks(tmp_path, build, [chapter(passages=[passage])])

    over = [r for r in found if r.startswith("passage engine-p3: 1")]
    assert over == [
        "passage engine-p3: 165 words; an essential passage keeps to 120"
    ]
    assert not isinstance(over[0], build.Note)


def test_a_supporting_note_over_20_words_is_a_warning(tmp_path, script):
    build = script("build")
    passage = light("engine-p1", "supporting", 1, 5, note=words(21))

    _, found = remarks(tmp_path, build, [chapter(passages=[passage])])

    assert "passage engine-p1: 21 words; a supporting note keeps to 20" in found


def test_a_bulk_passages_note_over_20_words_is_a_warning(tmp_path, script):
    build = script("build")
    passage = {
        "id": "engine-b1",
        "weight": "bulk",
        "claim": {"kind": "generated", "checkedBy": {"ci": "api"}},
        "spans": [{"file": "src/a.rs"}],
        "note": words(25),
    }

    _, found = remarks(tmp_path, build, [chapter(passages=[passage])])

    assert (
        "passage engine-b1: 25 words; a bulk passage's note keeps to 20"
        in found
    )


def test_titles_ids_anchors_and_locations_are_not_counted(script):
    build = script("build")
    passage = essential(
        title=words(50),
        fit="Three words here.",
        why="Two words.",
        risk="One.",
        checks=[{"question": "Is it held?", "problem": "It leaks."}],
        focus=[{"line": 3, "why": "The hold."}],
    )

    assert build.passage_words(passage) == 3 + 2 + 1 + 3 + 2 + 2


def test_in_a_deck_of_stops_alone_a_long_stop_is_a_note(tmp_path, script):
    build = script("build")
    stop = essential("engine-s1", why=words(130))
    del stop["weight"]

    _, found = remarks(tmp_path, build, [chapter(stops=[stop])])

    over = [r for r in found if r.startswith("passage engine-s1: 1")]
    assert over == [
        "passage engine-s1: 135 words; an essential passage keeps to 120"
    ]
    assert isinstance(over[0], build.Note)


def test_a_deck_over_its_depths_cap_is_a_warning_that_names_where_the_words_are(
    tmp_path, script
):
    build = script("build")
    passages = [
        light(f"engine-p{n}", "supporting", n, n, note=words(20))
        for n in range(1, 41)
    ]
    ledger = [
        {"id": "L-a-01", "file": "src/a.rs", "line": 1, "subject": words(100)}
    ]

    _, found = remarks(
        tmp_path,
        build,
        [chapter(passages=passages), chapter("doi", summary=words(30))],
        depth="quick",
        ledger=ledger,
        summary=words(7_500),
    )

    capped = [r for r in found if r.startswith("deck:")]
    assert capped[0].startswith("deck: ")
    assert "words; a quick deck keeps to 8,000 (" in capped[0]
    assert len(capped) == 1
    assert not isinstance(capped[0], build.Note)
    breakdown = capped[0].split("(", 1)[1]
    assert breakdown.index("files 7,500") < breakdown.index("chapter engine")
    assert breakdown.index("chapter engine") < breakdown.index("ledger 100")
    assert breakdown.index("ledger 100") < breakdown.index("chapter doi")


def test_a_deck_without_a_depth_is_noted_once_and_its_cap_is_not_checked(
    tmp_path, script
):
    build = script("build")

    model, found = remarks(
        tmp_path,
        build,
        [chapter(passages=[essential()])],
        depth=None,
        summary=words(40_000),
    )

    assert [r for r in found if "depth" in r] == [
        "explore.json gives no depth; the deck's word cap is not checked"
    ]
    assert isinstance(next(r for r in found if "depth" in r), build.Note)
    assert not [r for r in found if r.startswith("deck:")]
    assert model["words"]["cap"] is None


def test_an_unknown_depth_is_a_warning(tmp_path, script):
    build = script("build")

    _, found = remarks(
        tmp_path, build, [chapter(passages=[essential()])], depth="vast"
    )

    unknown = [r for r in found if "depth" in r]
    assert unknown == [
        "explore.json: unknown depth vast; give quick, standard or deep"
    ]
    assert not isinstance(unknown[0], build.Note)


def test_a_passage_sentence_that_restates_a_decision_it_carries_is_noted(
    tmp_path, script
):
    build = script("build")
    sentence = (
        "The slot is held until the response body is read, so a slow "
        "body cannot starve the host's politeness budget."
    )
    passage = essential("engine-p4", why=f"{sentence} The tests pin the order.")

    _, found = remarks(tmp_path, build, [chapter(passages=[passage])])

    restated = [r for r in found if "restates" in r and "d-engine" in r]
    assert restated == [
        f'passage engine-p4 restates d-engine-slot ("{sentence}"); the '
        "strip links it"
    ]
    assert isinstance(restated[0], build.Note)


def test_a_sentence_about_something_the_decision_does_not_say_is_not_noted(
    tmp_path, script
):
    build = script("build")
    passage = essential(
        "engine-p4",
        why="A retry after a timeout reuses the same connection pool, so "
        "the second attempt skips the handshake entirely.",
    )

    _, found = remarks(tmp_path, build, [chapter(passages=[passage])])

    assert not [r for r in found if "restates d-" in r]


def test_the_build_reports_the_decks_words(tmp_path, script):
    build = script("build")
    passage = essential(why="Four words of why.")

    model, _ = remarks(
        tmp_path, build, [chapter(passages=[passage])], summary=words(9)
    )

    assert model["words"]["cap"] == 20_000
    assert model["words"]["byPart"]["files"] == 9
    assert model["words"]["byPart"]["chapter engine"] > 0
    assert model["words"]["total"] == sum(model["words"]["byPart"].values())


def test_words_are_counted_in_prose_and_not_in_ids_places_or_figures(script):
    build = script("build")
    value = {
        "id": "engine-p1",
        "file": "src/a.rs",
        "anchor": "fn store(",
        "owns": ["new:1-5"],
        "figures": [{"id": "f-a", "title": "A drawn shape"}],
        "fit": "Where the port's rule is kept.",
        "checks": [{"question": "Is it held?"}],
        "line": 4,
    }

    assert build.words_in(value) == 6 + 3


def test_a_passages_risk_and_the_why_of_its_focus_lines_are_prose(script):
    build = script("build")
    value = {"risk": "It leaks.", "focus": [{"line": 3, "why": "The hold."}]}

    assert build.words_in(value) == 4


def test_the_references_a_way_through_reads_are_not_counted(script):
    build = script("build")
    path = {
        "title": "Merge decision",
        "body": "Read the engine.",
        "reads": [
            "design",
            "chapter:engine",
            {"ref": "view:sim", "minutes": 5},
        ],
    }

    assert build.words_in(path) == 2 + 3


def test_a_familys_cases_view_and_shared_statements_are_not_counted(script):
    build = script("build")
    passage = {
        "note": "Only the age differs.",
        "familyKind": "detected",
        "familyView": "scenarios",
        "cases": [{"name": "a_stale_claim_is_retaken", "differs": []}],
        "everyCase": ["let store = Store::new();"],
    }

    assert build.words_in(passage) == 4


def test_a_family_summary_counts_as_prose_but_not_in_its_note_budget(script):
    build = script("build")
    passage = {
        "weight": "supporting",
        "note": "Only the age differs.",
        "familySummary": {
            "outcomes": {"Retaken": "a stale claim is taken again"},
            "byTest": {
                "a_stale_claim_is_retaken": {
                    "outcome": "Retaken",
                    "summary": "a claim `old` by an hour",
                }
            },
        },
    }

    assert build.words_in(passage) == 4 + 6 + 1 + 6
    assert build.passage_words(passage) == 4


def test_the_tests_and_helpers_held_and_the_passages_pinning_are_not_counted(
    script,
):
    build = script("build")
    passage = {
        "note": "Each test pins the stale claim.",
        "testsHeld": [{"name": "a_stale_claim_is_retaken", "line": 4}],
        "helpersHeld": [{"name": "seeded_store", "line": 12}],
    }
    invariant = {"text": "A claim expires.", "pinnedIn": ["engine-t3"]}

    assert build.words_in(passage) == 6
    assert build.words_in(invariant) == 3
