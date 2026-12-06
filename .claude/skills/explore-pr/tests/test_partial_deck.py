import json
import shutil
from pathlib import Path

PLAN_DECK = Path(__file__).resolve().parent / "fixtures/plan-deck"
RETIRE = {
    "id": "retire",
    "title": "The legacy opener goes",
    "oneLiner": "Nothing called `open_legacy`, so it is removed.",
}


def partial_deck(root, pending=("retire",), stubs=(RETIRE,)):
    shutil.copytree(PLAN_DECK, root)
    manifest = json.loads((root / "explore.json").read_text())
    if pending:
        manifest["pending"] = list(pending)
    (root / "explore.json").write_text(json.dumps(manifest))
    for stub in stubs:
        (root / f"content/chapter-{stub['id']}.json").write_text(
            json.dumps(stub)
        )
    return root


def edited(root, name, change):
    path = root / f"content/{name}.json"
    content = json.loads(path.read_text())
    change(content)
    path.write_text(json.dumps(content))


def declaring(decision):
    return lambda design: design["decisions"].append(decision)


def naming(remarks, text):
    return [remark for remark in remarks if text in remark]


def warnings_in(build, remarks):
    return [remark for remark in remarks if not isinstance(remark, build.Note)]


def test_a_pending_chapter_reaches_the_page_as_its_title_and_one_liner_only(
    tmp_path, script
):
    root = partial_deck(tmp_path / "deck", stubs=())

    model, _ = script("build").assemble(root)

    assert [chapter["id"] for chapter in model["chapters"]] == ["disk", "bulk"]
    assert model["pending"] == [RETIRE]


def test_a_pending_chapters_own_content_is_not_checked(tmp_path, script):
    build = script("build")
    half_written = {**RETIRE, "passages": [{"id": "retire-p1"}], "figures": 3}
    root = partial_deck(tmp_path / "deck", stubs=(half_written,))

    model, remarks = build.assemble(root)

    assert naming(warnings_in(build, remarks), "retire") == []
    assert model["pending"] == [RETIRE]


