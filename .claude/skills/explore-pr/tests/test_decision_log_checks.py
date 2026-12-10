import json

import pytest

PLAN = "meta/plans/p.md"
PLAN_LINES = [
    "# A plan",
    "",
    "## Decision Log",
    "",
    "### D1: Guard the door",
    "",
    "- **Why**: strangers.",
    "",
    "### D2: Lock the window",
    "",
    "- **Why**: draughts.",
]
CODE_LINES = ["fn guard() {", "    lock_window();", "}"]


def added(lines):
    return {
        "status": "added",
        "add": len(lines),
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+{line}" for line in lines]}],
    }


DIFF = {"src/a.rs": added(CODE_LINES), PLAN: added(PLAN_LINES)}
READINESS = {"recommendation": "comment", "summary": "s", "conditions": []}
FIGURE = {
    "id": "f-drawing",
    "kind": "svg",
    "title": "Shape",
    "svg": "<svg viewBox='0 0 1 1'/>",
}
DESIGN = {
    "summary": "One door.",
    "figures": [FIGURE],
    "article": [
        {
            "id": "shape",
            "heading": "One door",
            "blocks": [
                {"kind": "prose", "md": "Every visitor knocks."},
                {"kind": "figure", "figure": dict(FIGURE, id="f-article")},
            ],
        }
    ],
}


def entry(
    entry_id, heading_line, anchors=(("src/a.rs", "fn guard() {"),), **extra
):
    return {
        "id": entry_id,
        "decision": "d",
        "status": "active",
        "supersededBy": None,
        "supersedes": [],
        "enforcedAt": [
            {"file": file, "anchor": anchor} for file, anchor in anchors
        ],
        "span": {
            "file": PLAN,
            "side": "new",
            "start": heading_line,
            "end": heading_line + 2,
            "anchor": PLAN_LINES[heading_line - 1],
        },
        **extra,
    }


def log(*entries, problems=(), in_pull_request=True):
    return {
        "plan": PLAN,
        "inPullRequest": in_pull_request,
        "entries": list(entries),
        "problems": list(problems),
    }


GUARD = entry("D1", 5)
WINDOW = entry("D2", 9, anchors=(("src/a.rs", "lock_window();"),))


def decision(decision_id, **extra):
    return {
        "id": decision_id,
        "decision": decision_id,
        "rationale": "r",
        **extra,
    }


def holding(decision_id, entry_id):
    return decision(decision_id, logged=entry_id, logCheck="holds")


def chapter(*decisions):
    figure = dict(FIGURE, id="f-c")
    return {
        "id": "c",
        "title": "c",
        "figures": [figure],
        "decisions": list(decisions),
    }


@pytest.fixture
def build(script):
    return script("build")


def remarks(tmp_path, build, decisions, decision_log=None):
    root = tmp_path
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "data/diff.json").write_text(json.dumps(DIFF))
    (root / "explore.json").write_text(
        json.dumps({"pr": {"number": 1}, "depth": "standard"})
    )
    (root / "content/files.json").write_text(
        json.dumps(
            [{"path": path, "summary": "s", "risk": "low"} for path in DIFF]
        )
    )
    (root / "content/overview.json").write_text(
        json.dumps({"figures": [dict(FIGURE, id="f-over")]})
    )
    (root / "content/design.json").write_text(json.dumps(DESIGN))
    (root / "content/readiness.json").write_text(json.dumps(READINESS))
    (root / "content/chapter-c.json").write_text(
        json.dumps(chapter(*decisions))
    )
    if decision_log is not None:
        (root / "data/decision-log.json").write_text(json.dumps(decision_log))
    _, found = build.assemble(root)
    return found


def notes_in(found, build):
    return [remark for remark in found if isinstance(remark, build.Note)]


def mentions_the_log(remark):
    return any(
        word in remark.lower()
        for word in ("decision log", "logged", "logcheck")
    )


def test_a_logged_deck_that_agrees_with_its_log_builds_clean(tmp_path, build):
    found = remarks(
        tmp_path,
        build,
        [holding("d-guard", "D1"), holding("d-window", "D2")],
        log(GUARD, WINDOW),
    )

    assert found == []


def test_a_pull_request_without_a_decision_log_builds_clean(tmp_path, build):
    found = remarks(tmp_path, build, [decision("d-guard")])

    assert not (tmp_path / "data/decision-log.json").exists()
    assert not any(mentions_the_log(remark) for remark in found)


def test_logged_without_a_log_is_a_warning(tmp_path, build):
    found = remarks(tmp_path, build, [holding("d-guard", "D1")])

    assert (
        "chapter c: decision d-guard: logged names D1, but the plan keeps "
        "no decision log"
    ) in found


def test_an_active_entry_no_decision_adopts_is_a_warning(tmp_path, build):
    found = remarks(
        tmp_path, build, [holding("d-guard", "D1")], log(GUARD, WINDOW)
    )

    assert (
        "decision log D2: no decision adopts it; verify it in the chapter "
        "that enforces it"
    ) in found


def test_a_superseded_entry_needs_no_decision(tmp_path, build):
    superseded = dict(WINDOW, status="superseded", supersededBy="D1")

    found = remarks(
        tmp_path, build, [holding("d-guard", "D1")], log(GUARD, superseded)
    )

    assert found == []


