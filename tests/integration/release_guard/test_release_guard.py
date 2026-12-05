"""The `test-loopback` release guards against real release builds.

The unit tests in `tests/unit/tasks/test_build.py` prove the byte scan spots
the marker in planted bytes; these prove a release build carrying the feature
does not compile, and that one forced past that with debug assertions still
contains those bytes after `strip` and thin LTO.

The release launcher built here is also the only one a test runs, so it is
where the launcher's release stamp is checked.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tasks.build import _assert_no_test_loopback
from tasks.shared.dev_builds import LAUNCHER, SUBBINARIES, DevBinary
from tasks.shared.paths import CLI_DIR, CLI_WORKSPACE_CARGO_TOML
from tests.support.tools import require

_LOOPBACK_SEAMED: tuple[DevBinary, ...] = tuple(
    binary for binary in (LAUNCHER, *SUBBINARIES) if binary.loopback_seam
)
_LOOPBACK_SEAMED_NAMES = [binary.name for binary in _LOOPBACK_SEAMED]

# Kept apart from cli/target/release so a binary built with a test seam never
# lands where another task measures or runs release binaries.
_RELEASE_GUARD_TARGET_DIR = CLI_DIR / "target" / "release-guard"

_ENV_WITHOUT_GIT_HEAD_WATCH = {"VERGEN_IDEMPOTENT": "1"}


def _build_release(*, with_test_loopback: bool, destination: Path) -> Path:
    destination.mkdir()
    binaries = [
        argument
        for binary in _LOOPBACK_SEAMED
        for argument in ("--bin", binary.name)
    ]
    features = (
        [
            "--features",
            ",".join(f for binary in _LOOPBACK_SEAMED for f in binary.features),
        ]
        if with_test_loopback
        else []
    )
    subprocess.run(
        [
            "cargo",
            "build",
            "--release",
            "--manifest-path",
            str(CLI_WORKSPACE_CARGO_TOML),
            *binaries,
            *features,
        ],
        check=True,
        env={
            **os.environ,
            **_ENV_WITHOUT_GIT_HEAD_WATCH,
            "CARGO_TARGET_DIR": str(_RELEASE_GUARD_TARGET_DIR),
            # A release build that turns debug assertions back on slips past
            # the feature's compile_error!, leaving the byte scan as the only
            # backstop. Both variants share this profile so the second build
            # reuses the first's dependency graph.
            "CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS": "true",
        },
    )
    for binary in _LOOPBACK_SEAMED:
        shutil.copy2(
            _RELEASE_GUARD_TARGET_DIR / "release" / binary.name, destination
        )
    return destination


@pytest.fixture(scope="module")
def release_builds(tmp_path_factory) -> dict[str, Path]:
    require("cargo")
    root = tmp_path_factory.mktemp("release-guard")
    return {
        "default": _build_release(
            with_test_loopback=False, destination=root / "default"
        ),
        "test-loopback": _build_release(
            with_test_loopback=True, destination=root / "test-loopback"
        ),
    }


@pytest.mark.parametrize("binary", _LOOPBACK_SEAMED_NAMES)
def test_a_release_binary_built_with_test_loopback_is_rejected(
    release_builds, binary
):
    with pytest.raises(RuntimeError, match="test-loopback"):
        _assert_no_test_loopback(release_builds["test-loopback"] / binary)


@pytest.mark.parametrize("binary", _LOOPBACK_SEAMED_NAMES)
def test_a_default_release_binary_passes_the_loopback_guard(
    release_builds, binary
):
    _assert_no_test_loopback(release_builds["default"] / binary)


def test_a_release_launcher_reports_its_commit_and_build_time(
    release_builds,
):
    result = subprocess.run(
        [release_builds["default"] / LAUNCHER.name, "version"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    fields = {
        name: value.strip()
        for name, _, value in (
            line.partition(":") for line in result.stdout.splitlines()
        )
    }

    assert re.fullmatch(r"[0-9a-f]{40}", fields["commit"]), result.stdout
    assert fields["built"] == "VERGEN_IDEMPOTENT_OUTPUT", result.stdout


_COMPILE_GUARD = "test-loopback must never be enabled in a release build"


@pytest.fixture(scope="module")
def guarded_release_check() -> subprocess.CompletedProcess[str]:
    require("cargo")
    binaries = [
        argument
        for binary in _LOOPBACK_SEAMED
        for argument in ("--bin", binary.name)
    ]
    features = ",".join(
        f for binary in _LOOPBACK_SEAMED for f in binary.features
    )
    return subprocess.run(
        [
            "cargo",
            "check",
            "--release",
            "--keep-going",
            "--manifest-path",
            str(CLI_WORKSPACE_CARGO_TOML),
            *binaries,
            "--features",
            features,
        ],
        capture_output=True,
        text=True,
        check=False,
        env={
            **os.environ,
            **_ENV_WITHOUT_GIT_HEAD_WATCH,
            "CARGO_TARGET_DIR": str(_RELEASE_GUARD_TARGET_DIR),
            "CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS": "false",
        },
    )


@pytest.mark.parametrize("binary", _LOOPBACK_SEAMED, ids=_LOOPBACK_SEAMED_NAMES)
def test_a_release_build_with_test_loopback_does_not_compile(
    guarded_release_check, binary
):
    assert guarded_release_check.returncode != 0
    assert _COMPILE_GUARD in guarded_release_check.stderr
    assert (
        f"could not compile `{binary.package}`" in guarded_release_check.stderr
    ), guarded_release_check.stderr
