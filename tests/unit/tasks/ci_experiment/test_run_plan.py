import copy
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.generator import experiment_workflow
from tasks.ci_experiment.refusals import (
    ChangeRequiredError,
    RunPlanUnreadableError,
)
from tasks.ci_experiment.run_plan import (
    ExperimentRunPlan,
    InvalidRepetitionRangeError,
    RepetitionRange,
)
from tasks.ci_experiment.workflow import Workflow

MAIN = Path(__file__).resolve().parents[4] / ".github/workflows/main.yml"


def test_a_range_holds_every_repetition_from_its_first_to_its_last():
    assert RepetitionRange(8, 12).repetitions == (8, 9, 10, 11, 12)


@pytest.mark.parametrize(("first", "last"), [(0, 5), (3, 2)])
def test_a_range_must_start_at_one_or_later_and_not_run_backwards(first, last):
    with pytest.raises(InvalidRepetitionRangeError) as refused:
        RepetitionRange(first, last)

    assert isinstance(refused.value, ChangeRequiredError)
    assert f"{first}" in str(refused.value)


def _generated(
    job_id: str, oses: tuple[str, ...], repetitions: RepetitionRange
) -> Workflow:
    main = Workflow.load(MAIN.read_text())
    return experiment_workflow(
        main,
        main,
        ExperimentDesign(
            branch=ExperimentBranch("probe", Arm.BASELINE, 2),
            job_id=job_id,
            oses=oses,
            repetitions=repetitions,
            max_parallel=1,
            timeout_minutes=45,
            cache_policy=CachePolicy.RESTORE_ONLY,
        ),
    )


def test_a_plan_reads_back_what_the_generator_wrote():
    workflow = _generated(
        "test-unit", ("ubuntu-latest", "macos-latest"), RepetitionRange(8, 12)
    )

    plan = ExperimentRunPlan.of(workflow)

    assert plan == ExperimentRunPlan(
        job_id="test-unit",
        os_counts={"ubuntu-latest": 5, "macos-latest": 5},
        max_parallel=1,
        timeout_minutes=45,
        repetitions=RepetitionRange(8, 12),
    )


def test_the_gate_job_adds_nothing_to_the_plan():
    workflow = _generated(
        "check-cli", ("ubuntu-latest",), RepetitionRange(1, 3)
    )

    plan = ExperimentRunPlan.of(workflow)

    assert plan.job_id == "check-cli"
    assert plan.os_counts == {"ubuntu-latest": 3}


def _without(path: tuple[str, ...]) -> Workflow:
    workflow = _generated(
        "check-cli", ("ubuntu-latest",), RepetitionRange(1, 3)
    )
    document = copy.deepcopy(workflow.document)
    target = document["jobs"]["check-cli"]
    for key in path[:-1]:
        target = target[key]
    del target[path[-1]]
    return Workflow(document)


def _with_repetitions(repetitions: object) -> Workflow:
    workflow = _generated(
        "check-cli", ("ubuntu-latest",), RepetitionRange(1, 3)
    )
    document = copy.deepcopy(workflow.document)
    document["jobs"]["check-cli"]["strategy"]["matrix"]["rep"] = repetitions
    return Workflow(document)


@pytest.mark.parametrize(
    "workflow",
    [
        pytest.param(lambda: _without(("strategy",)), id="no strategy"),
        pytest.param(
            lambda: _without(("strategy", "max-parallel")), id="no max-parallel"
        ),
        pytest.param(lambda: _without(("timeout-minutes",)), id="no timeout"),
        pytest.param(
            lambda: _without(("strategy", "matrix", "os")), id="no os axis"
        ),
        pytest.param(lambda: _with_repetitions([1, 3]), id="gapped reps"),
        pytest.param(lambda: _with_repetitions(["one"]), id="named reps"),
        pytest.param(lambda: _with_repetitions([]), id="no reps"),
        pytest.param(
            lambda: Workflow(
                {"on": "push", "jobs": {"experiment-gate": {"steps": []}}}
            ),
            id="no job under test",
        ),
    ],
)
def test_a_workflow_the_plan_cannot_read_is_refused(workflow):
    with pytest.raises(RunPlanUnreadableError):
        ExperimentRunPlan.of(workflow())
