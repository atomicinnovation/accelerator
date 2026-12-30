import tomllib
from typing import Any

import pytest

from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.mise_platforms import MisePlatform
from tests.unit.tasks.tool_lock_rules import unchecked_tool_findings


@pytest.fixture
def tools() -> dict[str, Any]:
    return tomllib.loads((REPO_ROOT / "mise.toml").read_text())["tools"]


@pytest.fixture
def lock() -> dict[str, Any]:
    return tomllib.loads((REPO_ROOT / "mise.lock").read_text())


def _locked(lock, tool, platform):
    [entry] = lock["tools"][tool]
    return entry[f"platforms.{platform}"]


@pytest.mark.parametrize("platform", MisePlatform)
@pytest.mark.parametrize("tool", ["uv", "gh"])
def test_a_missing_checksum_names_the_tool_and_platform(
    tools, lock, tool, platform
):
    del _locked(lock, tool, platform)["checksum"]

    assert unchecked_tool_findings(tools, lock) == [
        f"{tool} {platform}: no SHA-256 checksum in mise.lock"
    ]


def test_a_missing_platform_names_the_tool_and_platform(tools, lock):
    [entry] = lock["tools"]["uv"]
    del entry["platforms.macos-arm64"]

    assert unchecked_tool_findings(tools, lock) == [
        "uv macos-arm64: no SHA-256 checksum in mise.lock"
    ]


@pytest.mark.parametrize("checksum", ["", "sha256:4b69a", f"md5:{'0' * 32}"])
def test_a_value_that_is_no_sha256_is_found(tools, lock, checksum):
    _locked(lock, "uv", MisePlatform.MACOS_ARM64)["checksum"] = checksum

    assert unchecked_tool_findings(tools, lock) == [
        "uv macos-arm64: no SHA-256 checksum in mise.lock"
    ]


def test_a_tool_without_a_lock_entry_is_found(tools, lock):
    del lock["tools"]["uv"]

    assert unchecked_tool_findings(tools, lock) == ["uv: no entry in mise.lock"]


def test_a_new_tool_locked_without_checksums_is_found(tools, lock):
    tools["ubi:example/tool[exe=tool]"] = "1.0"
    lock["tools"]["ubi:example/tool"] = [{"version": "1.0"}]

    assert unchecked_tool_findings(tools, lock) == [
        f"ubi:example/tool {platform}: no SHA-256 checksum in mise.lock"
        for platform in MisePlatform
    ]
