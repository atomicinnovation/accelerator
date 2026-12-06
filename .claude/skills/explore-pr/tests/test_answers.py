import json
import shutil
from pathlib import Path

PLAN_DECK = Path(__file__).resolve().parent / "fixtures/plan-deck"
FINDINGS = [
    {
        "id": "R1-1",
        "severity": "major",
        "lenses": ["architecture"],
        "file": None,
        "kind": "general",
        "title": "Finding 1",
        "summary": "Raised in review.",
    }
]
CITE = {"where": "src/store.rs:4-6", "anchor": "pub fn store("}
ANSWER = {
    "ask": "q-mbx3k9-4f2a",
    "target": "passage:disk-p2",
    "question": "Why sync after every write?",
    "answer": "So a crash loses at most the record being written.",
    "cites": [CITE],
    "head": "0" * 40,
    "answeredAt": "2026-12-06T10:00:00Z",
}


def deck_with_answers(root, answers, pending=()):
    shutil.copytree(PLAN_DECK, root)
    (root / "content/findings.json").write_text(json.dumps(FINDINGS))
    (root / "content/answers.json").write_text(json.dumps(answers))
    if pending:
        manifest = json.loads((root / "explore.json").read_text())
        manifest["pending"] = list(pending)
        (root / "explore.json").write_text(json.dumps(manifest))
    return root


def answered(**fields):
    return {**ANSWER, **fields}


def naming(remarks, text):
    return [remark for remark in remarks if text in remark]


def about_answers(remarks):
    return naming(remarks, "answers.json")


def test_answers_reach_the_page(tmp_path, script):
    root = deck_with_answers(tmp_path / "deck", [ANSWER])

    model, remarks = script("build").assemble(root)

    assert model["answers"] == [ANSWER]
    assert about_answers(remarks) == []


def test_a_deck_without_answers_json_has_none(tmp_path, script):
    shutil.copytree(PLAN_DECK, tmp_path / "deck")

    model, remarks = script("build").assemble(tmp_path / "deck")

    assert model["answers"] == []
    assert about_answers(remarks) == []


def test_an_answer_missing_what_the_page_needs_is_left_out(tmp_path, script):
    unasked = {key: value for key, value in ANSWER.items() if key != "ask"}
    root = deck_with_answers(tmp_path / "deck", [unasked, ANSWER])

    model, remarks = script("build").assemble(root)

    assert model["answers"] == [ANSWER]
    assert about_answers(remarks) == [
        "answers.json: answer 1 has no ask; left out"
    ]


def test_an_answers_target_must_name_a_passage_decision_finding_or_chapter(
    tmp_path, script
):
    build = script("build")
    answers = [
        answered(ask="q-1", target="design:d-port"),
        answered(ask="q-2", target="finding:R1-1"),
        answered(ask="q-3", target="chapter:disk"),
        answered(ask="q-4", target="passage:disk-p99"),
        answered(ask="q-5", target="ledger:L1"),
        answered(ask="q-6", target="passage:retire-p1"),
        answered(ask="q-7", target="chapter:retire"),
    ]
    root = deck_with_answers(tmp_path / "deck", answers, pending=["retire"])

    _, remarks = build.assemble(root)

    warned = [
        r for r in about_answers(remarks) if not isinstance(r, build.Note)
    ]
    noted = [r for r in about_answers(remarks) if isinstance(r, build.Note)]
    assert warned == [
        "answers.json: q-4: target passage:disk-p99 names no passage",
        "answers.json: q-5: target ledger:L1 is not a passage, decision, "
        "finding or chapter",
    ]
    assert noted == [
        "answers.json: q-6: target passage:retire-p1 names no passage: "
        "chapter retire is still being written",
        "answers.json: q-7: target chapter:retire names no chapter: "
        "chapter retire is still being written",
    ]


