from dataclasses import dataclass
from typing import Any

import pytest

from tasks.ci_experiment.workflow import Workflow
from tests.unit.tasks.release_attestation_rules import (
    attesting_elsewhere_findings,
    release_attestation_findings,
)
from tests.unit.tasks.workflow_copies import (
    Workflows,
    job_in,
    repository_workflows,
)

CHECK_COMMAND = "mise run attestation:check-published-files"


@dataclass(frozen=True)
class Cut:
    job_id: str
    sign: str
    check: str
    attest: str
    token: str
    finalise: str


PRERELEASE = Cut(
    job_id="prerelease",
    sign="Sign prerelease",
    check="Check the published files",
    attest="Attest binary provenance",
    token="Refresh releaser token for the push",
    finalise="Finalise prerelease",
)
STABLE = Cut(
    job_id="release",
    sign="Sign stable release",
    check="Check the stable published files",
    attest="Attest stable binary provenance",
    token="Refresh releaser token for the stable push",
    finalise="Finalise stable release",
)
POST_STABLE = Cut(
    job_id="release",
    sign="Sign post-stable prerelease",
    check="Check the post-stable published files",
    attest="Attest post-stable binary provenance",
    token="Refresh releaser token for the post-stable push",
    finalise="Finalise post-stable prerelease",
)

A_DOWNLOAD = "Download linux-arm64 runtime"
ITS_ARTIFACT = "accelerator-runtime-linux-arm64"

each_release_job = pytest.mark.parametrize("job_id", ["prerelease", "release"])
each_cut = pytest.mark.parametrize(
    "cut",
    [PRERELEASE, STABLE, POST_STABLE],
    ids=["prerelease", "stable", "post-stable"],
)


another_job = pytest.mark.parametrize(
    ("file_name", "job_id"),
    [("main.yml", "build-docs"), ("runtime-pin-guard.yml", "guard-pins")],
    ids=["same-workflow", "another-workflow"],
)


@pytest.fixture
def workflows() -> Workflows:
    return repository_workflows()


@pytest.fixture
def main(workflows: Workflows) -> Workflow:
    return workflows["main.yml"]


def _steps(main: Workflow, job_id: str) -> list[dict[str, Any]]:
    return main.document["jobs"][job_id]["steps"]


def _step(main: Workflow, job_id: str, name: str) -> dict[str, Any]:
    return next(
        step for step in _steps(main, job_id) if step.get("name") == name
    )


def _remove(main: Workflow, job_id: str, name: str) -> dict[str, Any]:
    step = _step(main, job_id, name)
    _steps(main, job_id).remove(step)
    return step


def _insert_after(
    main: Workflow, job_id: str, name: str, step: dict[str, Any]
) -> None:
    steps = _steps(main, job_id)
    steps.insert(steps.index(_step(main, job_id, name)) + 1, step)


@each_cut
def test_an_attest_step_that_selects_files_with_a_wildcard_is_found(main, cut):
    _step(main, cut.job_id, cut.attest)["with"] = {
        "subject-path": "dist/release/accelerator-*"
    }

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: sets the input subject-path",
        f"{cut.job_id}: {cut.attest}: takes no checksums from the step "
        "before it",
    ]


@each_cut
def test_a_second_source_of_subjects_is_found(main, cut):
    _step(main, cut.job_id, cut.attest)["with"]["subject-path"] = "dist/*"

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: sets the input subject-path"
    ]


@each_cut
@pytest.mark.parametrize(
    "source",
    [
        "dist/release/checksums.txt",
        "${{ steps.app-token.outputs.token }}",
    ],
    ids=["file", "another-step"],
)
def test_an_attest_step_with_another_source_is_found(main, cut, source):
    _step(main, cut.job_id, cut.attest)["with"]["subject-checksums"] = source

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: takes no checksums from the step "
        "before it"
    ]


