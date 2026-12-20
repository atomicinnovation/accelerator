import dataclasses
import re
from collections.abc import Iterator, Mapping, Sequence
from enum import StrEnum, unique
from pathlib import Path
from typing import Any

from .branches import (
    EXPERIMENT_BRANCH_ROOT,
    PUSH,
    ExperimentBranch,
    branch_patterns,
    events_of,
    push_filter_admits,
    ref_patterns,
    run_by_experiment_pushes,
)
from .cache_actions import (
    CACHE_ACTIONS,
    EXPERIMENT_CACHE_PREFIX,
    is_cache_step,
)
from .gate_job import GATE_JOB_ID, ActionNotPinnedError, canonical_gate_job
from .publishing import PublishingChain
from .refusals import ChangeRequiredError
from .workflow import (
    Job,
    Permissions,
    Step,
    UnreadableWorkflowError,
    Workflow,
)

PIPELINE_FILE = "main.yml"
RELEASE_SCOPES = ("contents", "packages", "id-token", "attestations")
CACHE_WRITE_SCOPE = "actions"
LOCAL_ACTION_PREFIX = "./"

_RELEASE_COMMAND = re.compile(
    r"\bgh\s+release\b|\bgit\s+(?:tag|push)\b"
    r"|\b(?:mise\s+run|invoke)\s+(?:pre)?release\b"
)
_EXPRESSION_OPENER = "${{"
_SECRET_OTHER_THAN_THE_JOB_TOKEN = re.compile(
    r"\bsecrets\b(?!\s*\.\s*GITHUB_TOKEN\b)", re.IGNORECASE
)
_STATUS_CHECK = re.compile(
    r"\b(?:success|failure|always|cancelled)\s*\(", re.IGNORECASE
)
_FULL_COMMIT_SHA = re.compile(r"[0-9a-f]{40}")


@unique
class GuardRule(StrEnum):
    RELEASES = "releases, publishes, signs or tags"
    DECLARES_AN_ENVIRONMENT = "declares an environment"
    REFERENCES_A_SECRET = "references a secret other than GITHUB_TOKEN"  # noqa: S105 — a rule, not a credential
    CAN_WRITE_OTHER_CACHES = (
        "grants actions: write or leaves the token at the repository default"
    )
    GRANTS_UNNEEDED_WRITE = "grants a write permission no experiment needs"
    SAVES_OUTSIDE_THE_PREFIX = (
        "saves a cache under a key outside the experiments' prefix"
    )
    TRIGGERS_BEYOND_EXPERIMENT_PUSHES = (
        "triggers on anything but pushes to ci-experiment/**"
    )
    BYPASSES_THE_GATE = "lacks the gate job or lets a job start without it"
    RUNS_CODE_IT_CANNOT_SEE = (
        "calls a reusable workflow or a local action the guard cannot see into"
    )
    CANNOT_BE_READ = "cannot be read or classified as a workflow"


@dataclasses.dataclass(frozen=True)
class GuardFinding:
    rule: GuardRule
    where: str


class GuardViolatedError(ChangeRequiredError):
    def __init__(self, findings: Sequence[GuardFinding]) -> None:
        self.reasons: list[tuple[GuardRule, str]] = [
            (finding.rule, finding.where) for finding in findings
        ]
        super().__init__(
            "\n".join(f"{rule}: {detail}" for rule, detail in self.reasons)
        )


def guard_workflows(
    directory: Path, branch: ExperimentBranch
) -> list[GuardFinding]:
    workflows: dict[Path, Workflow] = {}
    findings: list[GuardFinding] = []
    for path in _workflow_files(directory):
        try:
            workflows[path] = Workflow.load(path.read_text())
        except UnreadableWorkflowError as error:
            findings.append(
                GuardFinding(GuardRule.CANNOT_BE_READ, f"{path.name}: {error}")
            )
    pipeline = workflows.get(directory / PIPELINE_FILE)
    if pipeline is None:
        if not findings:
            findings.append(
                GuardFinding(
                    GuardRule.CANNOT_BE_READ, f"{PIPELINE_FILE}: missing"
                )
            )
        return findings
    for path, workflow in workflows.items():
        if is_experiment_workflow(workflow, branch):
            findings.extend(
                GuardFinding(finding.rule, f"{path.name}: {finding.where}")
                for finding in guard_findings(workflow, pipeline, branch)
            )
    return findings


def experiment_workflows(
    directory: Path, branch: ExperimentBranch
) -> list[tuple[Path, Workflow]]:
    experiments: list[tuple[Path, Workflow]] = []
    for path in _workflow_files(directory):
        try:
            workflow = Workflow.load(path.read_text())
        except UnreadableWorkflowError:
            continue
        if is_experiment_workflow(workflow, branch):
            experiments.append((path, workflow))
    return experiments


def is_experiment_workflow(
    workflow: Workflow, branch: ExperimentBranch
) -> bool:
    events = events_of(workflow.triggers)
    return (
        run_by_experiment_pushes(workflow.triggers)
        or push_filter_admits(workflow.triggers, branch.name)
        or any(
            pattern.startswith(EXPERIMENT_BRANCH_ROOT)
            for filters in events.values()
            for pattern in branch_patterns(filters)
        )
    )


