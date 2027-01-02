#!/usr/bin/env python3
"""Read and change an orchestration run's state.json, one value at a time.

Usage:
  run_state.py init RUN_DIR [--at ISO]
  run_state.py get RUN_DIR [PATH]
  run_state.py set RUN_DIR PATH VALUE [PATH VALUE]... [--as coordinator]
                   [--at ISO]
  run_state.py unset RUN_DIR PATH... [--as coordinator] [--at ISO]
  run_state.py event RUN_DIR SUBJECT TEXT [--at ISO]
  run_state.py continue RUN_DIR KEY --as coordinator [--released WAIT]
                        [--at ISO]
  run_state.py landed RUN_DIR KEY --next STEP --as coordinator [--at ISO]
  run_state.py tick RUN_DIR --as coordinator [--discussion-rounds N]
                    [--at ISO]
  run_state.py recover RUN_DIR --as coordinator [--live KEY]... [--at ISO]
  run_state.py claim RUN_DIR --as coordinator [--session ID] [--at ISO]
  run_state.py runs ORCHESTRATION_DIR

PATH separates keys with `/`, as in `items/0042/status`. VALUE is JSON,
or plain text when it does not parse as JSON. Every change appends one
line to events.log; a change that leaves the value as it was is no change.
Several changes given to one set or unset are made in one write.

Only `false` can be set for items/KEY/approved: approval.py gives, moves and
withdraws an approval. A step changes only items/, and no item's level there;
everything else in the state file belongs to
the coordinator, which names itself with --as coordinator. Each change the
coordinator makes under settings/ is copied to settings.lock.json. A tick
whose settings differ from that copy halts the run and names the settings
that changed.

continue lets an item go on once its question, its checkpoint or its wait has
ended, in one write: it removes the question, and sets the item blocked while
a wait names it, done when it has no next step, and ready otherwise. A wait
given as --released does not count, none holds an item at W1 or W1.1, and a wait
for the user's merge does not hold an item back from a new watch.

landed records, in one write, that an item's pull request merged and that STEP
is next, and sets each item that waits for the user's merge ready for its watch
again, unless the user chose to merge it as it stands. An item whose watch runs
gets check_again, since that watch may have looked before the merge. landed
waits for a merge that holds the record.

recover puts right the records of a run whose agents and watches were lost,
except those of the items given as --live, and prints one line for each thing
left to do: resume KEY STEP, ask KEY (or run), recheck KEY, live-session KEY,
split-off KEY or proposals KEY.
"""

import argparse
import copy
import fcntl
import json
import os
import re
import sys
import tempfile
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timedelta
from itertools import batched
from pathlib import Path

from item_status import (
    POST_LANDING_STEPS,
    STEPS_NO_WAIT_STOPS,
    WATCH_STEP,
    awaits_approval,
    awaits_the_users_merge,
    has_a_post_landing_step,
    has_a_standing_wait,
    has_merged,
    in_agreed_order,
    is_being_watched,
    is_closed_for_this_run,
    is_deferred,
    is_released,
    is_settled,
    is_stuck,
    item_named,
    may_be_watched_again,
    waits_for_a_decision_before_its_watch,
)
from now import utc_now
from recovery import recovery_of

STATE = "state.json"
SETTINGS_COPY = "settings.lock.json"
COORDINATOR = "coordinator"
EVENTS = "events.log"
ONLY_FOR_THE_COORDINATOR = ("continue", "landed", "tick", "recover", "claim")
UPDATE_STAGE = "update"
NO_COMMIT = "an approval that named no commit"
ENDED_BY_CONTINUING = ("needs_user", "paused_for", "merge_as_it_stands")
MISSING = object()
PATIENCE_WITH_A_MERGE = 70.0
JOURNAL_ROLLOVER_AFTER_HOURS = 48
JOURNAL_ROLLOVER_EVERY_HOURS = 24
HANDOVER_TICKS = 40
DISCUSSION_WEIGHT = 5


class UnknownItemError(LookupError):
    pass


