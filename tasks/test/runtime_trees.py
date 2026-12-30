"""Where the design-automation lane gets the runtime it tests."""

import os
import shlex
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from invoke import Context, Exit

from tasks.shared.paths import CLI_TARGET_DIR
from tasks.shared.vendor.assemble import Artifact

from .helpers import accelerator_env

_ARTIFACTS: tuple[Artifact, ...] = ("driver", "browser")

# The launcher's default cache root is the plugin's own bin/, which the
# entrypoint suite running beside this lane asserts nothing writes into.
_LAUNCHER_CACHE = CLI_TARGET_DIR / "design-automation-cache"


@dataclass(frozen=True, slots=True)
class RuntimeTrees:
    driver: Path
    browser: Path

    @classmethod
    def exported(cls, environment: Mapping[str, str]) -> RuntimeTrees | None:
        driver, browser = (
            environment.get(_variable(artifact), "") for artifact in _ARTIFACTS
        )
        if not (driver and browser):
            return None
        trees = cls(Path(driver), Path(browser))
        return trees if trees.exist() else None

    def exist(self) -> bool:
        return self.driver.is_dir() and self.browser.is_dir()

    def environment(self) -> dict[str, str]:
        return {
            _variable("driver"): str(self.driver),
            _variable("browser"): str(self.browser),
        }


def _variable(artifact: Artifact) -> str:
    return f"ACCELERATOR_TREE_{artifact.upper()}"


@contextmanager
def available_runtime_trees(context: Context) -> Iterator[RuntimeTrees]:
    """Yield the trees to test, or refuse the lane; never skip."""
    if exported := RuntimeTrees.exported(os.environ):
        yield exported
        return
    yield _ensured_by_the_launcher(context)


def _ensured_by_the_launcher(context: Context) -> RuntimeTrees:
    launcher_env = {
        **accelerator_env(),
        "ACCELERATOR_CACHE_DIR": str(_LAUNCHER_CACHE),
    }
    ensured = context.run(
        f"{shlex.quote(launcher_env['ACCELERATOR_BIN'])} cache ensure "
        + " ".join(_ARTIFACTS),
        warn=True,
        hide=True,
        env=launcher_env,
    )
    if ensured.exited != 0:
        raise _unavailable(f"The launcher said:\n  {ensured.stderr.strip()}")
    return _reported_trees(ensured.stdout)


def _reported_trees(launcher_stdout: str) -> RuntimeTrees:
    reported = {
        fields[0]: Path(fields[1])
        for line in launcher_stdout.splitlines()
        if len(fields := line.split("\t")) >= 2
    }
    for artifact in _ARTIFACTS:
        if artifact not in reported or not reported[artifact].is_dir():
            raise _unavailable(f"The launcher reported no {artifact} tree.")
    return RuntimeTrees(reported["driver"], reported["browser"])


def _unavailable(reason: str) -> Exit:
    return Exit(
        "the vendored Playwright runtime is not available.\n"
        f"{reason}\n"
        "Fix the cause, then re-run "
        "`mise run test:integration:design-automation`. This lane fails "
        "rather than skipping: a skipped runtime suite is indistinguishable "
        "from a passing one.",
        code=1,
    )
