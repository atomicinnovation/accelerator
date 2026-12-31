#!/usr/bin/env python3
"""Record what a user's approval of an item's pull request covers.

Usage:
  approval.py give RUN_DIR KEY COMMIT --as coordinator [--at ISO]
  approval.py lapse RUN_DIR KEY LINE --as coordinator [--at ISO]
  approval.py status RUN_DIR KEY

give records the user's approval of COMMIT, whatever the head is by now. The
last round of the item's questions file must name the same commit.

lapse ends the approval that LINE, the last line of the watch, is about, and
sets the watched item ready.

status prints `approved COMMIT`, `approval needed` or `approval not needed`.

Exit status: 0 done, and the line printed says what; 1 nothing was changed,
and the line printed says why; 2 the command was given wrongly.
"""

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from item_status import (
    ANOTHER_HEAD,
    WATCH_STEP,
    approval_of,
    is_commit_id,
    requires_approval,
)
from now import utc_now
from run_state import COORDINATOR, UnknownItemError, amend_item, read

NOT_THE_APPROVED_COMMIT = "the head is not the approved commit"
ROUND_START = re.compile(r"^Asked:", re.MULTILINE)
COMMIT_LINE = re.compile(r"^Commit: (\S+)$", re.MULTILINE)

type Item = dict[str, object]


class NothingChangedError(Exception):
    pass


def give(run_dir: Path, key: str, commit: str, at: str) -> str:
    item = _item(run_dir, key)
    if commit != _commit_asked_about(item):
        raise NothingChangedError(
            f"the last question in {item['questions']} is not about {commit}"
        )

    def approved(item: Item) -> Item:
        item.pop("lapsed_approval", None)
        return item | {"approved": {"commit": commit, "seen": commit, "at": at}}

    amend_item(run_dir, key, approved, at)
    return f"approved {commit}"


def _commit_asked_about(item: Item) -> str | None:
    if not item.get("questions") or not item.get("pr"):
        raise NothingChangedError("the item has no question or pull request")
    text = Path(item["questions"]).read_text()
    last_round = ROUND_START.split(text)[-1]
    named = COMMIT_LINE.findall(last_round)
    return named[0] if len(named) == 1 else None


def lapse(run_dir: Path, key: str, line: str, at: str) -> str:
    ending = ANOTHER_HEAD.format(r"(\w+)", r"(\w+)")
    named = re.fullmatch(rf"(?:PR #\d+ )?{ending}", line)
    if not named or not all(is_commit_id(commit) for commit in named.groups()):
        raise NothingChangedError(f"not the last line of such a watch: {line}")
    head, refused_for = named.groups()

    def lapsed(item: Item) -> Item:
        approval = approval_of(item)
        if approval and approval["commit"] == refused_for:
            item = _without_approval(
                item, head=head, reason=NOT_THE_APPROVED_COMMIT
            )
        if item["status"] == "running" and item.get("next") == WATCH_STEP:
            item["status"] = "ready"
        return item

    before, after = amend_item(run_dir, key, lapsed, at)
    if approval_of(after):
        return f"approved {after['approved']['commit']}"
    if approval_of(before):
        return f"lapsed: {NOT_THE_APPROVED_COMMIT}"
    return "no approval"


def _without_approval(item: Item, **lapse: object) -> Item:
    approval = item.pop("approved")
    return item | {"lapsed_approval": approval | lapse}


def status(run_dir: Path, key: str) -> str:
    item = _item(run_dir, key)
    if not requires_approval(key, item, read(run_dir, "settings")):
        return "approval not needed"
    approval = approval_of(item)
    return f"approved {approval['commit']}" if approval else "approval needed"


def _item(run_dir: Path, key: str) -> Item:
    items = read(run_dir, "items")
    if key not in items:
        raise UnknownItemError(f"no item has the key {key}")
    return items[key]


def _commit_id(text: str) -> str:
    if not is_commit_id(text):
        raise argparse.ArgumentTypeError(f"not a full commit ID: {text}")
    return text


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Approvals of a run.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("give", "lapse", "status"):
        command = commands.add_parser(name)
        command.add_argument("run_dir", type=Path)
        command.add_argument("key")
    commands.choices["give"].add_argument("commit", type=_commit_id)
    commands.choices["lapse"].add_argument("line")
    for name in ("give", "lapse"):
        commands.choices[name].add_argument(
            "--as", dest="writer", choices=[COORDINATOR], required=True
        )
        commands.choices[name].add_argument("--at")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    commands = {
        "give": lambda: give(
            args.run_dir, args.key, args.commit, args.at or utc_now()
        ),
        "lapse": lambda: lapse(
            args.run_dir, args.key, args.line, args.at or utc_now()
        ),
        "status": lambda: status(args.run_dir, args.key),
    }
    try:
        print(commands[args.command]())
    except UnknownItemError as refusal:
        parser.error(str(refusal))
    except (NothingChangedError, OSError) as error:
        print(f"nothing changed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