def initialise(run_dir: Path, run_id: str, started_at: str) -> None:
    if (run_dir / STATE).exists():
        raise FileExistsError(f"a run already exists at {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)
    ignore = run_dir.parent / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n")
    _write(
        run_dir,
        {
            "run_id": run_id,
            "started_at": started_at,
            "settings": {},
            "items": {},
            "waits": {},
            "ticks": 0,
        },
    )
    _record_settings_copy(run_dir, {})
    (run_dir / EVENTS).touch()


def read(run_dir: Path, path: str = "") -> object:
    value = _load(run_dir)
    for key in _keys(path):
        value = value[key]
    return value


def update(
    run_dir: Path,
    path: str,
    value: object,
    at: str,
    patience: float = 10,
    by: str | None = None,
) -> bool:
    return update_all(run_dir, {path: value}, at, patience, by)


def update_all(
    run_dir: Path,
    values: dict[str, object],
    at: str,
    patience: float = 10,
    by: str | None = None,
) -> bool:
    for path in values:
        _refuse_unless_coordinator(path, by)
    with locked(run_dir, patience):
        state = _load(run_dir)
        wanted = copy.deepcopy(state)
        for path, value in values.items():
            _put(wanted, path, value)
        _refuse_changes_of_what_the_user_decides(state, wanted, by)
        return _change(run_dir, state, values, at)


def _change(
    run_dir: Path, state: dict[str, object], values: dict[str, object], at: str
) -> bool:
    changed = [
        path for path, value in values.items() if _put(state, path, value)
    ]
    if any(_is_setting(path) for path in values):
        _record_settings_copy(run_dir, state["settings"])
    if not changed:
        return False
    _write(run_dir, state)
    for path in changed:
        subject, field = _subject_of(path)
        value = _compact(values[path])
        _append(run_dir, at, subject, f"set {field} = {value}")
    return True


def _put(state: dict[str, object], path: str, value: object) -> bool:
    *parents, last = _keys(path)
    container = state
    for key in parents:
        container = container.setdefault(key, {})
    unchanged = container.get(last, MISSING) == value
    container[last] = value
    return not unchanged


def remove(
    run_dir: Path,
    paths: str | Sequence[str],
    at: str,
    patience: float = 10,
    by: str | None = None,
) -> bool:
    paths = [paths] if isinstance(paths, str) else paths
    for path in paths:
        _refuse_unless_coordinator(path, by)
    with locked(run_dir, patience):
        state = _load(run_dir)
        before = copy.deepcopy(state)
        removed = [path for path in paths if _drop(state, path)]
        _refuse_changes_of_what_the_user_decides(before, state, by)
        if any(_is_setting(path) for path in paths):
            _record_settings_copy(run_dir, state["settings"])
        if not removed:
            return False
        _write(run_dir, state)
        for path in removed:
            _append(run_dir, at, "run", f"removed {path}")
        return True


def _drop(state: dict[str, object], path: str) -> bool:
    *parents, last = _keys(path)
    container = state
    for key in parents:
        container = container.get(key, {})
    return container.pop(last, MISSING) is not MISSING


def continue_item(
    run_dir: Path,
    key: str,
    at: str,
    released: str | None = None,
    patience: float = 10,
) -> None:
    with locked(run_dir, patience):
        state = _load(run_dir)
        _refuse_unknown_items([key], state)
        item = state["items"][key]
        if item["status"] == "running" or is_settled(item):
            raise PermissionError(
                f"{key} is {item['status']}: it cannot continue"
            )
        item["status"] = _status_when_continued(item, state, released)
        answered = [
            field
            for field in ENDED_BY_CONTINUING
            if item.pop(field, MISSING) != MISSING
        ]
        _write(run_dir, state)
        _append(run_dir, at, key, f"set status = {_compact(item['status'])}")
        for field in answered:
            _append(run_dir, at, "run", f"removed items/{key}/{field}")


def land_item(
    run_dir: Path,
    key: str,
    next_step: str,
    at: str,
    patience: float = PATIENCE_WITH_A_MERGE,
) -> None:
    with locked(run_dir, patience):
        state = _load(run_dir)
        _refuse_unknown_items([key], state)
        others = [
            (other, item)
            for other, item in in_agreed_order(state["items"])
            if other != key
        ]
        watched_again = {
            f"items/{other}/status": "ready"
            for other, item in others
            if awaits_the_users_merge(item, state)
        }
        checked_again = {
            f"items/{other}/check_again": True
            for other, item in others
            if is_being_watched(item)
        }
        landing = {
            f"items/{key}/next": next_step,
            f"items/{key}/status": "landed",
        }
        _change(run_dir, state, landing | watched_again | checked_again, at)


def amend_item(
    run_dir: Path,
    key: str,
    amend: Callable[[dict[str, object]], dict[str, object]],
    at: str,
    patience: float = 10,
) -> tuple[dict[str, object], dict[str, object]]:
    with locked(run_dir, patience):
        state = _load(run_dir)
        _refuse_unknown_items([key], state)
        before = state["items"][key]
        after = amend(dict(before))
        if after == before:
            return before, after
        state["items"][key] = after
        _write(run_dir, state)
        for field, value in after.items():
            if before.get(field, MISSING) != value:
                _append(run_dir, at, key, f"set {field} = {_compact(value)}")
        for field in before:
            if field not in after:
                _append(run_dir, at, "run", f"removed items/{key}/{field}")
        return before, after


def _status_when_continued(
    item: dict[str, object], state: dict[str, object], released: str | None
) -> str:
    if not item.get("next"):
        return "done"
    if item["next"] in STEPS_NO_WAIT_STOPS:
        return "ready"
    if may_be_watched_again(item, state, released):
        return "ready"
    return "blocked" if has_a_standing_wait(item, state, released) else "ready"


def changed_settings(
    live: object, recorded: object, path: str = "settings"
) -> list[str]:
    if isinstance(live, dict) and isinstance(recorded, dict):
        return [
            changed
            for key in sorted(live.keys() | recorded.keys())
            for changed in changed_settings(
                live.get(key, MISSING),
                recorded.get(key, MISSING),
                f"{path}/{key}",
            )
        ]
    return [] if live == recorded else [path]


def record_event(run_dir: Path, subject: str, text: str, at: str) -> None:
    _append(run_dir, at, subject, text)


def plan_tick(state: dict[str, object], now: str) -> list[str]:
    items = state.get("items", {})
    budget = state.get("settings", {}).get("parallelism", {}).get("items", 1)
    running = sum(1 for item in items.values() if item["status"] == "running")
    ordered = in_agreed_order(items)
    lines = []
    for item_id, item in ordered:
        if not _dispatchable(item, items):
            continue
        action = _next_action(item_id, item, state)
        if action.startswith("approval"):
            lines.append(action)
        elif running < budget:
            lines.append(action)
            running += 1
    lines.extend(
        f"stuck {item_id}" for item_id, item in ordered if is_stuck(item, state)
    )
    lines.extend(
        f"held {item_id} {item['on_hold']}"
        for item_id, item in ordered
        if item.get("on_hold")
    )
    for wait_id, wait in sorted(state.get("waits", {}).items()):
        if _waits_on_a_deferred_item(wait, items):
            continue
        trigger = wait.get("trigger", {})
        if "at" in trigger:
            if trigger["at"] <= now:
                lines.append(f"due {wait_id}")
        else:
            lines.append(f"check {wait_id}")
    if _journal_rollover_due(state, now):
        lines.append("journal-rollover")
    return lines


def _journal_rollover_due(state: dict[str, object], now: str) -> bool:
    journal = state.get("journal", {})
    if not journal.get("pr") or "started_at" not in state:
        return False
    settings = state.get("settings", {}).get("journal", {})
    after = timedelta(
        hours=settings.get("rollover_after_hours", JOURNAL_ROLLOVER_AFTER_HOURS)
    )
    every = timedelta(
        hours=settings.get("rollover_every_hours", JOURNAL_ROLLOVER_EVERY_HOURS)
    )
    moment = datetime.fromisoformat(now)
    started = datetime.fromisoformat(state["started_at"])
    last_merged = datetime.fromisoformat(
        journal.get("last_merged_at", state["started_at"])
    )
    return moment - started >= after and moment - last_merged >= every


def _retire_approvals_that_name_no_commit(
    run_dir: Path, now: str, patience: float = 10
) -> None:
    with locked(run_dir, patience):
        state = _load(run_dir)
        unnamed = {
            f"items/{key}/approved": NO_COMMIT
            for key, item in state["items"].items()
            if item.get("approved") is True
        }
        _change(run_dir, state, unnamed, now)


def tick(run_dir: Path, now: str, discussion_rounds: int = 0) -> list[str]:
    state = _load(run_dir)
    changed = changed_settings(
        state.get("settings", {}), _settings_copy(run_dir)
    )
    if changed:
        return [f"halt settings-changed {' '.join(changed)}"]
    _retire_approvals_that_name_no_commit(run_dir, now)
    handover = state.get("settings", {}).get("handover", {})
    weight = (
        state.get("handover_weight", 0)
        + 1
        + discussion_rounds
        * handover.get("discussion_weight", DISCUSSION_WEIGHT)
    )
    count = state["ticks"] + 1
    update(run_dir, "ticks", count, now, by=COORDINATOR)
    update(run_dir, "handover_weight", weight, now, by=COORDINATOR)
    lines = plan_tick(_load(run_dir), now)
    if weight >= handover.get("ticks", HANDOVER_TICKS):
        lines.append("hand-over-due")
    return [*lines, f"tick {count}"]


def recover(
    run_dir: Path, now: str, live: Sequence[str] = (), patience: float = 10
) -> list[str]:
    with locked(run_dir, patience):
        state = _load(run_dir)
        _refuse_unknown_items(live, state)
        changes, lines = recovery_of(state, live)
        _change(run_dir, state, dict(changes), now)
    return lines


def _refuse_unknown_items(
    keys: Sequence[str], state: dict[str, object]
) -> None:
    unknown = [key for key in keys if key not in state["items"]]
    if unknown:
        raise UnknownItemError(f"no item has the key {', '.join(unknown)}")


def claim(run_dir: Path, session_id: str, now: str) -> None:
    update(run_dir, "coordinator_session_id", session_id, now, by=COORDINATOR)
    update(run_dir, "handover_weight", 0, now, by=COORDINATOR)


def runs(root: Path) -> list[tuple[str, str]]:
    found = []
    for state_file in root.glob(f"*/{STATE}"):
        state = json.loads(state_file.read_text())
        found.append((state["run_id"], state["started_at"]))
    return sorted(found, key=lambda run: run[1], reverse=True)


def _dispatchable(item: dict[str, object], items: dict[str, object]) -> bool:
    return (
        bool(item.get("next"))
        and _may_advance(item)
        and not waits_for_a_decision_before_its_watch(item)
        and is_released(item, items)
    )


def _next_action(
    item_id: str, item: dict[str, object], state: dict[str, object]
) -> str:
    if item["next"] != WATCH_STEP:
        return f"dispatch {item_id} {item['next']}"
    if _stacked_on_a_merged_base(item, state["items"]):
        return f"dispatch {item_id} {UPDATE_STAGE}"
    if awaits_approval(item_id, item, state.get("settings", {})):
        return f"approval {item_id}"
    return f"watch {item_id}"


def _stacked_on_a_merged_base(
    item: dict[str, object], items: dict[str, object]
) -> bool:
    base = item_named(item.get("stacked_on"), items)
    return base is not None and has_merged(base)


def _may_advance(item: dict[str, object]) -> bool:
    if item.get("on_hold"):
        return False
    if is_closed_for_this_run(item):
        return has_a_post_landing_step(item)
    return item["status"] == "ready"


def _waits_on_a_deferred_item(
    wait: dict[str, object], items: dict[str, object]
) -> bool:
    item = item_named(wait.get("item"), items)
    return item is not None and is_deferred(item)


def _is_setting(path: str) -> bool:
    return _keys(path)[:1] == ["settings"]


def _belongs_to_the_coordinator(path: str) -> bool:
    return _keys(path)[:1] != ["items"]


def _refuse_unless_coordinator(path: str, by: str | None) -> None:
    if _belongs_to_the_coordinator(path):
        _require_coordinator(f"changes {path}", by)


def _refuse_changes_of_what_the_user_decides(
    before: dict[str, object], after: dict[str, object], by: str | None
) -> None:
    for key, item in after["items"].items():
        earlier = before["items"].get(key, {})
        approval = item.get("approved", False)
        if approval is not False and approval != earlier.get(
            "approved", MISSING
        ):
            raise PermissionError(
                "only approval.py give writes an approval, and only false "
                f"can be set by hand: items/{key}/approved"
            )
        if item.get("level") != earlier.get("level"):
            _require_coordinator(f"changes items/{key}/level", by)


def _require_coordinator(action: str, by: str | None) -> None:
    if by != COORDINATOR:
        raise PermissionError(
            f"only the coordinator {action}: pass --as {COORDINATOR}"
        )


def _settings_copy(run_dir: Path) -> object:
    copy = run_dir / SETTINGS_COPY
    return json.loads(copy.read_text()) if copy.exists() else {}


def _record_settings_copy(run_dir: Path, settings: object) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=run_dir, prefix=".settings-")
    with os.fdopen(descriptor, "w") as handle:
        json.dump(settings, handle, indent=2)
        handle.write("\n")
    Path(temporary).replace(run_dir / SETTINGS_COPY)