@pytest.mark.parametrize(
    ("cut", "other"),
    [(STABLE, POST_STABLE), (POST_STABLE, STABLE)],
    ids=["stable", "post-stable"],
)
def test_an_attest_step_that_takes_the_other_cuts_output_is_found(
    main, cut, other
):
    _step(main, cut.job_id, cut.attest)["with"] = _step(
        main, other.job_id, other.attest
    )["with"]

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: takes no checksums from the step "
        "before it"
    ]


@each_cut
@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("if", "always()"),
        ("continue-on-error", True),
        ("env", {"RUNNER_TEMP": "dist"}),
    ],
    ids=["if", "continue-on-error", "env"],
)
def test_a_key_that_an_attest_step_may_not_have_is_found(main, cut, key, value):
    _step(main, cut.job_id, cut.attest)[key] = value

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: has the key {key}"
    ]


@each_cut
def test_a_missing_check_is_found(main, cut):
    _remove(main, cut.job_id, cut.check)

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: the step before it, {cut.sign}, is not "
        "the check of the published files"
    ]


@each_cut
def test_a_check_before_the_sign_step_is_found(main, cut):
    check = _remove(main, cut.job_id, cut.check)
    steps = _steps(main, cut.job_id)
    steps.insert(steps.index(_step(main, cut.job_id, cut.sign)), check)

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: the step before it, {cut.sign}, is not "
        "the check of the published files"
    ]


@each_cut
def test_a_check_after_the_attest_step_is_found(main, cut):
    check = _remove(main, cut.job_id, cut.check)
    _insert_after(main, cut.job_id, cut.attest, check)

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: {cut.check}, {cut.token} before "
        f"{cut.finalise}, not one token step",
        f"{cut.job_id}: {cut.attest}: the step before it, {cut.sign}, is not "
        "the check of the published files",
    ]


@each_cut
def test_a_step_between_check_and_attest_is_found(main, cut):
    _insert_after(
        main, cut.job_id, cut.check, {"name": "Add a file", "run": "touch a"}
    )

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: the step before it, Add a file, is not "
        "the check of the published files"
    ]


@each_cut
@pytest.mark.parametrize(
    "command",
    [
        "true",
        f"{CHECK_COMMAND} || true",
        f"{CHECK_COMMAND}\ntouch dist/release/a",
    ],
    ids=["another", "ignored-failure", "a-second-command"],
)
def test_a_check_that_runs_another_command_is_found(main, cut, command):
    _step(main, cut.job_id, cut.check)["run"] = command

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: the step before it, {cut.check}, is "
        "not the check of the published files"
    ]


@each_cut
@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("if", "always()"),
        ("continue-on-error", True),
        ("env", {"RUNNER_TEMP": "dist"}),
        ("shell", "bash {0} || true"),
    ],
    ids=["if", "continue-on-error", "env", "shell"],
)
def test_a_key_that_a_check_may_not_have_is_found(main, cut, key, value):
    _step(main, cut.job_id, cut.check)[key] = value

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.check}: has the key {key}"
    ]


@each_cut
def test_a_check_without_an_id_is_found(main, cut):
    del _step(main, cut.job_id, cut.check)["id"]

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: takes no checksums from the step "
        "before it"
    ]


@each_cut
def test_ordinary_changes_to_check_and_attest_give_no_finding(main, cut):
    check = _step(main, cut.job_id, cut.check)
    attest = _step(main, cut.job_id, cut.attest)
    check |= {"name": "Compare", "id": "compared", "timeout-minutes": 5}
    attest |= {
        "name": "Attest",
        "uses": f"actions/attest-build-provenance@{'0' * 40}",
        "timeout-minutes": 5,
        "with": {
            "subject-checksums": (
                "${{ steps.compared.outputs.subject-checksums }}"
            )
        },
    }

    assert release_attestation_findings(main) == []


@each_cut
def test_a_cut_without_an_attest_step_is_found(main, cut):
    _remove(main, cut.job_id, cut.attest)

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.sign}: 0 attest steps between it and "
        f"{cut.finalise}, not one"
    ]


