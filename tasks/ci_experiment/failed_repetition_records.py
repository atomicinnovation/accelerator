import dataclasses
from collections.abc import Iterable, Iterator, Mapping
from typing import Self

from .branches import Arm, ExperimentBranch
from .failed_repetitions import (
    FailedJob,
    FailedRepetition,
    FailureInFlight,
    RepetitionOutcomes,
    RunReRunOnGitHub,
    SlugFailures,
)
from .history import (
    ArmAttempt,
    ArmHistory,
    ReasonedOutcome,
    ReRun,
)
from .measured_lanes import MeasuredLanes
from .recorded_repetitions import (
    RecordedJob,
    RepetitionOnOs,
    RepetitionRecords,
    RepetitionRecordsUnreadableError,
)

type Histories = Mapping[Arm, ArmHistory]


@dataclasses.dataclass(frozen=True)
class RunRecords:
    jobs: Mapping[RepetitionOnOs, RecordedJob]
    unreadable_because: str | None = None

    @classmethod
    def unreadable(cls, because: str) -> Self:
        return cls({}, because)

    def by_name(self) -> Mapping[str, RecordedJob]:
        return {recorded.job.name: recorded for recorded in self.jobs.values()}

    def job_ids_of(
        self, repetition: int, oses: Iterable[str]
    ) -> tuple[int, ...]:
        return tuple(
            recorded.job.job_id
            for os in oses
            if (recorded := self.jobs.get(RepetitionOnOs(os, repetition)))
            is not None
        )


def _records_of_the_run(
    attempt: ArmAttempt, run_id: int, records: RepetitionRecords
) -> RunRecords:
    try:
        return RunRecords(
            records.repetition_jobs(
                attempt.pushed.branch, attempt.pushed.plan, run_id
            )
        )
    except RepetitionRecordsUnreadableError as unreadable:
        return RunRecords.unreadable(str(unreadable))


def _re_run_of(attempt: ArmAttempt, repetition: int) -> ReRun | None:
    return next(
        (
            re_run
            for re_run in attempt.pushed.record.re_runs
            if re_run.repetition == repetition
        ),
        None,
    )


def _failed_repetition(
    attempt: ArmAttempt,
    run_id: int,
    outcome: ReasonedOutcome,
    run_records: RunRecords,
    measured: MeasuredLanes,
) -> FailedRepetition:
    recorded = run_records.by_name()
    return FailedRepetition(
        attempt=attempt.pushed.branch,
        repetition=outcome.repetition,
        run_id=run_id,
        jobs=tuple(
            FailedJob.of(listed, recorded.get(listed.name), measured)
            for listed in outcome.jobs
        ),
        repetition_job_ids=run_records.job_ids_of(
            outcome.repetition, attempt.pushed.plan.os_counts
        ),
        re_run_of=_re_run_of(attempt, outcome.repetition),
        records_unreadable_because=run_records.unreadable_because,
    )


def _failures_of(
    attempt: ArmAttempt, records: RepetitionRecords, measured: MeasuredLanes
) -> Iterator[FailedRepetition | FailureInFlight]:
    repetitions = attempt.repetitions
    run_id = repetitions.run_id
    if not repetitions.failed or run_id is None:
        return
    if repetitions.run_in_flight:
        for outcome in repetitions.failed:
            yield FailureInFlight(
                attempt=attempt.pushed.branch,
                repetition=outcome.repetition,
                run_id=run_id,
                jobs=outcome.jobs,
                re_run_of=_re_run_of(attempt, outcome.repetition),
            )
        return
    run_records = _records_of_the_run(attempt, run_id, records)
    for outcome in repetitions.failed:
        yield _failed_repetition(
            attempt, run_id, outcome, run_records, measured
        )


def judge_slug(
    histories: Histories, records: RepetitionRecords, measured: MeasuredLanes
) -> SlugFailures:
    attempts = [
        attempt
        for history in histories.values()
        for attempt in history.attempts
    ]
    re_run_on_github = [
        re_run
        for attempt in attempts
        if (re_run := _re_run_on_github(attempt)) is not None
    ]
    failures = [
        failure
        for attempt in attempts
        if _re_run_on_github(attempt) is None
        for failure in _failures_of(attempt, records, measured)
    ]
    return SlugFailures.judged(
        failed=[f for f in failures if isinstance(f, FailedRepetition)],
        in_flight=[f for f in failures if isinstance(f, FailureInFlight)],
        re_runs=_markings_by_attempt(attempts),
        outcomes=RepetitionOutcomes.of(histories.values()),
        re_run_on_github=re_run_on_github,
    )


def _re_run_on_github(attempt: ArmAttempt) -> RunReRunOnGitHub | None:
    run = attempt.run
    if run is None or run.run_attempt == 1:
        return None
    return RunReRunOnGitHub(attempt.pushed.branch, run.id, run.run_attempt)


def _markings_by_attempt(
    attempts: Iterable[ArmAttempt],
) -> dict[ExperimentBranch, tuple[ReRun, ...]]:
    return {
        attempt.pushed.branch: attempt.pushed.record.re_runs
        for attempt in attempts
        if attempt.pushed.record.re_runs
    }
