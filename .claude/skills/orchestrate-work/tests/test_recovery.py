import json

import pytest

AT = "2026-03-04T05:06:07+00:00"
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
        run_state.update(run_dir, "items", items, AT)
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
    items = {"a": item("running", stage, pr=12, level=3, approved=True)}

    recovered, lines = recover(items)

    assert lines == [f"resume a {stage}"]
    assert run_state.plan_tick({"items": recovered}, AT) == []


@pytest.mark.parametrize(
    ("approval", "line"),
    [({"approved": True}, "watch a"), ({}, "approval a")],
    ids=["approved", "unapproved"],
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


@pytest.mark.parametrize("step", ["W5", "L7"])
def test_a_running_item_with_a_standing_wait_is_blocked(recover, step):
    recovered, lines = recover({"a": item("running", step)}, waits=WAIT_FOR_A)

    assert recovered["a"] == item("blocked", step)
    assert lines == []


@pytest.mark.parametrize("step", ["W1", "W1.1"])
def test_a_wait_does_not_stop_the_creation_or_sync_of_its_item(recover, step):
    items = {"a": item("running", step)}

    assert recover(items, waits=WAIT_FOR_A) == (items, [f"resume a {step}"])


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


@pytest.mark.parametrize("status", ["running", "blocked"])
def test_a_closed_pull_request_the_user_was_asked_about_is_not_watched(
    recover, status
):
    items = {"a": item(status, "L7", open_decision="Closed. Reopen or defer?")}

    recovered, lines = recover(items)

    assert recovered["a"]["status"] == "blocked"
    assert lines == ["ask a"]
