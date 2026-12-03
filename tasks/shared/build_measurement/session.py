"""One ``measure:build`` session: priming, timed runs, then analysis.

Every log is captured to disk before anything is analysed, so whatever ends
a session early leaves the logs taken so far behind.
"""

import datetime as dt
import shlex
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, ExitStack
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import Protocol

from tasks.shared.build_measurement.analysis import (
    BuildResult,
    CapturedInvocation,
    CapturedRun,
    CapturedSession,
    analyse_session,
)
from tasks.shared.build_measurement.cache_states import BuildCacheState
from tasks.shared.build_measurement.cpu_load import cpu_readings, idle_load
from tasks.shared.build_measurement.errors import (
    HistoryError,
    OrphanedBuildError,
    TrashNotRemovedError,
    UnknownTaskError,
)
from tasks.shared.build_measurement.fetch_failures import fetch_failures
from tasks.shared.build_measurement.host import (
    HostDescription,
    MiseDescription,
    observed_build_host,
    observed_mise,
    require_macos,
)
from tasks.shared.build_measurement.locations import RUN_DIRECTORY_ROOT
from tasks.shared.build_measurement.measured_build import (
    CommitMatch,
    PrimingRun,
)
from tasks.shared.build_measurement.provenance import (
    History,
    differing_paths,
    measured_commit,
)
from tasks.shared.build_measurement.record import run_id
from tasks.shared.build_measurement.record_model import NoReading
from tasks.shared.build_measurement.reports import (
    Preflight,
    SessionOutcome,
    notices_report,
    preflight_report,
    run_end_line,
)
from tasks.shared.build_measurement.session_notices import (
    FoundTrash,
    SessionNotice,
    UnremovedTrash,
    dev_launcher_notices,
)
from tasks.shared.build_measurement.settings import (
    DEFAULT_TASK,
    BuildSettings,
    Priming,
    SessionRun,
    TimedRun,
    log_name,
    trash_name,
)
from tasks.shared.build_measurement.task_graph import TaskGraph
from tasks.shared.build_measurement.timeline import (
    StampedLine,
    tasks_mise_reported_failing,
)
from tasks.shared.build_measurement.tracked_processes import (
    IDE,
    PS_ARGV,
    TrackedProcess,
    matching_commands,
    running_tracked,
)
from tasks.shared.clock import Clock
from tasks.shared.diagnostics import DiagnosticRunner

IDLE_SAMPLE_SECONDS = 30.0
IDLE_LOG = "idle-iostat.log"
CPU_LOG_SUFFIX = "-iostat"
PROCESS_LOG_SUFFIX = "-ps"


class BuildRunner(Protocol):
    def run(
        self, argv: Sequence[str], *, epoch: float, log: Path
    ) -> BuildResult: ...


class RunningSampler(Protocol):
    def stop(self) -> tuple[StampedLine, ...]: ...


class Sampler(Protocol):
    def start(self, *, epoch: float, log: Path) -> RunningSampler: ...


class ProcessSampler(Protocol):
    def start(
        self,
        *,
        epoch: float,
        log: Path,
        tracked: Sequence[TrackedProcess],
    ) -> RunningSampler: ...


@dataclass(frozen=True, slots=True)
class OrphanedBuild:
    pgid: int
    members: tuple[tuple[int, str], ...]
    path: Path


class BuildGroup(Protocol):
    def remember(self, pgid: int, create_time: float) -> None: ...
    def forget(self) -> None: ...
    def orphaned(self) -> OrphanedBuild | None: ...


class Workspace(Protocol):
    def has_dev_launcher_marker(self) -> bool: ...
    def verify(self, state: BuildCacheState) -> None: ...
    def prepare_timed_run(self, state: BuildCacheState, *, trash: Path) -> None:
        """Leaves every deletion in place when it raises."""
        ...

    def remove_trash(self, trash: Path) -> UnremovedTrash | None: ...
    def leftover_trash(self) -> tuple[FoundTrash, ...]: ...


