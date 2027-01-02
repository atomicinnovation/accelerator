import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

AT = "2026-03-04T05:06:07+00:00"
LATER = "2026-03-05T00:00:00+00:00"
COMMIT = "a" * 40
APPROVAL = {"commit": COMMIT, "seen": COMMIT, "at": AT}


@pytest.fixture
def run_state(script):
    return script("run_state")


@pytest.fixture
def run_dir(tmp_path, run_state):
    directory = tmp_path / "orchestration" / "run-1"
    run_state.initialise(directory, "run-1", AT)
    return directory


def write_items(run_dir, items):
    state = state_of(run_dir) | {"items": items}
    (run_dir / "state.json").write_text(json.dumps(state))


def state_of(run_dir):
    return json.loads((run_dir / "state.json").read_text())


def events_of(run_dir):
    return (run_dir / "events.log").read_text().splitlines()


def item(status="ready", step="W5", **fields):
    return {"status": status, "next": step, **fields}


def test_a_new_run_ignores_every_orchestration_run(run_dir):
    assert (run_dir.parent / ".gitignore").read_text() == "*\n"


def test_a_new_run_starts_with_an_empty_register(run_dir):
    assert state_of(run_dir) == {
        "run_id": "run-1",
        "started_at": AT,
        "settings": {},
        "items": {},
        "waits": {},
        "ticks": 0,
    }


def test_a_run_is_never_initialised_twice(run_dir, run_state):
    with pytest.raises(FileExistsError):
        run_state.initialise(run_dir, "run-1", AT)


def test_setting_a_value_creates_the_path_to_it(run_dir, run_state):
    run_state.update(run_dir, "items/0042/status", "ready", AT)

    assert state_of(run_dir)["items"]["0042"] == {"status": "ready"}


def test_setting_a_value_records_the_change(run_dir, run_state):
    run_state.update(run_dir, "items/0042/status", "ready", AT)

    assert events_of(run_dir) == [f'{AT}\t0042\tset status = "ready"']


def test_setting_an_unchanged_value_records_nothing(run_dir, run_state):
    run_state.update(run_dir, "items/0042/status", "ready", AT)

    assert not run_state.update(run_dir, "items/0042/status", "ready", AT)
    assert len(events_of(run_dir)) == 1


def test_changes_outside_items_are_recorded_against_the_run(run_dir, run_state):
    run_state.update(run_dir, "settings/level", 2, AT, by="coordinator")

    assert events_of(run_dir) == [f"{AT}\trun\tset settings/level = 2"]


def settings_copy_of(run_dir):
    return json.loads((run_dir / "settings.lock.json").read_text())


def test_a_new_run_records_a_copy_of_its_settings(run_dir):
    assert settings_copy_of(run_dir) == {}


def test_only_the_coordinator_changes_a_setting(run_dir, run_state):
    with pytest.raises(PermissionError):
        run_state.update(run_dir, "settings/hard_limits", [], AT)

    assert state_of(run_dir)["settings"] == {}
    assert events_of(run_dir) == []


def test_only_the_coordinator_removes_a_setting(run_dir, run_state):
    run_state.update(
        run_dir, "settings/merge_method", "squash", AT, by="coordinator"
    )

    with pytest.raises(PermissionError):
        run_state.remove(run_dir, "settings/merge_method", AT)

    assert state_of(run_dir)["settings"] == {"merge_method": "squash"}


def test_a_coordinator_setting_is_recorded_in_the_copy(run_dir, run_state):
    run_state.update(
        run_dir, "settings/merge_method", "squash", AT, by="coordinator"
    )

    assert settings_copy_of(run_dir) == {"merge_method": "squash"}


def test_a_coordinator_removal_is_recorded_in_the_copy(run_dir, run_state):
    run_state.update(
        run_dir, "settings/merge_method", "squash", AT, by="coordinator"
    )

    run_state.remove(run_dir, "settings/merge_method", AT, by="coordinator")

    assert settings_copy_of(run_dir) == {}


def tamper(run_dir, settings):
    state = state_of(run_dir)
    state["settings"] = settings
    (run_dir / "state.json").write_text(json.dumps(state))


def test_the_coordinator_accepts_a_changed_setting_by_setting_it(
    run_dir, run_state
):
    tamper(run_dir, {"merge_method": "squash"})

    run_state.update(
        run_dir, "settings/merge_method", "squash", AT, by="coordinator"
    )

    assert settings_copy_of(run_dir) == {"merge_method": "squash"}


def test_a_tick_halts_on_settings_that_differ_from_the_copy(run_dir, run_state):
    run_state.update(
        run_dir, "settings/hard_limits", ["no deploys"], AT, by="coordinator"
    )
    run_state.update(run_dir, "items/0042", item(), AT)
    tamper(run_dir, {"hard_limits": [], "merge_authority": True})

    lines = run_state.tick(run_dir, AT)

    assert lines == [
        "halt settings-changed settings/hard_limits settings/merge_authority"
    ]
    assert state_of(run_dir)["ticks"] == 0


def at_their_watches(run_dir):
    watched = item(status="running", step="L7", pr=12)
    items = {
        "a": watched | {"approved": True},
        "b": watched | {"approved": APPROVAL},
        "c": watched,
    }
    write_items(run_dir, items)
    return items


def test_a_tick_replaces_an_approval_that_names_no_commit(run_dir, run_state):
    items = at_their_watches(run_dir)

    run_state.tick(run_dir, AT)

    replaced = {"approved": "an approval that named no commit"}
    assert state_of(run_dir)["items"] == items | {"a": items["a"] | replaced}


def test_a_halted_tick_leaves_every_approval_as_it_is(run_dir, run_state):
    items = at_their_watches(run_dir)
    tamper(run_dir, {"merge_authority": True})

    run_state.tick(run_dir, AT)

    assert state_of(run_dir)["items"] == items


def test_a_tick_names_each_nested_setting_that_changed(run_dir, run_state):
    run_state.update(
        run_dir,
        "settings/parallelism",
        {"items": 1, "reviews": 2},
        AT,
        by="coordinator",
    )
    tamper(run_dir, {"parallelism": {"items": 4, "reviews": 2}})

    assert run_state.tick(run_dir, AT) == [
        "halt settings-changed settings/parallelism/items"
    ]


def test_a_setting_on_the_command_line_names_the_coordinator(
    run_dir, run_state
):
    run_state.main(
        [
            "set",
            str(run_dir),
            "settings/merge_method",
            "squash",
            "--as",
            "coordinator",
            "--at",
            AT,
        ]
    )

    assert state_of(run_dir)["settings"] == {"merge_method": "squash"}


