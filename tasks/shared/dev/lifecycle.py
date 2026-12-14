"""Lifecycle orchestration for the unified dev task.

Dependency wiring (``DevDeps``), result types, and the up/stop/restart/status
orchestrators. This is the imperative coordinator that composes the dev-specific
modules (state, circus, endpoints, health) with the reusable shared helpers
(processes, locking, ports, polling, clock).
"""

import contextlib
import dataclasses
import datetime
import enum
import json
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Literal, NamedTuple, NoReturn, Protocol, assert_never

from tasks.shared.clock import Clock
from tasks.shared.dev.circus import (
    ArbiterSpec,
    LaunchHandle,
    StackMarker,
    Supervisor,
    SupervisorUnreachableError,
    dev_stack_marker,
    render_circus_ini,
)
from tasks.shared.dev.endpoints import ipc_socket_paths
from tasks.shared.dev.health import Health, evaluate_health, status_exit_code
from tasks.shared.dev.state import DevState, read_dev_state, write_dev_state
from tasks.shared.locking import workspace_lock
from tasks.shared.polling import wait_for_file
from tasks.shared.ports import free_port
from tasks.shared.processes import (
    ProcessGroupOps,
    is_safe_group_target,
    reap_orphaned_group,
    reap_session,
)


def _maybe_close(sup: Supervisor) -> None:
    close = getattr(sup, "close", None)
    if callable(close):
        with contextlib.suppress(Exception):
            close()


# ─── injected dependencies + result types ────────────────────


class DevProcessOps(ProcessGroupOps, Protocol):
    def group_member_pids(self, pgid: int) -> list[int]: ...

    def environment_of(self, pid: int) -> Mapping[str, str] | None: ...


@dataclasses.dataclass(frozen=True)
class DevDeps:
    """Injected collaborators + resolved paths for the orchestrators.

    Default-constructed by the ``@task`` adapters to the real circus /
    subprocess / psutil / time wiring; the unit tests build it with fakes.
    Bundling the paths here means ``bring_up`` never reaches into
    ``tasks/dev.py`` constants, so the render-then-launch ordering and
    directory side-effects live in one place.
    """

    client_factory: Callable[..., Supervisor]
    launcher: Callable[..., LaunchHandle]
    killer: DevProcessOps
    clock: Clock
    project_root: Path
    workspace_root: Path
    state_path: Path
    lock_path: Path
    dev_dir: Path
    pidfile: Path
    ini_path: Path
    server_info_path: Path
    server_pidfile: Path
    server_bin: Path
    frontend: Path
    diagnostic_log: Path
    env: dict[str, str] = dataclasses.field(default_factory=dict)
    npm_bin: str = "npm"
    node_bin: str = "node"
    free_port: Callable[[], int] = free_port
    probe_timeout: float = 2.0
    pidfile_timeout: float = 10.0
    readiness_timeout: float = 30.0
    frontend_active_timeout: float = 15.0
    # How long a watcher must stay active after first reporting active before
    # the start is accepted. Wall-clock, not a poll count: see start_frontend.
    frontend_settle: float = 0.5
    grace_quit: float = (
        5.0  # covers circus's own 2 s graceful_timeout + reaping
    )
    grace_kill: float = 2.0  # our SIGTERM grace before SIGKILL


WatcherName = Literal["server", "frontend"]
WATCHERS: tuple[WatcherName, ...] = ("server", "frontend")


class WatcherIdentity(NamedTuple):
    pid: int
    start_time: float


class UnidentifiedWatcher(enum.Enum):
    ARBITER_UNREACHABLE = "the arbiter could not be reached"
    NONE_LISTED = "the arbiter listed no process for it"
    EXITED = "it exited before it could be identified"


class MemberOwnership(enum.Enum):
    OURS = enum.auto()
    STRANGER = enum.auto()
    UNREADABLE = enum.auto()
    GONE = enum.auto()


class OrphanedGroup(NamedTuple):
    pgid: int
    ours: tuple[int, ...]
    strangers: tuple[int, ...]
    unreadable: tuple[int, ...]

    @property
    def holds_unproven_members(self) -> bool:
        return bool(self.strangers or self.unreadable)

    def left_running_report(self) -> str:
        return (
            f"Left process group {self.pgid} running: it outlived its "
            f"watcher but {self._why_left_running()}. Inspect it with "
            f"`pgrep -lg {self.pgid}`; if it belongs to this dev stack, stop "
            f"it with `kill -TERM -{self.pgid}`."
        )

    def _why_left_running(self) -> str:
        reasons: list[str] = []
        if self.strangers:
            reasons.append(
                "holds processes from outside this dev stack "
                f"{list(self.strangers)}"
            )
        if self.unreadable:
            reasons.append(
                "holds processes whose environment could not be read to "
                f"prove they belong to this dev stack {list(self.unreadable)}"
            )
        return " and ".join(reasons)


@dataclasses.dataclass
class UpResult:
    kind: str  # "started" | "reused" | "failed"
    frontend_url: str | None = None
    api_url: str | None = None
    api_port: int | None = None
    dev_dir: str | None = None
    message: str | None = None
    artifact: str | None = None
    left_running: tuple[OrphanedGroup, ...] = ()

    def preceded_by(self, stop: StopResult) -> UpResult:
        return dataclasses.replace(
            self, left_running=(*stop.left_running, *self.left_running)
        )


