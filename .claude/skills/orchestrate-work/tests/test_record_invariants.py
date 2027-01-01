"""What must hold for every record an item can have, whatever led to it."""

import importlib.util
import json
from itertools import product
from pathlib import Path

import pytest

AT = "2026-03-04T05:06:07+00:00"
RENDERER = (
    Path(__file__).resolve().parents[2]
    / "report-progress"
    / "scripts"
    / "render_progress.py"
)
STATUSES = (
    "ready",
    "running",
    "needs-user",
    "paused",
    "blocked",
    "failed",
    "landed",
    "done",
    "deferred",
)
STEPS = (
    None,
    "W1",
    "W1.1",
    "W2",
    "W3",
    "W5",
    "W9.1",
    "W12",
    "update",
    "repair",
    "L7",
    "W13",
    "W14",
)
HOLDS = (None, "deferral", "take-back", "unstacking")
COMMIT = "a" * 40
WITHOUT_FINGERPRINT = {"commit": COMMIT, "seen": COMMIT, "at": AT}
WITH_FINGERPRINT = WITHOUT_FINGERPRINT | {"diff": "f" * 64}
VALID_APPROVALS = (WITHOUT_FINGERPRINT, WITH_FINGERPRINT)
LAPSED = WITH_FINGERPRINT | {"head": "b" * 40, "reason": "another head"}
APPROVALS = (
    {},
    {"approved": WITHOUT_FINGERPRINT},
    {"approved": WITH_FINGERPRINT},
)
WITHOUT_A_VALID_APPROVAL = (
    {"lapsed_approval": LAPSED},
    {"approved": False},
    {"approved": True},
    {"approved": WITHOUT_FINGERPRINT | {"commit": COMMIT[:7]}},
)
DEMANDS_FOR_APPROVAL = (
    ({"involvement": {"run": 2}}, {}),
    ({"involvement": {"run": 3}}, {}),
    ({"involvement": {"run": 2}}, {"level": 3}),
    ({"involvement": {"run": 1}, "pr_review": True}, {}),
)
AN_APPROVAL_IS_REQUIRED = DEMANDS_FOR_APPROVAL[1]
BASES = (
    None,
    {"status": "running", "next": "W9.1"},
    {"status": "running", "next": "L7", "pr": 1},
    {"status": "ready", "next": "W9.1"},
    {"status": "paused", "next": "L7", "pr": 1, "needs_user": "Merge?"},
    {"status": "ready", "next": "L7", "pr": 1, "on_hold": "take-back"},
    {"status": "deferred", "next": "W5"},
    {"status": "deferred", "next": "L7", "pr": 1},
    {"status": "landed", "next": None, "pr": 1},
)
DEPENDENCIES = (
    {"depends_on": ["base"]},
    {"stacked_on": "base"},
    {"depends_on": ["base"], "stacked_on": "base"},
)


def present(**fields):
    return {name: value for name, value in fields.items() if value is not None}


def items_under_test():
    for status, step, hold, decision, session in product(
        STATUSES, STEPS, HOLDS, (None, "Defer it?"), (None, "live session")
    ):
        record = {"status": status, "next": step}
        record |= present(on_hold=hold, open_decision=decision)
        if status in {"needs-user", "paused"} and not session:
            record["needs_user"] = "Which one?"
        yield record | present(paused_for=session)


def approvals_of(record):
    if record["next"] != "L7":
        yield DEMANDS_FOR_APPROVAL[0]
        return
    for (settings, fields), approval in (
        *product(DEMANDS_FOR_APPROVAL, APPROVALS),
        *product([AN_APPROVAL_IS_REQUIRED], WITHOUT_A_VALID_APPROVAL),
    ):
        yield settings, fields | approval | {"pr": 2}


def neighbourhoods():
    for base, waiting in product(BASES, (False, True)):
        for relation in DEPENDENCIES if base else ({},):
            yield base, relation, waiting


def states():
    for record in items_under_test():
        for settings, approval in approvals_of(record):
            for base, relation, waiting in neighbourhoods():
                items = {"a": record | approval | relation}
                if base:
                    items["base"] = base
                yield {
                    "run_id": "run-1",
                    "items": items,
                    "settings": settings | {"parallelism": {"items": 9}},
                    "waits": {"w1": {"item": "a"}} if waiting else {},
                }


@pytest.fixture(scope="module")
def every_state():
    return list(states())


@pytest.fixture
def item_status(script):
    return script("item_status")


@pytest.fixture
def run_state(script):
    return script("run_state")


@pytest.fixture
def recovery(script):
    return script("recovery")


