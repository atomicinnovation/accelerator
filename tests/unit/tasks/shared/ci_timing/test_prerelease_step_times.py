from collections.abc import Mapping
from fractions import Fraction
from typing import Any

import pytest

from tasks.shared.ci_log_contract import RUNNER_SPEED_COMMAND
from tasks.shared.ci_timing.prerelease_step_times import (
    ExcludedProbe,
    MedianOfPrereleaseSteps,
    NoRecordedTime,
    PrereleaseJobStanding,
    PrereleaseStepTimes,
    ReleaseOnly,
    SkippedByCondition,
    SumOfTaskMedians,
)
from tasks.shared.ci_timing.record import (
    JobConclusion,
    NotReported,
    NotReportedReason,
    Reported,
    RunEvent,
    StepRecord,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.run_under_its_workflow import RunUnderItsWorkflow
from tasks.shared.ci_timing.step_identity import (
    ActionUse,
    ShellCommand,
    TaskRun,
)
from tasks.shared.ci_timing.workflow import Workflow, WorkflowJob, WorkflowStep
from tests.unit.tasks.shared.ci_timing.doubles import job_record, run_record

PRERELEASE_NAME = "Create prerelease"
CHECKOUT = "actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"
WITHDRAW_CONDITION = "steps.token.outputs.withdraw == 'true'"


def _prerelease(*steps: Mapping[str, Any]) -> WorkflowJob:
    return WorkflowJob.from_yaml(
        "prerelease",
        {"name": PRERELEASE_NAME, "runs-on": "macos-latest", "steps": steps},
    )


def _run(text: str, *, condition: str | None = None) -> WorkflowStep:
    return WorkflowStep(name=None, run=text, uses=None, condition=condition)


def _ran(command: str, seconds: float) -> StepRecord:
    return StepRecord(
        name=command,
        command=Reported(value=command),
        execution_seconds=Reported(value=seconds),
    )


def _skipped(command: str) -> StepRecord:
    return StepRecord(
        name=command,
        command=Reported(value=command),
        execution_seconds=NotReported(
            reason=NotReportedReason.STEP_DID_NOT_RUN
        ),
    )


def _record(
    run_id: int,
    *steps: StepRecord,
    conclusion: JobConclusion = JobConclusion.SUCCESS,
    job_name: str = PRERELEASE_NAME,
    under: WorkflowJob | None = None,
) -> RunUnderItsWorkflow:
    return RunUnderItsWorkflow(
        record=run_record(
            run_id,
            job_record(job_name, steps=steps, conclusion=conclusion),
            event=RunEvent.PUSH,
        ),
        workflow=Workflow(
            triggers=frozenset({"push"}),
            jobs=() if under is None else (under,),
        ),
    )


def _times(*seconds: int) -> tuple[Fraction, ...]:
    return tuple(Fraction(second) for second in seconds)


PREPARE = {"name": "Prepare prerelease", "run": "mise run prerelease:prepare"}


def test_a_step_matched_by_task_takes_the_median_of_its_times() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(PREPARE),
        [
            _record(1, _ran("mise run prerelease:prepare", 3590)),
            _record(2, _ran("mise run prerelease:prepare", 5051)),
            _record(3, _ran("mise run prerelease:prepare", 4000)),
        ],
    )

    source = times.source_of(_run("mise run prerelease:prepare"))

    assert source == MedianOfPrereleaseSteps(
        identity=TaskRun(("prerelease:prepare",)),
        prerelease_steps=("Prepare prerelease",),
        times=_times(3590, 5051, 4000),
    )
    assert source.seconds == 4000


def test_a_step_matched_by_action_ignores_version_and_inputs() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(
            {
                "name": "Checkout code",
                "uses": CHECKOUT,
                "with": {"fetch-depth": 0},
            }
        ),
        [_record(1, _ran(CHECKOUT, 4))],
    )

    source = times.source_of(
        WorkflowStep(
            name="Checkout",
            run=None,
            uses="actions/checkout@v4",
            condition=None,
        )
    )

    assert source == MedianOfPrereleaseSteps(
        identity=ActionUse("actions/checkout"),
        prerelease_steps=("Checkout code",),
        times=_times(4),
    )


