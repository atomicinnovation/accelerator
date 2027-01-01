#!/usr/bin/env python3
"""Record what a user's approval of an item's pull request covers.

Usage:
  approval.py question RUN_DIR KEY [--pushed COMMIT] [--reviewed COMMIT]
  approval.py give RUN_DIR KEY COMMIT --as coordinator [--at ISO]
  approval.py lapse RUN_DIR KEY LINE --as coordinator [--at ISO]
  approval.py withdraw RUN_DIR KEY REASON [--at ISO]
                       [--by run|user|closing] [--open-decision TEXT]
                       [--as coordinator]
  approval.py carry-over RUN_DIR KEY COMMIT --from COMMIT [--at ISO]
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

withdraw ends the approval before the run changes the pull request, for REASON.
--by user says that the user takes the approval back, and --by closing that
somebody closed the pull request. With --open-decision, the item gets that open
decision in the same write. Only the coordinator uses these three. While the
watch merges, withdraw waits. When it fails, a merge may be happening.

An approval that lapsed or was withdrawn is kept for the next question. It can
be given again only after the item has a new questions file on its record.

carry-over moves the approval to COMMIT, which the run has just pushed, when
the run started from the approved commit (--from) and the pull request's diff
is still the approved one. Otherwise the approval lapses.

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
from approval_question import (
    ANOTHER_START,
    DIFFERENT_DIFF,
    FILES_LISTED,
    NO_COMPARISON,
    NOT_THE_APPROVED_COMMIT,
    NOT_THE_HEAD,
    THE_CLOSING,
    THE_USER,
    question_about,
    quoted,
    quoted_paths,
)
from approved_diff import (
    SECONDS_BETWEEN_READS,
    Landing,
    configured_tracker,
)
from diff_fingerprint import IncomparableError
from item_status import (
    ANOTHER_HEAD,
    WATCH_STEP,
    approval_of,
    is_commit_id,
    requires_approval,
)
from now import utc_now
from run_state import (
    COORDINATOR,
    PATIENCE_WITH_A_MERGE,
    UnknownItemError,
    amend_item,
    read,
)

THE_RUN = "the run"
WITHDRAWN_BY = {"run": THE_RUN, "user": THE_USER, "closing": THE_CLOSING}
WHAT_AN_ANSWER_DEPENDS_ON = ("questions", "pr", "approved", "lapsed_approval")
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

    def approved(present: Item) -> Item:
        if any(
            present.get(field) != item.get(field)
            for field in WHAT_AN_ANSWER_DEPENDS_ON
        ):
            raise NothingChangedError(
                "the question or the approval changed meanwhile"
            )
        present.pop("lapsed_approval", None)
        return present | {"approved": approval}

    amend_item(landing.run_dir, landing.key, approved, at)
    if "without_diff" in approval:
        cause = quoted(approval["without_diff"])
        return f"approved {commit}; no carry-over: {cause}"
    return f"approved {commit}"


def _commit_asked_about(item: Item) -> str | None:
    if not item.get("questions") and "lapsed_approval" in item:
        raise NothingChangedError(
            "the item has no question that was asked since its last approval "
            "ended"
        )
    if not item.get("questions") or not item.get("pr"):
        raise NothingChangedError("the item has no question or pull request")
    text = Path(item["questions"]).read_text()
    last_round = ROUND_START.split(text)[-1]
    named = set(COMMIT_LINE.findall(last_round))
    return named.pop() if len(named) == 1 else None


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


def _without_approval(item: Item, **ending: object) -> Item:
    approval = item.pop("approved")
    item.pop("questions", None)
    return item | {"lapsed_approval": approval | ending}


def withdraw(
    landing: Landing,
    reason: str,
    withdrawn_by: str,
    open_decision: str | None,
    at: str,
) -> str:
    def withdrawn(item: Item) -> Item:
        if approval_of(item):
            item = _without_approval(
                item,
                withdrawn_by=withdrawn_by,
                reason=reason,
            )
        if open_decision:
            item.pop("questions", None)
            item["open_decision"] = open_decision
        return item

    try:
        before, _ = amend_item(
            landing.run_dir,
            landing.key,
            withdrawn,
            at,
            PATIENCE_WITH_A_MERGE,
        )
    except TimeoutError as held:
        raise NothingChangedError(
            "the record is in use, and a merge may be happening now. "
            f"Look at pull request {_item(landing).get('pr')} on GitHub "
            "before you tell the user anything"
        ) from held
    approval = approval_of(before)
    return f"withdrawn: {approval['commit']}" if approval else "no approval"


def carry_over(landing: Landing, commit: str, start: str, at: str) -> str:
    item = _item(landing)
    approval = approval_of(item)
    if approval is None:
        return "no approval"
    if approval["commit"] == commit:
        return f"approved {commit}"

    def end(head: str, reason: str, **details: object) -> None:
        _replace_approval(
            landing,
            approval,
            lambda item: _without_approval(
                item, head=head, reason=reason, **details
            ),
            at,
        )

    if start != approval["commit"]:
        end(commit, ANOTHER_START, start=start)
        return f"lapsed: {ANOTHER_START}"
    pull_request = landing.pull_request_after_a_push(item.get("pr"), commit)
    head = pull_request.head
    if head == approval["commit"]:
        raise NothingChangedError(f"GitHub still shows {head} as the head")
    if head != commit:
        end(head, NOT_THE_HEAD)
        return f"lapsed: {NOT_THE_HEAD}"
    try:
        paths = landing.paths_not_covered(approval, pull_request)
    except IncomparableError as cause:
        end(commit, NO_COMPARISON, cause=str(cause))
        return f"lapsed: {NO_COMPARISON}: {quoted(str(cause))}"
    if paths:
        end(commit, DIFFERENT_DIFF, files=paths[:FILES_LISTED])
        return f"lapsed: {DIFFERENT_DIFF}: {quoted_paths(paths)}"
    _replace_approval(
        landing,
        approval,
        lambda item: item | {"approved": approval | {"commit": commit}},
        at,
    )
    return f"approved {commit}"


def _replace_approval(
    landing: Landing,
    expected: Item,
    replace: Callable[[Item], Item],
    at: str,
) -> None:
    def replaced(item: Item) -> Item:
        if item.get("approved") != expected:
            raise NothingChangedError("the approval changed meanwhile")
        return replace(item)

    amend_item(landing.run_dir, landing.key, replaced, at)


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
    for name in (
        "question",
        "give",
        "lapse",
        "withdraw",
        "carry-over",
        "status",
    ):
        command = commands.add_parser(name)
        command.add_argument("run_dir", type=Path)
        command.add_argument("key")
    for name in ("give", "carry-over"):
        commands.choices[name].add_argument("commit", type=_commit_id)
    commands.choices["lapse"].add_argument("line")
    commands.choices["withdraw"].add_argument("reason")
    commands.choices["withdraw"].add_argument(
        "--by", choices=WITHDRAWN_BY, default="run"
    )
    commands.choices["withdraw"].add_argument("--open-decision")
    commands.choices["withdraw"].add_argument(
        "--as", dest="writer", choices=[COORDINATOR]
    )
    for name in ("give", "lapse"):
        commands.choices[name].add_argument(
            "--as", dest="writer", choices=[COORDINATOR], required=True
        )
    for name in ("give", "lapse", "withdraw", "carry-over"):
        commands.choices[name].add_argument("--at")
    commands.choices["carry-over"].add_argument(
        "--from", dest="start", type=_commit_id, required=True
    )
    for name in ("--pushed", "--reviewed"):
        commands.choices["question"].add_argument(name, type=_commit_id)
    return parser


def main(
    argv: Sequence[str] | None = None,
    forge: GitHub | None = None,
    tracker: Callable[[], str] = configured_tracker,
    wait: Callable[[float], None] = time.sleep,
) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if (
        args.command == "withdraw"
        and (args.open_decision or args.by != "run")
        and not args.writer
    ):
        parser.error(
            "only the coordinator speaks for others or opens a decision: "
            f"pass --as {COORDINATOR}"
        )
    landing = Landing(args.run_dir, args.key, forge or GitHub(), tracker, wait)
    commands = {
        "question": lambda: "\n".join(
            question_about(landing, _item(landing), args.pushed, args.reviewed)
        ),
        "give": lambda: give(landing, args.commit, args.at or utc_now()),
        "lapse": lambda: lapse(landing, args.line, args.at or utc_now()),
        "withdraw": lambda: withdraw(
            landing,
            args.reason,
            WITHDRAWN_BY[args.by],
            args.open_decision,
            args.at or utc_now(),
        ),
        "carry-over": lambda: carry_over(
            landing, args.commit, args.start, args.at or utc_now()
        ),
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
