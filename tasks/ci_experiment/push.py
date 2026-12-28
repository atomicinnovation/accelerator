import dataclasses
import re
from collections.abc import (
    Callable,
    Collection,
    Iterator,
    Mapping,
    Sequence,
)
from datetime import datetime
from typing import Self

from tasks.shared.ci_timing.speed_classes import SpeedClassification
from tasks.shared.clock import Clock

from .admission import (
    ActionsReader,
    admitting_state,
    budget_readings,
    plan_of,
    require_admissible,
    require_within_budget,
)
from .api_requests import ApiRequestLimitReachedError, ApiRequestRecord
from .branches import SLUG_PATTERN, Arm, ExperimentBranch, InvalidSlugError
from .budget import BudgetReading
from .cache_quota import (
    ExperimentCaches,
    QuotaTrim,
    RepositoryCacheUsage,
    quota_report,
    trim_to_quota,
)
from .design import (
    PUSH_COMMAND,
    CachePolicy,
    ExperimentDesign,
    ExperimentSettings,
    default_max_parallel,
)
from .failed_repetition_records import (
    FailedRepetitionPolicy,
    failed_repetition_policy,
)
from .failed_repetitions import SlugFailures
from .generator import (
    RunnerSpeedNotProbedError,
    experiment_workflow,
    sets_its_own_timeout,
)
from .history import (
    ArmHistory,
    AttemptRepetitions,
    ExperimentRecord,
    ReRun,
    StartAgain,
    settings_recorded_by,
)
from .measured_lanes import MeasuredLanes
from .progress import Progress
from .publish_policy import PublishPolicy
from .push_lock import held_push_lock
from .refusals import ChangeRequiredError, TransientRefusalError
from .repetition_records import RepetitionOnOs, RepetitionRecords
from .run_plan import RepetitionRange
from .runs import (
    AttemptRun,
    AttemptRunState,
    GateReachedNoVerdictError,
    PolledRun,
    RunCancelledError,
    RunFailedToStartError,
    attempt_rejected,
    landed_counts,
)
from .schedule import (
    AwaitedAttempt,
    RunTracking,
    RunWaiter,
    Schedule,
    alternating_arm,
    schedule_policy,
)
from .speed_class_counts import (
    TOP_UP_CAP_MULTIPLE,
    ClassCounts,
    LandedRepetition,
)
from .top_up import (
    FinalState,
    LandedCountTarget,
    SpeedClassTarget,
    TopUpTarget,
    target_lines,
)
from .vcs import AttemptBranches, AttemptCommit, PartialPushError, Revisions
from .workflow import UnreadableWorkflowError, Workflow

DEFAULT_REPETITIONS = 5
CANCELLED_WAITS_BEFORE_STOPPING = 2
MAXIMUM_ATTEMPTS_WITHOUT_LANDING = 3
ATTEMPTS_LOST_BEFORE_STOPPING = len(Arm) * CANCELLED_WAITS_BEFORE_STOPPING
PIPELINE_PATH = ".github/workflows/main.yml"


@dataclasses.dataclass(frozen=True)
class ExperimentRequest:
    slug: str
    arms: tuple[Arm, ...] = ()
    repetitions: int = DEFAULT_REPETITIONS
    base: str | None = None
    candidate: str | None = None
    job: str | None = None
    oses: tuple[str, ...] = ()
    timeout_minutes: int | None = None
    save_caches: bool = False
    dry_run: bool = False
    measured_lanes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not re.fullmatch(SLUG_PATTERN, self.slug):
            raise InvalidSlugError(self.slug)

    @property
    def named_arms(self) -> tuple[Arm, ...]:
        return self.arms or tuple(Arm)

    @property
    def short_form(self) -> str:
        return self.short_form_toward(self.repetitions)

    def short_form_toward(self, target: int) -> str:
        arms = "".join(f" --arm {arm}" for arm in self.arms)
        return f"{PUSH_COMMAND} --slug {self.slug}{arms} --repetitions {target}"


class UnknownSlugError(ChangeRequiredError):
    def __init__(self, slug: str) -> None:
        super().__init__(
            f"no attempts exist for the slug {slug} on origin; a first push "
            "needs --base, --candidate, --job and --os"
        )


