#!/usr/bin/env python3
"""Subprocess driver for the dev-task integration suite.

Runs the *real* dev orchestrators (bring_up / do_stop / do_status / do_restart)
against a *real* circusd, using lightweight Python fake processes for the
"server" and "frontend" so the lifecycle is exercised without building Rust or
booting Vite. Its actions are run as a subprocess so the launching
process exits after ``up`` returns — reparenting the detached arbiter to init,
which is what makes the post-hoc ``psutil`` liveness checks in the tests
accurate (an un-reaped child would read as a zombie "alive" forever).

Usage:
    python dev_integration_driver.py --workspace <dir> --action up \
        [--opts <json-file>]
"""

import argparse
import dataclasses
import json
import os
import signal
import sys
import time
from collections.abc import Mapping
from pathlib import Path

# Make ``tasks`` importable when run as a bare script (cwd is the repo root).
sys.path.insert(0, str(Path.cwd()))

from tasks.shared.clock import Clock
from tasks.shared.dev.circus import (
    PopenHandle,
    default_client_factory,
    default_launcher,
)
from tasks.shared.dev.lifecycle import (
    DevDeps,
    UpResult,
    bring_up,
    do_restart,
    do_status,
    do_stop,
)
from tasks.shared.ports import free_port
from tasks.shared.processes import (
    START_TIME_TOLERANCE,
    ProcessInspectionOps,
    PsutilProcessOps,
)
from tests.integration.dev.fake_process import ESCALATIONS_LOG, EVENTS_LOG

REPO_ROOT = Path(__file__).resolve().parents[3]
FAKES_RECORDED_TIMEOUT = 20.0


@dataclasses.dataclass(frozen=True)
class RecordedFake:
    role: str
    pid: int
    start_time: float
    events: tuple[str, ...]

    def is_running(self) -> bool:
        processes = PsutilProcessOps()
        return processes.identity_matches(
            self.pid, self.start_time
        ) and processes.is_alive(self.pid)

    def is_one_of(self, identities: list[tuple[int, float]]) -> bool:
        return any(
            pid == self.pid
            and abs(start_time - self.start_time) <= START_TIME_TOLERANCE
            for pid, start_time in identities
        )


def recorded_fakes(workspace: Path) -> list[RecordedFake]:
    events_log = workspace / EVENTS_LOG
    if not events_log.exists():
        return []
    events: dict[tuple[str, str, str], list[str]] = {}
    for line in events_log.read_text().splitlines():
        fields = line.split()
        if len(fields) == 4:
            event, role, pid, start_time = fields
            events.setdefault((role, pid, start_time), []).append(event)
    return [
        RecordedFake(role, int(pid), float(start_time), tuple(logged))
        for (role, pid, start_time), logged in events.items()
    ]


# Absolute-interpreter shebang so the fakes run regardless of PATH (the
# stripped-PATH test must exercise npm resolution, not break the shebang).
# Circus's own arguments to the server and npm are deliberately ignored; each
# fake reads its arguments from the workspace that launched it instead.
_LAUNCHER = """\
#!{interp}
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, {repo_root!r})
from tests.integration.dev.fake_process import main
arguments = Path(os.environ[{arguments_dir!r}]) / {role!r}
main(json.loads(arguments.read_text()))
"""
FAKE_ARGUMENTS_DIR = "DEV_FAKE_ARGUMENTS_DIR"
# macOS holds the first exec of every never-run executable until its malware
# assessment finishes, and a busy host can queue that past any start-up
# budget; launchers written once and kept unchanged are assessed only once.
_LAUNCHERS_DIR = REPO_ROOT / ".pytest_cache" / "dev-fake-launchers"


def _server_argv(workspace: Path, opts: dict) -> list[str]:
    argv = [
        "server",
        "--events-log",
        str(workspace / EVENTS_LOG),
        "--marker",
        opts.get("server_marker", "SERVER_UP"),
        "--port",
        str(opts.get("api_port", 7777)),
    ]
    if opts.get("server_write_info", True):
        argv.append("--write-info")
    if opts.get("server_ignore_sigterm"):
        argv.append("--ignore-sigterm")
    argv.append("--spawn-child")
    return argv


def _frontend_argv(workspace: Path, opts: dict) -> list[str]:
    argv = [
        "frontend",
        "--events-log",
        str(workspace / EVENTS_LOG),
        "--marker",
        opts.get("fe_marker", "FRONTEND_UP"),
    ]
    if opts.get("fe_ignore_sigterm"):
        argv.append("--ignore-sigterm")
    argv.append("--spawn-child")
    if opts.get("fe_child_ignore_sigterm"):
        argv.append("--child-ignore-sigterm")
    return argv


