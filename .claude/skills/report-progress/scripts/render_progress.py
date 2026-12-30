#!/usr/bin/env python3
"""Render an orchestration run's progress from its state.json.

Usage: render_progress.py RUN_DIR [--since ISO] [--if-changed]
       [--board PATH]

Prints the summary: the run's flow state, one line per open item, what
each item finished since the last report, the settled items, the deferred
items, the items the run added, each with its status, and the waits
register. --if-changed prints nothing when the summary matches the
last one printed. --board also writes a static HTML board.
"""

import argparse
import html
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "orchestrate-work" / "scripts"),
)

from item_status import (
    has_a_post_landing_step,
    has_an_open_live_session,
    in_agreed_order,
    is_closed_for_this_run,
    is_deferred,
    is_overtaken_by_its_deferral,
    is_released,
    is_settled,
    is_stuck,
    waits_for_a_decision_before_its_watch,
    waits_for_an_answer,
)

BOARD_COLUMNS = (
    "ready",
    "running",
    "needs-user",
    "paused",
    "blocked",
    "failed",
    "landed",
    "done",
)
LAST_SUMMARY = "last-summary.txt"


@dataclass(frozen=True)
class Event:
    at: str
    subject: str
    text: str

    @property
    def is_narrative(self) -> bool:
        return not self.text.startswith(("set ", "removed "))


@dataclass(frozen=True)
class Run:
    state: dict
    events: list[Event]

    @property
    def items(self) -> dict[str, dict]:
        return self.state.get("items", {})

    def ordered_items(self) -> list[tuple[str, dict]]:
        return in_agreed_order(self.items)

    @property
    def open_items(self) -> dict[str, dict]:
        return {
            key: item
            for key, item in self.ordered_items()
            if not is_closed_for_this_run(item)
            or has_a_post_landing_step(item)
            or item.get("on_hold")
            or item.get("open_decision")
            or item.get("proposals")
            or item.get("split_off")
        }

    @property
    def open_decision(self) -> str | None:
        return self.state.get("open_decision")


def load_run(run_dir: Path) -> Run:
    state = json.loads((run_dir / "state.json").read_text())
    events_file = run_dir / "events.log"
    lines = events_file.read_text().splitlines() if events_file.exists() else []
    events = [
        Event(*line.split("\t", 2)) for line in lines if line.count("\t") >= 2
    ]
    return Run(state, events)


def work_item_id(key: str, item: dict) -> str:
    return str(item.get("work_item") or key)


def flow_state(run: Run) -> str:
    if not run.open_items and not run.open_decision:
        return "finished"
    trouble = _trouble(run)
    if not any(_is_in_hand(item, run) for item in run.open_items.values()):
        return f"halted ({trouble or 'no item can start'})"
    if trouble:
        return f"slow ({trouble})"
    return "moving"


def _is_in_hand(item: dict, run: Run) -> bool:
    if item["status"] == "running":
        return True
    if item.get("on_hold"):
        return False
    return has_a_post_landing_step(item) or (
        item["status"] == "ready"
        and bool(item.get("next"))
        and is_released(item, run.items)
        and not waits_for_a_decision_before_its_watch(item)
    )


def _needs_the_user(item: dict) -> bool:
    return bool(
        item.get("open_decision")
        or item.get("proposals")
        or has_an_open_live_session(item)
        or waits_for_an_answer(item)
    )


def _trouble(run: Run) -> str:
    groups = (
        ("needs you", "need you", _needs_the_user),
        (
            "stuck",
            "stuck",
            lambda item: (
                item["status"] == "ready" and is_stuck(item, run.state)
            ),
        ),
        ("blocked", "blocked", lambda item: item["status"] == "blocked"),
        ("failed", "failed", lambda item: item["status"] == "failed"),
        ("on hold", "on hold", lambda item: item.get("on_hold")),
        (
            "with items to record",
            "with items to record",
            lambda item: item.get("split_off"),
        ),
        ("with failing checks", "with failing checks", _has_failing_checks),
    )
    parts = ["the run needs you"] if run.open_decision else []
    for singular, plural, belongs in groups:
        ids = sorted(
            work_item_id(key, item)
            for key, item in run.open_items.items()
            if belongs(item)
        )
        if ids:
            label = singular if len(ids) == 1 else plural
            parts.append(f"{len(ids)} {label}: {', '.join(ids)}")
    return "; ".join(parts)


def _has_failing_checks(item: dict) -> bool:
    return str(item.get("checks", "")).startswith("failing")


def _proposals(item: dict) -> str | None:
    steps = sorted(item.get("proposals") or {})
    return f"items proposed at {', '.join(steps)}" if steps else None