class ConflictingSettingError(ChangeRequiredError):
    def __init__(
        self, field: str, recorded: object, request: ExperimentRequest
    ) -> None:
        message = (
            f"the {field} given conflicts with the slug {request.slug}'s "
            f"recorded {field}, {recorded}"
        )
        if field in {"base", "candidate"}:
            message += (
                f"; to keep measuring the recorded commits, run "
                f"{request.short_form}, or to measure the new ones, start a "
                "new slug"
            )
        super().__init__(message)


class PartialPairError(TransientRefusalError):
    def __init__(
        self, pushed: Sequence[ExperimentBranch], request: ExperimentRequest
    ) -> None:
        super().__init__(
            "the push reached origin only in part; pushed "
            f"{', '.join(branch.name for branch in pushed)}; re-running "
            f"completes the pair: {request.short_form}"
        )


class BegunStoppingAtTheFirstFailedTaskError(ChangeRequiredError):
    def __init__(self, slug: str) -> None:
        super().__init__(
            f"the slug {slug} was begun from a harness whose repetition jobs "
            "stop at the first failed task, so finish it from a workspace at "
            "its base or start a new slug"
        )


class ArmPipelineUnreadableError(ChangeRequiredError):
    def __init__(self, revision: str, reason: str) -> None:
        super().__init__(f"the main.yml at {revision} cannot be read: {reason}")


@dataclasses.dataclass(frozen=True)
class ExperimentPorts:
    revisions: Revisions
    attempt_branches: AttemptBranches
    actions: ActionsReader
    run_tracker: RunTracking
    publish_policy: PublishPolicy
    experiment_caches: ExperimentCaches
    request_record: ApiRequestRecord
    progress: Progress
    now: Callable[[], datetime]
    clock: Clock
    repetition_records: RepetitionRecords
    speed_classification: SpeedClassification


@dataclasses.dataclass(frozen=True)
class PushedPaired:
    attempts: tuple[AttemptCommit, ...]
    runs: Mapping[ExperimentBranch, PolledRun]
    pending_because: str | None = None


@dataclasses.dataclass(frozen=True)
class PushedSingleRepetitions:
    attempts: tuple[AttemptCommit, ...]
    awaited: tuple[AwaitedAttempt, ...]
    landed_besides_awaited: Mapping[Arm, int]
    attempts_remain: bool
    start_again: StartAgain
    policy: FailedRepetitionPolicy
    pending_because: str | None = None


@dataclasses.dataclass(frozen=True)
class AwaitingRuns:
    awaited: tuple[AwaitedAttempt, ...]
    landed_besides_awaited: Mapping[Arm, int]
    start_again: StartAgain
    policy: FailedRepetitionPolicy


@dataclasses.dataclass(frozen=True)
class WouldPush:
    attempts: tuple[AttemptCommit, ...]
    schedule: Schedule
    readings: tuple[BudgetReading, ...]
    requests_this_hour: int
    awaiting: tuple[ExperimentBranch, ...] = ()
    quota_trim: QuotaTrim | None = None
    cache_usage: RepositoryCacheUsage | None = None

    @property
    def re_runs(self) -> tuple[tuple[Arm, ReRun], ...]:
        return _re_runs_of(self.attempts)


def _re_runs_of(
    attempts: Sequence[AttemptCommit],
) -> tuple[tuple[Arm, ReRun], ...]:
    return tuple(
        (attempt.branch.arm, re_run)
        for attempt in attempts
        for re_run in attempt.record.re_runs
    )


def re_running(arm: Arm, re_run: ReRun) -> str:
    return (
        f"{arm} rep {re_run.failed_repetition} of run "
        f"{re_run.failed_run_id} as rep {re_run.repetition}"
    )


class SetAsidesReported:
    def __init__(self) -> None:
        self._reported: set[tuple[Arm, int]] = set()

    def report_new(self, failures: SlugFailures, progress: Progress) -> None:
        for aside in failures.every_set_aside:
            seen = (aside.failed.arm, aside.failed.repetition)
            if seen not in self._reported:
                self._reported.add(seen)
                progress.report(aside.described)


