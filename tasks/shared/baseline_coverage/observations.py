from collections.abc import Container, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, unique
from typing import override

from tasks.shared.baseline_coverage.places import Place, ScheduledWorkflow
from tasks.shared.baseline_coverage.runs import (
    ClassifiedRun,
    PipelineRun,
    RunStandings,
    ScheduledRun,
    jobs_not_completed,
)
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    CheckKey,
    LaneKey,
    Pipeline,
    StepCommandCheck,
    TestReference,
    attempt_id_of,
    check_keys_of,
    lane_references_of,
)
from tasks.shared.ci_timing.record import (
    JobRecord,
    LaneRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reading,
    Reported,
)

type LaneReferences = Reading[frozenset[TestReference]]


@dataclass(frozen=True, slots=True)
class LaneShown:
    references: LaneReferences
    count: Reading[int]
    jobs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class JobOs:
    @override
    def __str__(self) -> str:
        return "os"


@dataclass(frozen=True, slots=True)
class JobLanes:
    @override
    def __str__(self) -> str:
        return "lanes"


@dataclass(frozen=True, slots=True)
class JobTasks:
    @override
    def __str__(self) -> str:
        return "tasks"


@dataclass(frozen=True, slots=True)
class LaneIdentities:
    leaf: str

    @override
    def __str__(self) -> str:
        return f"lane {self.leaf} identities"


@dataclass(frozen=True, slots=True)
class LaneCount:
    leaf: str

    @override
    def __str__(self) -> str:
        return f"lane {self.leaf} count"


@dataclass(frozen=True, slots=True)
class StepCommand:
    step: str

    @override
    def __str__(self) -> str:
        return f"step {self.step} command"


type ReadingSubject = (
    JobOs | JobLanes | JobTasks | LaneIdentities | LaneCount | StepCommand
)


@dataclass(frozen=True, slots=True)
class ReadingNotReported:
    run: AttemptId
    job: str
    os: OperatingSystem | None
    subject: ReadingSubject
    reason: NotReportedReason

    @property
    def described(self) -> str:
        return (
            f"in {self.run}, job {self.job}, {self.subject} not reported: "
            f"{self.reason}"
        )

    def _on(self, os: OperatingSystem) -> bool:
        return self.os in (os, None)

    def could_hide_lane(self, lane: LaneKey) -> bool:
        return self._on(lane.os) and isinstance(self.subject, JobOs | JobLanes)

    def could_hide_reference_in(self, lane: LaneKey) -> bool:
        return self.could_hide_lane(lane) or (
            self._on(lane.os) and self.subject == LaneIdentities(lane.leaf)
        )

    def could_hide_check(self, check: CheckKey) -> bool:
        return self._on(check.os) and (
            isinstance(self.subject, JobOs | JobTasks)
            or (
                isinstance(self.subject, StepCommand)
                and isinstance(check.subject, StepCommandCheck)
            )
        )


@dataclass(frozen=True, slots=True)
class RunShows:
    run: AttemptId
    lanes: Mapping[LaneKey, LaneShown]
    checks: Mapping[CheckKey, tuple[str, ...]]
    not_reported: tuple[ReadingNotReported, ...]


def sole_leg_count(legs: Sequence[LaneRecord]) -> Reading[int]:
    if len(legs) == 1:
        return legs[0].count
    for leg in legs:
        if isinstance(leg.identities, NotReported):
            return leg.identities
    raise ValueError("a lane of several legs is counted by its references")


@dataclass(frozen=True, slots=True)
class _JobOnOs:
    job: JobRecord
    os: OperatingSystem


@dataclass(frozen=True, slots=True)
class _Leg:
    job: str
    record: LaneRecord


def _lane_count(
    references: LaneReferences, legs: Sequence[_Leg]
) -> Reading[int]:
    for leg in legs:
        if isinstance(leg.record.count, NotReported):
            return leg.record.count
    if isinstance(references, Reported):
        return Reported(value=len(references.value))
    return sole_leg_count([leg.record for leg in legs])


class _EveryLane:
    def __contains__(self, lane: object) -> bool:
        return True


_EVERY_LANE = _EveryLane()