@dataclasses.dataclass
class StopResult:
    kind: str  # "clean" | "refused" | "survivor"
    pid: int | None = None
    message: str | None = None
    left_running: tuple[OrphanedGroup, ...] = ()


@dataclasses.dataclass
class StatusResult:
    health: Health
    exit_code: int
    lines: list[str]


@dataclasses.dataclass
class ReuseOutcome:
    action: str  # "reuse" | "proceed" | "abort"
    state: DevState | None = None
    stop_result: StopResult | None = None


@dataclasses.dataclass
class LaunchedArbiter:
    handle: LaunchHandle
    pid: int
    start_time: float
    state: DevState
    frontend_port: int
    frontend_url: str
    endpoint: str


# Cadence for the frontend-activation poll. Only an upper bound on how often
# the supervisor is asked; the deadline is what bounds the wait.
_FRONTEND_POLL_INTERVAL = 0.1
# How many trailing frontend.log lines a failed activation quotes back.
_LOG_TAIL = 5


class _UpAbortError(Exception):
    def __init__(self, result: UpResult) -> None:
        self.result = result


# ─── diagnostics ─────────────────────────────────────────────


def log_diagnostic(deps: DevDeps, message: str) -> None:
    """Append a timestamped ``dev:`` line to dev.log and echo it to stderr."""
    stamp = datetime.datetime.now(tz=datetime.UTC).isoformat(timespec="seconds")
    line = f"{stamp} dev: {message}"
    with contextlib.suppress(OSError):
        Path(deps.diagnostic_log).parent.mkdir(parents=True, exist_ok=True)
        with Path(deps.diagnostic_log).open("a") as handle:
            handle.write(line + "\n")
    print(line, file=sys.stderr)


def _truncate_diagnostic_log(deps: DevDeps) -> None:
    with contextlib.suppress(OSError):
        Path(deps.diagnostic_log).parent.mkdir(parents=True, exist_ok=True)
        Path(deps.diagnostic_log).write_text("")


def _truncate_diagnostic_log_unless_a_launch_is_writing(deps: DevDeps) -> None:
    with workspace_lock(deps.lock_path) as no_launch_running:
        if no_launch_running:
            _truncate_diagnostic_log(deps)


def _read_server_info(path: Path | str) -> dict[str, Any] | None:
    try:
        data = json.loads(Path(path).read_text())
    except OSError, ValueError:
        return None
    return data if isinstance(data, dict) else None


# ─── reuse / probe ───────────────────────────────────────────


def _probe_status(
    state: DevState, deps: DevDeps, *, timeout: float
) -> dict[str, str] | None:
    sup = deps.client_factory(state.endpoint, timeout=timeout)
    try:
        return sup.status()
    except SupervisorUnreachableError:
        return None
    finally:
        _maybe_close(sup)


def _arbiter_identity_ok(state: DevState, deps: DevDeps) -> bool:
    if state.arbiter_pid is None or state.arbiter_start_time is None:
        return False
    return deps.killer.is_alive(
        state.arbiter_pid
    ) and deps.killer.identity_matches(
        state.arbiter_pid, state.arbiter_start_time
    )


def reuse_or_teardown(state: DevState | None, deps: DevDeps) -> ReuseOutcome:
    """Lock-gated gate: reuse a healthy session, else tear the stale one down.

    Because the endpoint is a per-workspace ``ipc://`` socket, a reachable
    probe can only be *this* workspace's arbiter; the recorded identity is
    confirmed as belt-and-braces before reuse. A degraded/stale session is
    torn down; if teardown can't confirm death (survivor/refused) the caller
    fails fast rather than launching a competitor.
    """
    if state is None:
        return ReuseOutcome("proceed")
    statuses = _probe_status(state, deps, timeout=deps.probe_timeout)
    if (
        statuses is not None
        and evaluate_health(statuses) == Health.HEALTHY
        and (_arbiter_identity_ok(state, deps))
    ):
        return ReuseOutcome("reuse", state=state)
    result = teardown(state, deps, lock_held=True)
    if result.kind in ("survivor", "refused"):
        return ReuseOutcome("abort", stop_result=result)
    return ReuseOutcome("proceed", stop_result=result)


# ─── bring up ────────────────────────────────────────────────


def bring_up(deps: DevDeps, *, fresh_log: bool = True) -> UpResult:
    """Start (or reuse) the supervised dev stack.

    The orchestrator entry point.
    """
    with workspace_lock(deps.lock_path) as locked:
        if not locked:
            # Another `dev` is mid-launch in this workspace: re-probe and
            # reuse if it is now healthy, else fail fast (never race into a
            # duplicate).
            state = read_dev_state(deps.state_path)
            if state is not None:
                statuses = _probe_status(
                    state, deps, timeout=deps.probe_timeout
                )
                if (
                    statuses is not None
                    and evaluate_health(statuses) == Health.HEALTHY
                    and _arbiter_identity_ok(state, deps)
                ):
                    return _reused_result(state, deps)
            return UpResult(
                "failed",
                message=(
                    "another `dev` is starting in this workspace; retry in a "
                    "moment, or run `mise run dev:status` / "
                    "`mise run dev:stop` if this persists"
                ),
            )
        return _bring_up_locked(deps, fresh_log=fresh_log)