def test_a_setting_on_the_command_line_without_the_coordinator_is_refused(
    run_dir, run_state, capsys
):
    with pytest.raises(SystemExit):
        run_state.main(["set", str(run_dir), "settings/merge_method", "squash"])

    assert "coordinator" in capsys.readouterr().err
    assert state_of(run_dir)["settings"] == {}


def test_a_removal_on_the_command_line_names_the_coordinator(
    run_dir, run_state
):
    run_state.update(
        run_dir, "settings/merge_method", "squash", AT, by="coordinator"
    )

    run_state.main(
        ["unset", str(run_dir), "settings/merge_method", "--as", "coordinator"]
    )

    assert state_of(run_dir)["settings"] == {}


def test_removing_a_value_records_the_removal(run_dir, run_state):
    run_state.update(
        run_dir, "waits/w1", {"item": "0042"}, AT, by="coordinator"
    )

    run_state.remove(run_dir, "waits/w1", AT, by="coordinator")

    assert state_of(run_dir)["waits"] == {}
    assert events_of(run_dir)[-1] == f"{AT}\trun\tremoved waits/w1"


def test_several_values_are_removed_in_one_change(run_dir, run_state):
    record = item(status="ready", on_hold="take-back", deferral_pr=31)
    run_state.update(run_dir, "items/a", record, AT)

    run_state.main(
        [
            "unset",
            str(run_dir),
            "items/a/deferral_pr",
            "items/a/on_hold",
            "--at",
            AT,
        ]
    )

    assert state_of(run_dir)["items"]["a"] == item(status="ready")
    assert events_of(run_dir)[-2:] == [
        f"{AT}\trun\tremoved items/a/deferral_pr",
        f"{AT}\trun\tremoved items/a/on_hold",
    ]


def test_several_values_are_removed_only_when_each_removal_is_allowed(
    run_dir, run_state
):
    run_state.update(run_dir, "items/a", item(on_hold="deferral"), AT)

    with pytest.raises(PermissionError):
        run_state.remove(run_dir, ["items/a/on_hold", "waits/w1"], AT)

    assert state_of(run_dir)["items"]["a"]["on_hold"] == "deferral"


def test_a_value_is_read_by_its_path(run_dir, run_state):
    run_state.update(run_dir, "items/0042", item(), AT)

    assert run_state.read(run_dir, "items/0042/next") == "W5"


def test_an_event_is_appended_with_its_subject(run_dir, run_state):
    run_state.record_event(run_dir, "0042", "W6 done: plan written", AT)

    assert events_of(run_dir) == [f"{AT}\t0042\tW6 done: plan written"]


def test_an_event_cannot_add_a_line_of_its_own(run_dir, run_state):
    run_state.record_event(run_dir, "0042\tx", "done\n2026\t0043\tlanded", AT)

    assert events_of(run_dir) == [f"{AT}\t0042 x\tdone 2026 0043 landed"]


def test_a_held_lock_is_waited_for_then_reported(run_dir, run_state):
    with run_state.locked(run_dir, 1), pytest.raises(TimeoutError):
        run_state.update(
            run_dir, "items/0042/status", "ready", AT, patience=0.05
        )


def test_an_item_is_amended_only_under_the_lock(run_dir, run_state):
    run_state.update(run_dir, "items/a", item(), AT)
    before = state_of(run_dir)

    with run_state.locked(run_dir, 1), pytest.raises(TimeoutError):
        run_state.amend_item(
            run_dir, "a", lambda each: each | {"pr": 17}, AT, patience=0.05
        )

    assert state_of(run_dir) == before


def test_a_lock_ends_with_the_process_that_held_it(run_dir, run_state):
    holder = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os, pathlib, sys\n"
            "from run_state import locked\n"
            "locked(pathlib.Path(sys.argv[1]), 1).__enter__()\n"
            "os.kill(os.getpid(), 9)\n",
            str(run_dir),
        ],
        env=os.environ | {"PYTHONPATH": str(Path(run_state.__file__).parent)},
        check=False,
    )
    assert holder.returncode == -9

    run_state.update(run_dir, "items/a", item(), AT, patience=0.05)

    assert "a" in state_of(run_dir)["items"]


APPROVALS_BY_HAND = [APPROVAL, True, "yes", None]


@pytest.mark.parametrize("by", [None, "coordinator"])
@pytest.mark.parametrize("value", APPROVALS_BY_HAND)
def test_no_approval_is_written_by_hand(run_dir, run_state, value, by):
    run_state.update(run_dir, "items/a", item(), AT)
    before = state_of(run_dir)

    for path, written in [
        ("items/a/approved", value),
        ("items/a", item(approved=value)),
        ("items", {"a": item(approved=value)}),
    ]:
        with pytest.raises(PermissionError, match=r"approval\.py give"):
            run_state.update(run_dir, path, written, AT, by=by)

    assert state_of(run_dir) == before


def test_no_part_of_an_approval_is_changed_by_hand(run_dir, run_state):
    write_items(run_dir, {"a": item(approved=APPROVAL)})
    before = state_of(run_dir)

    with pytest.raises(PermissionError):
        run_state.update(run_dir, "items/a/approved/commit", "b" * 40, AT)

    assert state_of(run_dir) == before


def test_an_approval_can_be_ended_and_left_alone_by_hand(run_dir, run_state):
    write_items(run_dir, {"a": item(approved=APPROVAL)})

    run_state.update(run_dir, "items/a", item("running", approved=APPROVAL), AT)
    run_state.update(run_dir, "items/a", item(approved=False), AT)

    assert state_of(run_dir)["items"]["a"] == item(approved=False)


def test_only_the_coordinator_changes_the_level_of_an_item(run_dir, run_state):
    run_state.update(run_dir, "items/a", item(level=3), AT, by="coordinator")

    for path, value in [
        ("items/a/level", 1),
        ("items/a", item(level=1)),
        ("items/a", item()),
    ]:
        with pytest.raises(PermissionError, match="--as coordinator"):
            run_state.update(run_dir, path, value, AT)
    with pytest.raises(PermissionError, match="--as coordinator"):
        run_state.remove(run_dir, "items/a/level", AT)

    run_state.update(run_dir, "items/a/level", 1, AT, by="coordinator")
    assert state_of(run_dir)["items"]["a"]["level"] == 1


INVOLVEMENT = {"parallelism": {"items": 2}, "involvement": {"run": 2}}


