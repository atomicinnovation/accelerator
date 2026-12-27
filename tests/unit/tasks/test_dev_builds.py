import pytest

from tasks.build import cli_dev
from tasks.shared.dev_builds import (
    DEV_BUILD,
    LAUNCHER,
    SHIM,
    SUBBINARIES,
    DevBinary,
    dev_build_command,
    package_build_command,
)
from tasks.shared.paths import (
    CLI_WORKSPACE_CARGO_TOML,
    cli_member_manifests,
    load_toml,
)
from tests.unit.tasks.recording_context import RecordingContext


def _manifests_by_package() -> dict[str, dict]:
    manifests = (
        load_toml(path)
        for path in cli_member_manifests(CLI_WORKSPACE_CARGO_TOML)
    )
    return {manifest["package"]["name"]: manifest for manifest in manifests}


def _binary_names(manifest: dict) -> set[str]:
    declared = {target["name"] for target in manifest.get("bin", [])}
    return declared or {manifest["package"]["name"]}


def test_the_server_is_not_a_dev_subbinary():
    assert "accelerator-visualiser" not in {b.name for b in SUBBINARIES}


@pytest.mark.parametrize(
    "binary", (LAUNCHER, *SUBBINARIES, SHIM), ids=lambda b: b.name
)
def test_each_binary_is_declared_by_its_package(binary):
    manifest = _manifests_by_package()[binary.package]
    assert binary.name in _binary_names(manifest)


@pytest.mark.parametrize(
    "binary", (LAUNCHER, *SUBBINARIES, SHIM), ids=lambda b: b.name
)
def test_a_binary_carries_the_loopback_seam_exactly_when_its_package_has_it(
    binary,
):
    features = _manifests_by_package()[binary.package].get("features", {})
    assert binary.loopback_seam == ("test-loopback" in features)


def test_a_seamed_binary_builds_with_its_packages_loopback_feature():
    seamed = DevBinary(
        "accelerator-jira", package="jira-cli", loopback_marker_infix="JIRA"
    )
    assert seamed.features == ("jira-cli/test-loopback",)


def test_a_binary_with_a_loopback_marker_infix_carries_the_seam():
    assert DevBinary(
        "accelerator-jira", package="jira-cli", loopback_marker_infix="JIRA"
    ).loopback_seam


def test_a_binary_without_a_loopback_marker_infix_carries_no_seam():
    assert not DevBinary(
        "accelerator-vcs", package="accelerator-vcs"
    ).loopback_seam


def test_an_unseamed_binary_builds_with_no_features():
    assert (
        DevBinary("accelerator-vcs", package="accelerator-vcs").features == ()
    )


def test_one_cargo_build_covers_every_binary_and_feature():
    arguments = dev_build_command(
        (
            DevBinary("accelerator", package="accelerator"),
            DevBinary(
                "accelerator-jira",
                package="jira-cli",
                loopback_marker_infix="JIRA",
            ),
            DevBinary(
                "accelerator-research",
                package="accelerator-research",
                loopback_marker_infix="RESEARCH",
            ),
        )
    ).argv()
    assert arguments == (
        "cargo",
        "build",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "--bin",
        "accelerator",
        "--bin",
        "accelerator-jira",
        "--bin",
        "accelerator-research",
        "--features",
        "jira-cli/test-loopback,accelerator-research/test-loopback",
    )


def test_a_build_without_seams_passes_no_feature_flag():
    unseamed = DevBinary("accelerator-vcs", package="accelerator-vcs")
    assert dev_build_command((unseamed,)).argv() == (
        "cargo",
        "build",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "--bin",
        "accelerator-vcs",
    )


def test_the_dev_build_holds_every_binary_a_task_runs():
    assert [binary.name for binary in DEV_BUILD] == [
        "accelerator",
        "accelerator-vcs",
        "accelerator-work",
        "accelerator-corpus",
        "accelerator-research",
        "accelerator-migrate",
        "accelerator-verify",
    ]


def test_the_dev_build_is_one_cargo_build_with_its_loopback_seams():
    assert dev_build_command(DEV_BUILD).argv() == (
        "cargo",
        "build",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "--bin",
        "accelerator",
        "--bin",
        "accelerator-vcs",
        "--bin",
        "accelerator-work",
        "--bin",
        "accelerator-corpus",
        "--bin",
        "accelerator-research",
        "--bin",
        "accelerator-migrate",
        "--bin",
        "accelerator-verify",
        "--features",
        "accelerator/test-loopback,accelerator-research/test-loopback",
    )


def test_the_shim_alone_is_its_package_from_the_workspace():
    assert package_build_command(SHIM).argv() == (
        "cargo",
        "build",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "-p",
        "accelerator-verify",
    )


def _minisign_verify_entries(manifest: dict) -> list:
    tables = [
        manifest.get("dependencies", {}),
        manifest.get("build-dependencies", {}),
    ]
    for target in manifest.get("target", {}).values():
        tables += [
            target.get("dependencies", {}),
            target.get("build-dependencies", {}),
        ]
    return [
        table["minisign-verify"]
        for table in tables
        if "minisign-verify" in table
    ]


def _forwarded_features(manifest: dict) -> list[str]:
    return [
        feature
        for features in manifest.get("features", {}).values()
        for feature in features
    ]


def test_the_shim_built_alone_needs_no_unit_beyond_the_dev_build():
    workspace = load_toml(CLI_WORKSPACE_CARGO_TOML)
    assert isinstance(
        workspace["workspace"]["dependencies"]["minisign-verify"], str
    )
    manifests = _manifests_by_package()
    assert set(manifests[SHIM.package]["dependencies"]) == {"minisign-verify"}
    for manifest in manifests.values():
        assert all(
            entry == {"workspace": True}
            for entry in _minisign_verify_entries(manifest)
        )
        assert not any(
            feature.startswith(("minisign-verify/", "minisign-verify?/"))
            for feature in _forwarded_features(manifest)
        )


def test_the_dev_build_task_runs_the_dev_build_printing_cargos_messages():
    context = RecordingContext()

    cli_dev(context)

    assert context.argvs == [
        [
            *dev_build_command(DEV_BUILD).argv(),
            "--message-format=json-render-diagnostics",
        ]
    ]


def test_the_dev_build_compiles_the_work_crates_without_their_test_seams():
    command = dev_build_command(DEV_BUILD)

    assert "accelerator-work" in {binary.name for binary in DEV_BUILD}
    assert not [part for part in command.arguments if "test-support" in part]
    assert "--all-features" not in command.arguments
