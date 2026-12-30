import importlib
import json

import pytest

EARLY = "2026-03-04T05:00:00+00:00"
LAST_REPORT = "2026-03-04T06:00:00+00:00"
LATE = "2026-03-04T07:00:00+00:00"


@pytest.fixture
def render(script):
    return script("render_progress")


@pytest.fixture
def run_state(render):
    return importlib.import_module("run_state")


def make_run(tmp_path, items, waits=None, events=(), reporting=None):
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    state = {
        "run_id": "run-1",
        "items": items,
        "waits": waits or {},
        "settings": {},
    }
    if reporting:
        state["reporting"] = reporting
    (run_dir / "state.json").write_text(json.dumps(state))
    (run_dir / "events.log").write_text(
        "".join(f"{at}\t{subject}\t{text}\n" for at, subject, text in events)
    )
    return run_dir


def summary(render, tmp_path, items, **run):
    return render.summarise(render.load_run(make_run(tmp_path, items, **run)))


def item(status, step=None, **fields):
    return {"status": status, "next": step, **fields}


def test_a_run_with_work_in_hand_is_moving(render, tmp_path):
    lines = summary(render, tmp_path, {"0042": item("running", "W6")})

    assert lines[0] == "run-1: moving"


def test_each_open_item_shows_its_step_and_status(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {"0042": item("running", "W6", title="Add sign-in")},
    )

    assert lines[1] == "0042 Add sign-in: W6 running"


def test_an_item_with_a_pull_request_shows_its_checks(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {"0042": item("running", "L7", pr=17, checks="pending")},
    )

    assert lines[1] == "0042: L7 running, PR #17 checks pending"


def test_an_item_that_needs_the_user_says_what_it_needs(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {
            "0042": item(
                "needs-user", "W3", needs_user="Which provider first?"
            ),
            "0043": item("running", "W5"),
        },
    )

    assert "0042: W3 needs-user; needs you: Which provider first?" in lines


def test_a_blocked_item_names_its_blockers(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {
            "0042": item("blocked", "W9.1", blockers=["no API key", "outage"]),
            "0043": item("running", "W5"),
        },
    )

    assert "0042: W9.1 blocked; blocked by: no API key; outage" in lines


def test_a_run_with_nothing_able_to_move_is_halted(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {
            "0042": item("needs-user", "W3"),
            "0043": item("blocked", "W5"),
            "0044": item("needs-user", "W8"),
        },
    )

    assert lines[0] == (
        "run-1: halted (2 need you: 0042, 0044; 1 blocked: 0043)"
    )


def test_a_run_moving_around_trouble_is_slow(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {
            "0042": item("running", "W6"),
            "0043": item("failed", "W9.2"),
            "0044": item("running", "L7", checks="failing: lint"),
        },
    )

    assert lines[0] == (
        "run-1: slow (1 failed: 0043; 1 with failing checks: 0044)"
    )


def test_ready_items_count_as_moving(render, tmp_path):
    lines = summary(render, tmp_path, {"0042": item("ready", "W5")})

    assert lines[0] == "run-1: moving"


def test_a_run_with_every_item_settled_is_finished(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {"0042": item("landed"), "0043": item("done")},
    )

    assert lines[0] == "run-1: finished"


@pytest.mark.parametrize(
    "status", ["ready", "running", "needs-user", "paused", "blocked", "failed"]
)
def test_a_run_with_an_open_item_is_not_finished(render, tmp_path, status):
    lines = summary(
        render,
        tmp_path,
        {"0042": item("landed"), "0043": item(status, "W5")},
    )

    assert lines[0] != "run-1: finished"


def test_a_run_of_settled_and_deferred_items_is_finished(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {"0042": item("landed"), "0043": item("deferred", "W5")},
    )

    assert lines[0] == "run-1: finished"


@pytest.mark.parametrize(
    ("status", "closed", "dispatched"),
    [
        ("ready", False, True),
        ("running", False, False),
        ("needs-user", False, False),
        ("paused", False, False),
        ("blocked", False, False),
        ("failed", False, False),
        ("landed", True, False),
        ("done", True, False),
        ("deferred", True, False),
    ],
)
def test_the_report_and_the_dispatch_agree_on_what_is_closed(
    render, run_state, tmp_path, status, closed, dispatched
):
    run = render.load_run(make_run(tmp_path, {"0042": item(status, "W5")}))

    assert (render.flow_state(run) == "finished") == closed
    lines = run_state.plan_tick(run.state, LATE)
    assert ("dispatch 0042 W5" in lines) == dispatched


def test_settled_items_share_one_line(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {
            "0042": item("landed"),
            "0043": item("running", "W5"),
            "0041": item("done"),
        },
    )

    assert lines[1:] == ["0043: W5 running", "settled: 0041, 0042"]