class NoRoomToSaveError(TransientRefusalError):
    def __init__(
        self, usage: RepositoryCacheUsage, request: ExperimentRequest
    ) -> None:
        super().__init__(
            f"{usage.described}, so saving its entries could make GitHub "
            "evict main's; a saving experiment waits until the headroom is "
            "there, which tidying the repository's caches (PP-1017) frees, "
            "and restore-only experiments are unaffected; re-run then: "
            f"{request.short_form}"
        )


class SingleRepetitionsPausedError(TransientRefusalError):
    def __init__(
        self, outcome: PushedSingleRepetitions, request: ExperimentRequest
    ) -> None:
        pushed = ", ".join(attempt.branch.name for attempt in outcome.attempts)
        super().__init__(
            f"{outcome.pending_because}; {pushed} pushed, each run counting "
            "as pending until it is listed; re-running continues the "
            f"experiment: {request.short_form}"
        )


@dataclasses.dataclass(frozen=True)
class CancellationStreak:
    waits: tuple[tuple[AttemptRepetitions, ...], ...] = ()

    def after(self, judged: Sequence[AttemptRepetitions]) -> Self:
        if judged and all(attempt.lost_to_cancellation for attempt in judged):
            return dataclasses.replace(self, waits=(*self.waits, tuple(judged)))
        return dataclasses.replace(self, waits=())

    def require_runners(self, request: ExperimentRequest) -> None:
        if len(self.waits) >= CANCELLED_WAITS_BEFORE_STOPPING:
            raise RunnerShortageError(self, request)

    @property
    def attempts(self) -> tuple[AttemptRepetitions, ...]:
        return tuple(attempt for wait in self.waits for attempt in wait)


class RunnerShortageError(TransientRefusalError):
    def __init__(
        self, streak: CancellationStreak, request: ExperimentRequest
    ) -> None:
        cancelled = "".join(
            f"\n{attempt.branch.name} run {attempt.run_id}: {outcome.described}"
            for attempt in streak.attempts
            for outcome in attempt.cancelled
        )
        super().__init__(
            f"a likely runner shortage: in {len(streak.waits)} waits in a "
            "row, every run waited on completed with none of its repetitions "
            "landed and one or more cancelled, most likely because no runner "
            "took them, so the push stops rather than spend the hour's API "
            "requests pushing the owed repetitions again under new numbers:"
            f"{cancelled}\n"
            "once gh run list --status queued is clear, run: "
            f"{request.short_form} (it stops again after "
            f"{CANCELLED_WAITS_BEFORE_STOPPING} more such waits, which can "
            f"lose up to {ATTEMPTS_LOST_BEFORE_STOPPING} attempts, each "
            "spending one of the day's experiment runs)"
        )


class RepetitionsNotLandingError(ChangeRequiredError):
    def __init__(self, arm: Arm, request: ExperimentRequest) -> None:
        super().__init__(
            f"the {arm} arm's last {MAXIMUM_ATTEMPTS_WITHOUT_LANDING} "
            "attempts in a row landed none of their repetitions, so the push "
            "stops rather than spend more of the day's experiment runs; "
            f"mise run ci-experiment:runs -- --slug {request.slug} names why "
            "each did "
            f"not land; once that is fixed, re-run: {request.short_form}"
        )


@dataclasses.dataclass(frozen=True)
class LandingStreak:
    without_landing: Mapping[Arm, int] = dataclasses.field(default_factory=dict)

    def after(self, judged: Sequence[AttemptRepetitions]) -> Self:
        counts = dict(self.without_landing)
        for attempt in judged:
            arm = attempt.branch.arm
            counts[arm] = 0 if attempt.tally.landed else counts.get(arm, 0) + 1
        return dataclasses.replace(self, without_landing=counts)

    def require_landing(self, request: ExperimentRequest) -> None:
        for arm, count in self.without_landing.items():
            if count >= MAXIMUM_ATTEMPTS_WITHOUT_LANDING:
                raise RepetitionsNotLandingError(arm, request)


type PushOutcome = (
    PushedPaired | PushedSingleRepetitions | FinalState | WouldPush
)
type PushStep = PushOutcome | AwaitingRuns


