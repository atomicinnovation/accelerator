from collections.abc import Iterator, Mapping

from tasks.ci_experiment.cache_actions import EXPERIMENT_CACHE_PREFIX
from tasks.ci_experiment.workflow import (
    CHECKOUT_ACTION,
    MISE_ACTION,
    RUST_CACHE_ACTION,
    Job,
    Step,
    Workflow,
)
from tasks.shared.release_fidelity import RELEASE_BUILDING_JOB_KEYS
from tests.unit.tasks.rust_cache_rules import CACHE_PINS_OUTPUT
from tests.unit.tasks.workflow_model import uses_action

RELEASE_WORKFLOW = "main.yml"
ACTIONS_THAT_RESTORE_NO_UNLISTED_CACHE = frozenset(
    {
        "actions/attest-build-provenance",
        CHECKOUT_ACTION,
        "actions/create-github-app-token",
        "actions/download-artifact",
        MISE_ACTION,
        RUST_CACHE_ACTION,
    }
)
ACTIONS_THAT_SAVE_A_NAMED_CACHE = ("actions/cache", "actions/cache/save")
RUST_CACHE_NAME = "v0-rust-"
EXPRESSION = "${{"
RELEASE_MISE_INPUTS = frozenset(
    {"github_token", "version", "sha256", "install", "cache", "experimental"}
)
RELEASE_RUST_CACHE_INPUTS = frozenset({"key", "workspaces"})


def release_cache_findings(workflows: Mapping[str, Workflow]) -> list[str]:
    return [
        *(
            f"{RELEASE_WORKFLOW} {job_id}: {finding}"
            for job_id in RELEASE_BUILDING_JOB_KEYS
            for finding in _release_job_findings(
                workflows[RELEASE_WORKFLOW].jobs.get(job_id)
            )
        ),
        *(
            f"{file_name} {job.id}: {finding}"
            for file_name, workflow in workflows.items()
            for job in workflow.jobs.values()
            for finding in _shared_name_findings(file_name, job)
        ),
    ]


def _release_job_findings(job: Job | None) -> Iterator[str]:
    if job is None:
        yield "the job is missing"
        return
    if not any(step.action == MISE_ACTION for step in job.steps):
        yield f"no {MISE_ACTION} step"
    for step in job.steps:
        if (
            step.action is not None
            and step.action not in ACTIONS_THAT_RESTORE_NO_UNLISTED_CACHE
        ):
            yield f"{step.action} is not a listed action"
        if step.action == MISE_ACTION:
            yield from _tools_cache_findings(step)
        if step.action == RUST_CACHE_ACTION:
            yield from _cargo_cache_findings(step)


def _tools_cache_findings(step: Step) -> Iterator[str]:
    for name in sorted(step.inputs.keys() - RELEASE_MISE_INPUTS):
        yield f"{MISE_ACTION} sets {name}"
    if "cache" not in step.inputs:
        yield f"{MISE_ACTION} sets no cache input, which must be false"
    elif step.inputs["cache"] is not False:
        yield (
            f"{MISE_ACTION} sets cache to {step.inputs['cache']!r}, not to "
            "the boolean false"
        )


def _cargo_cache_findings(step: Step) -> Iterator[str]:
    for name in sorted(step.inputs.keys() - RELEASE_RUST_CACHE_INPUTS):
        yield f"{RUST_CACHE_ACTION} sets {name}"
    workspaces = str(step.inputs.get("workspaces", "")).split("\n")
    if [line.strip() for line in workspaces if line.strip()] != ["cli"]:
        yield f"{RUST_CACHE_ACTION} sets workspaces to other than cli"


def _shared_name_findings(file_name: str, job: Job) -> Iterator[str]:
    is_release_job = job.id in RELEASE_BUILDING_JOB_KEYS
    if is_release_job and file_name != RELEASE_WORKFLOW:
        yield f"the job id belongs to {RELEASE_WORKFLOW}"
    for step in job.steps:
        if uses_action(step, RUST_CACHE_ACTION) and not is_release_job:
            yield from _borrowed_cargo_name_findings(step)
        if any(
            uses_action(step, action)
            for action in ACTIONS_THAT_SAVE_A_NAMED_CACHE
        ):
            yield from _saved_cargo_name_findings(step)


def _saved_cargo_name_findings(step: Step) -> Iterator[str]:
    key = str(step.inputs.get("key", ""))
    if key.startswith((RUST_CACHE_NAME, EXPRESSION)):
        yield f"{step.action} sets a key that can name a cargo cache: {key}"


def _borrowed_cargo_name_findings(step: Step) -> Iterator[str]:
    inputs = step.inputs
    if "add-job-id-key" in inputs:
        yield f"{RUST_CACHE_ACTION} sets add-job-id-key"
    if "prefix-key" in inputs and not str(inputs["prefix-key"]).startswith(
        EXPERIMENT_CACHE_PREFIX
    ):
        yield (
            f"{RUST_CACHE_ACTION} sets prefix-key to {inputs['prefix-key']!r}"
        )
    if inputs.get("shared-key", CACHE_PINS_OUTPUT) != CACHE_PINS_OUTPUT:
        yield (
            f"{RUST_CACHE_ACTION} sets shared-key to {inputs['shared-key']!r}"
        )