def _keys(path: str) -> list[str]:
    return [key for key in path.split("/") if key]


def _subject_of(path: str) -> tuple[str, str]:
    keys = _keys(path)
    if keys[0] == "items" and len(keys) > 2:
        return keys[1], "/".join(keys[2:])
    if keys[0] == "items" and len(keys) == 2:
        return keys[1], "item"
    return "run", path


def _compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"))


def _load(run_dir: Path) -> dict[str, object]:
    return json.loads((run_dir / STATE).read_text())


def _write(run_dir: Path, state: dict[str, object]) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=run_dir, prefix=".state-")
    with os.fdopen(descriptor, "w") as handle:
        json.dump(state, handle, indent=2)
        handle.write("\n")
    Path(temporary).replace(run_dir / STATE)


def _append(run_dir: Path, at: str, subject: str, text: str) -> None:
    with (run_dir / EVENTS).open("a") as log:
        log.write(f"{at}\t{_one_field(subject)}\t{_one_field(text)}\n")


def _one_field(text: str) -> str:
    return re.sub(r"[\t\r\n]+", " ", text)


@contextmanager
def locked(run_dir: Path, patience: float) -> Iterator[int]:
    directory = os.open(run_dir, os.O_RDONLY)
    try:
        _take(directory, patience)
        yield directory
    finally:
        os.close(directory)