def test_an_entry_two_decisions_adopt_is_a_warning(tmp_path, build):
    found = remarks(
        tmp_path,
        build,
        [holding("d-guard", "D1"), holding("d-door", "D1")],
        log(GUARD),
    )

    assert (
        "decision log D1: adopted by d-guard, d-door; one decision verifies "
        "each entry"
    ) in found


def test_logged_naming_no_entry_is_a_warning(tmp_path, build):
    found = remarks(
        tmp_path,
        build,
        [holding("d-guard", "D1"), holding("d-other", "D9")],
        log(GUARD),
    )

    assert "chapter c: decision d-other: logged names unknown entry D9" in (
        found
    )


def test_adopting_a_superseded_entry_is_a_warning_naming_its_successor(
    tmp_path, build
):
    superseded = dict(WINDOW, status="superseded", supersededBy="D1")

    found = remarks(
        tmp_path,
        build,
        [holding("d-guard", "D1"), holding("d-window", "D2")],
        log(GUARD, superseded),
    )

    assert "chapter c: decision d-window: D2 is superseded; adopt D1" in found


def test_a_logged_decision_without_a_log_check_is_a_warning(tmp_path, build):
    found = remarks(
        tmp_path, build, [decision("d-guard", logged="D1")], log(GUARD)
    )

    assert (
        "chapter c: decision d-guard: logged without logCheck; say whether "
        "the code holds to it"
    ) in found


def test_holds_while_the_anchor_is_gone_is_a_warning(tmp_path, build):
    gone = entry("D1", 5, anchors=(("src/a.rs", "fn open_door() {"),))

    found = remarks(tmp_path, build, [holding("d-guard", "D1")], log(gone))

    assert (
        "chapter c: decision d-guard: logCheck holds, but D1's anchor "
        '"fn open_door() {" is not in src/a.rs at head; say not-found'
    ) in found


def test_not_found_while_the_anchor_is_there_is_a_warning(tmp_path, build):
    found = remarks(
        tmp_path,
        build,
        [decision("d-guard", logged="D1", logCheck="not-found")],
        log(GUARD),
    )

    assert (
        "chapter c: decision d-guard: logCheck not-found, but every anchor "
        "of D1 is in its file at head"
    ) in found


def test_not_found_when_every_anchor_is_gone_is_accepted(tmp_path, build):
    gone = entry("D1", 5, anchors=(("src/a.rs", "fn open_door() {"),))

    found = remarks(
        tmp_path,
        build,
        [decision("d-guard", logged="D1", logCheck="not-found")],
        log(gone),
    )

    assert found == []


def test_not_found_when_one_of_its_anchors_is_gone_is_accepted(tmp_path, build):
    half_gone = entry(
        "D1",
        5,
        anchors=(("src/a.rs", "fn guard() {"), ("src/a.rs", "open_door();")),
    )

    found = remarks(
        tmp_path,
        build,
        [decision("d-guard", logged="D1", logCheck="not-found")],
        log(half_gone),
    )

    assert found == []


def test_an_anchor_in_a_file_the_pull_request_leaves_is_noted_unverified(
    tmp_path, build
):
    elsewhere = entry(
        "D1",
        5,
        anchors=(("src/a.rs", "fn guard() {"), ("src/b.rs", "fn knock()")),
    )

    found = remarks(tmp_path, build, [holding("d-guard", "D1")], log(elsewhere))

    assert found == [
        "decision log D1: src/b.rs is not a changed file; its anchor is "
        "unverified"
    ]
    assert notes_in(found, build) == found


def test_decisions_not_in_the_log_are_noted_once_together(tmp_path, build):
    found = remarks(
        tmp_path,
        build,
        [holding("d-guard", "D1"), decision("d-roof"), decision("d-wall")],
        log(GUARD),
    )

    assert found == ["2 decisions are not in the decision log: d-roof, d-wall"]
    assert notes_in(found, build) == found


def test_with_an_empty_log_every_decision_is_noted_as_not_in_it(
    tmp_path, build
):
    found = remarks(
        tmp_path, build, [decision("d-guard"), decision("d-roof")], log()
    )

    assert found == ["2 decisions are not in the decision log: d-guard, d-roof"]
    assert notes_in(found, build) == found


def test_problems_in_the_log_are_notes_not_warnings(tmp_path, build):
    found = remarks(
        tmp_path,
        build,
        [holding("d-guard", "D1")],
        log(GUARD, problems=["D4: no Enforced at"]),
    )

    assert found == ["decision log D4: no Enforced at"]
    assert notes_in(found, build) == found


def test_an_entry_whose_lines_moved_since_it_was_read_is_a_warning(
    tmp_path, build
):
    moved = dict(GUARD, span=dict(GUARD["span"], start=4))

    found = remarks(tmp_path, build, [holding("d-guard", "D1")], log(moved))

    assert found == [
        "decision log D1: its lines in the plan moved; run decision_log.py "
        "again"
    ]


def test_spans_are_not_checked_when_the_pull_request_does_not_change_the_plan(
    tmp_path, build
):
    moved = dict(GUARD, span=dict(GUARD["span"], start=4))

    found = remarks(
        tmp_path,
        build,
        [holding("d-guard", "D1")],
        log(moved, in_pull_request=False),
    )

    assert found == []
