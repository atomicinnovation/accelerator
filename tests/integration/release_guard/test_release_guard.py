"""The `test-loopback` release guards against real release builds.

The builds go to their own target dir so a binary built with a test seam
never lands where another task measures or runs release binaries. Each
canary build turns debug assertions back on: that is the one way a release
build slips past the feature's `compile_error!`, leaving the byte scan as
the only backstop.
"""

import itertools
import os
import shlex
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pytest

from tasks.build import (
    TEST_LOOPBACK_MARKER_SUFFIX,
    _assert_no_test_loopback,
    shipped_cli_cross_compile,
)
from tasks.shared.ci_timing.workflow import read_workflow_file
from tasks.shared.dev_builds import LAUNCHER, SUBBINARIES, DevBinary
from tasks.shared.paths import (
    CLI_DIR,
    CLI_WORKSPACE_CARGO_TOML,
    REPO_ROOT,
    cli_member_manifests,
    load_toml,
)
from tasks.shared.release_fidelity import (
    MarkerMechanism,
    ReleaseBuildEnvironment,
    ReleaseProfile,
    effective_release_profile,
    profile_mismatches,
    seam_mismatches,
)
from tasks.shared.targets import TARGETS
from tests.support.tools import require

_LOOPBACK_SEAMED: tuple[DevBinary, ...] = tuple(
    binary for binary in (LAUNCHER, *SUBBINARIES) if binary.loopback_seam
)
_LOOPBACK_SEAMED_NAMES = [binary.name for binary in _LOOPBACK_SEAMED]

_RELEASE_GUARD_TARGET_DIR = CLI_DIR / "target" / "release-guard"

_ENV_WITHOUT_GIT_HEAD_WATCH = {"VERGEN_IDEMPOTENT": "1"}

_CANARY = "test-loopback-canary"
_SEAM = "test-loopback-seam"
_SEAM_SOURCE = CLI_DIR / _SEAM / "src" / "lib.rs"
_RELEASE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "main.yml"
_COMPILE_GUARD = "test-loopback must never be enabled in a release build"
_RUNNING = "Running `"


def _release_overrides() -> Mapping[str, str]:
    triple, _platform = TARGETS[0]
    return ReleaseBuildEnvironment.read(
        read_workflow_file(_RELEASE_WORKFLOW),
        shipped_cli_cross_compile(triple),
    ).overrides


@dataclass(frozen=True)
class CanaryBuild:
    binary: Path
    environment: Mapping[str, str]
    rustc_invocation: str


def _rustc_invocation(cargo_output: str, crate: str) -> str:
    for line in cargo_output.splitlines():
        text = line.strip()
        if text.startswith(_RUNNING) and f"--crate-name {crate} " in text:
            return text.removeprefix(_RUNNING).removesuffix("`")
    pytest.fail(f"cargo ran no rustc for {crate}:\n{cargo_output}")


def _build_canary(
    *, with_test_loopback: bool, destination: Path
) -> CanaryBuild:
    environment = {
        **os.environ,
        **_release_overrides(),
        "CARGO_TARGET_DIR": str(_RELEASE_GUARD_TARGET_DIR),
        "CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS": "true",
    }
    features = ["--features", "test-loopback"] if with_test_loopback else []
    result = subprocess.run(
        [
            "cargo",
            "build",
            "--release",
            "-v",
            "--manifest-path",
            str(CLI_WORKSPACE_CARGO_TOML),
            "-p",
            _CANARY,
            *features,
        ],
        capture_output=True,
        text=True,
        check=False,
        env=environment,
    )
    assert result.returncode == 0, result.stderr
    destination.mkdir()
    binary = destination / _CANARY
    shutil.copy2(_RELEASE_GUARD_TARGET_DIR / "release" / _CANARY, binary)
    return CanaryBuild(
        binary,
        environment,
        _rustc_invocation(result.stderr, _CANARY.replace("-", "_")),
    )


@pytest.fixture(scope="module")
def canary_builds(tmp_path_factory) -> dict[str, CanaryBuild]:
    require("cargo")
    subprocess.run(
        [
            "cargo",
            "clean",
            "--release",
            "--manifest-path",
            str(CLI_WORKSPACE_CARGO_TOML),
            "-p",
            _CANARY,
            "-p",
            _SEAM,
        ],
        check=True,
        capture_output=True,
        env={**os.environ, "CARGO_TARGET_DIR": str(_RELEASE_GUARD_TARGET_DIR)},
    )
    root = tmp_path_factory.mktemp("release-guard")
    return {
        variant: _build_canary(
            with_test_loopback=variant == "test-loopback",
            destination=root / variant,
        )
        for variant in ("default", "test-loopback")
    }


def release_scan_sees_the_marker(binary: Path) -> bool:
    try:
        _assert_no_test_loopback(binary)
    except RuntimeError as refusal:
        return "test-loopback" in str(refusal)
    return False


def release_scan_passes(binary: Path) -> bool:
    return not release_scan_sees_the_marker(binary)


def test_a_release_canary_built_with_test_loopback_is_rejected(canary_builds):
    assert release_scan_sees_the_marker(canary_builds["test-loopback"].binary)


def test_a_default_release_canary_passes_the_loopback_guard(canary_builds):
    assert release_scan_passes(canary_builds["default"].binary)


def _marker_suffix() -> bytes:
    return MarkerMechanism.read(_SEAM_SOURCE).marker_suffix.encode()