def _take(directory: int, patience: float) -> None:
    deadline = time.monotonic() + patience
    while True:
        try:
            fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if time.monotonic() > deadline:
                raise TimeoutError(
                    "another process is changing the run's record"
                ) from None
            time.sleep(0.02)
        else:
            return


def _parse_value(text: str) -> object:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _parse_changes(arguments: Sequence[str]) -> dict[str, object]:
    return {
        path: _parse_value(value)
        for path, value in batched(arguments, 2, strict=True)
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Orchestration run state.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "init",
        "set",
        "unset",
        "event",
        "continue",
        "landed",
        "tick",
        "recover",
        "claim",
    ):
        command = commands.add_parser(name)
        command.add_argument("run_dir", type=Path)
        command.add_argument("--at")
    commands.choices["set"].add_argument(
        "changes", nargs="+", metavar="PATH VALUE"
    )
    commands.choices["unset"].add_argument("paths", nargs="+")
    commands.choices["continue"].add_argument("key")
    commands.choices["continue"].add_argument("--released")
    commands.choices["landed"].add_argument("key")
    commands.choices["landed"].add_argument(
        "--next", required=True, choices=sorted(POST_LANDING_STEPS)
    )
    for name in ("set", "unset", *ONLY_FOR_THE_COORDINATOR):
        commands.choices[name].add_argument(
            "--as", dest="writer", choices=[COORDINATOR]
        )
    commands.choices["event"].add_argument("subject")
    commands.choices["event"].add_argument("text")
    commands.choices["tick"].add_argument(
        "--discussion-rounds", type=int, default=0
    )
    commands.choices["recover"].add_argument(
        "--live", action="append", default=[]
    )
    commands.choices["claim"].add_argument(
        "--session", default=os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    )
    get = commands.add_parser("get")
    get.add_argument("run_dir", type=Path)
    get.add_argument("path", nargs="?", default="")
    commands.add_parser("runs").add_argument("root", type=Path)
    return parser


