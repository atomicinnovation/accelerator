#!/usr/bin/env python3
"""Three-way merge of a machine-managed JSON state file.

Usage: merge_state_file.py BASE OURS THEIRS [--into PATH]

Objects merge key by key, lists keep every entry either side added and
drop every entry either side removed, and a value both sides changed
differently is a conflict. Conflicts are named on stderr, one path per
line, the exit status is 1 and nothing is written. Without --into the
merged JSON goes to stdout.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

ABSENT = object()


def merge(
    base: object, ours: object, theirs: object
) -> tuple[object, list[str]]:
    conflicts: list[str] = []
    merged = _merge(base, ours, theirs, [], conflicts)
    return merged, conflicts


def _merge(
    base: object,
    ours: object,
    theirs: object,
    path: list[str],
    conflicts: list[str],
) -> object:
    if theirs in (ours, base):
        return ours
    if ours == base:
        return theirs
    if all(isinstance(side, dict) for side in (base, ours, theirs)):
        return _merge_objects(base, ours, theirs, path, conflicts)
    if all(isinstance(side, list) for side in (base, ours, theirs)):
        return _merge_lists(base, ours, theirs)
    conflicts.append("/".join(path))
    return ours


def _merge_objects(
    base: dict,
    ours: dict,
    theirs: dict,
    path: list[str],
    conflicts: list[str],
) -> dict:
    merged = {}
    for key in [*ours, *(key for key in theirs if key not in ours)]:
        value = _merge(
            base.get(key, ABSENT),
            ours.get(key, ABSENT),
            theirs.get(key, ABSENT),
            [*path, key],
            conflicts,
        )
        if value is not ABSENT:
            merged[key] = value
    return merged


def _merge_lists(base: list, ours: list, theirs: list) -> list:
    kept = [entry for entry in ours if entry in theirs or entry not in base]
    added = [
        entry for entry in theirs if entry not in base and entry not in kept
    ]
    return kept + added


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge a JSON state file.")
    parser.add_argument("base", type=Path)
    parser.add_argument("ours", type=Path)
    parser.add_argument("theirs", type=Path)
    parser.add_argument("--into", type=Path)
    args = parser.parse_args(argv)

    sides = [
        json.loads(path.read_text())
        for path in (args.base, args.ours, args.theirs)
    ]
    merged, conflicts = merge(*sides)
    if conflicts:
        for conflict in conflicts:
            print(f"conflict: {conflict}", file=sys.stderr)
        return 1
    text = json.dumps(merged, indent=2) + "\n"
    if args.into:
        args.into.write_text(text)
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
