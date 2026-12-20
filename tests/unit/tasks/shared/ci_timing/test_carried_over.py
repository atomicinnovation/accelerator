"""Where a job carried over from an earlier attempt really ran.

The shape is captured from run 49856472226: in its attempt 2, a job carried
over from attempt 1 is listed with a new id, ``run_attempt: 2``, attempt 1's
``runner_name`` and ``started_at``, and a later ``created_at``; its log is
only in attempt 1's logs zip.
"""

from tasks.shared.ci_timing.api_resources import ApiJob
from tasks.shared.ci_timing.carried_over import LogSource, log_source
from tasks.shared.ci_timing.record import NotReported, NotReportedReason
from tests.unit.tasks.shared.ci_timing.doubles import api_job, carried_over_job

RAN_IN_1 = api_job(1, "Check cli", started_at="2026-12-16T17:15:01Z")
CARRIED_TO_2 = carried_over_job(11, "Check cli", origin=RAN_IN_1)
RE_RUN_IN_2 = api_job(
    12,
    "Run integration tests",
    run_attempt=2,
    created_at="2026-12-16T17:44:39Z",
    started_at="2026-12-16T17:54:43Z",
)


def _jobs(*entries: dict) -> tuple[ApiJob, ...]:
    return tuple(ApiJob.from_api(entry) for entry in entries)


def test_a_job_that_ran_before_it_was_created_was_carried_over():
    carried, re_run, skipped = _jobs(
        CARRIED_TO_2,
        RE_RUN_IN_2,
        api_job(13, "Release", run_attempt=2, runner_name=None),
    )

    assert carried.carried_over
    assert not re_run.carried_over
    assert not skipped.carried_over


def test_a_job_that_ran_in_its_own_attempt_is_its_own_log_source():
    [job] = attempt_jobs = _jobs(RE_RUN_IN_2)

    assert log_source(job, attempt_jobs, ()) == LogSource(job, attempt_jobs)


def test_a_carried_over_job_reads_the_log_of_the_job_it_copies():
    every_attempt = _jobs(
        RAN_IN_1, api_job(2, "Docs"), CARRIED_TO_2, RE_RUN_IN_2
    )
    attempt_jobs = every_attempt[2:]

    source = log_source(attempt_jobs[0], attempt_jobs, every_attempt)

    assert source == LogSource(every_attempt[0], every_attempt[:2])


def test_a_chain_of_carries_leads_to_the_attempt_that_ran_the_job():
    carried_to_3 = carried_over_job(
        21, "Check cli", origin=RAN_IN_1, run_attempt=3
    )
    every_attempt = _jobs(RAN_IN_1, CARRIED_TO_2, carried_to_3)

    source = log_source(every_attempt[2], every_attempt[2:], every_attempt)

    assert isinstance(source, LogSource)
    assert source.job == every_attempt[0]


def test_a_carried_over_job_matching_no_earlier_job_is_not_reported():
    other_start = api_job(1, "Check cli", started_at="2026-12-16T17:15:09Z")
    other_runner = api_job(2, "Check cli", runner_name="GitHub Actions 9")
    every_attempt = _jobs(other_start, other_runner, CARRIED_TO_2)

    assert log_source(
        every_attempt[2], every_attempt[2:], every_attempt
    ) == NotReported(reason=NotReportedReason.NO_CARRIED_OVER_ORIGIN)


def test_a_carried_over_job_matching_several_earlier_jobs_is_not_reported():
    twin = api_job(3, "Check cli", started_at="2026-12-16T17:15:01Z")
    every_attempt = _jobs(RAN_IN_1, twin, CARRIED_TO_2)

    assert log_source(
        every_attempt[2], every_attempt[2:], every_attempt
    ) == NotReported(reason=NotReportedReason.AMBIGUOUS_CARRIED_OVER_ORIGIN)


def test_a_job_that_did_not_run_has_no_log_source():
    [skipped] = _jobs(api_job(13, "Release", runner_name=None))

    assert log_source(skipped, (skipped,), ()) is None
