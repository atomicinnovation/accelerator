"""The `measure` namespace: latency, size, build and CI timing measurements.

`measure:warm-dispatch` times the dispatched `vcs guard` (`G`) against the
shell guard it replaced (`B`), recovered from history, and classifies the six
cells C1-C6. `measure:build` times the default build, or each isolated task,
from a chosen cache state, and `measure:compare-builds` compares two of its
records. `measure:ci-run` reads a GitHub Actions run attempt into a saved
copy and its record, `measure:compare-ci` compares a baseline and a
candidate set of runs under the decision rule,
`measure:check-ci-accuracy` checks the tool against the reference runs,
`measure:baseline-inventory` regenerates the baseline inventory, and
`measure:check-coverage` checks a set of runs still covers it.

Prerequisites and the reason the namespace sits outside the aggregate `check`
are in `tasks/README.md`'s `### The measure namespace`.
"""

from __future__ import annotations

import json
import os
import platform
import random
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import asdict, dataclass, field
from enum import StrEnum, unique
from functools import partial
from pathlib import Path
from types import TracebackType
from typing import Protocol, Self

from invoke import Context, Exit, task

from tasks.ci_experiment.calibration_runs import (
    CalibrationRuns,
    live_calibration_ports,
    local_attempt_history,
    offline_calibration_runs,
)
from tasks.ci_experiment.calibration_runs import (
    calibration_runs as experiment_calibration_runs,
)
from tasks.ci_experiment.refusals import ExperimentRefusedError
from tasks.shared.baseline_coverage import wiring as baseline_coverage_wiring
from tasks.shared.baseline_coverage.coverage import (
    CoverageSources,
    UnreadRun,
    judge_coverage,
)
from tasks.shared.baseline_coverage.coverage_document import (
    coverage_document,
    coverage_document_text,
)
from tasks.shared.baseline_coverage.coverage_report import coverage_report
from tasks.shared.baseline_coverage.errors import NoRunsNamedError
from tasks.shared.baseline_coverage.experiment_ledger import (
    read_experiment_ledger,
)
from tasks.shared.baseline_coverage.gate_changes import LEDGER_FILE_NAME
from tasks.shared.baseline_coverage.named_commits import (
    NamedCommit,
    OrdinaryChange,
    named_commit,
)
from tasks.shared.baseline_inventory import (
    wiring as baseline_inventory_wiring,
)
from tasks.shared.baseline_inventory.choices import CHOICES_FILE_NAME
from tasks.shared.baseline_inventory.regeneration import (
    InventorySources,
    check_inventory_files,
    inventory_files,
    write_inventory_files,
)
from tasks.shared.build_measurement.cache_states import BuildCacheState
from tasks.shared.build_measurement.comparison import compare_records
from tasks.shared.build_measurement.comparison_report import comparison_report
from tasks.shared.build_measurement.duration_logs import timed_runs
from tasks.shared.build_measurement.errors import MeasurementRefusedError
from tasks.shared.build_measurement.locations import RUN_DIRECTORY_ROOT
from tasks.shared.build_measurement.measured_build import HostSettings
from tasks.shared.build_measurement.record import (
    read_record,
    write_measured_build,
)
from tasks.shared.build_measurement.reports import summary_report
from tasks.shared.build_measurement.session import BuildPorts, measure_build
from tasks.shared.build_measurement.settings import BuildSettings
from tasks.shared.build_measurement.test_durations import (
    Charge,
    DurationFigures,
    duration_report,
    parse_served_by,
)
from tasks.shared.build_measurement.wiring import real_ports
from tasks.shared.ci_timing import wiring as ci_timing_wiring
from tasks.shared.ci_timing.accuracy import (
    REFERENCE_FIGURES_FILE,
    evaluate,
    load_reference_figures,
    runs_read_by,
)
from tasks.shared.ci_timing.accuracy_report import accuracy_report
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    BaselineInventory,
    read_inventory,
)
from tasks.shared.ci_timing.calibration_file import (
    RUNNER_SPEED_CALIBRATION_FILE,
    load_calibration_file,
    write_calibration_entry,
)
from tasks.shared.ci_timing.calibration_report import (
    RunRead,
    calibration_report,
    nothing_written_line,
    would_write_line,
    written_line,
)
from tasks.shared.ci_timing.comparison import (
    Arm as ComparisonArm,
)
from tasks.shared.ci_timing.comparison import (
    compare_arms,
    comparison_text,
)
from tasks.shared.ci_timing.comparison_pooled import compare_arms_pooled
from tasks.shared.ci_timing.comparison_report import arm_comparison_report
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import CiTimingRefusedError
from tasks.shared.ci_timing.failures import (
    SIGNATURES_FILE,
    Signatures,
    load_signatures,
)
from tasks.shared.ci_timing.figures import (
    FIGURE_UNDER_TEST_FORMS,
    FigureUnderTest,
)
from tasks.shared.ci_timing.locations import (
    CI_COPIES_ROOT,
    default_record_path,
)
from tasks.shared.ci_timing.read_path import (
    record_for,
    run_under_its_workflow_for,
)
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    Reading,
    Reported,
    write_record,
)
from tasks.shared.ci_timing.release_estimate import (
    estimate_release as estimate_release_time,
)
from tasks.shared.ci_timing.release_estimate_report import (
    release_estimate_report,
)
from tasks.shared.ci_timing.release_step_allowances import (
    RELEASE_STEP_ALLOWANCES_FILE,
    MeasurementCitation,
    load_release_step_allowances,
)
from tasks.shared.ci_timing.run_reference import RunAddress, RunReference
from tasks.shared.ci_timing.set_aside import SetAsideJobs, job_ids_from
from tasks.shared.ci_timing.speed_calibration import (
    SPEED_GROUPING_TASK,
    calibrate,
    calibration_repetitions,
    entry_of,
)
from tasks.shared.ci_timing.speed_classes import classification_for
from tasks.shared.ci_timing.stratum import Stratum
from tasks.shared.ci_timing.transport import CountingTransport
from tasks.shared.ci_timing.unreadable_run import UnreadableRun
from tasks.shared.ci_timing.workflow import read_workflow_file
from tasks.shared.diagnostics import (
    DiagnosticRunner,
    ambient_diagnostic_runner,
    raw_diagnostic_runner,
)
from tasks.shared.measurement import (
    ArtefactState,
    Branch,
    Calibration,
    CellKind,
    CellOutcome,
    CpuProbes,
    Decision,
    Interval,
    PlatformEntry,
    Summary,
    Validity,
    Variant,
    accelerator_override_keys,
    budget_exhausted,
    ceiling_directories,
    classify,
    closure_verdict,
    dirname_spawn_count,
    drift_band_from_permutation,
    drift_significance,
    drift_statistic,
    drift_verdict,
    expected_decision,
    generate_schedule,
    log_appended_lines,
    median,
    median_of_ratios,
    outlier_trip,
    paired_ratio_interval,
    percentile,
    pilot_sizing,
    platform_constants,
    power_state,
    ratio_of_medians,
    residual_verdict,
    resolve_cpu_count,
    resolve_platform_key,
    retry_budget,
    subtract_floor,
    summarise,
    thirds,
    tmp_containment,
    unchanged_artefacts,
    unconfirmed_calibration_fields,
    unpaired_interval,
    unpaired_ratio_interval,
    validate_dispatch,
    validate_sample,
)
from tasks.shared.paths import (
    CLI_TARGET_DIR,
    CLI_WORKSPACE_CARGO_TOML,
    MEASURE_SCRATCH_DIRNAME,
    MEASUREMENTS_RELATIVE,
    REPO_ROOT,
)
from tasks.shared.repository import RepositoryKind, repository_kind
from tasks.shared.signals import unwinding_signals

# The criterion constants, held in lockstep with `tasks/README.md`'s
# "Criterion constants" section, bidirectionally: every constant appears there
# and every number there resolves to a name here.
RESAMPLES = 10000
CONFIDENCE = 0.95
RATIO_THRESHOLD = 1.4
MEDIAN_TARGET_MS = 1.0
P90_TARGET_MS = 2.0
RATIO_TARGET = 0.0036
RATIO_ESCALATION_TARGET = 0.0018
# Recorded alongside the derived band so a record states both verdicts. Its
# false-positive rate was an unstated ~11%.
SUPERSEDED_DRIFT_BAND = 0.005
# A constant cannot serve: the null narrows with the sample size, so one number
# is too tight at large n and too loose at small n.
DRIFT_QUANTILE = 0.95
DRIFT_PERMUTATIONS = 2000
BLOCK_A_PAIRS = 1700
BLOCK_B_SAMPLES = 900
BLOCK_A_MAX_PAIRS = 6900
BLOCK_B_MAX_SAMPLES = 3600
PILOT_PAIRS = 200
PILOT_SAMPLES = 200
SEGMENT_SAMPLES = 100
WALL_CLOCK_BUDGET_S = 2100.0
FLOOR_RETRY_CAP = 3
SEED = 20260813
SMOKE_N = 2
REHEARSAL_N = 8
# Not gate constants: these set how precisely a figure is known, not what it
# is judged against.
FLOOR_SAMPLES = 50
TERM_SAMPLES = 200

# Comparing against a published value detects a key substituted *before* the
# session; recording the digest detects one *during*.
RELEASE_KEY_SHA256 = (
    "0f3fe9a91ab6869ce36209691e06c722259e5754f2228b1539ef566b00f6fb2e"
)

# The commit id is recorded as well as the revset: a short hex prefix can be a
# jj *change* id, and a plain git clone has no `.jj` to resolve a revset.
BASELINE_REVSET = "cf42441e2aad-"
BASELINE_COMMIT = "2cfbf81e2e7b4934e868bd42c69374c335b05317"

STDIN_ENVELOPE = json.dumps(
    {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": "git status"},
    }
)

# `bash` and `shasum` are `None` because the calibrating session did not record
# them. Asserting a value nobody measured would report agreement with a figure
# that does not exist, so their absence demotes this key to uncalibrated context
# until a session records them.
_DARWIN_CALIBRATION = Calibration(
    session="0205",
    chip="Apple M4 Max",
    bash=None,
    shasum=None,
)

PLATFORM_TABLE: dict[tuple[str, str], PlatformEntry] = {
    ("Darwin", "arm64"): PlatformEntry(
        key="darwin-arm64",
        # The union of both variants' spawns plus the two floor binaries,
        # derived rather than transcribed: a missing tool exits 0 under
        # `--fail-safe`, which records a spuriously low latency instead of
        # failing. A test re-derives this set from the scripts themselves.
        path_tools=(
            "awk",
            "bash",
            "cat",
            "chmod",
            "cp",
            "curl",
            "date",
            "dirname",
            "git",
            "grep",
            "head",
            "jj",
            "jq",
            "kill",
            "mkdir",
            "mv",
            "readlink",
            "realpath",
            "rm",
            "rmdir",
            "sed",
            "sha256sum",
            "shasum",
            "sleep",
            "timeout",
            "true",
            "uname",
            "wget",
        ),
        power_probes=(
            ["pmset", "-g", "ps"],
            ["pmset", "-g", "therm"],
            ["pmset", "-g", "live"],
        ),
        median_ceiling_fast_ms=50.0,
        p90_ceiling_fast_ms=60.0,
        median_ceiling_fallback_ms=70.0,
        p90_ceiling_fallback_ms=80.0,
        bash_floor_ms=7.8,
        true_floor_ms=1.95,
        reference_bash="/bin/bash 3.2.57(1)-release",
        calibration=_DARWIN_CALIBRATION,
    ),
    ("Linux", "aarch64"): PlatformEntry(
        key="linux-arm64",
        path_tools=(
            "awk",
            "bash",
            "cat",
            "chmod",
            "cp",
            "curl",
            "date",
            "dirname",
            "git",
            "grep",
            "head",
            "jj",
            "jq",
            "kill",
            "mkdir",
            "mv",
            "readlink",
            "realpath",
            "rm",
            "rmdir",
            "sed",
            "sha256sum",
            "shasum",
            "sleep",
            "timeout",
            "true",
            "uname",
            "wget",
        ),
        power_probes=(
            ["cat", "/sys/class/power_supply/AC/online"],
            [
                "head",
                "-n1",
                "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor",
            ],
            ["grep", "-h", "", "/sys/class/power_supply/BAT0/status"],
        ),
        median_ceiling_fast_ms=40.0,
        p90_ceiling_fast_ms=50.0,
        median_ceiling_fallback_ms=50.0,
        p90_ceiling_fallback_ms=60.0,
        bash_floor_ms=0.78,
        true_floor_ms=0.45,
        reference_bash=(
            "GNU bash, version 5.2.21(1)-release (aarch64-unknown-linux-gnu)"
        ),
        calibration=Calibration(
            session="0217",
            chip="-",
            bash=(
                "GNU bash, version 5.2.21(1)-release "
                "(aarch64-unknown-linux-gnu)"
            ),
            shasum="6.04",
            libc="musl",
        ),
        ratio_threshold_override=3.5,
        ratio_target_override=0.013,
    ),
}

# The two farms differ solely in whether the fast backend's link is present.
_CACHED_ENTRY_PREFIXES = (
    "accelerator-launcher-",
    "accelerator-verify-",
    "vcs-",
)

SHA256_HEX_LENGTH = 64
FAST_BACKEND = "sha256sum"
FALLBACK_BACKEND = "shasum"
FALLBACK_ABSENT_REASON = "no fallback digest backend on this host"


def criterion_constants() -> dict[str, float]:
    """Every pre-registered number a run is judged by, by name."""
    constants: dict[str, float] = {
        "RESAMPLES": RESAMPLES,
        "CONFIDENCE": CONFIDENCE,
        "RATIO_THRESHOLD": RATIO_THRESHOLD,
        "MEDIAN_TARGET_MS": MEDIAN_TARGET_MS,
        "P90_TARGET_MS": P90_TARGET_MS,
        "RATIO_TARGET": RATIO_TARGET,
        "RATIO_ESCALATION_TARGET": RATIO_ESCALATION_TARGET,
        "SUPERSEDED_DRIFT_BAND": SUPERSEDED_DRIFT_BAND,
        "DRIFT_QUANTILE": DRIFT_QUANTILE,
        "DRIFT_PERMUTATIONS": DRIFT_PERMUTATIONS,
        "BLOCK_A_PAIRS": BLOCK_A_PAIRS,
        "BLOCK_B_SAMPLES": BLOCK_B_SAMPLES,
        "BLOCK_A_MAX_PAIRS": BLOCK_A_MAX_PAIRS,
        "BLOCK_B_MAX_SAMPLES": BLOCK_B_MAX_SAMPLES,
        "PILOT_PAIRS": PILOT_PAIRS,
        "PILOT_SAMPLES": PILOT_SAMPLES,
        "SEGMENT_SAMPLES": SEGMENT_SAMPLES,
        "WALL_CLOCK_BUDGET_S": WALL_CLOCK_BUDGET_S,
        "FLOOR_RETRY_CAP": FLOOR_RETRY_CAP,
    }
    for _key, entry in sorted(PLATFORM_TABLE.items()):
        prefix = entry.key
        constants[f"{prefix}.median_ceiling_fast_ms"] = (
            entry.median_ceiling_fast_ms
        )
        constants[f"{prefix}.p90_ceiling_fast_ms"] = entry.p90_ceiling_fast_ms
        constants[f"{prefix}.median_ceiling_fallback_ms"] = (
            entry.median_ceiling_fallback_ms
        )
        constants[f"{prefix}.p90_ceiling_fallback_ms"] = (
            entry.p90_ceiling_fallback_ms
        )
        constants[f"{prefix}.bash_floor_ms"] = entry.bash_floor_ms
        constants[f"{prefix}.true_floor_ms"] = entry.true_floor_ms
        if entry.ratio_threshold_override is not None:
            constants[f"{prefix}.ratio_threshold"] = (
                entry.ratio_threshold_override
            )
        if entry.ratio_target_override is not None:
            constants[f"{prefix}.ratio_target"] = entry.ratio_target_override
    return constants


@unique
class ArtefactKind(StrEnum):
    """Every throwaway the harness creates.

    Teardown drives from this enumeration rather than a directory listing, so
    exhaustiveness does not depend on where the artefacts live.
    """

    SCRATCH_TREE = "scratch-tree"
    FIXTURE_ROOT = "fixture-root"
    FAST_FARM = "fast-farm"
    FALLBACK_FARM = "fallback-farm"
    FLOOR_SCRIPT = "floor-script"
    SESSION_MARKER = "session-marker"


MANIFEST_DIRNAME = MEASURE_SCRATCH_DIRNAME
MANIFEST_NAME = "manifest.json"
GUARDED_PATHS = ("keys/", "bin/", "hooks/", "scripts/", "cli/")
# The tree files a mid-run edit would invalidate the measurement through. The
# baseline is recovered at a pinned revision, so its live counterparts are not
# inputs and are deliberately absent here.
GUARDED_FILES = (
    "bin/accelerator",
    "hooks/hooks.json",
)
CACHE_TEMP_PREFIX = ".tmp-"


class StaleManifestError(RuntimeError):
    """A manifest from an unclean prior run is still on disk."""


class PreconditionFailureError(RuntimeError):
    """A pre-sampling assertion failed; no figures are produced."""


@dataclass
class Baseline:
    release_key_digest: str
    cached: dict[str, ArtefactState | None]
    cache_root_entries: list[str]
    unverified_log: str | None
    repo_diff: str
    guarded_file_digests: dict[str, str | None]
    dev_launcher_marker: bool
    temp_root: str


@dataclass
class Manifest:
    plugin_root: str
    cache_root: str
    artefacts: dict[str, str] = field(default_factory=dict)
    baseline: dict[str, object] | None = None

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, sort_keys=True))

    @classmethod
    def load(cls, path: Path) -> Manifest:
        payload = json.loads(path.read_text())
        return cls(**payload)


@dataclass(frozen=True)
class RunResult:
    stdout: str
    stderr: str
    exit_code: int
    elapsed_ms: float


class MeasurementRunner(Protocol):
    """Runs a timed sample under the pinned farm environment."""

    def __call__(
        self, argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]
    ) -> RunResult: ...


class ArtefactWitness(Protocol):
    def state(self, path: Path) -> ArtefactState | None: ...
    def entries(self, path: Path) -> list[str]: ...
    def read_text(self, path: Path) -> str | None: ...
    def remove(self, path: Path) -> None: ...


class HostProbe(Protocol):
    def env(self) -> Mapping[str, str]: ...
    def loadavg(self) -> tuple[float, float, float]: ...
    def cpu_probes(self) -> CpuProbes: ...
    def temp_root(self) -> Path: ...


