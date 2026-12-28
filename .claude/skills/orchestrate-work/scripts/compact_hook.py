#!/usr/bin/env python3
"""SessionStart hook, matcher "compact": resume a compacted coordinator.

Reads the hook input on stdin. When this session coordinates an open
orchestration run, prints the run id, the run directory and how to
continue, which Claude Code adds to the session's context. A run is this
session's when its state.json records this session's id as
coordinator_session_id; failing that, when it records no coordinator and
its run id appears in the session's transcript. Otherwise prints nothing.
Always exits 0.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TextIO

ORCHESTRATION = Path(".accelerator") / "state" / "orchestration"


def open_runs(project: Path) -> list[tuple[Path, dict]]:
    found = []
    for state_file in sorted((project / ORCHESTRATION).glob("*/state.json")):
        try:
            state = json.loads(state_file.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if "closed_at" not in state:
            found.append((state_file.parent, state))
    return sorted(found, key=lambda run: run[1].get("started_at", ""))


def coordinated_run(
    runs: list[tuple[Path, dict]], session_id: str, transcript: Path | None
) -> tuple[Path, dict] | None:
    for run in runs:
        if session_id and run[1].get("coordinator_session_id") == session_id:
            return run
    unclaimed = [
        run for run in runs if not run[1].get("coordinator_session_id")
    ]
    if not unclaimed or transcript is None or not transcript.is_file():
        return None
    text = transcript.read_text(errors="replace")
    named = [run for run in unclaimed if run[1]["run_id"] in text]
    return named[-1] if named else None


def resumption(run_dir: Path, run_id: str) -> str:
    return (
        f"This session coordinates orchestration run {run_id} "
        f"(run directory: {run_dir}). The conversation was just compacted. "
        f"Continue the run now, without asking the user: invoke "
        f"/orchestrate-work resume {run_id}, which re-reads the run "
        "directory and the decision journal's tail, then carry on with the "
        "tick loop."
    )


def main(stdin: TextIO = sys.stdin) -> int:
    try:
        event = json.loads(stdin.read())
    except json.JSONDecodeError:
        return 0
    project = Path(event.get("cwd") or ".")
    transcript = event.get("transcript_path")
    run = coordinated_run(
        open_runs(project),
        event.get("session_id", ""),
        Path(transcript) if transcript else None,
    )
    if run:
        print(resumption(run[0], run[1]["run_id"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