@dataclass(frozen=True, slots=True)
class BuildPorts:
    system: Callable[[], str]
    build: BuildRunner
    cpu_sampler: Sampler
    process_sampler: ProcessSampler
    history: History
    diagnostics: DiagnosticRunner
    kernel_hostname: Callable[[], str]
    mise_tasks: Callable[[], str]
    clock: Clock
    utc_now: Callable[[], dt.datetime]
    progress: Callable[[str], None]
    session_lock: Callable[[], AbstractContextManager[None]]
    build_group: BuildGroup
    workspace: Workspace


def _require_known(tasks: Sequence[str], graph: TaskGraph) -> None:
    unknown = graph.unknown(tasks)
    if unknown:
        raise UnknownTaskError(
            [(task, graph.closest_to(task)) for task in unknown]
        )


def measure_build(settings: BuildSettings, ports: BuildPorts) -> SessionOutcome:
    require_macos(ports.system())
    graph = TaskGraph.parse(ports.mise_tasks())
    _require_known(settings.scope.isolated_tasks, graph)
    ports.workspace.verify(settings.cache_state)
    with ports.session_lock():
        orphan = ports.build_group.orphaned()
        if orphan is not None:
            raise OrphanedBuildError(orphan.pgid, orphan.members, orphan.path)
        return _Session(settings, ports, graph).run()


def _listed(paths: Sequence[Path]) -> str:
    *others, last = (str(path) for path in paths)
    return f"{', '.join(others)} and {last}" if others else last


def _run_hostname(host: HostDescription, ports: BuildPorts) -> str:
    return (
        host.hostname
        if isinstance(host.hostname, str)
        else (ports.kernel_hostname())
    )


@dataclass(frozen=True, slots=True)
class _Provenance:
    commit: str
    start_changes: tuple[str, ...]
    mise: MiseDescription