def _digest_or_absent(path: Path) -> str | None:
    """Digest the file, or return `None` when it is not there.

    A guarded file may legitimately be deleted between releases; the harness
    should report the change rather than die reading it.
    """
    try:
        return _digest(path)
    except OSError:
        return None


def _digest(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


class FilesystemWitness:
    def state(self, path: Path) -> ArtefactState | None:
        try:
            stat = path.stat()
        except OSError:
            return None
        return ArtefactState(
            inode=stat.st_ino, mtime=stat.st_mtime, digest=_digest(path)
        )

    def entries(self, path: Path) -> list[str]:
        try:
            return sorted(entry.name for entry in path.iterdir())
        except OSError:
            return []

    def read_text(self, path: Path) -> str | None:
        try:
            return path.read_text()
        except OSError:
            return None

    def remove(self, path: Path) -> None:
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path, ignore_errors=True)
        else:
            with suppress(OSError):
                path.unlink()


class SystemHostProbe:
    def env(self) -> Mapping[str, str]:
        return dict(os.environ)

    def loadavg(self) -> tuple[float, float, float]:
        return os.getloadavg()

    def cpu_probes(self) -> CpuProbes:
        return CpuProbes(
            cgroup_cpu_max=_cgroup_cpu_max(),
            process_cpu_count=os.process_cpu_count() or 1,
        )

    def temp_root(self) -> Path:
        return Path(tempfile.gettempdir()).resolve()


def _cgroup_cpu_max() -> str | None:
    """Cgroup v2's `cpu.max` for this process's own leaf, or `None`.

    v1 is out of scope; its per-controller hierarchy needs a different walk.
    """
    try:
        leaf = Path("/proc/self/cgroup").read_text().strip().split(":")[-1]
        return (
            (Path("/sys/fs/cgroup") / leaf.lstrip("/") / "cpu.max")
            .read_text()
            .strip()
        )
    except OSError:
        return None


def subprocess_measurement_runner(
    argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]
) -> RunResult:
    """One `perf_counter`-bracketed dispatch.

    The clock is read here rather than in the child: an interpreter startup
    inside the measured interval would dwarf the margin under test.
    """
    started = time.perf_counter()
    completed = subprocess.run(
        list(argv),
        check=False,
        capture_output=True,
        text=True,
        input=STDIN_ENVELOPE,
        cwd=cwd,
        env=dict(env),
    )
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return RunResult(
        stdout=completed.stdout,
        stderr=completed.stderr,
        exit_code=completed.returncode,
        elapsed_ms=elapsed_ms,
    )


class MeasurementSession:
    """Captures baseline state on entry, restores and verifies on exit.

    The manifest is written before anything is created, so a SIGKILL leaves a
    findable record for `mise run measure:teardown` to replay.
    """

    def __init__(
        self,
        plugin_root: Path,
        *,
        witness: ArtefactWitness | None = None,
        diagnostics: DiagnosticRunner | None = None,
        host: HostProbe | None = None,
    ) -> None:
        self.plugin_root = plugin_root
        self.witness = witness or FilesystemWitness()
        self.diagnostics = diagnostics or ambient_diagnostic_runner
        self.host = host or SystemHostProbe()
        self.cache_root = plugin_root / "bin"
        self.manifest_path = plugin_root / MANIFEST_DIRNAME / MANIFEST_NAME
        self.manifest = Manifest(
            plugin_root=str(plugin_root), cache_root=str(self.cache_root)
        )
        self.baseline: Baseline | None = None
        self.failures: list[str] = []
        self._signals = ExitStack()

    def __enter__(self) -> Self:
        if self.manifest_path.exists():
            raise StaleManifestError(
                f"a manifest from an unclean prior run exists at "
                f"{self.manifest_path} — run `mise run measure:teardown` "
                f"before sampling again"
            )
        self.baseline = self.capture()
        self.manifest.baseline = asdict(self.baseline)
        self.manifest.write(self.manifest_path)
        self._signals.enter_context(unwinding_signals())
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        self._signals.close()
        self.restore()
        self.failures = self.verify()
        with suppress(OSError):
            self.manifest_path.unlink()
        with suppress(OSError):
            self.manifest_path.parent.rmdir()
        return False

    def capture(self) -> Baseline:
        """Record the state every exit assertion is measured against.

        A substituted verification key and a dirty diff over the guarded paths
        refuse the run outright: both invalidate it from sample one, so
        reporting them at the end would waste the session.
        """
        key = self.plugin_root / "keys/accelerator-release.pub"
        key_digest = _digest(key)
        if key_digest != RELEASE_KEY_SHA256:
            raise PreconditionFailureError(
                f"the working-copy release key does not match its published "
                f"digest: {key_digest} != {RELEASE_KEY_SHA256}"
            )
        diff = self.diagnostics(["jj", "diff", "--summary", *GUARDED_PATHS])
        if diff.strip():
            raise PreconditionFailureError(
                "uncommitted changes under "
                f"{' '.join(GUARDED_PATHS)} invalidate the measurement from "
                f"sample one:\n{diff}"
            )
        return Baseline(
            release_key_digest=key_digest,
            cached={
                name: self.witness.state(self.cache_root / name)
                for name in self._cached_names()
            },
            cache_root_entries=self.witness.entries(self.cache_root),
            unverified_log=self.witness.read_text(self._unverified_log()),
            repo_diff=diff,
            guarded_file_digests={
                name: _digest_or_absent(self.plugin_root / name)
                for name in GUARDED_FILES
            },
            dev_launcher_marker=(
                self.plugin_root / ".accelerator-dev-launcher"
            ).exists(),
            temp_root=str(self.host.temp_root()),
        )

    def _cached_names(self) -> list[str]:
        """List the cache entries a warm dispatch must not move.

        The sub-binary is included: it is what a dispatch resolves, so omitting
        it would let a re-fetch inflate a sample undetected.
        """
        return [
            name
            for name in self.witness.entries(self.cache_root)
            if name.startswith(_CACHED_ENTRY_PREFIXES)
        ]

    def _unverified_log(self) -> Path:
        return self.cache_root / ".accelerator-unverified.log"

    def register_artefact(self, kind: ArtefactKind, path: Path) -> Path:
        """Record an artefact before creating it, and return its path."""
        resolved = Path(path).resolve()
        self.manifest.artefacts[str(kind)] = str(resolved)
        self.manifest.write(self.manifest_path)
        return resolved

    def restore(self) -> None:
        """Remove every recorded artefact, containment-checked, then stop.

        Never resolves symlinks, and idempotent so teardown can replay it.
        """
        for kind, recorded in sorted(self.manifest.artefacts.items()):
            path = Path(recorded)
            if not self._contained(path):
                self.failures.append(
                    f"{kind}: {path} is outside every admitted root — "
                    f"refusing to remove it"
                )
                continue
            self.witness.remove(path)

    def _contained(self, path: Path) -> bool:
        """Three admitted roots, and no others.

        The two in-repository allowances are tested first and everything else
        under the plugin root refused outright, so a temp root that happens to
        be an ancestor of the checkout cannot admit a tracked path by
        transitivity.
        """
        if path.name.startswith(CACHE_TEMP_PREFIX) and path.parent == (
            self.cache_root
        ):
            return True
        if path.parent == self.plugin_root / MANIFEST_DIRNAME:
            return path != self.plugin_root / RUN_DIRECTORY_ROOT
        if path == self.plugin_root or tmp_containment(path, self.plugin_root):
            return False
        temp_root = Path(
            self.baseline.temp_root if self.baseline else self.host.temp_root()
        )
        return tmp_containment(path, temp_root)

    def verify(self) -> list[str]:
        """Aggregate every exit assertion; never exit on the first failure.

        Any failure invalidates the session, so a cleanup failure blocks the
        verdict rather than being recorded beneath a passing one.
        """
        problems = list(self.failures)
        problems += self._verify_artefacts_absent()
        problems += self._verify_cache_root()
        problems += self._verify_integrity()
        problems += self._verify_environment()
        return problems

    def _verify_artefacts_absent(self) -> list[str]:
        return [
            f"{kind}: still present at {recorded}"
            for kind, recorded in sorted(self.manifest.artefacts.items())
            if Path(recorded).exists()
        ]

    def _verify_cache_root(self) -> list[str]:
        if self.baseline is None:
            return []
        now = self.witness.entries(self.cache_root)
        appeared = sorted(set(now) - set(self.baseline.cache_root_entries))
        problems = []
        for entry in appeared:
            if entry.startswith(CACHE_TEMP_PREFIX):
                problems.append(
                    f"leaked temp entry in the cache root: {entry} — remove "
                    f"with `rm -rf {self.cache_root / entry}`"
                )
            elif entry.startswith(".accelerator-lock-"):
                problems.append(
                    f"orphaned lock directory: {entry} — remove with "
                    f"`rmdir {self.cache_root / entry}`"
                )
            else:
                problems.append(f"new cache-root entry: {entry}")
        return problems

    def _verify_integrity(self) -> list[str]:
        if self.baseline is None:
            return []
        problems = []
        key_digest = _digest(self.plugin_root / "keys/accelerator-release.pub")
        if key_digest != RELEASE_KEY_SHA256:
            problems.append(
                f"the release key changed during the run: {key_digest}"
            )
        problems += unchanged_artefacts(
            self.baseline.cached,
            {
                name: self.witness.state(self.cache_root / name)
                for name in self.baseline.cached
            },
        )
        problems += self._verify_unverified_log()
        diff = self.diagnostics(["jj", "diff", "--summary", *GUARDED_PATHS])
        if diff != self.baseline.repo_diff:
            problems.append(
                f"the guarded paths' diff changed during the run:\n{diff}"
            )
        for name, digest in self.baseline.guarded_file_digests.items():
            if _digest_or_absent(self.plugin_root / name) != digest:
                problems.append(f"{name} changed during the run")
        return problems

    def _verify_unverified_log(self) -> list[str]:
        """Treat the unverified log as append-only.

        Growth *is* a trust-chain failure or an engaged override, so it
        invalidates the session rather than being attributed and tidied — the
        record carries a subprocess pid, which pid reuse makes unreliable.
        """
        if self.baseline is None:
            return []
        after = self.witness.read_text(self._unverified_log())
        before = self.baseline.unverified_log
        if before is None and after is not None:
            return [
                "the unverified log was created during the run — a "
                "trust-chain failure or an engaged override"
            ]
        if before is not None and after is None:
            return ["the unverified log disappeared during the run"]
        if before is None or after is None:
            return []
        try:
            appended = log_appended_lines(before, after)
        except ValueError as error:
            return [str(error)]
        return [f"the unverified log grew: {line}" for line in appended[:1]]

    def _verify_environment(self) -> list[str]:
        if self.baseline is None:
            return []
        problems = []
        offenders = accelerator_override_keys(self.host.env())
        if offenders:
            problems.append(
                f"ACCELERATOR_* overrides present at exit: {offenders}"
            )
        marker = (self.plugin_root / ".accelerator-dev-launcher").exists()
        if marker != self.baseline.dev_launcher_marker:
            problems.append(
                "the operator's dev-launcher marker state changed during the "
                "run"
            )
        return problems


@dataclass(frozen=True)
class Cell:
    name: str
    kind: CellKind
    gates: bool
    threshold: float
    target: float
    description: str


def ratio_threshold_for(entry: PlatformEntry) -> float:
    """Resolve the ratio budget this platform gates on: override or global.

    A VM's dispatch overhead is a larger multiple of a smaller baseline, so an
    entry may carry its own provisional budget rather than loosening the global
    one that darwin's guard depends on.
    """
    if entry.ratio_threshold_override is not None:
        return entry.ratio_threshold_override
    return RATIO_THRESHOLD


def ratio_target_for(entry: PlatformEntry) -> float:
    """Resolve the ratio precision target this platform sizes and gates to.

    Overridable alongside the budget: a host that cannot reach the global
    precision within the wall-clock budget takes a looser, provisional one.
    """
    if entry.ratio_target_override is not None:
        return entry.ratio_target_override
    return RATIO_TARGET


def cells_for(entry: PlatformEntry) -> tuple[Cell, ...]:
    """Build the six cells, in the order the criterion lists them."""
    return (
        Cell(
            "C1",
            CellKind.ABSOLUTE,
            gates=True,
            threshold=entry.median_ceiling_fast_ms,
            target=MEDIAN_TARGET_MS,
            description="median(G), fast backend",
        ),
        Cell(
            "C2",
            CellKind.ABSOLUTE,
            gates=True,
            threshold=entry.p90_ceiling_fast_ms,
            target=P90_TARGET_MS,
            description="p90(G), fast backend",
        ),
        Cell(
            "C3",
            CellKind.ABSOLUTE,
            gates=True,
            threshold=entry.median_ceiling_fallback_ms,
            target=MEDIAN_TARGET_MS,
            description="median(G), fallback backend",
        ),
        Cell(
            "C4",
            CellKind.ABSOLUTE,
            gates=True,
            threshold=entry.p90_ceiling_fallback_ms,
            target=P90_TARGET_MS,
            description="p90(G), fallback backend",
        ),
        Cell(
            "C5",
            CellKind.RATIO,
            gates=True,
            threshold=ratio_threshold_for(entry),
            target=ratio_target_for(entry),
            description="median(G)/median(B), fast backend",
        ),
        Cell(
            "C6",
            CellKind.RATIO,
            gates=False,
            threshold=ratio_threshold_for(entry),
            target=ratio_target_for(entry),
            description="median(G)/median(B), fallback backend (ungated)",
        ),
    )


def classify_cell(
    cell: Cell,
    interval: Interval | None,
    *,
    robustness_ok: bool | None,
    escalations_used: int,
    validity: Validity,
    sizing_feasible: bool,
    applicable: bool,
    budget_spent: bool,
    accepted_by: str | None = None,
) -> CellOutcome:
    """Classify one cell, or mark it not applicable when it has no interval.

    A not-applicable cell carries `accepted_by` when its absence is an accepted
    host property rather than an unexplained gap, so a gating cell can close on
    it.
    """
    if interval is None or not applicable:
        return CellOutcome(
            cell.name,
            gates=cell.gates,
            branch=Branch.NOT_APPLICABLE,
            accepted_by=accepted_by,
        )
    branch = classify(
        cell_kind=cell.kind,
        lower=interval.lower,
        upper=interval.upper,
        threshold=cell.threshold,
        upper_distance=interval.upper_distance,
        target_distance=cell.target,
        robustness_ok=robustness_ok,
        escalations_used=escalations_used,
        validity=validity,
        sizing_feasible=sizing_feasible,
        applicable=True,
        budget_exhausted=budget_spent,
    )
    return CellOutcome(cell.name, gates=cell.gates, branch=branch)


def create_fixture(root: Path, *, runner: DiagnosticRunner) -> Path:
    """Create a pure-jj fixture, colocation pinned off and asserted.

    `jj git init` colocates by default, and a colocated fixture emits **warn**
    rather than the blocked decision, so the wrong path would be measured
    silently. Asserted on the resulting tree, not on the flag, because the
    flag's meaning is what a version bump could change.
    """
    root.mkdir(parents=True, exist_ok=True)
    runner(
        [
            "jj",
            "--config",
            "git.colocate=false",
            "git",
            "init",
            "--quiet",
            str(root),
        ]
    )
    if not (root / ".jj").is_dir():
        raise PreconditionFailureError(f"{root} is not a jj repository")
    if (root / ".git").exists():
        raise PreconditionFailureError(
            f"{root} is colocated — it would emit warn, not the blocked "
            f"decision, and the session would measure the wrong path"
        )
    return root


def build_farm(
    root: Path, tools: Sequence[str], *, include_fast_backend: bool
) -> Path:
    """Build a symlink farm over the union of both variants' tools.

    A missing tool exits 0 under `--fail-safe`, recording a spuriously low
    latency rather than failing, so the union is required. Links resolve to the
    concrete binary and never a mise shim, which would re-resolve its version
    from the config discovered at the sampling cwd.
    """
    root.mkdir(parents=True, exist_ok=True)
    missing: list[str] = []
    for tool in tools:
        if tool == FAST_BACKEND and not include_fast_backend:
            continue
        resolved = shutil.which(tool)
        if resolved is None:
            missing.append(tool)
            continue
        link = root / tool
        if not link.exists():
            link.symlink_to(Path(resolved).resolve())
    if missing:
        raise PreconditionFailureError(
            f"tools absent from PATH, so the farm cannot be built: {missing}"
        )
    return root


def farm_environment(farm: Path, *, temp_root: Path) -> dict[str, str]:
    """Build the exact environment a sample is taken under.

    `LC_ALL=C` rather than `LANG` alone: the baseline is dominated by text-tool
    spawns whose speed varies materially between `C` and a UTF-8 locale.
    """
    return {
        "PATH": str(farm),
        "LC_ALL": "C",
        "LANG": "C",
        "TZ": "UTC",
        "HOME": str(temp_root),
        "GIT_CEILING_DIRECTORIES": ceiling_directories(temp_root),
    }


RECOVERED_FILES = {
    "bin/vcs-guard": (
        "hooks/vcs-guard.sh",
        "3dc02b9ab1c5b6865c4f17116a558bceb383a517f2769de269366c45974ac2bb",
    ),
    "scripts/vcs-common.sh": (
        "scripts/vcs-common.sh",
        "e929f943726134b254a5539ccd673f3f2b154e9ed3093a60ba131e52f04a924a",
    ),
}


def recovery_argv(source: str, *, engine: str) -> list[str]:
    """Build the command that reads `source` at the pinned revision.

    Two engines because a GitHub checkout has no `.jj`. The git form needs
    unshallowed history, so its lane must set `fetch-depth: 0`.
    """
    if engine == "jj":
        return ["jj", "file", "show", "-r", BASELINE_REVSET, source]
    return ["git", "show", f"{BASELINE_COMMIT}:{source}"]


def recover_baseline(
    scratch: Path, *, runner: DiagnosticRunner, engine: str = "jj"
) -> Path:
    """Recover the baseline and its one dependency into `scratch`.

    Both at the same revision, so the subject is self-contained rather than
    resolving a live dependency that may change under it, and the layout
    mirrors the original so the baseline's own relative lookup resolves within
    `scratch`. Nothing is written inside the repository, whose cache root is
    both an exec target and an integrity witness.

    Digests are compared against recorded provenance, without which the
    recovery is verifiable only inside a jj workspace.
    """
    guard = scratch / "bin/vcs-guard"
    for relative, (source, expected) in RECOVERED_FILES.items():
        destination = scratch / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(runner(recovery_argv(source, engine=engine)))
        digest = _digest(destination)
        if digest != expected:
            raise PreconditionFailureError(
                f"{source} at {BASELINE_COMMIT} hashes to {digest}, not its "
                f"recorded {expected} — the recovery contract has rotted"
            )
    guard.chmod(0o755)
    return guard


