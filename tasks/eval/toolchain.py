"""The working tree's debug CLI builds, as the evals run and judge them."""

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from invoke.exceptions import Exit

from tasks.shared.dev_binary_claims import cargo_output_path
from tasks.shared.dev_builds import LAUNCHER, SUBBINARIES

DEV_LAUNCHER_MARKER = ".accelerator-dev-launcher"
DEV_LAUNCHER_REMINDER = (
    f"When you have finished running evals, rm {DEV_LAUNCHER_MARKER} "
    "(mise run fails while it exists)."
)


def _subbinary(name: str) -> str:
    return next(binary.name for binary in SUBBINARIES if binary.name == name)


@dataclass(frozen=True)
class Toolchain:
    plugin_root: Path
    bootstrap: Path
    launcher: Path
    corpus: Path
    research: Path
    vcs: Path
    migrate: Path

    @classmethod
    def resolved(
        cls, plugin_root: Path, resolve: Callable[[str], Path]
    ) -> Toolchain:
        return cls(
            plugin_root=plugin_root,
            bootstrap=plugin_root / "bin" / LAUNCHER.name,
            launcher=resolve(LAUNCHER.name),
            corpus=resolve(_subbinary("accelerator-corpus")),
            research=resolve(_subbinary("accelerator-research")),
            vcs=resolve(_subbinary("accelerator-vcs")),
            migrate=resolve(_subbinary("accelerator-migrate")),
        )

    @classmethod
    def debug(cls, root: Path) -> Toolchain:
        return cls.resolved(
            root, lambda binary: cargo_output_path(binary, root / "cli/target")
        )

    def session_env(self) -> dict[str, str]:
        """Return this environment, resolving ``accelerator`` to these builds.

        An ``ACCELERATOR_*_BIN`` override already set is replaced, unlike
        ``accelerator_env``: an eval exists to judge the working tree's builds.
        This checkout's bootstrap leads ``PATH``, since a skill's commands
        resolve ``accelerator`` there and an installed launcher earlier on it
        would run a released CLI instead.
        """
        inherited = os.environ.get("PATH", "")
        return os.environ | {
            "PATH": os.pathsep.join(
                filter(None, [str(self.bootstrap.parent), inherited])
            ),
            "ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER": "1",
            "ACCELERATOR_LAUNCHER_BIN": str(self.launcher),
            "ACCELERATOR_CORPUS_BIN": str(self.corpus),
            "ACCELERATOR_RESEARCH_BIN": str(self.research),
            "ACCELERATOR_VCS_BIN": str(self.vcs),
            "ACCELERATOR_MIGRATE_BIN": str(self.migrate),
        }


def require_dev_launcher_marker(root: Path) -> None:
    """Refuse unless the operator has marked ``root`` as a dev launcher.

    The marker is the operator's consent to unverified binaries, so this
    never creates or removes it.
    """
    if (root / DEV_LAUNCHER_MARKER).exists():
        return
    raise Exit(
        "The eval runs this checkout's unverified CLI builds, which the "
        f"launcher allows only beside a {DEV_LAUNCHER_MARKER} marker. Run "
        f"touch {DEV_LAUNCHER_MARKER} to allow them, then "
        f"rm {DEV_LAUNCHER_MARKER} when you have finished running evals; "
        "CONTRIBUTING.md describes the dev launcher.",
        code=1,
    )
