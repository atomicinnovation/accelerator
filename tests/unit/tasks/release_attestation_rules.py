import re
from collections.abc import Collection, Iterator, Mapping, Sequence
from itertools import pairwise
from typing import Any

from tasks.attestation import SUBJECT_CHECKSUMS_OUTPUT
from tasks.ci_experiment.workflow import Job, Step, Workflow
from tasks.shared.ci_timing.workflow import PRERELEASE_JOB_KEY, RELEASE_JOB_KEY
from tasks.shared.release_fidelity import RELEASE_BUILDING_JOB_KEYS
from tasks.shared.targets import ALIASES
from tests.unit.tasks.workflow_model import uses_action

RELEASE_WORKFLOW = "main.yml"
ATTEST_ACTION = "actions/attest-build-provenance"
ATTEST_ACTIONS = re.compile(r"actions/attest(-|$)", re.IGNORECASE)
DOWNLOAD_ACTION = "actions/download-artifact"
UPLOAD_ACTION = "actions/upload-artifact"
TOKEN_ACTION = "actions/create-github-app-token"
CHECK_COMMAND = "mise run attestation:check-published-files"

ATTEST_KEYS = frozenset({"name", "uses", "with", "timeout-minutes"})
CHECK_KEYS = frozenset({"name", "id", "run", "timeout-minutes"})
CHECKSUMS_INPUT = "subject-checksums"
DOWNLOAD_KEYS = frozenset({"name", "uses", "with"})
DOWNLOAD_INPUTS = frozenset({"name", "path"})
DOWNLOAD_PATH = "dist/release"
ASSEMBLE_JOB_KEY = "assemble-runtime"
RUNTIME_PREFIX = "accelerator-runtime-"
RUNTIMES = tuple(f"{RUNTIME_PREFIX}{platform}" for platform in ALIASES)
KEYS_THAT_IGNORE_A_REFUSAL = ("if", "continue-on-error")

SIGN_COMMANDS = {
    PRERELEASE_JOB_KEY: ["mise run prerelease:sign"],
    RELEASE_JOB_KEY: ["mise run release:sign", "mise run prerelease:sign"],
}
FINALISE_COMMANDS = {
    PRERELEASE_JOB_KEY: ["mise run prerelease:finalise"],
    RELEASE_JOB_KEY: [
        "mise run release:finalise",
        "mise run prerelease:finalise",
    ],
}
_SIGN = re.compile(r"\bmise run (?:pre)?release:sign\b")
_FINALISE = re.compile("finalise")


def release_attestation_findings(workflow: Workflow) -> list[str]:
    findings = {
        RELEASE_WORKFLOW: _refused_key_findings(
            workflow.document, ("defaults",)
        ),
        **{
            job_id: _release_job_findings(workflow.jobs[job_id])
            for job_id in RELEASE_BUILDING_JOB_KEYS
        },
        ASSEMBLE_JOB_KEY: _upload_findings(workflow.jobs[ASSEMBLE_JOB_KEY]),
    }
    return [
        f"{owner}: {finding}"
        for owner, found in findings.items()
        for finding in found
    ]


def attesting_elsewhere_findings(
    workflows: Mapping[str, Workflow],
) -> list[str]:
    return [
        f"{file_name} {job.id}: {finding}"
        for file_name, workflow in workflows.items()
        for job in workflow.jobs.values()
        if file_name != RELEASE_WORKFLOW
        or job.id not in RELEASE_BUILDING_JOB_KEYS
        for finding in _attesting_findings(job)
    ]


def _attesting_findings(job: Job) -> Iterator[str]:
    if job.effective_permissions.writes("attestations"):
        yield "may write attestations"
    for step in job.steps:
        if ATTEST_ACTIONS.match(step.action or ""):
            yield f"{step.name}: attests outside the release jobs"


def _refused_key_findings(
    definition: Mapping[str, Any], refused: Collection[str]
) -> Iterator[str]:
    for key in refused:
        if key in definition:
            yield f"has the key {key}"


def _release_job_findings(job: Job) -> Iterator[str]:
    yield from _refused_key_findings(
        job.definition, ("defaults", "continue-on-error")
    )
    yield from _download_findings(job)
    yield from _command_findings(job, "sign", _SIGN, SIGN_COMMANDS[job.id])
    yield from _command_findings(
        job, "finalise", _FINALISE, FINALISE_COMMANDS[job.id]
    )
    for cut in _cuts_of(job):
        yield from _cut_findings(cut)
    for before, step in pairwise(job.steps):
        if uses_action(step, ATTEST_ACTION):
            yield from _attest_findings(step, before)


