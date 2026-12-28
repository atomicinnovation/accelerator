import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.generator import experiment_workflow
from tasks.ci_experiment.run_plan import RepetitionRange
from tasks.ci_experiment.workflow import Workflow
from tasks.shared.paths import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github/workflows"
PR_AND_MAIN_WORKFLOWS = ("main.yml", "runtime-pin-guard.yml")
CONTINUING_FLAGS = {"-c", "--continue-on-error"}


def _flags_given_to_mise_run(command: str) -> list[str]:
    flags: list[str] = []
    for line in command.splitlines():
        _, ran, after = line.partition("mise run")
        if not ran:
            continue
        for word in after.split():
            if not word.startswith("-"):
                break
            flags.append(word)
    return flags


def _load(name: str) -> Workflow:
    return Workflow.load((WORKFLOWS / name).read_text())


@pytest.mark.parametrize("name", PR_AND_MAIN_WORKFLOWS)
def test_no_pr_or_main_job_continues_past_a_failed_task(name):
    continuing = [
        (job.id, step.name)
        for job, step in _load(name).all_steps()
        if CONTINUING_FLAGS & set(_flags_given_to_mise_run(step.run_text))
    ]

    assert continuing == []


def test_the_flags_given_to_mise_run_stop_at_its_first_task():
    assert _flags_given_to_mise_run("mise run -c lint -- -c") == ["-c"]


def test_the_experiment_built_from_main_continues_past_a_failed_task():
    experiment = experiment_workflow(
        _load("main.yml"),
        ExperimentDesign(
            branch=ExperimentBranch("probe", Arm.BASELINE, 1),
            job_id="test-integration",
            oses=("ubuntu-latest",),
            repetitions=RepetitionRange(1, 1),
            max_parallel=1,
            timeout_minutes=None,
            cache_policy=CachePolicy.RESTORE_ONLY,
        ),
    )

    task_step = next(
        step
        for job, step in experiment.all_steps()
        if job.id == "test-integration" and step.name == "Run integration tests"
    )
    assert "--continue-on-error" in _flags_given_to_mise_run(
        task_step.run_text
    )
