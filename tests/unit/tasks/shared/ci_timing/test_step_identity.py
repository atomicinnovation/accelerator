import pytest

from tasks.shared.ci_log_contract import RUNNER_SPEED_COMMAND
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reported,
    StepRecord,
)
from tasks.shared.ci_timing.step_identity import (
    PROBE_IDENTITY,
    ActionUse,
    ShellCommand,
    StepIdentity,
    TaskRun,
    identity_of_command,
    identity_of_definition,
    identity_of_step_record,
)
from tasks.shared.ci_timing.workflow import Workflow, WorkflowStep
from tasks.shared.paths import REPO_ROOT

MAIN_WORKFLOW = REPO_ROOT / ".github/workflows/main.yml"


def _run(text: str) -> WorkflowStep:
    return WorkflowStep(name=None, run=text, uses=None, condition=None)


def _uses(reference: str) -> WorkflowStep:
    return WorkflowStep(name=None, run=None, uses=reference, condition=None)


def test_a_mise_run_step_is_known_by_its_task() -> None:
    assert identity_of_definition(_run("mise run prerelease:prepare")) == (
        TaskRun(("prerelease:prepare",))
    )


def test_a_task_keeps_its_arguments() -> None:
    with_arguments = identity_of_definition(_run("mise run lint:check --fix"))

    assert with_arguments == TaskRun(("lint:check --fix",))
    assert with_arguments != identity_of_definition(_run("mise run lint:check"))


@pytest.mark.parametrize(
    "run",
    [
        "mise run a && mise run b",
        "mise run a\nmise run b\n",
        "mise run a\n\nmise run b",
        "mise run a ::: b",
    ],
)
def test_a_step_running_several_tasks_lists_each_in_order(run: str) -> None:
    assert identity_of_definition(_run(run)) == TaskRun(("a", "b"))


def test_the_order_of_the_tasks_is_part_of_the_identity() -> None:
    assert identity_of_definition(
        _run("mise run b ::: a")
    ) != identity_of_definition(_run("mise run a ::: b"))


def test_a_run_mixing_a_task_and_a_command_is_a_command() -> None:
    assert identity_of_definition(_run("cd x && mise run a")) == (
        ShellCommand("cd x && mise run a")
    )


def test_a_parallel_group_without_mise_run_is_a_command() -> None:
    assert identity_of_definition(_run("cd x ::: b")) == ShellCommand(
        "cd x ::: b"
    )


def test_an_action_is_known_without_its_version() -> None:
    pinned = identity_of_definition(
        _uses("actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0")
    )

    assert pinned == ActionUse("actions/checkout")
    assert pinned == identity_of_definition(_uses("actions/checkout@v4"))


def test_an_action_in_a_subdirectory_keeps_its_path() -> None:
    assert identity_of_command("github/codeql-action/init@v3") == ActionUse(
        "github/codeql-action/init"
    )


@pytest.mark.parametrize(
    "reference", ["./.github/actions/x", "docker://alpine:3"]
)
def test_a_local_or_docker_action_is_known_by_its_whole_reference(
    reference: str,
) -> None:
    assert identity_of_definition(_uses(reference)) == ActionUse(reference)
    assert identity_of_command(reference) == ActionUse(reference)


def test_any_other_step_is_known_by_its_command_text() -> None:
    assert identity_of_definition(_run("  echo hello\necho world\n")) == (
        ShellCommand("echo hello\necho world")
    )
    assert identity_of_definition(_run("make")) == ShellCommand("make")


def test_a_whitespace_free_local_script_is_classified_by_its_text() -> None:
    assert identity_of_definition(_run("./x.sh")) == ActionUse("./x.sh")


def _expected_identity(step: WorkflowStep) -> StepIdentity:
    if step.uses is not None:
        return ActionUse(step.uses.partition("@")[0])
    assert step.run is not None
    lines = [line.strip() for line in step.run.splitlines() if line.strip()]
    if all(line.startswith("mise run ") for line in lines):
        return TaskRun(
            tuple(
                task.strip()
                for line in lines
                for task in line.removeprefix("mise run ").split(" ::: ")
            )
        )
    return ShellCommand(step.run.strip())


def _main_steps() -> list[WorkflowStep]:
    workflow = Workflow.parse(MAIN_WORKFLOW.read_text())
    return [step for job in workflow.jobs for step in job.steps]


@pytest.mark.parametrize(
    "step", _main_steps(), ids=lambda step: step.display_name
)
def test_every_main_yml_step_is_classified_by_its_kind(
    step: WorkflowStep,
) -> None:
    identity = identity_of_definition(step)

    assert identity == _expected_identity(step)
    if isinstance(identity, ActionUse):
        assert "@" not in identity.action


def test_every_kind_of_step_appears_in_main_yml() -> None:
    kinds = {type(identity_of_definition(step)) for step in _main_steps()}

    assert kinds == {TaskRun, ActionUse, ShellCommand}


@pytest.mark.parametrize(
    "reason",
    [
        NotReportedReason.GITHUB_SUPPLIED_STEP,
        NotReportedReason.NO_WORKFLOW_STEP,
    ],
)
def test_a_step_record_without_a_command_has_no_identity(
    reason: NotReportedReason,
) -> None:
    step = StepRecord(
        name="Set up job",
        command=NotReported(reason=reason),
        execution_seconds=Reported(value=1.0),
    )

    assert identity_of_step_record(step) is None


def test_a_step_record_is_known_by_its_recorded_command() -> None:
    step = StepRecord(
        name="Prepare prerelease",
        command=Reported(value="mise run prerelease:prepare"),
        execution_seconds=Reported(value=3590.0),
    )

    assert identity_of_step_record(step) == TaskRun(("prerelease:prepare",))


def test_the_probe_identity_is_the_identity_of_the_probe_command() -> None:
    assert identity_of_command(RUNNER_SPEED_COMMAND) == PROBE_IDENTITY


@pytest.mark.parametrize(
    ("identity", "shown"),
    [
        (TaskRun(("a", "b --fix")), "a, b --fix"),
        (ActionUse("actions/checkout"), "actions/checkout"),
        (ShellCommand("echo one\necho two"), "echo one"),
    ],
)
def test_an_identity_reads_as_its_tasks_action_or_first_line(
    identity: StepIdentity, shown: str
) -> None:
    assert str(identity) == shown
