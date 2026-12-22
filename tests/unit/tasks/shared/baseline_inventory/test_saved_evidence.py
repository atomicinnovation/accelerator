import json
from pathlib import Path

import pytest

from tasks.shared.baseline_inventory.choices import ApiRead, RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    UnreadableSavedEvidenceError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    contending_jobs_path,
    contending_jobs_request,
    read_contending_jobs,
    read_saved_evidence,
)
from tests.unit.tasks.shared.baseline_inventory.inventory_fixture import (
    FIXTURE,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    CONTENDING_RUN,
    choices_document,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedRun,
    saved_contending_jobs,
    saved_run,
)
from tests.unit.tasks.shared.ci_timing.doubles import api_job

READ_LOG_SAMPLE = FIXTURE / "read-log-sample.jsonl"
SECOND_CONTENDING_RUN = "901/2"


def _choices(*contending: str) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(
            choices_document(
                contending_runs=[
                    {"run": run, "kind": "experiment"} for run in contending
                ]
            )
        )
    )


def test_a_contending_runs_jobs_page_has_its_own_path_and_request():
    assert contending_jobs_path("901/2") == Path(
        "contending-runs/901/attempt-2/jobs.json"
    )
    assert contending_jobs_request("901/2") == "jobs of 901/2"


def test_every_page_of_a_contending_runs_jobs_is_read(tmp_path):
    saved_contending_jobs(
        tmp_path,
        CONTENDING_RUN,
        [[api_job(1, "probe"), api_job(2, "probe")], [api_job(3, "probe")]],
    )

    jobs = read_contending_jobs(tmp_path, CONTENDING_RUN)

    assert [job.job_id for job in jobs] == [1, 2, 3]


def test_the_saved_evidence_holds_every_recorded_contending_runs_jobs(
    tmp_path,
):
    saved_run(SavedRun(run_id=101, workflow="name: Main\n", jobs=()), tmp_path)
    saved_contending_jobs(tmp_path, CONTENDING_RUN, [[api_job(1, "probe")]])
    saved_contending_jobs(
        tmp_path, SECOND_CONTENDING_RUN, [[api_job(2, "experiment")]]
    )

    evidence = read_saved_evidence(
        tmp_path, _choices(CONTENDING_RUN, SECOND_CONTENDING_RUN)
    )

    assert {
        run: [job.job_id for job in jobs]
        for run, jobs in evidence.contending_jobs.items()
    } == {CONTENDING_RUN: [1], SECOND_CONTENDING_RUN: [2]}


def _unreadable(root: Path) -> str:
    with pytest.raises(UnreadableSavedEvidenceError) as refused:
        read_saved_evidence(root, _choices(CONTENDING_RUN))
    return str(refused.value)


def _written(root: Path, text: str) -> Path:
    path = root / contending_jobs_path(CONTENDING_RUN)
    path.parent.mkdir(parents=True)
    path.write_text(text)
    return path


def test_a_missing_jobs_page_is_refused_naming_it(tmp_path):
    message = _unreadable(tmp_path)

    assert str(tmp_path / contending_jobs_path(CONTENDING_RUN)) in message
    assert "; " in message


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        json.dumps({"total_count": 0, "jobs": []}),
        json.dumps([{"total_count": 1}]),
        json.dumps([{"total_count": 1, "jobs": [{"id": 1}]}]),
    ],
    ids=["not JSON", "not slurped", "a page without jobs", "an unreadable job"],
)
def test_an_unreadable_jobs_page_is_refused_naming_it(tmp_path, text):
    path = _written(tmp_path, text)

    assert str(path) in _unreadable(tmp_path)


def test_no_run_copy_is_taken_for_evidence(tmp_path):
    saved_run(SavedRun(run_id=101, workflow="name: Main\n", jobs=()), tmp_path)

    evidence = read_saved_evidence(tmp_path, _choices())

    assert evidence.contending_jobs == {}


def test_every_line_of_the_read_log_sample_is_an_api_read():
    lines = READ_LOG_SAMPLE.read_text().splitlines()

    assert lines
    for line in lines:
        assert isinstance(ApiRead.model_validate_json(line), ApiRead), line
