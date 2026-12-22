import json
import re
from dataclasses import dataclass
from typing import Self, override

from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import (
    InvalidRunReferenceError,
    NoSavedCopyError,
)
from tasks.shared.ci_timing.transport import ApiTransport, MediaType

_REFERENCE = re.compile(r"(?P<run>[1-9]\d*)(?:/(?P<attempt>[1-9]\d*))?")


@dataclass(frozen=True, slots=True)
class RunReference:
    run_id: int
    attempt: int | None

    @classmethod
    def parse(cls, text: str) -> Self:
        if (match := _REFERENCE.fullmatch(text)) is None:
            raise InvalidRunReferenceError(
                f"{text!r} is not a run reference: give <run-id> or "
                f"<run-id>/<attempt>"
            )
        attempt = match["attempt"]
        return cls(int(match["run"]), None if attempt is None else int(attempt))

    @override
    def __str__(self) -> str:
        if self.attempt is None:
            return str(self.run_id)
        return f"{self.run_id}/{self.attempt}"


@dataclass(frozen=True, slots=True)
class RunAddress:
    repository: str
    run_id: int
    attempt: int

    @property
    def run_endpoint(self) -> str:
        return run_endpoint(self.repository, self.run_id)

    @override
    def __str__(self) -> str:
        return f"{self.run_id}/{self.attempt}"


def run_endpoint(repository: str, run_id: int) -> str:
    return f"repos/{repository}/actions/runs/{run_id}"


def resolve_attempt(
    reference: RunReference,
    repository: str,
    transport: ApiTransport,
    source: CopySource,
    *,
    offline: bool,
) -> RunAddress:
    if reference.attempt is not None:
        return RunAddress(repository, reference.run_id, reference.attempt)
    if offline or not source.writable:
        return RunAddress(
            repository,
            reference.run_id,
            _latest_saved_attempt(reference.run_id, source),
        )
    run = json.loads(
        transport.get(
            run_endpoint(repository, reference.run_id), MediaType.JSON
        )
    )
    return RunAddress(repository, reference.run_id, int(run["run_attempt"]))


def _latest_saved_attempt(run_id: int, source: CopySource) -> int:
    if saved := source.saved_attempts(run_id):
        return saved[-1]
    raise NoSavedCopyError(
        f"no saved copy of run {run_id} under {source.root}; "
        f"{source.remedy(str(run_id))}"
    )