def test_deferred_items_are_marked_apart_from_the_settled_ones(
    render, tmp_path
):
    lines = summary(
        render,
        tmp_path,
        {
            "0043": item("deferred", "W5"),
            "0042": item("deferred", "W1", added=True),
            "0041": item("landed"),
        },
    )

    assert lines[1:3] == ["settled: 0041", "deferred: 0042, 0043"]


def test_added_items_are_listed_with_their_state(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {
            "0041": item("landed", added=True),
            "0042": item("deferred", "W5", added=True),
            "0043": item("needs-user", "W3", added=True, needs_user="Which?"),
            "0044": item("running", "W6"),
        },
    )

    assert lines[1:] == [
        "0043: W3 needs-user; needs you: Which?",
        "0044: W6 running",
        "settled: 0041",
        "deferred: 0042",
        "added: 0041 (landed), 0042 (deferred), 0043 (needs-user)",
    ]


def test_what_finished_since_the_last_report_is_listed(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {"0042": item("running", "W6")},
        reporting={"last_report_at": LAST_REPORT},
        events=[
            (EARLY, "0042", "W4 done: review approved"),
            (LATE, "0042", "W5 done: research written"),
            (LATE, "0042", 'set status = "running"'),
        ],
    )

    assert lines[2:] == ["  since last report: W5 done: research written"]


def test_waits_say_who_can_unblock_them(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {"0042": item("blocked", "W13")},
        waits={
            "w1": {
                "item": "0042",
                "waits_for": "the next release",
                "unblocker": "the release manager",
                "user_action": "nothing yet",
                "expected": "2026-03-10",
            }
        },
    )

    assert lines[-2:] == [
        "waits:",
        "  w1 (0042): the next release; unblock: the release manager;"
        " you can: nothing yet; expected: 2026-03-10",
    ]


def test_an_unchanged_summary_is_not_printed_again(render, tmp_path, capsys):
    run_dir = make_run(tmp_path, {"0042": item("running", "W6")})
    render.main([str(run_dir), "--if-changed"])
    capsys.readouterr()

    render.main([str(run_dir), "--if-changed"])

    assert capsys.readouterr().out == ""


def test_a_changed_summary_is_printed(render, tmp_path, capsys):
    run_dir = make_run(tmp_path, {"0042": item("running", "W6")})
    render.main([str(run_dir), "--if-changed"])
    capsys.readouterr()
    state = json.loads((run_dir / "state.json").read_text())
    state["items"]["0042"]["status"] = "blocked"
    (run_dir / "state.json").write_text(json.dumps(state))

    render.main([str(run_dir), "--if-changed"])

    assert capsys.readouterr().out.startswith(
        "run-1: halted (1 blocked: 0042)\n"
    )


def test_an_events_line_without_three_fields_is_skipped(
    render, tmp_path, capsys
):
    run_dir = make_run(tmp_path, {"0042": item("running", "W6")})
    with (run_dir / "events.log").open("a") as log:
        log.write("a stray\tline\n")

    render.main([str(run_dir)])

    assert capsys.readouterr().out.startswith("run-1: moving\n")


def test_the_board_groups_items_by_status(render, tmp_path):
    run_dir = make_run(
        tmp_path,
        {
            "0042": item("running", "W6", title="<script>"),
            "0043": item("landed"),
        },
    )
    board = tmp_path / "board.html"

    render.main([str(run_dir), "--board", str(board)])

    page = board.read_text()
    assert "&lt;script&gt;" in page
    assert "<script>" not in page
    assert page.index("running") < page.index("0042")
    assert page.index("landed") < page.index("0043")


def test_the_board_shows_deferred_items_in_their_own_column(render, tmp_path):
    run_dir = make_run(tmp_path, {"0042": item("deferred", "W5")})

    page = render.board(render.load_run(run_dir))

    assert "<h2>deferred</h2><ul><li><b>0042</b>" in page


def wait_on(name=None):
    return {"waits_for": "a release", **({"item": name} if name else {})}


def test_every_item_is_shown_by_its_work_item(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {
            "new-1": item("blocked", "W5", work_item="PP-1201", order=1),
            "new-2": item(
                "running",
                "L7",
                work_item="PP-1202",
                order=2,
                pr=17,
                checks="failing: lint",
            ),
            "new-3": item("landed", work_item="PP-1203"),
            "new-4": item("deferred", "W5", work_item="PP-1204", added=True),
        },
        waits={"w1": wait_on("new-1")},
        reporting={"last_report_at": LAST_REPORT},
        events=[(LATE, "new-2", "L1 done: raised")],
    )

    assert lines == [
        "run-1: slow (1 blocked: PP-1201; 1 with failing checks: PP-1202)",
        "PP-1201: W5 blocked",
        "PP-1202: L7 running, PR #17 checks failing: lint",
        "  since last report: L1 done: raised",
        "settled: PP-1203",
        "deferred: PP-1204",
        "added: PP-1204 (deferred)",
        "waits:",
        "  w1 (PP-1201): a release; unblock: ?; you can: nothing;"
        " expected: unknown",
    ]