def entry_platform() -> str:
    """Derive the platform alias the bootstrap uses for this host.

    Derived the same way, so the cache-entry names predicted here are the ones
    actually written.
    """
    from tasks.shared.targets import host_platform

    return host_platform()


def _entry_for(platform_key: tuple[str, str]) -> PlatformEntry | None:
    return platform_constants(platform_key, PLATFORM_TABLE)


@task(name="warm-dispatch")
def warm_dispatch(
    context: Context,
    platform_key: str | None = None,
    blocks: str = "AB",
    rehearse: bool = False,
) -> None:
    """Measure warm-dispatch latency against the shell baseline.

    Needs a quiet host, a pinned `PATH`, network egress and several minutes.
    `--rehearse` drives the whole path at a token sample count and stamps its
    record non-gating: a smoke run, never evidence.
    """
    del context
    key, source = resolve_platform_key(
        option=platform_key, env=dict(os.environ)
    )
    entry = _entry_for(key)
    print(f"platform key {key} from {source}")
    if entry is None:
        print(
            "no calibrated entry for this platform key — figures will be "
            "recorded as uncalibrated context, never a verdict (branch 7)"
        )
    run_session(REPO_ROOT, entry=entry, blocks=blocks, rehearse=rehearse)


@task
def teardown(context: Context) -> None:
    """Replay restore and verify from a stale manifest."""
    del context
    manifest_path = REPO_ROOT / MANIFEST_DIRNAME / MANIFEST_NAME
    if not manifest_path.exists():
        print(f"no manifest at {manifest_path} — nothing to tear down")
        return
    session = MeasurementSession(REPO_ROOT)
    session.manifest = Manifest.load(manifest_path)
    if session.manifest.baseline is not None:
        session.baseline = Baseline(**session.manifest.baseline)  # type: ignore[arg-type]
    session.restore()
    problems = session.verify()
    with suppress(OSError):
        manifest_path.unlink()
    with suppress(OSError):
        manifest_path.parent.rmdir()
    if problems:
        raise Exit("teardown verify failed:\n" + "\n".join(problems), code=1)
    print("teardown complete: every recorded artefact is absent")


@task(name="smoke-check")
def smoke_check(
    context: Context, engine: str = "jj", live: bool = True
) -> None:
    """Live-dispatch smoke check: n = 2, floors only, no gating figure.

    Owns the `measure:*` namespace against rot, since it rests on several
    volatile external contracts. Emits no gating figure by construction: the
    ceilings are calibrated for a quiet host and no shared runner reliably
    clears the instrument-floor gate.
    """
    del context
    print(smoke_report(REPO_ROOT, engine=engine, live=live))


def digest_backend_population() -> dict[str, str | None]:
    """Which digest backend this host resolves, recorded rather than assumed.

    The fast backend is absent from a stock macOS image and universal on linux,
    so which cells a lane could enforce is a property of the runner.
    """
    return {
        FAST_BACKEND: shutil.which(FAST_BACKEND),
        FALLBACK_BACKEND: shutil.which(FALLBACK_BACKEND),
    }


def smoke_report(
    plugin_root: Path,
    *,
    engine: str = "jj",
    live: bool = True,
    runner: MeasurementRunner = subprocess_measurement_runner,
) -> str:
    """Exercise every volatile contract the harness rests on, and report.

    Fails on a rotted contract — a moved revision, a colocating fixture, an
    unbuildable farm, a baseline that no longer emits a decision. An absent
    published release for the tree's own version is reported as an unmet
    prerequisite rather than a failure, since the tree is routinely ahead of
    the last release cut.
    """
    lines = [f"digest backends: {digest_backend_population()}"]
    if live:
        witness = FilesystemWitness()
        priming = prime_cache(
            plugin_root,
            runner=runner,
            entries=lambda: witness.entries(plugin_root / "bin"),
            version=plugin_version(plugin_root),
            platform=entry_platform(),
        )
        if priming["primed"]:
            lines.append(
                f"cache primed before capture; gaps closed: "
                f"{not priming['gaps_after']}"
            )
    with MeasurementSession(plugin_root) as session:
        if session.baseline is None:
            raise PreconditionFailureError("the session captured no baseline")
        temp_parent = Path(
            tempfile.mkdtemp(
                prefix="accelerator-measure-", dir=session.baseline.temp_root
            )
        )
        scratch = session.register_artefact(
            ArtefactKind.SCRATCH_TREE, temp_parent / "baseline"
        )
        fixture = session.register_artefact(
            ArtefactKind.FIXTURE_ROOT, temp_parent / "fixture"
        )
        fast_farm = session.register_artefact(
            ArtefactKind.FAST_FARM, temp_parent / "farm-fast"
        )
        fallback_farm = session.register_artefact(
            ArtefactKind.FALLBACK_FARM, temp_parent / "farm-fallback"
        )
        floor_script = session.register_artefact(
            ArtefactKind.FLOOR_SCRIPT, temp_parent / "floor.sh"
        )
        marker = session.register_artefact(
            ArtefactKind.SESSION_MARKER, temp_parent / "session.marker"
        )

        guard = recover_baseline(
            scratch, runner=raw_diagnostic_runner, engine=engine
        )
        lines.append(
            f"recovery contract intact at {BASELINE_COMMIT} via {engine}"
        )
        create_fixture(fixture, runner=session.diagnostics)
        lines.append("fixture is pure-jj, not colocated")

        resolvable = tuple(
            tool for tool in _smoke_tools() if shutil.which(tool) is not None
        )
        build_farm(fast_farm, resolvable, include_fast_backend=True)
        build_farm(fallback_farm, resolvable, include_fast_backend=False)
        lines.append(f"both farms built over {len(resolvable)} tools")
        floor_script.write_text("#!/usr/bin/env bash\nexit 0\n")
        floor_script.chmod(0o755)
        marker.write_text(f"pid={os.getpid()}\n")

        environment = farm_environment(fast_farm, temp_root=temp_parent)
        probe = runner([str(guard)], cwd=fixture, env=environment)
        decision, reason = expected_decision(probe.stdout)
        if decision is not Decision.BLOCK:
            raise PreconditionFailureError(
                f"the recovered baseline emits {decision}, not the blocked "
                f"decision — the fixture or the guard has changed"
            )
        lines.append(f"baseline blocks: {reason[:60]!r}")

        if live:
            lines.append(
                _live_dispatch(
                    plugin_root, runner, fixture, environment, reason
                )
            )
    if session.failures:
        raise Exit(
            "teardown verify failed:\n" + "\n".join(session.failures), code=1
        )
    lines.append("every registered artefact is absent; no gating figure taken")
    return "\n".join(lines)


def _smoke_tools() -> tuple[str, ...]:
    entry = _entry_for(("Darwin", "arm64"))
    return entry.path_tools if entry else ("bash", "jj", "true")


def _live_dispatch(
    plugin_root: Path,
    runner: MeasurementRunner,
    fixture: Path,
    environment: Mapping[str, str],
    expected_reason: str,
) -> str:
    argv = [
        str(plugin_root / "bin/accelerator"),
        "vcs",
        "guard",
        "--format=hook",
        "--fail-safe",
    ]
    # A discarded warm-up, so a still-degraded sample means an unmet
    # prerequisite rather than a cold cache.
    runner(argv, cwd=fixture, env=environment)
    results = [
        runner(argv, cwd=fixture, env=environment) for _ in range(SMOKE_N)
    ]
    verdict = validate_sample(
        results[0].stdout, results[-1].stdout, expected_reason
    )
    if verdict.valid:
        elapsed = ", ".join(f"{r.elapsed_ms:.1f} ms" for r in results)
        return f"live dispatch blocked on {SMOKE_N} samples ({elapsed})"
    return (
        "unmet prerequisite: the bootstrap produced no decision after a "
        f"discarded warm-up ({verdict.diagnostic}). Either no signed release "
        "is published for the tree's own version, or the release base URL is "
        "unreachable — recorded rather than failed, because the tree is "
        "routinely ahead of the last cut and --fail-safe exits 0 either way."
    )


@dataclass
class Rig:
    """Everything one session samples through, built once and torn down once."""

    session: MeasurementSession
    temp_parent: Path
    guard: Path
    fixture: Path
    fast_farm: Path
    fallback_farm: Path
    floor_script: Path
    variants: dict[Variant, list[str]]
    environments: dict[Variant, dict[str, str]]
    expected_reason: str
    fallback_available: bool = True


def fallback_backend_available() -> bool:
    """Report whether the fallback digest backend resolves on PATH.

    A host without it records C3, C4 and C6 as not applicable rather than
    aborting session setup, so its availability is a property the rig carries
    into every downstream stage.
    """
    return shutil.which(FALLBACK_BACKEND) is not None


def build_rig(
    session: MeasurementSession,
    plugin_root: Path,
    *,
    tools: Sequence[str],
    runner: MeasurementRunner,
) -> Rig:
    """Register, create and assert every throwaway the session samples under.

    Registration precedes creation, so a run killed between the two leaves a
    manifest naming a path that does not exist rather than an orphan.
    """
    if session.baseline is None:
        raise PreconditionFailureError("the session captured no baseline")
    temp_parent = Path(
        tempfile.mkdtemp(
            prefix="accelerator-measure-", dir=session.baseline.temp_root
        )
    )
    scratch = session.register_artefact(
        ArtefactKind.SCRATCH_TREE, temp_parent / "baseline"
    )
    fixture = session.register_artefact(
        ArtefactKind.FIXTURE_ROOT, temp_parent / "fixture"
    )
    fast_farm = session.register_artefact(
        ArtefactKind.FAST_FARM, temp_parent / "farm-fast"
    )
    fallback_farm = session.register_artefact(
        ArtefactKind.FALLBACK_FARM, temp_parent / "farm-fallback"
    )
    floor_script = session.register_artefact(
        ArtefactKind.FLOOR_SCRIPT, temp_parent / "floor.sh"
    )
    marker = session.register_artefact(
        ArtefactKind.SESSION_MARKER, temp_parent / "session.marker"
    )

    guard = recover_baseline(scratch, runner=raw_diagnostic_runner)
    create_fixture(fixture, runner=session.diagnostics)
    fallback_available = fallback_backend_available()
    farm_tools = (
        tools
        if fallback_available
        else tuple(tool for tool in tools if tool != FALLBACK_BACKEND)
    )
    build_farm(fast_farm, farm_tools, include_fast_backend=True)
    if fallback_available:
        build_farm(fallback_farm, farm_tools, include_fast_backend=False)
    floor_script.write_text("#!/usr/bin/env bash\nexit 0\n")
    floor_script.chmod(0o755)
    marker.write_text(f"pid={os.getpid()}\n")
    assert_backends(
        fast_farm, fallback_farm, fallback_available=fallback_available
    )

    dispatch = [
        str(plugin_root / "bin/accelerator"),
        "vcs",
        "guard",
        "--format=hook",
        "--fail-safe",
    ]
    variants = {
        Variant.BASELINE: [str(guard)],
        Variant.FAST: dispatch,
        Variant.FALLBACK: dispatch,
    }
    environments = {
        Variant.BASELINE: farm_environment(fast_farm, temp_root=temp_parent),
        Variant.FAST: farm_environment(fast_farm, temp_root=temp_parent),
        Variant.FALLBACK: farm_environment(
            fallback_farm, temp_root=temp_parent
        ),
    }

    probe = runner(
        variants[Variant.BASELINE],
        cwd=fixture,
        env=environments[Variant.BASELINE],
    )
    decision, reason = expected_decision(probe.stdout)
    if decision is not Decision.BLOCK:
        raise PreconditionFailureError(
            f"the recovered baseline emits {decision}, not the blocked "
            f"decision — the session would measure the wrong path"
        )
    return Rig(
        session=session,
        temp_parent=temp_parent,
        guard=guard,
        fixture=fixture,
        fast_farm=fast_farm,
        fallback_farm=fallback_farm,
        floor_script=floor_script,
        variants=variants,
        environments=environments,
        expected_reason=reason,
        fallback_available=fallback_available,
    )


@dataclass(frozen=True)
class RecordPaths:
    attempt: int
    record: Path
    samples: Path


def next_record_paths(
    directory: Path, *, rehearse: bool = False
) -> RecordPaths:
    """Where this attempt's record and raw samples go.

    Numbered and never reused: an invalidated session's record is the evidence
    that an attempt was made, so a re-run must not clobber it.
    """
    if rehearse:
        stem = "warm-dispatch-rehearsal"
        return RecordPaths(
            attempt=0,
            record=directory / f"{stem}.json",
            samples=directory / f"{stem}-samples.json",
        )
    taken = []
    for path in directory.glob("warm-dispatch-*.json"):
        suffix = path.stem.removeprefix("warm-dispatch-")
        if suffix.isdigit():
            taken.append(int(suffix))
    attempt = max(taken, default=0) + 1
    return RecordPaths(
        attempt=attempt,
        record=directory / f"warm-dispatch-{attempt}.json",
        samples=directory / f"warm-dispatch-{attempt}-samples.json",
    )


def prime_cache(
    plugin_root: Path,
    *,
    runner: MeasurementRunner,
    entries: Callable[[], Sequence[str]],
    version: str,
    platform: str,
) -> dict[str, object]:
    """Populate the cache root before a baseline is captured, if it is cold.

    A cold cache is a prerequisite of the smoke check, not a cleanup failure:
    its own first dispatch fetches, and a baseline captured beforehand would
    report those entries as appearing during the run. Priming outside the
    witnessed window satisfies it without weakening the witness. The
    measurement proper instead refuses a cold cache, a freshly fetched entry
    not being the warm path it times.
    """
    before = warm_cache_gaps(
        version=version,
        cache_root_entries=entries(),
        platform=platform,
    )
    if not before:
        return {"primed": False, "gaps_before": [], "gaps_after": []}
    # The ambient environment: no farm exists yet, and a cold fetch needs a
    # downloader the variants themselves may not use.
    runner(
        [
            str(plugin_root / "bin/accelerator"),
            "vcs",
            "guard",
            "--format=hook",
            "--fail-safe",
        ],
        cwd=plugin_root,
        env=dict(os.environ),
    )
    after = warm_cache_gaps(
        version=version,
        cache_root_entries=entries(),
        platform=platform,
    )
    return {"primed": True, "gaps_before": before, "gaps_after": after}


def backend_delta_check(
    *, fast_ms: float, fallback_ms: float | None
) -> dict[str, object]:
    """Cross-check the direct digest measurement against the backend delta.

    The delta is a cross-check, never the measurement: it yields twice the
    difference between the backends, not the absolute cost under the gating
    configuration.
    """
    delta = None if fallback_ms is None else fallback_ms - fast_ms
    return {
        "absolute_under_the_gating_backend_ms": fast_ms,
        "fallback_backend_ms": fallback_ms,
        "delta_ms": delta,
        "implied_per_call_difference_ms": (
            None if delta is None else delta / 2
        ),
        "role": (
            "the delta is a cross-check on the direct measurement, not a "
            "substitute for it: it carries twice the per-call difference "
            "between the backends, not the absolute cost the budget needs"
        ),
    }


def warm_cache_gaps(
    *, version: str, cache_root_entries: Sequence[str], platform: str
) -> list[str]:
    """Name what the cache root lacks for a warm dispatch of `version`.

    The cache is keyed by version, so a tree bumped past its last fetch has a
    full cache and a cold path. Unchecked, a failure in that fetch surfaces as
    an exit 0 with empty stdout rather than a named prerequisite.
    """
    entries = set(cache_root_entries)
    gaps = []
    launcher = f"accelerator-launcher-{version}-{platform}"
    if launcher not in entries:
        gaps.append(f"no cached launcher for {version}: expected {launcher}")
    elif f"{launcher}.minisig" not in entries:
        gaps.append(f"the cached launcher for {version} has no signature")
    subbinaries = [
        entry
        for entry in entries
        if entry.startswith(f"vcs-{version}-")
        and not entry.endswith(".minisig")
    ]
    if not subbinaries:
        gaps.append(f"no cached vcs sub-binary for {version}")
    elif not any(f"{name}.minisig" in entries for name in subbinaries):
        gaps.append(f"the cached vcs sub-binary for {version} has no signature")
    return gaps


def check_preconditions(
    plugin_root: Path,
    session: MeasurementSession,
    rig: Rig,
    *,
    strict: bool = True,
) -> dict[str, object]:
    """Assert every pre-sampling condition and return what was observed.

    A failure produces no figures at all: a session that cannot establish its
    own conditions has measured nothing. A rehearsal passes `strict=False` and
    records the violations instead, its record being stamped non-gating.
    """
    violations: list[str] = []

    def refuse(reason: str) -> None:
        if strict:
            raise PreconditionFailureError(reason)
        violations.append(reason)

    observed_keys = sorted(
        key for key in session.host.env() if key.startswith("ACCELERATOR_")
    )
    offenders = accelerator_override_keys(session.host.env())
    if offenders:
        refuse(f"ACCELERATOR_* overrides are set: {offenders}")
    ambient_root = session.host.env().get("CLAUDE_PLUGIN_ROOT")
    if ambient_root and Path(ambient_root).resolve() != plugin_root.resolve():
        refuse(
            f"the driving session dispatches against {ambient_root}, not "
            f"{plugin_root} — every integrity witness would point at one root "
            f"while the interfering session wrote the other"
        )
    observed_jj = session.diagnostics(["jj", "--version"])
    pinned = jj_pin(plugin_root)
    if pinned not in observed_jj:
        refuse(
            f"jj {observed_jj!r} is not the mise.toml pin {pinned} — the "
            f"fixture's colocation flag is justified by that release's default"
        )
    gaps = warm_cache_gaps(
        version=plugin_version(plugin_root),
        cache_root_entries=session.witness.entries(plugin_root / "bin"),
        platform=entry_platform(),
    )
    if gaps:
        refuse(
            "the cache is cold for this tree's version, so the first dispatch "
            "would take the fetch branch and any failure in it would surface "
            "as an unexplained degraded sample: "
            + "; ".join(gaps)
            + ". Run `bin/accelerator vcs detect` once to warm it, or check "
            "that a signed release is published for this version."
        )
    others = concurrent_sessions(session.diagnostics)
    if others:
        refuse(
            f"other Claude Code sessions are active against this plugin root: "
            f"{others}"
        )
    return {
        "violations": violations,
        "concurrent_sessions": others,
        "accelerator_env_keys": observed_keys,
        "dev_launcher_marker": (
            plugin_root / ".accelerator-dev-launcher"
        ).exists(),
        "plugin_root": str(plugin_root),
        "plugin_version": plugin_version(plugin_root),
        "jj": observed_jj,
        "jj_pin": pinned,
        "driving_session_pid": os.getpid(),
        "fixture": str(rig.fixture),
        "fixture_depth": len(rig.fixture.resolve().parts),
        "stdin_envelope": STDIN_ENVELOPE,
        "expected_reason": rig.expected_reason,
        "baseline_commit": BASELINE_COMMIT,
        "warm_cache_gaps": gaps,
        "recovered_digests": {
            name: expected for name, (_, expected) in RECOVERED_FILES.items()
        },
    }