def push_experiment(
    request: ExperimentRequest, ports: ExperimentPorts
) -> PushOutcome:
    waiter = RunWaiter(ports.run_tracker, ports.clock, ports.now)
    streak = CancellationStreak()
    landing = LandingStreak()
    set_asides = SetAsidesReported()
    opening = True
    while True:
        step = _locked_push_step(request, ports, set_asides, opening=opening)
        opening = False
        if isinstance(step, PushedSingleRepetitions) and step.pending_because:
            if step.attempts_remain:
                raise SingleRepetitionsPausedError(step, request)
            return step
        if not isinstance(step, PushedSingleRepetitions | AwaitingRuns):
            return step
        judged = _await_and_judge(step, waiter, request, ports)
        streak = streak.after(judged)
        streak.require_runners(request)
        landing = landing.after(judged)
        landing.require_landing(request)


def _locked_push_step(
    request: ExperimentRequest,
    ports: ExperimentPorts,
    set_asides: SetAsidesReported,
    *,
    opening: bool,
) -> PushStep:
    repository = ports.revisions.origin()
    with held_push_lock(
        repository,
        on_wait=lambda: ports.progress.report(
            f"waiting for the push lock of {repository}"
        ),
    ):
        return _push_step(request, ports, set_asides, opening=opening)


def _push_step(
    request: ExperimentRequest,
    ports: ExperimentPorts,
    set_asides: SetAsidesReported,
    *,
    opening: bool,
) -> PushStep:
    histories = {arm: _history_of(request.slug, arm, ports) for arm in Arm}
    settings = _settings(request, histories, ports.revisions)
    if opening:
        _announce_the_target(request, settings, ports)
    start_again = _start_again(settings, request, ports.revisions)
    policy = failed_repetition_policy(settings.measured_lanes)
    failures = _judged_failures(
        histories, policy, start_again, ports, set_asides
    )
    awaited = _awaited_before_pushing(histories)
    if awaited and not request.dry_run:
        _announce_the_wait(histories, ports)
        return AwaitingRuns(
            awaited, _landed_besides(histories, awaited), start_again, policy
        )
    target = _checked(_target_of(request, histories, settings, ports), ports)
    if (final := target.final_state()) is not None:
        return final
    paired = _next_attempts(
        request, histories, settings, target, failures, ports
    )
    if paired:
        _require_begun_continuing_past_a_failed_task(request, histories)
    require_admissible(paired, settings, ports.revisions)
    moment = ports.now()
    state = admitting_state(ports.publish_policy, ports.actions, moment)
    pending = [
        plan for history in histories.values() for plan in history.pending_plans
    ]
    schedule = schedule_policy([*map(plan_of, paired), *pending], state, moment)
    attempts = (
        paired
        if schedule is Schedule.PAIRED
        else _single_repetition_attempts(
            schedule,
            request,
            paired,
            histories,
            settings,
            target,
            failures,
            ports,
        )
    )
    readings = budget_readings(state, attempts, pending, moment)
    if request.dry_run:
        cache_usage = _cache_usage_for(settings, ports)
        quota_trim = _trimmed_for(settings, ports, dry_run=True)
        return WouldPush(
            attempts,
            schedule,
            tuple(readings),
            ports.request_record.count(),
            tuple(attempt.branch for attempt in awaited),
            quota_trim,
            cache_usage,
        )
    require_within_budget(readings)
    _require_room_to_save(settings, request, ports)
    ports.progress.report(f"schedule: {schedule}")
    for arm, re_run in _re_runs_of(attempts):
        ports.progress.report(f"re-running {re_running(arm, re_run)}")
    quota_trim = _trimmed_for(settings, ports, dry_run=False)
    if quota_trim is not None:
        for line in quota_report(quota_trim, dry_run=False):
            ports.progress.report(line)
    if schedule is Schedule.PAIRED:
        return _pushed_paired(request, attempts, ports)
    return _pushed_single_repetitions(
        request, attempts, histories, start_again, policy, target, ports
    )