def test_the_board_shows_an_item_by_its_work_item(render, tmp_path):
    items = {"new-1": item("running", "W5", work_item="PP-1201")}

    page = render.board(render.load_run(make_run(tmp_path, items)))

    assert "<b>PP-1201</b>" in page
    assert "new-1" not in page


def test_a_numeric_work_item_is_shown_in_groups_and_waits(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {"new-1": item("landed", work_item=1235)},
        waits={"w1": wait_on("new-1")},
    )

    assert "settled: 1235" in lines
    assert lines[-1].startswith("  w1 (1235): ")


def test_an_item_without_a_work_item_is_shown_by_its_key(render, tmp_path):
    lines = summary(
        render,
        tmp_path,
        {"new-1": item("blocked", "W1")},
        waits={"w1": wait_on("new-1")},
    )

    assert lines[:2] == [
        "run-1: halted (1 blocked: new-1)",
        "new-1: W1 blocked",
    ]
    assert lines[-1].startswith("  w1 (new-1): ")


@pytest.mark.parametrize(
    ("name", "shown"), [(None, "run"), ("PP-0900", "PP-0900")]
)
def test_a_wait_without_a_recorded_item_shows_the_name_it_holds(
    render, tmp_path, name, shown
):
    lines = summary(
        render,
        tmp_path,
        {"new-1": item("running", "W5", work_item="PP-1201")},
        waits={"w1": wait_on(name)},
    )

    assert lines[-1].startswith(f"  w1 ({shown}): ")


def test_a_run_with_only_held_items_left_is_halted(render, run_state, tmp_path):
    run = render.load_run(
        make_run(
            tmp_path,
            {
                "0042": item("ready", "W9.1", on_hold="deferral"),
                "0043": item("ready", "W9.1", on_hold="unstacking"),
            },
        )
    )

    assert run_state.plan_tick(run.state, LATE) == [
        "held 0042 deferral",
        "held 0043 unstacking",
    ]
    assert render.summarise(run) == [
        "run-1: halted (2 on hold: 0042, 0043)",
        "0042: W9.1 ready; on hold: deferral",
        "0043: W9.1 ready; on hold: unstacking",
    ]


@pytest.mark.parametrize(
    "items",
    [
        {"0042": item("running", "W5", on_hold="deferral")},
        {
            "0042": item("ready", "W5", on_hold="deferral"),
            "0043": item("ready", "W5"),
        },
    ],
    ids=["held-step-still-runs", "another-item-is-ready"],
)
def test_a_run_that_moves_beside_a_hold_is_slow(render, tmp_path, items):
    lines = summary(render, tmp_path, items)

    assert lines[0] == "run-1: slow (1 on hold: 0042)"


@pytest.mark.parametrize(
    ("status", "hold"), [("deferred", "take-back"), ("landed", "deferral")]
)
def test_a_closed_item_on_hold_keeps_the_run_open(
    render, tmp_path, status, hold
):
    lines = summary(render, tmp_path, {"0042": item(status, on_hold=hold)})

    assert lines[:2] == [
        "run-1: halted (1 on hold: 0042)",
        f"0042: - {status}; on hold: {hold}",
    ]


@pytest.mark.parametrize("status", ["running", "blocked", "deferred"])
def test_a_decision_the_coordinator_asked_for_needs_the_user(
    render, tmp_path, status
):
    items = {
        "0042": item(status, "W5", open_decision="Wait or defer?"),
        "0043": item("running", "W5"),
    }

    lines = summary(render, tmp_path, items)

    assert lines[0].startswith("run-1: slow (1 needs you: 0042")
    assert f"0042: W5 {status}; needs you: Wait or defer?" in lines


def test_an_open_decision_about_the_run_is_shown(render, tmp_path):
    run_dir = make_run(tmp_path, {"0042": item("running", "W5")})
    state = json.loads((run_dir / "state.json").read_text())
    state["open_decision"] = "Raise the budget?"

    lines = render.summarise(render.Run(state, []))

    assert lines[:2] == [
        "run-1: slow (the run needs you)",
        "run needs you: Raise the budget?",
    ]


def test_a_run_open_only_for_its_own_decision_is_not_finished(render):
    state = {"run_id": "run-1", "items": {}, "open_decision": "Close it?"}

    lines = render.summarise(render.Run(state, []))

    assert lines[0] == "run-1: halted (the run needs you)"


