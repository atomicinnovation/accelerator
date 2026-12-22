from collections import Counter
from collections.abc import Iterator
from datetime import datetime
from enum import StrEnum, unique
from pathlib import Path
from typing import Annotated, Final, Literal, Self

from pydantic import StringConstraints, ValidationError, model_validator

from tasks.shared.baseline_inventory.errors import (
    IncompleteRecordedChoicesError,
    UnreadableRecordedChoicesError,
)
from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.ci_timing.api_resources import COMMIT_SHA_PATTERN
from tasks.shared.ci_timing.baseline_inventory import AttemptId, LaneKey

CHOICES_FORMAT_VERSION: Final = 1
CHOICES_FILE_NAME: Final = "PP-1014-baseline-inventory-choices.json"

type CommitSha = Annotated[
    str, StringConstraints(pattern=f"^{COMMIT_SHA_PATTERN}$")
]


class LeftOutRun(RecordModel):
    run: AttemptId
    window_rule: str


class ImprovementMerge(RecordModel):
    item: str
    commit: CommitSha
    merged_at: datetime


class ChildrenChecked(RecordModel):
    items: tuple[str, ...]
    checked_at: datetime


@unique
class ApiReadOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ApiRead(RecordModel):
    at: datetime
    request: str
    outcome: ApiReadOutcome
    detail: str | None


class PullRequestEvidence(RecordModel):
    run: AttemptId
    evidence: str


class ContractFix(RecordModel):
    commit: CommitSha
    caused_by: AttemptId
    summary: str


class ContractBug(RecordModel):
    bug: str
    run: AttemptId
    lane: LaneKey
    summary: str


@unique
class OverlapKind(StrEnum):
    EXPERIMENT = "experiment"
    PROBE = "probe"
    HARNESS = "harness"


class OverlappingRun(RecordModel):
    run_id: int
    kind: OverlapKind


class Overlap(RecordModel):
    run: AttemptId
    overlapped_by: tuple[OverlappingRun, ...]


class AncestryMarker(RecordModel):
    name: str
    commit: CommitSha


class MarkerContainment(RecordModel):
    marker: str
    contained: bool


class RunAncestry(RecordModel):
    run: AttemptId
    recorded_at: datetime
    contains: tuple[MarkerContainment, ...]


class RecordedChoices(RecordModel):
    format_version: Literal[1] = CHOICES_FORMAT_VERSION
    repository: str
    the_set: tuple[AttemptId, ...]
    runs_left_out: tuple[LeftOutRun, ...]
    runtime_pin_guard_run: AttemptId
    cut_off: datetime
    first_improvement_merge: ImprovementMerge | None
    children_checked: ChildrenChecked
    api_reads: tuple[ApiRead, ...]
    pull_request_evidence: tuple[PullRequestEvidence, ...]
    contract_fixes: tuple[ContractFix, ...]
    contract_bugs: tuple[ContractBug, ...]
    overlaps: tuple[Overlap, ...]
    ancestry_markers: tuple[AncestryMarker, ...]
    ancestry: tuple[RunAncestry, ...]

    @model_validator(mode="after")
    def accounts_for_every_run(self) -> Self:
        self._refuse_runs_named_twice()
        self._refuse_runs_in_no_list()
        self._refuse_runs_in_the_set_with_no_ancestry()
        self._refuse_unknown_markers()
        return self

    @property
    def accounted_runs(self) -> frozenset[AttemptId]:
        return frozenset(
            {
                *self.the_set,
                *(left_out.run for left_out in self.runs_left_out),
                self.runtime_pin_guard_run,
            }
        )

    def _named_runs(self) -> Iterator[tuple[str, AttemptId]]:
        for evidence in self.pull_request_evidence:
            yield "pull_request_evidence", evidence.run
        for fix in self.contract_fixes:
            yield "contract_fixes", fix.caused_by
        for bug in self.contract_bugs:
            yield "contract_bugs", bug.run
        for overlap in self.overlaps:
            yield "overlaps", overlap.run
        for ancestry in self.ancestry:
            yield "ancestry", ancestry.run

    def _refuse_runs_named_twice(self) -> None:
        named = Counter(
            (
                *self.the_set,
                *(left_out.run for left_out in self.runs_left_out),
                self.runtime_pin_guard_run,
            )
        )
        for run, times in named.items():
            if times > 1:
                raise IncompleteRecordedChoicesError(
                    f"run {run} is named more than once in the_set, "
                    f"runs_left_out and runtime_pin_guard_run; record it "
                    f"once, in one of them"
                )

    def _refuse_runs_in_no_list(self) -> None:
        for field, run in self._named_runs():
            if run not in self.accounted_runs:
                raise IncompleteRecordedChoicesError(
                    f"{field} names run {run}, which is not in the_set, "
                    f"runs_left_out or runtime_pin_guard_run; record the run "
                    f"in one of them or correct its id"
                )

    def _refuse_runs_in_the_set_with_no_ancestry(self) -> None:
        recorded = {ancestry.run for ancestry in self.ancestry}
        for run in self.the_set:
            if run not in recorded:
                raise IncompleteRecordedChoicesError(
                    f"run {run} in the_set has no ancestry; record whether "
                    f"its commit contains each of the ancestry_markers"
                )

    def _refuse_unknown_markers(self) -> None:
        markers = {marker.name for marker in self.ancestry_markers}
        for ancestry in self.ancestry:
            for containment in ancestry.contains:
                if containment.marker not in markers:
                    raise IncompleteRecordedChoicesError(
                        f"the ancestry of run {ancestry.run} names marker "
                        f"{containment.marker!r}, which ancestry_markers "
                        f"does not list; record the marker in "
                        f"ancestry_markers or correct its name"
                    )


_REMEDY = "correct the recorded choices and run the task again"


def parse_choices(text: str, *, source: Path) -> RecordedChoices:
    try:
        return RecordedChoices.model_validate_json(text)
    except ValidationError as error:
        first = error.errors()[0]
        location = ".".join(str(part) for part in first["loc"]) or "choices"
        raise UnreadableRecordedChoicesError(
            f"{source} is not readable recorded choices: {location}: "
            f"{first['msg']}; {_REMEDY}"
        ) from error


def read_choices(path: Path) -> RecordedChoices:
    try:
        text = path.read_text()
    except FileNotFoundError as error:
        raise UnreadableRecordedChoicesError(
            f"{path} could not be read: {error.strerror}; record the "
            f"choices at that path or name their file with --choices"
        ) from error
    except OSError as error:
        raise UnreadableRecordedChoicesError(
            f"{path} could not be read: {error.strerror}; {_REMEDY}"
        ) from error
    return parse_choices(text, source=path)
