"""The diff that an approval covers, and whether a pull request still has it."""

import json
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from approval_forge import GitHub, PullRequest
from diff_fingerprint import (
    Fingerprint,
    IncomparableError,
    Part,
    digest_of,
    fingerprint_of,
)

SECONDS_BETWEEN_READS = 10
READS_AFTER_A_PUSH = 6


@dataclass(frozen=True)
class Landing:
    run_dir: Path
    key: str
    forge: GitHub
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