def _workflow_files(directory: Path) -> list[Path]:
    return sorted(
        path for path in directory.iterdir() if path.suffix in {".yml", ".yaml"}
    )


def guard_findings(
    workflow: Workflow, pipeline: Workflow, branch: ExperimentBranch
) -> list[GuardFinding]:
    return [
        *_release_findings(workflow, PublishingChain.of(pipeline)),
        *_environment_findings(workflow),
        *_secret_findings(workflow),
        *_cache_write_findings(workflow),
        *_unneeded_write_findings(workflow),
        *_cache_findings(workflow),
        *_trigger_findings(workflow),
        *_gate_findings(workflow, pipeline, branch),
        *_unseen_code_findings(workflow),
    ]


def _release_findings(
    workflow: Workflow, chain: PublishingChain
) -> Iterator[GuardFinding]:
    for where, permissions in _granted_permissions(workflow):
        for scope in RELEASE_SCOPES:
            if permissions.writes(scope):
                yield GuardFinding(
                    GuardRule.RELEASES, f"{where}: grants {scope}: write"
                )
    for job in workflow.jobs.values():
        if job.id in chain:
            yield GuardFinding(
                GuardRule.RELEASES, f"{job.id}: is a publishing job"
            )
        for needed in job.needs:
            if needed in chain:
                yield GuardFinding(
                    GuardRule.RELEASES,
                    f"{job.id}: needs the publishing job {needed}",
                )
        for step in job.steps:
            if command := _RELEASE_COMMAND.search(step.run_text):
                yield GuardFinding(
                    GuardRule.RELEASES,
                    f"{job.id}: {step.name!r} runs {command.group()!r}",
                )


def _environment_findings(workflow: Workflow) -> Iterator[GuardFinding]:
    for job in workflow.jobs.values():
        if job.environment_name is not None:
            yield GuardFinding(
                GuardRule.DECLARES_AN_ENVIRONMENT,
                f"{job.id}: declares the environment {job.environment_name}",
            )


def _secret_findings(workflow: Workflow) -> Iterator[GuardFinding]:
    for job in workflow.jobs.values():
        if "secrets" in job.definition:
            yield GuardFinding(
                GuardRule.REFERENCES_A_SECRET,
                f"{job.id}: passes secrets: {job.definition['secrets']}",
            )
    for where, expression in _expressions(workflow.document, "the workflow"):
        if _SECRET_OTHER_THAN_THE_JOB_TOKEN.search(expression):
            yield GuardFinding(
                GuardRule.REFERENCES_A_SECRET,
                f"{where}: {expression.strip()!r}",
            )


