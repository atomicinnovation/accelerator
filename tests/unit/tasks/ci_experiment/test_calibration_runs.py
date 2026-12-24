from datetime import timedelta

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.calibration_runs import (
    CalibrationRun,
    NotAnAaExperimentError,
    RunNotInExperimentError,
    RunsRequiredOfflineError,
    calibration_runs,
    offline_calibration_runs,
)
from tasks.ci_experiment.gate_job import gate_job_name
from tasks.ci_experiment.history import ExperimentRecord
from tasks.ci_experiment.push import UnknownSlugError
from tests.unit.tasks.ci_experiment.push_world import (
    NOW,
    World,
    generated_workflow,
)

SLUG = "speed-calibration-ubuntu-1"
SAME_COMMIT = ExperimentRecord(base="base", baseline="base", candidate="base")
TWO_COMMITS = ExperimentRecord(
    base="base", baseline="base", candidate="candidate"
)


def _world(tmp_path, attempts, record=SAME_COMMIT) -> World:
    world = World(tmp_path)
    for arm, number, (first, last), run in attempts:
        branch = ExperimentBranch(SLUG, arm, number)
        commit = world.seed(
            branch,
            generated_workflow(branch, first, last),
            pushed_at=NOW - timedelta(minutes=1),
            record=record,
        )
        if run is not None:
            world.github.start_run(
                branch.name,
                commit,
                status=run.get("status", "completed"),
                conclusion=run.get("conclusion", "success"),
                gate_conclusion=run.get("gate"),
                gate_name=gate_job_name(branch),
            )
    return world


SETTLED_AND_NOT = [
    (Arm.BASELINE, 1, (1, 5), {}),
    (Arm.BASELINE, 2, (6, 7), {"conclusion": "failure", "gate": "failure"}),
    (Arm.CANDIDATE, 1, (1, 5), {}),
    (Arm.CANDIDATE, 2, (6, 8), None),
]


def _runs(world: World, **options):
    ports = world.ports()
    return calibration_runs(
        SLUG,
        attempt_branches=ports.attempt_branches,
        run_tracker=ports.run_tracker,
        now=ports.now,
        **options,
    )


def test_every_settled_run_of_the_slug_is_read_with_its_arm(tmp_path):
    world = _world(tmp_path, SETTLED_AND_NOT)

    runs = _runs(world)

    assert runs.runs == (
        CalibrationRun(run_id=1001, arm=Arm.BASELINE),
        CalibrationRun(run_id=1003, arm=Arm.CANDIDATE),
    )


def test_the_arms_counts_toward_the_target_are_the_harnesss_own(tmp_path):
    world = _world(tmp_path, SETTLED_AND_NOT)

    runs = _runs(world)

    assert runs.toward_the_target == {Arm.BASELINE: 5, Arm.CANDIDATE: 8}


def test_runs_named_narrow_the_slugs_runs(tmp_path):
    world = _world(tmp_path, SETTLED_AND_NOT)

    runs = _runs(world, narrowed_to=[1003])

    assert runs.runs == (CalibrationRun(run_id=1003, arm=Arm.CANDIDATE),)


@pytest.mark.parametrize("run_id", [1002, 4242])
def test_a_run_named_that_is_no_settled_run_of_the_slug_is_refused(
    tmp_path, run_id
):
    world = _world(tmp_path, SETTLED_AND_NOT)

    with pytest.raises(RunNotInExperimentError, match=str(run_id)):
        _runs(world, narrowed_to=[run_id])


def test_attempts_of_different_commits_are_no_aa_experiment(tmp_path):
    world = _world(tmp_path, SETTLED_AND_NOT, record=TWO_COMMITS)

    with pytest.raises(NotAnAaExperimentError, match="candidate"):
        _runs(world)


def test_a_slug_with_no_attempts_is_refused(tmp_path):
    world = World(tmp_path)

    with pytest.raises(UnknownSlugError):
        _runs(world)


def test_offline_the_runs_named_are_read_with_no_counts_toward_the_target(
    tmp_path,
):
    world = _world(tmp_path, SETTLED_AND_NOT)

    runs = offline_calibration_runs(
        SLUG, world.repository, run_ids=[1001, 1003]
    )

    assert runs.runs == (
        CalibrationRun(run_id=1001, arm=None),
        CalibrationRun(run_id=1003, arm=None),
    )
    assert runs.toward_the_target is None
    assert world.request_count() == 0


def test_offline_the_attempts_are_read_without_fetching(tmp_path):
    world = _world(tmp_path, SETTLED_AND_NOT)
    read: list[str] = []
    world.repository.history = lambda slug, arm: read.append("fetched")

    offline_calibration_runs(SLUG, world.repository, run_ids=[1001])

    assert read == []


def test_offline_attempts_of_different_commits_are_refused(tmp_path):
    world = _world(tmp_path, SETTLED_AND_NOT, record=TWO_COMMITS)

    with pytest.raises(NotAnAaExperimentError):
        offline_calibration_runs(SLUG, world.repository, run_ids=[1001])


def test_offline_runs_must_be_named(tmp_path):
    world = _world(tmp_path, SETTLED_AND_NOT)

    with pytest.raises(RunsRequiredOfflineError, match="--run"):
        offline_calibration_runs(SLUG, world.repository, run_ids=[])