def tick(run_state, items, settings=None, waits=None, now=AT):
    state = {
        "items": items,
        "settings": INVOLVEMENT if settings is None else settings,
        "waits": waits or {},
    }
    return run_state.plan_tick(state, now)


def test_ready_items_are_dispatched_in_their_agreed_order(run_state):
    items = {
        "b": item(order=2),
        "a": item(order=1),
        "c": item(order=3),
    }

    assert tick(run_state, items) == [
        "dispatch a W5",
        "dispatch b W5",
    ]


def test_running_items_use_up_the_parallelism_budget(run_state):
    items = {"a": item(status="running"), "b": item()}

    assert tick(run_state, items, {"parallelism": {"items": 1}}) == []


def test_the_budget_defaults_to_one_item(run_state):
    items = {"a": item(), "b": item()}

    assert tick(run_state, items, settings={}) == ["dispatch a W5"]


def test_an_item_waits_for_its_dependencies_to_land(run_state):
    items = {
        "a": item(status="running", step="W9.1"),
        "b": item(depends_on=["a"]),
    }

    assert tick(run_state, items) == []


def test_preparing_a_work_item_does_not_wait_for_dependencies(run_state):
    items = {
        "a": item(status="running", step="W9.1"),
        "b": item(step="W4", depends_on=["a"]),
    }

    assert tick(run_state, items) == ["dispatch b W4"]


@pytest.mark.parametrize("step", ["W1", "W1.1", "W2", "W3", "W4"])
def test_no_preparation_step_waits_for_dependencies(run_state, step):
    items = {
        "a": item(status="running", step="W9.1"),
        "b": item(step=step, depends_on=["a"]),
    }

    assert tick(run_state, items) == [f"dispatch b {step}"]


@pytest.mark.parametrize("step", ["W0", "W1.2", "W4.1"])
def test_a_step_outside_preparation_waits_for_dependencies(run_state, step):
    items = {
        "a": item(status="running", step="W9.1"),
        "b": item(step=step, depends_on=["a"]),
    }

    assert tick(run_state, items) == []


def test_a_landed_dependency_releases_its_dependants(run_state):
    items = {"a": item(status="landed", step=None), "b": item(depends_on=["a"])}

    assert tick(run_state, items) == ["dispatch b W5"]


def test_a_stacked_item_needs_only_its_base_pull_request(run_state):
    items = {
        "a": item(status="running", step="L7", pr=12),
        "b": item(depends_on=["a"], stacked_on="a"),
    }

    assert tick(run_state, items) == ["dispatch b W5"]


def test_a_dependency_outside_the_run_does_not_hold_an_item(run_state):
    items = {"b": item(depends_on=["elsewhere"])}

    assert tick(run_state, items) == ["dispatch b W5"]


def test_a_stacked_item_is_watched_only_once_its_base_lands(run_state):
    items = {
        "a": item(status="running", step="L7", pr=12),
        "b": item(step="L7", depends_on=["a"], stacked_on="a", pr=13),
    }

    assert tick(run_state, items) == []


def test_landing_steps_wait_for_dependencies(run_state):
    items = {
        "a": item(status="running", step="W9.1"),
        "b": item(step="L3", depends_on=["a"]),
    }

    assert tick(run_state, items) == []


def test_a_landed_item_runs_its_post_merge_steps(run_state):
    assert tick(run_state, {"a": item(status="landed", step="W13")}) == [
        "dispatch a W13"
    ]


def test_an_item_at_its_watch_is_watched_rather_than_dispatched(run_state):
    assert tick(run_state, {"a": item(step="L7", pr=12)}) == ["watch a"]


@pytest.mark.parametrize(
    ("settings", "fields"),
    [
        ({"involvement": {"run": 3}}, {}),
        ({"involvement": {"run": 2, "items": {"a": 5}}}, {}),
        ({"involvement": {"run": 2}}, {"level": 4}),
        ({"involvement": {"run": 1}, "pr_review": True}, {}),
        ({}, {}),
    ],
    ids=["run-level", "item-setting", "item-record", "review", "no-level"],
)
def test_an_unapproved_pull_request_is_put_to_the_user_before_its_watch(
    run_state, settings, fields
):
    items = {"a": item(step="L7", pr=12, **fields)}

    assert tick(run_state, items, settings) == ["approval a"]


@pytest.mark.parametrize(
    "approved",
    [
        False,
        None,
        True,
        "true",
        "",
        COMMIT,
        {"commit": COMMIT, "seen": COMMIT},
        APPROVAL | {"at": "yesterday"},
        APPROVAL | {"at": 5},
        APPROVAL | {"commit": COMMIT[:7]},
        {"commit": COMMIT, "at": AT},
    ],
    ids=[
        "false",
        "null",
        "true",
        "text",
        "empty",
        "bare-commit",
        "no-time",
        "text-for-a-time",
        "number-for-a-time",
        "short-commit",
        "commit-not-seen",
    ],
)
def test_only_a_recorded_approval_lets_a_pull_request_be_watched(
    run_state, approved
):
    items = {"a": item(step="L7", pr=12, level=3, approved=approved)}

    assert tick(run_state, items) == ["approval a"]


@pytest.mark.parametrize(
    "fields",
    [{"level": 3, "approved": APPROVAL}, {"level": 2}, {"level": 1}],
    ids=["approved", "level-2", "level-1"],
)
def test_a_pull_request_that_needs_no_further_approval_is_watched(
    run_state, fields
):
    items = {"a": item(step="L7", pr=12, **fields)}

    assert tick(run_state, items) == ["watch a"]


def test_asking_for_an_approval_takes_no_place_in_the_budget(run_state):
    items = {
        "a": item(status="running"),
        "b": item(step="L7", pr=12, level=3),
    }

    assert tick(run_state, items, {"parallelism": {"items": 1}}) == [
        "approval b"
    ]


@pytest.mark.parametrize(
    "base",
    [item("landed", None), item("done", None), item("running", "W13")],
    ids=["landed", "done", "merged-and-not-yet-landed"],
)
def test_an_item_at_its_watch_is_first_moved_off_a_merged_base(run_state, base):
    items = {
        "a": base,
        "b": item(step="L7", stacked_on="a", pr=13, level=3),
    }

    assert tick(run_state, items) == ["dispatch b update"]


@pytest.mark.parametrize("stage", ["update", "repair"])
def test_an_item_at_a_landing_stage_is_dispatched_to_it(run_state, stage):
    assert tick(run_state, {"a": item(step=stage, pr=12)}) == [
        f"dispatch a {stage}"
    ]


NOT_DUE_FOR_B = {"item": "b", "trigger": {"at": LATER}}