def test_a_step_matched_by_command_text() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease({"name": "Say", "run": "echo hello\necho world\n"}),
        [_record(1, _ran("echo hello\necho world", 2))],
    )

    assert times.source_of(_run("echo hello\necho world")) == (
        MedianOfPrereleaseSteps(
            identity=ShellCommand("echo hello\necho world"),
            prerelease_steps=("Say",),
            times=_times(2),
        )
    )


def test_a_task_run_twice_in_the_prerelease_job_pools_its_times() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(
            {"name": "Get releaser token", "uses": CHECKOUT},
            {"name": "Refresh releaser token", "uses": CHECKOUT},
        ),
        [
            _record(1, _ran(CHECKOUT, 1), _ran(CHECKOUT, 3)),
            _record(2, _ran(CHECKOUT, 2), _ran(CHECKOUT, 10)),
        ],
    )

    source = times.source_of(_run(CHECKOUT))

    assert source == MedianOfPrereleaseSteps(
        identity=ActionUse("actions/checkout"),
        prerelease_steps=("Get releaser token", "Refresh releaser token"),
        times=_times(1, 3, 2, 10),
    )
    assert source.seconds == Fraction(5, 2)


def test_an_even_count_takes_the_mean_of_the_middle_two() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(PREPARE),
        [
            _record(1, _ran("mise run prerelease:prepare", 3590)),
            _record(2, _ran("mise run prerelease:prepare", 5051)),
        ],
    )

    source = times.source_of(_run("mise run prerelease:prepare"))

    assert isinstance(source, MedianOfPrereleaseSteps)
    assert source.seconds == Fraction(8641, 2)


def test_a_step_missing_from_one_record_takes_the_median_of_the_rest() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(PREPARE),
        [
            _record(1, _ran("mise run prerelease:prepare", 10)),
            _record(2),
            _record(3, _ran("mise run prerelease:prepare", 30)),
        ],
    )

    source = times.source_of(_run("mise run prerelease:prepare"))

    assert isinstance(source, MedianOfPrereleaseSteps)
    assert source.times == _times(10, 30)
    assert source.seconds == 20


@pytest.mark.parametrize(
    "records",
    [
        [_record(1, _skipped("mise run prerelease:prepare"))],
        [_record(1), _record(2)],
    ],
    ids=["skipped without a condition", "absent from every record"],
)
def test_a_step_with_no_time_in_any_record_has_no_recorded_time(
    records: list[RunUnderItsWorkflow],
) -> None:
    times = PrereleaseStepTimes.of(_prerelease(PREPARE), records)

    source = times.source_of(_run("mise run prerelease:prepare"))

    assert source == NoRecordedTime(
        identity=TaskRun(("prerelease:prepare",)),
        prerelease_steps=("Prepare prerelease",),
        missing_part=None,
    )
    assert source.seconds is None


WITHDRAW = {
    "name": "Withdraw",
    "run": "mise run release:withdraw",
    "if": WITHDRAW_CONDITION,
}


def test_a_step_its_condition_skips_on_every_main_run_counts_zero() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(WITHDRAW),
        [
            _record(
                1,
                _skipped("mise run release:withdraw"),
                under=_prerelease(WITHDRAW),
            ),
            _record(2, under=_prerelease(WITHDRAW)),
        ],
    )

    source = times.source_of(
        _run("mise run release:withdraw", condition=WITHDRAW_CONDITION)
    )

    assert source == SkippedByCondition(WITHDRAW_CONDITION)
    assert source.seconds == 0


def test_a_condition_skip_needs_at_least_one_recorded_skip() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(WITHDRAW), [_record(1, under=_prerelease(WITHDRAW))]
    )

    source = times.source_of(
        _run("mise run release:withdraw", condition=WITHDRAW_CONDITION)
    )

    assert isinstance(source, NoRecordedTime)


@pytest.mark.parametrize(
    "match_condition",
    ["steps.token.outputs.withdraw == 'false'", None],
    ids=["a different condition", "no condition"],
)
def test_a_condition_skip_needs_the_same_condition_on_the_match(
    match_condition: str | None,
) -> None:
    match = _prerelease(WITHDRAW | {"if": match_condition})
    times = PrereleaseStepTimes.of(
        match,
        [_record(1, _skipped("mise run release:withdraw"), under=match)],
    )

    source = times.source_of(
        _run("mise run release:withdraw", condition=WITHDRAW_CONDITION)
    )

    assert isinstance(source, NoRecordedTime)