@each_cut
def test_an_attest_step_after_finalise_is_found(main, cut):
    attest = _remove(main, cut.job_id, cut.attest)
    _insert_after(main, cut.job_id, cut.finalise, attest)

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.sign}: 0 attest steps between it and "
        f"{cut.finalise}, not one",
        f"{cut.job_id}: {cut.attest}: the step before it, {cut.finalise}, is "
        "not the check of the published files",
    ]


@each_cut
def test_a_second_attest_step_in_a_cut_is_found(main, cut):
    _insert_after(
        main, cut.job_id, cut.sign, dict(_step(main, cut.job_id, cut.check))
    )
    _insert_after(
        main, cut.job_id, cut.check, dict(_step(main, cut.job_id, cut.attest))
    )

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.sign}: 2 attest steps between it and "
        f"{cut.finalise}, not one"
    ]


@each_cut
def test_a_cut_without_a_finalise_step_is_found(main, cut):
    _remove(main, cut.job_id, cut.finalise)

    findings = release_attestation_findings(main)

    assert len(findings) == 2
    assert findings[0].startswith(f"{cut.job_id}: the finalise steps are ")
    assert findings[1] == (
        f"{cut.job_id}: {cut.sign}: no finalise step follows it"
    )


@each_cut
def test_a_finalise_step_that_runs_another_command_first_is_found(main, cut):
    finalise = _step(main, cut.job_id, cut.finalise)
    finalise["run"] = f"touch dist/release/manifest.json\n{finalise['run']}"

    findings = release_attestation_findings(main)

    assert len(findings) == 1
    assert findings[0].startswith(f"{cut.job_id}: the finalise steps are ")
    assert f"{cut.finalise} (touch dist/release/manifest.json" in findings[0]


def test_swapped_finalise_commands_are_found(main):
    stable = _step(main, "release", STABLE.finalise)
    post_stable = _step(main, "release", POST_STABLE.finalise)
    stable["run"], post_stable["run"] = post_stable["run"], stable["run"]

    assert release_attestation_findings(main) == [
        "release: the finalise steps are Finalise stable release (mise run "
        "prerelease:finalise), Finalise post-stable prerelease (mise run "
        "release:finalise), not mise run release:finalise, mise run "
        "prerelease:finalise"
    ]


@each_cut
@pytest.mark.parametrize(
    "command",
    [
        "mise run prerelease:finalise",
        "mise r prerelease:finalise",
        "invoke prerelease.finalise",
    ],
    ids=["mise-run", "mise-r", "invoke"],
)
def test_a_second_finalise_step_under_another_name_is_found(main, cut, command):
    _steps(main, cut.job_id).append(
        {"name": "Try again", "if": "failure()", "run": command}
    )

    findings = release_attestation_findings(main)

    assert len(findings) == 1
    assert findings[0].startswith(f"{cut.job_id}: the finalise steps are ")
    assert f"Try again ({command})" in findings[0]


@each_cut
def test_a_step_between_attest_and_the_token_is_found(main, cut):
    _insert_after(
        main, cut.job_id, cut.attest, {"name": "Add a file", "run": "touch a"}
    )

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: Add a file, {cut.token} before "
        f"{cut.finalise}, not one token step"
    ]


@each_cut
def test_a_step_between_the_token_and_finalise_is_found(main, cut):
    _insert_after(
        main, cut.job_id, cut.token, {"name": "Add a file", "run": "touch a"}
    )

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {cut.attest}: {cut.token}, Add a file before "
        f"{cut.finalise}, not one token step"
    ]


@each_cut
@pytest.mark.parametrize("role", ["sign", "token", "finalise"])
@pytest.mark.parametrize(
    ("key", "value"),
    [("if", "always()"), ("continue-on-error", True)],
    ids=["if", "continue-on-error"],
)
def test_a_step_of_a_cut_that_ignores_a_refusal_is_found(
    main, cut, role, key, value
):
    name = getattr(cut, role)
    _step(main, cut.job_id, name)[key] = value

    assert release_attestation_findings(main) == [
        f"{cut.job_id}: {name}: has the key {key}"
    ]