def _judged_failures(
    histories: Mapping[Arm, ArmHistory],
    policy: FailedRepetitionPolicy,
    start_again: StartAgain,
    ports: ExperimentPorts,
    set_asides: SetAsidesReported,
) -> SlugFailures:
    failures = policy.before_pushing(
        histories, ports.repetition_records, start_again
    )
    set_asides.report_new(failures, ports.progress)
    for held in failures.held:
        ports.progress.report(held.described)
    return failures


def _require_begun_continuing_past_a_failed_task(
    request: ExperimentRequest, histories: Mapping[Arm, ArmHistory]
) -> None:
    if not all(
        attempt.pushed.continues_past_a_failed_task
        for history in histories.values()
        for attempt in history.attempts
    ):
        raise BegunStoppingAtTheFirstFailedTaskError(request.slug)


def _announce_the_target(
    request: ExperimentRequest,
    settings: ExperimentSettings,
    ports: ExperimentPorts,
) -> None:
    for line in target_lines(
        request.repetitions,
        TOP_UP_CAP_MULTIPLE * request.repetitions,
        aa=settings.measures_one_commit_against_itself,
    ):
        ports.progress.report(line)


def _announce_the_wait(
    histories: Mapping[Arm, ArmHistory], ports: ExperimentPorts
) -> None:
    pending = sum(
        attempt.repetitions.tally.pending
        for history in histories.values()
        for attempt in history.unsettled
    )
    ports.progress.report(f"waiting for {pending} pending repetitions")


def _target_of(
    request: ExperimentRequest,
    histories: Mapping[Arm, ArmHistory],
    settings: ExperimentSettings,
    ports: ExperimentPorts,
) -> TopUpTarget:
    if settings.measures_one_commit_against_itself:
        return LandedCountTarget(
            request.repetitions,
            histories,
            request.named_arms,
            request.short_form_toward,
        )
    counts = ClassCounts.of(
        target=request.repetitions,
        oses=settings.oses,
        classification=ports.speed_classification,
        landed=_landed_repetitions(histories, ports.repetition_records),
    )
    return SpeedClassTarget(
        counts,
        request.named_arms,
        request.short_form_toward,
        lambda arm: dataclasses.replace(request, arms=(arm,)).short_form,
    )


def _checked(target: TopUpTarget, ports: ExperimentPorts) -> TopUpTarget:
    if (refusal := target.refusal()) is not None:
        raise refusal
    for line in target.progress_lines():
        ports.progress.report(line)
    return target


def _landed_repetitions(
    histories: Mapping[Arm, ArmHistory], records: RepetitionRecords
) -> Iterator[LandedRepetition]:
    for arm, history in histories.items():
        for attempt in history.attempts:
            landed = attempt.repetitions.landed_repetitions
            run = attempt.run
            if (
                not landed
                or run is None
                or run.state is AttemptRunState.IN_FLIGHT
            ):
                continue
            plan = attempt.pushed.plan
            jobs = records.repetition_jobs(attempt.pushed.branch, plan, run.id)
            for number in landed:
                yield LandedRepetition(
                    arm,
                    number,
                    {
                        os: jobs[RepetitionOnOs(os, number)].job
                        for os in plan.os_counts
                        if RepetitionOnOs(os, number) in jobs
                    },
                )


def _start_again(
    settings: ExperimentSettings,
    request: ExperimentRequest,
    revisions: Revisions,
) -> StartAgain:
    def command(failed: Collection[Arm]) -> str:
        repeatable = (
            dataclasses.replace(settings, timeout_minutes=None)
            if _the_job_sets_its_own_timeout(settings, revisions)
            else settings
        )
        return repeatable.new_slug_command(request.repetitions, failed)

    return command


def _the_job_sets_its_own_timeout(
    settings: ExperimentSettings, revisions: Revisions
) -> bool:
    return any(
        sets_its_own_timeout(
            _pipeline_at(settings.revision_of(arm), revisions), settings.job_id
        )
        for arm in Arm
    )


def _cache_usage_for(
    settings: ExperimentSettings, ports: ExperimentPorts
) -> RepositoryCacheUsage | None:
    if settings.cache_policy is not CachePolicy.SAVE_UNDER_PREFIX:
        return None
    return ports.experiment_caches.repository_usage()


