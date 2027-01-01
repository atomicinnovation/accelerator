#!/usr/bin/env python3
"""Count a re-test of an item whose watch ended as stale, or stop at the limit.

Usage: retest.py RUN_DIR KEY --as coordinator [--allowed] [--at ISO]

Takes what made the pull request stale from the watch's last stale line in
events.log, and keeps it as items/KEY/stale_because. Changes the record in one
write and prints one line:

  update KEY: re-test N          the item is ready for its update
  ask KEY: 2 re-tests were made  the question is set as its open_decision
  withheld KEY: REASON           nothing is counted

--allowed counts a re-test that the user has allowed beyond the limit, and ends
the question. It leaves what else the open_decision holds.

Exit status: 0 one of these lines is printed; 1 nothing was changed, and the
line printed says why; 2 the command was given wrongly.
"""

import argparse
import re
import sys
from collections.abc import Sequence
from functools import partial
from pathlib import Path

from item_status import (
    STALE,
    WATCH_STEP,
    is_being_watched,
    retests_of,
    what_ends_the_watch,
)
from now import utc_now
from run_state import (
    COORDINATOR,
    EVENTS,
    PATIENCE_WITH_A_MERGE,
    UPDATE_STAGE,
    amend_item,
    read,
)

MOST_RETESTS = 2
QUESTION = (
    "{at}, after {count} re-tests: re-test once more, merge it as it stands, "
    "or pause it?"
)
ASKED = re.compile(
    re.escape(QUESTION).replace(r"\{at\}", r"\S+").replace(r"\{count\}", r"\d+")
)


def what_made_it_stale(run_dir: Path, key: str, pr: object) -> str:
    opening = f"PR #{pr} {STALE.format('')}"
    log = (run_dir / EVENTS).read_text(errors="replace")
    for line in reversed(log.split("\n")):
        _, _, entry = line.partition("\t")
        subject, _, text = entry.partition("\t")
        if subject == key and text.startswith(opening):
            return text.removeprefix(opening)
    raise LookupError(f"no watch of {key} ended as stale")


def after_a_stale_watch(
    item: dict[str, object], *, settings: dict, key: str, reason: str, at: str
) -> dict[str, object]:
    if what_ends_the_watch(key, item, settings):
        return item | ({"status": "ready"} if is_being_watched(item) else {})
    if retests_of(item) >= MOST_RETESTS:
        return item | {
            "status": "ready",
            "stale_because": reason,
            "open_decision": QUESTION.format(at=at, count=retests_of(item)),
        }
    return _counted(item, reason)


def after_the_user_allowed_it(
    item: dict[str, object], *, reason: str
) -> dict[str, object]:
    decision = item.get("open_decision") or ""
    if item.get("next") != WATCH_STEP or not ASKED.search(decision):
        return item
    counted = _counted(item, reason)
    del counted["open_decision"]
    still_open = ASKED.sub("", decision).strip()
    return counted | ({"open_decision": still_open} if still_open else {})


def _counted(item: dict[str, object], reason: str) -> dict[str, object]:
    return item | {
        "status": "ready",
        "next": UPDATE_STAGE,
        "stale_because": reason,
        "re_tests": retests_of(item) + 1,
    }


def line_about(key: str, before: dict, after: dict) -> str:
    count = retests_of(after)
    if count > retests_of(before):
        return f"update {key}: re-test {count}"
    if after.get("open_decision") != before.get("open_decision"):
        return f"ask {key}: {count} re-tests were made"
    return f"withheld {key}: its watch no longer decides about it"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Count an item's re-tests.")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("key")
    parser.add_argument("--as", choices=[COORDINATOR], required=True)
    parser.add_argument("--allowed", action="store_true")
    parser.add_argument("--at")
    args = parser.parse_args(argv)
    at = args.at or utc_now()
    try:
        item = read(args.run_dir, f"items/{args.key}")
        reason = what_made_it_stale(args.run_dir, args.key, item.get("pr"))
        decide = (
            partial(after_the_user_allowed_it, reason=reason)
            if args.allowed
            else partial(
                after_a_stale_watch,
                settings=read(args.run_dir, "settings"),
                key=args.key,
                reason=reason,
                at=at,
            )
        )
        before, after = amend_item(
            args.run_dir,
            args.key,
            decide,
            at,
            PATIENCE_WITH_A_MERGE,
        )
    except (LookupError, OSError, TypeError, ValueError) as error:
        print(f"nothing changed: {error}", file=sys.stderr)
        return 1
    print(line_about(args.key, before, after))
    return 0


if __name__ == "__main__":
    sys.exit(main())