def _open_questions(item: dict) -> list[str]:
    asked_by_a_step = (
        item["status"] != "running"
        and not is_closed_for_this_run(item)
        and not is_overtaken_by_its_deferral(item)
    )
    questions = (
        item.get("needs_user") if asked_by_a_step else None,
        item.get("open_decision"),
        _proposals(item),
    )
    return [question for question in questions if question]


def item_line(key: str, item: dict) -> str:
    name = work_item_id(key, item)
    if item.get("title"):
        name += f" {item['title']}"
    line = f"{name}: {item.get('next') or '-'} {item['status']}"
    if item.get("pr"):
        line += f", PR #{item['pr']} checks {item.get('checks', 'unknown')}"
    if item.get("on_hold"):
        line += f"; on hold: {item['on_hold']}"
    if questions := _open_questions(item):
        line += f"; needs you: {'; '.join(questions)}"
    if item.get("blockers"):
        line += f"; blocked by: {'; '.join(item['blockers'])}"
    return line


def summarise(run: Run, since: str | None = None) -> list[str]:
    since = since or run.state.get("reporting", {}).get("last_report_at")
    lines = [f"{run.state['run_id']}: {flow_state(run)}"]
    if run.open_decision:
        lines.append(f"run needs you: {run.open_decision}")
    for item_id, item in run.open_items.items():
        lines.append(item_line(item_id, item))
        finished = [
            event.text
            for event in run.events
            if since
            and event.subject == item_id
            and event.at > since
            and event.is_narrative
        ]
        if finished:
            lines.append(f"  since last report: {'; '.join(finished)}")
    lines.extend(_group_lines(run.items))
    waits = run.state.get("waits", {})
    if waits:
        lines.append("waits:")
        lines.extend(
            _wait_line(wait_id, wait, run.items)
            for wait_id, wait in sorted(waits.items())
        )
    return lines


def _group_lines(items: dict[str, dict]) -> list[str]:
    named = [(work_item_id(key, item), item) for key, item in items.items()]
    groups = {
        "settled": [name for name, item in named if is_settled(item)],
        "deferred": [name for name, item in named if is_deferred(item)],
        "added": [
            f"{name} ({item['status']})"
            for name, item in named
            if item.get("added")
        ],
    }
    return [
        f"{group}: {', '.join(sorted(members))}"
        for group, members in groups.items()
        if members
    ]


def _wait_line(wait_id: str, wait: dict, items: dict[str, dict]) -> str:
    waiting = wait.get("item", "run")
    return (
        f"  {wait_id} ({work_item_id(waiting, items.get(waiting, {}))}): "
        f"{wait.get('waits_for', '?')}; "
        f"unblock: {wait.get('unblocker', '?')}; "
        f"you can: {wait.get('user_action', 'nothing')}; "
        f"expected: {wait.get('expected', 'unknown')}"
    )


def board(run: Run) -> str:
    statuses = list(BOARD_COLUMNS) + sorted(
        {item["status"] for item in run.items.values()} - set(BOARD_COLUMNS)
    )
    columns = []
    for status in statuses:
        cards = "".join(
            f"<li><b>{html.escape(work_item_id(item_id, item))}</b> "
            f"{html.escape(item.get('title', ''))}"
            f"<br>{html.escape(item_line(item_id, item))}</li>"
            for item_id, item in run.ordered_items()
            if item["status"] == status
        )
        columns.append(
            f"<section><h2>{html.escape(status)}</h2><ul>{cards}</ul></section>"
        )
    title = html.escape(f"{run.state['run_id']}: {flow_state(run)}")
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>{title}</title><style>"
        "body{font-family:system-ui,sans-serif;margin:1rem}"
        "main{display:flex;gap:.75rem;align-items:flex-start}"
        "section{flex:1;background:#f4f4f5;border-radius:6px;padding:.5rem}"
        "h2{font-size:.9rem;text-transform:uppercase}"
        "ul{list-style:none;padding:0;margin:0}"
        "li{background:#fff;border-radius:4px;padding:.4rem;margin:.3rem 0;"
        "font-size:.85rem}"
        f"</style></head><body><h1>{title}</h1>"
        f"<main>{''.join(columns)}</main></body></html>\n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render run progress.")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--since")
    parser.add_argument("--if-changed", action="store_true")
    parser.add_argument("--board", type=Path)
    args = parser.parse_args(argv)

    run = load_run(args.run_dir)
    text = "\n".join(summarise(run, args.since)) + "\n"
    if args.board:
        args.board.write_text(board(run))
    last = args.run_dir / LAST_SUMMARY
    if args.if_changed and last.exists() and last.read_text() == text:
        return 0
    last.write_text(text)
    print(text, end="")
    if args.board:
        print(f"board: {args.board}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