def test_items_that_are_not_ready_are_not_dispatched(run_state):
    items = {
        "a": item(status="needs-user"),
        "b": item(status="blocked"),
    }

    assert tick(run_state, items, waits={"w1": NOT_DUE_FOR_B}) == []


def test_a_deferred_item_does_not_release_its_dependants(run_state):
    items = {"a": item(status="deferred"), "b": item(depends_on=["a"])}

    assert tick(run_state, items) == ["stuck b"]


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "blocked"},
        {"status": "failed"},
        {"step": None},
        {"depends_on": ["a"]},
        {"stacked_on": "a"},
        {"step": "L7", "level": 2, "depends_on": [], "stacked_on": "a"},
    ],
    ids=[
        "no-wait",
        "failed",
        "no-step",
        "dependent",
        "stacked",
        "half-replanned",
    ],
)
def test_an_item_that_nothing_moves_is_reported(run_state, fields):
    items = {"a": item(status="deferred", pr=12), "b": item(**fields)}

    assert tick(run_state, items) == ["stuck b"]


@pytest.mark.parametrize(
    "known",
    [
        {"open_decision": "Re-plan it?"},
        {"on_hold": "unstacking"},
        {"step": "W4"},
        {"status": "needs-user"},
    ],
    ids=["asked", "held", "preparation", "question"],
)
def test_an_item_that_something_moves_is_not_called_stuck(run_state, known):
    items = {"a": item(status="deferred"), "b": item(depends_on=["a"], **known)}

    assert "stuck b" not in tick(run_state, items)


def test_an_open_decision_keeps_its_pull_request_from_the_watch(run_state):
    items = {
        "a": item(
            step="L7", pr=12, approved=APPROVAL, open_decision="Defer it?"
        )
    }

    assert tick(run_state, items) == []


@pytest.mark.parametrize("depends_on", [[], ["a"]])
def test_an_item_waits_for_its_base_whether_or_not_it_lists_it(
    run_state, depends_on
):
    items = {
        "a": item(status="running", step="W9.1"),
        "b": item(depends_on=depends_on, stacked_on="a"),
    }

    assert tick(run_state, items) == []


def test_a_pull_request_of_an_unstacked_dependency_releases_nothing(run_state):
    items = {
        "a": item(status="running", step="L7", pr=12),
        "b": item(depends_on=["a"]),
    }

    assert tick(run_state, items) == []


def test_an_approval_leaves_its_place_in_the_budget_to_the_next_item(
    run_state,
):
    items = {
        "a": item(step="L7", pr=12, level=3, order=1),
        "b": item(order=2),
    }

    assert tick(run_state, items, {"parallelism": {"items": 1}}) == [
        "approval a",
        "dispatch b W5",
    ]


def test_an_approved_pull_request_is_watched_in_a_run_with_reviews(run_state):
    settings = {"involvement": {"run": 1}, "pr_review": True}
    items = {"a": item(step="L7", pr=12, approved=APPROVAL)}

    assert tick(run_state, items, settings) == ["watch a"]


def test_a_dependant_of_a_deferred_item_may_still_be_prepared(run_state):
    items = {
        "a": item(status="deferred"),
        "b": item(step="W4", depends_on=["a"]),
    }

    assert tick(run_state, items) == ["dispatch b W4"]


@pytest.mark.parametrize("step", ["W5", "L7"])
def test_a_deferred_item_is_neither_dispatched_nor_watched(run_state, step):
    assert tick(run_state, {"a": item(status="deferred", step=step)}) == []


def test_a_done_item_runs_nothing(run_state):
    assert tick(run_state, {"a": item(status="done", step="W14")}) == []


@pytest.mark.parametrize("step", ["W13", "W14"])
def test_a_landed_item_is_dispatched_at_each_post_landing_step(run_state, step):
    assert tick(run_state, {"a": item(status="landed", step=step)}) == [
        f"dispatch a {step}"
    ]


def test_an_added_item_is_dispatched_once_its_dependencies_settle(run_state):
    added = item(added=True, depends_on=["a"])

    assert tick(run_state, {"a": item(status="running"), "b": added}) == []
    assert tick(run_state, {"a": item(status="done"), "b": added}) == [
        "dispatch b W5"
    ]


@pytest.mark.parametrize("status", ["running", "deferred"])
@pytest.mark.parametrize("step", ["W13", "W14"])
def test_a_landed_item_goes_on_whatever_became_of_its_dependency(
    run_state, step, status
):
    items = {
        "a": item(status=status, step="W9.1"),
        "b": item(status="landed", step=step, depends_on=["a"]),
    }

    assert tick(run_state, items) == [f"dispatch b {step}"]


def test_an_item_is_recorded_as_added_and_then_deferred(run_dir, run_state):
    record = json.dumps(item(added=True))

    run_state.main(["set", str(run_dir), "items/new-1", record, "--at", AT])
    run_state.main(
        ["set", str(run_dir), "items/new-1/status", "deferred", "--at", AT]
    )

    assert state_of(run_dir)["items"]["new-1"] == item(
        status="deferred", added=True
    )


WAIT_TRIGGERS = [{"at": AT}, {"condition": "the release is published"}]


@pytest.mark.parametrize(
    ("trigger", "line"), zip(WAIT_TRIGGERS, ["due w1", "check w1"], strict=True)
)
@pytest.mark.parametrize(
    "waiting",
    [{"item": "a"}, {"item": "elsewhere"}, {}],
    ids=["landed-item", "item-without-a-record", "no-item"],
)
def test_a_wait_on_an_item_that_is_not_deferred_is_reported(
    run_state, waiting, trigger, line
):
    items = {"a": item(status="landed", step=None)}
    waits = {"w1": {**waiting, "trigger": trigger}}

    assert tick(run_state, items, waits=waits) == [line]


def test_an_item_stacked_on_a_deferred_base_is_held(run_state):
    items = {
        "a": item(status="deferred", step="L7", pr=12),
        "b": item(depends_on=["a"], stacked_on="a"),
    }

    assert tick(run_state, items) == ["stuck b"]


def test_a_stacked_item_waits_for_a_dependency_that_is_not_its_base(run_state):
    items = {
        "a": item(status="running", step="L7", pr=12),
        "c": item(status="running", step="L7", pr=14),
        "b": item(depends_on=["a", "c"], stacked_on="a"),
    }

    assert tick(run_state, items, {"parallelism": {"items": 3}}) == []


@pytest.mark.parametrize("trigger", WAIT_TRIGGERS)
def test_a_wait_on_a_deferred_item_is_silent(run_state, trigger):
    items = {"a": item(status="deferred")}
    waits = {"w1": {"item": "a", "trigger": trigger}}

    assert tick(run_state, items, waits=waits) == []


