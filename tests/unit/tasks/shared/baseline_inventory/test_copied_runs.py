import json
from dataclasses import replace

import pytest

from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import (
    IncompleteRecordedChoicesError,
    UnreadableNamedRunError,
)
from tasks.shared.ci_timing.baseline_inventory import attempt_id_of
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.record import CiRunRecord, OperatingSystem, Reported
from tests.unit.tasks.shared.baseline_inventory.assembly_runs import (
    GUARD_RUN,
    LEFT_OUT_PULL_REQUEST_RUN,
    LEFT_OUT_RUN,
    MAIN_RUN,
    MISREAD_TEST,
    MISREAD_TEST_AS_READ,
    PULL_REQUEST_RUN,
    SECOND_MISREAD_TEST,
    SECOND_MISREAD_TEST_AS_READ,
    WORKFLOW,
    copied_runs,
    main_run,
    misread_on_ubuntu,
    read_copied_runs,
    scenario_choices,
    scenario_runs,
)
from tests.unit.tasks.shared.baseline_inventory.check_runs import (
    GUARD_WORKFLOW,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import saved_run

OTHER_RUN = "51/1"


@pytest.fixture(scope="module")
def copied(tmp_path_factory):
    return copied_runs(
        tmp_path_factory.mktemp("copies"), scenario_choices(), scenario_runs()
    )


def test_every_named_run_has_its_record(copied):
    assert {
        run: attempt_id_of(record) for run, record in copied.records.items()
    } == {
        run: run
        for run in (
            MAIN_RUN,
            PULL_REQUEST_RUN,
            LEFT_OUT_RUN,
            LEFT_OUT_PULL_REQUEST_RUN,
            GUARD_RUN,
        )
    }


def test_each_set_run_has_the_jobs_its_copy_lists(copied):
    assert {
        run: [job.name for job in jobs] for run, jobs in copied.set_jobs.items()
    } == {
        MAIN_RUN: [job.name for job in scenario_runs()[0].jobs],
        PULL_REQUEST_RUN: [job.name for job in scenario_runs()[1].jobs],
    }


def test_the_set_runs_and_the_scheduled_run_have_their_workflows(copied):
    assert copied.workflow_texts == {
        MAIN_RUN: WORKFLOW,
        PULL_REQUEST_RUN: WORKFLOW,
        GUARD_RUN: GUARD_WORKFLOW,
    }


def test_the_runs_are_derived_from_the_set(copied):
    assert attempt_id_of(copied.derived.baseline_main) == MAIN_RUN


def _refused_naming(root, run: str, runs=None, choices=None) -> str:
    with pytest.raises(UnreadableNamedRunError) as refused:
        copied_runs(
            root, choices or scenario_choices(), runs or scenario_runs()
        )
    message = str(refused.value)
    assert f"run {run}" in message
    return message


def test_a_named_run_with_no_saved_copy_is_refused(tmp_path):
    runs = [run for run in scenario_runs() if run.run_id != 41]

    message = _refused_naming(tmp_path, LEFT_OUT_RUN, runs)

    assert "(remedy: evidence)" in message


def _saved_then_damaged(root, damage) -> str:
    for run in scenario_runs():
        saved_run(run, root)
    damage(CopySource(root, writable=True).attempt_directory(21, 1))
    with pytest.raises(UnreadableNamedRunError) as refused:
        read_copied_runs(root, scenario_choices())
    return str(refused.value)


def test_a_named_run_whose_copy_is_missing_a_file_is_refused(tmp_path):
    message = _saved_then_damaged(
        tmp_path,
        lambda directory: (directory / "logs" / "attempt-1.zip").unlink(),
    )

    assert f"run {PULL_REQUEST_RUN}" in message
    assert "logs/attempt-1.zip" in message


def test_a_named_run_whose_copy_the_record_cannot_map_is_refused(tmp_path):
    def unknown_conclusion(directory):
        page = directory / "jobs" / "page-1.json"
        document = json.loads(page.read_text())
        document["jobs"][0]["conclusion"] = "carrier_pigeon"
        page.write_text(json.dumps(document))

    message = _saved_then_damaged(tmp_path, unknown_conclusion)

    assert f"run {PULL_REQUEST_RUN}" in message
    assert "carrier_pigeon" in message


@pytest.mark.parametrize("event", ["workflow_dispatch", "schedule"])
def test_a_set_run_of_no_pipeline_is_refused_before_runs_are_derived(
    tmp_path, event
):
    other = replace(main_run(51), event=event, head_sha="5" * 40)
    choices = scenario_choices(
        the_set=[MAIN_RUN, PULL_REQUEST_RUN, OTHER_RUN],
        ancestry=[
            *(
                ancestry.model_dump(mode="json")
                for ancestry in scenario_choices().ancestry
            ),
            {
                "run": OTHER_RUN,
                "recorded_at": "2026-12-21T09:42:00Z",
                "contains": [
                    {"marker": "PP-1045", "contained": True},
                    {"marker": "PP-1033", "contained": False},
                ],
            },
        ],
    )

    with pytest.raises(
        IncompleteRecordedChoicesError, match=rf"run {OTHER_RUN} .*{event}"
    ):
        copied_runs(tmp_path, choices, (*scenario_runs(), other))


def _names_in(record: CiRunRecord, leaf: str, os: OperatingSystem) -> list[str]:
    return [
        test.name
        for job in record.jobs
        if job.ran
        and job.os == Reported(value=os)
        and isinstance(job.lanes, Reported)
        for leg in job.lanes.value
        if leg.leaf == leaf and isinstance(leg.identities, Reported)
        for test in leg.identities.value
    ]


def _with_a_misread_identity(root, **changes) -> CopiedRuns:
    return copied_runs(
        root,
        scenario_choices(misread_identities=[misread_on_ubuntu(**changes)]),
        scenario_runs(misread_on_ubuntu=True),
    )


def test_a_misread_identity_is_read_as_it_ran(tmp_path):
    copied = _with_a_misread_identity(tmp_path)

    ubuntu = _names_in(
        copied.records[MAIN_RUN], "test:unit:tasks", OperatingSystem.UBUNTU
    )
    assert f"test_lane.py::{MISREAD_TEST}" in ubuntu
    assert f"test_lane.py::{MISREAD_TEST_AS_READ}" not in ubuntu
    assert ubuntu == _names_in(
        copied.records[MAIN_RUN], "test:unit:tasks", OperatingSystem.MACOS
    )


def test_the_runs_are_derived_from_the_records_as_they_ran(tmp_path):
    copied = _with_a_misread_identity(tmp_path)

    assert f"test_lane.py::{MISREAD_TEST_AS_READ}" not in _names_in(
        copied.derived.baseline_main,
        "test:unit:tasks",
        OperatingSystem.UBUNTU,
    )


def test_a_misread_identity_its_lane_does_not_report_is_refused(tmp_path):
    with pytest.raises(IncompleteRecordedChoicesError) as refused:
        _with_a_misread_identity(
            tmp_path, lane={"leaf": "test:unit:tasks", "os": "macos"}
        )

    message = str(refused.value)
    assert f"run {MAIN_RUN}" in message
    assert "test:unit:tasks on macos" in message
    assert "reports no identity" in message


def test_a_misread_identity_whose_leg_reports_what_ran_is_refused(tmp_path):
    with pytest.raises(IncompleteRecordedChoicesError) as refused:
        _with_a_misread_identity(
            tmp_path, as_ran="test_lane.py::test_a_passing_test[1]"
        )

    message = str(refused.value)
    assert f"run {MAIN_RUN}" in message
    assert "test:unit:tasks on ubuntu" in message
    assert "already reports" in message


def test_every_misread_identity_of_one_run_is_read_as_it_ran(tmp_path):
    second = misread_on_ubuntu(
        as_read=f"test_lane.py::{SECOND_MISREAD_TEST_AS_READ}",
        as_ran=f"test_lane.py::{SECOND_MISREAD_TEST}",
    )

    copied = copied_runs(
        tmp_path,
        scenario_choices(misread_identities=[misread_on_ubuntu(), second]),
        scenario_runs(
            misread_on_ubuntu=True,
            also_misread_on_ubuntu={
                SECOND_MISREAD_TEST: SECOND_MISREAD_TEST_AS_READ
            },
        ),
    )

    ubuntu = _names_in(
        copied.records[MAIN_RUN], "test:unit:tasks", OperatingSystem.UBUNTU
    )
    assert f"test_lane.py::{MISREAD_TEST}" in ubuntu
    assert f"test_lane.py::{SECOND_MISREAD_TEST}" in ubuntu
    assert ubuntu == _names_in(
        copied.records[MAIN_RUN], "test:unit:tasks", OperatingSystem.MACOS
    )


def test_a_misread_identity_another_leaf_reports_is_refused(tmp_path):
    with pytest.raises(IncompleteRecordedChoicesError) as refused:
        _with_a_misread_identity(
            tmp_path, lane={"leaf": "test:unit:frontend", "os": "ubuntu"}
        )

    message = str(refused.value)
    assert "test:unit:frontend on ubuntu" in message
    assert "reports no identity" in message
