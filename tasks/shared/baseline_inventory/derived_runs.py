from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from tasks.shared.baseline_inventory.errors import (
    NoBaselineMainRunError,
    NoPullRequestRunError,
    UnqualifiedRunInSetError,
)
from tasks.shared.ci_timing.baseline_inventory import (
    LaneKey,
    Pipeline,
    attempt_id_of,
    lane_order,
    lane_references_of,
)
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    Reported,
)

HARNESS_JOB: Final = "Check measurement harness"
_SUCCEEDED = Reported(value=JobConclusion.SUCCESS)


def attempt_time(record: CiRunRecord) -> datetime:
    if record.attempt == 1:
        return record.created_at
    return record.attempt_started_at


def in_attempt_order(runs: Sequence[CiRunRecord]) -> tuple[CiRunRecord, ...]:
    return tuple(sorted(runs, key=lambda run: (attempt_time(run), run.run_id)))


def runs_of(
    pipeline: Pipeline, runs: Sequence[CiRunRecord]
) -> tuple[CiRunRecord, ...]:
    return tuple(
        run
        for run in in_attempt_order(runs)
        if Pipeline.of(run.event) is pipeline
    )


@dataclass(frozen=True, slots=True)
class DerivedRuns:
    baseline_main: CiRunRecord
    check_sources: Mapping[Pipeline, CiRunRecord]
    lane_sources: Mapping[LaneKey, CiRunRecord]


def _refuse_unqualified_runs(the_set: Sequence[CiRunRecord]) -> None:
    for run in the_set:
        if not run.qualification.qualifying:
            reasons = "; ".join(
                reason.kind
                if reason.job is None
                else f"{reason.kind} ({reason.job})"
                for reason in run.qualification.reasons
            )
            raise UnqualifiedRunInSetError(
                f"run {attempt_id_of(run)} in the_set does not qualify: "
                f"{reasons}; move it to runs_left_out with the window rule "
                f"it breaks"
            )


def _harness_succeeded(run: CiRunRecord) -> bool:
    harness = [job for job in run.jobs if job.name.startswith(HARNESS_JOB)]
    return bool(harness) and all(
        job.conclusion == _SUCCEEDED for job in harness
    )


def _baseline_main(main_runs: Sequence[CiRunRecord]) -> CiRunRecord:
    passing = [run for run in main_runs if _harness_succeeded(run)]
    if not passing:
        raise NoBaselineMainRunError(
            f"no main run in the_set lists {HARNESS_JOB} jobs that all "
            f"succeeded; add to the_set a main run whose {HARNESS_JOB} "
            f"jobs succeeded"
        )
    return passing[-1]


def _latest_pull_request(
    pull_requests: Sequence[CiRunRecord],
) -> CiRunRecord:
    if not pull_requests:
        raise NoPullRequestRunError(
            "the_set holds no pull-request run; add to the_set the "
            "pull-request runs of the baseline window"
        )
    return pull_requests[-1]


def _lane_sources(
    baseline_main: CiRunRecord,
    main_runs: Sequence[CiRunRecord],
    pull_requests: Sequence[CiRunRecord],
) -> dict[LaneKey, CiRunRecord]:
    sources: dict[LaneKey, CiRunRecord] = {}
    for run in (*pull_requests, *main_runs, baseline_main):
        for lane in lane_references_of(run):
            sources[lane] = run
    return sources


def derive_runs(the_set: Sequence[CiRunRecord]) -> DerivedRuns:
    _refuse_unqualified_runs(the_set)
    main_runs = runs_of(Pipeline.MAIN, the_set)
    pull_requests = runs_of(Pipeline.PULL_REQUEST, the_set)
    baseline_main = _baseline_main(main_runs)
    sources = _lane_sources(baseline_main, main_runs, pull_requests)
    return DerivedRuns(
        baseline_main=baseline_main,
        check_sources={
            Pipeline.PULL_REQUEST: _latest_pull_request(pull_requests),
            Pipeline.MAIN: baseline_main,
        },
        lane_sources={
            lane: sources[lane] for lane in sorted(sources, key=lane_order)
        },
    )