def test_a_condition_skip_needs_every_match_to_carry_the_condition() -> None:
    matches = _prerelease(
        WITHDRAW, WITHDRAW | {"name": "Withdraw again", "if": None}
    )
    times = PrereleaseStepTimes.of(
        matches,
        [
            _record(
                1,
                _skipped("mise run release:withdraw"),
                _skipped("mise run release:withdraw"),
                under=matches,
            )
        ],
    )

    source = times.source_of(
        _run("mise run release:withdraw", condition=WITHDRAW_CONDITION)
    )

    assert isinstance(source, NoRecordedTime)


@pytest.mark.parametrize(
    "run_under",
    [
        _prerelease(WITHDRAW | {"if": "github.ref == 'refs/heads/main'"}),
        _prerelease(WITHDRAW | {"if": None}),
        _prerelease(PREPARE),
        None,
    ],
    ids=[
        "a different condition",
        "no condition",
        "no such step",
        "no prerelease job",
    ],
)
def test_a_condition_skip_needs_the_skip_recorded_under_the_same_condition(
    run_under: WorkflowJob | None,
) -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(WITHDRAW),
        [_record(1, _skipped("mise run release:withdraw"), under=run_under)],
    )

    source = times.source_of(
        _run("mise run release:withdraw", condition=WITHDRAW_CONDITION)
    )

    assert isinstance(source, NoRecordedTime)


def test_a_condition_skip_needs_every_skip_recorded_under_the_condition() -> (
    None
):
    times = PrereleaseStepTimes.of(
        _prerelease(WITHDRAW),
        [
            _record(
                1,
                _skipped("mise run release:withdraw"),
                under=_prerelease(WITHDRAW),
            ),
            _record(
                2,
                _skipped("mise run release:withdraw"),
                under=_prerelease(WITHDRAW | {"if": None}),
            ),
        ],
    )

    source = times.source_of(
        _run("mise run release:withdraw", condition=WITHDRAW_CONDITION)
    )

    assert isinstance(source, NoRecordedTime)


def test_a_step_skipped_in_some_records_takes_the_median_of_its_runs() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(WITHDRAW),
        [
            _record(1, _skipped("mise run release:withdraw")),
            _record(2, _ran("mise run release:withdraw", 7)),
            _record(3, _ran("mise run release:withdraw", 9)),
        ],
    )

    source = times.source_of(
        _run("mise run release:withdraw", condition=WITHDRAW_CONDITION)
    )

    assert isinstance(source, MedianOfPrereleaseSteps)
    assert source.times == _times(7, 9)
    assert source.seconds == 8


def test_a_conditioned_step_that_ran_takes_its_median() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(WITHDRAW),
        [_record(1, _ran("mise run release:withdraw", 7))],
    )

    source = times.source_of(
        _run("mise run release:withdraw", condition=WITHDRAW_CONDITION)
    )

    assert isinstance(source, MedianOfPrereleaseSteps)
    assert source.seconds == 7


def test_the_runner_speed_probe_is_excluded() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease({"name": "Probe", "run": RUNNER_SPEED_COMMAND}),
        [_record(1, _ran(RUNNER_SPEED_COMMAND, 40))],
    )

    source = times.source_of(_run(RUNNER_SPEED_COMMAND))

    assert source == ExcludedProbe()
    assert source.seconds == 0


SIGN = {"name": "Sign prerelease", "run": "mise run prerelease:sign"}
BOTH = [
    _record(
        1,
        _ran("mise run prerelease:prepare", 100),
        _ran("mise run prerelease:sign", 10),
    ),
    _record(
        2,
        _ran("mise run prerelease:prepare", 200),
        _ran("mise run prerelease:sign", 20),
    ),
]


