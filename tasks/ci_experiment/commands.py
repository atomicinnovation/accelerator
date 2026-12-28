import os
from collections.abc import Callable, Mapping
from datetime import datetime

from invoke import Context, Exit, task

from tasks.shared.clock import Clock
from tasks.shared.paths import REPO_ROOT

from .actions_state import GhActions
from .admission import plan_of
from .branches import Arm, ExperimentBranch
from .cache_quota import (
    ExperimentCaches,
    GhExperimentCaches,
    quota_report,
    trim_to_quota,
)
from .design import CachePolicy, ExperimentDesign, default_max_parallel
from .failed_repetition_records import failed_repetition_policy
from .failed_repetitions import ArmRuns, SlugFailures
from .generator import experiment_workflow
from .history import (
    ArmAttempt,
    ArmHistory,
    AttemptStanding,
    RepetitionTally,
    settings_recorded_by,
)
from .live_harness import live_harness
from .measured_lanes import MeasuredLanes
from .progress import PrintedProgress
from .publish_policy import GhPublishPolicy
from .push import (
    ExperimentPorts,
    ExperimentRequest,
    PushedPaired,
    PushedSingleRepetitions,
    PushOutcome,
    WouldPush,
    push_experiment,
    re_running,
)
from .refusals import (
    ChangeRequiredError,
    ExperimentRefusedError,
    TransientRefusalError,
)
from .repetition_records import (
    RepetitionRecords,
    live_repetition_records,
    live_speed_classification,
)
from .run_plan import RepetitionRange
from .runs import (
    AttemptRun,
    AttemptRunState,
    GateReachedNoVerdictError,
    RunTracker,
)
from .schedule import RunTracking
from .speed_class_counts import ClassCounts
from .top_up import (
    AnotherArmCanPush,
    ClassesTooThin,
    FinalState,
    LandedStanding,
    NothingToPush,
    too_thin_to_judge,
)
from .vcs import AttemptBranches, AttemptCommit
from .wall_clock import utc_now
from .workflow import UnreadableWorkflowError, Workflow

PIPELINE = REPO_ROOT / ".github/workflows/main.yml"
EXIT_TRANSIENT = os.EX_TEMPFAIL
EXIT_CHANGE_REQUIRED = 1


class WorkingCopyPipelineUnreadableError(ChangeRequiredError):
    def __init__(self, reason: str) -> None:
        super().__init__(f"{PIPELINE} cannot be read: {reason}")


@task(
    name="generate",
    iterable=["os_"],
    help={
        "slug": "The experiment's slug: lower-case words joined by hyphens.",
        "arm": "baseline or candidate.",
        "attempt": "The attempt number, 1 or more.",
        "job": "The id of the main.yml job under test, e.g. check-cli.",
        "os_": "An OS the job runs on in main.yml; repeat for several.",
        "first_repetition": "The first repetition's number (default 1).",
        "last_repetition": "The last repetition's number (default 5).",
        "max_parallel": (
            "Repetitions run at once (default 2 on ubuntu, 1 with macOS)."
        ),
        "timeout_minutes": (
            "The job's timeout when main.yml sets none (default 60)."
        ),
    },
)
def generate(
    context: Context,
    slug: str | None = None,
    arm: str | None = None,
    attempt: int | None = None,
    job: str | None = None,
    os_: list[str] | None = None,
    first_repetition: int = 1,
    last_repetition: int = 5,
    max_parallel: int | None = None,
    timeout_minutes: int | None = None,
) -> None:
    """Print an attempt's experiment workflow, offline.

    The working copy's main.yml is both the arm's and the base's pipeline.

    Example:
        mise run ci-experiment:generate -- --slug probe --arm baseline
        --attempt 1 --job check-cli --os ubuntu-latest

    """
    print(
        generate_with(
            _working_copy_pipeline(),
            slug=_required("--slug", slug),
            arm=_required("--arm", arm),
            attempt=_whole_number("--attempt", _required("--attempt", attempt)),
            job=_required("--job", job),
            oses=os_ or [],
            first_repetition=_whole_number(
                "--first-repetition", first_repetition
            ),
            last_repetition=_whole_number("--last-repetition", last_repetition),
            max_parallel=None
            if max_parallel is None
            else _whole_number("--max-parallel", max_parallel),
            timeout_minutes=None
            if timeout_minutes is None
            else _whole_number("--timeout-minutes", timeout_minutes),
        ),
        end="",
    )


