from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.repetition_job import repetition_job_name


def test_a_repetition_job_is_named_as_pushed_history_records_it():
    branch = ExperimentBranch("e1-release-guard-macos", Arm.BASELINE, 3)

    assert repetition_job_name(branch, "macos-latest", 3) == (
        "e1-release-guard-macos / baseline / macos-latest / rep 3"
    )