@pytest.mark.parametrize("step", ["W5", "W12", "L7"])
def test_a_landed_item_runs_nothing_but_its_post_landing_steps(run_state, step):
    assert tick(run_state, {"a": item(status="landed", step=step)}) == []


@pytest.mark.parametrize("step", ["W5", "L7"])
def test_an_item_on_hold_is_neither_dispatched_nor_watched(run_state, step):
    lines = tick(run_state, {"a": item(step=step, on_hold="deferral")})

    assert not [
        line for line in lines if line.startswith(("dispatch", "watch"))
    ]


@pytest.mark.parametrize("step", ["W13", "W14"])
def test_a_landed_item_on_hold_is_not_dispatched(run_state, step):
    items = {"a": item(status="landed", step=step, on_hold="deferral")}

    assert tick(run_state, items) == ["held a deferral"]


def test_each_item_on_hold_is_reported_even_without_budget(run_state):
    items = {
        "a": item(status="running", order=1),
        "b": item(order=3, on_hold="unstacking"),
        "c": item(status="running", order=2, on_hold="deferral"),
    }

    assert tick(run_state, items) == ["held c deferral", "held b unstacking"]


def test_items_on_hold_are_reported_after_the_dispatches(run_state):
    items = {"a": item(order=1, on_hold="deferral"), "b": item(order=2)}

    assert tick(run_state, items) == ["dispatch b W5", "held a deferral"]


@pytest.mark.parametrize(
    ("work_item", "dependency"),
    [("PP-1200", "PP-1200"), (1235, "1235"), (1235, 1235)],
)
def test_a_dependency_named_by_its_work_item_holds_its_dependant(
    run_state, work_item, dependency
):
    items = {
        "new-1": item(status="running", work_item=work_item),
        "b": item(depends_on=[dependency]),
    }

    assert tick(run_state, items) == []


def test_a_base_named_by_its_work_item_releases_the_item_stacked_on_it(
    run_state,
):
    items = {
        "new-1": item(status="running", step="L7", pr=12, work_item="PP-1200"),
        "b": item(depends_on=["new-1"], stacked_on="PP-1200"),
    }

    assert tick(run_state, items) == ["dispatch b W5"]


@pytest.mark.parametrize("trigger", WAIT_TRIGGERS)
def test_a_wait_on_a_deferred_item_named_by_its_work_item_is_silent(
    run_state, trigger
):
    items = {"new-1": item(status="deferred", work_item="PP-1200")}
    waits = {"w1": {"item": "PP-1200", "trigger": trigger}}

    assert tick(run_state, items, waits=waits) == []


def test_a_new_tracker_key_leaves_an_item_under_its_record_key(
    run_dir, run_state
):
    items = {
        "new-1": item(status="landed", step=None, work_item="draft-8nw3ds"),
        "b": item(depends_on=["new-1"]),
    }
    waits = {"w1": {"item": "new-1", "trigger": {"at": AT}}}
    run_state.update(run_dir, "items", items, AT)
    run_state.update(run_dir, "waits", waits, AT, by="coordinator")

    run_state.update(run_dir, "items/new-1/work_item", "PP-1200", AT)

    state = state_of(run_dir)
    assert list(state["items"]) == ["new-1", "b"]
    assert run_state.plan_tick(state, AT) == ["dispatch b W5", "due w1"]
    assert events_of(run_dir)[-1] == (f'{AT}\tnew-1\tset work_item = "PP-1200"')


def test_a_wait_whose_date_has_passed_is_due(run_state):
    waits = {"w1": {"trigger": {"at": AT}}}

    assert tick(run_state, {}, waits=waits, now=LATER) == ["due w1"]


def test_a_wait_whose_date_is_ahead_is_quiet(run_state):
    waits = {"w1": {"trigger": {"at": LATER}}}

    assert tick(run_state, {}, waits=waits, now=AT) == []


def test_a_wait_on_a_condition_is_checked_every_tick(run_state):
    waits = {"w1": {"trigger": {"condition": "the release is published"}}}

    assert tick(run_state, {}, waits=waits) == ["check w1"]


def test_a_tick_is_counted(run_dir, run_state, capsys):
    run_state.main(["tick", str(run_dir), "--as", "coordinator", "--at", AT])

    assert state_of(run_dir)["ticks"] == 1
    assert capsys.readouterr().out == "tick 1\n"


def test_runs_are_listed_newest_first(tmp_path, run_state, capsys):
    root = tmp_path / "orchestration"
    run_state.initialise(root / "older", "older", AT)
    run_state.initialise(root / "newer", "newer", LATER)

    run_state.main(["runs", str(root)])

    assert capsys.readouterr().out == f"newer\t{LATER}\nolder\t{AT}\n"


def test_values_are_given_as_json_on_the_command_line(run_dir, run_state):
    run_state.main(["set", str(run_dir), "items/0042/pr", "17", "--at", AT])

    assert state_of(run_dir)["items"]["0042"]["pr"] == 17


def test_a_value_that_is_not_json_is_taken_as_text(run_dir, run_state):
    run_state.main(["set", str(run_dir), "items/0042/next", "W6", "--at", AT])

    assert state_of(run_dir)["items"]["0042"]["next"] == "W6"


def test_a_read_prints_compact_json(run_dir, run_state, capsys):
    run_state.update(run_dir, "items/0042", item(), AT)

    run_state.main(["get", str(run_dir), "items/0042"])

    assert capsys.readouterr().out == ('{"status":"ready","next":"W5"}\n')


def journal_tick(run_state, journal, settings=None, now=LATER):
    state = {
        "started_at": "2026-03-01T00:00:00+00:00",
        "items": {},
        "settings": settings or {},
        "waits": {},
        "journal": journal,
    }
    return run_state.plan_tick(state, now)


def test_a_young_run_keeps_its_journal_pull_request_open(run_state):
    journal = {"pr": 9}

    assert (
        journal_tick(run_state, journal, now="2026-03-02T23:00:00+00:00") == []
    )


def test_a_run_past_two_days_rolls_its_journal_over(run_state):
    assert journal_tick(
        run_state, {"pr": 9}, now="2026-03-03T00:00:00+00:00"
    ) == ["journal-rollover"]


def test_a_journal_merged_within_the_day_is_not_rolled_over(run_state):
    journal = {"pr": 10, "last_merged_at": "2026-03-04T12:00:00+00:00"}

    assert journal_tick(run_state, journal, now=LATER) == []