def _bring_up_locked(deps: DevDeps, *, fresh_log: bool) -> UpResult:
    if fresh_log:
        _truncate_diagnostic_log(deps)
    state = read_dev_state(deps.state_path)
    outcome = reuse_or_teardown(state, deps)
    if outcome.action == "reuse" and outcome.state is not None:
        return _reused_result(outcome.state, deps)
    result = _launch_after_teardown(outcome, deps)
    stale_teardown = outcome.stop_result
    if stale_teardown is None:
        return result
    return result.preceded_by(stale_teardown)


def _launch_after_teardown(outcome: ReuseOutcome, deps: DevDeps) -> UpResult:
    if outcome.action == "abort" and outcome.stop_result is not None:
        sr = outcome.stop_result
        return UpResult(
            "failed",
            message=sr.message
            or f"existing dev stack could not be torn down ({sr.kind})",
            artifact=str(deps.diagnostic_log),
        )

    # Proceed: clean slate so the readiness gate can only see the new server.
    Path(deps.dev_dir).mkdir(parents=True, exist_ok=True)
    Path(deps.server_info_path).unlink(missing_ok=True)
    Path(deps.server_pidfile).unlink(missing_ok=True)

    try:
        launched = allocate_and_launch(deps)
        _readiness_gate(launched, deps)
        start_frontend(launched, deps)
    except _UpAbortError as abort:
        return abort.result
    return _started_result(launched, deps)


def allocate_and_launch(deps: DevDeps) -> LaunchedArbiter:
    """Allocate ports/sockets, write state, then launch and confirm circusd."""
    endpoint_sock, pubsub_sock = ipc_socket_paths(deps.workspace_root)
    endpoint_sock.parent.mkdir(parents=True, exist_ok=True)
    fe_port = deps.free_port()
    fe_url = f"http://127.0.0.1:{fe_port}"

    spec = ArbiterSpec(
        endpoint_socket=str(endpoint_sock),
        pubsub_socket=str(pubsub_sock),
        pidfile=str(deps.pidfile),
        dev_dir=str(deps.dev_dir),
        server_bin=str(deps.server_bin),
        project_root=str(deps.project_root),
        npm_bin=deps.npm_bin,
        frontend=str(deps.frontend),
        frontend_port=fe_port,
        server_info_path=str(deps.server_info_path),
    )
    Path(deps.ini_path).write_text(render_circus_ini(spec))

    endpoint = f"ipc://{endpoint_sock}"
    state = DevState(
        endpoint=endpoint,
        pubsub_endpoint=f"ipc://{pubsub_sock}",
        frontend_port=fe_port,
        frontend_url=fe_url,
        pidfile=str(deps.pidfile),
        ini_path=str(deps.ini_path),
        npm_bin=deps.npm_bin,
        node_bin=deps.node_bin,
    )
    write_dev_state(
        deps.state_path, state
    )  # provisional: PIDs null, discoverable

    handle = deps.launcher(
        ["circusd", "--pidfile", str(deps.pidfile), str(deps.ini_path)],
        env=deps.env,
        cwd=str(deps.workspace_root),
    )

    pid = _poll_arbiter_pid(deps)
    if pid is None:
        # ipc:// endpoints have no port to collide on, so a
        # non-appearing/empty pidfile is a genuine failure (bad INI, missing
        # binary), not a transient race: reap the launch handle (the real
        # arbiter) and fail without retry.
        _reap_handle(handle, deps)
        log_diagnostic(
            deps, f"circusd did not write a valid pidfile at {deps.pidfile}"
        )
        raise _UpAbortError(
            UpResult(
                "failed",
                message=(
                    f"the circus daemon did not start (no pidfile at "
                    f"{deps.pidfile}); see {deps.dev_dir}/circusd.log"
                ),
                artifact=f"{deps.dev_dir}/circusd.log",
            )
        )

    start = deps.killer.create_time(pid)
    if start is None or not deps.killer.is_alive(pid):
        _reap_handle(handle, deps)
        log_diagnostic(deps, f"circusd pidfile PID {pid} was not live")
        raise _UpAbortError(
            UpResult(
                "failed",
                message=(
                    f"the circus daemon exited immediately; see "
                    f"{deps.dev_dir}/circusd.log"
                ),
                artifact=f"{deps.dev_dir}/circusd.log",
            )
        )

    state.arbiter_pid = pid
    state.arbiter_start_time = start
    write_dev_state(deps.state_path, state)
    return LaunchedArbiter(
        handle=handle,
        pid=pid,
        start_time=start,
        state=state,
        frontend_port=fe_port,
        frontend_url=fe_url,
        endpoint=endpoint,
    )


def _poll_arbiter_pid(deps: DevDeps) -> int | None:
    """Bounded poll for a valid integer pidfile; empty/partial keeps polling."""
    pidfile = Path(deps.pidfile)
    deadline = deps.clock.now() + deps.pidfile_timeout
    while True:
        if pidfile.exists():
            text = pidfile.read_text().strip()
            if text.isdigit():
                return int(text)
        if deps.clock.now() >= deadline:
            return None
        deps.clock.sleep(min(0.1, deadline - deps.clock.now()))