@each_cut
def test_a_removed_sign_step_is_found(main, cut):
    signs = {
        "prerelease": ["Sign prerelease"],
        "release": ["Sign stable release", "Sign post-stable prerelease"],
    }[cut.job_id]
    _remove(main, cut.job_id, cut.sign)
    signs.remove(cut.sign)

    findings = release_attestation_findings(main)

    assert len(findings) == 1
    assert findings[0].startswith(f"{cut.job_id}: the sign steps ")
    assert all(name in findings[0] for name in signs)


def test_swapped_sign_commands_are_found(main):
    stable = _step(main, "release", STABLE.sign)
    post_stable = _step(main, "release", POST_STABLE.sign)
    stable["run"], post_stable["run"] = post_stable["run"], stable["run"]

    assert release_attestation_findings(main) == [
        "release: the sign steps are Sign stable release (mise run "
        "prerelease:sign), Sign post-stable prerelease (mise run "
        "release:sign), not mise run release:sign, mise run prerelease:sign"
    ]


@each_cut
def test_a_sign_step_that_runs_more_than_its_command_is_found(main, cut):
    _step(main, cut.job_id, cut.sign)["run"] += " || true"

    findings = release_attestation_findings(main)

    assert len(findings) == 1
    assert f"{cut.job_id}: the sign steps are " in findings[0]
    assert f"{cut.sign} (mise run " in findings[0]


def test_defaults_on_the_workflow_are_found(main):
    main.document["defaults"] = {"run": {"shell": "bash {0} || true"}}

    assert release_attestation_findings(main) == [
        "main.yml: has the key defaults"
    ]


@each_release_job
def test_defaults_on_a_release_job_are_found(main, job_id):
    main.document["jobs"][job_id]["defaults"] = {
        "run": {"shell": "bash {0} || true"}
    }

    assert release_attestation_findings(main) == [
        f"{job_id}: has the key defaults"
    ]


@each_release_job
def test_a_release_job_that_may_fail_unnoticed_is_found(main, job_id):
    main.document["jobs"][job_id]["continue-on-error"] = True

    assert release_attestation_findings(main) == [
        f"{job_id}: has the key continue-on-error"
    ]


@each_release_job
def test_a_download_by_pattern_is_found(main, job_id):
    _step(main, job_id, A_DOWNLOAD)["with"] = {
        "pattern": "accelerator-runtime-*",
        "merge-multiple": True,
        "path": "dist/release",
    }

    assert release_attestation_findings(main) == [
        f"{job_id}: {A_DOWNLOAD}: sets the input pattern",
        f"{job_id}: {A_DOWNLOAD}: sets the input merge-multiple",
        f"{job_id}: {A_DOWNLOAD}: names no artifact",
        f"{job_id}: no step downloads {ITS_ARTIFACT}",
    ]


@each_release_job
def test_a_download_that_names_no_artifact_is_found(main, job_id):
    del _step(main, job_id, A_DOWNLOAD)["with"]["name"]

    assert release_attestation_findings(main) == [
        f"{job_id}: {A_DOWNLOAD}: names no artifact",
        f"{job_id}: no step downloads {ITS_ARTIFACT}",
    ]


@each_release_job
@pytest.mark.parametrize(
    "artifact",
    ["accelerator-runtime-linux-riscv", "accelerator-runtime-*"],
    ids=["unknown", "wildcard"],
)
def test_a_download_of_another_artifact_is_found(main, job_id, artifact):
    _step(main, job_id, A_DOWNLOAD)["with"]["name"] = artifact

    assert release_attestation_findings(main) == [
        f"{job_id}: {A_DOWNLOAD}: {artifact} is no release platform's runtime",
        f"{job_id}: no step downloads {ITS_ARTIFACT}",
    ]


@each_release_job
def test_a_missing_download_is_found(main, job_id):
    _remove(main, job_id, A_DOWNLOAD)

    assert release_attestation_findings(main) == [
        f"{job_id}: no step downloads {ITS_ARTIFACT}"
    ]