def gate_floors(
    entry: PlatformEntry,
    rig: Rig,
    runner: MeasurementRunner,
    *,
    when: str,
) -> dict[str, object]:
    """Measure both instrument floors and gate on them, retries recorded.

    Capped and recorded: retrying informally until the floors look good is
    optional stopping through the back door.
    """
    attempts: list[dict[str, float]] = []
    while retry_budget(len(attempts), cap=FLOOR_RETRY_CAP):
        bash_ms, true_ms = measure_floors(
            runner,
            floor_script=rig.floor_script,
            farm=rig.fast_farm,
            cwd=rig.fixture,
            temp_root=rig.temp_parent,
        )
        attempts.append({"bash_ms": bash_ms, "true_ms": true_ms})
        if bash_ms <= entry.bash_floor_ms and true_ms <= entry.true_floor_ms:
            return {"when": when, "attempts": attempts, "holds": True}
        print(
            f"{when} floors breached the gate "
            f"({bash_ms:.2f} > {entry.bash_floor_ms} or "
            f"{true_ms:.2f} > {entry.true_floor_ms}) — retrying"
        )
    return {"when": when, "attempts": attempts, "holds": False}


def run_session(
    plugin_root: Path,
    *,
    entry: PlatformEntry | None,
    blocks: str = "AB",
    runner: MeasurementRunner = subprocess_measurement_runner,
    record_path: Path | None = None,
    rehearse: bool = False,
) -> dict[str, object]:
    """Drive one recorded session end to end and return its record.

    Everything happens in the one session: figures assembled from several are
    not comparable.
    """
    started = time.perf_counter()
    tools = entry.path_tools if entry else ("bash", "jj", "true")
    record: dict[str, object] = {"blocks": blocks, "gating": not rehearse}
    with MeasurementSession(plugin_root) as session:
        rig = build_rig(session, plugin_root, tools=tools, runner=runner)
        record["preconditions"] = check_preconditions(
            plugin_root, session, rig, strict=not rehearse
        )
        record.update(record_provenance(session, rig, entry))

        if entry is None:
            raise PreconditionFailureError(
                "no calibrated platform entry — every cell is branch 7, so "
                "there is nothing to gate; re-run with --platform-key or add "
                "an entry"
            )
        floors_pre = gate_floors(entry, rig, runner, when="pre")
        record["floors_pre"] = floors_pre
        if not floors_pre["holds"] and not rehearse:
            raise PreconditionFailureError(
                "the instrument floors did not clear their gate in three "
                "recorded attempts — the host is not quiet (branch 5a)"
            )

        # Discarded from the figures but not from the assertions: the first
        # dispatch through the farm is the cheapest place to find the
        # environment wrong.
        warm_up = runner(
            rig.variants[Variant.FAST],
            cwd=rig.fixture,
            env=rig.environments[Variant.FAST],
        )
        verdict = validate_dispatch(
            warm_up.stdout,
            rig.expected_reason,
            label="warm-up dispatch",
            stderr=warm_up.stderr,
        )
        record["warm_up"] = {
            "valid": verdict.valid,
            "diagnostic": verdict.diagnostic,
            "elapsed_ms": warm_up.elapsed_ms,
        }
        if not verdict.valid:
            raise PreconditionFailureError(
                f"the warm-up dispatch did not reach the blocked decision, so "
                f"no sample would either: {verdict.diagnostic}"
            )

        sizes, pilot = run_pilot(
            rig, runner, entry=entry, blocks=blocks, rehearse=rehearse
        )
        record["pilot"] = pilot
        samples = sample_blocks(
            rig,
            runner,
            block_a_pairs=sizes["block_a_pairs"],
            block_b_samples=sizes["block_b_samples"],
            blocks=blocks,
            started=started,
        )
        record["floors_post"] = gate_floors(entry, rig, runner, when="post")
        record["dispersion"] = dispersion(samples)
        record["terms"] = close_the_budget(
            plugin_root,
            rig,
            runner,
            samples=samples,
            floors=floors_pre,
            expected_libc=(
                entry.calibration.libc if entry.calibration else None
            ),
        )
        outcomes, analysis = analyse(
            entry,
            samples,
            floors=floors_pre,
            elapsed=time.perf_counter() - started,
            fallback_available=rig.fallback_available,
        )
        record["analysis"] = analysis
        record["cells"] = [asdict(outcome) for outcome in outcomes]
        record["closure_verdict"] = closure_verdict(outcomes)
    record["teardown"] = session.failures
    if session.failures:
        record["closure_verdict"] = False
        record["analysis"]["validity"] = str(  # type: ignore[index]
            Validity.INVALID_POST_RUN
        )
    paths = next_record_paths(
        (record_path or plugin_root / MEASUREMENTS_RELATIVE), rehearse=rehearse
    )
    paths.record.parent.mkdir(parents=True, exist_ok=True)
    record["attempt"] = paths.attempt
    record["samples_path"] = paths.samples.name
    # Without the raw samples an invalidated session is unrecoverable: nothing
    # can be re-derived and no estimator corrected.
    paths.samples.write_text(
        json.dumps(
            {str(variant): list(values) for variant, values in samples.items()}
        )
    )
    paths.record.write_text(json.dumps(record, indent=2, default=str))
    print(f"record written to {paths.record}")
    print(f"raw samples written to {paths.samples}")
    if session.failures:
        raise Exit(
            "teardown verify failed — the session is invalidated (branch 5b), "
            "and its figures are recorded explicitly non-gating:\n"
            + "\n".join(session.failures),
            code=1,
        )
    return record


def observed_dirname_spawns(rig: Rig) -> int:
    """Trace the baseline once under `bash -x` and count its `dirname` spawns.

    Observed rather than implied by fixture depth. A count independent of depth
    means another host's temp root cannot perturb the denominator.
    """
    environment = rig.environments[Variant.BASELINE]
    completed = subprocess.run(
        [str(rig.fast_farm / "bash"), "-x", str(rig.guard)],
        check=False,
        capture_output=True,
        text=True,
        input=STDIN_ENVELOPE,
        cwd=rig.fixture,
        env=environment,
    )
    return dirname_spawn_count(completed.stderr)


def run_pilot(
    rig: Rig,
    runner: MeasurementRunner,
    *,
    entry: PlatformEntry,
    blocks: str,
    rehearse: bool = False,
) -> tuple[dict[str, int], dict[str, object]]:
    """Size the run from an in-session pilot whose samples are then discarded.

    A dispersion estimate only: pooling it into the analysed set would make the
    final interval's coverage depend on a data-dependent stopping rule. A
    size-up recomputes n from the same targets the cells gate on, never a
    relaxed one, so the ratio block sizes to the platform's own precision
    target.
    """
    pilot_pairs = REHEARSAL_N if rehearse else PILOT_PAIRS
    pilot = sample_blocks(
        rig,
        runner,
        block_a_pairs=pilot_pairs,
        block_b_samples=pilot_pairs,
        blocks=blocks,
        started=time.perf_counter(),
        pilot=True,
    )
    rng = random.Random(SEED)  # noqa: S311 — statistical resampling, not a security context
    floor_a = REHEARSAL_N if rehearse else BLOCK_A_PAIRS
    floor_b = REHEARSAL_N if rehearse else BLOCK_B_SAMPLES
    sizes = {"block_a_pairs": floor_a, "block_b_samples": floor_b}
    report: dict[str, object] = {}
    baseline = pilot[Variant.BASELINE]
    fast = pilot[Variant.FAST]
    if baseline and len(baseline) == len(fast):
        interval = paired_ratio_interval(
            baseline, fast, resamples=2000, confidence=CONFIDENCE, rng=rng
        )
        needed, feasible = pilot_sizing(
            interval,
            target=ratio_target_for(entry),
            pilot_n=len(baseline),
            cap=BLOCK_A_MAX_PAIRS,
        )
        sizes["block_a_pairs"] = floor_a if rehearse else max(floor_a, needed)
        report["block_a"] = {
            "achieved_upper_distance": interval.upper_distance,
            "required": needed,
            "feasible": feasible,
        }
    fallback = pilot[Variant.FALLBACK]
    if fallback:
        interval = unpaired_interval(
            fallback,
            statistic=lambda values: summarise(values).median,
            resamples=2000,
            confidence=CONFIDENCE,
            rng=rng,
        )
        needed, feasible = pilot_sizing(
            interval,
            target=MEDIAN_TARGET_MS,
            pilot_n=len(fallback),
            cap=BLOCK_B_MAX_SAMPLES,
        )
        sizes["block_b_samples"] = floor_b if rehearse else max(floor_b, needed)
        report["block_b"] = {
            "achieved_upper_distance": interval.upper_distance,
            "required": needed,
            "feasible": feasible,
        }
    report["sizes"] = dict(sizes)
    report["discarded"] = {
        str(variant): len(values) for variant, values in pilot.items()
    }
    return (sizes, report)


def dispersion(
    samples: Mapping[Variant, Sequence[float]],
) -> dict[str, object]:
    return {
        str(variant): asdict(summarise(values))
        for variant, values in samples.items()
        if values
    }


# The terms that compose a warm dispatch, in the order they run. A listed
# term's own sub-operations are recorded as context and never summed, or the
# budget would double-count them.
SUMMED_TERMS = (
    "bash startup",
    "two sha256_file calls",
    "shim minisign-verify of the launcher",
    "launcher startup net of the fork floor",
    "cache::find",
    "reverify",
    "vcs exec and guard work net of the fork floor",
)


def assemble_terms_report(
    launcher_terms: LauncherTerms,
    shell_terms: Mapping[str, Interval],
    *,
    cache_root_entries: int,
    cache_root_bytes: int,
) -> dict[str, object]:
    """Assemble the term report's cache-independent core, pure over its inputs.

    Persists `asset_bytes` beside `cache_root_bytes` so the throughput is a
    recorded quantity; the residual fields the caller adds need the session's
    samples and so cannot live here.
    """
    terms = {**launcher_terms.terms, **shell_terms}
    return {
        "terms": {name: asdict(term) for name, term in terms.items()},
        "summed": [name for name in SUMMED_TERMS if name in terms],
        "sub_operations_not_summed": [
            name for name in terms if name not in SUMMED_TERMS
        ],
        "cache_root_entries": cache_root_entries,
        "cache_root_bytes": cache_root_bytes,
        "asset_bytes": launcher_terms.asset_bytes,
    }


def assert_throughput_recorded(
    asset_bytes: int | None,
    terms: Mapping[str, object],
    triple: str,
    *,
    expected_libc: str | None,
) -> None:
    """Refuse a session that would drop the sha256 throughput figure.

    A cross-target build that compiles but runs no test exits 0 with neither
    `asset_bytes` nor a `verifier::sha256_hex` term, and a forgotten
    `CARGO_BUILD_TARGET` builds the guest's default libc while the entry labels
    the figure `musl` — both persist a valid-looking record that discharges
    nothing.
    """
    if asset_bytes is None:
        raise PreconditionFailureError(
            "the term harness recorded no asset_bytes, so the sha256 "
            "throughput cannot be derived — the cross-target build compiled "
            "but ran no test"
        )
    if "verifier::sha256_hex" not in terms:
        raise PreconditionFailureError(
            "the term harness recorded no verifier::sha256_hex term, so the "
            "sha256 throughput cannot be derived"
        )
    if expected_libc == "musl" and not triple.endswith("-linux-musl"):
        raise PreconditionFailureError(
            f"the build target {triple!r} is not a musl triple, but the "
            f"entry records libc=musl — set CARGO_BUILD_TARGET so the figure "
            f"is not a mislabelled build"
        )


def close_the_budget(
    plugin_root: Path,
    rig: Rig,
    runner: MeasurementRunner,
    *,
    samples: Mapping[Variant, Sequence[float]],
    floors: Mapping[str, object],
    expected_libc: str | None = None,
) -> dict[str, object]:
    """Re-measure every warm-path term in-session and report the residual.

    In-session rather than against published figures, which carry a
    cross-session difference indistinguishable from unattributed cost.
    Re-measurement is triggered by the residual's magnitude, never its sign: a
    sum of noisy medians lands negative roughly half the time.
    """
    version = plugin_version(plugin_root)
    launcher_terms = decompose_terms(plugin_root, version=version)
    assert_throughput_recorded(
        launcher_terms.asset_bytes,
        launcher_terms.terms,
        build_target_triple(
            rig.session.diagnostics, env=rig.session.host.env()
        ),
        expected_libc=expected_libc,
    )
    true_floor, bash_floor = last_floors(floors)
    shell_terms, backend_check = measure_shell_terms(
        plugin_root,
        rig,
        runner,
        version=version,
        bash_floor=bash_floor,
        true_floor=true_floor,
    )
    report = assemble_terms_report(
        launcher_terms,
        shell_terms,
        cache_root_entries=len(
            rig.session.witness.entries(plugin_root / "bin")
        ),
        cache_root_bytes=sum(
            path.stat().st_size
            for path in (plugin_root / "bin").iterdir()
            if path.is_file()
        ),
    )
    terms = {**launcher_terms.terms, **shell_terms}
    summed = [terms[name] for name in SUMMED_TERMS if name in terms]
    fast = list(samples[Variant.FAST])
    if not fast or not summed:
        return report
    observed = summarise(fast).median
    verdict = residual_verdict(summed, observed, attempts_used=0)
    report["residual"] = asdict(verdict)
    report["digest_backend_cross_check"] = backend_check
    report["observed_median_ms"] = observed
    report["cross_checked_fraction"] = verdict.total / observed
    report["uncross_checked_fraction"] = 1.0 - (verdict.total / observed)
    return report


def measure_shell_terms(
    plugin_root: Path,
    rig: Rig,
    runner: MeasurementRunner,
    *,
    version: str,
    bash_floor: float,
    true_floor: float,
) -> tuple[dict[str, Interval], dict[str, object] | None]:
    """Measure the terms that live outside the launcher's library surface.

    Each process launch is a marginal over the fork floor, so the terms compose
    against a dispatch that pays that floor once per exec. A fallback-absent
    host never builds the fallback farm, so the fallback digest bracket and its
    cross-check are omitted rather than measured.
    """
    cache_root = plugin_root / "bin"
    targets = staged_shim_targets(plugin_root)
    fast_digest_ms = measure_digest_bracket(
        runner,
        farm=rig.fast_farm,
        cwd=rig.fixture,
        temp_root=rig.temp_parent,
        targets=targets,
    )
    terms: dict[str, Interval] = {
        "bash startup": _point(bash_floor),
        "two sha256_file calls": _point(fast_digest_ms),
    }
    shim = _newest(cache_root, "accelerator-verify-*-*")
    launcher = _newest(cache_root, f"accelerator-launcher-{version}-*")
    subbinary = _newest(cache_root, f"vcs-{version}-*")
    environment = farm_environment(rig.fast_farm, temp_root=rig.temp_parent)
    signature = _sidecar(launcher) if launcher else None
    if shim and launcher and signature and signature.exists():
        terms["shim minisign-verify of the launcher"] = _point(
            _marginal(
                runner,
                [
                    str(shim),
                    str(plugin_root / "keys/accelerator-release.pub"),
                    str(signature),
                    str(launcher),
                ],
                rig,
                environment,
                floor=true_floor,
            )
        )
    if launcher:
        terms["launcher startup net of the fork floor"] = _point(
            _marginal(
                runner,
                [str(launcher), "--version"],
                rig,
                environment,
                floor=true_floor,
            )
        )
    if subbinary:
        terms["vcs exec and guard work net of the fork floor"] = _point(
            _marginal(
                runner,
                [str(subbinary), "guard", "--format=hook"],
                rig,
                environment,
                floor=true_floor,
            )
        )
    if not rig.fallback_available:
        return (terms, None)
    fallback_digest_ms = measure_digest_bracket(
        runner,
        farm=rig.fallback_farm,
        cwd=rig.fixture,
        temp_root=rig.temp_parent,
        targets=staged_shim_targets(plugin_root),
        backend=FALLBACK_BACKEND,
    )
    return (
        terms,
        backend_delta_check(
            fast_ms=terms["two sha256_file calls"].point,
            fallback_ms=fallback_digest_ms,
        ),
    )


def _sidecar(binary: Path) -> Path:
    """Name the detached signature beside a cached entry.

    Appended, never substituted: an entry name carries a dotted version segment
    that a suffix replacement would eat.
    """
    return binary.with_name(binary.name + ".minisig")


def _point(value: float) -> Interval:
    """Wrap a term measured as one figure, with no interval of its own.

    Its zero upper distance contributes nothing to the propagated uncertainty,
    which is why the residual band also carries an absolute floor.
    """
    return Interval(point=value, lower=value, upper=value)


def _newest(root: Path, pattern: str) -> Path | None:
    matches = sorted(
        (
            path
            for path in root.glob(pattern)
            if not path.name.endswith(".minisig")
        ),
        key=lambda path: path.stat().st_mtime,
    )
    return matches[-1] if matches else None


def _marginal(
    runner: MeasurementRunner,
    argv: Sequence[str],
    rig: Rig,
    environment: Mapping[str, str],
    *,
    floor: float,
    samples: int = FLOOR_SAMPLES,
) -> float:
    observed = [
        runner(argv, cwd=rig.fixture, env=environment).elapsed_ms
        for _ in range(samples)
    ]
    return max(0.0, median(observed) - floor)


def staged_shim_targets(plugin_root: Path) -> list[Path]:
    """Locate the two files the bootstrap hashes on every dispatch."""
    cache_root = plugin_root / "bin"
    sources = sorted(cache_root.glob("accelerator-verify-*"))
    unstaged = [path for path in sources if len(path.name.split("-")) == 4]
    staged = [path for path in sources if len(path.name.split("-")) > 4]
    return (unstaged[:1] or sources[:1]) + (staged[:1] or sources[:1])