def _download_findings(job: Job) -> Iterator[str]:
    downloads = [s for s in job.steps if uses_action(s, DOWNLOAD_ACTION)]
    for download in downloads:
        yield from _unlisted_key_findings(download, DOWNLOAD_KEYS)
        yield from _unlisted_input_findings(download, DOWNLOAD_INPUTS)
        path = download.inputs.get("path")
        if path != DOWNLOAD_PATH:
            yield f"{download.name}: its path is {path}, not {DOWNLOAD_PATH}"
    yield from _runtime_findings(downloads, "downloads")


def _upload_findings(job: Job) -> Iterator[str]:
    runtime_uploads = [
        step
        for step in job.steps
        if uses_action(step, UPLOAD_ACTION)
        and str(step.inputs.get("name")).startswith(RUNTIME_PREFIX)
    ]
    yield from _runtime_findings(runtime_uploads, "uploads")


def _runtime_findings(steps: Sequence[Step], verb: str) -> Iterator[str]:
    missing = set(RUNTIMES)
    for step in steps:
        artifact = step.inputs.get("name")
        if artifact is None:
            yield f"{step.name}: names no artifact"
        elif artifact not in RUNTIMES:
            yield f"{step.name}: {artifact} is no release platform's runtime"
        elif artifact not in missing:
            yield f"{step.name}: an earlier step {verb} {artifact}"
        else:
            missing.remove(artifact)
    for artifact in sorted(missing):
        yield f"no step {verb} {artifact}"


def _command_findings(
    job: Job, role: str, pattern: re.Pattern[str], commands: Sequence[str]
) -> Iterator[str]:
    steps = [step for step in job.steps if pattern.search(step.run_text)]
    if [step.run_text for step in steps] != commands:
        found = ", ".join(f"{step.name} ({step.run_text})" for step in steps)
        yield (
            f"the {role} steps are {found or 'none'}, not {', '.join(commands)}"
        )


def _cuts_of(job: Job) -> Iterator[Sequence[Step]]:
    starts = [
        index
        for index, step in enumerate(job.steps)
        if _SIGN.search(step.run_text)
    ]
    for start, end in pairwise([*starts, len(job.steps)]):
        yield job.steps[start:end]


def _cut_findings(cut: Sequence[Step]) -> Iterator[str]:
    sign = cut[0]
    finalise = next((s for s in cut if _FINALISE.search(s.run_text)), None)
    if finalise is None:
        yield f"{sign.name}: no finalise step follows it"
        return
    unpublished = cut[: cut.index(finalise)]
    attests = [s for s in unpublished if uses_action(s, ATTEST_ACTION)]
    if len(attests) != 1:
        yield (
            f"{sign.name}: {len(attests)} attest steps between it and "
            f"{finalise.name}, not one"
        )
        return
    (attest,) = attests
    attested = unpublished[unpublished.index(attest) + 1 :]
    if [step.action for step in attested] != [TOKEN_ACTION]:
        names = ", ".join(step.name for step in attested)
        yield (
            f"{attest.name}: {names or 'nothing'} before {finalise.name}, "
            "not one token step"
        )
        return
    for step in (sign, *attested, finalise):
        for finding in _refused_key_findings(
            step.definition, KEYS_THAT_IGNORE_A_REFUSAL
        ):
            yield f"{step.name}: {finding}"


def _attest_findings(attest: Step, before: Step) -> Iterator[str]:
    yield from _unlisted_key_findings(attest, ATTEST_KEYS)
    yield from _unlisted_input_findings(attest, {CHECKSUMS_INPUT})
    if before.run_text != CHECK_COMMAND:
        yield (
            f"{attest.name}: the step before it, {before.name}, is not the "
            "check of the published files"
        )
        return
    yield from _unlisted_key_findings(before, CHECK_KEYS)
    if attest.inputs.get(CHECKSUMS_INPUT) != _checksums_from(before):
        yield f"{attest.name}: takes no checksums from the step before it"


def _checksums_from(check: Step) -> str:
    check_id = check.definition.get("id")
    return f"${{{{ steps.{check_id}.outputs.{SUBJECT_CHECKSUMS_OUTPUT} }}}}"


def _unlisted_key_findings(
    step: Step, listed: Collection[str]
) -> Iterator[str]:
    for key in step.definition:
        if key not in listed:
            yield f"{step.name}: has the key {key}"


def _unlisted_input_findings(
    step: Step, listed: Collection[str]
) -> Iterator[str]:
    for name in step.inputs:
        if name not in listed:
            yield f"{step.name}: sets the input {name}"
