import dataclasses
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime

from tasks.shared.clock import Clock

from .admission import ActionsReader, admit, require_within_budget
from .api_requests import ApiRequestLimitReachedError, ApiRequestRecord
from .branches import SLUG_PATTERN, Arm, ExperimentBranch, InvalidSlugError
from .budget import BudgetReading
from .design import (
    CachePolicy,
    ExperimentDesign,
    ExperimentSettings,
    default_max_parallel,
)
from .generator import experiment_workflow
from .history import ArmHistory, ExperimentRecord
from .progress import Progress
from .publish_policy import PublishPolicy
from .push_lock import held_push_lock
from .refusals import ChangeRequiredError, TransientRefusalError
from .runs import AttemptRun
from .schedule import RunTracking, RunWaiter
from .vcs import AttemptBranches, AttemptCommit, PartialPushError, Revisions
from .workflow import UnreadableWorkflowError, Workflow

DEFAULT_REPETITIONS = 5
DEFAULT_TIMEOUT_MINUTES = 60
PIPELINE_PATH = ".github/workflows/main.yml"
PUSH_COMMAND = "mise run ci-experiment:push --"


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
    dry_run: bool = False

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
    request_record: ApiRequestRecord
    progress: Progress
    now: Callable[[], datetime]
    clock: Clock


@dataclasses.dataclass(frozen=True)
class PushedPaired:
    attempts: tuple[AttemptCommit, ...]
    runs: Mapping[ExperimentBranch, AttemptRun]
    pending_because: str | None = None


@dataclasses.dataclass(frozen=True)
class NothingToPush:
    request: ExperimentRequest
    landed: Mapping[Arm, int]


@dataclasses.dataclass(frozen=True)
class WouldPush:
    attempts: tuple[AttemptCommit, ...]
    readings: tuple[BudgetReading, ...]
    requests_this_hour: int


type PushOutcome = PushedPaired | NothingToPush | WouldPush


def push_experiment(
    request: ExperimentRequest, ports: ExperimentPorts
) -> PushOutcome:
    repository = ports.revisions.origin()
    with held_push_lock(
        repository,
        on_wait=lambda: ports.progress.report(
            f"waiting for the push lock of {repository}"
        ),
    ):
        return _push_step(request, ports)


def _push_step(
    request: ExperimentRequest, ports: ExperimentPorts
) -> PushOutcome:
    histories = {arm: _history_of(request.slug, arm, ports) for arm in Arm}
    settings = _settings(request, histories, ports.revisions)
    attempts = tuple(
        attempt
        for arm in request.named_arms
        if (attempt := _next_attempt(request, histories[arm], settings, ports))
    )
    if not attempts:
        return NothingToPush(
            request,
            {arm: histories[arm].landed_repetitions for arm in Arm},
        )
    readings = admit(
        attempts,
        settings,
        [
            plan
            for history in histories.values()
            for plan in history.pending_plans
        ],
        revisions=ports.revisions,
        publish_policy=ports.publish_policy,
        actions=ports.actions,
        now=ports.now,
    )
    if request.dry_run:
        return WouldPush(
            attempts, tuple(readings), ports.request_record.count()
        )
    require_within_budget(readings)
    return _pushed(request, attempts, ports)


def _pushed(
    request: ExperimentRequest,
    attempts: tuple[AttemptCommit, ...],
    ports: ExperimentPorts,
) -> PushedPaired:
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
        return PushedPaired(attempts, {}, pending_because=str(limit))
    return PushedPaired(attempts, runs)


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
    recorded = next(
        (
            attempt.pushed.settings
            for history in histories.values()
            for attempt in history.attempts
        ),
        None,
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
        timeout_minutes=request.timeout_minutes or DEFAULT_TIMEOUT_MINUTES,
        cache_policy=CachePolicy.RESTORE_ONLY,
    )


def _next_attempt(
    request: ExperimentRequest,
    history: ArmHistory,
    settings: ExperimentSettings,
    ports: ExperimentPorts,
) -> AttemptCommit | None:
    repetitions = history.repetitions_toward(request.repetitions)
    if repetitions is None:
        return None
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
        _pipeline_at(tree_from, ports.revisions),
        _pipeline_at(settings.base, ports.revisions),
        design,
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