def test_a_pending_chapter_with_no_file_is_listed_under_its_id_with_a_note(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck", pending=("retire", "later"))

    model, remarks = build.assemble(root)

    assert model["pending"] == [RETIRE, {"id": "later", "title": "later"}]
    (noted,) = naming(remarks, "later")
    assert isinstance(noted, build.Note)


def test_a_pending_chapter_whose_file_is_still_being_written_is_listed_by_id(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck", stubs=())
    (root / "content/chapter-retire.json").write_text('{"id": "retire", "ti')

    model, remarks = build.assemble(root)

    assert model["pending"] == [{"id": "retire", "title": "retire"}]
    assert naming(warnings_in(build, remarks), "retire") == []


def test_a_decision_whose_chapter_is_pending_and_that_nothing_carries_is_noted(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")
    edited(
        root,
        "design",
        declaring(
            {
                "id": "d-retire-close",
                "decision": "Keep `close`",
                "alternatives": ["remove it too"],
                "rationale": "Callers still close files.",
                "chapter": "retire",
            }
        ),
    )

    _, remarks = build.assemble(root)

    noted = naming(remarks, "d-retire-close")
    assert any("no passage carries it" in remark for remark in noted)
    assert warnings_in(build, noted) == []
    assert naming(warnings_in(build, remarks), "missing chapter") == []


def test_a_carried_by_naming_a_passage_of_a_pending_chapter_is_noted(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")
    edited(
        root,
        "design",
        declaring(
            {
                "id": "d-close",
                "decision": "Keep `close`",
                "alternatives": ["remove it too"],
                "rationale": "Callers still close files.",
                "carriedBy": ["retire-p1"],
            }
        ),
    )

    _, remarks = build.assemble(root)

    noted = naming(remarks, "d-close")
    assert any("retire-p1" in remark for remark in noted)
    assert warnings_in(build, noted) == []


def test_prose_naming_a_pending_chapter_or_its_passages_is_noted(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")
    lede = "Chapter `retire` removes what retire-p1 shows."
    edited(root, "overview", lambda overview: overview.update(lede=lede))

    _, remarks = build.assemble(root)

    noted = naming(remarks, "overview")
    assert len(noted) == 2
    assert warnings_in(build, noted) == []


def test_a_readiness_condition_citing_a_pending_chapter_is_noted(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")
    condition = {"text": "Read the retired opener", "refs": ["retire-p1"]}
    edited(
        root,
        "readiness",
        lambda readiness: readiness.update(conditions=[condition]),
    )

    _, remarks = build.assemble(root)

    noted = naming(remarks, "refs names unknown retire-p1")
    assert noted
    assert warnings_in(build, naming(remarks, "retire-p1")) == []


def test_a_missing_readiness_assessment_is_noted_while_chapters_are_pending(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")
    (root / "content/readiness.json").unlink()

    _, remarks = build.assemble(root)

    (noted,) = naming(remarks, "readiness")
    assert isinstance(noted, build.Note)


def test_a_partial_deck_exits_0_and_notes_how_many_chapters_are_pending(
    tmp_path, script, capsys
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")

    status = build.main([str(root), "--out", str(tmp_path / "deck.html")])

    said = capsys.readouterr()
    assert status == 0
    assert "warning:" not in said.err
    assert "note: 1 of 3 chapters pending; the deck is partial" in said.err
    assert "2 chapters and 1 pending" in said.out


def test_with_nothing_pending_the_same_workspace_warns_as_before(
    tmp_path, script, capsys
):
    build = script("build")
    root = partial_deck(tmp_path / "deck", pending=())

    status = build.main([str(root), "--out", str(tmp_path / "deck.html")])

    said = capsys.readouterr().err
    assert status == 1
    assert "warning: chapter retire: no figure" in said
    assert "pending" not in said


def test_checking_a_pending_chapter_checks_it_in_full(tmp_path, script, capsys):
    build = script("build")
    root = partial_deck(tmp_path / "deck")

    status = build.main([str(root), "--check", "--about", "retire"])

    said = capsys.readouterr()
    assert status == 1
    assert "warning: chapter retire: no figure" in said.err
    assert "chapter retire" in said.out


def test_ids_a_pending_chapter_declares_are_noted_where_they_are_named(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")
    edited(
        root,
        "design",
        lambda design: design["article"][0]["blocks"].extend(
            [
                {"kind": "prose", "md": "As `d-retire` says, it goes."},
                {"kind": "aside", "refs": ["d-retire", "a-retire-opener"]},
            ]
        ),
    )
    condition = {"text": "Settle it", "refs": ["P-retire-01", "d-retire"]}
    edited(
        root,
        "readiness",
        lambda readiness: readiness.update(conditions=[condition]),
    )
    risk = {"id": "AR1", "title": "t", "gist": "g", "findings": ["P-retire-01"]}
    (root / "content/accepted-risks.json").write_text(json.dumps([risk]))

    _, remarks = build.assemble(root)

    named = [r for r in remarks if "retire" in r and "placement" not in r]
    assert len(named) >= 6
    assert warnings_in(build, named) == []


def test_carrying_or_pinning_what_a_pending_chapter_declares_is_noted(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")

    def carrying_the_retirement(chapter):
        for passage in chapter["passages"]:
            if passage["id"] in ("disk-p2", "disk-t1"):
                field = "carries" if passage["id"] == "disk-p2" else "pins"
                passage[field] = [*passage[field], "d-retire"]

    edited(root, "chapter-disk", carrying_the_retirement)

    _, remarks = build.assemble(root)

    named = naming(remarks, "d-retire")
    assert len(named) == 2
    assert warnings_in(build, named) == []


def test_a_path_that_reads_a_pending_chapter_is_noted_and_sized_without_it(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")
    path = {
        "title": "Retire",
        "body": "b",
        "reads": ["design", "chapter:retire"],
    }
    edited(root, "overview", lambda overview: overview.update(paths=[path]))

    model, remarks = build.assemble(root)

    (noted,) = naming(remarks, "chapter:retire")
    assert isinstance(noted, build.Note)
    assert model["overview"]["paths"][0]["size"]


def test_a_collaborator_with_no_kind_is_noted_while_chapters_are_pending(
    tmp_path, script
):
    build = script("build")
    root = partial_deck(tmp_path / "deck")

    def collaborating(chapter):
        chapter["abstractions"][0]["collaborators"] = ["Opener"]

    edited(root, "chapter-disk", collaborating)

    _, remarks = build.assemble(root)

    (noted,) = naming(remarks, "Opener")
    assert isinstance(noted, build.Note)
