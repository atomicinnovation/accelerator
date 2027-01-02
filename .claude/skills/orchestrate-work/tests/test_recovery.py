import json

import pytest

AT = "2026-03-04T05:06:07+00:00"
COMMIT = "a" * 40
APPROVAL = {"commit": COMMIT, "seen": COMMIT, "at": AT}
WAIT_FOR_A = {"w1": {"item": "a"}}


@pytest.fixture
def run_state(script):
    return script("run_state")


@pytest.fixture
def run_dir(tmp_path, run_state):
    directory = tmp_path / "orchestration" / "run-1"
    run_state.initialise(directory, "run-1", AT)
    return directory


def item(status, step="W5", **fields):
    return {"status": status, "next": step, **fields}


@pytest.fixture
def recover(run_dir, run_state, capsys):
    def run(items, *options, waits=None):
        state = json.loads((run_dir / "state.json").read_text())
        (run_dir / "state.json").write_text(
            json.dumps(state | {"items": items})
        )
        run_state.update(run_dir, "waits", waits or {}, AT, by="coordinator")
        run_state.main(
            ["recover", str(run_dir), "--as", "coordinator", *options]
        )
        state = json.loads((run_dir / "state.json").read_text())
        return state["items"], capsys.readouterr().out.splitlines()

    return run


@pytest.mark.parametrize("stage", ["update", "repair", "W12"])
def test_an_interrupted_landing_stage_gets_an_agent_and_no_watch(
    recover, run_state, stage
):
    items = {"a": item("running", stage, pr=12, level=3, approved=APPROVAL)}

    recovered, lines = recover(items)

    assert lines == [f"resume a {stage}"]
    assert run_state.plan_tick({"items": recovered}, AT) == []


@pytest.mark.parametrize(
    ("approval", "line"),
    [
        ({"approved": APPROVAL}, "watch a"),
        ({"approved": True}, "approval a"),
        ({}, "approval a"),
    ],
    ids=["approved", "approved-without-a-commit", "unapproved"],
)
def test_an_interrupted_watch_goes_back_through_the_approval(
    recover, run_state, approval, line
):
    items = {"a": item("running", "L7", pr=12, level=3, **approval)}

    recovered, lines = recover(items)

    assert lines == []
    assert run_state.plan_tick({"items": recovered}, AT) == [line]


@pytest.mark.parametrize("step", ["W1", "W1.1", "W2", "W9.1", "W11"])
def test_an_interrupted_step_gets_an_agent(recover, step):
    items = {"a": item("running", step)}

    assert recover(items) == (items, [f"resume a {step}"])


@pytest.mark.parametrize("step", ["W13", "W14"])
@pytest.mark.parametrize("hold", [{}, {"on_hold": "deferral"}])
def test_an_item_whose_change_has_merged_is_landed(recover, step, hold):
    recovered, lines = recover({"a": item("running", step, **hold)})

    assert recovered["a"] == item("landed", step, **hold)
    assert lines == []


@pytest.mark.parametrize(
    ("steps", "following"),
    [
        ({}, "W13"),
        ({"steps": ["W12", "W13", "W14"]}, "W13"),
        ({"steps": ["W12", "W14"]}, "W14"),
    ],
)
def test_a_landed_item_goes_on_after_its_landing(recover, steps, following):
    recovered, _ = recover({"a": item("landed", "L7", **steps)})

    assert recovered["a"] == item("landed", following, **steps)


def test_a_landed_item_left_with_no_next_step_stays_so(recover):
    items = {"a": item("landed", None)}

    assert recover(items) == (items, [])


@pytest.mark.parametrize("step", ["W1", "W1.1", "W5", "update", "repair"])
def test_an_interrupted_step_gets_an_agent_beside_a_wait(recover, step):
    items = {"a": item("running", step)}

    assert recover(items, waits=WAIT_FOR_A) == (items, [f"resume a {step}"])


def test_an_interrupted_watch_starts_again_beside_a_wait(recover, run_state):
    items = {"a": item("running", "L7", pr=12, level=2)}

    recovered, lines = recover(items, waits=WAIT_FOR_A)

    assert lines == []
    assert run_state.plan_tick({"items": recovered}, AT) == ["watch a"]


def test_a_blocked_item_without_a_wait_is_checked_again(recover):
    items = {"a": item("blocked"), "b": item("blocked")}

    assert recover(items, waits=WAIT_FOR_A) == (items, ["recheck b"])


@pytest.mark.parametrize("status", ["needs-user", "paused"])
def test_an_item_that_waits_for_the_user_is_put_to_them_again(recover, status):
    items = {"a": item(status, needs_user="Go on?")}

    assert recover(items) == (items, ["ask a"])