def test_a_journal_merged_a_day_ago_rolls_over_again(run_state):
    journal = {"pr": 10, "last_merged_at": "2026-03-04T00:00:00+00:00"}

    assert journal_tick(run_state, journal, now=LATER) == ["journal-rollover"]


def test_the_rollover_intervals_are_settings(run_state):
    settings = {
        "journal": {"rollover_after_hours": 1, "rollover_every_hours": 1}
    }

    assert journal_tick(
        run_state, {"pr": 9}, settings, now="2026-03-01T01:00:00+00:00"
    ) == ["journal-rollover"]


def test_a_journal_without_a_pull_request_is_not_rolled_over(run_state):
    assert journal_tick(run_state, {}, now=LATER) == []


def test_a_tick_adds_one_to_the_hand_over_weight(run_dir, run_state):
    run_state.tick(run_dir, AT)

    assert state_of(run_dir)["handover_weight"] == 1


def test_each_discussion_round_weighs_five_ticks(run_dir, run_state):
    run_state.tick(run_dir, AT, discussion_rounds=2)

    assert state_of(run_dir)["handover_weight"] == 11


def test_a_hand_over_is_due_at_forty_ticks_of_weight(run_dir, run_state):
    run_state.update(run_dir, "handover_weight", 39, AT, by="coordinator")

    assert "hand-over-due" in run_state.tick(run_dir, AT)


def test_a_hand_over_is_not_due_below_its_threshold(run_dir, run_state):
    assert "hand-over-due" not in run_state.tick(run_dir, AT)


def test_the_hand_over_weights_are_settings(run_dir, run_state):
    run_state.update(
        run_dir,
        "settings/handover",
        {"ticks": 3, "discussion_weight": 1},
        AT,
        by="coordinator",
    )

    assert "hand-over-due" in run_state.tick(run_dir, AT, discussion_rounds=2)


def test_discussion_rounds_are_given_on_the_command_line(run_dir, run_state):
    run_state.main(
        [
            "tick",
            str(run_dir),
            "--discussion-rounds",
            "1",
            "--as",
            "coordinator",
            "--at",
            AT,
        ]
    )

    assert state_of(run_dir)["handover_weight"] == 6


def test_claiming_a_run_records_the_coordinating_session(run_dir, run_state):
    run_state.update(run_dir, "handover_weight", 30, AT, by="coordinator")

    run_state.main(
        [
            "claim",
            str(run_dir),
            "--session",
            "s-1",
            "--as",
            "coordinator",
            "--at",
            AT,
        ]
    )

    state = state_of(run_dir)
    assert state["coordinator_session_id"] == "s-1"
    assert state["handover_weight"] == 0


def test_a_claim_takes_the_session_from_the_environment(
    run_dir, run_state, monkeypatch
):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "s-env")

    run_state.main(["claim", str(run_dir), "--as", "coordinator", "--at", AT])

    assert state_of(run_dir)["coordinator_session_id"] == "s-env"


@pytest.mark.parametrize(
    "path",
    [
        "coordinator_session_id",
        "run_id",
        "started_at",
        "closed_at",
        "ticks",
        "handover_weight",
        "journal/pr",
        "waits/w1",
        "reporting/last_report_at",
    ],
)
def test_only_the_coordinator_changes_the_run_record(run_dir, run_state, path):
    before = state_of(run_dir)

    with pytest.raises(PermissionError):
        run_state.update(run_dir, path, "s-2", AT)

    assert state_of(run_dir) == before
    assert events_of(run_dir) == []


def test_only_the_coordinator_removes_from_the_run_record(run_dir, run_state):
    run_state.update(run_dir, "waits/w1", {}, AT, by="coordinator")

    with pytest.raises(PermissionError):
        run_state.remove(run_dir, "waits/w1", AT)

    assert state_of(run_dir)["waits"] == {"w1": {}}


def test_the_coordinator_changes_the_run_record(run_dir, run_state):
    run_state.update(run_dir, "journal/pr", 9, AT, by="coordinator")

    assert state_of(run_dir)["journal"] == {"pr": 9}


def test_a_run_record_change_on_the_command_line_needs_the_coordinator(
    run_dir, run_state, capsys
):
    with pytest.raises(SystemExit):
        run_state.main(["set", str(run_dir), "coordinator_session_id", "s-2"])

    assert "coordinator" in capsys.readouterr().err
    assert "coordinator_session_id" not in state_of(run_dir)


@pytest.mark.parametrize(
    "command",
    [["claim", "--session", "s-2"], ["tick"]],
    ids=["claim", "tick"],
)
def test_a_claim_or_a_tick_names_the_coordinator(
    run_dir, run_state, capsys, command
):
    name, *options = command
    with pytest.raises(SystemExit):
        run_state.main([name, str(run_dir), *options, "--at", AT])

    assert "coordinator" in capsys.readouterr().err
    state = state_of(run_dir)
    assert state["ticks"] == 0
    assert "coordinator_session_id" not in state


def record_items(run_state, run_dir, items, waits=None):
    run_state.update(run_dir, "items", items, AT)
    run_state.update(run_dir, "waits", waits or {}, AT, by="coordinator")


def continue_item(run_state, run_dir, key, *options):
    run_state.main(
        ["continue", str(run_dir), key, "--as", "coordinator", *options]
    )


def test_an_answered_item_continues_in_one_write(
    run_dir, run_state, monkeypatch
):
    record = item("paused", needs_user="Go on?", paused_for="live session")
    record_items(run_state, run_dir, {"a": record})
    writes = []
    monkeypatch.setattr(
        run_state,
        "_write",
        lambda _, state: writes.append(json.loads(json.dumps(state))),
    )

    continue_item(run_state, run_dir, "a")

    assert [state["items"]["a"] for state in writes] == [item("ready")]


def test_a_continued_item_records_each_change(run_dir, run_state):
    record_items(run_state, run_dir, {"a": item("paused", needs_user="Go on?")})

    continue_item(run_state, run_dir, "a", "--at", LATER)

    assert events_of(run_dir)[-2:] == [
        f'{LATER}\ta\tset status = "ready"',
        f"{LATER}\trun\tremoved items/a/needs_user",
    ]


@pytest.mark.parametrize("named", ["new-1", "PP-1200"])
def test_an_item_with_a_standing_wait_continues_blocked(
    run_dir, run_state, named
):
    items = {"new-1": item("paused", work_item="PP-1200")}
    record_items(run_state, run_dir, items, {"w1": {"item": named}})

    continue_item(run_state, run_dir, "new-1")

    assert state_of(run_dir)["items"]["new-1"]["status"] == "blocked"