def _reap_handle(handle: LaunchHandle, deps: DevDeps) -> None:
    descendants = deps.killer.children(handle.pid)
    deps.killer.kill(handle.pid)
    for cpid, _ in descendants:
        deps.killer.kill(cpid)


def _readiness_gate(launched: LaunchedArbiter, deps: DevDeps) -> None:
    if not wait_for_file(
        deps.server_info_path,
        timeout=deps.readiness_timeout,
        sleep=deps.clock.sleep,
        now=deps.clock.now,
    ):
        _abort_failed_launch(
            launched,
            deps,
            diagnostic=(
                "server-info.json did not appear before the readiness timeout"
            ),
            message=(
                f"server did not write {deps.server_info_path} in time; "
                f"see {deps.dev_dir}/server.log"
            ),
            artifact=f"{deps.dev_dir}/server.log",
        )
    _record_watcher_pid(launched, deps, "server")


def start_frontend(launched: LaunchedArbiter, deps: DevDeps) -> None:
    sup = deps.client_factory(launched.endpoint, timeout=deps.probe_timeout)
    try:
        try:
            _request_frontend_start(sup, deps)
        except SupervisorUnreachableError as exc:
            _abort_failed_launch(
                launched,
                deps,
                message=(
                    f"could not start the frontend watcher: {exc}; see "
                    f"{deps.dev_dir}/frontend.log"
                ),
                artifact=f"{deps.dev_dir}/frontend.log",
            )
        # send "start" only confirms acceptance; with respawn=false a frontend
        # that starts then dies goes active->stopped silently. So wait for the
        # watcher to report active, then confirm it is *still* active after a
        # settle interval.
        #
        # The confirmation is wall-clock rather than a second consecutive poll.
        # Poll cadence tracks how loaded the machine is, so a poll-count rule
        # measures the wrong thing in both directions: two polls 100ms apart on
        # an idle machine prove almost nothing about staying-power, while on a
        # loaded runner — where one status call can take up to probe_timeout —
        # a healthy watcher may never land two consecutive polls inside the
        # deadline and gets torn down for it.
        deadline = deps.clock.now() + deps.frontend_active_timeout
        if not _await_frontend_active(sup, deps, deadline):
            _abort_frontend(launched, deps, "did not become active", sup=sup)
        _record_watcher_pid(launched, deps, "frontend")
        # The settle window sits outside the activation deadline on purpose:
        # clamping it would silently skip the check for a watcher that became
        # active just before the deadline — exactly the slow case it is for.
        deps.clock.sleep(deps.frontend_settle)
        if _frontend_status(sup) not in ("active", None):
            _abort_frontend(
                launched, deps, "became active then stopped", sup=sup
            )
    finally:
        _maybe_close(sup)


def _request_frontend_start(sup: Supervisor, deps: DevDeps) -> None:
    """Ask circus to start the watcher, retrying while the arbiter is busy.

    circus serialises arbiter-level commands and refuses one issued while
    another is in flight ("arbiter is already running arbiter_start_watchers
    command"). The readiness gate does not exclude that: it waits for the
    *server* to write server-info.json, which the server does from inside
    `start_watchers`, so the arbiter is frequently still finishing that call
    when the frontend start goes out. The refusal is transient and clears in
    milliseconds — retrying is the whole fix.

    Bounded by the same knob as activation: a refusal that never clears is a
    stuck arbiter, and it surfaces with circus's own reason attached.
    """
    deadline = deps.clock.now() + deps.frontend_active_timeout
    while True:
        try:
            sup.start("frontend")
        except SupervisorUnreachableError:
            remaining = deadline - deps.clock.now()
            if remaining <= 0:
                raise
        else:
            return
        # Slept outside the handler so the retry does not chain every previous
        # refusal onto the traceback of the one that finally gives up.
        deps.clock.sleep(min(_FRONTEND_POLL_INTERVAL, remaining))


def _frontend_status(sup: Supervisor) -> str | None:
    """Return the watcher's status, or None when nothing could be read.

    None means "unknown", not "not running": an unreachable supervisor and a
    watcher absent from the status map are both cases where we have learned
    nothing, and callers must not read either as evidence the watcher is down.
    """
    try:
        return sup.status().get("frontend")
    except SupervisorUnreachableError:
        return None


def _await_frontend_active(
    sup: Supervisor, deps: DevDeps, deadline: float
) -> bool:
    """Whether the watcher reported active before ``deadline``.

    A transiently unreachable supervisor is retried rather than counted
    against the watcher — on a loaded machine the status endpoint times out
    from time to time, and a watcher that is up must not fail for that.
    """
    while True:
        if _frontend_status(sup) == "active":
            return True
        remaining = deadline - deps.clock.now()
        if remaining <= 0:
            return False
        # Checked positive before sleeping: a status call can outlast the
        # deadline, and `sleep` rejects a negative duration.
        deps.clock.sleep(min(_FRONTEND_POLL_INTERVAL, remaining))