def _settled_launcher(role: str) -> Path:
    launcher = _LAUNCHERS_DIR / f"fake-{role}"
    script = _LAUNCHER.format(
        interp=sys.executable,
        repo_root=str(REPO_ROOT),
        arguments_dir=FAKE_ARGUMENTS_DIR,
        role=role,
    )
    if launcher.exists() and launcher.read_text() == script:
        return launcher
    _LAUNCHERS_DIR.mkdir(parents=True, exist_ok=True)
    draft = _LAUNCHERS_DIR / f".fake-{role}.{os.getpid()}"
    draft.write_text(script)
    draft.chmod(0o755)
    draft.replace(launcher)
    return launcher


@dataclasses.dataclass(frozen=True)
class Fakes:
    arguments_dir: Path
    server_bin: Path
    npm_bin: Path


def _write_fakes(workspace: Path, opts: dict) -> Fakes:
    arguments_dir = workspace / "fakebin"
    arguments_dir.mkdir(parents=True, exist_ok=True)
    (arguments_dir / "server").write_text(
        json.dumps(_server_argv(workspace, opts))
    )
    (arguments_dir / "npm").write_text(
        json.dumps(_frontend_argv(workspace, opts))
    )
    return Fakes(
        arguments_dir=arguments_dir,
        server_bin=_settled_launcher("server"),
        npm_bin=_settled_launcher("npm"),
    )


EXPECTED_ROLES = frozenset(
    {"server", "server-child", "frontend", "frontend-child"}
)


def unrecorded_roles(workspace: Path) -> set[str]:
    """Wait for a running recorded fake in every role; return those missing.

    Circus reports a watcher active before its fake has installed its SIGTERM
    disposition, so a stop issued as soon as ``up`` returns could race it.
    """
    deadline = time.monotonic() + FAKES_RECORDED_TIMEOUT
    while True:
        running = {
            fake.role for fake in recorded_fakes(workspace) if fake.is_running()
        }
        missing = EXPECTED_ROLES - running
        if not missing or time.monotonic() >= deadline:
            return missing
        time.sleep(0.05)


_SIGNAL_NAMES = {signal.SIGTERM: "terminate", signal.SIGKILL: "kill"}


class EscalationRecorder:
    """Records every signal our code sends to a live process or live group.

    Liveness is checked first because ``identity_matches`` accepts zombies,
    so teardown routinely signals fakes that have exited but not been reaped.
    A group is checked as a group: its leader's PID reads as dead once the
    watcher has died, while the group it led lives on.
    """

    def __init__(self, inner: ProcessInspectionOps, record: Path) -> None:
        self._inner = inner
        self._record = record
        record.touch()

    def is_alive(self, pid: int) -> bool:
        return self._inner.is_alive(pid)

    def create_time(self, pid: int) -> float | None:
        return self._inner.create_time(pid)

    def identity_matches(self, pid: int, start_time: float) -> bool:
        return self._inner.identity_matches(pid, start_time)

    def children(self, pid: int) -> list[tuple[int, float]]:
        return self._inner.children(pid)

    def group_of(self, pid: int) -> int | None:
        return self._inner.group_of(pid)

    def own_group(self) -> int:
        return self._inner.own_group()

    def group_alive(self, pgid: int) -> bool:
        return self._inner.group_alive(pgid)

    def group_members(self, pgid: int) -> tuple[tuple[int, str], ...]:
        return self._inner.group_members(pgid)

    def group_member_pids(self, pgid: int) -> list[int]:
        return self._inner.group_member_pids(pgid)

    def environment_of(self, pid: int) -> Mapping[str, str] | None:
        return self._inner.environment_of(pid)

    def signal_group(self, pgid: int, number: int) -> None:
        if self._inner.group_alive(pgid):
            self._note(f"{_SIGNAL_NAMES[number]} group {pgid}")
        self._inner.signal_group(pgid, number)

    def terminate(self, pid: int) -> None:
        self._note_if_alive("terminate", pid)
        self._inner.terminate(pid)

    def kill(self, pid: int) -> None:
        self._note_if_alive("kill", pid)
        self._inner.kill(pid)

    def _note_if_alive(self, signal_name: str, pid: int) -> None:
        if self._inner.is_alive(pid):
            self._note(f"{signal_name} {pid}")

    def _note(self, entry: str) -> None:
        with self._record.open("a") as record:
            record.write(f"{entry}\n")


