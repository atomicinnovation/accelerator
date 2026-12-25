from collections.abc import Mapping
from fractions import Fraction

import pytest

from tasks.shared.ci_timing.errors import NoPrereleaseJobError
from tasks.shared.ci_timing.prerelease_step_times import (
    ExcludedProbe,
    MedianOfPrereleaseSteps,
    NoRecordedTime,
    PrereleaseJobStanding,
    SkippedByCondition,
    SumOfTaskMedians,
)
from tasks.shared.ci_timing.record import (
    AWAITING_APPROVAL,
    CiRunRecord,
    JobConclusion,
    NotReported,
    NotReportedReason,
    Reported,
    RunEvent,
    StepRecord,
)
from tasks.shared.ci_timing.release_estimate import (
    RELEASE_AIM,
    AcceptedAllowance,
    CitedAllowance,
    EstimatedFromRun,
    EstimatedStep,
    MissingAllowance,
    ReleaseEstimate,
    estimate_release,
)
from tasks.shared.ci_timing.release_step_allowances import (
    CitedRunUnavailable,
    EvidenceDoesNotHold,
    EvidenceHolds,
    MeasurementCitation,
    RecordedAcceptance,
    ReleaseStepAllowance,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.run_under_its_workflow import RunUnderItsWorkflow
from tasks.shared.ci_timing.step_identity import (
    ActionUse,
    ShellCommand,
    TaskRun,
)
from tasks.shared.ci_timing.unreadable_run import UnreadableRun
from tasks.shared.ci_timing.workflow import Workflow
from tests.unit.tasks.shared.ci_timing.doubles import job_record, run_record

PRERELEASE_NAME = "Create prerelease"
WITHDRAW_CONDITION = "steps.token.outputs.withdraw == 'true'"
PROBE = "mise run host:runner-speed"
CHECKOUT = "actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"
ATTEST = "actions/attest-build-provenance@0f67c3f4856b2e3261c31976d6725780"
PREPARE = "mise run prerelease:prepare"
SIGN = "mise run prerelease:sign"
LINT = "mise run lint"
WITHDRAW = "mise run token:withdraw"
DOCS = "mise run docs:build"
SAY_HELLO = "echo hello"
CITED_RUN = RunReference(900, 2)

RELEASE_WORKFLOW_TEXT = f"""\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
  prerelease:
    name: {PRERELEASE_NAME}
    runs-on: macos-latest
    needs: build
    steps:
      - name: Probe the runner's speed
        run: {PROBE}
      - name: Checkout code
        uses: {CHECKOUT}
        with:
          fetch-depth: 0
      - name: Prepare prerelease
        run: {PREPARE}
      - name: Sign prerelease
        run: {SIGN}
      - name: Attest binary provenance
        uses: {ATTEST}
      - name: Attest checksum provenance
        uses: {ATTEST}
      - name: Say hello
        run: {SAY_HELLO}
      - name: Withdraw the token
        if: {WITHDRAW_CONDITION}
        run: {WITHDRAW}
      - name: Lint
        run: {LINT}
      - name: Build the docs
        run: {DOCS}
  approve-release:
    runs-on: ubuntu-latest
    needs: prerelease
  release:
    name: Publish release
    runs-on: macos-latest
    needs: approve-release
    steps:
      - name: Probe the runner's speed
        run: {PROBE}
      - name: Check out the release
        uses: actions/checkout@v4
        with:
          ref: main
      - name: Prepare post-stable prerelease
        run: {PREPARE}
      - name: Prepare and sign
        run: "mise run prerelease:prepare ::: prerelease:sign"
      - name: Lint and stabilise
        run: "mise run lint ::: release:stabilise"
      - name: Greet
        run: {SAY_HELLO}
      - name: Attest the binary
        uses: actions/attest-build-provenance@v2
      - name: Attest the checksums
        uses: actions/attest-build-provenance@v2
      - name: Withdraw mise's copy of the job token
        if: {WITHDRAW_CONDITION}
        run: {WITHDRAW}
      - name: Build the release docs
        run: {DOCS}
      - name: Prepare stable release
        run: mise run release:prepare
      - name: Sign stable release
        run: mise run release:sign
      - name: Finalise stable release
        run: mise run release:finalise
  docs:
    runs-on: ubuntu-latest
    needs: release
"""
RELEASE_WORKFLOW = Workflow.parse(RELEASE_WORKFLOW_TEXT)


def _ran(
    command: str, seconds: float, *, name: str | None = None
) -> StepRecord:
    return StepRecord(
        name=name or command,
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
    attempt: int = 1,
    conclusion: JobConclusion = JobConclusion.SUCCESS,
    job_name: str = PRERELEASE_NAME,
    qualifying: bool = True,
) -> CiRunRecord:
    return run_record(
        run_id,
        job_record(job_name, steps=steps, conclusion=conclusion),
        attempt=attempt,
        event=RunEvent.PUSH,
        qualifying=qualifying,
    )


def _main_run(
    run_id: int,
    *,
    checkout: int,
    prepare: int | None,
    sign: int,
    attests: tuple[int, int],
    hello: int,
    lint: int,
) -> CiRunRecord:
    prepared = () if prepare is None else (_ran(PREPARE, prepare),)
    return _record(
        run_id,
        _ran(PROBE, 30),
        _ran(CHECKOUT, checkout),
        *prepared,
        _ran(SIGN, sign),
        _ran(ATTEST, attests[0]),
        _ran(ATTEST, attests[1]),
        _ran(SAY_HELLO, hello),
        _skipped(WITHDRAW),
        _ran(LINT, lint),
        _skipped(DOCS),
    )


MAIN_RUNS = (
    _main_run(
        1, checkout=4, prepare=100, sign=10, attests=(2, 4), hello=1, lint=50
    ),
    _main_run(
        2, checkout=6, prepare=300, sign=20, attests=(6, 8), hello=3, lint=70
    ),
    _main_run(
        3, checkout=8, prepare=None, sign=30, attests=(10, 12), hello=2, lint=60
    ),
)
CITED_RECORD = _record(
    CITED_RUN.run_id,
    _ran(PREPARE, 5051, name="Prepare prerelease"),
    _ran(SIGN, 13, name="Sign prerelease"),
    attempt=2,
)
PREPARE_CITATION = MeasurementCitation(
    run=CITED_RUN,
    job=PRERELEASE_NAME,
    step="Prepare prerelease",
    measured_seconds=Fraction(5051),
    why="the matching prerelease step does the same work",
)
STABILISE_CITATION = MeasurementCitation(
    run=CITED_RUN,
    job=PRERELEASE_NAME,
    step="Sign prerelease",
    measured_seconds=Fraction(13),
    why="stabilising is like signing",
)
SIGN_ACCEPTANCE = RecordedAcceptance(
    accepted_by="Toby Clemson", why="signing takes seconds"
)
ALLOWANCES = (
    ReleaseStepAllowance(
        TaskRun(("release:prepare",)), Fraction(5051), PREPARE_CITATION
    ),
    ReleaseStepAllowance(
        TaskRun(("release:sign",)), Fraction(13), SIGN_ACCEPTANCE
    ),
    ReleaseStepAllowance(
        TaskRun(("lint", "release:stabilise")),
        Fraction(100),
        STABILISE_CITATION,
    ),
    ReleaseStepAllowance(
        TaskRun(("release:unused",)), Fraction(60), SIGN_ACCEPTANCE
    ),
)


def _under(
    workflow: Workflow, *records: CiRunRecord
) -> tuple[RunUnderItsWorkflow, ...]:
    return tuple(RunUnderItsWorkflow(record, workflow) for record in records)


def _estimate(
    records: tuple[CiRunRecord, ...] = MAIN_RUNS,
    cited_runs: Mapping[RunReference, CiRunRecord | UnreadableRun]
    | None = None,
    workflow: Workflow = RELEASE_WORKFLOW,
    runs_under: Workflow = RELEASE_WORKFLOW,
) -> ReleaseEstimate:
    return estimate_release(
        ".github/workflows/main.yml",
        workflow,
        _under(runs_under, *records),
        ALLOWANCES,
        {CITED_RUN: CITED_RECORD} if cited_runs is None else cited_runs,
    )


def _step(estimate: ReleaseEstimate, name: str) -> EstimatedStep:
    [step] = [step for step in estimate.steps if step.step == name]
    return step


def _times(*seconds: int) -> tuple[Fraction, ...]:
    return tuple(Fraction(second) for second in seconds)


def test_the_total_counts_every_timed_release_step() -> None:
    estimate = _estimate()

    assert estimate.total_seconds == 6 + 200 + 220 + 2 + 14 + 0 + 5051 + 13
    assert RELEASE_AIM.shortest == 600
    assert RELEASE_AIM.longest == 900


def test_the_estimate_says_how_much_of_its_total_comes_from_allowances() -> (
    None
):
    assert _estimate().seconds_from_allowances == 5051 + 13


def test_allowances_off_the_counted_chain_are_not_part_of_the_total() -> None:
    workflow = Workflow.parse(
        BRANCHING_RELEASE_TEXT.replace(
            "      - run: mise run g\n  assemble:",
            "      - run: mise run g\n      - run: mise run h\n  assemble:",
        )
    )

    estimate = estimate_release(
        "branching.yml",
        workflow,
        _under(workflow, BRANCHING_RUN),
        (ReleaseStepAllowance(TaskRun(("h",)), Fraction(7), SIGN_ACCEPTANCE),),
        {},
    )

    assert _step(estimate, "Run mise run h").seconds == 7
    assert estimate.seconds_from_allowances == 0


def test_the_estimate_names_its_workflow_and_path() -> None:
    estimate = _estimate()

    assert estimate.workflow == ".github/workflows/main.yml"
    assert estimate.path_jobs == ("release",)
    assert estimate.counted_chain == ("release",)


def test_every_release_step_is_listed_in_order_under_its_job() -> None:
    estimate = _estimate()

    assert [(step.job, step.step) for step in estimate.steps] == [
        ("release", "Probe the runner's speed"),
        ("release", "Check out the release"),
        ("release", "Prepare post-stable prerelease"),
        ("release", "Prepare and sign"),
        ("release", "Lint and stabilise"),
        ("release", "Greet"),
        ("release", "Attest the binary"),
        ("release", "Attest the checksums"),
        ("release", "Withdraw mise's copy of the job token"),
        ("release", "Build the release docs"),
        ("release", "Prepare stable release"),
        ("release", "Sign stable release"),
        ("release", "Finalise stable release"),
    ]


def test_a_step_matched_by_task_takes_its_median() -> None:
    step = _step(_estimate(), "Prepare post-stable prerelease")

    assert step.source == MedianOfPrereleaseSteps(
        identity=TaskRun(("prerelease:prepare",)),
        prerelease_steps=("Prepare prerelease",),
        times=_times(100, 300),
    )
    assert step.seconds == 200
    assert not step.incomplete


def test_a_step_matched_by_action_ignores_its_version_and_inputs() -> None:
    step = _step(_estimate(), "Check out the release")

    assert step.source == MedianOfPrereleaseSteps(
        identity=ActionUse("actions/checkout"),
        prerelease_steps=("Checkout code",),
        times=_times(4, 6, 8),
    )
    assert step.seconds == 6


def test_a_step_with_one_matched_and_one_unmatched_task_is_release_only() -> (
    None
):
    step = _step(_estimate(), "Lint and stabilise")

    assert isinstance(step.source, CitedAllowance)
    assert step.source.identity == TaskRun(("lint", "release:stabilise"))


def test_a_step_running_two_matched_tasks_sums_their_medians() -> None:
    step = _step(_estimate(), "Prepare and sign")

    assert isinstance(step.source, SumOfTaskMedians)
    assert step.seconds == 200 + 20


def test_a_step_matched_by_command_takes_its_median() -> None:
    step = _step(_estimate(), "Greet")

    assert step.source == MedianOfPrereleaseSteps(
        identity=ShellCommand(SAY_HELLO),
        prerelease_steps=("Say hello",),
        times=_times(1, 3, 2),
    )
    assert step.seconds == 2


def test_a_step_run_twice_in_the_prerelease_job_pools_its_times() -> None:
    step = _step(_estimate(), "Attest the binary")

    assert step.source == MedianOfPrereleaseSteps(
        identity=ActionUse("actions/attest-build-provenance"),
        prerelease_steps=(
            "Attest binary provenance",
            "Attest checksum provenance",
        ),
        times=_times(2, 4, 6, 8, 10, 12),
    )
    assert step.seconds == 7


def test_a_release_step_repeated_is_counted_each_time() -> None:
    estimate = _estimate()

    assert _step(estimate, "Attest the binary").seconds == 7
    assert _step(estimate, "Attest the checksums").seconds == 7


def test_a_release_only_step_with_a_cited_allowance_that_holds_takes_it() -> (
    None
):
    step = _step(_estimate(), "Prepare stable release")

    assert step.source == CitedAllowance(
        identity=TaskRun(("release:prepare",)),
        allowance_seconds=Fraction(5051),
        citation=PREPARE_CITATION,
        check=EvidenceHolds(Fraction(5051)),
    )
    assert step.seconds == 5051


def test_a_release_only_step_with_an_accepted_allowance_takes_it() -> None:
    step = _step(_estimate(), "Sign stable release")

    assert step.source == AcceptedAllowance(
        identity=TaskRun(("release:sign",)),
        allowance_seconds=Fraction(13),
        acceptance=SIGN_ACCEPTANCE,
    )
    assert step.seconds == 13


def test_a_release_only_step_with_no_allowance_is_incomplete() -> None:
    estimate = _estimate()
    step = _step(estimate, "Finalise stable release")

    assert step.source == MissingAllowance(TaskRun(("release:finalise",)))
    assert step.seconds is None
    assert step.incomplete
    assert step in estimate.incomplete_steps


def test_a_matched_step_skipped_in_every_record_is_incomplete() -> None:
    estimate = _estimate()
    step = _step(estimate, "Build the release docs")

    assert step.source == NoRecordedTime(
        identity=TaskRun(("docs:build",)),
        prerelease_steps=("Build the docs",),
        missing_part=None,
    )
    assert step in estimate.incomplete_steps


def test_a_step_its_condition_skips_counts_zero() -> None:
    step = _step(_estimate(), "Withdraw mise's copy of the job token")

    assert step.source == SkippedByCondition(WITHDRAW_CONDITION)
    assert step.seconds == 0
    assert not step.incomplete


def test_a_condition_skip_recorded_under_another_condition_is_incomplete() -> (
    None
):
    older = Workflow.parse(
        RELEASE_WORKFLOW_TEXT.replace(f"if: {WITHDRAW_CONDITION}", "if: false")
    )

    step = _step(
        _estimate(runs_under=older), "Withdraw mise's copy of the job token"
    )

    assert isinstance(step.source, NoRecordedTime)
    assert step.incomplete


def test_the_runner_speed_probe_is_excluded() -> None:
    step = _step(_estimate(), "Probe the runner's speed")

    assert step.source == ExcludedProbe()
    assert step.seconds == 0
    assert not step.incomplete


def test_an_even_number_of_records_takes_the_mean_of_the_middle_two() -> None:
    estimate = _estimate(records=MAIN_RUNS[:2])

    assert _step(estimate, "Check out the release").seconds == 5


def test_an_unused_allowance_is_reported() -> None:
    assert _estimate().unused_allowances == (ALLOWANCES[3],)


def test_a_cited_allowance_that_does_not_hold_is_incomplete() -> None:
    estimate = _estimate()
    step = _step(estimate, "Lint and stabilise")

    assert isinstance(step.source, CitedAllowance)
    assert isinstance(step.source.check, EvidenceDoesNotHold)
    assert step.seconds is None
    assert step in estimate.incomplete_steps


def test_the_incomplete_steps_mark_the_estimate_incomplete() -> None:
    estimate = _estimate()

    assert [step.step for step in estimate.incomplete_steps] == [
        "Lint and stabilise",
        "Build the release docs",
        "Finalise stable release",
    ]
    assert not estimate.complete


def test_an_unavailable_cited_run_leaves_its_step_incomplete() -> None:
    unreadable = UnreadableRun("no saved copy of run 900; save it first")

    estimate = _estimate(cited_runs={CITED_RUN: unreadable})
    step = _step(estimate, "Prepare stable release")

    assert isinstance(step.source, CitedAllowance)
    assert step.source.check == CitedRunUnavailable(unreadable.why)
    assert step in estimate.incomplete_steps


def test_the_estimate_lists_the_runs_read_with_their_qualification() -> None:
    awaiting = _record(11, _ran(PREPARE, 100), attempt=4).model_copy(
        update={"conclusion": AWAITING_APPROVAL}
    )
    not_qualifying = _record(12, _ran(PREPARE, 100), qualifying=False)
    failed = _record(13, conclusion=JobConclusion.FAILURE)
    without = _record(14, job_name="Build")

    estimate = _estimate(records=(awaiting, not_qualifying, failed, without))

    assert estimate.runs == (
        EstimatedFromRun(
            reference=RunReference(11, 4),
            qualifying=True,
            provisional=True,
            prerelease_job=PrereleaseJobStanding.GREEN,
        ),
        EstimatedFromRun(
            reference=RunReference(12, 1),
            qualifying=False,
            provisional=False,
            prerelease_job=PrereleaseJobStanding.GREEN,
        ),
        EstimatedFromRun(
            reference=RunReference(13, 1),
            qualifying=True,
            provisional=False,
            prerelease_job=PrereleaseJobStanding.NOT_GREEN,
        ),
        EstimatedFromRun(
            reference=RunReference(14, 1),
            qualifying=True,
            provisional=False,
            prerelease_job=PrereleaseJobStanding.ABSENT,
        ),
    )


def test_a_non_qualifying_green_run_feeds_the_medians() -> None:
    not_qualifying = _record(12, _ran(PREPARE, 700), qualifying=False)

    estimate = _estimate(records=(*MAIN_RUNS, not_qualifying))

    source = _step(estimate, "Prepare post-stable prerelease").source
    assert isinstance(source, MedianOfPrereleaseSteps)
    assert source.times == _times(100, 300, 700)
    assert estimate.runs[-1].qualifying is False


def test_a_workflow_without_a_prerelease_job_has_no_estimate() -> None:
    workflow = Workflow(
        triggers=RELEASE_WORKFLOW.triggers,
        jobs=tuple(
            job for job in RELEASE_WORKFLOW.jobs if job.key != "prerelease"
        ),
    )

    with pytest.raises(NoPrereleaseJobError, match="'prerelease'"):
        _estimate(workflow=workflow)


@pytest.mark.parametrize(
    ("seconds", "holds"),
    [(1, True), (599, True), (600, True), (900, True), (901, False)],
)
def test_the_aim_holds_at_or_under_its_longest(
    seconds: int, holds: bool
) -> None:
    assert RELEASE_AIM.holds(Fraction(seconds)) is holds


BRANCHING_RELEASE_TEXT = f"""\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
  prerelease:
    name: {PRERELEASE_NAME}
    runs-on: macos-latest
    steps:
      - run: mise run a
      - run: mise run b
      - run: mise run c
      - run: mise run d
      - run: mise run e
      - run: mise run f
      - run: mise run g
  approve-release:
    runs-on: ubuntu-latest
    needs: build
  stage:
    runs-on: ubuntu-latest
    needs: approve-release
    steps:
      - run: mise run a
  left:
    runs-on: ubuntu-latest
    needs: stage
    steps:
      - run: mise run b
  right:
    runs-on: ubuntu-latest
    needs: stage
    steps:
      - run: mise run c
      - run: mise run g
  assemble:
    runs-on: ubuntu-latest
    steps:
      - run: mise run e
  release:
    runs-on: macos-latest
    needs: [right, left, assemble]
    steps:
      - run: mise run d
  docs:
    runs-on: ubuntu-latest
    needs: release
    steps:
      - run: mise run f
"""
BRANCHING_RELEASE = Workflow.parse(BRANCHING_RELEASE_TEXT)
BRANCHING_RUN = _record(
    1,
    _ran("mise run a", 10),
    _ran("mise run b", 30),
    _ran("mise run c", 20),
    _ran("mise run d", 5),
    _ran("mise run e", 1000),
    _ran("mise run f", 1000),
    _skipped("mise run g"),
)


def _branching_estimate() -> ReleaseEstimate:
    return estimate_release(
        "branching.yml",
        BRANCHING_RELEASE,
        _under(BRANCHING_RELEASE, BRANCHING_RUN),
        (),
        {},
    )


def test_the_total_follows_the_longer_branch_through_both_jobs() -> None:
    estimate = _branching_estimate()

    assert estimate.path_jobs == ("stage", "left", "right", "release")
    assert estimate.counted_chain == ("stage", "left", "release")
    assert estimate.total_seconds == 10 + 30 + 5


def test_an_incomplete_step_off_the_counted_chain_is_incomplete() -> None:
    estimate = _branching_estimate()

    assert [(step.job, step.step) for step in estimate.incomplete_steps] == [
        ("right", "Run mise run g")
    ]
    assert "right" not in estimate.counted_chain
    assert not estimate.complete


def test_a_complete_estimate_has_no_incomplete_step() -> None:
    estimate = estimate_release(
        "branching.yml",
        BRANCHING_RELEASE,
        _under(
            BRANCHING_RELEASE,
            _record(
                1,
                *(
                    _ran(f"mise run {task}", 1)
                    for task in ("a", "b", "c", "d", "g")
                ),
            ),
        ),
        (),
        {},
    )

    assert estimate.incomplete_steps == ()
    assert estimate.complete
