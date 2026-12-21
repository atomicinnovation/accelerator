"""Claimed copies of the binaries build:cli:dev leaves in cargo's output path.

Cargo unlinks and re-hardlinks `cli/target/debug/<bin>` at the end of every
build, a no-op one included, so that path is intermittently absent whenever
anything else builds in the same workspace. A test lane therefore never runs
the uplifted binary directly: it claims its own copy, which no later build can
pull out from under it. The operator-run evals still read the uplifted path
through `Toolchain.debug`.
"""

import dataclasses
import hashlib
import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from invoke import Exit

from tasks.shared.clock import Clock
from tasks.shared.dev_builds import DEV_BUILD_NAMES
from tasks.shared.paths import CLI_TARGET_DIR

# The gap between the unlink and the re-link is milliseconds; anything
# approaching this bound means the binary was never built at all.
CLAIM_TIMEOUT_SECONDS = 5.0
_RETRY_INTERVAL_SECONDS = 0.05
_REAL_TIME = Clock()


@dataclasses.dataclass(frozen=True)
class Provenance:
    built: Path
    digest: str


_PROVENANCE: dict[Path, Provenance] = {}


class ClaimRefusedError(Exception):
    pass


class NotBuiltError(ClaimRefusedError):
    def __init__(self, built: Path) -> None:
        super().__init__(f"not built: {built}")


class NotInDevBuildError(ClaimRefusedError):
    def __init__(self, binary: str) -> None:
        super().__init__(
            f"{binary} is not in the dev build; add its token to _DEV_BUILT "
            "in tasks/shared/dev_builds.py"
        )


def cargo_output_path(binary: str, target_dir: Path = CLI_TARGET_DIR) -> Path:
    return target_dir / "debug" / binary


def require_dev_build(binary: str) -> None:
    if binary not in DEV_BUILD_NAMES:
        raise NotInDevBuildError(binary)


def copy_through_uplift_gap(
    built: Path,
    claimed: Path,
    *,
    timeout: float = CLAIM_TIMEOUT_SECONDS,
    clock: Clock = _REAL_TIME,
) -> Path:
    deadline = clock.now() + timeout
    while True:
        try:
            shutil.copy2(built, claimed)
        except FileNotFoundError:
            if clock.now() >= deadline:
                raise NotBuiltError(built) from None
            clock.sleep(_RETRY_INTERVAL_SECONDS)
            continue
        _PROVENANCE[claimed] = Provenance(built, digest_of(claimed))
        return claimed


def provenance_of(claimed: Path) -> Provenance | None:
    return _PROVENANCE.get(claimed)


def digest_of(path: Path) -> str:
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


class ClaimedBinaries:
    """Dev-build binaries claimed once each and kept for the process's life."""

    def __init__(self, prefix: str) -> None:
        self._prefix = prefix
        self._store: tempfile.TemporaryDirectory[str] | None = None
        self._claimed: dict[Path, Path] = {}

    def claim(self, binary: str, *, target_dir: Path, timeout: float) -> Path:
        require_dev_build(binary)
        return self.claim_built(
            cargo_output_path(binary, target_dir), timeout=timeout
        )

    def claim_built(self, built: Path, *, timeout: float) -> Path:
        if built not in self._claimed:
            self._claimed[built] = copy_through_uplift_gap(
                built, self._fresh_directory() / built.name, timeout=timeout
            )
        return self._claimed[built]

    def _fresh_directory(self) -> Path:
        if self._store is None:
            self._store = tempfile.TemporaryDirectory(prefix=self._prefix)
        return Path(tempfile.mkdtemp(dir=self._store.name))


def overridden_or_claimed(
    binary: str, *, override: str, claim: Callable[[str], Path]
) -> str:
    if override in os.environ:
        return os.environ[override]
    return str(claim(binary))


_TASK_CLAIMS = ClaimedBinaries("accelerator-task-claims-")


def claim_or_exit(
    binary: str,
    *,
    target_dir: Path = CLI_TARGET_DIR,
    timeout: float = CLAIM_TIMEOUT_SECONDS,
) -> Path:
    try:
        return _TASK_CLAIMS.claim(
            binary, target_dir=target_dir, timeout=timeout
        )
    except ClaimRefusedError as refused:
        raise Exit(str(refused), code=1) from refused