def _failing_launcher(argv, *, env, cwd):
    """A circusd stand-in that detaches but exits without writing a pidfile.

    Proves the daemon-startup-failure path: the Popen PID is the real (detached)
    process — reapable by handle — exactly as for a self-detached circusd.
    """
    import subprocess

    popen = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(2)"],
        env=env,
        cwd=cwd,
        start_new_session=True,
    )
    return PopenHandle(popen)


def _build_deps(workspace: Path, opts: dict) -> DevDeps:
    dev_dir = workspace / ".accelerator/tmp/dev"
    state_dir = workspace / ".accelerator/tmp/visualiser"
    dev_dir.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)
    fakes = _write_fakes(workspace, opts)
    server_info_path = state_dir / "server-info.json"

    env = os.environ.copy()
    env["ACCELERATOR_PLUGIN_ROOT"] = str(workspace)
    env[FAKE_ARGUMENTS_DIR] = str(fakes.arguments_dir)
    if opts.get("strip_path"):
        # Only the venv bin (for circusd) — NOT the fake npm's dir. The frontend
        # watcher must still resolve npm via the absolute path rendered into the
        # cmd, proving the PATH-drift mitigation.
        env["PATH"] = str(Path(sys.executable).parent)

    launcher = (
        _failing_launcher if opts.get("fake_circusd_fail") else default_launcher
    )

    return DevDeps(
        client_factory=default_client_factory,
        launcher=launcher,
        killer=EscalationRecorder(
            PsutilProcessOps(), workspace / ESCALATIONS_LOG
        ),
        clock=Clock(),
        project_root=workspace,
        workspace_root=workspace,
        state_path=dev_dir / "dev.json",
        lock_path=dev_dir / "dev.lock",
        dev_dir=dev_dir,
        pidfile=dev_dir / "circusd.pid",
        ini_path=dev_dir / "circus.ini",
        server_info_path=server_info_path,
        server_pidfile=state_dir / "server.pid",
        server_bin=fakes.server_bin,
        frontend=workspace / "frontend",
        diagnostic_log=dev_dir / "dev.log",
        env=env,
        npm_bin=str(fakes.npm_bin),
        node_bin="node",
        free_port=(lambda: opts["free_port"])
        if "free_port" in opts
        else free_port,
        # The start-up budgets are generous because real processes start on
        # loaded runners. The probe and grace budgets are tight because a stop
        # that escalates is recorded, and the clean-stop check fails on it.
        #
        # No budget would have cured the "frontend watcher did not become
        # active" flake: circus refused the start outright while the arbiter
        # finished start_watchers. See _request_frontend_start.
        probe_timeout=opts.get("probe_timeout", 2.0),
        pidfile_timeout=opts.get("pidfile_timeout", 20.0),
        readiness_timeout=opts.get("readiness_timeout", 20.0),
        frontend_active_timeout=opts.get("frontend_active_timeout", 20.0),
        grace_quit=opts.get("grace_quit", 6.0),
        grace_kill=opts.get("grace_kill", 0.5),
    )


def _report_up(result: UpResult, workspace: Path) -> int:
    kind, message = result.kind, result.message
    if kind in ("started", "reused"):
        missing = unrecorded_roles(workspace)
        if missing:
            kind = "failed"
            message = f"no running recorded fake for: {sorted(missing)}"
    print(json.dumps({"kind": kind, "message": message}))
    return 0 if kind in ("started", "reused") else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    parser.add_argument(
        "--action", required=True, choices=["up", "stop", "status", "restart"]
    )
    parser.add_argument("--opts")
    args = parser.parse_args()

    workspace = Path(args.workspace)
    opts = json.loads(Path(args.opts).read_text()) if args.opts else {}
    deps = _build_deps(workspace, opts)

    if args.action in ("up", "restart"):
        bring = bring_up if args.action == "up" else do_restart
        return _report_up(bring(deps), workspace)
    if args.action == "stop":
        result = do_stop(deps)
        print(json.dumps({"kind": result.kind, "pid": result.pid}))
        return 0 if result.kind == "clean" else 1
    if args.action == "status":
        result = do_status(deps)
        print(
            json.dumps({"exit_code": result.exit_code, "lines": result.lines})
        )
        return result.exit_code
    return 2


if __name__ == "__main__":
    sys.exit(main())
