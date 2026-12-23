from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final

from tasks.shared.baseline_inventory.choices import (
    LeftOutReason,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import (
    QualifyingRunLeftOutError,
    UnqualifiedRunInSetError,
)
from tasks.shared.baseline_inventory.saved_evidence import SavedEvidence
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import AttemptId
from tasks.shared.ci_timing.qualification import macos_cpu_reason
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobRecord,
    NonQualifyingKind,
    NonQualifyingReason,
    Reported,
)

MACOS_CPU_KINDS: Final = frozenset(
    {
        NonQualifyingKind.MACOS_JOB_OFF_THREE_CPUS,
        NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED,
    }
)


@dataclass(frozen=True, slots=True)
class MacosJobOffThreeCpus:
    job: str
    cpu_count: int


type _MacosFinding = MacosJobOffThreeCpus | str


@dataclass(frozen=True, slots=True)
class BaselineQualification:
    tool_reasons: tuple[NonQualifyingReason, ...]
    macos_jobs_off_three_cpus: tuple[MacosJobOffThreeCpus, ...]
    macos_jobs_without_cpu_count: tuple[str, ...]

    @property
    def qualifies(self) -> bool:
        return not (
            self.tool_reasons
            or self.macos_jobs_off_three_cpus
            or self.macos_jobs_without_cpu_count
        )

    def reasons(self) -> Iterator[str]:
        for reason in self.tool_reasons:
            yield (
                reason.kind
                if reason.job is None
                else f"{reason.kind} ({reason.job})"
            )
        for off in self.macos_jobs_off_three_cpus:
            yield f"{off.job} ran on {off.cpu_count} CPUs"
        for job in self.macos_jobs_without_cpu_count:
            yield f"{job} reported no CPU count"


def _macos_finding(job: JobRecord) -> _MacosFinding | None:
    if macos_cpu_reason(job) is None:
        return None
    if isinstance(job.cpu_count, Reported):
        return MacosJobOffThreeCpus(job=job.name, cpu_count=job.cpu_count.value)
    return job.name


def baseline_qualification(record: CiRunRecord) -> BaselineQualification:
    findings = [
        finding
        for job in record.jobs
        if (finding := _macos_finding(job)) is not None
    ]
    return BaselineQualification(
        tool_reasons=tuple(
            reason
            for reason in record.qualification.reasons
            if reason.kind not in MACOS_CPU_KINDS
        ),
        macos_jobs_off_three_cpus=tuple(
            finding
            for finding in findings
            if isinstance(finding, MacosJobOffThreeCpus)
        ),
        macos_jobs_without_cpu_count=tuple(
            finding for finding in findings if isinstance(finding, str)
        ),
    )


def _qualifies(copied_runs: CopiedRuns, run: AttemptId) -> bool:
    return baseline_qualification(copied_runs.records[run]).qualifies


def refuse_unqualified_runs_in_the_set(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for run in choices.the_set:
        qualification = baseline_qualification(copied_runs.records[run])
        if not qualification.qualifies:
            reasons = "; ".join(qualification.reasons())
            raise UnqualifiedRunInSetError(
                f"run {run} in the_set does not qualify for the baseline: "
                f"{reasons}; move it to runs_left_out, with the window rule "
                f"it breaks, or does-not-qualify if it breaks none"
            )


def refuse_qualifying_runs_left_out(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for left_out in choices.runs_left_out:
        if left_out.reason is not LeftOutReason.DOES_NOT_QUALIFY:
            continue
        if _qualifies(copied_runs, left_out.run):
            raise QualifyingRunLeftOutError(
                f"run {left_out.run} is left out as {left_out.reason}, but "
                f"it qualifies for the baseline; move it to the_set, or "
                f"leave it out for the window rule it breaks"
            )