def analyse(
    entry: PlatformEntry,
    samples: Mapping[Variant, Sequence[float]],
    *,
    floors: Mapping[str, object],
    elapsed: float,
    fallback_available: bool = True,
) -> tuple[list[CellOutcome], dict[str, object]]:
    """Compute every cell's interval, classify it, and record the diagnostics.

    The three floor treatments keep fixed roles: raw medians gate, the
    `true`-floor-subtracted point estimate is the robustness check, and the
    bash-floor-subtracted ratio is diagnostic only because it over-subtracts —
    bash startup is real cost the dispatched variant pays.

    A cell with no interval on a fallback-absent host with a populated fast arm
    is an accepted degradation rather than an unexplained gap, so it carries an
    acceptance reason that lets a gating cell close on it.
    """
    rng = random.Random(SEED)  # noqa: S311 — statistical resampling, not a security context
    baseline = list(samples[Variant.BASELINE])
    fast = list(samples[Variant.FAST])
    fallback = list(samples[Variant.FALLBACK])
    fast_arm_populated = bool(fast)
    true_floor, bash_floor = last_floors(floors)

    intervals: dict[str, Interval | None] = {
        "C1": _absolute(fast, lambda v: summarise(v).median, RESAMPLES, rng),
        "C2": _absolute(fast, lambda v: summarise(v).p90, RESAMPLES, rng),
        "C3": _absolute(
            fallback, lambda v: summarise(v).median, RESAMPLES, rng
        ),
        "C4": _absolute(fallback, lambda v: summarise(v).p90, RESAMPLES, rng),
        "C5": _ratio(baseline, fast, RESAMPLES, rng, paired=True),
        "C6": _ratio(baseline, fallback, RESAMPLES, rng, paired=False),
    }
    ratios: dict[str, object] = {}
    robustness_ok: bool | None = None
    if baseline and len(baseline) == len(fast):
        raw = ratio_of_medians(baseline, fast)
        true_subtracted = ratio_of_medians(
            subtract_floor(baseline, true_floor),
            subtract_floor(fast, true_floor),
        )
        bash_subtracted = ratio_of_medians(
            subtract_floor(baseline, bash_floor),
            subtract_floor(fast, bash_floor),
        )
        budget = ratio_threshold_for(entry)
        robustness_ok = true_subtracted <= budget
        # The robustness condition gates on the point estimate. Its interval
        # is recorded too, so the gate can move to the upper bound without
        # another measurement.
        robustness_interval = paired_ratio_interval(
            subtract_floor(baseline, true_floor),
            subtract_floor(fast, true_floor),
            resamples=RESAMPLES,
            confidence=CONFIDENCE,
            rng=rng,
        )
        first_b, last_b = thirds(baseline)
        first_g, last_g = thirds(fast)
        ratios = {
            "raw_gates": raw,
            "true_floor_subtracted_robustness_check": true_subtracted,
            "true_floor_subtracted_interval": asdict(robustness_interval),
            "robustness_holds_on_the_upper_bound": (
                robustness_interval.upper <= budget
            ),
            "bash_floor_subtracted_diagnostic_only": bash_subtracted,
            "median_of_ratios": median_of_ratios(baseline, fast),
            "p90_ratio_context": summarise(fast).p90 / summarise(baseline).p90,
            "drift_first_third": (
                ratio_of_medians(first_b, first_g) if first_b else None
            ),
            "drift_last_third": (
                ratio_of_medians(last_b, last_g) if last_b else None
            ),
        }
        ratios["drift"] = assess_drift(baseline, fast, rng=rng)
        ratios["drift_holds"] = bool(ratios["drift"]["holds"])
    validity = (
        Validity.VALID
        if ratios.get("drift_holds", True)
        else Validity.INVALID_POST_RUN
    )
    outcomes = []
    for cell in cells_for(entry):
        interval = intervals[cell.name]
        outcome = classify_cell(
            cell,
            interval,
            robustness_ok=(
                None if cell.kind is CellKind.ABSOLUTE else robustness_ok
            ),
            escalations_used=0,
            validity=validity,
            sizing_feasible=True,
            applicable=interval is not None,
            budget_spent=elapsed >= WALL_CLOCK_BUDGET_S,
            accepted_by=(
                FALLBACK_ABSENT_REASON
                if interval is None
                and not fallback_available
                and fast_arm_populated
                else None
            ),
        )
        outcomes.append(outcome)
        _report_cell(cell, interval, outcome)
    return (
        outcomes,
        {
            "intervals": {
                name: (asdict(i) if i else None)
                for name, i in intervals.items()
            },
            "ratios": ratios,
            "validity": str(validity),
            "elapsed_s": elapsed,
        },
    )


def last_floors(floors: Mapping[str, object]) -> tuple[float, float]:
    """Read the final attempt's floors, or zero when none ran.

    The final attempt, not the first: only the one that cleared the gate is the
    instrument the samples were taken under.
    """
    attempts = floors.get("attempts")
    if not isinstance(attempts, list) or not attempts:
        return (0.0, 0.0)
    last = attempts[-1]
    if not isinstance(last, dict):
        return (0.0, 0.0)
    return (float(last.get("true_ms", 0.0)), float(last.get("bash_ms", 0.0)))


def _report_cell(
    cell: Cell, interval: Interval | None, outcome: CellOutcome
) -> None:
    if interval is None:
        print(f"{cell.name} ({cell.description}): not applicable (branch 7)")
        return
    print(
        f"{cell.name} ({cell.description}): {interval.point:.4f} "
        f"[{interval.lower:.4f}, {interval.upper:.4f}] against "
        f"{cell.threshold} -> branch {outcome.branch}"
    )


def assert_backends(
    fast_farm: Path, fallback_farm: Path, *, fallback_available: bool = True
) -> None:
    """Assert both farms in both directions before sampling either block.

    A fast farm missing its backend link would silently measure the fallback
    one under the cells gated on the fast backend. When no fallback backend is
    expected, only the fast direction is asserted; the fallback farm is not
    built, so its absence is the intended degradation, not a defect.
    """
    if not (fast_farm / FAST_BACKEND).exists():
        raise PreconditionFailureError(
            f"the fast farm resolves no {FAST_BACKEND} — C1, C2 and C5 would "
            f"be measured against the fallback backend"
        )
    if not fallback_available:
        return
    if (fallback_farm / FAST_BACKEND).exists():
        raise PreconditionFailureError(
            f"the fallback farm resolves {FAST_BACKEND} — it is not the "
            f"fallback backend"
        )
    if not (fallback_farm / FALLBACK_BACKEND).exists():
        raise PreconditionFailureError(
            f"the fallback farm resolves no {FALLBACK_BACKEND}, so C3, C4 and "
            f"C6 are not applicable on this host (branch 7)"
        )


def sample_blocks(
    rig: Rig,
    runner: MeasurementRunner,
    *,
    block_a_pairs: int,
    block_b_samples: int,
    blocks: str,
    started: float,
    pilot: bool = False,
) -> dict[Variant, list[float]]:
    """Take one block's samples, gated and braked on every one of them.

    `started` is the session's start, not this call's: the wall-clock budget
    covers the pilot and every subsequent run together.
    """
    schedule = generate_schedule(
        block_a_pairs=0 if pilot else block_a_pairs,
        block_b_samples=0 if pilot else block_b_samples,
        pilot_pairs=block_a_pairs if pilot else 0,
        pilot_samples=block_b_samples if pilot else 0,
        segment=SEGMENT_SAMPLES,
        rng=random.Random(SEED),  # noqa: S311 — statistical sampling, not a security context
    )
    schedule = [
        sample
        for sample in schedule
        if sample.pilot == pilot
        and sample.block in blocks
        and (rig.fallback_available or sample.variant is not Variant.FALLBACK)
    ]
    observed: dict[Variant, list[float]] = {variant: [] for variant in Variant}
    pending: dict[Variant, str] = {}
    for index, sample in enumerate(schedule):
        result = runner(
            rig.variants[sample.variant],
            cwd=rig.fixture,
            env=rig.environments[sample.variant],
        )
        arm = observed[sample.variant]
        if arm and outlier_trip(
            result.elapsed_ms, arm_median=median(arm), arm_count=len(arm)
        ):
            raise Exit(
                f"outlier trip on {sample.variant} at sample {index}: "
                f"{result.elapsed_ms:.2f} ms against a running median of "
                f"{median(arm):.2f} ms over {len(arm)} samples — a re-fetch or "
                f"a noisy host, not a warm dispatch",
                code=1,
            )
        _gate_sample(rig, sample.variant, result.stdout, pending, index)
        arm.append(result.elapsed_ms)
        if (
            budget_exhausted(
                time.perf_counter() - started,
                WALL_CLOCK_BUDGET_S,
                index,
                len(schedule),
            )
            and index < len(schedule) - 1
        ):
            raise Exit(
                "the wall-clock budget is exhausted mid-run (branch 6b) — "
                "partial figures are recorded explicitly non-gating",
                code=1,
            )
    return observed


def _gate_sample(
    rig: Rig,
    variant: Variant,
    stdout: str,
    pending: dict[Variant, str],
    index: int,
) -> None:
    """Assert this sample exercised the path being timed, and abort if not.

    Runs outside the timed bracket. A fail-safe swallow exits 0 with empty
    stdout having skipped most of the work, recording a spuriously low latency.
    """
    pending[variant] = stdout
    if variant is Variant.FALLBACK:
        verdict = validate_sample(stdout, stdout, rig.expected_reason)
    elif Variant.BASELINE in pending and Variant.FAST in pending:
        verdict = validate_sample(
            pending.pop(Variant.BASELINE),
            pending.pop(Variant.FAST),
            rig.expected_reason,
        )
    else:
        return
    if not verdict.valid:
        raise Exit(
            f"per-sample validity gate failed at sample {index}: "
            f"{verdict.diagnostic}",
            code=1,
        )


def _absolute(
    values: Sequence[float],
    statistic: object,
    resamples: int,
    rng: random.Random,
) -> Interval | None:
    if not values:
        return None
    return unpaired_interval(
        values,
        statistic=statistic,  # type: ignore[arg-type]
        resamples=resamples,
        confidence=CONFIDENCE,
        rng=rng,
    )


def _ratio(
    baseline: Sequence[float],
    variant: Sequence[float],
    resamples: int,
    rng: random.Random,
    *,
    paired: bool,
) -> Interval | None:
    """Build a ratio cell's interval, paired or not as the block dictates.

    The fast block's arms are interleaved pairs; the fallback block is
    single-arm and has no baseline of its own, so pairing it is impossible
    rather than merely unnecessary.
    """
    if not baseline or not variant:
        return None
    if paired:
        if len(baseline) != len(variant):
            return None
        return paired_ratio_interval(
            baseline,
            variant,
            resamples=resamples,
            confidence=CONFIDENCE,
            rng=rng,
        )
    return unpaired_ratio_interval(
        baseline,
        variant,
        resamples=resamples,
        confidence=CONFIDENCE,
        rng=rng,
    )


def quietness(
    host: HostProbe, entry: PlatformEntry | None
) -> dict[str, object]:
    """Record load and the CPU count as two values, never a derived ratio.

    On linux the load average is host-scoped regardless of cgroup membership,
    so dividing it by a container's quota yields a meaningless number.
    """
    count, rung = resolve_cpu_count(host.cpu_probes())
    return {
        "loadavg": host.loadavg(),
        "cpu_count": count,
        "cpu_count_rung": rung,
        "power": power_state(
            ambient_diagnostic_runner, entry.power_probes if entry else ()
        ),
    }


def report_load(quietness_record: Mapping[str, object]) -> None:
    """Print the observed load beside the CPU count, and flag oversubscription.

    Deliberately not a gate: the direction of the load bias is unresolved, so
    refusing on it would encode an unsupported model. Printed before sampling
    because the floors can pass on a loaded host that then fails on drift.
    """
    load = quietness_record.get("loadavg")
    count = quietness_record.get("cpu_count")
    one_minute = load[0] if isinstance(load, (list, tuple)) and load else None
    print(
        f"load {load} over {count} cpus (rung: "
        f"{quietness_record.get('cpu_count_rung')})"
    )
    if (
        isinstance(one_minute, (int, float))
        and isinstance(count, int)
        and one_minute > count
    ):
        print(
            f"⚠ the host is oversubscribed ({one_minute:.1f} > {count}). The "
            f"instrument floors may still pass, but drift is the diagnostic "
            f"that fails on a host which is not in a steady state — consider "
            f"waiting for the machine to settle before spending the session."
        )


def floors_hold(
    entry: PlatformEntry,
    *,
    bash_floor_ms: float,
    true_floor_ms: float,
    attempts_used: int,
) -> tuple[bool, bool]:
    """Report whether the instrument floors clear their gate, and may retry.

    A breach is a precondition failure, not a note: a session that cannot reach
    the calibrated floors is not measuring the same instrument.
    """
    holds = (
        bash_floor_ms <= entry.bash_floor_ms
        and true_floor_ms <= entry.true_floor_ms
    )
    return (holds, retry_budget(attempts_used, cap=FLOOR_RETRY_CAP))


def assess_drift(
    baseline: Sequence[float], variant: Sequence[float], *, rng: random.Random
) -> dict[str, object]:
    """Judge the session's drift against a band derived from its own null.

    Records the superseded constant's verdict alongside, so a reader can see
    whether the change of basis changed the outcome.
    """
    observed = drift_statistic(baseline, variant)
    band = drift_band_from_permutation(
        baseline,
        variant,
        permutations=DRIFT_PERMUTATIONS,
        quantile=DRIFT_QUANTILE,
        rng=rng,
    )
    significance = drift_significance(
        baseline, variant, permutations=DRIFT_PERMUTATIONS, rng=rng
    )
    return {
        "observed": observed,
        "band": band,
        "quantile": DRIFT_QUANTILE,
        "permutations": DRIFT_PERMUTATIONS,
        "significance": significance,
        "holds": abs(observed) <= band,
        "holds_under_superseded_constant": drift_verdict(
            0.0, observed, band=SUPERSEDED_DRIFT_BAND
        ),
        "superseded_band": SUPERSEDED_DRIFT_BAND,
    }


def budget_closes(
    terms: Sequence[Interval], observed_median: float, attempts_used: int
) -> object:
    return residual_verdict(terms, observed_median, attempts_used)


def observed_chip(diagnostics: DiagnosticRunner) -> str:
    """Read the chip's brand string, not `platform.processor()`.

    On darwin `platform.processor()` returns `"arm"`, which no calibration
    provenance can meaningfully agree or disagree with: floors are calibrated
    per chip generation, and only the brand string carries that distinction. On
    linux `lscpu -J` reports the brand under a "Model name" field, so its first
    line is the literal `{`; the JSON is parsed rather than read line one, or no
    recorded chip could ever match it.
    """
    try:
        brand = diagnostics(
            ["sysctl", "-n", "machdep.cpu.brand_string"]
        ).strip()
    except FileNotFoundError, PermissionError:
        brand = ""
    if brand:
        return brand.splitlines()[0]
    for argv in (["lscpu", "-J"], ["lscpu"]):
        try:
            model = _lscpu_model_name(diagnostics(argv).strip())
        except FileNotFoundError, PermissionError:
            continue
        if model:
            return model
    return platform.processor() or platform.machine()


def _lscpu_model_name(output: str) -> str:
    """Pull the CPU brand from `lscpu -J` JSON or a plain `lscpu` listing."""
    if output.startswith("{"):
        try:
            return _model_name_from_lscpu_json(json.loads(output))
        except json.JSONDecodeError:
            return ""
    for line in output.splitlines():
        field, separator, value = line.partition(":")
        if separator and field.strip() == "Model name":
            return value.strip()
    return ""


def _model_name_from_lscpu_json(payload: object) -> str:
    """Find the "Model name" field's data anywhere in the `lscpu -J` tree.

    `lscpu` nests the brand under the vendor's children on some releases and
    reports it at the top level on others, so the whole tree is walked.
    """
    if isinstance(payload, dict):
        field = payload.get("field")
        if isinstance(field, str) and field.rstrip(":").strip() == "Model name":
            data = payload.get("data")
            return data.strip() if isinstance(data, str) else ""
        candidates: list[object] = list(payload.values())
    elif isinstance(payload, list):
        candidates = list(payload)
    else:
        return ""
    for child in candidates:
        found = _model_name_from_lscpu_json(child)
        if found:
            return found
    return ""


CARGO_BUILD_TARGET_ENV = "CARGO_BUILD_TARGET"
MUSL_LINKER_ENV = "CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_LINKER"
MUSL_RUNNER_ENV = "CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_RUNNER"


def build_target_triple(
    diagnostics: DiagnosticRunner, *, env: Mapping[str, str]
) -> str:
    """Report the triple cargo builds for, honouring `CARGO_BUILD_TARGET`.

    The same override `decompose_terms` inherits, so the recorded triple is the
    one the throughput figure was actually built for.
    """
    override = env.get(CARGO_BUILD_TARGET_ENV)
    if override:
        return override
    try:
        report = diagnostics(["rustc", "-vV"])
    except FileNotFoundError, PermissionError:
        return "unknown"
    for line in report.splitlines():
        if line.startswith("host:"):
            return line.split(":", 1)[1].strip()
    return "unknown"


def _tool_line(diagnostics: DiagnosticRunner, argv: Sequence[str]) -> str:
    try:
        output = diagnostics(argv)
    except FileNotFoundError, PermissionError:
        return "unknown"
    return output.splitlines()[0] if output.strip() else "unknown"


def build_provenance(
    diagnostics: DiagnosticRunner, *, env: Mapping[str, str]
) -> dict[str, str]:
    """Record the build toolchain the cross-target throughput figure rests on.

    Probed through the diagnostic runner and the ambient environment so a
    committed record can reconstruct how the artefact was built. A tool absent
    from this host records `unknown`, since most are provisioned only on the
    linux guest.
    """
    linker = env.get(MUSL_LINKER_ENV) or "musl-gcc"
    return {
        "target_triple": build_target_triple(diagnostics, env=env),
        "cargo": _tool_line(diagnostics, ["cargo", "--version"]),
        "rustc": _tool_line(diagnostics, ["rustc", "--version"]),
        "musl_linker": _tool_line(diagnostics, [linker, "--version"]),
        "cross_target_runner": env.get(MUSL_RUNNER_ENV, ""),
        "musl_tools": _tool_line(
            diagnostics, ["dpkg-query", "-W", "-f=${Version}", "musl-tools"]
        ),
        "mise": _tool_line(diagnostics, ["mise", "--version"]),
    }


