"""The cli/ binaries the build system models.

From the model it selects the one debug build the test lanes and evals run.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from tasks.shared.cargo_command import CargoCommand
from tasks.shared.paths import CLI_WORKSPACE_CARGO_TOML, DISPATCHED_SUBBINARIES

# The server builds through build:server:dev, which needs its dev-frontend
# feature set rather than a plain debug build.
_SERVER = "visualiser"

_PACKAGES_NAMED_AFTER_THEIR_DIRECTORY = ("jira", "linear", "shortcut")

_LOOPBACK_MARKER_INFIXES = {
    "jira": "JIRA",
    "linear": "LINEAR",
    "research": "RESEARCH",
    "shortcut": "SHORTCUT",
}


@dataclass(frozen=True)
class DevBinary:
    name: str
    package: str
    loopback_marker_infix: str | None = None

    @property
    def loopback_seam(self) -> bool:
        return self.loopback_marker_infix is not None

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
        loopback_marker_infix=_LOOPBACK_MARKER_INFIXES.get(token),
    )


LAUNCHER = DevBinary(
    "accelerator", package="accelerator", loopback_marker_infix="LAUNCHER"
)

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


def dev_build_command(
    binaries: Iterable[DevBinary],
    manifest: Path = CLI_WORKSPACE_CARGO_TOML,
) -> CargoCommand:
    binaries = tuple(binaries)
    features = [f for binary in binaries for f in binary.features]
    return CargoCommand(
        ("build",),
        (
            *(arg for binary in binaries for arg in ("--bin", binary.name)),
            *(("--features", ",".join(features)) if features else ()),
        ),
        manifest=manifest,
    )


def package_build_command(
    binary: DevBinary,
    manifest: Path = CLI_WORKSPACE_CARGO_TOML,
) -> CargoCommand:
    return CargoCommand(("build",), ("-p", binary.package), manifest=manifest)
