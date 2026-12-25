from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Final

from tasks.shared.ci_timing.errors import NoPrereleaseJobError
from tasks.shared.ci_timing.prerelease_step_times import (
    PrereleaseJobStanding,
    PrereleaseStepTimes,
    ReleaseOnly,
    TimedFromPrerelease,
)
from tasks.shared.ci_timing.record import CiRunRecord
from tasks.shared.ci_timing.release_path import ReleasePath
from tasks.shared.ci_timing.release_step_allowances import (
    CitationCheck,
    EvidenceHolds,
    MeasurementCitation,
    RecordedAcceptance,
    ReleaseStepAllowance,
    check_citation,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.run_under_its_workflow import RunUnderItsWorkflow
from tasks.shared.ci_timing.step_identity import StepIdentity
from tasks.shared.ci_timing.unreadable_run import UnreadableRun
from tasks.shared.ci_timing.workflow import PRERELEASE_JOB_KEY, Workflow


@dataclass(frozen=True, slots=True)
class ReleaseAim:
    shortest: Fraction
    longest: Fraction

    def holds(self, seconds: Fraction) -> bool:
        return seconds <= self.longest


RELEASE_AIM: Final = ReleaseAim(Fraction(600), Fraction(900))
LEFT_OUT_OF_THE_ESTIMATE: Final = (
    "job setup (Set up job)",
    "post steps and Complete job",
    "the runner queue",
    "the wait for the accelerator-release lock",
    "the approve-release job after its approval: its runner's setup and its "
    "steps",
)

ASSUMED_BY_THE_ESTIMATE: Final = (
    "each matched step takes as long as the prerelease job's run of it, even "
    "after earlier work in the same release job; so the post-stable "
    "prerelease:prepare, which follows release:prepare's compile in the same "
    "job and target directory, is timed as a first compile, which no release "
    "has measured"
)


@dataclass(frozen=True, slots=True)
class CitedAllowance:
    identity: StepIdentity
    allowance_seconds: Fraction
    citation: MeasurementCitation
    check: CitationCheck

    @property
    def seconds(self) -> Fraction | None:
        if isinstance(self.check, EvidenceHolds):
            return self.allowance_seconds
        return None


@dataclass(frozen=True, slots=True)
class AcceptedAllowance:
    identity: StepIdentity
    allowance_seconds: Fraction
    acceptance: RecordedAcceptance

    @property
    def seconds(self) -> Fraction:
        return self.allowance_seconds


def resolved_allowance(
    allowance: ReleaseStepAllowance,
    cited_runs: Mapping[RunReference, CiRunRecord | UnreadableRun],
) -> CitedAllowance | AcceptedAllowance:
    match allowance.evidence:
        case MeasurementCitation() as citation:
            return CitedAllowance(
                identity=allowance.identity,
                allowance_seconds=allowance.seconds,
                citation=citation,
                check=check_citation(
                    citation, allowance.seconds, cited_runs[citation.run]
                ),
            )
        case RecordedAcceptance() as acceptance:
            return AcceptedAllowance(
                identity=allowance.identity,
                allowance_seconds=allowance.seconds,
                acceptance=acceptance,
            )


@dataclass(frozen=True, slots=True)
class MissingAllowance:
    identity: StepIdentity

    @property
    def seconds(self) -> None:
        return None


type StepSource = (
    TimedFromPrerelease | CitedAllowance | AcceptedAllowance | MissingAllowance
)


@dataclass(frozen=True, slots=True)
class EstimatedStep:
    job: str
    step: str
    source: StepSource

    @property
    def seconds(self) -> Fraction | None:
        return self.source.seconds

    @property
    def incomplete(self) -> bool:
        return self.seconds is None


@dataclass(frozen=True, slots=True)
class EstimatedFromRun:
    reference: RunReference
    qualifying: bool
    provisional: bool
    prerelease_job: PrereleaseJobStanding


def _timed_seconds(steps: Sequence[EstimatedStep]) -> Fraction:
    return sum(
        (step.seconds for step in steps if step.seconds is not None),
        start=Fraction(0),
    )


@dataclass(frozen=True, slots=True)
class ReleaseEstimate:
    workflow: str
    runs: tuple[EstimatedFromRun, ...]
    path_jobs: tuple[str, ...]
    counted_chain: tuple[str, ...]
    steps: tuple[EstimatedStep, ...]
    unused_allowances: tuple[ReleaseStepAllowance, ...]

    @property
    def counted_steps(self) -> tuple[EstimatedStep, ...]:
        return tuple(
            step for step in self.steps if step.job in self.counted_chain
        )

    @property
    def total_seconds(self) -> Fraction:
        return _timed_seconds(self.counted_steps)

    @property
    def seconds_from_allowances(self) -> Fraction:
        return _timed_seconds(
            [
                step
                for step in self.counted_steps
                if isinstance(step.source, CitedAllowance | AcceptedAllowance)
            ]
        )

    @property
    def incomplete_steps(self) -> tuple[EstimatedStep, ...]:
        return tuple(step for step in self.steps if step.incomplete)

    @property
    def complete(self) -> bool:
        return not self.incomplete_steps


def estimate_release(
    workflow_name: str,
    workflow: Workflow,
    runs: Sequence[RunUnderItsWorkflow],
    allowances: Sequence[ReleaseStepAllowance],
    cited_runs: Mapping[RunReference, CiRunRecord | UnreadableRun],
) -> ReleaseEstimate:
    if (prerelease := workflow.prerelease()) is None:
        raise NoPrereleaseJobError(
            f"the workflow has no {PRERELEASE_JOB_KEY!r} job to time the "
            f"release steps from"
        )
    path = ReleasePath.of(workflow)
    times = PrereleaseStepTimes.of(prerelease, runs)
    allowed = {allowance.identity: allowance for allowance in allowances}

    def source(timed: TimedFromPrerelease | ReleaseOnly) -> StepSource:
        if not isinstance(timed, ReleaseOnly):
            return timed
        if (allowance := allowed.get(timed.identity)) is None:
            return MissingAllowance(timed.identity)
        return resolved_allowance(allowance, cited_runs)

    steps = tuple(
        EstimatedStep(job.key, step.display_name, source(times.source_of(step)))
        for job in path.jobs
        for step in job.steps
    )
    allowed_steps = {
        step.source.identity
        for step in steps
        if isinstance(
            step.source, CitedAllowance | AcceptedAllowance | MissingAllowance
        )
    }
    return ReleaseEstimate(
        workflow=workflow_name,
        runs=tuple(_estimated_from(run.record, times) for run in runs),
        path_jobs=tuple(job.key for job in path.jobs),
        counted_chain=path.counted_chain(
            {
                job.key: _timed_seconds(
                    [step for step in steps if step.job == job.key]
                )
                for job in path.jobs
            }
        ),
        steps=steps,
        unused_allowances=tuple(
            allowance
            for allowance in allowances
            if allowance.identity not in allowed_steps
        ),
    )


def _estimated_from(
    record: CiRunRecord, times: PrereleaseStepTimes
) -> EstimatedFromRun:
    reference = RunReference(record.run_id, record.attempt)
    return EstimatedFromRun(
        reference=reference,
        qualifying=record.qualification.qualifying,
        provisional=record.provisional,
        prerelease_job=times.standings[reference],
    )