def record_provenance(
    session: MeasurementSession, rig: Rig, entry: PlatformEntry | None
) -> dict[str, object]:
    """Gather everything the figures are read against, verdict or not."""
    quietness_record = quietness(session.host, entry)
    report_load(quietness_record)
    tools = {
        "fast": tool_provenance(rig.fast_farm, session.diagnostics),
        "fallback": tool_provenance(rig.fallback_farm, session.diagnostics),
    }
    provenance: dict[str, object] = {
        "quietness": quietness_record,
        "tools": tools,
        "build": build_provenance(session.diagnostics, env=session.host.env()),
        "interpreter": {
            "executable": sys.executable,
            "version": sys.version,
            "clock": str(time.get_clock_info("perf_counter")),
            "seed": SEED,
        },
        "host": {
            "system": platform.system(),
            "machine": platform.machine(),
            "release": platform.release(),
            "platform": platform.platform(),
        },
        "dirname_spawns": observed_dirname_spawns(rig),
    }
    if entry is not None:
        calibration = observed_calibration(
            entry, tools["fast"], chip=observed_chip(session.diagnostics)
        )
        provenance["calibration"] = calibration
        print(f"calibration: {calibration['note']}")
    return provenance


def observed_calibration(
    entry: PlatformEntry, tools: Mapping[str, object], *, chip: str
) -> dict[str, object]:
    """Compare this host against the entry's calibration provenance.

    A provenance disagreement demotes the verdict to uncalibrated context, so
    this is evaluated during the run rather than left as an unreached helper.
    """

    def version_of(tool: str) -> str:
        record = tools.get(tool)
        if isinstance(record, dict):
            return str(record.get("version", "unknown"))
        return "unknown"

    bash = version_of("bash")
    shasum = version_of(FALLBACK_BACKEND)
    unconfirmed = unconfirmed_calibration_fields(
        entry, observed_chip=chip, observed_bash=bash, observed_shasum=shasum
    )
    return {
        "observed": {"chip": chip, "bash": bash, "shasum": shasum},
        "recorded": asdict(entry.calibration) if entry.calibration else None,
        "unconfirmed": unconfirmed,
        "holds": not unconfirmed,
        "note": calibration_note(entry, chip=chip, bash=bash, shasum=shasum),
    }


def calibration_note(
    entry: PlatformEntry, *, chip: str, bash: str, shasum: str
) -> str:
    """State whether this host is judged by numbers calibrated for it."""
    unconfirmed = unconfirmed_calibration_fields(
        entry, observed_chip=chip, observed_bash=bash, observed_shasum=shasum
    )
    if not unconfirmed:
        return "calibrated"
    return "uncalibrated for this host — " + "; ".join(unconfirmed)


def percentile_of(values: Sequence[float], quantile: float) -> float:
    return percentile(values, quantile)


def measure_floors(
    runner: MeasurementRunner,
    *,
    floor_script: Path,
    farm: Path,
    cwd: Path,
    temp_root: Path,
    samples: int = FLOOR_SAMPLES,
) -> tuple[float, float]:
    """Median cost of a trivial bash script and of `true`, in milliseconds.

    Resolved through the farm the samples are taken under, so floor and
    measurement share an instrument. Taken before and after sampling, the pair
    being the cheapest witness that the instrument did not move.
    """
    environment = farm_environment(farm, temp_root=temp_root)
    bash = farm / "bash"
    true = farm / "true"
    if not true.exists():
        raise PreconditionFailureError(
            f"no `true` in the farm at {farm} — the floor cannot be measured"
        )
    bash_samples = [
        runner([str(bash), str(floor_script)], cwd=cwd, env=environment)
        for _ in range(samples)
    ]
    true_samples = [
        runner([str(true)], cwd=cwd, env=environment) for _ in range(samples)
    ]
    return (
        median([sample.elapsed_ms for sample in bash_samples]),
        median([sample.elapsed_ms for sample in true_samples]),
    )


@dataclass(frozen=True)
class LauncherTerms:
    """The launcher-side warm-path terms plus the size they were timed over."""

    terms: dict[str, Interval]
    asset_bytes: int | None


def decompose_terms(
    plugin_root: Path, *, version: str, subbinary: str = "vcs"
) -> LauncherTerms:
    """Re-measure the launcher-side warm-path terms in this same session.

    One term is measured by a replica of a private method; the caveat is on the
    test that reports it.
    """
    environment = dict(os.environ)
    environment["ACCELERATOR_MEASURE_CACHE_ROOT"] = str(plugin_root / "bin")
    environment["ACCELERATOR_MEASURE_VERSION"] = version
    environment["ACCELERATOR_MEASURE_SUBBINARY"] = subbinary
    completed = subprocess.run(
        [
            "cargo",
            "test",
            "--release",
            "--manifest-path",
            str(plugin_root / "cli/Cargo.toml"),
            "-p",
            "accelerator",
            "--test",
            "warm_terms",
            "--",
            "--ignored",
            "--nocapture",
        ],
        check=False,
        capture_output=True,
        text=True,
        env=environment,
    )
    if completed.returncode != 0:
        raise PreconditionFailureError(
            f"the term harness failed:\n{completed.stderr[-2000:]}"
        )
    return LauncherTerms(
        terms=parse_term_report(completed.stdout),
        asset_bytes=parse_asset_bytes(completed.stdout),
    )


def parse_asset_bytes(stdout: str) -> int | None:
    """Read the sub-binary's size from the harness's trailing line.

    The `verifier::sha256_hex` throughput is `asset_bytes / (median_ms * 1000)`
    in decimal MB/s, so the size is persisted rather than divided by hand.
    """
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("{") and '"asset_bytes"' in stripped:
            return int(json.loads(stripped)["asset_bytes"])
    return None


def parse_term_report(stdout: str) -> dict[str, Interval]:
    """Parse the term harness's JSON lines into intervals by term name."""
    terms: dict[str, Interval] = {}
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped.startswith("{") or '"term"' not in stripped:
            continue
        payload = json.loads(stripped)
        terms[payload["term"]] = Interval(
            point=payload["median_ms"],
            lower=payload["p2_5_ms"],
            upper=payload["p97_5_ms"],
        )
    return terms


def measure_digest_bracket(
    runner: MeasurementRunner,
    *,
    farm: Path,
    cwd: Path,
    temp_root: Path,
    targets: Sequence[Path],
    samples: int = FLOOR_SAMPLES,
    backend: str = FAST_BACKEND,
) -> float:
    """Cost of the bootstrap's two digest substitutions, directly.

    A `bash -c` bracket marginal over an empty body. The digests are asserted
    because an absent backend makes the substitution empty rather than failing
    the script, so an unmeasured bracket would return a plausible small number.
    """
    environment = farm_environment(farm, temp_root=temp_root)
    bash = str(farm / "bash")
    invocation = (
        f"{FALLBACK_BACKEND} -a 256"
        if backend == FALLBACK_BACKEND
        else FAST_BACKEND
    )
    body = "; ".join(
        f"{invocation} \"{target}\" | awk '{{print $1}}'" for target in targets
    )
    loaded = [
        runner([bash, "-c", body], cwd=cwd, env=environment)
        for _ in range(samples)
    ]
    digests = loaded[0].stdout.split()
    if len(digests) != len(targets) or not all(
        len(digest) == SHA256_HEX_LENGTH for digest in digests
    ):
        raise PreconditionFailureError(
            f"the {backend} bracket computed {digests} rather than "
            f"{len(targets)} digests — the backend is missing from the farm at "
            f"{farm}, and the timing would be of a failed lookup: "
            f"{loaded[0].stderr[:200]}"
        )
    empty = [
        runner([bash, "-c", ":"], cwd=cwd, env=environment)
        for _ in range(samples)
    ]
    return median([s.elapsed_ms for s in loaded]) - median(
        [s.elapsed_ms for s in empty]
    )


def ancestor_pids(diagnostics: DiagnosticRunner) -> set[int]:
    """Every pid from this process up to init.

    The driving session is an ancestor several frames up, so excluding
    `getpid`/`getppid` alone would count it as a competitor and refuse the run.
    """
    pids: set[int] = set()
    current = os.getpid()
    while current > 1 and current not in pids:
        pids.add(current)
        try:
            parent = diagnostics(["ps", "-o", "ppid=", "-p", str(current)])
        except FileNotFoundError, PermissionError:
            break
        if not parent.strip().isdigit():
            break
        current = int(parent.strip())
    return pids


def concurrent_sessions(diagnostics: DiagnosticRunner) -> list[str]:
    """List Claude Code sessions other than the one driving this run.

    Matched on the executable name exactly: a command-line match also catches
    the desktop app's helpers and any command mentioning the word. A concurrent
    session can flip a cached inode, failing an integrity witness for a benign
    reason indistinguishable from tampering.
    """
    try:
        listing = diagnostics(["pgrep", "-x", "claude"])
    except FileNotFoundError, PermissionError:
        return []
    own = ancestor_pids(diagnostics)
    return [
        line.strip()
        for line in listing.splitlines()
        if line.strip().isdigit() and int(line.strip()) not in own
    ]


def tool_provenance(
    farm: Path, diagnostics: DiagnosticRunner
) -> dict[str, dict[str, str]]:
    """Every farm link's target realpath and version, re-probed through it.

    Re-probed through the farm rather than trusted from the pre-build probe: a
    mise shim re-resolves its version from the config found at the cwd, and the
    sampling cwd is outside every mise config. A fallback-absent host never
    builds the fallback farm, so an absent farm records an empty set rather than
    aborting.
    """
    record: dict[str, dict[str, str]] = {}
    try:
        links = sorted(farm.iterdir())
    except FileNotFoundError:
        return record
    for link in links:
        try:
            version = diagnostics([str(link), "--version"])
        except FileNotFoundError, PermissionError, subprocess.SubprocessError:
            version = "unknown"
        record[link.name] = {
            "target": str(link.resolve()),
            "version": version.splitlines()[0] if version else "unknown",
        }
    return record


def plugin_version(plugin_root: Path) -> str:
    payload = json.loads(
        (plugin_root / ".claude-plugin/plugin.json").read_text()
    )
    return str(payload["version"])


def jj_pin(plugin_root: Path) -> str:
    """Read the `jj` version `mise.toml` pins.

    Asserted rather than merely recorded: the fixture's colocation flag is
    justified by one release's default, so a differently versioned `jj` could
    change which mode the fixture is in.
    """
    import tomllib

    tools = tomllib.loads((plugin_root / "mise.toml").read_text())["tools"]
    return str(tools["jj"])


LAUNCHER_PACKAGE = "accelerator"
LAUNCHER_TARGET = "aarch64-apple-darwin"
VCS_PACKAGE = "accelerator-vcs"

PERSONAL_CONFIG = ".accelerator/config.local.md"
TRACKED_WARNING = "is tracked by version control"
UNCHECKED_NOTE = "was not checked"
# Port 9 is discard, which nothing on a development host listens on, so a
# release fetch is refused at connect rather than timing out.
REFUSING_RELEASE_URL = "http://127.0.0.1:9/"
SUMMARY_ARGS = ("config", "summary", "--format=hook")
SUMMARY_WARMUPS = 3
SUMMARY_RUNS = 20
MEASURED_REF = "measured"
FIXTURE_IDENTITY = {
    "GIT_AUTHOR_NAME": "Measure",
    "GIT_AUTHOR_EMAIL": "measure@example.invalid",
    "GIT_COMMITTER_NAME": "Measure",
    "GIT_COMMITTER_EMAIL": "measure@example.invalid",
    "JJ_USER": "Measure",
    "JJ_EMAIL": "measure@example.invalid",
}


@dataclass(frozen=True)
class Host:
    model: str
    os: str
    load: tuple[float, float, float]

    def describe(self) -> str:
        one, five, fifteen = self.load
        return (
            f"{self.model}, {self.os}, load {one:.2f} {five:.2f} {fifteen:.2f}"
        )


def observed_host(diagnostics: DiagnosticRunner) -> Host:
    try:
        model = diagnostics(["sysctl", "-n", "hw.model"]).strip()
    except FileNotFoundError, PermissionError:
        model = ""
    return Host(
        model=model or platform.machine(),
        os=platform.platform(),
        load=os.getloadavg(),
    )


def launcher_size_report(path: Path, size: int, host: Host) -> str:
    return f"launcher size: {size} bytes ({path})\nhost: {host.describe()}"


@unique
class CacheMode(StrEnum):
    COLD = "cold"
    WARM = "warm"


def _jj_init(
    copy: Path, *, colocate: bool, extra: Sequence[str] = ()
) -> list[str]:
    return [
        "jj",
        "--config",
        f"git.colocate={'true' if colocate else 'false'}",
        "git",
        "init",
        "--quiet",
        *extra,
        str(copy),
    ]


def initialise_commands(kind: RepositoryKind, root: Path) -> list[list[str]]:
    if kind is RepositoryKind.GIT:
        return [["git", "init", "--quiet", str(root)]]
    return [_jj_init(root, colocate=kind is RepositoryKind.COLOCATED_JJ)]


def track_commands(kind: RepositoryKind, root: Path) -> list[list[str]]:
    """Track the personal config even where the repository ignores it."""
    if kind is RepositoryKind.GIT:
        return [
            [
                "git",
                "-C",
                str(root),
                "add",
                "--force",
                str(root / PERSONAL_CONFIG),
            ],
            ["git", "-C", str(root), "commit", "--quiet", "-m", "track"],
        ]
    return [
        [
            "jj",
            "-R",
            str(root),
            "file",
            "track",
            "--include-ignored",
            str(root / PERSONAL_CONFIG),
        ],
        ["jj", "-R", str(root), "commit", "--quiet", "-m", "track"],
    ]


def write_personal_config(root: Path) -> None:
    """Write a personal config the launcher reads rather than ignores.

    Owner-only, because a group- or world-readable personal config is ignored
    before its tracking is ever reported.
    """
    path = root / PERSONAL_CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\nwork:\n  integration: jira\n---\n")
    path.chmod(0o600)


def commit_argv(kind: RepositoryKind, source: Path, revision: str) -> list[str]:
    if kind is RepositoryKind.GIT:
        return [
            "git",
            "-C",
            str(source),
            "rev-parse",
            "--verify",
            f"{revision}^{{commit}}",
        ]
    return [
        "jj",
        "-R",
        str(source),
        "log",
        "--ignore-working-copy",
        "--no-graph",
        "-r",
        revision,
        "-T",
        "commit_id",
    ]


def store_argv(kind: RepositoryKind, source: Path) -> list[str]:
    if kind is RepositoryKind.GIT:
        return ["git", "-C", str(source), "rev-parse", "--absolute-git-dir"]
    return [
        "jj",
        "-R",
        str(source),
        "git",
        "root",
        "--ignore-working-copy",
    ]


def fetch_commands(
    source_store: Path, commit: str, store: Path
) -> list[list[str]]:
    """Copy one commit's history out of the source, never writing to it."""
    return [
        ["git", "init", "--quiet", "--bare", str(store)],
        [
            "git",
            "-C",
            str(store),
            "fetch",
            "--quiet",
            str(source_store),
            f"{commit}:refs/heads/{MEASURED_REF}",
        ],
    ]


def checkout_commands(
    kind: RepositoryKind, store: Path, copy: Path
) -> list[list[str]]:
    clone = [
        "git",
        "clone",
        "--quiet",
        "--branch",
        MEASURED_REF,
        str(store),
        str(copy),
    ]
    if kind is RepositoryKind.GIT:
        return [clone]
    if kind is RepositoryKind.COLOCATED_JJ:
        return [clone, _jj_init(copy, colocate=True)]
    return [
        _jj_init(copy, colocate=False, extra=("--git-repo", str(store))),
        ["jj", "-R", str(copy), "new", "--quiet", MEASURED_REF],
    ]


@dataclass(frozen=True)
class LargeRepository:
    path: Path
    revision: str
    commit: str
    kind: RepositoryKind
    index_entries: int
    operations: int | None

    def describe(self) -> str:
        operations = (
            "" if self.operations is None else f", {self.operations} operations"
        )
        return (
            f"large repository {self.path} at {self.revision} "
            f"({self.commit}): {self.kind}, "
            f"{self.index_entries} index entries{operations}"
        )


def summary_environment(
    *, temp_root: Path, cache: Path, vcs_binary: Path
) -> dict[str, str]:
    """Build the environment a summary is timed under.

    Tracking is pinned to the locally built `vcs` binary, and any release
    fetch is refused, so before and after time the same question rather than
    a network round trip.
    """
    home = temp_root / "home"
    return {
        "PATH": "/usr/bin:/bin",
        "LC_ALL": "C",
        "LANG": "C",
        "TZ": "UTC",
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CEILING_DIRECTORIES": ceiling_directories(temp_root),
        "ACCELERATOR_CACHE_DIR": str(cache),
        "ACCELERATOR_VCS_BIN": str(vcs_binary),
        "ACCELERATOR_RELEASE_BASE_URL": REFUSING_RELEASE_URL,
    }


def require_tracked_warning(result: RunResult) -> None:
    """Refuse a figure that did not time the in-repository tracking answer."""
    if result.exit_code != 0:
        raise PreconditionFailureError(
            f"the summary exited {result.exit_code}: {result.stderr}"
        )
    if UNCHECKED_NOTE in result.stdout:
        raise PreconditionFailureError(
            "the summary reports tracking as not checked, so the figure "
            "would time a refused fetch rather than the tracking answer"
        )
    if TRACKED_WARNING not in result.stdout:
        raise PreconditionFailureError(
            f"the summary carries no tracked-file warning: {result.stdout}"
        )


@dataclass(frozen=True)
class SummarySetting:
    cwd: Path
    env: Mapping[str, str]


def summary_measurement_runner(
    argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]
) -> RunResult:
    """Time one run with no stdin, as the SessionStart hook invokes it."""
    started = time.perf_counter()
    completed = subprocess.run(
        list(argv),
        check=False,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        cwd=cwd,
        env=dict(env),
    )
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return RunResult(
        stdout=completed.stdout,
        stderr=completed.stderr,
        exit_code=completed.returncode,
        elapsed_ms=elapsed_ms,
    )


