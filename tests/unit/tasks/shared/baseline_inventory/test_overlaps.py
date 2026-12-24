from datetime import UTC, datetime, timedelta

import pytest

from tasks.shared.baseline_inventory.choices import (
    ContendingRun,
    ContendingRunKind,
    TimeSpan,
)
from tasks.shared.baseline_inventory.overlaps import (
    ContendingSpan,
    contending_run_span,
    overlapping,
    set_run_span,
)
from tasks.shared.ci_timing.api_resources import ApiJob
from tests.unit.tasks.shared.ci_timing.doubles import api_job

NOON = datetime(2026, 12, 18, 12, tzinfo=UTC)
ONE_SECOND = timedelta(seconds=1)
HORIZON_END = NOON + timedelta(hours=3)


def _at(minutes: float) -> datetime:
    return NOON + timedelta(minutes=minutes)


def _stamp(at: datetime) -> str:
    return f"{at:%Y-%m-%dT%H:%M:%S}Z"


def _job(
    created: datetime, completed: datetime | None, job_id: int = 1
) -> ApiJob:
    entry = api_job(
        job_id,
        f"job {job_id}",
        created_at=_stamp(created),
        completed_at=None if completed is None else _stamp(completed),
    )
    if completed is None:
        entry |= {"status": "in_progress", "completed_at": None}
    return ApiJob.from_api(entry)


def _span(start: datetime, end: datetime) -> TimeSpan:
    return TimeSpan(started_at=start, ended_at=end)


def _contending(span: TimeSpan | None, run: str = "900/1") -> ContendingSpan:
    return ContendingSpan(
        ContendingRun(run=run, kind=ContendingRunKind.PROBE), span
    )


SET_SPAN = _span(_at(0), _at(30))


class TestOverlapping:
    def test_a_contending_run_meeting_a_set_run_overlaps_it(self):
        contending = _contending(_span(_at(10), _at(40)))

        assert overlapping(SET_SPAN, [contending]) == (contending,)

    @pytest.mark.parametrize(
        "span",
        [_span(_at(-10), _at(0)), _span(_at(30), _at(40))],
        ids=["ending as it starts", "starting as it ends"],
    )
    def test_spans_touching_at_one_instant_overlap(self, span):
        contending = _contending(span)

        assert overlapping(SET_SPAN, [contending]) == (contending,)

    @pytest.mark.parametrize(
        "span",
        [
            _span(_at(-10), _at(0) - ONE_SECOND),
            _span(_at(30) + ONE_SECOND, _at(40)),
        ],
        ids=["ending a second before", "starting a second after"],
    )
    def test_a_contending_run_clear_of_a_set_run_does_not_overlap(self, span):
        assert overlapping(SET_SPAN, [_contending(span)]) == ()

    def test_a_contending_run_with_no_span_overlaps_nothing(self):
        assert overlapping(SET_SPAN, [_contending(None)]) == ()

    def test_only_the_overlapping_runs_are_given(self):
        meeting = _contending(_span(_at(5), _at(6)), "901/1")
        clear = _contending(_span(_at(50), _at(60)), "902/1")

        assert overlapping(SET_SPAN, [clear, meeting]) == (meeting,)


class TestASetRunsSpan:
    def test_it_runs_from_the_attempt_time_to_the_latest_completion(self):
        jobs = [
            _job(_at(1), _at(20), 1),
            _job(_at(2), _at(25), 2),
            _job(_at(3), _at(10), 3),
        ]

        assert set_run_span(_at(0), jobs) == _span(_at(0), _at(25))

    def test_jobs_that_have_not_completed_are_passed_over(self):
        jobs = [_job(_at(1), _at(20), 1), _job(_at(21), None, 2)]

        assert set_run_span(_at(0), jobs) == _span(_at(0), _at(20))

    def test_with_no_job_completed_it_spans_only_the_attempt_time(self):
        assert set_run_span(_at(0), [_job(_at(1), None)]) == (
            _span(_at(0), _at(0))
        )


class TestAContendingRunsSpan:
    def test_it_runs_from_the_first_creation_to_the_last_completion(self):
        jobs = [_job(_at(5), _at(20), 1), _job(_at(2), _at(15), 2)]

        assert contending_run_span(jobs, HORIZON_END) == (
            _span(_at(2), _at(20))
        )

    def test_a_page_with_no_jobs_has_no_span(self):
        assert contending_run_span([], HORIZON_END) is None

    @pytest.mark.parametrize(
        "jobs",
        [
            [_job(_at(5), None, 1)],
            [_job(_at(5), _at(20), 1), _job(_at(6), None, 2)],
        ],
        ids=["no job completed", "a job still running"],
    )
    def test_an_unfinished_run_spans_to_the_horizon_end(self, jobs):
        span = contending_run_span(jobs, HORIZON_END)

        assert span == _span(_at(5), HORIZON_END)
        assert overlapping(
            _span(HORIZON_END, HORIZON_END), [_contending(span)]
        ) == (_contending(span),)