@pytest.fixture
def render():
    spec = importlib.util.spec_from_file_location("render_progress", RENDERER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lines_about_a(lines):
    return [line for line in lines if line.split()[1:2] == ["a"]]


def after_recovery(recovery, state):
    changes, lines = recovery.recovery_of(state, ())
    items = json.loads(json.dumps(state["items"]))
    for path, value in changes:
        _, key, field = path.split("/")
        items[key][field] = value
    return state | {"items": items}, lines


def is_open(record):
    return (
        record["status"] not in {"landed", "done", "deferred"}
        or (record["status"] == "landed" and record["next"] in {"W13", "W14"})
        or "on_hold" in record
        or "open_decision" in record
    )


def waits_in_the_register(state):
    return state["items"]["a"]["status"] == "blocked" and state["waits"]


def base_can_still_land(state):
    base = state["items"].get("base", {"status": "none"})
    return base["status"] in {"running", "ready", "paused"}


def approval_is_due(state):
    record = state["items"]["a"]
    settings = state["settings"]
    level = record.get("level", settings["involvement"]["run"])
    return record.get("approved") not in VALID_APPROVALS and (
        level >= 3 or settings.get("pr_review", False)
    )


def merge_must_wait(state):
    record = state["items"]["a"]
    return (
        "on_hold" in record
        or "open_decision" in record
        or record["next"] != "L7"
        or approval_is_due(state)
    )


def breaches(states, holds):
    return [state for state in states if not holds(state)][:3]


def test_after_a_restart_every_open_item_has_something_that_moves_it(
    recovery, run_state, every_state
):
    def holds(state):
        recovered, lines = after_recovery(recovery, state)
        if not is_open(recovered["items"]["a"]):
            return True
        lines += run_state.plan_tick(recovered, AT)
        return bool(
            lines_about_a(lines)
            or waits_in_the_register(recovered)
            or base_can_still_land(state)
        )

    assert breaches(every_state, holds) == []


def test_between_restarts_no_item_stops_without_a_line(run_state, every_state):
    def holds(state):
        record = state["items"]["a"]
        if "on_hold" not in record and (
            record["status"] in {"running", "needs-user", "paused"}
            or not is_open(record)
            or "open_decision" in record
            or base_can_still_land(state)
        ):
            return True
        return bool(
            lines_about_a(run_state.plan_tick(state, AT))
            or waits_in_the_register(state)
        )

    assert breaches(every_state, holds) == []


def test_a_step_that_was_running_at_a_restart_is_never_dropped(
    recovery, every_state
):
    def holds(state):
        record = state["items"]["a"]
        if (
            record["status"] != "running"
            or record["next"] in {None, "L7", "W13", "W14"}
            or record.get("on_hold") in {"deferral", "take-back"}
        ):
            return True
        _, lines = after_recovery(recovery, state)
        return f"resume a {record['next']}" in lines

    assert breaches(every_state, holds) == []


def test_no_watch_starts_while_the_merge_must_wait(run_state, every_state):
    def holds(state):
        lines = run_state.plan_tick(state, AT)
        base = state["items"].get("base", {"status": "landed"})
        return "watch a" not in lines or not (
            merge_must_wait(state)
            or state["items"]["a"]["status"] != "ready"
            or (base["status"] != "landed")
        )

    assert breaches(every_state, holds) == []


def test_a_running_watch_ends_as_soon_as_the_merge_must_wait(
    item_status, every_state
):
    def holds(state):
        record = state["items"]["a"]
        reason = item_status.what_ends_the_watch("a", record, state["settings"])
        must_end = record["status"] != "running" or merge_must_wait(state)
        return bool(reason) == must_end

    assert breaches(every_state, holds) == []


def test_a_watch_that_the_tick_asks_for_does_not_end_at_once(
    item_status, run_state, every_state
):
    def holds(state):
        if "watch a" not in run_state.plan_tick(state, AT):
            return True
        watched = state["items"]["a"] | {"status": "running"}
        return not item_status.what_ends_the_watch(
            "a", watched, state["settings"]
        )

    assert breaches(every_state, holds) == []


def test_no_item_gets_an_agent_and_a_dispatch(recovery, run_state, every_state):
    def holds(state):
        recovered, lines = after_recovery(recovery, state)
        ticked = lines_about_a(run_state.plan_tick(recovered, AT))
        started = {"dispatch", "watch", "approval"}
        return not (
            any(line.startswith("resume a") for line in lines)
            and any(line.split()[0] in started for line in ticked)
        )

    assert breaches(every_state, holds) == []


def test_a_second_recovery_changes_nothing(recovery, every_state):
    def holds(state):
        recovered, _ = after_recovery(recovery, state)
        return recovery.recovery_of(recovered, ())[0] == []

    assert breaches(every_state, holds) == []


def test_an_item_whose_agent_or_watch_lives_gets_no_other(
    recovery, every_state
):
    def holds(state):
        changes, lines = recovery.recovery_of(state, ("a",))
        changed = [path for path, _ in changes if path.startswith("items/a/")]
        return not changed and "resume" not in {
            line.split()[0] for line in lines_about_a(lines)
        }

    assert breaches(every_state, holds) == []


def test_no_step_after_preparation_starts_before_its_base_allows_it(
    run_state, every_state
):
    steps_that_wait = {"W5", "W9.1", "W12", "update", "repair", "L7"}

    def holds(state):
        record = state["items"]["a"]
        base = state["items"].get("base", {"status": "landed"})
        starts = {f"dispatch a {record['next']}", "watch a", "approval a"}
        if record["next"] not in steps_that_wait or not (
            starts & set(run_state.plan_tick(state, AT))
        ):
            return True
        builds_on_an_open_pull_request = (
            "stacked_on" in record
            and "pr" in base
            and base["status"] != "deferred"
            and record["next"] != "L7"
        )
        return base["status"] == "landed" or builds_on_an_open_pull_request

    assert breaches(every_state, holds) == []


def test_the_report_is_halted_exactly_when_nothing_runs_or_can_start(
    render, run_state, every_state
):
    def holds(state):
        flow = render.flow_state(render.Run(state, []))
        moves = any(
            item["status"] == "running" for item in state["items"].values()
        ) or any(
            line.split()[0] in {"dispatch", "watch", "approval"}
            for line in run_state.plan_tick(state, AT)
        )
        return flow == "finished" or flow.startswith("halted") != moves

    assert breaches(every_state, holds) == []


def test_the_report_names_an_item_that_nothing_moves(
    render, run_state, every_state
):
    def holds(state):
        if "stuck a" not in run_state.plan_tick(state, AT):
            return True
        flow = render.flow_state(render.Run(state, []))
        return any(
            f"{trouble}: a" in flow
            for trouble in ("1 stuck", "1 blocked", "1 failed")
        )

    assert breaches(every_state, holds) == []


def test_a_run_reported_as_finished_has_nothing_left_to_do(
    render, recovery, run_state, every_state
):
    def holds(state):
        record = state["items"]["a"]
        half_written = record["status"] == "landed" and record["next"] not in {
            None,
            "W13",
            "W14",
        }
        flow = render.flow_state(render.Run(state, []))
        if flow != "finished" or half_written:
            return True
        recovered, lines = after_recovery(recovery, state)
        lines += run_state.plan_tick(recovered, AT)
        return not [line for line in lines if line != "check w1"]

    assert breaches(every_state, holds) == []


def dropped_deferral(base, dependent):
    at_its_watch = {"status": "ready", "next": "L7", "pr": 1}
    return {
        "items": {"base": at_its_watch | base, "a": at_its_watch | dependent},
        "settings": {"involvement": {"run": 2}, "parallelism": {"items": 9}},
    }


@pytest.mark.parametrize(
    ("base", "dependent", "watched"),
    [
        (
            {"on_hold": "take-back"},
            {"stacked_on": "base", "on_hold": "unstacking"},
            [],
        ),
        (
            {"on_hold": "take-back"},
            {"depends_on": ["base"]},
            [],
        ),
        ({}, {"depends_on": ["base"]}, ["watch base"]),
    ],
    ids=["held", "unstacked", "taken-back"],
)
def test_a_dependent_is_never_watched_beside_an_item_taken_back(
    run_state, base, dependent, watched
):
    lines = run_state.plan_tick(dropped_deferral(base, dependent), AT)

    assert [line for line in lines if line.startswith("watch")] == watched


USER_MERGE = {"item": "a", "kind": "user-merge"}
OTHER_WAIT = {"item": "a"}
REGISTERS = {
    "none": [],
    "user-merge": [USER_MERGE],
    "another-wait": [OTHER_WAIT],
    "both": [USER_MERGE, OTHER_WAIT],
    "user-merge-of-another-item": [USER_MERGE | {"item": "b"}],
    "user-merge-by-its-work-item": [USER_MERGE | {"item": "PP-1"}],
}


def test_only_an_item_blocked_for_nothing_else_awaits_the_users_merge(
    item_status,
):
    waiting = []
    for status, step, as_it_stands, (name, waits) in product(
        STATUSES, STEPS, (False, True), REGISTERS.items()
    ):
        record = {"status": status, "next": step, "work_item": "PP-1"}
        if as_it_stands:
            record["merge_as_it_stands"] = True
        state = {
            "items": {"a": record, "b": {"status": "blocked", "next": "L7"}},
            "waits": {f"w{n}": wait for n, wait in enumerate(waits)},
        }
        if item_status.awaits_the_users_merge(record, state):
            waiting.append((status, step, as_it_stands, name))

    assert waiting == [
        ("blocked", "L7", False, "user-merge"),
        ("blocked", "L7", False, "user-merge-by-its-work-item"),
    ]
