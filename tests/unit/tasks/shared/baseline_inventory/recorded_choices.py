from typing import Any

from tasks.shared.baseline_inventory.choices import CHOICES_FORMAT_VERSION

MAIN_RUN = "101/1"
PULL_REQUEST_RUN = "102/2"
LEFT_OUT_MACOS_5_CPUS = "103/1"
LEFT_OUT_RED = "104/1"
RUNTIME_PIN_GUARD_RUN = "105/1"
CONTENDING_RUN = "900/1"
MARKER_COMMIT = "2022045a" + "0" * 32
IMPROVEMENT_COMMIT = "d" * 40
OPENING_MARKER = "PP-1045"
UNMERGED_MARKER = "PP-1033"


def merged_marker(
    name: str, commit: str, merged_at: str = "2026-12-10T12:00:00Z"
) -> dict[str, Any]:
    return {
        "name": name,
        "merge": {
            "standing": "merged",
            "commit": commit,
            "merged_at": merged_at,
        },
    }


def unmerged_marker(
    name: str, checked_at: str = "2026-12-21T09:30:00Z"
) -> dict[str, Any]:
    return {
        "name": name,
        "merge": {"standing": "not merged", "checked_at": checked_at},
    }


def run_ancestry(
    run: str, recorded_at: str, *, contains_the_opening_marker: bool = True
) -> dict[str, Any]:
    return {
        "run": run,
        "recorded_at": recorded_at,
        "contains": [
            {
                "marker": OPENING_MARKER,
                "contained": contains_the_opening_marker,
            },
            {"marker": UNMERGED_MARKER, "contained": False},
        ],
    }


def api_read(
    request: str,
    *,
    started_at: str = "2026-12-21T09:31:00Z",
    ended_at: str = "2026-12-21T09:31:30Z",
    outcome: str = "succeeded",
    requests_made: int = 1,
    counted_by: str = "single-request",
    fetched: str | None = None,
    detail: str | None = None,
) -> dict[str, Any]:
    return {
        "span": {"started_at": started_at, "ended_at": ended_at},
        "request": request,
        "outcome": outcome,
        "requests_made": requests_made,
        "counted_by": counted_by,
        "fetched": fetched,
        "detail": detail,
    }


def misread_identity(**changes: Any) -> dict[str, Any]:
    return {
        "run": MAIN_RUN,
        "lane": {"leaf": "test:unit:frontend", "os": "ubuntu"},
        "as_read": "styles.test.ts > deleted \ufffd\ufffd\ufffd red",
        "as_ran": "styles.test.ts > deleted \u2192 red",
        "cause": "the log split the arrow across two decoded chunks",
    } | changes


def ci_run_read(run: str, **changes: Any) -> dict[str, Any]:
    fetch = {"requests_made": 30, "counted_by": "tool", "fetched": run}
    return api_read(f"measure:ci-run {run}", **(fetch | changes))


def choices_document(**overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "format_version": CHOICES_FORMAT_VERSION,
        "repository": "atomic/accelerator",
        "window_opening": {
            "opening_run": MAIN_RUN,
            "opening_marker": OPENING_MARKER,
        },
        "the_set": [MAIN_RUN, PULL_REQUEST_RUN],
        "runs_left_out": [
            {"run": LEFT_OUT_MACOS_5_CPUS, "reason": "does-not-qualify"},
            {"run": LEFT_OUT_RED, "reason": "does-not-qualify"},
        ],
        "runtime_pin_guard_run": RUNTIME_PIN_GUARD_RUN,
        "cut_off": "2026-12-20T00:00:00Z",
        "listing": {
            "taken_at": "2026-12-21T09:31:30Z",
            "files": ["main-runs-1"],
            "contending_workflows": ["ci-experiment.yml"],
        },
        "first_improvement_merge": {
            "item": "PP-1015",
            "commit": IMPROVEMENT_COMMIT,
            "merged_at": "2026-12-21T09:00:00Z",
        },
        "children_checked": {
            "items": ["PP-1015", "PP-1029"],
            "improvements": [
                {"item": "PP-1015", "number": 3, "pull_request": 260}
            ],
            "checked_at": "2026-12-21T09:30:00Z",
        },
        "api_reads": [
            api_read(
                "listing main-runs-1 repos/atomic/accelerator/actions/"
                "workflows/main.yml/runs?created=2026-12-01..2026-12-21"
                "&per_page=100",
                requests_made=2,
                counted_by="pages",
            ),
            ci_run_read(
                MAIN_RUN,
                started_at="2026-12-21T09:32:00Z",
                ended_at="2026-12-21T09:33:00Z",
            ),
            ci_run_read(
                "999/1",
                started_at="2026-12-21T09:33:00Z",
                ended_at="2026-12-21T09:33:10Z",
                outcome="failed",
                requests_made=3,
                detail="HTTP 410: the logs have expired",
            ),
        ],
        "pull_request_evidence": [
            {
                "run": PULL_REQUEST_RUN,
                "pull_request": 250,
                "evidence": "PR #250 merged after this run passed",
            }
        ],
        "contract_fixes": [
            {
                "commit": MARKER_COMMIT,
                "caused_by": LEFT_OUT_RED,
                "summary": "print the CPU count before the first task",
            }
        ],
        "contract_bugs": [
            {
                "bug": "PP-1050",
                "run": MAIN_RUN,
                "lane": {"leaf": "test:unit:tasks", "os": "ubuntu"},
                "summary": "the runner summary counts a rerun twice",
            }
        ],
        "misread_identities": [],
        "contending_runs": [{"run": CONTENDING_RUN, "kind": "probe"}],
        "ancestry_markers": [
            merged_marker(OPENING_MARKER, MARKER_COMMIT),
            unmerged_marker(UNMERGED_MARKER),
        ],
        "ancestry": [
            run_ancestry(MAIN_RUN, "2026-12-21T09:40:00Z"),
            run_ancestry(PULL_REQUEST_RUN, "2026-12-21T09:41:00Z"),
        ],
    }
    return document | overrides