@pytest.mark.parametrize(
    ("waits", "status"),
    [
        ({"w1": {"item": "a"}}, "ready"),
        ({"w1": {"item": "a"}, "w2": {"item": "a"}}, "blocked"),
        ({"w1": {"item": "a"}, "w2": {"item": "b"}}, "ready"),
    ],
    ids=["only-wait", "another-wait", "another-items-wait"],
)
def test_a_released_wait_no_longer_holds_its_item(
    run_dir, run_state, waits, status
):
    record_items(run_state, run_dir, {"a": item("blocked")}, waits)

    continue_item(run_state, run_dir, "a", "--released", "w1")

    assert state_of(run_dir)["items"]["a"]["status"] == status
    assert state_of(run_dir)["waits"] == waits


@pytest.mark.parametrize("step", ["W1", "W1.1"])
def test_an_item_is_created_and_synced_before_its_waits_hold_it(
    run_dir, run_state, step
):
    items = {"new-1": item("blocked", step)}
    record_items(run_state, run_dir, items, {"w1": {"item": "new-1"}})

    continue_item(run_state, run_dir, "new-1")

    assert state_of(run_dir)["items"]["new-1"]["status"] == "ready"


def test_an_item_with_no_next_step_continues_to_done(run_dir, run_state):
    record_items(run_state, run_dir, {"a": item("paused", None)})

    continue_item(run_state, run_dir, "a")

    assert state_of(run_dir)["items"]["a"]["status"] == "done"


def test_a_deferred_item_continues_when_the_user_takes_it_back(
    run_dir, run_state
):
    record_items(run_state, run_dir, {"a": item("deferred")})

    continue_item(run_state, run_dir, "a")

    assert state_of(run_dir)["items"]["a"]["status"] == "ready"


@pytest.mark.parametrize("status", ["running", "landed", "done"])
def test_an_item_that_runs_or_has_landed_is_not_continued(
    run_dir, run_state, capsys, status
):
    record_items(run_state, run_dir, {"a": item(status)})

    with pytest.raises(SystemExit):
        continue_item(run_state, run_dir, "a")

    assert f"a is {status}" in capsys.readouterr().err
    assert state_of(run_dir)["items"]["a"] == item(status)


def test_an_unknown_item_is_not_continued(run_dir, run_state, capsys):
    record_items(run_state, run_dir, {"new-1": item("paused")})

    with pytest.raises(SystemExit):
        continue_item(run_state, run_dir, "PP-1")

    assert "PP-1" in capsys.readouterr().err


def test_only_the_coordinator_continues_an_item(run_dir, run_state, capsys):
    record_items(run_state, run_dir, {"a": item("paused")})

    with pytest.raises(SystemExit):
        run_state.main(["continue", str(run_dir), "a"])

    assert "coordinator" in capsys.readouterr().err
    assert state_of(run_dir)["items"]["a"] == item("paused")


def test_several_values_are_set_in_one_write(run_dir, run_state, monkeypatch):
    record_items(run_state, run_dir, {"a": item("running", "W8")})
    writes = []
    write = run_state._write
    monkeypatch.setattr(
        run_state,
        "_write",
        lambda directory, state: (writes.append(1), write(directory, state)),
    )

    run_state.main(
        [
            "set",
            str(run_dir),
            "items/a/next",
            "W9.1",
            "items/a/status",
            "paused",
            "--at",
            LATER,
        ]
    )

    assert len(writes) == 1
    assert state_of(run_dir)["items"]["a"] == item("paused", "W9.1")
    assert events_of(run_dir)[-2:] == [
        f'{LATER}\ta\tset next = "W9.1"',
        f'{LATER}\ta\tset status = "paused"',
    ]


def test_a_path_without_its_value_changes_nothing(run_dir, run_state, capsys):
    before = state_of(run_dir)

    with pytest.raises(SystemExit):
        run_state.main(["set", str(run_dir), "items/a/next", "W5", "items/b"])

    assert "items/b" in capsys.readouterr().err
    assert state_of(run_dir) == before


def test_several_values_are_set_only_when_each_change_is_allowed(
    run_dir, run_state
):
    before = state_of(run_dir)

    with pytest.raises(SystemExit):
        run_state.main(
            ["set", str(run_dir), "items/a/next", "W5", "settings/scope", "all"]
        )

    assert state_of(run_dir) == before


def test_an_item_is_amended_in_one_change_and_each_field_is_logged(
    run_dir, run_state
):
    before = item(old=1)
    run_state.update(run_dir, "items/a", before, AT)

    def amend(record):
        del record["old"]
        return record | {"status": "paused", "new": {"b": 2}}

    amended = run_state.amend_item(run_dir, "a", amend, LATER)

    after = {"status": "paused", "next": "W5", "new": {"b": 2}}
    assert state_of(run_dir)["items"]["a"] == after
    assert amended == (before, after)
    assert events_of(run_dir)[1:] == [
        f'{LATER}\ta\tset status = "paused"',
        f'{LATER}\ta\tset new = {{"b":2}}',
        f"{LATER}\trun\tremoved items/a/old",
    ]


def test_an_amendment_that_changes_nothing_records_nothing(run_dir, run_state):
    run_state.update(run_dir, "items/a", item(), AT)

    run_state.amend_item(run_dir, "a", dict, LATER)

    assert len(events_of(run_dir)) == 1


def test_an_amendment_that_is_refused_leaves_the_item_as_it_was(
    run_dir, run_state
):
    run_state.update(run_dir, "items/a", item(), AT)

    def refuse(record):
        record["status"] = "paused"
        raise PermissionError

    with pytest.raises(PermissionError):
        run_state.amend_item(run_dir, "a", refuse, LATER)

    assert state_of(run_dir)["items"]["a"] == item()


def test_only_an_item_of_the_run_is_amended(run_dir, run_state):
    with pytest.raises(run_state.UnknownItemError):
        run_state.amend_item(run_dir, "b", dict, AT)


USER_MERGE_OF_B = {"item": "b", "kind": "user-merge", "asked_at": AT}
AWAITS_ITS_MERGE = {"status": "blocked", "next": "L7", "pr": 2}


def land(run_state, run_dir, key="a", step="W13", *options):
    run_state.main(
        [
            *("landed", str(run_dir), key, "--next", step),
            *("--as", "coordinator", "--at", LATER, *options),
        ]
    )


