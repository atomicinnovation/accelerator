"""The cli/ binaries the build system models.

From the model it selects the one debug build the test lanes and evals run.
"""

import shlex
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from tasks.shared.paths import CLI_WORKSPACE_CARGO_TOML, DISPATCHED_SUBBINARIES

# The server builds through build:server:dev, which needs its dev-frontend
# feature set rather than a plain debug build.
_SERVER = "visualiser"

_PACKAGES_NAMED_AFTER_THEIR_DIRECTORY = ("jira", "linear", "shortcut")

_LOOPBACK_SEAMED = ("jira", "linear", "research", "shortcut")


@dataclass(frozen=True)
class DevBinary:
    name: str
    package: str
    loopback_seam: bool = False

    @property
    def features(self) -> tuple[str, ...]:
        if self.loopback_seam:
            return (f"{self.package}/test-loopback",)
        return ()


def _subbinary(token: str) -> DevBinary:
    package = (
        f"{token}-cli"
        if token in _PACKAGES_NAMED_AFTER_THEIR_DIRECTORY
        else f"accelerator-{token}"
    )
    return DevBinary(
        f"accelerator-{token}",
        package=package,
        loopback_seam=token in _LOOPBACK_SEAMED,
    )


LAUNCHER = DevBinary("accelerator", package="accelerator", loopback_seam=True)

_SUBBINARY_TOKENS = tuple(
    token for token in DISPATCHED_SUBBINARIES if token != _SERVER
)
SUBBINARIES = tuple(_subbinary(token) for token in _SUBBINARY_TOKENS)

_SUBBINARY_BY_TOKEN = dict(zip(_SUBBINARY_TOKENS, SUBBINARIES, strict=True))

_DEV_BUILT = ("vcs", "work", "corpus", "research", "migrate")

SHIM = DevBinary("accelerator-verify", package="accelerator-verify")

DEV_BUILD: tuple[DevBinary, ...] = (
    LAUNCHER,
    *(_SUBBINARY_BY_TOKEN[token] for token in _DEV_BUILT),
    SHIM,
)

DEV_BUILD_NAMES = frozenset(binary.name for binary in DEV_BUILD)


def cargo_build_arguments(
    binaries: Iterable[DevBinary],
    manifest: Path = CLI_WORKSPACE_CARGO_TOML,
) -> tuple[str, ...]:
    binaries = tuple(binaries)
    features = [f for binary in binaries for f in binary.features]
    return (
        "cargo",
        "build",
        "--manifest-path",
        str(manifest),
        *(arg for binary in binaries for arg in ("--bin", binary.name)),
        *(("--features", ",".join(features)) if features else ()),
    )


def cargo_build_command(
    binaries: Iterable[DevBinary],
    manifest: Path = CLI_WORKSPACE_CARGO_TOML,
) -> str:
    return shlex.join(cargo_build_arguments(binaries, manifest))


def cargo_package_build_arguments(
    binary: DevBinary,
    manifest: Path = CLI_WORKSPACE_CARGO_TOML,
) -> tuple[str, ...]:
    return (
        "cargo",
        "build",
        "--manifest-path",
        str(manifest),
        "-p",
        binary.package,
    )
