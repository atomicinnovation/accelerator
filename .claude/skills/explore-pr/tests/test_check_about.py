import json

SOURCE = [f"let line_{n} = {n};" for n in range(1, 21)]


def passage(passage_id, start, end, **fields):
    return {
        "id": passage_id,
        "file": "src/a.rs",
        "start": start,
        "end": end,
        "anchor": SOURCE[start - 1],
        "weight": "supporting",
        "note": "Shows the lines.",
        "carries": [f"a-{passage_id.split('-')[0]}"],
        **fields,
    }


def chapter(chapter_id, passages):
    return {
        "id": chapter_id,
        "title": chapter_id,
        "figures": [
            {
                "id": f"f-{chapter_id}",
                "kind": "svg",
                "title": "Shape",
                "svg": "<svg viewBox='0 0 1 1'/>",
            }
        ],
        "abstractions": [{"id": f"a-{chapter_id}", "name": chapter_id}],
        "passages": passages,
    }


def workspace(root, chapters, ledger=()):
    (root / "content").mkdir(parents=True)
    (root / "data/heads").mkdir(parents=True)
    diff = {
        "src/a.rs": {
            "status": "added",
            "add": len(SOURCE),
            "del": 0,
            "hunks": [{"o": 0, "n": 1, "l": [f"+{line}" for line in SOURCE]}],
        }
    }
    (root / "data/diff.json").write_text(json.dumps(diff))
    (root / "explore.json").write_text(
        json.dumps(
            {
                "pr": {"number": 1, "head": "a" * 40},
                "depth": "standard",
                "chapters": [each["id"] for each in chapters],
            }
        )
    )
    (root / "content/files.json").write_text(
        json.dumps([{"path": "src/a.rs", "summary": "s", "risk": "low"}])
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


LONG = " ".join(["word"] * 30)


def engine_and_doi(**engine):
    return [
        chapter(
            "engine",
            [passage("engine-p1", 1, 10, **engine)],
        ),
        chapter("doi", [passage("doi-p1", 11, 20, note=LONG)]),
    ]


def checked(tmp_path, script, capsys, chapters, *about, ledger=()):
    root = workspace(tmp_path, chapters, ledger)
    arguments = [str(root), "--check"]
    for ident in about:
        arguments += ["--about", ident]
    status = script("build").main(arguments)
    return status, capsys.readouterr()


def test_a_check_prints_only_the_remarks_naming_the_ids_it_is_about(
    tmp_path, script, capsys
):
    _, printed = checked(
        tmp_path,
        script,
        capsys,
        engine_and_doi(note=LONG),
        "engine",
    )

    assert "passage engine-p1: 30 words" in printed.err
    assert "doi" not in printed.err


def test_about_may_list_its_ids_separated_by_commas(tmp_path, script, capsys):
    _, printed = checked(
        tmp_path,
        script,
        capsys,
        engine_and_doi(note=LONG),
        "engine,doi",
    )

    assert "passage engine-p1: 30 words" in printed.err
    assert "passage doi-p1: 30 words" in printed.err


def test_a_check_exits_1_while_a_warning_about_its_ids_remains_and_0_otherwise(
    tmp_path, script, capsys
):
    failing, _ = checked(
        tmp_path / "doi", script, capsys, engine_and_doi(), "doi"
    )
    passing, _ = checked(
        tmp_path / "engine", script, capsys, engine_and_doi(), "engine"
    )

    assert (failing, passing) == (1, 0)


def test_a_check_writes_no_page_and_keeps_no_head(tmp_path, script, capsys):
    checked(tmp_path, script, capsys, engine_and_doi(), "engine")

    assert not list(tmp_path.glob("*.html"))
    assert not list((tmp_path / "data/heads").iterdir())


def test_a_check_reports_the_words_of_the_chapters_it_is_about(
    tmp_path, script, capsys
):
    _, printed = checked(tmp_path, script, capsys, engine_and_doi(), "engine")

    assert (
        "words: chapter engine 5; passages supporting 1 (avg 3); "
        "deck 40 of 20,000 (standard)"
    ) in printed.out


def test_about_may_name_a_ledger_prefix(tmp_path, script, capsys):
    ledger = [
        {"id": "L-a-01", "file": "src/a.rs", "line": 99, "anchor": "x"},
        {"id": "L-b-01", "file": "src/a.rs", "line": 98, "anchor": "y"},
    ]

    _, printed = checked(
        tmp_path, script, capsys, engine_and_doi(), "L-a-", ledger=ledger
    )

    assert "L-a-01" in printed.err
    assert "L-b-01" not in printed.err


def test_a_check_prints_the_placement_warnings_of_the_files_its_chapters_read(
    tmp_path, script, capsys
):
    chapters = [
        chapter("engine", [passage("engine-p1", 1, 5)]),
        chapter("doi", [passage("doi-p1", 11, 20)]),
    ]

    status, printed = checked(tmp_path, script, capsys, chapters, "engine")

    assert "placement: src/a.rs: new:6-10 in no passage" in printed.err
    assert status == 1
