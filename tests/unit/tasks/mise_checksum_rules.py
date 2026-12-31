import json
from collections.abc import Iterator, Mapping
from typing import Any

from tasks.ci_experiment.mac_vm_label import MAC_VM_LABEL_PREFIX
from tasks.ci_experiment.workflow import MISE_ACTION, Job, Step, Workflow
from tasks.shared.baseline_inventory.workflow_jobs import workflow_jobs
from tests.unit.tasks.mise_platforms import MisePlatform
from tests.unit.tasks.mise_release_checksums import mise_program_sha256
from tests.unit.tasks.workflow_model import uses_action

PINNED_MISE_SHA256 = "PINNED_MISE_SHA256"
NO_CHECKSUM_PINNED = "no-checksum-is-pinned-for-this-runner"
PINNED_SHA256_OF_THIS_RUNNER = (
    f"${{{{ fromJSON(env.{PINNED_MISE_SHA256})"
    "[format('{0}-{1}', runner.os, runner.arch)] "
    f"|| '{NO_CHECKSUM_PINNED}' }}}}"
)
RUNNER_OS_AND_ARCH: Mapping[MisePlatform, str] = {
    MisePlatform.LINUX_X64: "Linux-X64",
    MisePlatform.LINUX_ARM64: "Linux-ARM64",
    MisePlatform.MACOS_X64: "macOS-X64",
    MisePlatform.MACOS_ARM64: "macOS-ARM64",
}
PLATFORM_OF_RUNNER_LABEL: Mapping[str, MisePlatform] = {
    "ubuntu-latest": MisePlatform.LINUX_X64,
    "ubuntu-24.04": MisePlatform.LINUX_X64,
    "ubuntu-24.04-arm": MisePlatform.LINUX_ARM64,
    "macos-latest": MisePlatform.MACOS_ARM64,
    "macos-15-intel": MisePlatform.MACOS_X64,
    MAC_VM_LABEL_PREFIX: MisePlatform.MACOS_ARM64,
}


def mise_checksum_findings(workflows: Mapping[str, Workflow]) -> list[str]:
    return [
        f"{file_name} {finding}"
        for file_name, workflow in workflows.items()
        for finding in _workflow_findings(workflow)
    ]


def _workflow_findings(workflow: Workflow) -> Iterator[str]:
    labels = _runner_labels_by_job(workflow)
    for job, step in workflow.all_steps():
        if not uses_action(step, MISE_ACTION):
            continue
        for label in labels[job.id]:
            platform = PLATFORM_OF_RUNNER_LABEL.get(label)
            if platform is None:
                yield (
                    f"{job.id}: sha256 cannot be checked, because the "
                    f"platform of runner {label!r} is unknown"
                )
            elif finding := _checksum_finding(workflow, job, step, platform):
                yield f"{job.id} {platform}: {finding}"


def _runner_labels_by_job(workflow: Workflow) -> dict[str, list[str]]:
    return {
        job.key: sorted(
            {
                label
                for instance in job.instance_names
                for label in (
                    [MAC_VM_LABEL_PREFIX]
                    if job.runs_in_a_mac_vm(instance)
                    else job.labels_of(instance)
                )
            }
        )
        for job in workflow_jobs(workflow.dump())
    }


def _checksum_finding(
    workflow: Workflow, job: Job, step: Step, platform: MisePlatform
) -> str | None:
    version = step.inputs.get("version")
    expected = mise_program_sha256(version, platform)
    if expected is None:
        return (
            f"no checksum of mise {version} is recorded; take the line for "
            "the program from its SHASUMS256.txt"
        )
    if "sha256" not in step.inputs:
        return "sha256 is missing"
    handed = _as_the_runner_evaluates(
        str(step.inputs["sha256"]),
        {
            **_environment(workflow.document),
            **_environment(job.definition),
            **_environment(step.definition),
        },
        platform,
    )
    if handed != expected:
        return f"sha256 is {handed!r}, not {expected!r}"
    return None


def _environment(definition: Mapping[str, Any]) -> Mapping[str, Any]:
    return definition.get("env") or {}


def _as_the_runner_evaluates(
    sha256: str, environment: Mapping[str, Any], platform: MisePlatform
) -> str:
    if sha256 != PINNED_SHA256_OF_THIS_RUNNER:
        return sha256
    pinned = _pinned_checksums(environment.get(PINNED_MISE_SHA256))
    return pinned.get(RUNNER_OS_AND_ARCH[platform]) or NO_CHECKSUM_PINNED


def _pinned_checksums(declared: object) -> Mapping[str, str]:
    try:
        pinned = json.loads(str(declared))
    except json.JSONDecodeError:
        return {}
    return pinned if isinstance(pinned, Mapping) else {}
