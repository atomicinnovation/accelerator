import json
from typing import Any

import pytest

from tasks.ci_experiment.workflow import MISE_ACTION
from tests.unit.tasks.mise_checksum_rules import (
    PINNED_MISE_SHA256,
    PINNED_SHA256_OF_THIS_RUNNER,
    RUNNER_OS_AND_ARCH,
    mise_checksum_findings,
)
from tests.unit.tasks.mise_platforms import MisePlatform
from tests.unit.tasks.workflow_copies import (
    Workflows,
    job_in,
    repository_workflows,
    step_using,
)

MAIN = "main.yml"
PIN_GUARD = "runtime-pin-guard.yml"


@pytest.fixture
def workflows() -> Workflows:
    return repository_workflows()


def _mise_step(
    workflows: Workflows, file_name: str, job_id: str
) -> dict[str, Any]:
    return step_using(job_in(workflows, file_name, job_id), MISE_ACTION)


def _pinned(workflows: Workflows, file_name: str) -> dict[str, str]:
    return json.loads(workflows[file_name].document["env"][PINNED_MISE_SHA256])


def _pin(workflows: Workflows, file_name: str, pinned: dict[str, str]) -> None:
    workflows[file_name].document["env"][PINNED_MISE_SHA256] = json.dumps(
        pinned
    )


def _assert_only_finding(workflows: Workflows, start: str) -> None:
    [finding] = mise_checksum_findings(workflows)
    assert finding.startswith(start)


@pytest.mark.parametrize(
    ("file_name", "job_id", "platform"),
    [
        (MAIN, "release", MisePlatform.MACOS_ARM64),
        (MAIN, "test-unit-mac-vm", MisePlatform.MACOS_ARM64),
        (MAIN, "check-cli", MisePlatform.LINUX_X64),
        (PIN_GUARD, "guard-pins", MisePlatform.LINUX_X64),
    ],
)
def test_a_missing_checksum_is_found(workflows, file_name, job_id, platform):
    del _mise_step(workflows, file_name, job_id)["with"]["sha256"]

    _assert_only_finding(
        workflows, f"{file_name} {job_id} {platform}: sha256 is missing"
    )


@pytest.mark.parametrize("nothing", ["", " "], ids=["empty", "blank"])
def test_a_platform_that_comes_out_empty_is_found(workflows, nothing):
    pinned = _pinned(workflows, MAIN)
    pinned[RUNNER_OS_AND_ARCH[MisePlatform.LINUX_ARM64]] = nothing
    _pin(workflows, MAIN, pinned)

    _assert_only_finding(
        workflows, "main.yml smoke-runtime linux-arm64: sha256 is "
    )


def test_a_platform_left_out_of_the_pinned_checksums_is_found(workflows):
    pinned = _pinned(workflows, MAIN)
    del pinned[RUNNER_OS_AND_ARCH[MisePlatform.MACOS_X64]]
    _pin(workflows, MAIN, pinned)

    _assert_only_finding(
        workflows, "main.yml smoke-runtime macos-x64: sha256 is "
    )


@pytest.mark.parametrize("set_by", ["job", "step"])
@pytest.mark.parametrize(
    "declared",
    ["{}", "", None, "[]", '{"macOS-ARM64":'],
    ids=["empty-map", "empty-text", "nothing", "list", "broken-json"],
)
def test_pinned_checksums_that_are_emptied_or_unreadable_are_found(
    workflows, set_by, declared
):
    setter = {
        "job": job_in(workflows, MAIN, "release"),
        "step": _mise_step(workflows, MAIN, "release"),
    }[set_by]
    setter["env"] = {**setter.get("env", {}), PINNED_MISE_SHA256: declared}

    _assert_only_finding(workflows, "main.yml release macos-arm64: sha256 is ")


@pytest.mark.parametrize(
    "expression",
    [
        f"${{{{ fromJSON(env.{PINNED_MISE_SHA256})[runner.os] }}}}",
        PINNED_SHA256_OF_THIS_RUNNER.partition(" ||")[0] + " }}",
        "",
    ],
    ids=["by-os-alone", "without-the-last-part", "empty"],
)
def test_any_other_expression_is_found(workflows, expression):
    _mise_step(workflows, MAIN, "release")["with"]["sha256"] = expression

    _assert_only_finding(workflows, "main.yml release macos-arm64: sha256 is ")


def test_an_action_name_in_another_case_is_checked_too(workflows):
    step = _mise_step(workflows, MAIN, "release")
    step["uses"] = step["uses"].replace("jdx/", "JDX/")
    del step["with"]["sha256"]

    _assert_only_finding(
        workflows, "main.yml release macos-arm64: sha256 is missing"
    )


def test_a_checksum_that_differs_from_the_release_is_found(workflows):
    pinned = _pinned(workflows, PIN_GUARD)
    pinned[RUNNER_OS_AND_ARCH[MisePlatform.LINUX_X64]] = "0" * 64
    _pin(workflows, PIN_GUARD, pinned)

    _assert_only_finding(
        workflows,
        f"runtime-pin-guard.yml guard-pins linux-x64: sha256 is '{'0' * 64}'",
    )


def test_a_mise_version_without_recorded_checksums_is_found(workflows):
    _mise_step(workflows, PIN_GUARD, "guard-pins")["with"]["version"] = "0.0.0"

    _assert_only_finding(
        workflows,
        "runtime-pin-guard.yml guard-pins linux-x64: "
        "no checksum of mise 0.0.0 is recorded",
    )


def test_a_runner_of_an_unknown_platform_is_found(workflows):
    job_in(workflows, MAIN, "check-cli")["runs-on"] = "windows-latest"

    _assert_only_finding(
        workflows,
        "main.yml check-cli: sha256 cannot be checked, because the "
        "platform of runner 'windows-latest' is unknown",
    )
