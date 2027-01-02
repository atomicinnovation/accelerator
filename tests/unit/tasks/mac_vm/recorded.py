"""Recorded answers of GitHub, changed so that a Mac VM job is in them."""

import copy
import json
from pathlib import Path
from typing import Any

from tasks.ci_experiment.mac_vm_label import MAC_VM_LABEL_PREFIX

FIXTURES = Path(__file__).parents[1] / "fixtures/mac-vm"
MAINTAINER = 16415
SOMEBODY_ELSE = 583231
DEPENDABOT = 49699333
RUN = 52797234232
COMMIT = "e5591026dc19b5f7df9a606ee75d0a18beee083a"
JOB = "test-unit-mac-vm"
LABEL = f"{MAC_VM_LABEL_PREFIX}{RUN}-unit"


def recorded(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text())


def mac_vm_job(**changes: object) -> dict[str, Any]:
    _, on_macos = recorded("jobs")
    return copy.deepcopy(on_macos) | {
        "name": "Run unit tests (Mac VM)",
        "labels": [LABEL],
        "status": "queued",
        "conclusion": None,
        **changes,
    }


def runner_environment(**changes: str) -> dict[str, str]:
    return {
        "GITHUB_ACTOR_ID": str(MAINTAINER),
        "GITHUB_EVENT_NAME": "pull_request",
        "GITHUB_JOB": JOB,
        "GITHUB_REPOSITORY": "atomicinnovation/accelerator",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_RUN_ID": str(RUN),
        "GITHUB_SHA": "f" * 40,
        "GITHUB_WORKFLOW_REF": (
            "atomicinnovation/accelerator/.github/workflows/main.yml"
            "@refs/pull/395/merge"
        ),
        **changes,
    }


def activity(kind: str, before: str, after: str, actor: int) -> dict[str, Any]:
    return {
        "activity_type": kind,
        "before": before,
        "after": after,
        "timestamp": "2026-12-30T16:58:40Z",
        "actor": {"id": actor},
    }


def told_by_gh(
    status: str, document: object = None, etag: str | None = None
) -> bytes:
    """Give what `gh api --include` prints, in the shape that was recorded.

    Its first line ends in another way than each header.
    """
    headers = ["Content-Type: application/json; charset=utf-8"]
    if etag:
        headers.append(f"Etag: {etag}")
    body = b"" if document is None else json.dumps(document).encode()
    head = "".join(f"{header}\r\n" for header in headers)
    return f"HTTP/2.0 {status}\n{head}\r\n".encode() + body