@pytest.fixture
def landing(run_dir, run_state):
    def record(waits=None, **others):
        run_state.update(
            run_dir,
            "settings",
            {"involvement": {"run": 2}, "parallelism": {"items": 2}},
            AT,
            by="coordinator",
        )
        record_items(
            run_state,
            run_dir,
            {"a": item("running", "L7", pr=1), **others},
            {"w1": USER_MERGE_OF_B} if waits is None else waits,
        )

    return record


def watches(run_state, run_dir):
    return [
        line
        for line in run_state.tick(run_dir, LATER)
        if line.startswith("watch")
    ]


@pytest.mark.parametrize("step", ["W13", "W14"])
def test_a_landing_starts_the_watch_of_what_waits_for_the_users_merge(
    run_dir, run_state, landing, monkeypatch, step
):
    landing(b=AWAITS_ITS_MERGE)
    writes = []
    write = run_state._write

    def counted(*arguments):
        writes.append(arguments)
        write(*arguments)

    monkeypatch.setattr(run_state, "_write", counted)

    land(run_state, run_dir, step=step)

    assert len(writes) == 1
    assert state_of(run_dir)["items"] == {
        "a": item("landed", step, pr=1),
        "b": AWAITS_ITS_MERGE | {"status": "ready"},
    }
    assert state_of(run_dir)["waits"] == {"w1": USER_MERGE_OF_B}
    assert watches(run_state, run_dir) == ["watch b"]


def test_a_watch_started_again_takes_a_place_in_the_budget(
    run_dir, run_state, landing
):
    landing(
        b=AWAITS_ITS_MERGE,
        c=item("running", "W5"),
        d=item("running", "W5"),
    )

    land(run_state, run_dir)

    assert watches(run_state, run_dir) == []


@pytest.mark.parametrize(
    "stopped", [{"on_hold": "unstacking"}, {"open_decision": "Defer it?"}]
)
def test_a_landing_reaches_an_item_that_the_tick_still_holds_back(
    run_dir, run_state, landing, stopped
):
    landing(b=AWAITS_ITS_MERGE | stopped)

    land(run_state, run_dir)

    assert state_of(run_dir)["items"]["b"]["status"] == "ready"
    assert watches(run_state, run_dir) == []


@pytest.mark.parametrize(
    ("other", "waits"),
    [
        (AWAITS_ITS_MERGE | {"merge_as_it_stands": True}, None),
        (AWAITS_ITS_MERGE, {"w1": {"item": "b"}}),
        (AWAITS_ITS_MERGE, {"w1": USER_MERGE_OF_B, "w2": {"item": "b"}}),
        (item("running", "W5"), None),
        (item("deferred", "L7"), None),
    ],
    ids=["as-it-stands", "another-wait", "both", "another-step", "deferred"],
)
def test_a_landing_leaves_every_other_item_alone(
    run_dir, run_state, landing, other, waits
):
    landing(waits, b=other)

    land(run_state, run_dir)

    assert state_of(run_dir)["items"]["b"] == other


def test_an_item_whose_watch_runs_at_a_landing_is_checked_again(
    run_dir, run_state, landing
):
    watched = item("running", "L7", pr=2)
    landing(b=watched)

    land(run_state, run_dir)

    items = state_of(run_dir)["items"]
    assert items["b"] == watched | {"check_again": True}
    assert "check_again" not in items["a"]


def test_only_an_item_of_the_run_lands(run_dir, run_state, landing, capsys):
    landing(b=AWAITS_ITS_MERGE)
    before = state_of(run_dir)

    with pytest.raises(SystemExit):
        land(run_state, run_dir, key="PP-1")

    assert "PP-1" in capsys.readouterr().err
    assert state_of(run_dir) == before


@pytest.mark.parametrize("step", ["L7", "W12"])
def test_a_landing_leads_to_a_step_after_it(run_dir, run_state, landing, step):
    landing()

    with pytest.raises(SystemExit):
        land(run_state, run_dir, step=step)


def test_only_the_coordinator_records_a_landing(
    run_dir, run_state, landing, capsys
):
    landing()
    before = state_of(run_dir)

    with pytest.raises(SystemExit):
        run_state.main(["landed", str(run_dir), "a", "--next", "W13"])

    assert "coordinator" in capsys.readouterr().err
    assert state_of(run_dir) == before


def test_a_landing_that_cannot_be_written_changes_nothing(
    run_dir, run_state, landing
):
    landing(b=AWAITS_ITS_MERGE)
    before = state_of(run_dir)

    with run_state.locked(run_dir, 1), pytest.raises(TimeoutError):
        run_state.land_item(run_dir, "a", "W13", LATER, patience=0.01)

    assert state_of(run_dir) == before


def test_a_landing_waits_as_long_as_a_merge_may_take(
    run_dir, run_state, landing, monkeypatch
):
    landing()
    patience = []
    locked = run_state.locked

    def noted(directory, seconds):
        patience.append(seconds)
        return locked(directory, seconds)

    monkeypatch.setattr(run_state, "locked", noted)

    land(run_state, run_dir)

    assert patience == [run_state.PATIENCE_WITH_A_MERGE]


@pytest.mark.parametrize("status", ["blocked", "deferred", "paused"])
@pytest.mark.parametrize(
    ("waits", "expected"),
    [
        ({"w1": USER_MERGE_OF_B}, "ready"),
        ({"w1": USER_MERGE_OF_B, "w2": {"item": "b"}}, "blocked"),
    ],
    ids=["user-merge", "another-wait"],
)
def test_a_wait_for_the_users_merge_holds_no_item_back_from_its_watch(
    run_dir, run_state, landing, status, waits, expected
):
    landing(waits, b=AWAITS_ITS_MERGE | {"status": status})
    land(run_state, run_dir)

    if state_of(run_dir)["items"]["b"]["status"] != "ready":
        continue_item(run_state, run_dir, "b")

    assert state_of(run_dir)["items"]["b"]["status"] == expected
    assert watches(run_state, run_dir) == (
        ["watch b"] if expected == "ready" else []
    )


def test_a_wait_for_the_users_merge_holds_an_item_at_any_other_step(
    run_dir, run_state, landing
):
    landing(b=item("paused", "update"))

    continue_item(run_state, run_dir, "b")

    assert state_of(run_dir)["items"]["b"]["status"] == "blocked"


def test_an_item_that_continues_is_no_longer_merged_as_it_stands(
    run_dir, run_state, landing
):
    landing(b=AWAITS_ITS_MERGE | {"merge_as_it_stands": True})

    continue_item(run_state, run_dir, "b", "--released", "w1")

    assert state_of(run_dir)["items"]["b"] == (
        AWAITS_ITS_MERGE | {"status": "ready"}
    )
