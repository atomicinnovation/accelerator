import copy
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from typing import Any, Self

from .branches import EXPERIMENT_BRANCH_ROOT, PUSH, ExperimentBranch
from .cache_actions import (
    CACHE_ACTIONS,
    EXPERIMENT_CACHE_PREFIX,
    CacheAction,
    is_cache_step,
)
from .design import CachePolicy, ExperimentDesign
from .gate_job import GATE_JOB_ID, canonical_gate_job
from .job_token import (
    WITHDRAWAL_STEP_NAME,
    exports_a_token_off_main,
    withdraws_the_exported_job_token,
)
from .mac_vm_label import asks_for_a_mac_vm
from .measured_setup import has_its_tools_installed_by_mise
from .publishing import PUBLISH_ENVIRONMENT, publisher_reached_by
from .refusals import ChangeRequiredError
from .repetition_job import matrix_repetition_job_name
from .run_plan import OS_AXIS, REPETITION_AXIS
from .workflow import TRIGGERS_KEY, Document, Job, Step, Workflow

WORKFLOW_NAME = "CI experiment"
REPORT_CPU_COUNTS = "mise run host:cpu-counts"
PROBE_RUNNER_SPEED = "mise run host:runner-speed"
RUN_A_TASK = "mise run "
CONTINUE_PAST_A_FAILED_TASK = "--continue-on-error"
RUN_A_TASK_PAST_A_FAILED_TASK = f"{RUN_A_TASK}{CONTINUE_PAST_A_FAILED_TASK} "
PROBE_TIMEOUT_MINUTES = 2
JOB_UNDER_TEST_PERMISSIONS: Mapping[str, str] = {"contents": "read"}
ARTIFACT = "artifact"
MATRIX_EXCLUSIONS = "exclude"
DEFAULT_TIMEOUT_MINUTES = 60
TIMEOUT_KEY = "timeout-minutes"
EXCUSES_TO_SKIP_OR_FAIL = ("if", "continue-on-error")

type Rewrite = Callable[[Workflow], Workflow]
type CacheStepRewrite = Callable[[CacheAction, Step], Mapping[str, Any] | None]

_PROBE_STEP_KEYS = frozenset({"name", "run", TIMEOUT_KEY})

_JOB_READING_ORDER = (
    "name",
    "needs",
    "strategy",
    "runs-on",
    "timeout-minutes",
    "permissions",
    "env",
)


class PublishingJobRefusedError(ChangeRequiredError):
    def __init__(self, job_id: str, publisher: str) -> None:
        reach = (
            "deploys"
            if job_id == publisher
            else f"needs {publisher}, which deploys"
        )
        super().__init__(
            f"the job {job_id} {reach} to the {PUBLISH_ENVIRONMENT} "
            "environment, so no experiment may run it"
        )


class UnsupportedJobError(ChangeRequiredError):
    def __init__(
        self, job_id: str, reason: str, supported: Iterable[str]
    ) -> None:
        super().__init__(
            f"the job {job_id} {reason}, so it cannot be repeated on its "
            f"own; the jobs an experiment can test are "
            f"{', '.join(supported)}"
        )


class UnsupportedOsError(ChangeRequiredError):
    def __init__(self, job_id: str, os: str, oses: Iterable[str]) -> None:
        super().__init__(
            f"the job {job_id} does not run on {os}; it runs on "
            f"{', '.join(oses)}"
        )


class MacVmRefusedError(ChangeRequiredError):
    def __init__(self, job_id: str, label: str) -> None:
        super().__init__(
            f"the job {job_id} asks for the runner {label}, a VM on "
            "the maintainer's Mac, which serves pull requests and no "
            "experiment"
        )


class CpuCountsNotReportedError(ChangeRequiredError):
    def __init__(self, job_id: str) -> None:
        super().__init__(
            f"the job {job_id} does not run {REPORT_CPU_COUNTS!r}, "
            "unconditionally, straight after installing its tools, so its "
            "repetitions could not be told apart by their runners' CPU counts"
        )


class RunnerSpeedNotProbedError(ChangeRequiredError):
    def __init__(self, job_id: str, advice: str = "") -> None:
        self.job_id = job_id
        super().__init__(
            f"the job {job_id} does not run {PROBE_RUNNER_SPEED!r}, "
            f"unconditionally, with {TIMEOUT_KEY}: {PROBE_TIMEOUT_MINUTES}, "
            "straight after its CPU-count step, so its repetitions could not "
            f"be placed in a runner speed class{advice}"
        )

    def begun_before_the_probe(self, slug: str) -> Self:
        return type(self)(
            self.job_id,
            f"; the slug {slug} was begun from arms that do not probe their "
            "runners, so finish it from a workspace at its base, whose "
            "generator does not require the probe, or start a new slug",
        )