def time_summaries(
    launcher: Path,
    mode: CacheMode,
    prepare: Callable[[], SummarySetting],
    runner: MeasurementRunner,
    *,
    warmups: int = SUMMARY_WARMUPS,
    runs: int = SUMMARY_RUNS,
) -> list[float]:
    """Time the summary, discarding warm-ups.

    A cold run prepares a fresh cache and repository copy for every
    invocation; a warm run prepares one and repeats against it.
    """
    argv = [str(launcher), *SUMMARY_ARGS]
    setting: SummarySetting | None = None
    samples: list[float] = []
    for index in range(warmups + runs):
        if setting is None or mode is CacheMode.COLD:
            setting = prepare()
        result = runner(argv, cwd=setting.cwd, env=setting.env)
        require_tracked_warning(result)
        if index >= warmups:
            samples.append(result.elapsed_ms)
    return samples


@dataclass(frozen=True)
class LatencyFigure:
    kind: RepositoryKind
    mode: CacheMode
    summary: Summary

    def describe(self) -> str:
        return (
            f"{self.kind} {self.mode}: median {self.summary.median:.2f} ms, "
            f"p90 {self.summary.p90:.2f} ms (n={self.summary.n})"
        )


def summary_latency_report(
    figures: Sequence[LatencyFigure],
    host: Host,
    large: tuple[LargeRepository, Sequence[LatencyFigure]] | None,
) -> str:
    lines = ["summary latency", f"host: {host.describe()}"]
    lines += [figure.describe() for figure in figures]
    if large is not None:
        record, large_figures = large
        lines.append(record.describe())
        lines += [f"large {figure.describe()}" for figure in large_figures]
    return "\n".join(lines)


def _fixture_environment(scratch: Path) -> dict[str, str]:
    ambient = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("ACCELERATOR_", "JJ_", "GIT_"))
    }
    home = scratch / "home"
    return {
        **ambient,
        **FIXTURE_IDENTITY,
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CEILING_DIRECTORIES": ceiling_directories(scratch),
    }


def _run_checked(argv: Sequence[str], *, env: Mapping[str, str]) -> str:
    completed = subprocess.run(
        list(argv), check=False, capture_output=True, text=True, env=dict(env)
    )
    if completed.returncode != 0:
        raise PreconditionFailureError(
            f"{' '.join(argv)} exited {completed.returncode}: "
            f"{completed.stderr.strip()}"
        )
    return completed.stdout.strip()


def _track_personal_config(
    kind: RepositoryKind, root: Path, env: Mapping[str, str]
) -> None:
    write_personal_config(root)
    for argv in track_commands(kind, root):
        _run_checked(argv, env=env)


def build_summary_fixture(
    kind: RepositoryKind, root: Path, env: Mapping[str, str]
) -> Path:
    root.mkdir(parents=True)
    for argv in initialise_commands(kind, root):
        _run_checked(argv, env=env)
    _track_personal_config(kind, root, env)
    return root


def _lines(output: str) -> int:
    return len([line for line in output.splitlines() if line])


def snapshot_large_repository(
    source: Path, revision: str, scratch: Path, env: Mapping[str, str]
) -> tuple[LargeRepository, Path]:
    kind = repository_kind(source)
    commit = _run_checked(commit_argv(kind, source, revision), env=env)
    source_store = Path(_run_checked(store_argv(kind, source), env=env))
    store = scratch / "large-store.git"
    copy = scratch / "large-template"
    for argv in [
        *fetch_commands(source_store, commit, store),
        *checkout_commands(kind, store, copy),
    ]:
        _run_checked(argv, env=env)
    _track_personal_config(kind, copy, env)
    if kind.is_jj:
        entries = _run_checked(
            ["jj", "-R", str(copy), "file", "list", "--ignore-working-copy"],
            env=env,
        )
        operations: int | None = _lines(
            _run_checked(
                [
                    "jj",
                    "-R",
                    str(copy),
                    "op",
                    "log",
                    "--ignore-working-copy",
                    "--no-graph",
                    "-T",
                    'id ++ "\\n"',
                ],
                env=env,
            )
        )
    else:
        entries = _run_checked(["git", "-C", str(copy), "ls-files"], env=env)
        operations = None
    record = LargeRepository(
        path=source,
        revision=revision,
        commit=commit,
        kind=kind,
        index_entries=_lines(entries),
        operations=operations,
    )
    return record, copy


def summary_preparer(
    template: Path, mode: CacheMode, *, scratch: Path, vcs_binary: Path
) -> Callable[[], SummarySetting]:
    """Prepare a repository copy and an empty launcher cache per call."""
    prepared = 0

    def prepare() -> SummarySetting:
        nonlocal prepared
        prepared += 1
        run_root = scratch / f"{template.name}-{mode}-{prepared}"
        copy = run_root / "repository"
        shutil.copytree(template, copy, symlinks=True)
        cache = run_root / "cache"
        cache.mkdir()
        return SummarySetting(
            cwd=copy,
            env=summary_environment(
                temp_root=scratch, cache=cache, vcs_binary=vcs_binary
            ),
        )

    return prepare


def _figures_for(
    kind: RepositoryKind,
    template: Path,
    *,
    launcher: Path,
    vcs_binary: Path,
    scratch: Path,
    runner: MeasurementRunner,
) -> list[LatencyFigure]:
    figures = []
    for mode in CacheMode:
        prepare = summary_preparer(
            template, mode, scratch=scratch, vcs_binary=vcs_binary
        )
        samples = time_summaries(launcher, mode, prepare, runner)
        figures.append(LatencyFigure(kind, mode, summarise(samples)))
    return figures


def measure_summary_latency(
    *,
    launcher: Path,
    vcs_binary: Path,
    large: tuple[Path, str] | None,
    runner: MeasurementRunner = summary_measurement_runner,
) -> str:
    host = observed_host(ambient_diagnostic_runner)
    with tempfile.TemporaryDirectory() as temporary:
        scratch = Path(temporary).resolve()
        (scratch / "home").mkdir()
        env = _fixture_environment(scratch)
        figures: list[LatencyFigure] = []
        for kind in RepositoryKind:
            template = build_summary_fixture(
                kind, scratch / f"template-{kind}", env
            )
            figures += _figures_for(
                kind,
                template,
                launcher=launcher,
                vcs_binary=vcs_binary,
                scratch=scratch,
                runner=runner,
            )
        large_figures = None
        if large is not None:
            source, revision = large
            record, template = snapshot_large_repository(
                source.resolve(), revision, scratch, env
            )
            large_figures = (
                record,
                _figures_for(
                    record.kind,
                    template,
                    launcher=launcher,
                    vcs_binary=vcs_binary,
                    scratch=scratch,
                    runner=runner,
                ),
            )
    return summary_latency_report(figures, host, large_figures)


@task(name="launcher-size")
def launcher_size(context: Context) -> None:
    """Report the stripped release launcher's size for the shipped target."""
    context.run(
        f"cargo build --manifest-path {CLI_WORKSPACE_CARGO_TOML} --release "
        f"--locked --target {LAUNCHER_TARGET} -p {LAUNCHER_PACKAGE}"
    )
    binary = CLI_TARGET_DIR / LAUNCHER_TARGET / "release" / LAUNCHER_PACKAGE
    host = observed_host(ambient_diagnostic_runner)
    print(launcher_size_report(binary, binary.stat().st_size, host))


@task(name="summary-latency")
def summary_latency(
    context: Context,
    repository: str | None = None,
    revision: str | None = None,
) -> None:
    """Time the SessionStart config summary, cold and warm, per engine.

    `--repository` with `--revision` also times a snapshot of that revision
    of a realistically sized repository.
    """
    if (repository is None) != (revision is None):
        raise Exit("--repository and --revision are given together", code=1)
    context.run(
        f"cargo build --manifest-path {CLI_WORKSPACE_CARGO_TOML} --release "
        f"-p {LAUNCHER_PACKAGE} -p {VCS_PACKAGE}"
    )
    release = CLI_TARGET_DIR / "release"
    large = (
        None
        if repository is None or revision is None
        else (Path(repository), revision)
    )
    print(
        measure_summary_latency(
            launcher=release / LAUNCHER_PACKAGE,
            vcs_binary=release / VCS_PACKAGE,
            large=large,
        )
    )


def measure_build_with(
    make_settings: Callable[[], BuildSettings],
    make_ports: Callable[[Path], BuildPorts],
) -> None:
    """Run one build session, write its record and print its summary.

    Settings are built first, so a flag refusal happens before any port
    exists; ports are built inside the mapped region, so a directory that
    is no checkout exits with a sentence rather than a traceback.
    """
    try:
        settings = make_settings()
        ports = make_ports(settings.root)
        with unwinding_signals():
            outcome = measure_build(settings, ports)
            written = write_measured_build(
                outcome.measured, root=settings.root, keep=settings.keep
            )
    except MeasurementRefusedError as error:
        raise Exit(str(error), code=1) from error
    print(
        summary_report(
            outcome, record_path=written.record, kept_path=written.kept
        )
    )


@task(
    name="build",
    iterable=["ide_pattern", "isolate"],
    help={
        "runs": (
            "Timed runs (default 3), after a priming run unless "
            "--cache-state is cold."
        ),
        "keep": (
            "Also write the record under meta/measurements/ for "
            "committing, unless it holds a fetch failure."
        ),
        "host_settings": (
            "Label for the host settings already in force; nothing is "
            "changed. none, devtools or devtools+ide-exclusion (default "
            "unspecified): Developer Tools in System Settings > Privacy "
            "& Security, and the IDE's excluded folders."
        ),
        "ide_pattern": (
            "Regex searched in each process's full command line, "
            "replacing the IntelliJ and RustRover defaults; anchor it on "
            "the main executable, e.g. '/Contents/MacOS/clion(?:\\s|$)'. "
            "Repeat for several."
        ),
        "isolate": "Run this task alone with --skip-deps; repeat for several.",
        "cache_state": (
            "warm-no-op (default), incremental or cold. incremental "
            "touches cli/kernel/src/lib.rs before every timed run; cold "
            "skips priming and deletes cli/target, "
            "cli/visualiser/frontend/node_modules, "
            "cli/visualiser/frontend/dist and "
            "cli/visualiser/frontend/dist.swap before every timed run."
        ),
    },
)
def build(
    context: Context,
    runs: int = 3,
    keep: bool = False,
    host_settings: str = str(HostSettings.UNSPECIFIED),
    ide_pattern: list[str] | None = None,
    isolate: list[str] | None = None,
    cache_state: str = str(BuildCacheState.WARM_NO_OP),
) -> None:
    """Time a build: a priming run, then N timed runs.

    The build is `default`, or with `--isolate` each named task run alone.
    `--cache-state cold` skips priming and deletes the build's caches
    before every timed run, taking about 25 minutes at `--runs 3`.

    Writes `.accelerator-measure/build/<run-id>/`; `--keep` also writes the
    record under `meta/measurements/` for the operator to commit, unless it
    holds a fetch failure. macOS only. Exits 0 whenever it writes a record,
    even if a measured task failed.
    """
    del context
    measure_build_with(
        lambda: BuildSettings.of(
            root=REPO_ROOT,
            runs=runs,
            keep=keep,
            host_settings=host_settings,
            ide_patterns=ide_pattern or (),
            isolate=isolate or (),
            cache_state=cache_state,
        ),
        real_ports,
    )


@task(
    name="compare-builds",
    positional=["previous", "current"],
    iterable=["task"],
    help={
        "previous": "The earlier build record, a measure:build record.json.",
        "current": "The later build record, compared with the earlier.",
        "task": (
            "Also compare this task's duration and nextest phase; repeat "
            "for several."
        ),
    },
)
def compare_builds(
    context: Context,
    previous: str,
    current: str,
    task: list[str] | None = None,
) -> None:
    """Compare two build records: the changes and whether they compare.

    The first line names every condition that differs between the records,
    the host-settings label included, or says the conditions match. Then
    the wall-clock and each tracked process's CPU-seconds, each change with
    its ratio and noise verdict, the task-set difference and the cargo unit
    totals, when each record's runs agree on them. `--task` adds that
    task's duration and nextest phase. Exits 0 whenever both records parse,
    whether or not they compare.
    """
    del context
    try:
        records = read_record(Path(previous)), read_record(Path(current))
    except MeasurementRefusedError as error:
        raise Exit(str(error), code=1) from error
    print(
        comparison_report(compare_records(*records, tasks=task or ())), end=""
    )


@task(
    name="test-durations",
    iterable=["log", "binary", "charge", "served_by"],
    help={
        "record": (
            "A measure:build run id; reads its run-*-test_unit_cli.log "
            "under .accelerator-measure/build/<run id>/."
        ),
        "log": (
            "An alone-run log, or a glob of them, instead of a record; "
            "repeat for several."
        ),
        "binary": "A nextest binary id to report; repeat for several.",
        "charge": (
            "'<binary> <checker>=<binary> <target>': add the checker "
            "test's duration to the target's in each run; repeat for "
            "several."
        ),
        "served_by": (
            "'<binary>=<family>': add that shared fixture family's build "
            "time to the binary's test-seconds in each run; repeat for "
            "several."
        ),
    },
)
def per_test_durations(
    context: Context,
    record: str | None = None,
    log: list[str] | None = None,
    binary: list[str] | None = None,
    charge: list[str] | None = None,
    served_by: list[str] | None = None,
) -> None:
    """Print per-test durations, each run's then the median across runs.

    For each `--binary`: every test's figures, the total test-seconds and
    the slowest test. Then each shared fixture family's build time, and,
    for a record, each run's phase end and last three finishers.
    """
    del context
    if not binary:
        raise Exit("name at least one --binary", code=1)
    try:
        figures = DurationFigures(
            runs=timed_runs(
                record=(
                    None
                    if record is None
                    else REPO_ROOT / RUN_DIRECTORY_ROOT / record
                ),
                logs=log or (),
            ),
            charges=[Charge.parse(each) for each in charge or ()],
            served_by=dict(parse_served_by(each) for each in served_by or ()),
        )
        print(duration_report(figures, binary), end="")
    except MeasurementRefusedError as error:
        raise Exit(str(error), code=1) from error


DEFAULT_CI_REPOSITORY = "atomicinnovation/accelerator"


@contextmanager
def counted_refusals() -> Iterator[CountingTransport]:
    transport = CountingTransport(ci_timing_wiring.live_transport())
    try:
        yield transport
    except CiTimingRefusedError as error:
        raise Exit(str(error), code=1) from error
    finally:
        sys.stdout.flush()
        print(f"API requests: {transport.request_count}", file=sys.stderr)


def _signatures(signatures: str | None) -> Signatures:
    return load_signatures(
        SIGNATURES_FILE if signatures is None else Path(signatures)
    )


_SIGNATURES_HELP = (
    "The failure signatures to match failed jobs with (default "
    "tasks/shared/ci_timing/failure_signatures.toml)."
)


def _preserved_copies_root(copies: str | None) -> Path | None:
    if copies is None:
        return None
    root = Path(copies)
    default = REPO_ROOT / CI_COPIES_ROOT
    return None if root.resolve() == default.resolve() else root


def _copy_source(copies: str | None) -> CopySource:
    preserved = _preserved_copies_root(copies)
    if preserved is None:
        return CopySource(REPO_ROOT / CI_COPIES_ROOT, writable=True)
    return CopySource(preserved, writable=False)


def _read_only_copy_source(copies: str | None) -> CopySource:
    preserved = _preserved_copies_root(copies)
    if preserved is None:
        return CopySource(
            REPO_ROOT / CI_COPIES_ROOT, writable=False, filled_by_ci_run=True
        )
    return CopySource(preserved, writable=False)


_COPIES_HELP = (
    "Read a preserved copies root instead of "
    ".accelerator-measure/ci/; it is never written to."
)


def _conclusion_text(conclusion: Reading[JobConclusion]) -> str:
    if isinstance(conclusion, Reported):
        return conclusion.value
    return f"not reported ({conclusion.reason})"


@task(
    name="ci-run",
    positional=["run"],
    help={
        "run": "The run to read: <run-id>, or <run-id>/<attempt>.",
        "offline": "Read the saved copy only; make no request.",
        "copies": _COPIES_HELP,
        "record": (
            "Where to write the record (default "
            ".accelerator-measure/ci/<run-id>/attempt-<n>/record.json, "
            "whichever root the copy was read from)."
        ),
        "signatures": _SIGNATURES_HELP,
        "repository": (
            f"The repository the run belongs to (default "
            f"{DEFAULT_CI_REPOSITORY})."
        ),
    },
)
def ci_run(
    context: Context,
    run: str,
    offline: bool = False,
    copies: str | None = None,
    record: str | None = None,
    signatures: str | None = None,
    repository: str = DEFAULT_CI_REPOSITORY,
) -> None:
    """Read a GitHub Actions run attempt into a saved copy and its record.

    Fetches only what the copy under `.accelerator-measure/ci/` lacks, builds
    the CI run record from the copy alone, writes it, then lists each job's
    conclusion. Writes `API requests: <n>` to stderr, on success and on
    refusal alike.
    """
    del context
    with counted_refusals() as transport:
        source = _copy_source(copies)
        built = record_for(
            repository,
            RunReference.parse(run),
            transport,
            source,
            offline=offline,
            signatures=_signatures(signatures),
        )
        address = RunAddress(built.repository, built.run_id, built.attempt)
        written = (
            REPO_ROOT / default_record_path(address)
            if record is None
            else Path(record)
        )
        write_record(built, written)
        print(f"Run {address}")
        print(
            f"Copy: {source.attempt_directory(address.run_id, address.attempt)}"
        )
        print(f"Record: {written}")
        if built.provisional:
            print(
                "Provisional: taken while an environment approval was "
                "pending; read it again once the run completes"
            )
        for job in built.jobs:
            print(f"  {job.name}: {_conclusion_text(job.conclusion)}")


