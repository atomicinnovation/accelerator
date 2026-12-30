import tomllib
from typing import Any

import pytest

from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.minisign_lock_rules import minisign_lock_findings
from tests.unit.tasks.mise_platforms import MisePlatform

GITHUB_SOURCE = "github:jedisct1/minisign"
UBI_SOURCE = "ubi:jedisct1/minisign"


@pytest.fixture
def tools() -> dict[str, Any]:
    return tomllib.loads((REPO_ROOT / "mise.toml").read_text())["tools"]


@pytest.fixture
def lock() -> dict[str, Any]:
    return tomllib.loads((REPO_ROOT / "mise.lock").read_text())


@pytest.fixture
def version(tools) -> str:
    return tools[GITHUB_SOURCE]["version"]


def _entry(lock):
    [entry] = lock["tools"][GITHUB_SOURCE]
    return entry


def _locked(lock, platform):
    return _entry(lock)[f"platforms.{platform}"]


@pytest.mark.parametrize("platform", MisePlatform)
def test_a_missing_checksum_names_its_platform(tools, lock, platform):
    del _locked(lock, platform)["checksum"]

    assert minisign_lock_findings(tools, lock) == [
        f"minisign {platform}: no SHA-256 checksum in mise.lock"
    ]


@pytest.mark.parametrize(
    "checksum",
    ["", "sha256:9a599b48", f"blake3:{'0' * 64}"],
    ids=["empty", "cut", "blake3"],
)
def test_a_value_that_is_no_sha256_names_its_platform(tools, lock, checksum):
    _locked(lock, MisePlatform.LINUX_ARM64)["checksum"] = checksum

    assert minisign_lock_findings(tools, lock) == [
        "minisign linux-arm64: no SHA-256 checksum in mise.lock"
    ]


def test_a_missing_entry_names_every_platform(tools, lock):
    del lock["tools"][GITHUB_SOURCE]

    assert minisign_lock_findings(tools, lock) == [
        "minisign linux-x64, linux-arm64, macos-x64, macos-arm64: "
        "no entry in mise.lock"
    ]


def test_a_missing_pin_is_found(tools, lock):
    del tools[GITHUB_SOURCE]

    assert minisign_lock_findings(tools, lock) == [
        "minisign: mise.toml pins it 0 times, not once"
    ]


def test_a_source_the_lock_does_not_hold_names_both_sources(
    tools, lock, version
):
    del tools[GITHUB_SOURCE]
    tools[f"{UBI_SOURCE}[exe=minisign]"] = version

    assert minisign_lock_findings(tools, lock) == [
        f"minisign: mise.toml takes it from {UBI_SOURCE}, but mise.lock has "
        f"{GITHUB_SOURCE}"
    ]


def test_another_locked_version_names_both_versions(tools, lock, version):
    _entry(lock)["version"] = "0.0"

    assert minisign_lock_findings(tools, lock) == [
        f"minisign: mise.lock has version 0.0, but mise.toml has {version}"
    ]


def test_a_url_of_another_version_names_its_platform(tools, lock, version):
    locked = _locked(lock, MisePlatform.MACOS_X64)
    locked["url"] = locked["url"].replace(version, "0.0")

    assert minisign_lock_findings(tools, lock) == [
        f"minisign macos-x64: mise.lock's url is not for {version}"
    ]