@pytest.mark.parametrize("hold", [{}, {"on_hold": "deferral"}])
def test_a_live_session_is_left_to_the_user(recover, hold):
    items = {"a": item("paused", "W3", paused_for="live session", **hold)}

    assert recover(items) == (items, ["live-session a"])


def test_a_failed_item_whose_agent_is_lost_gets_another(recover):
    items = {"a": item("failed", "repair")}

    assert recover(items) == (items, ["resume a repair"])


def test_a_failed_item_the_user_was_asked_about_gets_no_agent(recover):
    items = {"a": item("failed", open_decision="Answer it or defer it?")}

    assert recover(items) == (items, ["ask a"])


@pytest.mark.parametrize("status", ["ready", "done", "deferred"])
def test_an_item_that_nothing_was_done_to_needs_no_recovery(recover, status):
    items = {"a": item(status)}

    assert recover(items) == (items, [])


@pytest.mark.parametrize("status", ["running", "ready", "deferred"])
def test_the_coordinators_own_question_is_asked_whatever_the_item_does(
    recover, status
):
    items = {"a": item(status, open_decision="Defer it?")}

    _, lines = recover(items)

    assert "ask a" in lines


def test_an_open_decision_about_the_run_is_asked_again(
    recover, run_dir, run_state
):
    run_state.update(
        run_dir, "open_decision", "Which level?", AT, by="coordinator"
    )

    assert recover({}) == ({}, ["ask run"])


@pytest.mark.parametrize("hold", ["deferral", "take-back"])
@pytest.mark.parametrize("step", ["W3", "W9.1", "W12", "update", "L7"])
def test_a_step_the_deferral_does_not_need_counts_as_returned(
    recover, hold, step
):
    recovered, lines = recover({"a": item("running", step, on_hold=hold)})

    assert recovered["a"] == item("ready", step, on_hold=hold)
    assert lines == []


@pytest.mark.parametrize("step", ["W1", "W1.1", "W2"])
@pytest.mark.parametrize("status", ["running", "failed"])
def test_a_step_the_deferral_needs_gets_an_agent(recover, step, status):
    items = {"a": item(status, step, on_hold="deferral")}

    assert recover(items) == (items, [f"resume a {step}"])


@pytest.mark.parametrize(
    "status", ["needs-user", "paused", "failed", "blocked"]
)
def test_a_deferral_answers_what_its_item_waited_for(recover, status):
    items = {"a": item(status, "W6", on_hold="deferral")}

    assert recover(items) == (items, [])


@pytest.mark.parametrize("step", ["W1", "W1.1", "W2"])
def test_a_question_the_deferral_needs_answered_is_asked(recover, step):
    items = {"a": item("needs-user", step, on_hold="deferral")}

    assert recover(items) == (items, ["ask a"])


def test_an_interrupted_step_of_an_item_to_unstack_gets_an_agent(recover):
    items = {"b": item("running", "W9.1", on_hold="unstacking")}

    assert recover(items) == (items, ["resume b W9.1"])


def test_unrecorded_items_and_unanswered_proposals_are_reported(recover):
    items = {
        "a": item("ready", "W3", split_off="/run/items/a/split-off"),
        "b": item("landed", None, proposals={"W9.1": "/run/b.md"}),
        "c": item(
            "deferred", split_off="/run/c", proposals={"W5": "/run/c.md"}
        ),
    }

    assert recover(items) == (
        items,
        ["split-off a", "proposals b", "split-off c", "proposals c"],
    )


def test_a_split_is_recorded_once_its_step_has_returned(recover):
    items = {"a": item("running", "W2", split_off="/run/items/a/split-off")}

    assert recover(items) == (items, ["resume a W2"])


def test_an_item_whose_agent_or_watch_still_runs_is_left_alone(recover):
    items = {
        "a": item("running", "W5", open_decision="Defer it?"),
        "b": item("running", "L7"),
        "c": item("running", "W5"),
    }

    assert recover(items, "--live", "a", "--live", "b") == (
        items,
        ["ask a", "resume c W5"],
    )


def test_a_recovery_repeats_without_a_further_change(recover, run_dir):
    items = {"a": item("running", "L7"), "b": item("landed", "L7")}
    recovered, _ = recover(items)

    assert recover(recovered) == (recovered, [])


def test_only_the_coordinator_recovers_a_run(run_dir, run_state, capsys):
    with pytest.raises(SystemExit):
        run_state.main(["recover", str(run_dir)])

    assert "coordinator" in capsys.readouterr().err


def test_a_watch_that_failed_by_itself_is_started_again(recover):
    recovered, lines = recover({"a": item("failed", "L7", pr=12)})

    assert recovered["a"] == item("ready", "L7", pr=12)
    assert lines == []


def test_a_running_item_with_no_step_left_is_done(recover):
    recovered, lines = recover({"a": item("running", None)})

    assert recovered["a"] == item("done", None)
    assert lines == []