def test_a_step_running_two_matched_tasks_sums_their_medians() -> None:
    times = PrereleaseStepTimes.of(_prerelease(PREPARE, SIGN), BOTH)

    source = times.source_of(
        _run("mise run prerelease:prepare && mise run prerelease:sign")
    )

    assert source == SumOfTaskMedians(
        parts=(
            MedianOfPrereleaseSteps(
                identity=TaskRun(("prerelease:prepare",)),
                prerelease_steps=("Prepare prerelease",),
                times=_times(100, 200),
            ),
            MedianOfPrereleaseSteps(
                identity=TaskRun(("prerelease:sign",)),
                prerelease_steps=("Sign prerelease",),
                times=_times(10, 20),
            ),
        )
    )
    assert source.seconds == 165


def test_a_step_running_two_tasks_matches_a_step_running_both_first() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(
            PREPARE,
            SIGN,
            {"name": "Both", "run": "mise run a ::: b"},
        ),
        [_record(1, _ran("mise run a ::: b", 50))],
    )

    assert times.source_of(_run("mise run a ::: b")) == (
        MedianOfPrereleaseSteps(
            identity=TaskRun(("a", "b")),
            prerelease_steps=("Both",),
            times=_times(50),
        )
    )


def test_a_single_task_takes_no_time_from_a_step_running_it_among_others() -> (
    None
):
    times = PrereleaseStepTimes.of(
        _prerelease({"name": "Both", "run": "mise run a ::: b"}),
        [_record(1, _ran("mise run a ::: b", 50))],
    )

    assert times.source_of(_run("mise run a")) == ReleaseOnly(TaskRun(("a",)))


def test_a_sum_with_a_part_that_has_no_recorded_time_has_no_recorded_time() -> (
    None
):
    times = PrereleaseStepTimes.of(
        _prerelease(PREPARE, SIGN),
        [_record(1, _ran("mise run prerelease:prepare", 100))],
    )

    source = times.source_of(
        _run("mise run prerelease:prepare && mise run prerelease:sign")
    )

    assert source == NoRecordedTime(
        identity=TaskRun(("prerelease:prepare", "prerelease:sign")),
        prerelease_steps=("Prepare prerelease", "Sign prerelease"),
        missing_part=TaskRun(("prerelease:sign",)),
    )


def test_a_step_running_a_matched_and_an_unmatched_task_is_release_only() -> (
    None
):
    times = PrereleaseStepTimes.of(_prerelease(PREPARE), BOTH)

    assert times.source_of(
        _run("mise run prerelease:prepare ::: release:sign")
    ) == ReleaseOnly(TaskRun(("prerelease:prepare", "release:sign")))


def test_a_step_matching_nothing_is_release_only() -> None:
    times = PrereleaseStepTimes.of(_prerelease(PREPARE), BOTH)

    assert times.source_of(_run("mise run release:prepare")) == ReleaseOnly(
        TaskRun(("release:prepare",))
    )


def test_a_record_without_the_prerelease_job_contributes_nothing() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(PREPARE),
        [
            _record(1, _ran("mise run prerelease:prepare", 10)),
            _record(
                2,
                _ran("mise run prerelease:prepare", 1000),
                job_name="Check cli",
            ),
        ],
    )

    source = times.source_of(_run("mise run prerelease:prepare"))

    assert isinstance(source, MedianOfPrereleaseSteps)
    assert source.times == _times(10)


@pytest.mark.parametrize(
    "conclusion", [JobConclusion.FAILURE, JobConclusion.CANCELLED]
)
def test_a_record_whose_prerelease_job_did_not_succeed_contributes_nothing(
    conclusion: JobConclusion,
) -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(PREPARE),
        [
            _record(1, _ran("mise run prerelease:prepare", 10)),
            _record(
                2,
                _ran("mise run prerelease:prepare", 1000),
                conclusion=conclusion,
            ),
        ],
    )

    source = times.source_of(_run("mise run prerelease:prepare"))

    assert isinstance(source, MedianOfPrereleaseSteps)
    assert source.times == _times(10)


def test_each_record_reports_the_standing_of_its_prerelease_job() -> None:
    times = PrereleaseStepTimes.of(
        _prerelease(PREPARE),
        [
            _record(1),
            _record(2, conclusion=JobConclusion.FAILURE),
            _record(3, job_name="Check cli"),
        ],
    )

    assert times.standings == {
        RunReference(1, 1): PrereleaseJobStanding.GREEN,
        RunReference(2, 1): PrereleaseJobStanding.NOT_GREEN,
        RunReference(3, 1): PrereleaseJobStanding.ABSENT,
    }