def test_each_cite_must_be_lines_of_a_changed_file_with_its_anchor_on_them(
    tmp_path, script
):
    answers = [
        answered(ask="q-1", cites=[{**CITE, "where": "src/unchanged.rs:1-2"}]),
        answered(ask="q-2", cites=[{**CITE, "where": "src/store.rs:40-41"}]),
        answered(ask="q-3", cites=[{**CITE, "where": "src/store.rs"}]),
        answered(ask="q-4", cites=[{**CITE, "anchor": ""}]),
        answered(
            ask="q-5",
            cites=[{**CITE, "anchor": "disk.sync();", "anchorLine": 6}],
        ),
    ]
    root = deck_with_answers(tmp_path / "deck", answers)

    _, remarks = script("build").assemble(root)

    assert about_answers(remarks) == [
        "answers.json: q-1: cite src/unchanged.rs:1-2 is not in a changed "
        "file; name code outside the change in prose",
        "answers.json: q-2: cite src/store.rs:40-41 is outside 1-7 of "
        "src/store.rs",
        "answers.json: q-3: cite src/store.rs is not path:start-end",
        "answers.json: q-4: cite src/store.rs:4-6: no anchor; quote the "
        "code on line 4",
    ]


def test_a_cite_whose_anchor_moved_is_warned_about(tmp_path, script):
    moved = {**CITE, "where": "src/store.rs:3-5"}
    root = deck_with_answers(tmp_path / "deck", [answered(cites=[moved])])

    _, remarks = script("build").assemble(root)

    assert about_answers(remarks) == [
        "answers.json: q-mbx3k9-4f2a: cite src/store.rs:3-5: anchor moved "
        "from line 3 to line 4 (+1); re-anchor it"
    ]


def test_a_cite_whose_anchor_moved_is_moved_by_reanchor(tmp_path, script):
    build = script("build")
    moved = {**CITE, "where": "src/store.rs:3-5"}
    pinned = {**CITE, "where": "src/store.rs:2-6", "anchorLine": 3}
    root = deck_with_answers(
        tmp_path / "deck", [answered(cites=[moved, pinned])]
    )

    report = build.reanchor(root)

    assert report == [
        "answer q-mbx3k9-4f2a cite 1: moved +1 to lines 4-6",
        "answer q-mbx3k9-4f2a cite 2: moved +1 to lines 3-7",
    ]
    [rewritten] = json.loads((root / "content/answers.json").read_text())
    assert rewritten["cites"] == [
        CITE,
        {**CITE, "where": "src/store.rs:3-7", "anchorLine": 4},
    ]
    _, remarks = build.assemble(root)
    assert about_answers(remarks) == []


def test_a_cite_whose_anchor_is_gone_is_warned_about_unless_outdated(
    tmp_path, script
):
    build = script("build")
    gone = {**CITE, "anchor": "fs::write("}
    answers = [
        answered(ask="q-1", cites=[gone]),
        answered(ask="q-2", cites=[gone], outdated="The store syncs now."),
    ]
    root = deck_with_answers(tmp_path / "deck", answers)

    _, remarks = build.assemble(root)

    warned = [
        r for r in about_answers(remarks) if not isinstance(r, build.Note)
    ]
    noted = [r for r in about_answers(remarks) if isinstance(r, build.Note)]
    assert warned == [
        "answers.json: q-1: cite src/store.rs:4-6: anchor not found in "
        "src/store.rs; the code changed, so re-read it"
    ]
    assert noted == [
        "answers.json: q-2: cite src/store.rs:4-6: anchor not found in "
        "src/store.rs; the code changed, so re-read it",
        "answers.json: q-2: marked outdated: The store syncs now.",
    ]


def test_an_answer_of_more_than_150_words_is_noted(tmp_path, script):
    build = script("build")
    long = answered(answer=" ".join(["word"] * 151))
    root = deck_with_answers(tmp_path / "deck", [long])

    _, remarks = build.assemble(root)

    [noted] = about_answers(remarks)
    assert noted == (
        "answers.json: q-mbx3k9-4f2a: 151 words; answer in at most 150"
    )
    assert isinstance(noted, build.Note)


def test_a_folded_answer_names_an_item_and_a_field_that_exist(tmp_path, script):
    answers = [
        answered(ask="q-1", folded="passage:disk-p2#why"),
        answered(ask="q-2", folded="design:d-port#rationale"),
        answered(ask="q-3", folded="passage:disk-p2#risk"),
        answered(ask="q-4", folded="passage:disk-p99#why"),
        answered(ask="q-5", folded="passage:disk-p2"),
    ]
    root = deck_with_answers(tmp_path / "deck", answers)

    _, remarks = script("build").assemble(root)

    assert about_answers(remarks) == [
        "answers.json: q-3: folded into passage:disk-p2#risk, which has "
        "no risk",
        "answers.json: q-4: folded into passage:disk-p99#why, which names "
        "no item",
        "answers.json: q-5: folded must be <target>#<field>",
    ]
