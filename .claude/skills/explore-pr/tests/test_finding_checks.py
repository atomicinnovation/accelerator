import json
import shutil
from pathlib import Path

PLAN_DECK = Path(__file__).resolve().parent / "fixtures/plan-deck"
FINDINGS = [
    {
        "id": f"R1-{n}",
        "severity": "major",
        "lenses": ["architecture"],
        "file": None,
        "kind": "general",
        "title": f"Finding {n}",
        "summary": "Raised in review.",
    }
    for n in (1, 2)
]
CHECK = {
    "id": "R1-1",
    "verdict": "confirmed",
    "note": "The port is the only way to the disk.",
    "triage": "fix-now",
    "level": "design",
    "chapter": "disk",
    "decisions": ["d-port"],
}


def deck_with_checks(root, checks, pending=()):
    shutil.copytree(PLAN_DECK, root)
    (root / "content/findings.json").write_text(json.dumps(FINDINGS))
    (root / "content/finding-checks.json").write_text(json.dumps(checks))
    if pending:
        manifest = json.loads((root / "explore.json").read_text())
        manifest["pending"] = list(pending)
        (root / "explore.json").write_text(json.dumps(manifest))
    return root


def naming(remarks, text):
    return [remark for remark in remarks if text in remark]


def test_design_level_checks_reach_the_page_with_chapter_and_decisions(
    tmp_path, script
):
    root = deck_with_checks(tmp_path / "deck", [CHECK])

    model, remarks = script("build").assemble(root)

    assert model["findingChecks"] == [CHECK]
    assert naming(remarks, "finding-checks.json") == []


def test_a_deck_without_finding_checks_json_has_none(tmp_path, script):
    shutil.copytree(PLAN_DECK, tmp_path / "deck")

    model, _ = script("build").assemble(tmp_path / "deck")

    assert model["findingChecks"] == []


def test_a_finding_re_checked_in_the_file_and_a_chapter_is_warned_about(
    tmp_path, script
):
    build = script("build")
    root = deck_with_checks(tmp_path / "deck", [CHECK])
    path = root / "content/chapter-disk.json"
    chapter = json.loads(path.read_text())
    chapter["findingChecks"] = [{"id": "R1-1", "verdict": "partly"}]
    path.write_text(json.dumps(chapter))

    _, remarks = build.assemble(root)

    (twice,) = naming(remarks, "re-checked")
    assert twice == (
        "finding-checks.json: R1-1 is also re-checked in chapter disk; "
        "re-check it once"
    )
    assert not isinstance(twice, build.Note)


def test_a_finding_checks_chapter_must_name_a_chapter_a_pending_one_included(
    tmp_path, script
):
    build = script("build")
    checks = [
        {**CHECK, "chapter": "nowhere"},
        {**CHECK, "id": "R1-2", "chapter": "retire"},
    ]
    root = deck_with_checks(tmp_path / "deck", checks, pending=["retire"])

    _, remarks = build.assemble(root)

    (unknown,) = naming(remarks, "nowhere")
    (pending,) = naming(remarks, "R1-2")
    assert unknown == "finding-checks.json: R1-1: names missing chapter nowhere"
    assert not isinstance(unknown, build.Note)
    assert pending == (
        "finding-checks.json: R1-2: chapter retire is still being written"
    )
    assert isinstance(pending, build.Note)


def test_a_finding_checks_decisions_must_be_declared(tmp_path, script):
    checks = [{**CHECK, "decisions": ["d-port", "d-nowhere"]}]
    root = deck_with_checks(tmp_path / "deck", checks)

    _, remarks = script("build").assemble(root)

    assert naming(remarks, "finding-checks.json") == [
        "finding-checks.json: R1-1: decisions names unknown decision d-nowhere"
    ]


def test_finding_checks_json_is_held_to_the_finding_checks_vocabulary(
    tmp_path, script
):
    checks = [{**CHECK, "verdict": "maybe", "level": "both"}]
    root = deck_with_checks(tmp_path / "deck", checks)

    _, remarks = script("build").assemble(root)

    assert naming(remarks, "finding-checks.json") == [
        'finding-checks.json: R1-1: verdict "maybe" is not one of confirmed, '
        "partly, disputed, unverified",
        'finding-checks.json: R1-1: level "both" is not one of design, '
        "implementation",
    ]


def test_a_finding_checks_id_must_name_a_prior_finding(tmp_path, script):
    root = deck_with_checks(tmp_path / "deck", [{**CHECK, "id": "R9-9"}])

    _, remarks = script("build").assemble(root)

    assert "finding-checks.json: unknown finding R9-9" in remarks
