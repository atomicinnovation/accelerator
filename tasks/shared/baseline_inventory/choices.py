import re
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime
from enum import StrEnum, unique
from pathlib import Path
from typing import Annotated, Final, Literal, Self

from pydantic import Field, ValidationError, model_validator
from pydantic_core import ErrorDetails

from tasks.shared.baseline_inventory.errors import (
    IncompleteRecordedChoicesError,
    UnreadableRecordedChoicesError,
)
from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    CommitSha,
    LaneKey,
)

CHOICES_FORMAT_VERSION: Final = 3
CHOICES_FILE_NAME: Final = "PP-1014-baseline-inventory-choices.json"

type NonNegativeCount = Annotated[int, Field(ge=0)]
type PositiveNumber = Annotated[int, Field(gt=0)]


def recorded_instant(at: datetime) -> str:
    return f"{at.astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}"


class TimeSpan(RecordModel):
    started_at: datetime
    ended_at: datetime

    @model_validator(mode="after")
    def ends_after_it_starts(self) -> Self:
        if self.ended_at < self.started_at:
            message = (
                f"the span ends before it starts: {self.ended_at.isoformat()} "
                f"precedes {self.started_at.isoformat()}"
            )
            raise ValueError(message)
        return self

    def meets(self, other: TimeSpan) -> bool:
        return (
            self.started_at <= other.ended_at
            and other.started_at <= self.ended_at
        )


@unique
class LeftOutReason(StrEnum):
    BEFORE_OPENING_MARKER = "before-opening-marker"
    AFTER_FIRST_IMPROVEMENT_MERGE = "after-first-improvement-merge"
    AFTER_THE_CUT_OFF = "after-the-cut-off"
    EXPERIMENT_BRANCH = "experiment-branch"
    PULL_REQUEST_NAMES_AN_IMPROVEMENT = "pull-request-names-an-improvement"
    DOES_NOT_QUALIFY = "does-not-qualify"
    SUPERSEDED_SCHEDULED_RUN = "superseded-scheduled-run"
    UNVERIFIABLE_PULL_REQUEST_HEAD = "unverifiable-pull-request-head"

    @property
    def is_window_rule(self) -> bool:
        return self not in {
            LeftOutReason.DOES_NOT_QUALIFY,
            LeftOutReason.SUPERSEDED_SCHEDULED_RUN,
            LeftOutReason.UNVERIFIABLE_PULL_REQUEST_HEAD,
        }


class LeftOutRun(RecordModel):
    run: AttemptId
    reason: LeftOutReason


class WindowOpening(RecordModel):
    opening_run: AttemptId
    opening_marker: str


class RunListing(RecordModel):
    taken_at: datetime
    files: tuple[str, ...] = Field(min_length=1)
    contending_workflows: tuple[str, ...]


class ImprovementMerge(RecordModel):
    item: str
    commit: CommitSha
    merged_at: datetime


class Improvement(RecordModel):
    item: str
    number: PositiveNumber
    pull_request: PositiveNumber | None


class ChildrenChecked(RecordModel):
    items: tuple[str, ...]
    improvements: tuple[Improvement, ...]
    checked_at: datetime


@unique
class ApiReadOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@unique
class RequestCountSource(StrEnum):
    TOOL = "tool"
    PAGES = "pages"
    SINGLE_REQUEST = "single-request"
    RATE_LIMIT = "rate-limit"
    COPY_MANIFEST = "copy-manifest"


class ApiRead(RecordModel):
    span: TimeSpan
    request: str
    outcome: ApiReadOutcome
    requests_made: NonNegativeCount
    counted_by: RequestCountSource
    fetched: AttemptId | None
    detail: str | None


class PullRequestEvidence(RecordModel):
    run: AttemptId
    pull_request: PositiveNumber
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


_DAMAGED_SPAN: Final = re.compile("\ufffd+")


def _in_place_of_each_damaged_span(
    as_read: str, as_ran: str
) -> tuple[str, ...] | None:
    intact = (re.escape(part) for part in _DAMAGED_SPAN.split(as_read))
    ran = re.fullmatch("(.*?)".join(intact), as_ran, re.DOTALL)
    return None if ran is None else ran.groups()