class _Session:
    def __init__(
        self, settings: BuildSettings, ports: BuildPorts, graph: TaskGraph
    ) -> None:
        self.settings = settings
        self.ports = ports
        self.graph = graph
        self.started_at = ports.utc_now().replace(microsecond=0)
        self.host = observed_build_host(ports.diagnostics)
        self.run_id = run_id(
            self.started_at,
            _run_hostname(self.host, ports),
            cache_state=settings.cache_state,
            host_settings=settings.host_settings,
            mode=settings.scope.mode,
        )
        self.run_directory = RUN_DIRECTORY_ROOT / self.run_id
        self.logs = settings.root / self.run_directory
        self.has_deleted = False
        self.unremoved: UnremovedTrash | None = None

    def run(self) -> SessionOutcome:
        self.logs.mkdir(parents=True)
        self._progress(f"run directory: {self.logs}")
        try:
            with ExitStack() as exit_reports:
                return self._measure(exit_reports)
        except BaseException:
            self._progress(
                f"stopped; the logs captured so far are in {self.logs}"
            )
            raise

    def _progress(self, line: str) -> None:
        self.ports.progress(line)

    def _measure(self, exit_reports: ExitStack) -> SessionOutcome:
        provenance = self._provenance()
        self._preflight(provenance)
        idle_load_percent = self._idle_load()
        priming = self._priming()
        runs, notices = self._timed_runs(exit_reports)
        captured = CapturedSession(
            run_id=self.run_id,
            run_directory=self.run_directory,
            started_at=self.started_at,
            settings=self.settings,
            commit=CommitMatch.of(
                provenance.commit,
                at_start=not provenance.start_changes,
                at_end=self._matches_at_end(provenance.commit),
            ),
            host=self.host,
            mise=provenance.mise,
            idle_load_percent=idle_load_percent,
            task_set=tuple(sorted(self.graph.closure(DEFAULT_TASK))),
            priming=priming,
            runs=runs,
        )
        return SessionOutcome(
            measured=analyse_session(captured),
            keep=self.settings.keep,
            notices=notices,
        )

    def _provenance(self) -> _Provenance:
        history = self.ports.history
        commit = measured_commit(history)
        return _Provenance(
            commit=commit,
            start_changes=differing_paths(history, commit),
            mise=observed_mise(self.ports.diagnostics),
        )

    def _preflight(self, provenance: _Provenance) -> None:
        tracked = self.settings.tracked
        running, ide_commands = self._tracked_now(tracked)
        state = self.settings.cache_state
        workspace = self.ports.workspace
        self._progress(
            preflight_report(
                Preflight(
                    commit=provenance.commit,
                    differing_paths=provenance.start_changes,
                    host_settings=self.settings.host_settings,
                    power_source=self.host.power.source,
                    mise_jobs=provenance.mise.jobs,
                    tracked=tracked,
                    running=running,
                    ide_commands=ide_commands,
                    keep=self.settings.keep,
                    touches=self._absolute(state.touches),
                    deletions=self._absolute(state.deletions),
                    leftover_trash=workspace.leftover_trash(),
                    dev_launcher_marker=workspace.has_dev_launcher_marker(),
                )
            )
        )

    def _absolute(self, paths: tuple[Path, ...]) -> tuple[Path, ...]:
        return tuple(self.settings.root / path for path in paths)

    def _tracked_now(
        self, tracked: tuple[TrackedProcess, ...]
    ) -> tuple[tuple[str, ...] | NoReading, tuple[str, ...]]:
        try:
            ps_output = self.ports.diagnostics(PS_ARGV)
        except FileNotFoundError, PermissionError:
            return NoReading(argv=PS_ARGV), ()
        return running_tracked(ps_output, tracked), tuple(
            command
            for each in tracked
            if each.name == IDE
            for command in matching_commands(ps_output, each)
        )

    def _idle_load(self) -> float | None:
        ports = self.ports
        self._progress(f"idle sampling: {IDLE_SAMPLE_SECONDS:.0f} s")
        with ExitStack() as stack:
            sampler = ports.cpu_sampler.start(
                epoch=ports.clock.now(), log=self.logs / IDLE_LOG
            )
            stack.callback(sampler.stop)
            ports.clock.sleep(IDLE_SAMPLE_SECONDS)
            lines = sampler.stop()
        load = idle_load(cpu_readings(lines))
        self._progress(
            "idle load: " + ("not sampled" if load is None else f"{load:.1f}%")
        )
        return load

    def _build(
        self, run: SessionRun, epoch: float
    ) -> tuple[CapturedInvocation, ...]:
        captured: list[CapturedInvocation] = []
        for invocation in self.settings.scope.invocations(self.graph):
            ready_from = self.ports.clock.now() - epoch
            log = self.logs / log_name(run, invocation.log_suffix)
            self._progress(f"  {shlex.join(invocation.argv)}: tail -f {log}")
            result = self.ports.build.run(invocation.argv, epoch=epoch, log=log)
            captured.append(
                CapturedInvocation(
                    result=result,
                    graph=invocation.graph,
                    reported=invocation.reported,
                    ready_from=ready_from,
                )
            )
        return tuple(captured)

    def _priming(self) -> PrimingRun | None:
        state = self.settings.cache_state
        if not state.primes:
            self._progress(f"priming skipped ({state})")
            return None
        self._progress("priming build")
        epoch = self.ports.clock.now()
        self._build(Priming(), epoch)
        wall_clock = self.ports.clock.now() - epoch
        self._progress(f"priming: {wall_clock:.1f} s (discarded)")
        return PrimingRun(wall_clock_seconds=wall_clock, discarded=True)

    def _timed_runs(
        self, exit_reports: ExitStack
    ) -> tuple[tuple[CapturedRun, ...], tuple[SessionNotice, ...]]:
        deletes = bool(self.settings.cache_state.deletions)
        if deletes:
            exit_reports.push(self._report_deletion_notices_on_failure)
        runs: list[CapturedRun] = []
        for number in range(1, self.settings.runs + 1):
            run = TimedRun(number)
            self._progress(f"timed run {number}/{self.settings.runs}")
            self._prepare(run)
            runs.append(self._timed_run(run))
            self._stop_if_trash_would_pile_up(run)
        return tuple(runs), self._deletion_notices() if deletes else ()

    def _report_deletion_notices_on_failure(
        self,
        failure: type[BaseException] | None,
        _error: BaseException | None,
        _traceback: TracebackType | None,
    ) -> bool:
        if failure is not None:
            notices = self._deletion_notices()
            if notices:
                self._progress(notices_report(notices))
        return False

    def _deletion_notices(self) -> tuple[SessionNotice, ...]:
        """Never raises, so it cannot replace the reason a session ended."""
        unremoved = () if self.unremoved is None else (self.unremoved,)
        return (
            *unremoved,
            *self._trash_found_besides(unremoved),
            *dev_launcher_notices(
                deleting=self.has_deleted,
                marker_present=self._dev_launcher_marker_present(),
            ),
        )

    def _trash_found_besides(
        self, reported: Sequence[UnremovedTrash]
    ) -> tuple[FoundTrash, ...]:
        reported_paths = {each.path for each in reported}
        try:
            return tuple(
                each
                for each in self.ports.workspace.leftover_trash()
                if each.path not in reported_paths
            )
        except OSError as error:
            self._progress(f"the cold trash could not be listed: {error}")
            return ()

    def _dev_launcher_marker_present(self) -> bool:
        try:
            return self.ports.workspace.has_dev_launcher_marker()
        except OSError as error:
            self._progress(
                f"the dev launcher marker could not be checked: {error}"
            )
            return True

    def _stop_if_trash_would_pile_up(self, run: TimedRun) -> None:
        unremoved = self.unremoved
        if unremoved is None or run.number == self.settings.runs:
            return
        deletions = _listed(self.settings.cache_state.deletions)
        raise TrashNotRemovedError(
            f"stopped before timed run {run.number + 1}: the cold trash "
            f"from timed run {run.number} could not be removed "
            f"({unremoved.cause}), and each further cold run would leave "
            f"another copy of {deletions}; delete the trash listed above "
            "once the cause is fixed"
        )

    def _timed_run(self, run: TimedRun) -> CapturedRun:
        ports = self.ports
        epoch = ports.clock.now()
        with ExitStack() as stack:
            cpu = ports.cpu_sampler.start(
                epoch=epoch, log=self.logs / log_name(run, CPU_LOG_SUFFIX)
            )
            stack.callback(cpu.stop)
            processes = ports.process_sampler.start(
                epoch=epoch,
                log=self.logs / log_name(run, PROCESS_LOG_SUFFIX),
                tracked=self.settings.tracked,
            )
            stack.callback(processes.stop)
            invocations = self._build(run, epoch)
            wall_clock = ports.clock.now() - epoch
            captured = CapturedRun(
                number=run.number,
                invocations=invocations,
                cpu_lines=cpu.stop(),
                process_lines=processes.stop(),
                wall_clock_seconds=wall_clock,
            )
        self._progress(
            run_end_line(
                run.number,
                self.settings.runs,
                wall_clock,
                failed=tasks_mise_reported_failing(captured.build_lines),
                fetch_failures=fetch_failures(
                    captured.build_lines, run=run.number
                ),
                keep=self.settings.keep,
            )
        )
        return captured

    def _prepare(self, run: TimedRun) -> None:
        state = self.settings.cache_state
        workspace = self.ports.workspace
        trash = self.logs / trash_name(run)
        if not state.deletions:
            workspace.prepare_timed_run(state, trash=trash)
            return
        self._progress("  deleting before this run:")
        for path in state.deletions:
            self._progress(f"    {self.settings.root / path}")
        workspace.prepare_timed_run(state, trash=trash)
        self.has_deleted = True
        self.unremoved = workspace.remove_trash(trash)

    def _matches_at_end(self, commit: str) -> bool | None:
        try:
            differences = differing_paths(self.ports.history, commit)
        except HistoryError as error:
            self._progress(
                f"warning: the end-of-run match check failed: {error}"
            )
            return None
        return not differences
