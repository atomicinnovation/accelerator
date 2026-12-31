"""Where the design-automation lane gets the runtime it tests."""

import json
import os
import shlex
import subprocess
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import httpx
from invoke import Context, Exit

from tasks.shared.paths import (
    CLI_TARGET_DIR,
    PINS_TOML,
    tree_artifact_asset_path,
)
from tasks.shared.targets import Platform, host_platform
from tasks.shared.vendor import platform_archives
from tasks.shared.vendor.assemble import (
    Artifact,
    assert_matches_pin,
    extract_tar,
)
from tasks.shared.vendor.browsers import UnpinnedRevisionError

from .helpers import accelerator_env

_ARTIFACTS: tuple[Artifact, ...] = ("driver", "browser")

# The launcher's default cache root is the plugin's own bin/, which the
# entrypoint suite running beside this lane asserts nothing writes into.
LAUNCHER_CACHE = CLI_TARGET_DIR / "design-automation-cache"
BUILT_ARCHIVES = CLI_TARGET_DIR / "design-automation-archives"

_DIGEST_MISMATCH = "digest-mismatch"
_BUILD_FAILURES = (
    ValueError,
    OSError,
    httpx.HTTPError,
    UnpinnedRevisionError,
    subprocess.SubprocessError,
)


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


@dataclass(frozen=True, slots=True)
class BuiltArchives:
    """Archives this lane built, usable only while they equal their pins."""

    directory: Path
    platform: Platform
    pins: Path

    def equal_their_pins(self) -> bool:
        try:
            self._refuse_unpinned(self.directory)
        except FileNotFoundError:
            return False
        except ValueError as difference:
            _say(f"kept archives not used: {difference}")
            return False
        return True

    def build(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        with _working_directory() as work:
            platform_archives.verify_inputs(
                self.platform, work / "inputs", pins=self.pins
            )
            platform_archives.assemble_archives(
                self.platform,
                inputs=work / "inputs",
                staging=work / "staging",
                archives=work / "archives",
                pins=self.pins,
            )
            self._refuse_unpinned(work / "archives")
            for artifact in _ARTIFACTS:
                built = self._archive(artifact, work / "archives")
                built.replace(self._archive(artifact, self.directory))

    @contextmanager
    def unpacked(self) -> Iterator[RuntimeTrees]:
        with _working_directory() as work:
            trees = RuntimeTrees(work / "driver", work / "browser")
            extract_tar(self._archive("driver", self.directory), trees.driver)
            extract_tar(self._archive("browser", self.directory), trees.browser)
            yield trees

    def _archive(self, artifact: Artifact, directory: Path) -> Path:
        return tree_artifact_asset_path(artifact, self.platform, directory)

    def _refuse_unpinned(self, directory: Path) -> None:
        for artifact in _ARTIFACTS:
            assert_matches_pin(
                self._archive(artifact, directory),
                artifact=artifact,
                platform=self.platform,
                pins_path=self.pins,
            )


@contextmanager
def _working_directory() -> Iterator[Path]:
    CLI_TARGET_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="design-automation-work-", dir=CLI_TARGET_DIR
    ) as work:
        yield Path(work)


@dataclass(frozen=True, slots=True)
class LauncherRefusal:
    stderr: str

    @property
    def cause(self) -> str | None:
        for line in self.stderr.splitlines():
            try:
                envelope = json.loads(line)
            except ValueError:
                continue
            if isinstance(envelope, dict) and "cause" in envelope:
                return str(envelope["cause"])
        return None


@contextmanager
def available_runtime_trees(context: Context) -> Iterator[RuntimeTrees]:
    """Yield the trees to test, or refuse the lane; never skip."""
    if exported := RuntimeTrees.exported(os.environ):
        _announce(
            f"the folders in {_variable('driver')} and "
            f"{_variable('browser')}, not compared with the pins"
        )
        yield exported
        return
    archives = BuiltArchives(BUILT_ARCHIVES, host_platform(), PINS_TOML)
    if archives.equal_their_pins():
        _announce("archives that an earlier run of this lane built")
    else:
        ensured = _ensured_by_the_launcher(context)
        if isinstance(ensured, RuntimeTrees):
            _announce("the launcher's trees")
            yield ensured
            return
        _build_unless_refused_for_another_cause(archives, ensured)
    with archives.unpacked() as trees:
        yield trees


def _build_unless_refused_for_another_cause(
    archives: BuiltArchives, refusal: LauncherRefusal
) -> None:
    if refusal.cause != _DIGEST_MISMATCH:
        raise _unavailable(f"The launcher said:\n  {refusal.stderr.strip()}")
    _say(f"the launcher said: {refusal.stderr.strip()}")
    _announce("archives built now from the publishers' files")
    try:
        archives.build()
    except _BUILD_FAILURES as error:
        raise _unavailable(
            f"The lane's own build was refused:\n  {_described(error)}"
        ) from error


def _described(failure: Exception) -> str:
    return f"{type(failure).__name__}: {failure}{_address_requested(failure)}"


def _address_requested(failure: Exception) -> str:
    if not isinstance(failure, httpx.RequestError):
        return ""
    try:
        return f" ({failure.request.url})"
    except RuntimeError:
        return ""


def _announce(source: str) -> None:
    _say(f"runtime from {source}")


def _say(message: str) -> None:
    print(f"design-automation: {message}", flush=True)


def _ensured_by_the_launcher(
    context: Context,
) -> RuntimeTrees | LauncherRefusal:
    launcher_env = {
        **accelerator_env(),
        "ACCELERATOR_CACHE_DIR": str(LAUNCHER_CACHE),
    }
    ensured = context.run(
        f"{shlex.quote(launcher_env['ACCELERATOR_BIN'])} cache ensure "
        + " ".join(_ARTIFACTS),
        warn=True,
        hide=True,
        env=launcher_env,
    )
    if ensured.exited != 0:
        return LauncherRefusal(ensured.stderr)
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
