"""The diff that an approval covers, and whether a pull request still has it."""

import json
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from approval_forge import (
    NOT_FOUND,
    ForgeError,
    GitHub,
    PullRequest,
    RefusedComparisonError,
)
from diff_fingerprint import (
    Fingerprint,
    IncomparableError,
    Part,
    differing_paths,
    digest_of,
    fingerprint_of,
)

INTEGRATIONS = ".accelerator/state/integrations"
SECONDS_BETWEEN_READS = 10
READS_AFTER_A_PUSH = 6
DIFFS_AFTER_A_PUSH = 3


@dataclass(frozen=True)
class Landing:
    run_dir: Path
    key: str
    forge: GitHub
    tracker: Callable[[], str]
    wait: Callable[[float], None]

    def pull_request_after_a_push(
        self, number: object, commit: str
    ) -> PullRequest:
        pull_request = self.forge.pull_request(number)
        for _ in range(READS_AFTER_A_PUSH - 1):
            if pull_request.head == commit:
                break
            self.wait(SECONDS_BETWEEN_READS)
            pull_request = self.forge.pull_request(number)
        return pull_request

    def store_diff(self, pull_request: PullRequest, commit: str) -> str:
        parts = self._whole_diff(pull_request, commit)
        file = self._parts_file(commit)
        file.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", dir=file.parent, delete=False
        ) as handle:
            json.dump(parts, handle, indent=2)
        Path(handle.name).replace(file)
        return digest_of(parts)

    def paths_not_covered(
        self, approval: dict[str, object], pull_request: PullRequest
    ) -> list[str]:
        tracker = self.tracker()
        return differing_paths(
            self._approved_parts(approval),
            self._whole_diff_after_a_push(pull_request),
            lambda path: is_sync_record(path, tracker),
        )

    def paths_that_differ(
        self, approval: dict[str, object], pull_request: PullRequest
    ) -> list[str]:
        return differing_paths(
            self._approved_parts(approval),
            self._whole_diff(pull_request, pull_request.head),
        )

    def _whole_diff_after_a_push(
        self, pull_request: PullRequest
    ) -> dict[str, Part]:
        for _ in range(DIFFS_AFTER_A_PUSH - 1):
            try:
                return self._whole_diff(pull_request, pull_request.head)
            except RefusedComparisonError as refusal:
                if refusal.status != NOT_FOUND:
                    raise
                self.wait(SECONDS_BETWEEN_READS)
        return self._whole_diff(pull_request, pull_request.head)

    def _approved_parts(self, approval: dict[str, object]) -> dict[str, Part]:
        if "diff" not in approval:
            raise IncomparableError(
                approval.get("without_diff", "the approval holds no diff")
            )
        try:
            parts = json.loads(self._parts_file(approval["seen"]).read_text())
        except (OSError, ValueError) as error:
            raise IncomparableError(
                "the approved diff cannot be read"
            ) from error
        if digest_of(parts) != approval["diff"]:
            raise IncomparableError("the file is not the approved diff")
        return parts

    def _whole_diff(
        self, pull_request: PullRequest, commit: str
    ) -> dict[str, Part]:
        fingerprint = fingerprint_of(self.forge.diff(pull_request.base, commit))
        if not self._is_whole(fingerprint, pull_request, commit):
            raise IncomparableError("GitHub does not give the whole diff")
        return fingerprint.parts

    def _is_whole(
        self, fingerprint: Fingerprint, pull_request: PullRequest, commit: str
    ) -> bool:
        if (
            commit == pull_request.head
            and fingerprint.size == pull_request.size
        ):
            return True
        listed = self.forge.listed_size(pull_request.base, commit)
        if listed is None:
            return False
        files, additions, deletions = listed
        return (
            len(fingerprint.parts) == files
            and fingerprint.additions >= additions
            and fingerprint.deletions >= deletions
        )

    def _parts_file(self, commit: str) -> Path:
        item = self.run_dir / "items" / self.key
        return item / "approved-diffs" / f"{commit}.json"


def is_sync_record(path: str, tracker: str) -> bool:
    record = PurePosixPath(INTEGRATIONS, tracker, "last-sync")
    entry = PurePosixPath(path)
    return bool(tracker) and (
        entry == record.with_suffix(".json")
        or (entry.parent == record and entry.suffix == ".json")
    )


def configured_tracker() -> str:
    try:
        result = subprocess.run(
            ["accelerator", "config", "work", "integration"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        raise ForgeError(f"the tracker cannot be read: {error}") from error
    if result.returncode:
        raise ForgeError(f"the tracker cannot be read: {result.stderr.strip()}")
    return result.stdout.strip()
