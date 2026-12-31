#!/usr/bin/env python3
"""Record what a user's approval of an item's pull request covers.

Usage:
  approval.py question RUN_DIR KEY [--pushed COMMIT] [--reviewed COMMIT]
  approval.py give RUN_DIR KEY COMMIT --as coordinator [--at ISO]
  approval.py lapse RUN_DIR KEY LINE --as coordinator [--at ISO]
  approval.py status RUN_DIR KEY

question prints what an approval question must give: the line that names its
commit, and what an earlier approval no longer covers. --pushed names the
commit that the run pushed last, and --reviewed the one it reviewed last. It
writes nothing.

give records the user's approval of COMMIT, whatever the head is by now. The
last round of the item's questions file must name the same commit. The parts of
the diff that the approval covers go to a file beside the record. When GitHub
does not give that diff, the approval holds for COMMIT alone.

lapse ends the approval that LINE, the last line of the watch, is about, and
sets the watched item ready.

status prints `approved COMMIT`, `approval needed` or `approval not needed`.

Exit status: 0 done, and the line printed says what; 1 nothing was changed,
and the line printed says why; 2 the command was given wrongly.
"""

import argparse
import re
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from approval_forge import ForgeError, GitHub
from approval_question import question_about, quoted
from approved_diff import SECONDS_BETWEEN_READS, Landing
from diff_fingerprint import IncomparableError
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
TRIES_OF_A_NEW_APPROVAL = 3

type Item = dict[str, object]


class NothingChangedError(Exception):
    pass


def give(landing: Landing, commit: str, at: str) -> str:
    item = _item(landing)
    if commit != _commit_asked_about(item):
        raise NothingChangedError(
            f"the last question in {item['questions']} is not about {commit}"
        )
    approval = {"commit": commit, "seen": commit, "at": at}
    approval |= _approved_diff(landing, item["pr"], commit)

    def approved(item: Item) -> Item:
        item.pop("lapsed_approval", None)
        return item | {"approved": approval}

    amend_item(landing.run_dir, landing.key, approved, at)
    if "without_diff" in approval:
        cause = quoted(approval["without_diff"])
        return f"approved {commit}; no carry-over: {cause}"
    return f"approved {commit}"


def _commit_asked_about(item: Item) -> str | None:
    if not item.get("questions") or not item.get("pr"):
        raise NothingChangedError("the item has no question or pull request")
    text = Path(item["questions"]).read_text()
    last_round = ROUND_START.split(text)[-1]
    named = COMMIT_LINE.findall(last_round)
    return named[0] if len(named) == 1 else None


def _approved_diff(landing: Landing, number: object, commit: str) -> Item:
    for tries_left in reversed(range(TRIES_OF_A_NEW_APPROVAL)):
        try:
            pull_request = landing.forge.pull_request(number)
            return {"diff": landing.store_diff(pull_request, commit)}
        except IncomparableError as cause:
            return {"without_diff": str(cause)}
        except ForgeError as outage:
            cause = str(outage)
            if tries_left:
                landing.wait(SECONDS_BETWEEN_READS)
    return {"without_diff": cause}


def lapse(landing: Landing, line: str, at: str) -> str:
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

    before, after = amend_item(landing.run_dir, landing.key, lapsed, at)
    if approval_of(after):
        return f"approved {after['approved']['commit']}"
    if approval_of(before):
        return f"lapsed: {NOT_THE_APPROVED_COMMIT}"
    return "no approval"


def _without_approval(item: Item, **lapse: object) -> Item:
    approval = item.pop("approved")
    return item | {"lapsed_approval": approval | lapse}


def status(landing: Landing) -> str:
    item = _item(landing)
    settings = read(landing.run_dir, "settings")
    if not requires_approval(landing.key, item, settings):
        return "approval not needed"
    approval = approval_of(item)
    return f"approved {approval['commit']}" if approval else "approval needed"


def _item(landing: Landing) -> Item:
    items = read(landing.run_dir, "items")
    if landing.key not in items:
        raise UnknownItemError(f"no item has the key {landing.key}")
    return items[landing.key]


def _commit_id(text: str) -> str:
    if not is_commit_id(text):
        raise argparse.ArgumentTypeError(f"not a full commit ID: {text}")
    return text


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Approvals of a run.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("question", "give", "lapse", "status"):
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
    for name in ("--pushed", "--reviewed"):
        commands.choices["question"].add_argument(name, type=_commit_id)
    return parser


def main(
    argv: Sequence[str] | None = None,
    forge: GitHub | None = None,
    wait: Callable[[float], None] = time.sleep,
) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    landing = Landing(args.run_dir, args.key, forge or GitHub(), wait)
    commands = {
        "question": lambda: "\n".join(
            question_about(landing, _item(landing), args.pushed, args.reviewed)
        ),
        "give": lambda: give(landing, args.commit, args.at or utc_now()),
        "lapse": lambda: lapse(landing, args.line, args.at or utc_now()),
        "status": lambda: status(landing),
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
