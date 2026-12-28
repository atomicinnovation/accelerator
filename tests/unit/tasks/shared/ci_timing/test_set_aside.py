import re

import pytest

from tasks.shared.ci_timing.errors import (
    InvalidJobIdError,
    RepeatedSetAsideJobError,
    UnknownSetAsideJobError,
)
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.ci_timing.set_aside import (
    NO_JOB_SET_ASIDE,
    SetAsideJobs,
    job_ids_from,
)
from tests.unit.tasks.shared.ci_timing.doubles import job_record, run_record

REPETITION_2 = "release-guard / baseline / ubuntu-latest / rep 2"
GATE = "release-guard / baseline / gate / attempt 1"


def _run(run_id: int, *job_ids: int, attempt: int = 1):
    return run_record(
        run_id,
        *(
            job_record(REPETITION_2, os=OperatingSystem.UBUNTU, job_id=job_id)
            for job_id in job_ids
        ),
        attempt=attempt,
    )


def test_named_jobs_are_held_by_their_job_id():
    named = _run(100, 4002)
    same_name = _run(101, 5002)
    [held] = named.jobs
    [not_held] = same_name.jobs

    set_aside = SetAsideJobs.named([4002], [named, same_name])

    assert set_aside.holds(held)
    assert not set_aside.holds(not_held)


def test_no_job_set_aside_holds_no_job():
    [job] = _run(100, 4002).jobs

    assert not NO_JOB_SET_ASIDE.holds(job)


def test_job_ids_of_no_given_run_are_refused_together_naming_every_run():
    runs = [_run(100, 4001), _run(200, 6001, attempt=2)]

    with pytest.raises(
        UnknownSetAsideJobError,
        match=re.escape(
            "set-aside jobs 9001, 9002 are no job of a run given: 100/1, "
            "200/2; give the run holding each with --baseline or "
            "--candidate, or drop its --set-aside"
        ),
    ):
        SetAsideJobs.named([9001, 4001, 9002], runs)


def test_job_ids_are_read_from_their_text():
    assert job_ids_from(["4002", "153718140510"]) == (4002, 153718140510)


@pytest.mark.parametrize(
    "text", ["04002", "+4002", "-4002", " 4002", "4002,", "0", "٤٠٠٢", ""]
)
def test_text_that_is_not_a_job_id_is_refused(text):
    with pytest.raises(
        InvalidJobIdError,
        match=re.escape(
            f"{text!r} is not a job ID: give the bare number "
            "ci-experiment:runs lists"
        ),
    ):
        job_ids_from(["4001", text])


def test_an_empty_job_id_is_refused_quoting_it():
    with pytest.raises(InvalidJobIdError) as refused:
        job_ids_from([""])

    assert str(refused.value) == (
        "'' is not a job ID: give the bare number ci-experiment:runs lists"
    )


def test_a_job_id_given_twice_is_refused_naming_it():
    run = _run(100, 4001, 4002, 4003)

    with pytest.raises(
        RepeatedSetAsideJobError,
        match=re.escape(
            "set-aside jobs given more than once: 4001, 4003; name each "
            "set-aside job once"
        ),
    ):
        SetAsideJobs.named([4003, 4001, 4002, 4001, 4003], [run])


def test_a_job_of_another_os_or_a_gate_is_accepted():
    run = run_record(
        100,
        job_record(GATE, os=OperatingSystem.UBUNTU, job_id=4000),
        job_record(
            "release-guard / baseline / macos-latest / rep 2", job_id=4002
        ),
    )
    gate, macos = run.jobs

    set_aside = SetAsideJobs.named([4000, 4002], [run])

    assert set_aside.holds(gate)
    assert set_aside.holds(macos)