class MisreadIdentity(RecordModel):
    run: AttemptId
    lane: LaneKey
    as_read: str
    as_ran: str
    cause: str

    @model_validator(mode="after")
    def differs_only_where_the_log_was_damaged(self) -> Self:
        spans = _DAMAGED_SPAN.findall(self.as_read)
        if not spans:
            message = (
                f"the misread identity {self.as_read!r} holds no U+FFFD, so "
                f"the runner's log did not damage it; record only an "
                f"identity whose log shows U+FFFD where a character ran"
            )
            raise ValueError(message)
        if _DAMAGED_SPAN.search(self.as_ran):
            message = (
                f"as_ran holds U+FFFD: {self.as_ran!r}; record as as_ran "
                f"the identity that ran, with no character damaged"
            )
            raise ValueError(message)
        ran = _in_place_of_each_damaged_span(self.as_read, self.as_ran)
        if ran is None:
            message = (
                f"as_ran {self.as_ran!r} differs from as_read outside its "
                f"U+FFFD spans; record as as_ran the identity that ran, "
                f"which differs from as_read only where the log was damaged"
            )
            raise ValueError(message)
        for span, character in zip(spans, ran, strict=True):
            self._refuse_a_character_its_span_cannot_stand_for(span, character)
        return self

    def _refuse_a_character_its_span_cannot_stand_for(
        self, span: str, character: str
    ) -> None:
        if len(character) != 1:
            message = (
                f"as_ran {self.as_ran!r} gives {character!r} in place of a "
                f"U+FFFD span of {self.as_read!r}; record exactly one "
                f"character in place of each U+FFFD span"
            )
            raise ValueError(message)
        width = len(character.encode())
        if width < len(span):
            bytes_ = "byte" if width == 1 else "bytes"
            message = (
                f"{character!r} takes {width} {bytes_} in UTF-8, fewer than "
                f"its span of {len(span)} U+FFFD in {self.as_read!r}, each "
                f"of which stands for at least one damaged byte; record the "
                f"character that ran there"
            )
            raise ValueError(message)


@unique
class ContendingRunKind(StrEnum):
    EXPERIMENT = "experiment"
    PROBE = "probe"
    HARNESS = "harness"


class ContendingRun(RecordModel):
    run: AttemptId
    kind: ContendingRunKind


class Merged(RecordModel):
    standing: Literal["merged"] = "merged"
    commit: CommitSha
    merged_at: datetime


class NotMerged(RecordModel):
    standing: Literal["not merged"] = "not merged"
    checked_at: datetime


type MarkerMerge = Annotated[
    Merged | NotMerged, Field(discriminator="standing")
]


class AncestryMarker(RecordModel):
    name: str
    merge: MarkerMerge


class MarkerContainment(RecordModel):
    marker: str
    contained: bool


class RunAncestry(RecordModel):
    run: AttemptId
    recorded_at: datetime
    contains: tuple[MarkerContainment, ...]

    def records(self, marker: str) -> bool:
        return any(each.marker == marker for each in self.contains)