def test_an_open_live_session_needs_the_user(render, tmp_path):
    record = item("paused", "W3", paused_for="live session")

    lines = summary(render, tmp_path, {"0042": record})

    assert lines[0] == "run-1: halted (1 needs you: 0042)"


def test_an_ended_live_session_needs_nothing(render, tmp_path):
    record = item("running", "W4", paused_for="live session")

    assert summary(render, tmp_path, {"0042": record})[0] == "run-1: moving"


def test_an_item_whose_dependency_was_deferred_is_stuck(render, tmp_path):
    items = {
        "0042": item("deferred", "W5"),
        "0043": item("ready", "W5", depends_on=["0042"]),
    }

    assert summary(render, tmp_path, items)[0] == (
        "run-1: halted (1 stuck: 0043)"
    )


def test_an_item_that_waits_for_a_halted_one_does_not_move(render, tmp_path):
    items = {
        "0042": item("paused", "W9.1", needs_user="Go on?"),
        "0043": item("ready", "W5", depends_on=["0042"]),
    }

    assert summary(render, tmp_path, items)[0] == (
        "run-1: halted (1 needs you: 0042)"
    )


def test_a_landed_item_with_a_step_left_keeps_the_run_moving(render, tmp_path):
    record = item("landed", "W13")

    assert summary(render, tmp_path, {"0042": record})[0] == "run-1: moving"


def test_items_that_wait_for_each_other_do_not_move(render, tmp_path):
    items = {
        "0042": item("ready", "W5", depends_on=["0043"]),
        "0043": item("ready", "W5", depends_on=["0042"]),
    }

    assert summary(render, tmp_path, items)[0] == (
        "run-1: halted (no item can start)"
    )


def test_a_pull_request_kept_from_its_watch_does_not_move(render, tmp_path):
    record = item("ready", "L7", open_decision="Defer it?")

    assert summary(render, tmp_path, {"0042": record})[0] == (
        "run-1: halted (1 needs you: 0042)"
    )


def test_both_questions_about_an_item_are_shown(render, tmp_path):
    items = {
        "0042": item(
            "needs-user", "W5", needs_user="Which?", open_decision="Defer it?"
        )
    }

    lines = summary(render, tmp_path, items)

    assert lines[1] == "0042: W5 needs-user; needs you: Which?; Defer it?"


@pytest.mark.parametrize(
    "record",
    [
        item("running", "W5", needs_user="Which?"),
        item("needs-user", "W5", needs_user="Which?", on_hold="deferral"),
        item("deferred", "W5", needs_user="Which?", on_hold="take-back"),
        item("deferred", "W5", needs_user="Which?"),
        item("paused", "W1.1", needs_user="Which?", on_hold="deferral"),
    ],
    ids=[
        "answered",
        "answered-by-its-deferral",
        "taken-back",
        "deferred",
        "go-ahead-overtaken-by-its-deferral",
    ],
)
def test_a_question_that_waits_for_no_answer_is_not_shown(
    render, tmp_path, record
):
    page = render.board(render.load_run(make_run(tmp_path, {"0042": record})))

    assert "Which?" not in page
    assert "need you" not in page
    assert "needs you" not in page


@pytest.mark.parametrize("step", ["W1", "W1.1", "W2"])
def test_a_question_the_deferral_needs_answered_is_shown(
    render, tmp_path, step
):
    record = item("needs-user", step, needs_user="Which?", on_hold="deferral")

    lines = summary(render, tmp_path, {"0042": record})

    assert lines[0] == "run-1: halted (1 needs you: 0042; 1 on hold: 0042)"
    assert "needs you: Which?" in lines[1]


def test_a_question_on_a_failed_item_is_still_shown(render, tmp_path):
    record = item("failed", "W5", needs_user="Answer it or defer it?")

    lines = summary(render, tmp_path, {"0042": record})

    assert lines[1] == "0042: W5 failed; needs you: Answer it or defer it?"


def test_a_settled_item_with_an_undecided_proposal_keeps_the_run_open(
    render, tmp_path
):
    record = item("done", proposals={"W9.1": "/run/a.md", "W5": "/run/b.md"})

    lines = summary(render, tmp_path, {"0042": record})

    assert lines[:2] == [
        "run-1: halted (1 needs you: 0042)",
        "0042: - done; needs you: items proposed at W5, W9.1",
    ]


def test_a_settled_item_with_unrecorded_split_items_keeps_the_run_open(
    render, tmp_path
):
    record = item("landed", split_off="/run/items/0042/split-off")

    lines = summary(render, tmp_path, {"0042": record})

    assert lines[0] == "run-1: halted (1 with items to record: 0042)"
