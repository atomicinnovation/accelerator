from typing import Any

from tasks.shared.baseline_inventory.choices import CHOICES_FORMAT_VERSION

MAIN_RUN = "101/1"
PULL_REQUEST_RUN = "102/2"
LEFT_OUT_MACOS_5_CPUS = "103/1"
LEFT_OUT_RED = "104/1"
RUNTIME_PIN_GUARD_RUN = "105/1"
MARKER_COMMIT = "2022045a" + "0" * 32
FIX_COMMIT = "c" * 40
IMPROVEMENT_COMMIT = "d" * 40


def choices_document(**overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "format_version": CHOICES_FORMAT_VERSION,
        "repository": "atomic/accelerator",
        "the_set": [MAIN_RUN, PULL_REQUEST_RUN],
        "runs_left_out": [
            {
                "run": LEFT_OUT_MACOS_5_CPUS,
                "window_rule": "its macOS job ran on 5 CPUs",
            },
            {"run": LEFT_OUT_RED, "window_rule": "it did not qualify"},
        ],
        "runtime_pin_guard_run": RUNTIME_PIN_GUARD_RUN,
        "cut_off": "2026-12-20T00:00:00Z",
        "first_improvement_merge": {
            "item": "PP-1015",
            "commit": IMPROVEMENT_COMMIT,
            "merged_at": "2026-12-21T09:00:00Z",
        },
        "children_checked": {
            "items": ["PP-1015", "PP-1029"],
            "checked_at": "2026-12-21T09:30:00Z",
        },
        "api_reads": [
            {
                "at": "2026-12-21T09:31:00Z",
                "request": "repos/atomic/accelerator/actions/runs?branch=main",
                "outcome": "succeeded",
                "detail": None,
            },
            {
                "at": "2026-12-21T09:32:00Z",
                "request": "repos/atomic/accelerator/actions/runs/103/logs",
                "outcome": "failed",
                "detail": "HTTP 410: the logs have expired",
            },
        ],
        "pull_request_evidence": [
            {
                "run": PULL_REQUEST_RUN,
                "evidence": "PR #250 merged after this run passed",
            }
        ],
        "contract_fixes": [
            {
                "commit": FIX_COMMIT,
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
        "overlaps": [
            {
                "run": PULL_REQUEST_RUN,
                "overlapped_by": [{"run_id": 900, "kind": "probe"}],
            }
        ],
        "ancestry_markers": [{"name": "PP-1045", "commit": MARKER_COMMIT}],
        "ancestry": [
            {
                "run": MAIN_RUN,
                "recorded_at": "2026-12-21T09:40:00Z",
                "contains": [{"marker": "PP-1045", "contained": True}],
            },
            {
                "run": PULL_REQUEST_RUN,
                "recorded_at": "2026-12-21T09:41:00Z",
                "contains": [{"marker": "PP-1045", "contained": False}],
            },
        ],
    }
    return document | overrides
