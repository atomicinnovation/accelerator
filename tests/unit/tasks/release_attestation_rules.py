import re
from collections.abc import Collection, Iterator, Sequence
from itertools import pairwise

from tasks.attestation import SUBJECT_CHECKSUMS_OUTPUT
from tasks.ci_experiment.workflow import Job, Step, Workflow
from tasks.shared.ci_timing.workflow import PRERELEASE_JOB_KEY, RELEASE_JOB_KEY
from tests.unit.tasks.workflow_model import uses_action

ATTEST_ACTION = "actions/attest-build-provenance"
DOWNLOAD_ACTION = "actions/download-artifact"
TOKEN_ACTION = "actions/create-github-app-token"
CHECK_COMMAND = "mise run attestation:check-published-files"

ATTEST_KEYS = frozenset({"name", "uses", "with", "timeout-minutes"})
CHECK_KEYS = frozenset({"name", "id", "run", "timeout-minutes"})
CHECKSUMS_INPUT = "subject-checksums"
DOWNLOAD_INPUTS = frozenset({"name", "path"})
KEYS_THAT_IGNORE_A_REFUSAL = ("if", "continue-on-error")

SIGN_COMMANDS = {
    PRERELEASE_JOB_KEY: ["mise run prerelease:sign"],
    RELEASE_JOB_KEY: ["mise run release:sign", "mise run prerelease:sign"],
}
_SIGN = re.compile(r"\bmise run (?:pre)?release:sign\b")
_FINALISE = re.compile(r"\bmise run (?:pre)?release:finalise\b")


def release_attestation_findings(workflow: Workflow) -> list[str]:
    return [
        f"{job_id}: {finding}"
        for job_id, sign_commands in SIGN_COMMANDS.items()
        for finding in _release_job_findings(
            workflow.jobs[job_id], sign_commands
        )
    ]


def _release_job_findings(
    job: Job, sign_commands: Sequence[str]
) -> Iterator[str]:
    yield from _sign_findings(job, sign_commands)
    for cut in _cuts_of(job):
        yield from _cut_findings(cut)
    for before, step in pairwise(job.steps):
        if uses_action(step, ATTEST_ACTION):
            yield from _attest_findings(step, before)
        if uses_action(step, DOWNLOAD_ACTION):
            yield from _unlisted_input_findings(step, DOWNLOAD_INPUTS)


def _sign_findings(job: Job, commands: Sequence[str]) -> Iterator[str]:
    signs = [step for step in job.steps if _SIGN.search(step.run_text)]
    if [sign.run_text for sign in signs] != commands:
        found = ", ".join(f"{sign.name} ({sign.run_text})" for sign in signs)
        yield f"the sign steps are {found or 'none'}, not {', '.join(commands)}"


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
        for key in KEYS_THAT_IGNORE_A_REFUSAL:
            if key in step.definition:
                yield f"{step.name}: has the key {key}"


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