def test_a_test_loopback_canary_with_the_marker_removed_is_not_rejected(
    canary_builds, tmp_path
):
    suffix = _marker_suffix()
    contents = canary_builds["test-loopback"].binary.read_bytes()
    assert suffix in contents
    removed = tmp_path / "marker-removed"
    removed.write_bytes(contents.replace(suffix, b"X" * len(suffix)))

    assert not release_scan_sees_the_marker(removed)


def test_a_default_canary_with_the_marker_written_in_is_rejected(
    canary_builds, tmp_path
):
    written_in = tmp_path / "marker-written-in"
    written_in.write_bytes(
        canary_builds["default"].binary.read_bytes()
        + b"\0ACCELERATOR_CANARY"
        + _marker_suffix()
        + b"\0"
    )

    assert not release_scan_passes(written_in)


def _seamed_manifests() -> list[Path]:
    packages = {binary.package for binary in _LOOPBACK_SEAMED}
    return [
        manifest
        for manifest in cli_member_manifests(CLI_WORKSPACE_CARGO_TOML)
        if load_toml(manifest)["package"]["name"] in packages
    ]


def test_the_canary_is_built_as_the_release_jobs_build_the_seamed_binaries(
    canary_builds,
):
    seamed_packages = [binary.package for binary in _LOOPBACK_SEAMED]
    for build in canary_builds.values():
        assert (
            profile_mismatches(
                _CANARY,
                seamed_packages,
                CLI_WORKSPACE_CARGO_TOML,
                build.environment,
                _release_overrides(),
            )
            == []
        )
    assert (
        seam_mismatches(
            MarkerMechanism.read(_SEAM_SOURCE),
            CLI_DIR / _CANARY / "src" / "main.rs",
            _seamed_manifests(),
            scan_marker=TEST_LOOPBACK_MARKER_SUFFIX,
        )
        == []
    )


_UNMODELLED_LTO_OPTION = "linker-plugin-lto"
_CARGO_RELEASE_CODEGEN_UNITS = 16
_RUSTC_OPT_LEVEL = "0"
_RUSTC_STRIP = "none"


def _codegen_options(invocation: str) -> dict[str, str]:
    words = shlex.split(invocation)
    return {
        name: value
        for flag, option in itertools.pairwise(words)
        if flag == "-C"
        for name, _, value in [option.partition("=")]
    }


def _lto_of(options: Mapping[str, str]) -> str:
    assert _UNMODELLED_LTO_OPTION not in options, options
    if "lto" not in options:
        return "false"
    return {"": "fat", "true": "fat"}.get(options["lto"], options["lto"])


def _profile_rustc_applied(invocation: str) -> ReleaseProfile:
    options = _codegen_options(invocation)
    return ReleaseProfile(
        opt_level=options.get("opt-level", _RUSTC_OPT_LEVEL),
        lto=_lto_of(options),
        strip=options.get("strip", _RUSTC_STRIP),
        codegen_units=int(
            options.get("codegen-units", _CARGO_RELEASE_CODEGEN_UNITS)
        ),
        debug_assertions=options.get("debug-assertions") == "on",
    )


def test_the_canary_build_used_the_profile_the_fidelity_check_resolved(
    canary_builds,
):
    for build in canary_builds.values():
        assert _profile_rustc_applied(
            build.rustc_invocation
        ) == effective_release_profile(
            _CANARY, CLI_WORKSPACE_CARGO_TOML, build.environment
        )


_PRECEDENCE_WORKSPACE = """\
[workspace]
members = ["plain", "overridden"]
resolver = "2"

[profile.release]
strip = true

[profile.release.package.overridden]
opt-level = 1
"""


def _trivial_crate(root: Path, name: str) -> None:
    (root / name / "src").mkdir(parents=True)
    (root / name / "Cargo.toml").write_text(
        f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n'
    )
    (root / name / "src" / "main.rs").write_text("fn main() {}\n")


def test_cargo_applies_the_profile_precedence_the_resolver_models(tmp_path):
    require("cargo")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    manifest = workspace / "Cargo.toml"
    manifest.write_text(_PRECEDENCE_WORKSPACE)
    for name in ("plain", "overridden"):
        _trivial_crate(workspace, name)
    environment = {
        **os.environ,
        "CARGO_TARGET_DIR": str(tmp_path / "target"),
        "CARGO_PROFILE_RELEASE_CODEGEN_UNITS": "4",
        "CARGO_PROFILE_RELEASE_OPT_LEVEL": "2",
    }
    result = subprocess.run(
        ["cargo", "build", "--release", "-v", "--manifest-path", str(manifest)],
        capture_output=True,
        text=True,
        check=False,
        env=environment,
    )
    assert result.returncode == 0, result.stderr

    for name in ("plain", "overridden"):
        assert _profile_rustc_applied(
            _rustc_invocation(result.stderr, name)
        ) == effective_release_profile(name, manifest, environment)


def test_a_release_canary_with_test_loopback_does_not_compile():
    require("cargo")
    result = subprocess.run(
        [
            "cargo",
            "check",
            "--release",
            "--manifest-path",
            str(CLI_WORKSPACE_CARGO_TOML),
            "-p",
            _CANARY,
            "--features",
            "test-loopback",
        ],
        capture_output=True,
        text=True,
        check=False,
        env={
            **os.environ,
            "CARGO_TARGET_DIR": str(_RELEASE_GUARD_TARGET_DIR),
            "CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS": "false",
        },
    )

    assert result.returncode != 0
    assert _COMPILE_GUARD in result.stderr, result.stderr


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
