from collections.abc import Collection, Iterator

from tasks.ci_experiment.workflow import Job, Step, Workflow
from tasks.shared.release_fidelity import RELEASE_BUILDING_JOB_KEYS
from tests.unit.tasks.workflow_model import uses_action

ATTEST_ACTION = "actions/attest-build-provenance"
DOWNLOAD_ACTION = "actions/download-artifact"

ATTEST_INPUTS = frozenset({"subject-checksums"})
DOWNLOAD_INPUTS = frozenset({"name", "path"})


def release_attestation_findings(workflow: Workflow) -> list[str]:
    return [
        f"{job_id}: {finding}"
        for job_id in RELEASE_BUILDING_JOB_KEYS
        for finding in _release_job_findings(workflow.jobs[job_id])
    ]


def _release_job_findings(job: Job) -> Iterator[str]:
    for step in job.steps:
        if uses_action(step, ATTEST_ACTION):
            yield from _unlisted_input_findings(step, ATTEST_INPUTS)
        if uses_action(step, DOWNLOAD_ACTION):
            yield from _unlisted_input_findings(step, DOWNLOAD_INPUTS)


def _unlisted_input_findings(
    step: Step, listed: Collection[str]
) -> Iterator[str]:
    for name in step.inputs:
        if name not in listed:
            yield f"{step.name}: sets the input {name}"