class RecordedChoices(RecordModel):
    format_version: Literal[3] = CHOICES_FORMAT_VERSION
    repository: str
    window_opening: WindowOpening
    the_set: tuple[AttemptId, ...]
    runs_left_out: tuple[LeftOutRun, ...]
    runtime_pin_guard_run: AttemptId
    cut_off: datetime
    listing: RunListing
    first_improvement_merge: ImprovementMerge | None
    children_checked: ChildrenChecked
    api_reads: tuple[ApiRead, ...]
    pull_request_evidence: tuple[PullRequestEvidence, ...]
    contract_fixes: tuple[ContractFix, ...]
    contract_bugs: tuple[ContractBug, ...]
    misread_identities: tuple[MisreadIdentity, ...]
    contending_runs: tuple[ContendingRun, ...]
    ancestry_markers: tuple[AncestryMarker, ...]
    ancestry: tuple[RunAncestry, ...]

    @model_validator(mode="after")
    def accounts_for_every_run(self) -> Self:
        self._refuse_runs_named_twice()
        self._refuse_runs_in_no_list()
        self._refuse_fetches_of_runs_in_no_list()
        self._refuse_runs_in_the_set_with_no_ancestry()
        self._refuse_unknown_markers()
        self._refuse_unmerged_markers_recorded_as_contained()
        self._refuse_set_runs_missing_a_marker()
        self._refuse_an_unvouched_window_opening()
        self._refuse_runs_left_out_before_an_unrecorded_marker()
        self._refuse_contract_fixes_of_no_merged_marker()
        self._refuse_identities_corrected_twice()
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

    def ancestry_of(self, run: AttemptId) -> RunAncestry | None:
        for ancestry in self.ancestry:
            if ancestry.run == run:
                return ancestry
        return None

    def _named_runs(self) -> Iterator[tuple[str, AttemptId]]:
        for evidence in self.pull_request_evidence:
            yield "pull_request_evidence", evidence.run
        for fix in self.contract_fixes:
            yield "contract_fixes", fix.caused_by
        for bug in self.contract_bugs:
            yield "contract_bugs", bug.run
        for misread in self.misread_identities:
            yield "misread_identities", misread.run
        for ancestry in self.ancestry:
            yield "ancestry", ancestry.run
        yield "window_opening", self.window_opening.opening_run

    def _merged_markers(self) -> dict[str, Merged]:
        return {
            marker.name: marker.merge
            for marker in self.ancestry_markers
            if isinstance(marker.merge, Merged)
        }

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

    def _refuse_fetches_of_runs_in_no_list(self) -> None:
        for read in self.api_reads:
            if (
                read.outcome is ApiReadOutcome.SUCCEEDED
                and read.fetched is not None
                and read.fetched not in self.accounted_runs
            ):
                raise IncompleteRecordedChoicesError(
                    f"api_reads fetched run {read.fetched} "
                    f"({read.request!r}), which is not in the_set, "
                    f"runs_left_out or runtime_pin_guard_run; record the run "
                    f"in one of them"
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

    def _refuse_unmerged_markers_recorded_as_contained(self) -> None:
        merged = self._merged_markers()
        for ancestry in self.ancestry:
            for containment in ancestry.contains:
                if containment.contained and containment.marker not in merged:
                    raise IncompleteRecordedChoicesError(
                        f"the ancestry of run {ancestry.run} records marker "
                        f"{containment.marker!r} as contained, but the "
                        f"marker is not merged; record contained: false"
                    )

    def _refuse_set_runs_missing_a_marker(self) -> None:
        for run in self.the_set:
            ancestry = self.ancestry_of(run)
            if ancestry is None:
                continue
            for marker in self.ancestry_markers:
                if not ancestry.records(marker.name):
                    raise IncompleteRecordedChoicesError(
                        f"the ancestry of run {run} in the_set records no "
                        f"containment of marker {marker.name!r}; record "
                        f"whether its commit contains it"
                    )

    def _refuse_an_unvouched_window_opening(self) -> None:
        marker = self.window_opening.opening_marker
        if marker not in {each.name for each in self.ancestry_markers}:
            raise IncompleteRecordedChoicesError(
                f"the window is opened by marker {marker!r}, which "
                f"ancestry_markers does not list; record the marker in "
                f"ancestry_markers or correct its name"
            )
        if marker not in self._merged_markers():
            raise IncompleteRecordedChoicesError(
                f"the window is opened by marker {marker!r}, which is not "
                f"merged; record the merged marker that opens the window"
            )

    def _refuse_runs_left_out_before_an_unrecorded_marker(self) -> None:
        marker = self.window_opening.opening_marker
        for left_out in self.runs_left_out:
            if left_out.reason is not LeftOutReason.BEFORE_OPENING_MARKER:
                continue
            ancestry = self.ancestry_of(left_out.run)
            if ancestry is None or not ancestry.records(marker):
                raise IncompleteRecordedChoicesError(
                    f"run {left_out.run} is left out as "
                    f"{left_out.reason}, but its ancestry records no "
                    f"containment of the opening marker {marker!r}; record "
                    f"whether its commit contains it"
                )

    def _refuse_contract_fixes_of_no_merged_marker(self) -> None:
        commits = {merge.commit for merge in self._merged_markers().values()}
        for fix in self.contract_fixes:
            if fix.commit not in commits:
                raise IncompleteRecordedChoicesError(
                    f"contract fix {fix.summary!r} names commit "
                    f"{fix.commit}, which is no merged marker's commit; "
                    f"record the fix's merge in ancestry_markers"
                )

    def _refuse_identities_corrected_twice(self) -> None:
        corrected = Counter(
            (misread.run, misread.lane, misread.as_read)
            for misread in self.misread_identities
        )
        for (run, lane, as_read), times in corrected.items():
            if times > 1:
                raise IncompleteRecordedChoicesError(
                    f"the misread identity {as_read!r} of run {run}, lane "
                    f"{lane.leaf} on {lane.os}, is corrected {times} times; "
                    f"record one correction of it"
                )


_REMEDY = "correct the recorded choices and run the task again"


def _problem(error: ErrorDetails) -> str:
    location = ".".join(str(part) for part in error["loc"]) or "choices"
    return f"  {location}: {error['msg']}"


def parse_choices(text: str, *, source: Path) -> RecordedChoices:
    try:
        return RecordedChoices.model_validate_json(text)
    except ValidationError as error:
        problems = "\n".join(_problem(each) for each in error.errors())
        raise UnreadableRecordedChoicesError(
            f"{source} is not readable recorded choices:\n{problems}\n{_REMEDY}"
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
