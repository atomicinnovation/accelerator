import json
import re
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


def hand_drawn_figures(deck):
    for path in sorted((deck / "content").glob("*.json")):
        yield from (
            figure
            for figure in figures_in(json.loads(path.read_text()))
            if figure.get("kind") == "svg"
        )


def figures_in(node):
    if isinstance(node, dict):
        if "svg" in node and "kind" in node:
            yield node
        for value in node.values():
            yield from figures_in(value)
    elif isinstance(node, list):
        for value in node:
            yield from figures_in(value)


def test_every_hand_drawn_figure_in_the_fixture_labels_what_it_draws():
    figures = list(hand_drawn_figures(PLAN_DECK))

    assert figures
    for figure in figures:
        labels = re.findall(r"<text\b[^>]*>([^<]+)</text>", figure["svg"])
        assert len(labels) >= 3, f"{figure['id']} labels {labels}"


def test_every_hand_drawn_figure_in_the_fixture_draws_at_its_own_size():
    for figure in hand_drawn_figures(PLAN_DECK):
        svg = re.match(r"<svg\b[^>]*>", figure["svg"]).group(0)
        view = re.search(r"viewBox='0 0 (\d+) (\d+)'", svg).groups()
        size = (
            re.search(r"width='(\d+)'", svg).group(1),
            re.search(r"height='(\d+)'", svg).group(1),
        )
        assert size == view, figure["id"]