def _print_lines(lines: Sequence[str]) -> None:
    for line in lines:
        print(line)


def _print_runs(root: Path) -> None:
    for run_id, started_at in runs(root):
        print(f"{run_id}\t{started_at}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "claim" and not args.session:
        parser.error("no session id: pass --session")
    if args.command == "set" and len(args.changes) % 2:
        parser.error(f"no value for {args.changes[-1]}")
    at = getattr(args, "at", None) or (
        utc_now() if args.command not in {"get", "runs"} else ""
    )
    commands = {
        "init": lambda: initialise(args.run_dir, args.run_dir.name, at),
        "get": lambda: print(_compact(read(args.run_dir, args.path))),
        "set": lambda: update_all(
            args.run_dir, _parse_changes(args.changes), at, by=args.writer
        ),
        "unset": lambda: remove(args.run_dir, args.paths, at, by=args.writer),
        "event": lambda: record_event(
            args.run_dir, args.subject, args.text, at
        ),
        "continue": lambda: continue_item(
            args.run_dir, args.key, at, args.released
        ),
        "landed": lambda: land_item(args.run_dir, args.key, args.next, at),
        "tick": lambda: print(
            "\n".join(tick(args.run_dir, at, args.discussion_rounds))
        ),
        "recover": lambda: _print_lines(recover(args.run_dir, at, args.live)),
        "claim": lambda: claim(args.run_dir, args.session, at),
        "runs": lambda: _print_runs(args.root),
    }
    try:
        if args.command in ONLY_FOR_THE_COORDINATOR:
            _require_coordinator(f"runs {args.command}", args.writer)
        commands[args.command]()
    except (PermissionError, UnknownItemError) as refusal:
        parser.error(str(refusal))
    return 0


if __name__ == "__main__":
    sys.exit(main())
