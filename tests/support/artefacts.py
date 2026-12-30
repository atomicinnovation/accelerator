"""Binaries built from `cli/` for a suite to run, claimed out of cargo's
output path as `tasks.shared.dev_binary_claims` describes.
"""

import os
import subprocess
from pathlib import Path

import pytest

from tasks.shared.cargo_command import CargoCommand
from tasks.shared.dev_binary_claims import (
    CLAIM_TIMEOUT_SECONDS,
    ClaimedBinaries,
    ClaimRefusedError,
    NotBuiltError,
    cargo_output_path,
    overridden_or_claimed,
)
from tasks.shared.dev_builds import (
    DEV_BUILD,
    LAUNCHER,
    SHIM,
    dev_build_command,
    package_build_command,
)
from tasks.shared.paths import CLI_TARGET_DIR
from tests.support.tools import require

_ARTEFACTS = ClaimedBinaries("accelerator-artefacts-")
_CLAIMED: dict[str, Path] = {}
_TASK_BUILT = ClaimedBinaries("accelerator-task-built-")


def claim_artefact(
    built: Path, *, timeout: float = CLAIM_TIMEOUT_SECONDS
) -> Path:
    try:
        return _ARTEFACTS.claim_built(built, timeout=timeout)
    except NotBuiltError as error:
        pytest.fail(str(error))


def claim_task_built(
    binary: str,
    *,
    target_dir: Path = CLI_TARGET_DIR,
    timeout: float = CLAIM_TIMEOUT_SECONDS,
) -> Path:
    """Claim a binary that build:cli:dev produced before the suite ran."""
    try:
        return _TASK_BUILT.claim(binary, target_dir=target_dir, timeout=timeout)
    except ClaimRefusedError as refused:
        pytest.fail(str(refused))


def overridden_or_task_built(binary: str, *, override: str) -> Path:
    return Path(
        overridden_or_claimed(binary, override=override, claim=claim_task_built)
    )


def research_guard() -> Path:
    return overridden_or_task_built(
        "accelerator-research", override="ACCELERATOR_RESEARCH_BIN"
    )


def _cargo_build(command: CargoCommand, binary: str) -> Path:
    if binary in _CLAIMED:
        return _CLAIMED[binary]
    require("cargo")
    subprocess.run(
        [*command.argv(), "--quiet"],
        check=True,
        capture_output=True,
        text=True,
    )
    claimed = claim_artefact(cargo_output_path(binary))
    if not os.access(claimed, os.X_OK):
        pytest.fail(f"not executable: {claimed}")
    _CLAIMED[binary] = claimed
    return claimed


def build_shim() -> Path:
    """Build and return the real `accelerator-verify` shim from `cli/`.

    Builds the shim's package alone, so a suite without the build:cli:dev
    edge does not compile the whole dev build for it.
    """
    return _cargo_build(package_build_command(SHIM), SHIM.name)


def build_launcher() -> Path:
    """Build and return the real launcher from `cli/`.

    Runs `build:cli:dev`'s exact command, so after a mise build it rebuilds
    nothing. A narrower selection would re-resolve the launcher's build
    script and relink it. Built here as well as behind that edge, so a suite
    still runs standalone under a bare `uv run --frozen pytest`.
    """
    return _cargo_build(dev_build_command(DEV_BUILD), LAUNCHER.name)