class JobTokenNotWithdrawnError(ChangeRequiredError):
    def __init__(self, job_id: str, install: Step) -> None:
        super().__init__(
            f"the job {job_id}'s step {install.name!r} leaves mise a GitHub "
            f"token off main but is not followed straight away by "
            f"{WITHDRAWAL_STEP_NAME!r}, so its later steps could read mise's "
            "copy of the token"
        )


class TimeoutSetByTheJobError(ChangeRequiredError):
    def __init__(self, job_id: str, own: object, requested: int) -> None:
        super().__init__(
            f"the job {job_id} sets its own timeout-minutes: {own} in "
            f"main.yml, which an experiment keeps; drop --timeout-minutes "
            f"{requested}, or change the job's timeout on main first"
        )


class UnsupportedCacheStepError(ChangeRequiredError):
    def __init__(self, job_id: str, step: Step) -> None:
        super().__init__(
            f"the job {job_id}'s step {step.name!r} caches through "
            f"{step.action}, which the harness can neither make restore-only "
            "nor save under the experiments' prefix"
        )


def oses_of(job: Job) -> tuple[str, ...]:
    oses = _matrix_of(job).get(OS_AXIS)
    if isinstance(oses, list):
        return tuple(map(str, oses))
    return (str(job.definition.get("runs-on")),)


def _runner_labels_of(job: Job) -> tuple[str, ...]:
    runs_on = job.definition.get("runs-on")
    labels = runs_on.get("labels") if isinstance(runs_on, Mapping) else runs_on
    return tuple(map(str, labels if isinstance(labels, list) else [labels]))


def _every_label_of(job: Job) -> tuple[str, ...]:
    return tuple(dict.fromkeys((*_runner_labels_of(job), *oses_of(job))))


def supported_job_ids(pipeline: Workflow) -> tuple[str, ...]:
    return tuple(
        job_id
        for job_id, job in pipeline.jobs.items()
        if publisher_reached_by(pipeline, job_id) is None
        and _why_it_cannot_repeat_alone(job) is None
        and not asks_for_a_mac_vm(_every_label_of(job))
    )


def experiment_workflow(
    arm_pipeline: Workflow, design: ExperimentDesign
) -> Workflow:
    _require_testable(arm_pipeline, design)
    rewrites: Sequence[Rewrite] = (
        keep_only_job(design.job_id),
        run_unconditionally_and_required_to_pass,
        continuing_past_a_failed_task,
        trigger_on_experiment_pushes,
        repeat_over(design),
        name_by_repetition(design.branch),
        gate_behind(canonical_gate_job(design.branch)),
        caches_kept_by(design),
        narrow_permissions,
        bound_by_timeout(design.timeout_minutes),
        in_reading_order,
    )
    workflow = arm_pipeline
    for rewrite in rewrites:
        workflow = rewrite(workflow)
    return workflow


def _require_testable(pipeline: Workflow, design: ExperimentDesign) -> None:
    job_id = design.job_id
    _require_no_mac_vm(job_id, design.oses)
    publisher = publisher_reached_by(pipeline, job_id)
    if publisher is not None:
        raise PublishingJobRefusedError(job_id, publisher)
    job = pipeline.jobs.get(job_id)
    if job is None:
        raise UnsupportedJobError(
            job_id, "is not defined in main.yml", supported_job_ids(pipeline)
        )
    _require_no_mac_vm(job_id, _every_label_of(job))
    reason = _why_it_cannot_repeat_alone(job)
    if reason is not None:
        raise UnsupportedJobError(job_id, reason, supported_job_ids(pipeline))
    for os in design.oses:
        if os not in oses_of(job):
            raise UnsupportedOsError(job_id, os, oses_of(job))
    steps_after_reporting_cpu_counts = [
        probes
        for reports, probes in _measured_setups(job)
        if _reports_cpu_counts_once_its_tools_are_installed(reports)
    ]
    if not steps_after_reporting_cpu_counts:
        raise CpuCountsNotReportedError(job_id)
    if not any(
        _probes_runner_speed_after_reporting_cpu_counts(probes)
        for probes in steps_after_reporting_cpu_counts
    ):
        raise RunnerSpeedNotProbedError(job_id)
    install = next(_installs_leaving_a_token_exported_off_main(job), None)
    if install is not None:
        raise JobTokenNotWithdrawnError(job_id, install)
    _require_no_second_timeout(job, design.timeout_minutes)


def _require_no_mac_vm(job_id: str, labels: Sequence[str]) -> None:
    for label in labels:
        if asks_for_a_mac_vm((label,)):
            raise MacVmRefusedError(job_id, label)