def _expressions(value: object, where: str) -> Iterator[tuple[str, str]]:
    if isinstance(value, Mapping):
        for key, item in value.items():
            if key == "if" and isinstance(item, str):
                yield f"{where}.if", item
            else:
                yield from _expressions(item, f"{where}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _expressions(item, f"{where}[{index}]")
    elif isinstance(value, str) and _EXPRESSION_OPENER in value:
        yield where, value[value.index(_EXPRESSION_OPENER) :]


def _granted_permissions(
    workflow: Workflow,
) -> Iterator[tuple[str, Permissions]]:
    if not workflow.permissions.is_repository_default:
        yield "the workflow", workflow.permissions
    for job in workflow.jobs.values():
        yield job.id, job.effective_permissions


def _cache_write_findings(workflow: Workflow) -> Iterator[GuardFinding]:
    for where, permissions in _granted_permissions(workflow):
        if permissions.is_repository_default:
            yield GuardFinding(
                GuardRule.CAN_WRITE_OTHER_CACHES,
                f"{where}: holds the repository's default permissions",
            )
        elif permissions.writes(CACHE_WRITE_SCOPE):
            yield GuardFinding(
                GuardRule.CAN_WRITE_OTHER_CACHES,
                f"{where}: grants {CACHE_WRITE_SCOPE}: write",
            )


def _unneeded_write_findings(workflow: Workflow) -> Iterator[GuardFinding]:
    needed_elsewhere = {*RELEASE_SCOPES, CACHE_WRITE_SCOPE}
    for where, permissions in _granted_permissions(workflow):
        if permissions.is_write_all:
            yield GuardFinding(
                GuardRule.GRANTS_UNNEEDED_WRITE, f"{where}: grants write-all"
            )
        for scope in sorted(permissions.written_scopes() - needed_elsewhere):
            yield GuardFinding(
                GuardRule.GRANTS_UNNEEDED_WRITE,
                f"{where}: grants {scope}: write",
            )


def _cache_findings(workflow: Workflow) -> Iterator[GuardFinding]:
    for job, step in workflow.all_steps():
        if not is_cache_step(step):
            continue
        cache_action = CACHE_ACTIONS.get(step.action or "")
        if cache_action is None:
            yield GuardFinding(
                GuardRule.SAVES_OUTSIDE_THE_PREFIX,
                f"{job.id}: {step.name!r} uses {step.action}, a caching "
                "action the harness does not know",
            )
        elif cache_action.saves_in(step):
            key = cache_action.effective_key(step)
            if not key.startswith(EXPERIMENT_CACHE_PREFIX):
                yield GuardFinding(
                    GuardRule.SAVES_OUTSIDE_THE_PREFIX,
                    f"{job.id}: {step.name!r} saves under {key!r}",
                )


def _unseen_code_findings(workflow: Workflow) -> Iterator[GuardFinding]:
    for job in workflow.jobs.values():
        called = job.definition.get("uses")
        if called is not None:
            yield GuardFinding(
                GuardRule.RUNS_CODE_IT_CANNOT_SEE,
                f"{job.id}: calls the reusable workflow {called}",
            )
    for job, step in workflow.all_steps():
        if (step.uses or "").startswith(LOCAL_ACTION_PREFIX):
            yield GuardFinding(
                GuardRule.RUNS_CODE_IT_CANNOT_SEE,
                f"{job.id}: {step.name!r} uses the local action {step.uses}",
            )


def _trigger_findings(workflow: Workflow) -> Iterator[GuardFinding]:
    for event, filters in events_of(workflow.triggers).items():
        if event != PUSH:
            yield GuardFinding(
                GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
                f"the workflow: triggers on {event}",
            )
        elif not isinstance(filters, Mapping) or not filters.get("branches"):
            yield GuardFinding(
                GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
                "the workflow: pushes are not filtered to experiment branches",
            )
        else:
            yield from _push_filter_findings(filters)


def _push_filter_findings(
    filters: Mapping[str, Any],
) -> Iterator[GuardFinding]:
    for key in filters:
        if key in {"branches-ignore", "tags", "tags-ignore"}:
            yield GuardFinding(
                GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
                f"the workflow: its push trigger filters on {key}",
            )
    for pattern in ref_patterns(filters, "branches"):
        if not pattern.startswith(("!", EXPERIMENT_BRANCH_ROOT)):
            yield GuardFinding(
                GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
                f"the workflow: pushes to {pattern} trigger it",
            )


def _gate_findings(
    workflow: Workflow, pipeline: Workflow, branch: ExperimentBranch
) -> Iterator[GuardFinding]:
    for key in ("env", "defaults"):
        if key in workflow.document:
            yield GuardFinding(
                GuardRule.BYPASSES_THE_GATE,
                f"the workflow: declares a top-level {key}",
            )
    jobs = workflow.jobs
    gate = jobs.get(GATE_JOB_ID)
    if gate is None:
        yield GuardFinding(
            GuardRule.BYPASSES_THE_GATE, f"the workflow: has no {GATE_JOB_ID}"
        )
    else:
        yield from _canonical_gate_findings(gate, pipeline, branch)
    for job in jobs.values():
        if job.id != GATE_JOB_ID:
            yield from _gated_job_findings(job)


def _canonical_gate_findings(
    gate: Job, pipeline: Workflow, branch: ExperimentBranch
) -> Iterator[GuardFinding]:
    try:
        canonical = canonical_gate_job(branch, pipeline)
    except ActionNotPinnedError as error:
        yield GuardFinding(
            GuardRule.BYPASSES_THE_GATE, f"{PIPELINE_FILE}: {error}"
        )
        return
    if _with_tolerated_pins(gate.definition, canonical) != canonical:
        yield GuardFinding(
            GuardRule.BYPASSES_THE_GATE,
            f"{GATE_JOB_ID}: differs from the canonical gate job for "
            f"{branch.name}",
        )


def _with_tolerated_pins(
    gate: Mapping[str, Any], canonical: Mapping[str, Any]
) -> Mapping[str, Any]:
    steps = gate.get("steps")
    canonical_steps = canonical["steps"]
    if not isinstance(steps, list) or len(steps) != len(canonical_steps):
        return gate
    return {
        **gate,
        "steps": [
            _with_tolerated_pin(step, canonical_step)
            for step, canonical_step in zip(steps, canonical_steps, strict=True)
        ],
    }


def _with_tolerated_pin(step: object, canonical: Mapping[str, Any]) -> object:
    if not isinstance(step, Mapping) or "uses" not in canonical:
        return step
    actual = Step(step)
    expected = Step(canonical)
    if actual.action == expected.action and _FULL_COMMIT_SHA.fullmatch(
        actual.ref or ""
    ):
        return {**step, "uses": canonical["uses"]}
    return step


def _gated_job_findings(job: Job) -> Iterator[GuardFinding]:
    if GATE_JOB_ID not in job.needs:
        yield GuardFinding(
            GuardRule.BYPASSES_THE_GATE,
            f"{job.id}: does not need {GATE_JOB_ID}",
        )
    condition = job.condition
    if isinstance(condition, str) and _STATUS_CHECK.search(condition):
        yield GuardFinding(
            GuardRule.BYPASSES_THE_GATE,
            f"{job.id}: its condition {condition!r} replaces the implicit "
            "success() check, so it could start whatever the gate concludes",
        )