def _frontend_evidence(deps: DevDeps, sup: Supervisor | None) -> str:
    """Watcher status + the tail of frontend.log, for the abort message.

    A bare "did not become active" points at a log file, which is useless
    wherever the log is not collected — a CI runner discards the workspace, so
    the one artefact that says *why* dies with it. Folding the evidence into
    the message is what makes an intermittent failure diagnosable from a build
    log alone. Best-effort throughout: this runs on the failure path, and an
    unreadable log or unreachable supervisor must not mask the real abort.
    """
    parts: list[str] = []
    if sup is not None:
        parts.append(f"watcher status={_frontend_status(sup)!r}")
    log = deps.dev_dir / "frontend.log"
    tail: list[str] = []
    with contextlib.suppress(OSError):
        tail = log.read_text(errors="replace").strip().splitlines()[-_LOG_TAIL:]
    parts.append(
        f"last {len(tail)} line(s) of {log}: {' | '.join(tail)}"
        if tail
        else f"{log} is empty or unreadable"
    )
    return "; ".join(parts)


def _abort_frontend(
    launched: LaunchedArbiter,
    deps: DevDeps,
    reason: str,
    *,
    sup: Supervisor | None = None,
) -> NoReturn:
    # Gather evidence BEFORE teardown — teardown stops the watcher, so the
    # status it would report afterwards is "stopped" regardless of why we got
    # here, which is exactly the distinction the message needs to preserve.
    evidence = _frontend_evidence(deps, sup)
    _abort_failed_launch(
        launched,
        deps,
        diagnostic=f"frontend watcher {reason} ({evidence})",
        message=(
            f"the frontend watcher {reason} ({evidence}); see "
            f"{deps.dev_dir}/frontend.log"
        ),
        artifact=f"{deps.dev_dir}/frontend.log",
    )


def _abort_failed_launch(
    launched: LaunchedArbiter,
    deps: DevDeps,
    *,
    message: str,
    artifact: str,
    diagnostic: str | None = None,
) -> NoReturn:
    _record_watchers_not_yet_recorded(launched, deps)
    stop = teardown(launched.state, deps, lock_held=True)
    if diagnostic is not None:
        log_diagnostic(deps, diagnostic)
    raise _UpAbortError(
        UpResult(
            "failed",
            message=message,
            artifact=artifact,
            left_running=stop.left_running,
        )
    )


def _record_watchers_not_yet_recorded(
    launched: LaunchedArbiter, deps: DevDeps
) -> None:
    for name in WATCHERS:
        if _recorded_watcher(launched.state, name) is None:
            _record_watcher_pid(launched, deps, name)


def _record_watcher_pid(
    launched: LaunchedArbiter, deps: DevDeps, name: WatcherName
) -> None:
    """Record a watcher PID + start-time into dev-state once it is active.

    Incremental (not batched) so there is no launch-window gap where a watcher
    is live but unrecorded — teardown can then reach reparented orphans by
    identity even if the arbiter dies.
    """
    identity = _identify_running_watcher(launched.endpoint, deps, name)
    if isinstance(identity, UnidentifiedWatcher):
        return
    _note_watcher(launched.state, name, identity)
    write_dev_state(deps.state_path, launched.state)


def _identify_running_watcher(
    endpoint: str, deps: DevDeps, name: WatcherName
) -> WatcherIdentity | UnidentifiedWatcher:
    sup = deps.client_factory(endpoint, timeout=deps.probe_timeout)
    try:
        pids: list[int] = sup.pids(name)
    except SupervisorUnreachableError:
        return UnidentifiedWatcher.ARBITER_UNREACHABLE
    finally:
        _maybe_close(sup)
    if not pids:
        return UnidentifiedWatcher.NONE_LISTED
    start = deps.killer.create_time(pids[0])
    if start is None:
        return UnidentifiedWatcher.EXITED
    return WatcherIdentity(pids[0], start)


def _recorded_watcher(
    state: DevState, name: WatcherName
) -> WatcherIdentity | None:
    match name:
        case "server":
            pid, start_time = state.server_pid, state.server_start_time
        case "frontend":
            pid, start_time = state.frontend_pid, state.frontend_start_time
        case _:
            assert_never(name)
    if pid is None or start_time is None:
        return None
    return WatcherIdentity(pid, start_time)


def _note_watcher(
    state: DevState, name: WatcherName, identity: WatcherIdentity
) -> None:
    match name:
        case "server":
            state.server_pid, state.server_start_time = identity
        case "frontend":
            state.frontend_pid, state.frontend_start_time = identity
        case _:
            assert_never(name)


def _reused_result(state: DevState, deps: DevDeps) -> UpResult:
    info = _read_server_info(deps.server_info_path) or {}
    return UpResult(
        "reused",
        frontend_url=state.frontend_url,
        api_url=info.get("url"),
        api_port=info.get("port"),
        dev_dir=str(deps.dev_dir),
    )


def _started_result(launched: LaunchedArbiter, deps: DevDeps) -> UpResult:
    info = _read_server_info(deps.server_info_path) or {}
    return UpResult(
        "started",
        frontend_url=launched.frontend_url,
        api_url=info.get("url"),
        api_port=info.get("port"),
        dev_dir=str(deps.dev_dir),
    )


# ─── teardown ────────────────────────────────────────────────


@dataclasses.dataclass
class TargetSet:
    refused: bool
    arbiter_alive: bool
    descendants: list[
        tuple[int, float]
    ]  # pre-quit snapshot (recycled-PID baseline)
    watcher_identities: list[WatcherIdentity]