type LanesShown = dict[LaneKey, LaneShown]
type ChecksShown = dict[CheckKey, tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class _RunReading:
    run: PipelineRun | ScheduledRun

    @property
    def attempt(self) -> AttemptId:
        return attempt_id_of(self.run.record)

    def _not_reported(
        self,
        job: JobRecord,
        os: OperatingSystem | None,
        subject: ReadingSubject,
        reason: NotReportedReason,
    ) -> ReadingNotReported:
        return ReadingNotReported(self.attempt, job.name, os, subject, reason)

    def _jobs_read(self) -> tuple[JobRecord, ...]:
        scheduled = isinstance(self.run, ScheduledRun)
        return tuple(
            job
            for job in self.run.record.jobs
            if job.ran
            and not job.asks_for_a_mac_vm
            and (job.completed or not scheduled)
        )

    def _jobs_on_os(self) -> tuple[_JobOnOs, ...]:
        return tuple(
            _JobOnOs(job, job.os.value)
            for job in self._jobs_read()
            if isinstance(job.os, Reported)
        )

    def os_not_reported(self) -> list[ReadingNotReported]:
        return [
            self._not_reported(job, None, JobOs(), job.os.reason)
            for job in self._jobs_read()
            if isinstance(job.os, NotReported)
        ]

    def lanes(
        self, wanted: Container[LaneKey]
    ) -> tuple[LanesShown, list[ReadingNotReported]]:
        readable: list[JobRecord] = []
        legs: dict[LaneKey, list[_Leg]] = {}
        not_reported: list[ReadingNotReported] = []
        for on_os in self._jobs_on_os():
            job = on_os.job
            if isinstance(job.lanes, NotReported):
                not_reported.append(
                    self._not_reported(
                        job, on_os.os, JobLanes(), job.lanes.reason
                    )
                )
                continue
            readable.append(job)
            for leg in job.lanes.value:
                lane = LaneKey(leaf=leg.leaf, os=on_os.os)
                if lane not in wanted:
                    continue
                legs.setdefault(lane, []).append(_Leg(job.name, leg))
                not_reported.extend(self._leg_not_reported(on_os, leg))
        references = lane_references_of(
            self.run.record.model_copy(update={"jobs": tuple(readable)})
        )
        shown = {
            lane: LaneShown(
                references=references[lane],
                count=_lane_count(references[lane], lane_legs),
                jobs=tuple(dict.fromkeys(leg.job for leg in lane_legs)),
            )
            for lane, lane_legs in legs.items()
        }
        return shown, not_reported

    def _leg_not_reported(
        self, on_os: _JobOnOs, leg: LaneRecord
    ) -> list[ReadingNotReported]:
        readings: dict[ReadingSubject, Reading[object]] = {
            LaneIdentities(leg.leaf): leg.identities,
            LaneCount(leg.leaf): leg.count,
        }
        return [
            self._not_reported(on_os.job, on_os.os, subject, reading.reason)
            for subject, reading in readings.items()
            if isinstance(reading, NotReported)
        ]

    def checks(self) -> tuple[ChecksShown, list[ReadingNotReported]]:
        checks: ChecksShown = {}
        not_reported: list[ReadingNotReported] = []
        for on_os in self._jobs_on_os():
            job = on_os.job
            if isinstance(job.tasks, NotReported):
                not_reported.append(
                    self._not_reported(
                        job, on_os.os, JobTasks(), job.tasks.reason
                    )
                )
            else:
                for check in check_keys_of(job):
                    checks[check] = (*checks.get(check, ()), job.name)
            not_reported.extend(self._steps_not_reported(on_os))
        return checks, not_reported

    def _steps_not_reported(self, on_os: _JobOnOs) -> list[ReadingNotReported]:
        return [
            self._not_reported(
                on_os.job,
                on_os.os,
                StepCommand(step.name),
                step.command.reason,
            )
            for step in on_os.job.steps
            if isinstance(step.command, NotReported)
            and step.command.reason
            is not NotReportedReason.GITHUB_SUPPLIED_STEP
        ]


def what_run_shows(run: ClassifiedRun) -> RunShows:
    return _what_run_shows(run, _EVERY_LANE)


def _what_run_shows(
    run: ClassifiedRun, lanes: Container[LaneKey] | None
) -> RunShows:
    reading = _RunReading(run)
    lanes_shown: LanesShown = {}
    lanes_not_reported: list[ReadingNotReported] = []
    if lanes is not None:
        lanes_shown, lanes_not_reported = reading.lanes(lanes)
    checks, checks_not_reported = reading.checks()
    return RunShows(
        run=reading.attempt,
        lanes=lanes_shown,
        checks=checks,
        not_reported=(
            *reading.os_not_reported(),
            *lanes_not_reported,
            *checks_not_reported,
        ),
    )


def no_counted_run_of(place: Place) -> str:
    return f"no counted run of {place} in the set"


@dataclass(frozen=True, slots=True)
class Sighting:
    run: AttemptId
    place: Place
    os: OperatingSystem
    jobs: tuple[str, ...]


@unique
class LaneComparison(StrEnum):
    BASELINE_COUNT = "baseline count"
    EXPECTED_COUNT = "expected count"


@dataclass(frozen=True, slots=True)
class ComparedRun:
    shows: RunShows
    answers_for: frozenset[LaneKey]
    compared_with: LaneComparison


@dataclass(frozen=True, slots=True)
class RunsShown:
    counted: Mapping[Place, tuple[RunShows, ...]]
    sources: Mapping[Place, tuple[RunShows, ...]]
    checks_not_counted: Mapping[AttemptId, tuple[CheckKey, ...]]
    compared_runs: Mapping[Pipeline, tuple[ComparedRun, ...]]

    def _shown_in(self, place: Place) -> tuple[RunShows, ...]:
        return (*self.counted.get(place, ()), *self.sources.get(place, ()))

    def sightings_of_reference(
        self, reference: TestReference, pipeline: Pipeline
    ) -> tuple[Sighting, ...]:
        lane = LaneKey(leaf=reference.leaf, os=reference.os)
        return tuple(
            Sighting(shows.run, pipeline, reference.os, shown.jobs)
            for shows in self._shown_in(pipeline)
            if (shown := shows.lanes.get(lane)) is not None
            and isinstance(shown.references, Reported)
            and reference in shown.references.value
        )

    def sightings_of_check(
        self, check: CheckKey, place: Place
    ) -> tuple[Sighting, ...]:
        return tuple(
            Sighting(shows.run, place, check.os, jobs)
            for shows in self._shown_in(place)
            if (jobs := shows.checks.get(check)) is not None
        )

    def has_counted_run(self, place: Place) -> bool:
        return bool(self.counted.get(place))

    def lane_counts(self, pipeline: Pipeline) -> tuple[ComparedRun, ...]:
        return tuple(self.compared_runs.get(pipeline, ()))


@dataclass(frozen=True, slots=True)
class _SourceRun:
    run: ClassifiedRun
    lanes: frozenset[LaneKey]


def _source_runs(
    standings: RunStandings, counted: Container[AttemptId]
) -> tuple[_SourceRun, ...]:
    supplied: dict[AttemptId, set[LaneKey]] = {}
    for lane, source in standings.lane_sources.items():
        supplied.setdefault(attempt_id_of(source.record), set()).add(lane)
    inventory_runs: list[ClassifiedRun] = [
        run for runs in standings.check_runs.values() for run in runs
    ]
    if standings.runtime_pin_guard is not None:
        inventory_runs.append(standings.runtime_pin_guard)
    return tuple(
        _SourceRun(run, frozenset(supplied.get(attempt, ())))
        for run in inventory_runs
        if (attempt := attempt_id_of(run.record)) not in counted
    )


def _by_place(
    shown: Sequence[tuple[ClassifiedRun, RunShows]],
) -> dict[Place, tuple[RunShows, ...]]:
    places: dict[Place, list[RunShows]] = {}
    for run, shows in shown:
        places.setdefault(run.place, []).append(shows)
    return {place: tuple(shows) for place, shows in places.items()}


def _compared_runs(
    standings: RunStandings,
    counted: Sequence[tuple[ClassifiedRun, RunShows]],
    sources: Sequence[tuple[_SourceRun, RunShows]],
) -> dict[Pipeline, tuple[ComparedRun, ...]]:
    inventory_runs = {
        attempt_id_of(run.record)
        for runs in standings.check_runs.values()
        for run in runs
    }
    compared: dict[Pipeline, list[ComparedRun]] = {}
    for run, shows in counted:
        if isinstance(run, PipelineRun):
            compared.setdefault(run.pipeline, []).append(
                ComparedRun(
                    shows,
                    standings.pipeline_lanes.get(run.pipeline, frozenset()),
                    LaneComparison.BASELINE_COUNT
                    if shows.run in inventory_runs
                    else LaneComparison.EXPECTED_COUNT,
                )
            )
    for source, shows in sources:
        if isinstance(source.run, PipelineRun) and source.lanes:
            compared.setdefault(source.run.pipeline, []).append(
                ComparedRun(shows, source.lanes, LaneComparison.BASELINE_COUNT)
            )
    return {pipeline: tuple(runs) for pipeline, runs in compared.items()}


def _checks_not_counted(
    shown: Sequence[tuple[ClassifiedRun, RunShows]],
    expected_scheduled_checks: Mapping[ScheduledWorkflow, frozenset[CheckKey]],
) -> dict[AttemptId, tuple[CheckKey, ...]]:
    not_counted: dict[AttemptId, tuple[CheckKey, ...]] = {}
    for run, shows in shown:
        if not isinstance(run, ScheduledRun) or not jobs_not_completed(
            run.record
        ):
            continue
        expected = expected_scheduled_checks.get(run.workflow, frozenset())
        if missing := sorted(
            expected - shows.checks.keys(), key=lambda check: check.text
        ):
            not_counted[shows.run] = tuple(missing)
    return not_counted


def runs_shown(
    standings: RunStandings,
    expected_scheduled_checks: Mapping[ScheduledWorkflow, frozenset[CheckKey]],
) -> RunsShown:
    counted = [
        (run, what_run_shows(run))
        for run in (
            *standings.counted_pipeline_runs,
            *standings.counted_scheduled_runs,
        )
    ]
    sources = [
        (source, _what_run_shows(source.run, source.lanes or None))
        for source in _source_runs(
            standings, {shows.run for _, shows in counted}
        )
    ]
    scheduled = [
        *counted,
        *((source.run, shows) for source, shows in sources),
    ]
    return RunsShown(
        counted=_by_place(counted),
        sources=_by_place([(source.run, shows) for source, shows in sources]),
        checks_not_counted=_checks_not_counted(
            scheduled, expected_scheduled_checks
        ),
        compared_runs=_compared_runs(standings, counted, sources),
    )