def sets_its_own_timeout(pipeline: Workflow, job_id: str) -> bool:
    job = pipeline.jobs.get(job_id)
    return job is not None and TIMEOUT_KEY in job.definition


def _require_no_second_timeout(job: Job, requested: int | None) -> None:
    own = job.definition.get(TIMEOUT_KEY)
    if own is not None and requested is not None and own != requested:
        raise TimeoutSetByTheJobError(job.id, own, requested)


def _measured_setups(job: Job) -> Iterator[tuple[Step, Step | None]]:
    steps = job.steps
    for index, reports in enumerate(steps):
        if has_its_tools_installed_by_mise(steps, index):
            probes = steps[index + 1] if index + 1 < len(steps) else None
            yield reports, probes


def _installs_leaving_a_token_exported_off_main(job: Job) -> Iterator[Step]:
    steps = job.steps
    for index, install in enumerate(steps):
        following = steps[index + 1 : index + 2]
        if exports_a_token_off_main(install) and not (
            following and withdraws_the_exported_job_token(following[0])
        ):
            yield install


def _reports_cpu_counts_once_its_tools_are_installed(reports: Step) -> bool:
    return (
        reports.run_text.strip() == REPORT_CPU_COUNTS
        and reports.condition is None
        and not reports.continues_on_error
    )


def _probes_runner_speed_after_reporting_cpu_counts(
    probes: Step | None,
) -> bool:
    return (
        probes is not None
        and probes.run_text.strip() == PROBE_RUNNER_SPEED
        and probes.definition.get(TIMEOUT_KEY) == PROBE_TIMEOUT_MINUTES
        and set(probes.definition) == _PROBE_STEP_KEYS
    )


def _why_it_cannot_repeat_alone(job: Job) -> str | None:
    if job.needs:
        return f"needs {', '.join(job.needs)}"
    if any(ARTIFACT in (step.action or "") for step in job.steps):
        return f"hands off {ARTIFACT}s"
    if job.definition.get("outputs"):
        return "hands off outputs"
    if set(_matrix_of(job)) - {OS_AXIS, MATRIX_EXCLUSIONS}:
        return "varies its matrix over more than the os"
    return None


def _matrix_of(job: Job) -> Mapping[str, Any]:
    strategy = job.definition.get("strategy")
    matrix = strategy.get("matrix") if isinstance(strategy, Mapping) else None
    return matrix if isinstance(matrix, Mapping) else {}


def _the_job(document: Document) -> tuple[str, dict[str, Any]]:
    return next(
        (job_id, job)
        for job_id, job in document["jobs"].items()
        if job_id != GATE_JOB_ID
    )


def _rewriting_the_job(
    change: Callable[[dict[str, Any]], None],
) -> Rewrite:
    def rewrite(workflow: Workflow) -> Workflow:
        document = copy.deepcopy(workflow.document)
        change(_the_job(document)[1])
        return Workflow(document)

    return rewrite


def keep_only_job(job_id: str) -> Rewrite:
    def rewrite(workflow: Workflow) -> Workflow:
        document = copy.deepcopy(workflow.document)
        job = document["jobs"][job_id]
        inherited = document.get("env") or {}
        if inherited:
            job["env"] = {**inherited, **(job.get("env") or {})}
        return Workflow({"jobs": {job_id: job}})

    return rewrite


def _drop_excuses_to_skip_or_fail(job: dict[str, Any]) -> None:
    for key in EXCUSES_TO_SKIP_OR_FAIL:
        job.pop(key, None)


run_unconditionally_and_required_to_pass = _rewriting_the_job(
    _drop_excuses_to_skip_or_fail
)


def _runs_one_task_step(step: Step) -> bool:
    command = step.run_text.strip()
    return (
        command.startswith(RUN_A_TASK)
        and "\n" not in command
        and command not in {REPORT_CPU_COUNTS, PROBE_RUNNER_SPEED}
    )


def _continuing_past_a_failed_task(
    step: Mapping[str, Any],
) -> Mapping[str, Any]:
    if not _runs_one_task_step(Step(step)):
        return step
    tasks = Step(step).run_text.strip().removeprefix(RUN_A_TASK)
    return {**step, "run": f"{RUN_A_TASK_PAST_A_FAILED_TASK}{tasks}"}


def _run_every_task_to_its_end(job: dict[str, Any]) -> None:
    job["steps"] = [
        _continuing_past_a_failed_task(step) for step in job["steps"]
    ]


continuing_past_a_failed_task = _rewriting_the_job(_run_every_task_to_its_end)


def continues_past_a_failed_task(workflow: Workflow) -> bool:
    _, job = _the_job(workflow.document)
    return any(
        Step(step).run_text.strip().startswith(RUN_A_TASK_PAST_A_FAILED_TASK)
        for step in job["steps"]
    )