@each_release_job
def test_a_platform_named_twice_is_found(main, job_id):
    _insert_after(
        main,
        job_id,
        A_DOWNLOAD,
        dict(_step(main, job_id, A_DOWNLOAD)) | {"name": "Download again"},
    )

    assert release_attestation_findings(main) == [
        f"{job_id}: Download again: an earlier step downloads {ITS_ARTIFACT}"
    ]


@each_release_job
def test_a_download_to_another_path_is_found(main, job_id):
    _step(main, job_id, A_DOWNLOAD)["with"]["path"] = "dist"

    assert release_attestation_findings(main) == [
        f"{job_id}: {A_DOWNLOAD}: its path is dist, not dist/release"
    ]


@each_release_job
@pytest.mark.parametrize(
    ("key", "value"),
    [("if", "always()"), ("continue-on-error", True)],
    ids=["if", "continue-on-error"],
)
def test_a_key_that_a_download_may_not_have_is_found(main, job_id, key, value):
    _step(main, job_id, A_DOWNLOAD)[key] = value

    assert release_attestation_findings(main) == [
        f"{job_id}: {A_DOWNLOAD}: has the key {key}"
    ]


def test_a_runtime_that_is_not_uploaded_under_its_name_is_found(main):
    upload = _step(main, "assemble-runtime", "Upload linux-arm64 runtime")
    upload["with"]["name"] = "accelerator-runtime-linux-arm"

    assert release_attestation_findings(main) == [
        "assemble-runtime: Upload linux-arm64 runtime: "
        "accelerator-runtime-linux-arm is no release platform's runtime",
        f"assemble-runtime: no step uploads {ITS_ARTIFACT}",
    ]


def test_another_upload_beside_the_runtimes_gives_no_finding(main):
    _steps(main, "assemble-runtime").append(
        {
            "name": "Upload the assembly log",
            "uses": f"actions/upload-artifact@{'0' * 40}",
            "with": {"name": "assembly-log", "path": "assembly.log"},
        }
    )

    assert release_attestation_findings(main) == []


@another_job
@pytest.mark.parametrize(
    "action",
    [
        "actions/attest",
        "actions/attest-build-provenance",
        "Actions/Attest-SBOM",
    ],
)
def test_attesting_in_another_job_is_found(
    workflows, file_name, job_id, action
):
    job_in(workflows, file_name, job_id)["steps"].append(
        {
            "name": "Attest the site",
            "uses": f"{action}@{'0' * 40}",
            "with": {"subject-path": "dist/*"},
        }
    )

    assert attesting_elsewhere_findings(workflows) == [
        f"{file_name} {job_id}: Attest the site: attests outside the release "
        "jobs"
    ]


@another_job
@pytest.mark.parametrize(
    "permissions",
    [{"attestations": "write", "id-token": "write"}, "write-all"],
    ids=["attestations", "write-all"],
)
def test_permission_to_attest_in_another_job_is_found(
    workflows, file_name, job_id, permissions
):
    job_in(workflows, file_name, job_id)["permissions"] = permissions

    assert attesting_elsewhere_findings(workflows) == [
        f"{file_name} {job_id}: may write attestations"
    ]


def test_permission_to_attest_for_a_whole_workflow_is_found(workflows):
    guard = workflows["runtime-pin-guard.yml"].document
    guard["permissions"] = {"attestations": "write"}
    for job in guard["jobs"].values():
        job.pop("permissions", None)

    assert attesting_elsewhere_findings(workflows) == [
        f"runtime-pin-guard.yml {job_id}: may write attestations"
        for job_id in guard["jobs"]
    ]


def test_a_release_job_id_in_another_workflow_may_not_attest(workflows):
    workflows["runtime-pin-guard.yml"].document["jobs"]["release"] = {
        "runs-on": "ubuntu-latest",
        "permissions": {"attestations": "write"},
        "steps": [],
    }

    assert attesting_elsewhere_findings(workflows) == [
        "runtime-pin-guard.yml release: may write attestations"
    ]
