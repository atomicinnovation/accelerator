from collections.abc import Collection, Iterator
from itertools import pairwise

from tasks.attestation import SUBJECT_CHECKSUMS_OUTPUT
from tasks.ci_experiment.workflow import Job, Step, Workflow
from tasks.shared.release_fidelity import RELEASE_BUILDING_JOB_KEYS
from tests.unit.tasks.workflow_model import uses_action

ATTEST_ACTION = "actions/attest-build-provenance"
DOWNLOAD_ACTION = "actions/download-artifact"
CHECK_COMMAND = "mise run attestation:check-published-files"

ATTEST_KEYS = frozenset({"name", "uses", "with", "timeout-minutes"})
CHECK_KEYS = frozenset({"name", "id", "run", "timeout-minutes"})
CHECKSUMS_INPUT = "subject-checksums"
DOWNLOAD_INPUTS = frozenset({"name", "path"})


def release_attestation_findings(workflow: Workflow) -> list[str]:
    return [
        f"{job_id}: {finding}"
        for job_id in RELEASE_BUILDING_JOB_KEYS
        for finding in _release_job_findings(workflow.jobs[job_id])
    ]


def _release_job_findings(job: Job) -> Iterator[str]:
    for before, step in pairwise(job.steps):
        if uses_action(step, ATTEST_ACTION):
            yield from _attest_findings(step, before)
        if uses_action(step, DOWNLOAD_ACTION):
            yield from _unlisted_input_findings(step, DOWNLOAD_INPUTS)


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