def trigger_on_experiment_pushes(workflow: Workflow) -> Workflow:
    return Workflow(
        {
            "name": WORKFLOW_NAME,
            TRIGGERS_KEY: {PUSH: {"branches": [f"{EXPERIMENT_BRANCH_ROOT}**"]}},
            **copy.deepcopy(workflow.document),
        }
    )


def repeat_over(design: ExperimentDesign) -> Rewrite:
    def change(job: dict[str, Any]) -> None:
        job["strategy"] = {
            "fail-fast": False,
            "max-parallel": design.max_parallel,
            "matrix": {
                OS_AXIS: list(design.oses),
                REPETITION_AXIS: list(design.repetitions.repetitions),
            },
        }

    return _rewriting_the_job(change)


def name_by_repetition(branch: ExperimentBranch) -> Rewrite:
    def rewrite(workflow: Workflow) -> Workflow:
        document = copy.deepcopy(workflow.document)
        _, job = _the_job(document)
        job["name"] = matrix_repetition_job_name(branch)
        return Workflow(
            {
                "name": document.pop("name"),
                "run-name": f"{branch.slug} / {branch.arm} / attempt "
                f"{branch.attempt}",
                **document,
            }
        )

    return rewrite


def gate_behind(gate: Mapping[str, Any]) -> Rewrite:
    def rewrite(workflow: Workflow) -> Workflow:
        document = copy.deepcopy(workflow.document)
        job_id, job = _the_job(document)
        job["needs"] = GATE_JOB_ID
        document["jobs"] = {GATE_JOB_ID: copy.deepcopy(gate), job_id: job}
        return Workflow(document)

    return rewrite


def cache_policy_of(workflow: Workflow) -> CachePolicy:
    _, job = _the_job(workflow.document)
    saves = any(
        (action := CACHE_ACTIONS.get(step.action or "")) is not None
        and action.saves_in(step)
        for step in map(Step, job["steps"])
    )
    return CachePolicy.SAVE_UNDER_PREFIX if saves else CachePolicy.RESTORE_ONLY


def caches_kept_by(design: ExperimentDesign) -> Rewrite:
    if design.cache_policy is CachePolicy.SAVE_UNDER_PREFIX:
        return _rewriting_cache_steps(
            _saving_under(experiment_cache_prefix_of(design.branch))
        )
    return restore_only_caches


def experiment_cache_prefix_of(branch: ExperimentBranch) -> str:
    return f"{EXPERIMENT_CACHE_PREFIX}{branch.slug}-{branch.arm}-"


def _restoring_only(
    action: CacheAction, step: Step
) -> Mapping[str, Any] | None:
    return None if action.restore_only is None else action.restore_only.of(step)


def _saving_under(prefix: str) -> CacheStepRewrite:
    return lambda action, step: action.saving_under(step, prefix)


def _rewriting_cache_steps(rewrite_step: CacheStepRewrite) -> Rewrite:
    def rewrite(workflow: Workflow) -> Workflow:
        document = copy.deepcopy(workflow.document)
        job_id, job = _the_job(document)
        job["steps"] = [
            _rewritten(job_id, Step(step), rewrite_step)
            for step in job["steps"]
        ]
        return Workflow(document)

    return rewrite


def _rewritten(
    job_id: str, step: Step, rewrite_step: CacheStepRewrite
) -> Mapping[str, Any]:
    if not is_cache_step(step):
        return step.definition
    action = CACHE_ACTIONS.get(step.action or "")
    rewritten = None if action is None else rewrite_step(action, step)
    if rewritten is None:
        raise UnsupportedCacheStepError(job_id, step)
    return rewritten


restore_only_caches = _rewriting_cache_steps(_restoring_only)


def narrow_permissions(workflow: Workflow) -> Workflow:
    document = copy.deepcopy(workflow.document)
    _, job = _the_job(document)
    job["permissions"] = dict(JOB_UNDER_TEST_PERMISSIONS)
    jobs = document.pop("jobs")
    return Workflow({**document, "permissions": {}, "jobs": jobs})


def bound_by_timeout(requested_minutes: int | None) -> Rewrite:
    def change(job: dict[str, Any]) -> None:
        job.setdefault(
            TIMEOUT_KEY, requested_minutes or DEFAULT_TIMEOUT_MINUTES
        )

    return _rewriting_the_job(change)


def _put_in_reading_order(job: dict[str, Any]) -> None:
    leading = {key: job[key] for key in _JOB_READING_ORDER if key in job}
    trailing = {key: job[key] for key in job if key not in leading}
    job.clear()
    job.update({**leading, **trailing})


in_reading_order = _rewriting_the_job(_put_in_reading_order)