def _working_copy_pipeline() -> Workflow:
    try:
        return Workflow.load(PIPELINE.read_text())
    except (OSError, UnicodeDecodeError, UnreadableWorkflowError) as error:
        raise refused(WorkingCopyPipelineUnreadableError(str(error))) from error


def generate_with(
    pipeline: Workflow,
    *,
    slug: str,
    arm: str,
    attempt: int,
    job: str,
    oses: list[str],
    first_repetition: int,
    last_repetition: int,
    max_parallel: int | None,
    timeout_minutes: int | None,
) -> str:
    if not oses:
        raise Exit("pass --os at least once", code=EXIT_CHANGE_REQUIRED)
    try:
        design = ExperimentDesign(
            branch=ExperimentBranch(slug, Arm.named(arm), attempt),
            job_id=job,
            oses=tuple(oses),
            repetitions=RepetitionRange(first_repetition, last_repetition),
            max_parallel=default_max_parallel(oses, CachePolicy.RESTORE_ONLY)
            if max_parallel is None
            else max_parallel,
            timeout_minutes=timeout_minutes,
            cache_policy=CachePolicy.RESTORE_ONLY,
        )
        return experiment_workflow(pipeline, design).dump()
    except ExperimentRefusedError as refusal:
        raise refused(refusal) from refusal


def refused(refusal: ExperimentRefusedError) -> Exit:
    transient = isinstance(refusal, TransientRefusalError)
    return Exit(
        str(refusal),
        code=EXIT_TRANSIENT if transient else EXIT_CHANGE_REQUIRED,
    )


def _whole_number(option: str, value: object) -> int:
    try:
        return int(str(value))
    except ValueError:
        raise Exit(
            f"{option} must be a whole number, not {value!r}",
            code=EXIT_CHANGE_REQUIRED,
        ) from None


def push_with(request: ExperimentRequest, ports: ExperimentPorts) -> str:
    try:
        return report_of(push_experiment(request, ports))
    except ExperimentRefusedError as refusal:
        raise refused(refusal) from refusal


def report_of(outcome: PushOutcome) -> str:
    match outcome:
        case PushedPaired(attempts=attempts, runs=runs, pending_because=None):
            return "\n".join(
                f"pushed {_described(attempt)}, run {runs[attempt.branch].id}"
                for attempt in attempts
            )
        case (
            PushedPaired(attempts=attempts, pending_because=reason)
            | PushedSingleRepetitions(attempts=attempts, pending_because=reason)
        ):
            pushed = "\n".join(
                f"pushed {_described(attempt)}" for attempt in attempts
            )
            return (
                f"{pushed}\nthe runs of these attempts count as pending "
                f"until they are listed; listing them stopped: {reason}"
            )
        case NothingToPush() | AnotherArmCanPush() | ClassesTooThin():
            return _final_state_report(outcome)
        case WouldPush(
            attempts=attempts,
            schedule=schedule,
            readings=readings,
            requests_this_hour=requests,
            awaiting=awaiting,
            quota_trim=quota_trim,
            cache_usage=cache_usage,
        ):
            lines = [
                f"would wait for {branch.name}'s run to complete first"
                for branch in awaiting
            ]
            lines.append(f"schedule: {schedule}")
            lines += [
                f"would push {_described(attempt)}" for attempt in attempts
            ]
            lines += [
                f"would re-run {re_running(arm, re_run)}"
                for arm, re_run in outcome.re_runs
            ]
            lines += [
                f"{reading.limit}: {reading.detail}"
                + (" (breached)" if reading.breached else "")
                for reading in readings
            ]
            if cache_usage is not None:
                verdict = (
                    "admitted" if cache_usage.has_room_to_save else "refused"
                )
                lines.append(
                    f"{cache_usage.described}; a saving push would be {verdict}"
                )
            if quota_trim is not None:
                lines += quota_report(quota_trim, dry_run=True)
            lines.append(f"{requests} GitHub API requests in the last hour")
            return "\n".join(lines)