def _require_room_to_save(
    settings: ExperimentSettings,
    request: ExperimentRequest,
    ports: ExperimentPorts,
) -> None:
    usage = _cache_usage_for(settings, ports)
    if usage is not None and not usage.has_room_to_save:
        raise NoRoomToSaveError(usage, request)


def _trimmed_for(
    settings: ExperimentSettings, ports: ExperimentPorts, *, dry_run: bool
) -> QuotaTrim | None:
    if settings.cache_policy is not CachePolicy.SAVE_UNDER_PREFIX:
        return None
    return trim_to_quota(ports.experiment_caches, dry_run=dry_run)


def _single_repetition_attempts(
    schedule: Schedule,
    request: ExperimentRequest,
    paired: tuple[AttemptCommit, ...],
    histories: Mapping[Arm, ArmHistory],
    settings: ExperimentSettings,
    target: TopUpTarget,
    failures: SlugFailures,
    ports: ExperimentPorts,
) -> tuple[AttemptCommit, ...]:
    pushing = [attempt.branch.arm for attempt in paired]
    arms = (
        [alternating_arm({arm: target.actual_push(arm) for arm in pushing})]
        if schedule is Schedule.ALTERNATING
        else pushing
    )
    singles = tuple(
        _attempt_of(
            request,
            histories[arm],
            histories[arm].next_repetition,
            failures.re_runs_for(arm, histories[arm].next_repetition),
            settings,
            ports,
        )
        for arm in arms
    )
    require_admissible(singles, settings, ports.revisions)
    return singles


def _awaited_before_pushing(
    histories: Mapping[Arm, ArmHistory],
) -> tuple[AwaitedAttempt, ...]:
    return tuple(
        AwaitedAttempt.of(attempt)
        for history in histories.values()
        for attempt in history.unsettled
    )


def _pushed_paired(
    request: ExperimentRequest,
    attempts: tuple[AttemptCommit, ...],
    ports: ExperimentPorts,
) -> PushedPaired:
    _, runs, pending_because = _push_and_list(request, attempts, ports)
    return PushedPaired(attempts, runs, pending_because)


def _pushed_single_repetitions(
    request: ExperimentRequest,
    attempts: tuple[AttemptCommit, ...],
    histories: Mapping[Arm, ArmHistory],
    start_again: StartAgain,
    policy: FailedRepetitionPolicy,
    target: TopUpTarget,
    ports: ExperimentPorts,
) -> PushedSingleRepetitions:
    pushed_at, runs, pending_because = _push_and_list(request, attempts, ports)
    awaited = tuple(
        AwaitedAttempt(
            attempt.branch,
            pushed_at,
            plan_of(attempt),
            run.id if (run := runs.get(attempt.branch)) else None,
        )
        for attempt in attempts
    )
    landed = _landed_besides(histories, awaited)
    for attempt in attempts:
        repetitions = plan_of(attempt).repetitions
        ports.progress.report(
            f"pushed {attempt.branch.name} reps "
            f"{repetitions.first}-{repetitions.last}; landed repetitions: "
            f"{landed_counts(landed)}"
        )
    lacking = sum(target.actual_push(arm) for arm in request.named_arms)
    return PushedSingleRepetitions(
        attempts=attempts,
        awaited=awaited,
        landed_besides_awaited=landed,
        attempts_remain=lacking > len(attempts),
        start_again=start_again,
        policy=policy,
        pending_because=pending_because,
    )


def _push_and_list(
    request: ExperimentRequest,
    attempts: tuple[AttemptCommit, ...],
    ports: ExperimentPorts,
) -> tuple[datetime, dict[ExperimentBranch, PolledRun], str | None]:
    pushed_at = ports.now()
    try:
        ports.attempt_branches.push_attempts(attempts)
    except PartialPushError as partial:
        raise PartialPairError(partial.pushed, request) from partial
    waiter = RunWaiter(ports.run_tracker, ports.clock, ports.now)
    try:
        runs = waiter.wait_until_listed(
            [attempt.branch for attempt in attempts],
            pushed_at,
            request.short_form,
        )
    except ApiRequestLimitReachedError as limit:
        return pushed_at, {}, str(limit)
    return pushed_at, runs, None


