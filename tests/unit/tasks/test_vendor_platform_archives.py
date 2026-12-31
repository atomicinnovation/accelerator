import pytest
from invoke import MockContext

from tasks.shared.paths import (
    KEYS_DIR,
    PINS_TOML,
    PLAYWRIGHT_PACKAGE_JSON,
    RELEASE_STAGING,
    REPO_ROOT,
)
from tasks.shared.targets import TARGETS
from tasks.shared.vendor import assemble, platform_archives, upstream
from tasks.vendor import commands

_PLATFORMS = [platform for _triple, platform in TARGETS]


@pytest.fixture
def verifications(monkeypatch):
    made = []
    monkeypatch.setattr(
        upstream,
        "verify_upstream_inputs",
        lambda **arguments: made.append(arguments),
    )
    return made


@pytest.fixture
def assemblies(monkeypatch):
    made = []
    monkeypatch.setattr(
        assemble,
        "assemble_tree_artifacts",
        lambda **arguments: made.append(arguments),
    )
    return made


def _stage_inputs(directory, platform):
    directory.mkdir(parents=True)
    inputs = {
        "playwright_tarball": directory / "playwright-core-1.64.1.tgz",
        "node_tarball": directory / f"node-v22.23.4-{platform}.tar.gz",
        "chromium_archive": (
            directory / f"chromium-headless-shell-{platform}.zip"
        ),
    }
    for path in inputs.values():
        path.touch()
    (directory / "SHASUMS256.txt").touch()
    return inputs


def test_a_platform_s_inputs_are_verified_against_the_repository_s_anchors(
    verifications, tmp_path
):
    pins = tmp_path / "pins.toml"

    platform_archives.verify_inputs("linux-x64", tmp_path / "inputs", pins=pins)

    assert verifications == [
        {
            "platform": "linux-x64",
            "staging_dir": tmp_path / "inputs",
            "package_json": PLAYWRIGHT_PACKAGE_JSON,
            "keys_dir": KEYS_DIR,
            "pins_path": pins,
        }
    ]


def test_a_platform_s_archives_are_assembled_from_its_inputs_and_not_run(
    assemblies, tmp_path
):
    pins = tmp_path / "pins.toml"
    inputs = _stage_inputs(tmp_path / "inputs", "linux-x64")

    platform_archives.assemble_archives(
        "linux-x64",
        inputs=tmp_path / "inputs",
        staging=tmp_path / "staging",
        archives=tmp_path / "archives",
        pins=pins,
    )

    assert assemblies == [
        {
            **inputs,
            "platform": "linux-x64",
            "staging_dir": tmp_path / "staging",
            "dist_dir": tmp_path / "archives",
            "spec_builder": assemble.default_spec_builder,
            "run_smoke": False,
            "pins_path": pins,
        }
    ]


def test_the_release_verifies_every_platform_s_inputs(verifications):
    commands.verify_upstream_inputs(MockContext())

    assert [
        (verified["platform"], verified["staging_dir"])
        for verified in verifications
    ] == [
        (platform, REPO_ROOT / "dist/vendor-inputs" / platform)
        for platform in _PLATFORMS
    ]
    assert {
        (
            verified["package_json"],
            verified["keys_dir"],
            verified.get("pins_path", PINS_TOML),
        )
        for verified in verifications
    } == {(PLAYWRIGHT_PACKAGE_JSON, KEYS_DIR, PINS_TOML)}


def test_the_release_assembles_every_platform_s_archives(
    assemblies, monkeypatch, tmp_path
):
    monkeypatch.setattr(commands, "VENDOR_INPUTS", tmp_path)
    inputs = {
        platform: _stage_inputs(tmp_path / platform, platform)
        for platform in _PLATFORMS
    }

    commands.assemble_tree_artifacts(MockContext())

    assert [
        {"pins_path": PINS_TOML, **assembled} for assembled in assemblies
    ] == [
        {
            **inputs[platform],
            "platform": platform,
            "staging_dir": RELEASE_STAGING / f".assemble-{platform}",
            "dist_dir": RELEASE_STAGING,
            "spec_builder": assemble.default_spec_builder,
            "run_smoke": False,
            "pins_path": PINS_TOML,
        }
        for platform in _PLATFORMS
    ]
