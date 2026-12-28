#!/usr/bin/env python3
"""Print the current time as `accelerator corpus metadata derive` gives it.

Usage: now.py [--stamp | --date | --json]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Callable, Sequence

FIELD_BY_LABEL = {
    "Current Date/Time (UTC)": "utc",
    "Timestamp For Filename": "stamp",
    "Current Revision": "revision",
    "Repository Name": "repository",
    "Author": "author",
}


def parse_metadata(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in text.splitlines():
        label, separator, value = line.partition(": ")
        if separator and label in FIELD_BY_LABEL:
            fields[FIELD_BY_LABEL[label]] = value.strip()
    return fields


def derive_metadata() -> str:
    return subprocess.run(
        ["accelerator", "corpus", "metadata", "derive"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def utc_now(derive: Callable[[], str] = derive_metadata) -> str:
    fields = parse_metadata(derive())
    if "utc" not in fields:
        raise LookupError("accelerator corpus metadata derive gave no UTC time")
    return fields["utc"]


def main(
    argv: Sequence[str] | None = None,
    derive: Callable[[], str] = derive_metadata,
) -> int:
    parser = argparse.ArgumentParser(
        description="Print the current time from the corpus metadata."
    )
    form = parser.add_mutually_exclusive_group()
    form.add_argument("--stamp", action="store_true", help="filename stamp")
    form.add_argument("--date", action="store_true", help="UTC date")
    form.add_argument("--json", action="store_true", help="every field")
    args = parser.parse_args(argv)

    fields = parse_metadata(derive())
    if "utc" not in fields:
        print(
            "now: accelerator corpus metadata derive gave no UTC time",
            file=sys.stderr,
        )
        return 1
    if args.json:
        print(json.dumps(fields))
    elif args.stamp:
        print(fields["stamp"])
    elif args.date:
        print(fields["utc"][:10])
    else:
        print(fields["utc"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
