from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.repetition_job import repetition_job_name


def test_a_repetition_job_is_named_as_pushed_history_records_it():
    branch = ExperimentBranch("e1-release-guard-macos", Arm.BASELINE, 3)

    assert repetition_job_name(branch, "blacksmith-6vcpu-macos-27", 3) == (
        "e1-release-guard-macos / baseline / blacksmith-6vcpu-macos-27 / rep 3"
    )