def test_a_draft_blocked_by_the_tracker_is_checked_beside_its_other_wait(
    recover,
):
    items = {"a": item("blocked", "W1.1")}

    assert recover(items, waits=WAIT_FOR_A) == (items, ["recheck a"])


@pytest.mark.parametrize("status", ["ready", "deferred"])
def test_a_reason_for_a_pause_that_has_ended_is_no_live_session(
    recover, status
):
    items = {"a": item(status, paused_for="live session")}

    assert recover(items) == (items, [])


@pytest.mark.parametrize("status", ["running", "blocked", "failed"])
def test_a_pull_request_the_user_was_asked_about_is_not_watched(
    recover, run_state, status
):
    items = {
        "a": item(
            status, "L7", level=2, open_decision="Closed. Reopen or defer?"
        )
    }

    recovered, lines = recover(items)

    assert lines == ["ask a"]
    assert run_state.plan_tick({"items": recovered}, AT) == []


def test_a_failed_watch_the_user_was_asked_about_stays_failed(recover):
    items = {"a": item("failed", "L7", open_decision="It failed twice.")}

    assert recover(items) == (items, ["ask a"])


def test_a_landed_item_keeps_the_step_it_has_reached(recover):
    items = {"a": item("landed", "W14")}

    assert recover(items) == (items, [])


@pytest.mark.parametrize(
    ("status", "step"), [("running", "W3"), ("ready", "W2")]
)
def test_a_split_is_recorded_unless_its_own_step_still_runs(
    recover, status, step
):
    items = {"a": item(status, step, split_off="/run/items/a/split-off")}

    _, lines = recover(items)

    assert "split-off a" in lines


def test_a_go_ahead_never_holds_a_deferral_up(recover, run_state):
    items = {
        "a": item("paused", "W1.1", needs_user="Go on?", on_hold="deferral")
    }

    recovered, lines = recover(items)

    assert lines == []
    assert run_state.plan_tick({"items": recovered}, AT) == ["held a deferral"]


def test_a_question_beside_an_ended_live_session_is_asked(recover):
    items = {
        "a": item("needs-user", needs_user="Which?", paused_for="live session")
    }

    assert recover(items) == (items, ["ask a"])


def test_a_live_agent_of_an_unknown_item_is_refused(recover, run_dir, capsys):
    items = {"new-1": item("running", "L7", work_item="PP-1")}

    with pytest.raises(SystemExit):
        recover(items, "--live", "PP-1")

    assert "PP-1" in capsys.readouterr().err
    assert json.loads((run_dir / "state.json").read_text())["items"] == items


def test_a_recovery_corrects_every_record_in_one_write(
    recover, run_state, monkeypatch
):
    items = {"a": item("running", "L7"), "b": item("running", "W13")}
    write = run_state._write
    writes = []

    def counted(directory, state):
        writes.append(json.loads(json.dumps(state["items"])))
        write(directory, state)

    monkeypatch.setattr(run_state, "_write", counted)

    recovered, _ = recover(items)

    assert [written for written in writes if written != items] == [recovered]


def test_a_recovery_waits_for_a_step_that_is_writing(run_dir, run_state):
    with run_state.locked(run_dir, 1), pytest.raises(TimeoutError):
        run_state.recover(run_dir, AT, patience=0.05)


@pytest.mark.parametrize("status", ["ready", "running"])
def test_a_lapsed_approval_is_asked_for_after_a_recovery(
    recover, run_state, status
):
    lapsed = APPROVAL | {"head": "b" * 40, "reason": "another head"}
    items = {"a": item(status, "L7", pr=12, level=3, lapsed_approval=lapsed)}

    recovered, _ = recover(items)

    assert run_state.plan_tick({"items": recovered}, AT) == ["approval a"]


@pytest.mark.parametrize(
    ("asked", "lines"), [({}, ["ask a"]), ({"asked_at": AT}, [])]
)
def test_a_merge_that_nobody_asked_the_user_for_is_asked_for(
    recover, asked, lines
):
    items = {"a": item("blocked", "L7", pr=12)}
    waits = {"w1": {"item": "a", "kind": "user-merge", **asked}}

    assert recover(items, waits=waits) == (items, lines)


def test_a_watch_started_again_for_the_users_merge_starts_after_a_recovery(
    recover, run_state
):
    waits = {"w1": {"item": "a", "kind": "user-merge", "asked_at": AT}}

    recovered, lines = recover({"a": item("running", "L7", pr=12)}, waits=waits)

    assert lines == []
    settings = {"involvement": {"run": 2}}
    state = {"items": recovered, "waits": waits, "settings": settings}
    assert "watch a" in run_state.plan_tick(state, AT)