def _final_state_report(outcome: FinalState) -> str:
    match outcome:
        case NothingToPush(standing=standing, raised=raised):
            return _nothing_to_push(standing, raised)
        case AnotherArmCanPush(
            named=named, other=other, push=count, command=command
        ):
            arms = " and ".join(map(str, named))
            return (
                f"nothing to push for {arms}; the {other} arm can push "
                f"{count}: {command}"
            )
        case ClassesTooThin(counts=counts, raised=raised):
            return "\n".join(
                [
                    f"cap reached ({counts.cap} per arm): the experiment "
                    "cannot be judged at this target",
                    *counts.described,
                    "record it as too few runs, or raise --repetitions, and "
                    "with it the cap, with:",
                    raised,
                ]
            )


def _nothing_to_push(
    standing: LandedStanding | ClassCounts, raised: str
) -> str:
    if isinstance(standing, LandedStanding):
        counts = ", ".join(
            f"{arm} {standing.tallies[arm].described}" for arm in Arm
        )
        return (
            f"every arm named meets the target of {standing.target} "
            f"repetitions landed or pending ({counts}); to add more, "
            f"raise --repetitions: {raised}"
        )
    return "\n".join(
        [
            f"the target of {standing.target} landed repetitions per arm is "
            "met in a speed class of every stratum:",
            *standing.described,
            f"to add more, raise --repetitions: {raised}",
            *too_thin_to_judge(standing.target),
        ]
    )


def _described(attempt: AttemptCommit) -> str:
    repetitions = plan_of(attempt).repetitions
    return f"{attempt.branch.name} reps {repetitions.first}-{repetitions.last}"


@task(
    name="push",
    iterable=["arm", "os_", "measured_lane"],
    help={
        "slug": "The experiment's slug: lower-case words joined by hyphens.",
        "arm": "baseline or candidate; repeat for both (the default).",
        "repetitions": (
            "Landed repetitions each arm should reach in one speed class of "
            "each stratum, pushing at most three times this per arm; for an "
            "A/A experiment, repetitions landed or pending per arm (default "
            "5)."
        ),
        "base": "The main commit both arms sit on (first push only).",
        "candidate": "The revision the candidate arm measures (first push).",
        "job": "The id of the main.yml job under test (first push only).",
        "os_": "An OS the job runs on in main.yml; repeat for several.",
        "timeout_minutes": (
            "The job's timeout when main.yml sets none (default 60)."
        ),
        "save_caches": (
            "Save caches under the experiment's own prefix (first push only)."
        ),
        "dry_run": (
            "Report what would be pushed and the headroom; push nothing."
        ),
        "measured_lane": (
            "A mise task the experiment measures (first push only); repeat "
            "for several. A baseline failure outside every measured lane may "
            "be re-run once."
        ),
    },
)
def push(
    context: Context,
    slug: str | None = None,
    arm: list[str] | None = None,
    repetitions: int = 5,
    base: str | None = None,
    candidate: str | None = None,
    job: str | None = None,
    os_: list[str] | None = None,
    timeout_minutes: int | None = None,
    save_caches: bool = False,
    dry_run: bool = False,
    measured_lane: list[str] | None = None,
) -> None:
    """Push an experiment's attempts until each arm reaches its target.

    Networked: reads GitHub with the gh login and pushes with jj. Re-running
    any push of a slug pushes only what its arms still lack, unless a
    failure rules the slug out (see Failed repetitions in tasks/README.md):
    then every push of the slug, dry runs included, refuses, naming the
    command that starts a new slug. For a slug with measured lanes, a push
    also reads the record of each completed run holding a failed
    repetition. Every push waits for its pending repetitions before working
    out what to push, and a
    macOS job is always pushed as single-repetition attempts, waiting for
    each run, so run it in the background. A macOS push stops,
    exiting 75, after 2 waits in a row in which every run waited on
    completed with no repetition landed and one or more cancelled, most
    likely for want of a runner; one wait can hold an attempt of each arm,
    so up to 4 attempts can be lost first. Re-run it once the repository's
    queued jobs have cleared.

    Examples:
        mise run ci-experiment:push -- --slug aa-check-cli --base main@origin
        --candidate main@origin --job check-cli --os ubuntu-latest

        mise run ci-experiment:push -- --slug aa-check-cli --arm candidate
        --repetitions 6

    """
    try:
        request = ExperimentRequest(
            slug=_required("--slug", slug),
            arms=tuple(Arm.named(name) for name in arm or []),
            repetitions=_whole_number("--repetitions", repetitions),
            base=base,
            candidate=candidate,
            job=job,
            oses=tuple(os_ or []),
            timeout_minutes=None
            if timeout_minutes is None
            else _whole_number("--timeout-minutes", timeout_minutes),
            save_caches=save_caches,
            dry_run=dry_run,
            measured_lanes=tuple(measured_lane or []),
        )
    except ExperimentRefusedError as refusal:
        raise refused(refusal) from refusal
    print(push_with(request, _live_ports()))