def snapshot_targets(state: DevState, deps: DevDeps) -> TargetSet:
    """Establish the safe target set *before* anything is signalled."""
    refused = False
    arbiter_alive = False
    descendants: list[tuple[int, float]] = []
    pid = state.arbiter_pid
    if pid is not None and deps.killer.is_alive(pid):
        if (
            state.arbiter_start_time is not None
            and not deps.killer.identity_matches(pid, state.arbiter_start_time)
        ):
            refused = True  # recorded PID is now an unrelated process
        else:
            arbiter_alive = True
            descendants = deps.killer.children(pid)
    watcher_identities = [
        identity
        for name in WATCHERS
        if (identity := _recorded_watcher(state, name)) is not None
    ]
    return TargetSet(refused, arbiter_alive, descendants, watcher_identities)


def teardown(
    state: DevState | None, deps: DevDeps, *, lock_held: bool
) -> StopResult:
    """Tear the stack down. Returns clean / refused / survivor.

    ``lock_held`` is True when called from ``bring_up`` (which owns the lock) so
    stale-socket removal proceeds; from the lock-free ``do_stop``/``do_status``
    it is False and socket removal opportunistically takes the lock.
    """
    if state is None:
        return StopResult("clean", message="Dev stack not running.")
    targets = snapshot_targets(state, deps)
    if targets.refused:
        message = (
            f"arbiter PID {state.arbiter_pid} did not match the recorded "
            f"identity; not killing — investigate {deps.diagnostic_log} and "
            f"re-run `mise run dev:stop`"
        )
        result = StopResult("refused", pid=state.arbiter_pid, message=message)
        # Pass the local `message` (str), not result.message (str | None).
        log_diagnostic(deps, message)
        return result  # keep dev-state + sockets + pidfile

    result = kill_arbiter(state, targets, deps)
    if result.kind == "survivor":
        remove_artifacts(
            state, deps, result, lock_held=lock_held
        )  # keeps sockets
        return result
    left_running = reap_watcher_groups(targets, deps)
    reap_descendants(state, targets, deps)
    remove_artifacts(state, deps, result, lock_held=lock_held)
    return dataclasses.replace(result, left_running=tuple(left_running))


def kill_arbiter(
    state: DevState, targets: TargetSet, deps: DevDeps
) -> StopResult:
    """Quit the arbiter, confirm death, escalate to a gated kill if needed."""
    statuses = _probe_status(state, deps, timeout=deps.probe_timeout)
    reachable = statuses is not None
    if reachable:
        sup = deps.client_factory(state.endpoint, timeout=deps.probe_timeout)
        try:
            # circus: SIGTERM -> 2 s graceful_timeout -> SIGKILL w/
            # stop_children
            sup.quit()
        except SupervisorUnreachableError as exc:
            log_diagnostic(deps, f"unexpected error quitting arbiter: {exc}")
        finally:
            _maybe_close(sup)

    if state.arbiter_pid is None:
        # Provisional/interrupted launch: endpoint is the liveness authority.
        if not reachable:
            return StopResult("clean")
        if _wait_until_unreachable(state, deps, deps.grace_quit):
            return StopResult("clean")
        msg = "arbiter (pid unknown) endpoint still reachable after quit"
        log_diagnostic(deps, msg)
        return StopResult("survivor", pid=None, message=msg)

    # Confirm death, generous enough to cover circus's own 2 s graceful
    # teardown.
    if _wait_until_dead(state.arbiter_pid, deps, deps.grace_quit):
        return StopResult("clean")
    deps.killer.terminate(state.arbiter_pid)
    if _wait_until_dead(state.arbiter_pid, deps, deps.grace_kill):
        return StopResult("clean")
    deps.killer.kill(state.arbiter_pid)
    if _wait_until_dead(state.arbiter_pid, deps, deps.grace_kill):
        return StopResult("clean")
    msg = (
        f"arbiter {state.arbiter_pid} still alive after SIGKILL; left "
        f"dev-state + sockets in place — see {deps.diagnostic_log}, then "
        f"re-run `mise run dev:stop`"
    )
    log_diagnostic(deps, msg)
    return StopResult("survivor", pid=state.arbiter_pid, message=msg)


def reap_watcher_groups(
    targets: TargetSet, deps: DevDeps
) -> list[OrphanedGroup]:
    marker = dev_stack_marker(deps.dev_dir)
    left_running: list[OrphanedGroup] = []
    for watcher in targets.watcher_identities:
        unreaped = _reap_watcher_group(watcher, marker, deps)
        if unreaped is not None:
            left_running.append(unreaped)
    return left_running


def _reap_watcher_group(
    watcher: WatcherIdentity, marker: StackMarker, deps: DevDeps
) -> OrphanedGroup | None:
    killer = deps.killer
    if not is_safe_group_target(watcher.pid, killer):
        return None
    if killer.identity_matches(watcher.pid, watcher.start_time):
        reap_session(watcher.pid, killer, deps.clock, deps.grace_kill)
        return None
    if not _group_outlived_its_watcher(watcher, killer):
        return None
    group = _survey_orphaned_group(watcher.pid, marker, killer)
    if group.holds_unproven_members:
        log_diagnostic(
            deps,
            f"{group.left_running_report()} Members: "
            f"{killer.group_members(group.pgid)}",
        )
        return group
    if group.ours:
        log_diagnostic(
            deps,
            f"reaping process group {group.pgid}, which outlived its "
            f"watcher: {killer.group_members(group.pgid)}",
        )
        reap_orphaned_group(group.pgid, killer, deps.clock, deps.grace_kill)
    return None


