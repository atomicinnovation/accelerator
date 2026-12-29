from collections.abc import Mapping, Sequence

from tasks.shared.baseline_inventory.choices import MisreadIdentity
from tasks.shared.baseline_inventory.errors import (
    IncompleteRecordedChoicesError,
)
from tasks.shared.ci_timing.baseline_inventory import AttemptId
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    ExecutedTest,
    JobRecord,
    LaneRecord,
    Reported,
)


def _lane_text(misread: MisreadIdentity) -> str:
    return f"{misread.lane.leaf} on {misread.lane.os}"


def _as_named(test: ExecutedTest, misread: MisreadIdentity) -> ExecutedTest:
    if test.name != misread.as_read:
        return test
    return test.model_copy(update={"name": misread.as_ran})


def _leg_as_it_ran(
    leg: LaneRecord, misread: MisreadIdentity
) -> LaneRecord | None:
    if leg.leaf != misread.lane.leaf or not isinstance(
        leg.identities, Reported
    ):
        return None
    names = {test.name for test in leg.identities.value}
    if misread.as_read not in names:
        return None
    if misread.as_ran in names:
        raise IncompleteRecordedChoicesError(
            f"run {misread.run} already reports {misread.as_ran!r} in lane "
            f"{_lane_text(misread)}, beside the misread identity "
            f"{misread.as_read!r}, so the two cannot be one test; correct "
            f"the misread identity's as_ran"
        )
    return leg.model_copy(
        update={
            "identities": Reported(
                value=tuple(
                    _as_named(test, misread) for test in leg.identities.value
                )
            )
        }
    )


def _is_in_the_lane(job: JobRecord, misread: MisreadIdentity) -> bool:
    return job.ran and job.os == Reported(value=misread.lane.os)


def _record_as_it_ran(
    record: CiRunRecord, misread: MisreadIdentity
) -> CiRunRecord:
    jobs: list[JobRecord] = []
    corrected = False
    for job in record.jobs:
        if not _is_in_the_lane(job, misread) or not isinstance(
            job.lanes, Reported
        ):
            jobs.append(job)
            continue
        legs: list[LaneRecord] = []
        for leg in job.lanes.value:
            as_it_ran = _leg_as_it_ran(leg, misread)
            corrected = corrected or as_it_ran is not None
            legs.append(leg if as_it_ran is None else as_it_ran)
        jobs.append(
            job.model_copy(update={"lanes": Reported(value=tuple(legs))})
        )
    if not corrected:
        raise IncompleteRecordedChoicesError(
            f"run {misread.run} reports no identity {misread.as_read!r} in "
            f"lane {_lane_text(misread)}; correct the misread identity's "
            f"run, lane or as_read"
        )
    return record.model_copy(update={"jobs": tuple(jobs)})


def records_as_they_ran(
    records: Mapping[AttemptId, CiRunRecord],
    misread_identities: Sequence[MisreadIdentity],
) -> dict[AttemptId, CiRunRecord]:
    as_they_ran = dict(records)
    for misread in misread_identities:
        as_they_ran[misread.run] = _record_as_it_ran(
            as_they_ran[misread.run], misread
        )
    return as_they_ran
