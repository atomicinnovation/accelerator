import shlex

import pytest
from invoke import Context

from tasks.build import cli_dev
from tasks.shared.dev_builds import (
    DEV_BUILD,
    LAUNCHER,
    SHIM,
    SUBBINARIES,
    DevBinary,
    cargo_build_arguments,
    cargo_build_command,
    cargo_package_build_arguments,
)
from tasks.shared.paths import (
    CLI_WORKSPACE_CARGO_TOML,
    cli_member_manifests,
    load_toml,
)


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
        "accelerator-jira", package="jira-cli", loopback_seam=True
    )
    assert seamed.features == ("jira-cli/test-loopback",)


def test_an_unseamed_binary_builds_with_no_features():
    assert (
        DevBinary("accelerator-vcs", package="accelerator-vcs").features == ()
    )


def test_one_cargo_build_covers_every_binary_and_feature():
    arguments = cargo_build_arguments(
        (
            DevBinary("accelerator", package="accelerator"),
            DevBinary(
                "accelerator-jira", package="jira-cli", loopback_seam=True
            ),
            DevBinary(
                "accelerator-research",
                package="accelerator-research",
                loopback_seam=True,
            ),
        )
    )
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
    assert cargo_build_arguments((unseamed,)) == (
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
    assert cargo_build_arguments(DEV_BUILD) == (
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


def test_the_command_and_the_arguments_are_one_build():
    assert shlex.split(cargo_build_command(DEV_BUILD)) == list(
        cargo_build_arguments(DEV_BUILD)
    )


def test_the_shim_alone_is_its_package_from_the_workspace():
    assert cargo_package_build_arguments(SHIM) == (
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


class TestCliDevTask:
    @pytest.fixture
    def ctx(self, mocker):
        return mocker.MagicMock(spec=Context)

    def test_runs_the_dev_build(self, ctx):
        cli_dev(ctx)
        ctx.run.assert_called_once_with(cargo_build_command(DEV_BUILD))