def _group_outlived_its_watcher(
    watcher: WatcherIdentity, killer: DevProcessOps
) -> bool:
    return not killer.is_alive(watcher.pid) and killer.group_alive(watcher.pid)


def _survey_orphaned_group(
    pgid: int, marker: StackMarker, killer: DevProcessOps
) -> OrphanedGroup:
    """Sort a group that outlived its watcher by who owns each member.

    A live group's ID cannot be reused, but nothing shows the group has been
    live without a break since the watcher died. If it ever emptied, the ID
    may now belong to an unrelated group, so each member must prove it is
    ours. A member that exits during the survey is neither.
    """
    members: dict[MemberOwnership, list[int]] = {
        ownership: [] for ownership in MemberOwnership
    }
    for pid in killer.group_member_pids(pgid):
        members[_ownership_of(pid, marker, killer)].append(pid)
    return OrphanedGroup(
        pgid,
        ours=tuple(members[MemberOwnership.OURS]),
        strangers=tuple(members[MemberOwnership.STRANGER]),
        unreadable=tuple(members[MemberOwnership.UNREADABLE]),
    )


def _ownership_of(
    pid: int, marker: StackMarker, killer: DevProcessOps
) -> MemberOwnership:
    environment = killer.environment_of(pid)
    if environment is None:
        if killer.is_alive(pid):
            return MemberOwnership.UNREADABLE
        return MemberOwnership.GONE
    if _carries(marker, environment):
        return MemberOwnership.OURS
    return MemberOwnership.STRANGER


def _carries(marker: StackMarker, environment: Mapping[str, str]) -> bool:
    return environment.get(marker.name) == marker.value


def reap_descendants(
    state: DevState, targets: TargetSet, deps: DevDeps
) -> None:
    """Reap surviving descendants, identity-gated, re-enumerated post-grace.

    Combines the pre-quit snapshot of the arbiter's descendants with a fresh
    walk of the recorded ``server_pid``/``frontend_pid``, which catches
    workers spawned lazily during teardown and descendants that left their
    watcher's process group.
    """
    baseline: dict[int, float] = dict(targets.descendants)
    for wpid, wstart in targets.watcher_identities:
        # Gate the recorded watcher PID against its *recorded* start-time, so a
        # recorded PID that has since been recycled to an unrelated process is
        # skipped (and its "children" — not ours — are never enumerated).
        if not deps.killer.identity_matches(wpid, wstart):
            continue
        baseline.setdefault(wpid, wstart)
        for cpid, cct in deps.killer.children(wpid):
            baseline.setdefault(cpid, cct)
    # SIGTERM the ones whose identity still matches (skip recycled PIDs).
    for pid, ct in baseline.items():
        if deps.killer.identity_matches(pid, ct):
            deps.killer.terminate(pid)
    _sleep(deps, deps.grace_kill)
    for pid, ct in baseline.items():
        if deps.killer.identity_matches(pid, ct):
            deps.killer.kill(pid)


def remove_artifacts(
    state: DevState, deps: DevDeps, result: StopResult, *, lock_held: bool
) -> None:
    """Remove artifacts only on confirmed death; never sever a live channel.

    On survivor/refused the sockets + pidfile + dev-state are kept so a later
    ``dev:stop`` can still ``quit`` through the endpoint.
    """
    if result.kind != "clean":
        return
    Path(deps.state_path).unlink(missing_ok=True)
    Path(deps.ini_path).unlink(missing_ok=True)
    Path(deps.pidfile).unlink(missing_ok=True)
    _unlink_sockets(state, deps, lock_held=lock_held)


def _unlink_sockets(state: DevState, deps: DevDeps, *, lock_held: bool) -> None:
    def _do_unlink() -> None:
        for endpoint in (state.endpoint, state.pubsub_endpoint):
            path = endpoint.removeprefix("ipc://")
            if path:
                Path(path).unlink(missing_ok=True)
        with contextlib.suppress(OSError):
            ipc_socket_paths(deps.workspace_root)[0].parent.rmdir()

    if lock_held:
        _do_unlink()  # we already own the lock (called from bring_up)
        return
    # Lock-free path: opportunistically take the lock so a stale teardown never
    # removes a socket a just-launched arbiter is binding. Skip if we can't.
    with workspace_lock(deps.lock_path) as locked:
        if locked:
            _do_unlink()


def _wait_until_dead(pid: int, deps: DevDeps, timeout: float) -> bool:
    deadline = deps.clock.now() + timeout
    while True:
        if not deps.killer.is_alive(pid):
            return True
        if deps.clock.now() >= deadline:
            return False
        deps.clock.sleep(min(0.1, deadline - deps.clock.now()))