@task(
    name="runs",
    help={"slug": "The experiment's slug."},
)
def runs(context: Context, slug: str | None = None) -> None:
    """List an experiment's attempts, their runs and landed repetitions.

    Networked: reads GitHub with the gh login: one request per attempt,
    one per page of up to 100 jobs of each run in flight or completed other
    than success or startup_failure, and one for each rejected attempt's
    gate reasons. For a slug with measured lanes it also reads the record
    of each completed run holding a failed repetition, about four
    requests for a run whose copy is not yet saved, to report each
    set-aside and the runs that count.

    Example:
        mise run ci-experiment:runs -- --slug aa-check-cli

    """
    ports = _live_ports()
    try:
        report = runs_with(
            _required("--slug", slug),
            attempt_branches=ports.attempt_branches,
            run_tracker=ports.run_tracker,
            repetition_records=ports.repetition_records,
            now=ports.now,
        )
    except ExperimentRefusedError as refusal:
        raise refused(refusal) from refusal
    print(report)


def _live_ports() -> ExperimentPorts:
    try:
        harness = live_harness()
        github, counted = str(harness.github), harness.gh
        repetition_records = live_repetition_records(
            github, harness.request_record
        )
        speed_classification = live_speed_classification()
    except ExperimentRefusedError as refusal:
        raise refused(refusal) from refusal
    return ExperimentPorts(
        revisions=harness.repository,
        attempt_branches=harness.repository,
        actions=GhActions(github, counted),
        run_tracker=RunTracker(github, counted),
        publish_policy=GhPublishPolicy(github, counted),
        experiment_caches=GhExperimentCaches(github, counted),
        request_record=harness.request_record,
        progress=PrintedProgress(),
        now=utc_now,
        clock=Clock(),
        repetition_records=repetition_records,
        speed_classification=speed_classification,
    )


def runs_with(
    slug: str,
    *,
    attempt_branches: AttemptBranches,
    run_tracker: RunTracking,
    repetition_records: RepetitionRecords,
    now: Callable[[], datetime],
) -> str:
    histories = {
        arm: _arm_history(slug, arm, attempt_branches, run_tracker, now())
        for arm in Arm
    }
    lines = [
        _attempt_line(attempt, run_tracker)
        for history in histories.values()
        for attempt in history.attempts
    ]
    tallies = [
        f"{arm}: {_arm_tally(history.tally)}"
        for arm, history in histories.items()
    ]
    measured = _measured_lanes_of(histories)
    failures = failed_repetition_policy(measured).reported(
        histories, repetition_records
    )
    a_repetition_failed = any(
        history.failed_attempts for history in histories.values()
    )
    rules_the_slug_out = (
        bool(failures.ruled_out) if measured else a_repetition_failed
    )
    refusal = [PUSH_REFUSES_A_FAILED_SLUG] if rules_the_slug_out else []
    return "\n".join(
        [
            *lines,
            *tallies,
            *(aside.described for aside in failures.every_set_aside),
            *(held.described for held in failures.held),
            *_arm_runs_lines(histories, failures, measured),
            *(ruled_out.described for ruled_out in failures.ruled_out),
            *refusal,
        ]
    )


