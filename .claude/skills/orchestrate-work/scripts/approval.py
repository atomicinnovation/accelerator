#!/usr/bin/env python3
"""Record what a user's approval of an item's pull request covers.

Usage:
  approval.py give RUN_DIR KEY COMMIT --as coordinator [--at ISO]

give records the user's approval of COMMIT, whatever the head is by now. The
last round of the item's questions file must name the same commit.

Exit status: 0 done, and the line printed says what; 1 nothing was changed,
and the line printed says why; 2 the command was given wrongly.
"""

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from item_status import is_commit_id
from now import utc_now
from run_state import COORDINATOR, UnknownItemError, amend_item, read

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
    for name in ("give",):
        command = commands.add_parser(name)
        command.add_argument("run_dir", type=Path)
        command.add_argument("key")
    commands.choices["give"].add_argument("commit", type=_commit_id)
    commands.choices["give"].add_argument(
        "--as", dest="writer", choices=[COORDINATOR], required=True
    )
    commands.choices["give"].add_argument("--at")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        print(give(args.run_dir, args.key, args.commit, args.at or utc_now()))
    except UnknownItemError as refusal:
        parser.error(str(refusal))
    except (NothingChangedError, OSError) as error:
        print(f"nothing changed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