def _await_and_judge(
    step: PushedSingleRepetitions | AwaitingRuns,
    waiter: RunWaiter,
    request: ExperimentRequest,
    ports: ExperimentPorts,
) -> tuple[AttemptRepetitions, ...]:
    runs = waiter.wait_until_complete(step.awaited, request.short_form)
    judged = _judged(step.awaited, runs)
    step.policy.after_waiting(judged, step.start_again)
    landed = _landed_after(step, judged)
    _report_judged(judged, runs, landed, ports)
    for awaited in step.awaited:
        _require_landed(
            runs[awaited.branch], awaited.branch, landed, request, ports
        )
    return judged


def _judged(
    awaited: Sequence[AwaitedAttempt],
    runs: Mapping[ExperimentBranch, AttemptRun],
) -> tuple[AttemptRepetitions, ...]:
    return tuple(
        AttemptRepetitions.judged(
            attempt.branch, attempt.plan, runs[attempt.branch]
        )
        for attempt in awaited
    )


def _landed_besides(
    histories: Mapping[Arm, ArmHistory], awaited: Sequence[AwaitedAttempt]
) -> dict[Arm, int]:
    awaited_branches = {attempt.branch for attempt in awaited}
    return {
        arm: sum(
            attempt.repetitions.tally.landed
            for attempt in histories[arm].attempts
            if attempt.pushed.branch not in awaited_branches
        )
        for arm in Arm
    }


def _landed_after(
    step: PushedSingleRepetitions | AwaitingRuns,
    judged: Sequence[AttemptRepetitions],
) -> dict[Arm, int]:
    landed = dict(step.landed_besides_awaited)
    for attempt in judged:
        landed[attempt.branch.arm] += attempt.tally.landed
    return landed


def _report_judged(
    judged: Sequence[AttemptRepetitions],
    runs: Mapping[ExperimentBranch, AttemptRun],
    landed: Mapping[Arm, int],
    ports: ExperimentPorts,
) -> None:
    for attempt in judged:
        run = runs[attempt.branch]
        ports.progress.report(
            f"{attempt.branch.name} run {run.id} {run.state}; landed "
            f"repetitions: {landed_counts(landed)}{attempt.not_landed_clause}"
        )


def _require_landed(
    run: AttemptRun,
    branch: ExperimentBranch,
    landed: Mapping[Arm, int],
    request: ExperimentRequest,
    ports: ExperimentPorts,
) -> None:
    resume = request.short_form
    if run.state is AttemptRunState.CANCELLED:
        raise RunCancelledError(run, branch, resume)
    if run.state is AttemptRunState.FAILED_TO_START:
        raise RunFailedToStartError(run, branch)
    if run.state is not AttemptRunState.REJECTED or run.gate_job_id is None:
        return
    try:
        reasons = ports.run_tracker.gate_reasons(run.gate_job_id)
    except GateReachedNoVerdictError as failed:
        raise GateReachedNoVerdictError(
            run.gate_job_id, landed, resume
        ) from failed
    raise attempt_rejected(reasons, landed, resume)


def _history_of(slug: str, arm: Arm, ports: ExperimentPorts) -> ArmHistory:
    pushed = ports.attempt_branches.history(slug, arm)
    runs = {
        attempt.branch: ports.run_tracker.run_for(attempt.branch)
        for attempt in pushed.attempts
    }
    return ArmHistory.of(arm, pushed, runs, ports.now())


def _settings(
    request: ExperimentRequest,
    histories: Mapping[Arm, ArmHistory],
    revisions: Revisions,
) -> ExperimentSettings:
    recorded = settings_recorded_by(
        attempt.pushed
        for history in histories.values()
        for attempt in history.attempts
    )
    if recorded is None:
        return _first_settings(request, revisions)
    requested: dict[str, tuple[object, object]] = {
        "base": (
            request.base and revisions.resolve(request.base),
            recorded.base,
        ),
        "candidate": (
            request.candidate and revisions.resolve(request.candidate),
            recorded.candidate,
        ),
        "job": (request.job, recorded.job_id),
        "os": (
            request.oses and tuple(sorted(request.oses)),
            tuple(sorted(recorded.oses)),
        ),
        "timeout": (request.timeout_minutes, recorded.timeout_minutes),
        "cache policy": (
            _cache_policy_requested(request),
            recorded.cache_policy,
        ),
        "measured lane": (
            MeasuredLanes.recorded(request.measured_lanes),
            recorded.measured_lanes,
        ),
    }
    for field, (given, kept) in requested.items():
        if given and given != kept:
            raise ConflictingSettingError(field, kept, request)
    return recorded


