"""Binaries built from `cli/` for a suite to run.

Cargo unlinks and re-hardlinks `cli/target/debug/<bin>` at the end of every
build, a no-op one included, so that path is intermittently absent whenever
anything else builds in the same workspace — which several suites and build
tasks do concurrently under a full `mise run`. A suite therefore never runs the
uplifted binary directly: it claims its own copy, which no later build can pull
out from under it.
"""

import os
import shutil
import subprocess
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path

import pytest

from tasks.shared.dev_builds import (
    DEV_BUILD,
    DEV_BUILD_NAMES,
    LAUNCHER,
    SHIM,
    cargo_build_arguments,
    cargo_package_build_arguments,
)
from tests.support.tools import require

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI_TARGET_DIR = REPO_ROOT / "cli/target"

# How long a claim keeps retrying while cargo's uplift path is absent. The gap
# between the unlink and the re-link is milliseconds; anything approaching this
# bound means the binary was never built at all.
CLAIM_TIMEOUT_SECONDS = 5.0

# Every claimed binary lives here for the life of the process, out of reach of
# any concurrent cargo invocation.
_ARTEFACTS = tempfile.TemporaryDirectory(prefix="accelerator-artefacts-")
_CLAIMED: dict[str, Path] = {}


def claim_artefact(built: Path, claimed_name: str | None = None) -> Path:
    """Copy a freshly built binary out of cargo's uplift path.

    Only the `open` has to land while the link is live, so a source that has
    vanished into the re-link window is retried rather than fatal.
    """
    claimed = Path(_ARTEFACTS.name) / (claimed_name or built.name)
    deadline = time.monotonic() + CLAIM_TIMEOUT_SECONDS
    while True:
        try:
            shutil.copy2(built, claimed)
        except FileNotFoundError:
            if time.monotonic() >= deadline:
                pytest.fail(f"not built: {built}")
            time.sleep(0.05)
            continue
        return claimed


def claim_task_built(binary: str) -> Path:
    """Claim a binary that build:cli:dev produced before the suite ran.

    Claimed under its own name, because `build_launcher()` memoises its claim
    of `accelerator`: a second copy landing on that path would swap the binary
    under every module already holding it.
    """
    if binary not in DEV_BUILD_NAMES:
        pytest.fail(
            f"{binary} is not in the dev build; add its token to _DEV_BUILT "
            "in tasks/shared/dev_builds.py"
        )
    return claim_artefact(
        CLI_TARGET_DIR / "debug" / binary, f"task-built-{binary}"
    )


def _cargo_build(arguments: Sequence[str], binary: str) -> Path:
    if binary in _CLAIMED:
        return _CLAIMED[binary]
    require("cargo")
    subprocess.run(
        [*arguments, "--quiet"],
        check=True,
        capture_output=True,
        text=True,
    )
    claimed = claim_artefact(CLI_TARGET_DIR / "debug" / binary)
    if not os.access(claimed, os.X_OK):
        pytest.fail(f"not executable: {claimed}")
    _CLAIMED[binary] = claimed
    return claimed


def build_shim() -> Path:
    """Build and return the real `accelerator-verify` shim from `cli/`.

    Builds the shim's package alone, so a suite without the build:cli:dev
    edge does not compile the whole dev build for it.
    """
    return _cargo_build(cargo_package_build_arguments(SHIM), SHIM.name)


def build_launcher() -> Path:
    """Build and return the real launcher from `cli/`.

    Runs `build:cli:dev`'s exact command, so after a mise build it rebuilds
    nothing. A narrower selection would re-resolve the launcher's build
    script and relink it. Built here as well as behind that edge, so a suite
    still runs standalone under a bare `uv run pytest`.
    """
    return _cargo_build(cargo_build_arguments(DEV_BUILD), LAUNCHER.name)