@task(
    name="compare-ci",
    iterable=["baseline", "candidate", "set_aside"],
    help={
        "baseline": (
            "A baseline run: <run-id>, or <run-id>/<attempt>. Repeat once "
            "per run."
        ),
        "candidate": (
            "A candidate run: <run-id>, or <run-id>/<attempt>. Repeat once "
            "per run."
        ),
        "os": "The stratum's OS: ubuntu, macos or macos-intel.",
        "cpus": "The stratum's runner CPU count; required with --os macos.",
        "figure": f"The figure under test: {FIGURE_UNDER_TEST_FORMS}.",
        "qualifying_only": (
            "Compare only qualifying runs, listing the rest as left out."
        ),
        "pooled_stratum": (
            "Judge the whole stratum as one pool by the rule from before "
            "speed classes, ignoring runner speed and reading no "
            "calibration; the report and document say the comparison was "
            "pooled. It exists only for the one exception the PP-1014 epic "
            "records, PP-1017."
        ),
        "set_aside": (
            "The GitHub job ID of a job in a --baseline or --candidate run "
            "that ci-experiment:push set aside for a re-run, as "
            "ci-experiment:runs lists it beside the run; the job is left "
            "out of everything the comparison judges. Repeat once per job."
        ),
        "offline": "Read saved copies only; make no request.",
        "copies": _COPIES_HELP,
        "signatures": _SIGNATURES_HELP,
        "repository": (
            f"The repository the runs belong to (default "
            f"{DEFAULT_CI_REPOSITORY})."
        ),
        "json": "Print the versioned comparison document as JSON instead.",
    },
)
def compare_ci(
    context: Context,
    baseline: list[str] | None = None,
    candidate: list[str] | None = None,
    os: str | None = None,
    cpus: str | None = None,
    figure: str | None = None,
    qualifying_only: bool = False,
    pooled_stratum: bool = False,
    set_aside: list[str] | None = None,
    offline: bool = False,
    copies: str | None = None,
    signatures: str | None = None,
    repository: str = DEFAULT_CI_REPOSITORY,
    json: bool = False,
) -> None:
    """Compare a baseline and a candidate set of runs under the decision rule.

    Rebuilds each run's record from its saved copy, fetching what a copy
    lacks unless --offline, places every admitted job of one OS and
    CPU-count stratum in a runner speed class of
    tasks/shared/ci_timing/runner_speed_calibration.toml, and judges the
    jobs, tasks and critical paths of each class on its own, and the lanes'
    test counts over the whole stratum. Prints each class's spreads per arm
    and verdict, the test-count guard, what was left out and why, and the
    verdict. With --pooled-stratum, judges the stratum as one pool instead.
    Each job named by --set-aside is left out of everything judged and
    listed as set aside. Every verdict exits 0.
    """
    del context
    with counted_refusals() as transport:
        stratum = Stratum.parse(os, cpus)
        if figure is None:
            raise Exit(
                f"name the figure under test with --figure: "
                f"{FIGURE_UNDER_TEST_FORMS}",
                code=1,
            )
        figure_under_test = FigureUnderTest.parse(figure)
        set_aside_job_ids = job_ids_from(set_aside or ())
        source = _copy_source(copies)
        failure_signatures = _signatures(signatures)

        def records(references: list[str] | None) -> list[CiRunRecord]:
            return [
                record_for(
                    repository,
                    RunReference.parse(reference),
                    transport,
                    source,
                    offline=offline,
                    signatures=failure_signatures,
                )
                for reference in references or ()
            ]

        baseline_runs = records(baseline)
        candidate_runs = records(candidate)
        set_aside_jobs = SetAsideJobs.named(
            set_aside_job_ids, [*baseline_runs, *candidate_runs]
        )
        if pooled_stratum:
            comparison = compare_arms_pooled(
                baseline_runs,
                candidate_runs,
                stratum,
                figure_under_test,
                qualifying_only=qualifying_only,
                set_aside=set_aside_jobs,
            )
        else:
            comparison = compare_arms(
                baseline_runs,
                candidate_runs,
                stratum,
                figure_under_test,
                qualifying_only=qualifying_only,
                set_aside=set_aside_jobs,
                classification=partial(
                    classification_for,
                    calibration_file=load_calibration_file(
                        RUNNER_SPEED_CALIBRATION_FILE
                    ),
                ),
            )
        print(
            comparison_text(comparison)
            if json
            else arm_comparison_report(comparison),
            end="",
        )


def _calibration_runs(
    experiment: str, references: Sequence[RunReference], *, offline: bool
) -> CalibrationRuns:
    run_ids = [reference.run_id for reference in references]
    try:
        if offline:
            return offline_calibration_runs(
                experiment, local_attempt_history(), run_ids=run_ids
            )
        ports = live_calibration_ports()
        return experiment_calibration_runs(
            experiment,
            attempt_branches=ports.attempt_branches,
            run_tracker=ports.run_tracker,
            now=ports.now,
            narrowed_to=run_ids,
        )
    except ExperimentRefusedError as refusal:
        raise Exit(str(refusal), code=1) from refusal


def _runs_to_read(
    runs: CalibrationRuns, references: Sequence[RunReference]
) -> list[tuple[RunReference, RunRead]]:
    arms = {run.run_id: run.arm for run in runs.runs}
    named = references or [RunReference(run.run_id, None) for run in runs.runs]
    return [
        (
            reference,
            RunRead(
                str(reference),
                None
                if arms.get(reference.run_id) is None
                else ComparisonArm(str(arms[reference.run_id])),
            ),
        )
        for reference in named
    ]


@task(
    name="calibrate-speed",
    iterable=["run"],
    help={
        "experiment": "Required. The A/A calibration experiment's slug.",
        "run": (
            "A run of the experiment to read: <run-id>, or "
            "<run-id>/<attempt>. Repeat once per run. Without it, every "
            "settled run of the experiment is read; with --offline it is "
            "required."
        ),
        "os": "Required. The stratum's OS: ubuntu, macos or macos-intel.",
        "cpus": "The stratum's runner CPU count; required with --os macos.",
        "write": (
            "Write the stratum's entry into "
            "tasks/shared/ci_timing/runner_speed_calibration.toml when the "
            "result has one."
        ),
        "offline": (
            "Read the experiment's attempts as last fetched and the saved "
            "copies only; make no request."
        ),
        "copies": _COPIES_HELP,
        "signatures": _SIGNATURES_HELP,
        "repository": (
            f"The repository the runs belong to (default "
            f"{DEFAULT_CI_REPOSITORY})."
        ),
    },
)
def calibrate_speed(
    context: Context,
    experiment: str | None = None,
    run: list[str] | None = None,
    os: str | None = None,
    cpus: str | None = None,
    write: bool = False,
    offline: bool = False,
    copies: str | None = None,
    signatures: str | None = None,
    repository: str = DEFAULT_CI_REPOSITORY,
) -> None:
    """Calibrate a stratum's runner speed classes from an A/A experiment.

    Resolves the experiment's runs through the harness, rebuilds each run's
    record from its saved copy, fetching what a copy lacks unless
    --offline, groups the warm repetitions by their release-guard time and
    finds the probe part that separates the groups. Prints every
    repetition, each part's guard band and gaps, and the result. Writes
    the stratum's entry only with --write. Every result exits 0.
    """
    del context
    with counted_refusals() as transport:
        if experiment is None:
            raise Exit("name the experiment with --experiment", code=1)
        stratum = Stratum.parse(os, cpus)
        references = [RunReference.parse(each) for each in run or ()]
        runs = _calibration_runs(experiment, references, offline=offline)
        source = _copy_source(copies)
        failure_signatures = _signatures(signatures)
        to_read = _runs_to_read(runs, references)
        records = [
            record_for(
                repository,
                reference,
                transport,
                source,
                offline=offline,
                signatures=failure_signatures,
            )
            for reference, _ in to_read
        ]
        result = calibrate(
            calibration_repetitions(records, stratum, SPEED_GROUPING_TASK),
            None
            if runs.toward_the_target is None
            else {
                ComparisonArm(str(arm)): count
                for arm, count in runs.toward_the_target.items()
            },
        )
        print(
            calibration_report(
                experiment, stratum, [read for _, read in to_read], result
            ),
            end="",
        )
        entry = entry_of(result, stratum, experiment)
        path = RUNNER_SPEED_CALIBRATION_FILE
        if not write:
            print(would_write_line(entry, result, stratum, path))
        elif entry is None:
            print(nothing_written_line(result, stratum))
        else:
            replaced = write_calibration_entry(path, entry)
            print(written_line(entry, path, replaced))


def _records_by_reference(
    references: Iterable[RunReference],
    repository: str,
    transport: CountingTransport,
    source: CopySource,
    *,
    offline: bool,
    signatures: Signatures,
) -> dict[RunReference, CiRunRecord | UnreadableRun]:
    records: dict[RunReference, CiRunRecord | UnreadableRun] = {}
    for reference in references:
        try:
            records[reference] = record_for(
                repository,
                reference,
                transport,
                source,
                offline=offline,
                signatures=signatures,
            )
        except CiTimingRefusedError as error:
            records[reference] = UnreadableRun(str(error))
    return records


@task(
    name="check-ci-accuracy",
    help={
        "offline": "Read saved copies only; make no request.",
        "copies": _COPIES_HELP,
        "repository": (
            f"The repository the reference runs belong to (default "
            f"{DEFAULT_CI_REPOSITORY})."
        ),
    },
)
def check_ci_accuracy(
    context: Context,
    offline: bool = False,
    copies: str | None = None,
    repository: str = DEFAULT_CI_REPOSITORY,
) -> None:
    """Check the tool reproduces every figure of the reference-runs appendix.

    Reads each reference run attempt the way measure:ci-run does, judges
    every figure of tasks/shared/ci_timing/reference_figures.toml against
    its record, and prints a line per figure, a tally and the failing
    figures again. Exits 1 when any figure fails.
    """
    del context
    with counted_refusals() as transport:
        figures = load_reference_figures(REFERENCE_FIGURES_FILE)
        records = _records_by_reference(
            runs_read_by(figures),
            repository,
            transport,
            _copy_source(copies),
            offline=offline,
            signatures=_signatures(None),
        )
        report = evaluate(figures, records)
        print(accuracy_report(report), end="")
        if not report.passed:
            raise Exit(code=1)


DEFAULT_RELEASE_WORKFLOW = ".github/workflows/main.yml"


@task(
    name="estimate-release",
    iterable=["run"],
    help={
        "run": (
            "A Main run to estimate from: <run-id>, or <run-id>/<attempt>. "
            "Required; repeat once per run."
        ),
        "workflow": (
            f"The workflow file to estimate (default "
            f"{DEFAULT_RELEASE_WORKFLOW})."
        ),
        "allowances": (
            f"The release step allowances file (default "
            f"{RELEASE_STEP_ALLOWANCES_FILE.relative_to(REPO_ROOT)})."
        ),
        "offline": "Read saved copies only; make no request.",
        "copies": f"{_COPIES_HELP} Cited runs are re-read from this root too.",
        "signatures": _SIGNATURES_HELP,
        "repository": (
            f"The repository the runs belong to (default "
            f"{DEFAULT_CI_REPOSITORY})."
        ),
    },
)
def estimate_release(
    context: Context,
    run: list[str] | None = None,
    workflow: str | None = None,
    allowances: str | None = None,
    offline: bool = False,
    copies: str | None = None,
    signatures: str | None = None,
    repository: str = DEFAULT_CI_REPOSITORY,
) -> None:
    """Estimate the release time from approval to publication.

    Walks the release path of the workflow file from the approval to the
    release job, times each step the prerelease job also runs by its median
    over the named Main runs' saved copies, and each release-only step by
    its allowance, re-reading a cited run from the same copies root. Prints
    the estimate beside the aim. Exits 0 whenever it estimates, complete or
    not.
    """
    del context
    with counted_refusals() as transport:
        if not run:
            raise NoRunsNamedError
        workflow_name = workflow or DEFAULT_RELEASE_WORKFLOW
        release_workflow = read_workflow_file(
            Path(workflow) if workflow else REPO_ROOT / workflow_name
        )
        release_step_allowances = load_release_step_allowances(
            Path(allowances) if allowances else RELEASE_STEP_ALLOWANCES_FILE
        )
        source = _copy_source(copies)
        failure_signatures = _signatures(signatures)
        runs = [
            run_under_its_workflow_for(
                repository,
                RunReference.parse(reference),
                transport,
                source,
                offline=offline,
                signatures=failure_signatures,
            )
            for reference in run
        ]
        cited_runs = _records_by_reference(
            {
                allowance.evidence.run
                for allowance in release_step_allowances
                if isinstance(allowance.evidence, MeasurementCitation)
            },
            repository,
            transport,
            source,
            offline=offline,
            signatures=failure_signatures,
        )
        estimate = estimate_release_time(
            workflow_name,
            release_workflow,
            runs,
            release_step_allowances,
            cited_runs,
        )
        print(release_estimate_report(estimate), end="")


def _measurement_path(path: str | None, name: str) -> Path:
    return Path(path) if path else REPO_ROOT / MEASUREMENTS_RELATIVE / name


def _inventory_sources(
    copies: str | None, choices: str | None
) -> InventorySources:
    return InventorySources(
        copies=_read_only_copy_source(copies),
        choices=_measurement_path(choices, CHOICES_FILE_NAME),
        signatures=_signatures(None),
    )


@task(
    name="baseline-inventory",
    help={
        "copies": _COPIES_HELP,
        "choices": (
            "The operator's recorded choices (default "
            "meta/measurements/PP-1014-baseline-inventory-choices.json)."
        ),
        "output": (
            "The directory holding the inventory file, its per-leaf test "
            "files under PP-1014-baseline-inventory/tests/ and the index "
            "(default meta/measurements/)."
        ),
        "check": (
            "Write nothing; fail if the files in --output differ from "
            "what would be written, or if an unlisted test file is in "
            "the test directory."
        ),
    },
)
def baseline_inventory(
    context: Context,
    copies: str | None = None,
    choices: str | None = None,
    output: str | None = None,
    check: bool = False,
) -> None:
    """Regenerate the baseline inventory of CI checks, tests and timings.

    Reads every run the recorded choices name from its saved copy, offline,
    confirms their recorded ancestry against the checkout's history, and
    writes the inventory file PP-1014-baseline-inventory.json, its per-leaf
    test files under PP-1014-baseline-inventory/tests/ and the index
    PP-1014-baseline-inventory.md. With --check it writes nothing and exits 1
    when any file differs, or an unlisted test file is present.
    Writes `API requests: 0` to stderr.
    """
    del context
    with counted_refusals() as transport:
        sources = _inventory_sources(copies, choices)
        files = inventory_files(
            sources,
            transport,
            baseline_inventory_wiring.live_ancestry(REPO_ROOT),
        )
        directory = (
            REPO_ROOT / MEASUREMENTS_RELATIVE
            if output is None
            else Path(output)
        )
        if check:
            check_inventory_files(files, sources, directory)
        else:
            write_inventory_files(files, directory)


def _named_commits(
    removed: list[str] | None,
    renamed: list[str] | None,
    baseline: BaselineInventory,
) -> list[NamedCommit]:
    return [
        named_commit(kind, argument, baseline)
        for kind, arguments in (
            (OrdinaryChange.REMOVED, removed),
            (OrdinaryChange.RENAMED, renamed),
        )
        for argument in arguments or ()
    ]


def _records_and_unread(
    runs: Sequence[str],
    repository: str,
    transport: CountingTransport,
    source: CopySource,
    *,
    offline: bool,
    signatures: Signatures,
) -> tuple[list[CiRunRecord], list[UnreadRun]]:
    records: list[CiRunRecord] = []
    unread: list[UnreadRun] = []
    for run in runs:
        try:
            records.append(
                record_for(
                    repository,
                    RunReference.parse(run),
                    transport,
                    source,
                    offline=offline,
                    signatures=signatures,
                )
            )
        except CiTimingRefusedError as error:
            unread.append(UnreadRun(run, str(error)))
    return records, unread


@task(
    name="check-coverage",
    iterable=["run", "removed", "renamed"],
    help={
        "run": (
            "A run to judge: <run-id>, or <run-id>/<attempt>. Repeat once "
            "per run."
        ),
        "removed": (
            "A baseline reference an ordinary commit removed: "
            "'<leaf>|<os>|<identity>=<full commit SHA>' (quote it, since "
            "it holds |). The removal also lowers its lane's expected "
            "count. Repeat for several. Adds to the experiment ledger's "
            "ordinary change records."
        ),
        "renamed": (
            "A baseline reference an ordinary commit renamed: "
            "'<leaf>|<os>|<identity>=<full commit SHA>' (quote it, since "
            "it holds |). The lane's expected count stays, and its new "
            "name is not checked. Repeat for several. Adds to the "
            "experiment ledger's ordinary change records."
        ),
        "inventory": (
            "The baseline inventory (default "
            "meta/measurements/PP-1014-baseline-inventory.json)."
        ),
        "ledger": (
            "The experiment ledger whose gate changes and ordinary change "
            "records apply (default "
            "meta/measurements/PP-1014-experiment-ledger.md)."
        ),
        "checkout": (
            "The jj or git checkout whose history is read (default the "
            "working repository)."
        ),
        "offline": "Read saved copies only; make no request.",
        "copies": _COPIES_HELP,
        "signatures": _SIGNATURES_HELP,
        "repository": (
            f"The repository the runs belong to (default "
            f"{DEFAULT_CI_REPOSITORY})."
        ),
        "mapping": (
            "Also print how every baseline test and check is accounted for."
        ),
        "json": "Print the versioned coverage document as JSON instead.",
    },
)
def check_coverage(
    context: Context,
    run: list[str] | None = None,
    removed: list[str] | None = None,
    renamed: list[str] | None = None,
    inventory: str | None = None,
    ledger: str | None = None,
    checkout: str | None = None,
    offline: bool = False,
    copies: str | None = None,
    signatures: str | None = None,
    repository: str = DEFAULT_CI_REPOSITORY,
    mapping: bool = False,
    json: bool = False,
) -> None:
    """Check a set of CI runs still covers the PP-1014 baseline inventory.

    Rebuilds each run's record from its saved copy, fetching what a copy
    lacks unless --offline, applies the ledger's gate changes, its ordinary
    change records and the named ordinary removals and renames, and lists
    every baseline test or check that no longer runs and every lane whose
    count fell. Exits 1 when coverage is lost.
    """
    del context
    with counted_refusals() as transport:
        if not run:
            raise NoRunsNamedError
        sources = CoverageSources(
            inventory=_measurement_path(inventory, INVENTORY_FILE_NAME),
            ledger=_measurement_path(ledger, LEDGER_FILE_NAME),
        )
        baseline = read_inventory(sources.inventory)
        experiment_ledger = read_experiment_ledger(sources.ledger, baseline)
        arguments = _named_commits(removed, renamed, baseline)
        records, unread = _records_and_unread(
            run,
            repository,
            transport,
            _copy_source(copies),
            offline=offline,
            signatures=_signatures(signatures),
        )
        history = baseline_coverage_wiring.live_history(
            Path(checkout) if checkout else REPO_ROOT
        )
        coverage = judge_coverage(
            baseline,
            experiment_ledger,
            arguments,
            records,
            unread,
            history,
            baseline_coverage_wiring.live_test_layouts(history),
        )
        print(
            coverage_document_text(
                coverage_document(coverage, sources, mapping=mapping)
            )
            if json
            else coverage_report(coverage, sources, mapping=mapping),
            end="",
        )
        if not coverage.holds:
            raise Exit(code=1)