def _arm_history(
    slug: str,
    arm: Arm,
    attempt_branches: AttemptBranches,
    run_tracker: RunTracking,
    moment: datetime,
) -> ArmHistory:
    pushed = attempt_branches.history(slug, arm)
    listed = {
        attempt.branch: run_tracker.run_for(attempt.branch)
        for attempt in pushed.attempts
    }
    return ArmHistory.of(arm, pushed, listed, moment)


def _measured_lanes_of(histories: Mapping[Arm, ArmHistory]) -> MeasuredLanes:
    settings = settings_recorded_by(
        attempt.pushed
        for history in histories.values()
        for attempt in history.attempts
    )
    return MeasuredLanes() if settings is None else settings.measured_lanes


def _arm_runs_lines(
    histories: Mapping[Arm, ArmHistory],
    failures: SlugFailures,
    measured: MeasuredLanes,
) -> list[str]:
    if not measured:
        return []
    return [
        line
        for arm, history in histories.items()
        for line in ArmRuns.of(arm, history, failures).described
    ]


PUSH_REFUSES_A_FAILED_SLUG = (
    "ci-experiment:push refuses this slug: a repetition failed; fix the "
    "task, then start a new slug with the command the push's refusal "
    "ends with"
)


def _arm_tally(tally: RepetitionTally) -> str:
    return f"{tally.landed} landed repetitions{tally.pending_clause}"


def _attempt_line(attempt: ArmAttempt, run_tracker: RunTracking) -> str:
    repetitions = attempt.pushed.plan.repetitions
    return (
        f"{attempt.pushed.branch.name} reps "
        f"{repetitions.first}-{repetitions.last} "
        f"{_run_line(attempt.run, run_tracker)}"
        f"{_not_landed_detail(attempt)}"
    )


def _not_landed_detail(attempt: ArmAttempt) -> str:
    judged = attempt.repetitions
    if not judged.not_landed_with_reasons:
        return ""
    if attempt.standing is AttemptStanding.NOT_LANDED:
        return judged.not_landed_clause
    tally = judged.tally
    return (
        f"; {tally.landed} of {len(judged.outcomes)} repetitions landed"
        f"{tally.pending_clause}{judged.not_landed_clause}"
    )


def _run_line(run: AttemptRun | None, run_tracker: RunTracking) -> str:
    if run is None:
        return "no run yet"
    line = f"{run.id} {run.status} {run.conclusion or '-'}"
    if run.state is not AttemptRunState.REJECTED or run.gate_job_id is None:
        return line
    try:
        reasons = run_tracker.gate_reasons(run.gate_job_id)
    except GateReachedNoVerdictError as no_verdict:
        return f"{line} {no_verdict.reason.title}"
    return f"{line} {','.join(reason.title for reason, _ in reasons.reasons)}"


@task(
    name="quota",
    help={
        "dry_run": "List what would be deleted; delete nothing.",
    },
)
def quota(context: Context, dry_run: bool = False) -> None:
    """Trim the experiments' cache entries to the 20 GB quota.

    Networked: reads and deletes GitHub Actions cache entries with the gh
    login, only those under the ci-experiment- key prefix, least recently
    used first.

    Example:
        mise run ci-experiment:quota -- --dry-run

    """
    ports = _live_ports()
    print(quota_with(ports.experiment_caches, dry_run=dry_run))


def quota_with(caches: ExperimentCaches, *, dry_run: bool) -> str:
    try:
        trim = trim_to_quota(caches, dry_run=dry_run)
    except ExperimentRefusedError as refusal:
        raise refused(refusal) from refusal
    return "\n".join(quota_report(trim, dry_run=dry_run))


def _required[Value](option: str, value: Value | None) -> Value:
    if value is None or value == "":
        raise Exit(f"pass {option}", code=EXIT_CHANGE_REQUIRED)
    return value
