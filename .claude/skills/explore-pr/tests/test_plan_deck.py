from pathlib import Path

PLAN_DECK = Path(__file__).resolve().parent / "fixtures/plan-deck"


def test_the_fixture_deck_builds_with_no_warning(tmp_path, script, capsys):
    build = script("build")

    status = build.main([str(PLAN_DECK), "--out", str(tmp_path / "deck.html")])

    remarks = capsys.readouterr().err
    assert status == 0
    assert "warning:" not in remarks
    assert build.assemble(PLAN_DECK)[0]["readingPlan"] is True


def test_the_fixture_deck_confirms_a_bulk_passage_of_each_claim_kind(script):
    model, _ = script("build").assemble(PLAN_DECK)

    bulk = {
        passage["claim"]["kind"]: passage
        for chapter in model["chapters"]
        for passage in chapter["passages"]
        if passage["weight"] == "bulk"
    }
    assert sorted(bulk) == sorted(script("build").CLAIMS)
    assert all(any(passage["covers"].values()) for passage in bulk.values())
    assert any(any(passage["toRead"].values()) for passage in bulk.values())