def _wait_until_unreachable(
    state: DevState, deps: DevDeps, timeout: float
) -> bool:
    deadline = deps.clock.now() + timeout
    while True:
        if _probe_status(state, deps, timeout=deps.probe_timeout) is None:
            return True
        if deps.clock.now() >= deadline:
            return False
        deps.clock.sleep(min(0.1, deadline - deps.clock.now()))


def _sleep(deps: DevDeps, duration: float) -> None:
    deadline = deps.clock.now() + duration
    while deps.clock.now() < deadline:
        deps.clock.sleep(min(0.1, deadline - deps.clock.now()))


# ─── stop orchestrator ───────────────────────────────────────


def do_stop(deps: DevDeps) -> StopResult:
    """Tear down the recorded stack, or recompute discovery if state is lost."""
    state = read_dev_state(deps.state_path)
    if state is None:
        return _stop_without_state(deps)
    return teardown(state, deps, lock_held=False)


def _stop_without_state(deps: DevDeps) -> StopResult:
    # dev-state is a cache, not the sole source of truth: recompute the
    # deterministic ipc:// paths and probe so a lost state file can't orphan.
    endpoint_sock, pubsub_sock = ipc_socket_paths(deps.workspace_root)
    synthetic = DevState(
        endpoint=f"ipc://{endpoint_sock}",
        pubsub_endpoint=f"ipc://{pubsub_sock}",
        frontend_port=0,
        frontend_url="",
        pidfile=str(deps.pidfile),
        ini_path=str(deps.ini_path),
    )
    if _probe_status(synthetic, deps, timeout=deps.probe_timeout) is None:
        remove_artifacts(synthetic, deps, StopResult("clean"), lock_held=False)
        return StopResult("clean", message="Dev stack not running.")
    _identify_running_watchers(synthetic, deps)
    return teardown(synthetic, deps, lock_held=False)


def _identify_running_watchers(state: DevState, deps: DevDeps) -> None:
    for name in WATCHERS:
        match _identify_running_watcher(state.endpoint, deps, name):
            case WatcherIdentity() as identity:
                _note_watcher(state, name, identity)
            case UnidentifiedWatcher.NONE_LISTED:
                pass
            case UnidentifiedWatcher() as unidentified:
                log_diagnostic(
                    deps,
                    f"dev-state lost and the {name} watcher could not be "
                    f"identified: {unidentified.value}, so its process group "
                    f"cannot be reaped",
                )


def do_status(deps: DevDeps) -> StatusResult:
    """Report each watcher's state, the frontend URL, and the API port.

    Exit code: 0 = both running, 3 = one, 4 = neither (identical on macOS and
    Linux). The "(starting)" label is gated on the frontend watcher PID having
    *never* been recorded (genuinely mid-first-launch) — not merely on a
    populated port — so a frontend that started and later died (respawn=false)
    renders as degraded (exit 3), not "(starting)" forever. The exit code is
    still ``status_exit_code(health)``; "(starting)" is display-only.
    """
    state = read_dev_state(deps.state_path)
    if state is None:
        statuses: dict[str, str] = {}
    else:
        statuses = _probe_status(state, deps, timeout=deps.probe_timeout) or {}
    health = evaluate_health(statuses)

    server_state = statuses.get("server", "stopped")
    frontend_state = statuses.get("frontend", "stopped")
    lines = [f"Server:   {server_state}"]

    frontend_label = frontend_state
    if (
        state is not None
        and server_state == "active"
        and frontend_state != "active"
        and state.frontend_pid is None  # never recorded => true pre-first-start
    ):
        frontend_label = f"{frontend_state} (starting)"
    lines.append(f"Frontend: {frontend_label}")

    if frontend_state == "active" and state is not None:
        lines.append(f"  Frontend URL: {state.frontend_url}")
    if server_state == "active":
        info = _read_server_info(deps.server_info_path) or {}
        if info.get("url"):
            lines.append(f"  API:          {info['url']}")
        elif info.get("port") is not None:
            lines.append(f"  API port:     {info['port']}")

    # Always print the log paths — on a running stack, tailing logs is the most
    # common reason to run dev:status and (with no dev:logs helper) the printed
    # path is the only discovery route.
    lines.append(f"Logs:     {deps.dev_dir}/server.log")
    lines.append(f"          {deps.dev_dir}/frontend.log")

    return StatusResult(health, status_exit_code(health), lines)


def do_restart(deps: DevDeps) -> UpResult:
    """Stop then start, with an explicit contract on the seam.

    Only ``clean`` (dev-state confirmed removed) proceeds to a fresh launch. On
    ``survivor``/``refused`` we abort rather than launch a second arbiter to
    compete for ports — a subsequent `mise run dev` reconciles via its lock +
    reuse/stale gate. (``bring_up``'s gate is still authoritative, so even a
    clean-but-not-really slate would be reconciled, not double-launched.)
    """
    _truncate_diagnostic_log_unless_a_launch_is_writing(deps)
    result = do_stop(deps)
    if result.kind == "clean":
        started = bring_up(deps, fresh_log=False)
        return started.preceded_by(result)
    return UpResult(
        "failed",
        message=(
            result.message
            or f"could not stop the existing stack ({result.kind}); "
            "investigate and re-run `mise run dev:stop`, then `mise run dev`"
        ),
        artifact=str(deps.diagnostic_log),
    )