def _first_settings(
    request: ExperimentRequest, revisions: Revisions
) -> ExperimentSettings:
    if not (
        request.base and request.candidate and request.job and request.oses
    ):
        raise UnknownSlugError(request.slug)
    return ExperimentSettings(
        base=revisions.resolve(request.base),
        candidate=revisions.resolve(request.candidate),
        job_id=request.job,
        oses=request.oses,
        timeout_minutes=request.timeout_minutes,
        cache_policy=_cache_policy_requested(request)
        or CachePolicy.RESTORE_ONLY,
        measured_lanes=MeasuredLanes.of(request.measured_lanes),
    )


def _cache_policy_requested(request: ExperimentRequest) -> CachePolicy | None:
    return CachePolicy.SAVE_UNDER_PREFIX if request.save_caches else None


def _next_attempts(
    request: ExperimentRequest,
    histories: Mapping[Arm, ArmHistory],
    settings: ExperimentSettings,
    target: TopUpTarget,
    failures: SlugFailures,
    ports: ExperimentPorts,
) -> tuple[AttemptCommit, ...]:
    try:
        return tuple(
            attempt
            for arm in request.named_arms
            if arm not in failures.arms_held
            and (
                attempt := _next_attempt(
                    request,
                    histories[arm],
                    target.actual_push(arm),
                    failures,
                    settings,
                    ports,
                )
            )
        )
    except RunnerSpeedNotProbedError as refusal:
        if not any(history.attempts for history in histories.values()):
            raise
        raise refusal.begun_before_the_probe(request.slug) from refusal


def _next_attempt(
    request: ExperimentRequest,
    history: ArmHistory,
    push: int,
    failures: SlugFailures,
    settings: ExperimentSettings,
    ports: ExperimentPorts,
) -> AttemptCommit | None:
    if push <= 0:
        return None
    repetitions = history.repetitions_of(push)
    return _attempt_of(
        request,
        history,
        repetitions,
        failures.re_runs_for(history.arm, repetitions),
        settings,
        ports,
    )


def _attempt_of(
    request: ExperimentRequest,
    history: ArmHistory,
    repetitions: RepetitionRange,
    re_runs: tuple[ReRun, ...],
    settings: ExperimentSettings,
    ports: ExperimentPorts,
) -> AttemptCommit:
    tree_from = history.latest_commit or settings.revision_of(history.arm)
    design = ExperimentDesign(
        branch=ExperimentBranch(
            request.slug, history.arm, history.next_attempt
        ),
        job_id=settings.job_id,
        oses=settings.oses,
        repetitions=repetitions,
        max_parallel=default_max_parallel(settings.oses, settings.cache_policy),
        timeout_minutes=settings.timeout_minutes,
        cache_policy=settings.cache_policy,
    )
    workflow = experiment_workflow(
        _pipeline_at(tree_from, ports.revisions), design
    )
    return AttemptCommit(
        branch=design.branch,
        base=settings.base,
        tree_from=tree_from,
        workflow=workflow.dump(),
        record=ExperimentRecord(
            base=settings.base,
            baseline=settings.base,
            candidate=settings.candidate,
            measured_lanes=settings.measured_lanes,
            re_runs=re_runs,
        ),
    )


def _pipeline_at(revision: str, revisions: Revisions) -> Workflow:
    text = revisions.file_at(revision, PIPELINE_PATH)
    if text is None:
        raise ArmPipelineUnreadableError(revision, "it is missing")
    try:
        return Workflow.load(text)
    except UnreadableWorkflowError as error:
        raise ArmPipelineUnreadableError(revision, str(error)) from error
