import json
import signal
from dataclasses import replace as dataclasses_replace
from pathlib import Path
from typing import NamedTuple

import pytest

from tasks.shared.clock import Clock
from tasks.shared.dev.circus import SupervisorUnreachableError, dev_stack_marker
from tasks.shared.dev.lifecycle import (
    DevDeps,
    OrphanedGroup,
    ReuseOutcome,
    StopResult,
    UpResult,
    bring_up,
    do_restart,
    do_status,
    do_stop,
    log_diagnostic,
)
from tasks.shared.dev.state import DevState, read_dev_state, write_dev_state
from tasks.shared.locking import workspace_lock
from tests.unit.tasks.shared.doubles import FakeClock, FakeProcs

# ─── orchestration fakes ─────────────────────────────────────


class FakeWorld:
    def __init__(
        self,
        procs,
        *,
        statuses=None,
        pids=None,
        reachable=True,
        quit_kills=(),
        quit_orphans_children=False,
        lists_pids=True,
        activate_on_start=True,
        status_hook=None,
        refuse_starts=0,
    ):
        self.procs = procs
        self.statuses = dict(statuses or {})
        self.pid_map = dict(pids or {})
        self.reachable = reachable
        self.quit_kills = list(quit_kills)
        self.quit_orphans_children = quit_orphans_children
        self.lists_pids = lists_pids
        self.quit_called = 0
        self.started: list[str] = []
        # How many `start` calls to reject before accepting one, and what got
        # rejected — circus refuses a command issued while the arbiter is busy.
        self.refuse_starts = refuse_starts
        self.refused: list[str] = []
        # A real `start` only confirms the arbiter accepted the command; the
        # watcher may reach "active" later, or never. activate_on_start=False
        # models that gap, and status_hook — run on every status() call, before
        # the reachability check so it can toggle that too — scripts what
        # happens next.
        self.activate_on_start = activate_on_start
        self.status_hook = status_hook

    def do_quit(self):
        self.quit_called += 1
        self.reachable = False
        for pid in self.quit_kills:
            if self.quit_orphans_children:
                self.procs.orphan_children_of(pid)
            else:
                for cp, _ in self.procs.children(pid):
                    self.procs.kill(cp)
            self.procs.kill(pid)


class FakeSupervisor:
    def __init__(self, world):
        self.world = world

    def status(self):
        if self.world.status_hook:
            self.world.status_hook(self.world)
        if not self.world.reachable:
            raise SupervisorUnreachableError("unreachable")
        return dict(self.world.statuses)

    def pids(self, name):
        if not (self.world.reachable and self.world.lists_pids):
            raise SupervisorUnreachableError("unreachable")
        return list(self.world.pid_map.get(name, []))

    def start(self, name):
        if not self.world.reachable:
            raise SupervisorUnreachableError("unreachable")
        # Transient refusals, mimicking circus rejecting a command issued while
        # the arbiter is still running another one.
        if self.world.refuse_starts > 0:
            self.world.refuse_starts -= 1
            self.world.refused.append(name)
            raise SupervisorUnreachableError(
                "circus refused to start "
                f"{name}: arbiter is already running "
                "arbiter_start_watchers command"
            )
        self.world.started.append(name)
        if self.world.activate_on_start:
            self.world.statuses[name] = "active"

    def quit(self):
        if not self.world.reachable:
            raise SupervisorUnreachableError("unreachable")
        self.world.do_quit()

    def close(self):
        pass


class FakeHandle:
    def __init__(self, pid):
        self.pid = pid

    def poll(self):
        return None


class FakeLauncher:
    def __init__(
        self,
        procs,
        *,
        pidfile,
        server_info_path,
        state_path,
        arbiter_pid=9000,
        arbiter_ct=5000.0,
        server_pid=9001,
        frontend_pid=9002,
        server_ct=6000.0,
        frontend_ct=6100.0,
        write_pid=True,
        write_info=True,
        register_children=True,
    ):
        self.procs = procs
        self.pidfile = Path(pidfile)
        self.server_info_path = Path(server_info_path)
        self.state_path = Path(state_path)
        self.arbiter_pid = arbiter_pid
        self.arbiter_ct = arbiter_ct
        self.server_pid = server_pid
        self.frontend_pid = frontend_pid
        self.server_ct = server_ct
        self.frontend_ct = frontend_ct
        self.write_pid = write_pid
        self.write_info = write_info
        self.register_children = register_children
        self.calls = 0
        self.info_existed_at_launch = None
        self.state_at_launch = None

    def __call__(self, argv, *, env, cwd):
        self.calls += 1
        self.info_existed_at_launch = self.server_info_path.exists()
        self.state_at_launch = read_dev_state(self.state_path)
        self.procs.add(self.arbiter_pid, self.arbiter_ct)
        if self.register_children:
            self.procs.add(
                self.server_pid, self.server_ct, parent=self.arbiter_pid
            )
            self.procs.add(
                self.frontend_pid, self.frontend_ct, parent=self.arbiter_pid
            )
        if self.write_pid:
            self.pidfile.parent.mkdir(parents=True, exist_ok=True)
            self.pidfile.write_text(str(self.arbiter_pid))
        if self.write_info:
            self.server_info_path.parent.mkdir(parents=True, exist_ok=True)
            self.server_info_path.write_text(
                json.dumps({"url": "http://127.0.0.1:7777", "port": 7777})
            )
        return FakeHandle(self.arbiter_pid)


def _orch_deps(
    tmp_path, *, procs, world, launcher=None, clock=None, **overrides
):
    dev_dir = tmp_path / "dev"
    dev_dir.mkdir(parents=True, exist_ok=True)
    server_dir = tmp_path / "dev-server"
    server_dir.mkdir(parents=True, exist_ok=True)
    fc = clock or FakeClock()
    base = {
        "client_factory": lambda endpoint, *, timeout: FakeSupervisor(world),
        "launcher": launcher or (lambda *a, **k: FakeHandle(9000)),
        "killer": procs,
        "clock": Clock(sleep=fc.sleep, now=fc.now),
        "project_root": tmp_path,
        "workspace_root": tmp_path,
        "state_path": dev_dir / "dev.json",
        "lock_path": dev_dir / "dev.lock",
        "dev_dir": dev_dir,
        "pidfile": dev_dir / "circusd.pid",
        "ini_path": dev_dir / "circus.ini",
        "server_info_path": server_dir / "server-info.json",
        "server_pidfile": server_dir / "server.pid",
        "server_bin": tmp_path / "bin/server",
        "frontend": tmp_path / "frontend",
        "diagnostic_log": dev_dir / "dev.log",
        "free_port": lambda: 54321,
        "probe_timeout": 0.1,
        "pidfile_timeout": 1.0,
        "readiness_timeout": 1.0,
        "frontend_active_timeout": 1.0,
        "grace_quit": 0.5,
        "grace_kill": 0.5,
    }
    base.update(overrides)
    return DevDeps(**base)


def _healthy_state(deps, *, arbiter_pid=9000, arbiter_ct=5000.0):
    return DevState(
        endpoint="ipc:///tmp/acc-dev-x/e.sock",
        pubsub_endpoint="ipc:///tmp/acc-dev-x/p.sock",
        frontend_port=54321,
        frontend_url="http://127.0.0.1:54321",
        pidfile=str(deps.pidfile),
        ini_path=str(deps.ini_path),
        arbiter_pid=arbiter_pid,
        arbiter_start_time=arbiter_ct,
        server_pid=9001,
        server_start_time=6000.0,
        frontend_pid=9002,
        frontend_start_time=6000.0,
    )


class LaunchableStack(NamedTuple):
    deps: DevDeps
    world: FakeWorld
    procs: FakeProcs


def _launchable_stack(tmp_path, *, world=None, launcher=None):
    procs = FakeProcs()
    fake_world = FakeWorld(
        procs,
        statuses={"server": "active", "frontend": "stopped"},
        pids={"server": [9001], "frontend": [9002]},
        **(world or {}),
    )
    deps = _orch_deps(tmp_path, procs=procs, world=fake_world)
    fake_launcher = FakeLauncher(
        procs,
        pidfile=deps.pidfile,
        server_info_path=deps.server_info_path,
        state_path=deps.state_path,
        **(launcher or {}),
    )
    deps = dataclasses_replace(deps, launcher=fake_launcher)
    return LaunchableStack(deps, fake_world, procs)


def _launchable_deps(tmp_path, **overrides):
    return _launchable_stack(tmp_path, **overrides).deps


def _launchable_after_an_unreachable_arbiter(tmp_path):
    deps, world, procs = _launchable_stack(tmp_path, world={"reachable": False})
    launcher = deps.launcher

    def launch_a_reachable_arbiter(argv, *, env, cwd):
        world.reachable = True
        return launcher(argv, env=env, cwd=cwd)

    deps = dataclasses_replace(deps, launcher=launch_a_reachable_arbiter)
    return LaunchableStack(deps, world, procs)


def _stack_env(dev_dir):
    name, value = dev_stack_marker(dev_dir)
    return {name: value}


# ─── bring_up: launch + reuse + lock ─────────────────────────


class TestBringUp:
    def test_happy_path_starts_records_pids_and_returns_started(self, tmp_path):
        procs = FakeProcs()
        world = FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "stopped"},
            pids={"server": [9001], "frontend": [9002]},
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        launcher = FakeLauncher(
            procs,
            pidfile=deps.pidfile,
            server_info_path=deps.server_info_path,
            state_path=deps.state_path,
        )
        deps = dataclasses_replace(deps, launcher=launcher)

        result = bring_up(deps)

        assert result.kind == "started"
        assert result.frontend_url == "http://127.0.0.1:54321"
        assert result.api_port == 7777
        state = read_dev_state(deps.state_path)
        assert state.arbiter_pid == 9000
        assert state.server_pid == 9001
        assert state.server_start_time == 6000.0
        assert state.frontend_pid == 9002
        assert state.frontend_start_time == 6100.0
        assert "frontend" in world.started

    def test_groups_a_stale_teardown_left_running_are_reported(
        self, tmp_path, mocker
    ):
        deps = _launchable_deps(tmp_path)
        left = (OrphanedGroup(9002, (), (9004,), ()),)
        mocker.patch(
            "tasks.shared.dev.lifecycle.reuse_or_teardown",
            return_value=ReuseOutcome(
                "proceed", stop_result=StopResult("clean", left_running=left)
            ),
        )

        result = bring_up(deps)

        assert result.kind == "started"
        assert result.left_running == left

    def test_a_stale_stacks_group_holding_a_stranger_reaches_the_result(
        self, tmp_path
    ):
        deps, _, procs = _launchable_after_an_unreachable_arbiter(tmp_path)
        stale = dataclasses_replace(
            _healthy_state(deps),
            arbiter_pid=8000,
            server_pid=8001,
            frontend_pid=8002,
        )
        write_dev_state(deps.state_path, stale)
        procs.add(8004, 7000.0, parent=1, pgid=8002, env={"HOME": "/srv"})

        result = bring_up(deps)

        assert result.kind == "started"
        (left,) = result.left_running
        assert (left.pgid, left.strangers) == (8002, (8004,))

    @pytest.mark.parametrize(
        "failure",
        [
            {"launcher": {"write_info": False}},
            {"world": {"refuse_starts": 10_000}},
            {"world": {"activate_on_start": False}},
        ],
        ids=["not-ready", "start-refused", "never-active"],
    )
    def test_groups_a_failed_launchs_teardown_left_running_are_reported(
        self, tmp_path, mocker, failure
    ):
        deps = _launchable_deps(tmp_path, **failure)
        left = (OrphanedGroup(9001, (), (9005,), ()),)
        mocker.patch(
            "tasks.shared.dev.lifecycle.teardown",
            return_value=StopResult("clean", left_running=left),
        )

        result = bring_up(deps)

        assert result.kind == "failed"
        assert result.left_running == left

    def test_groups_left_running_by_the_stale_teardown_and_the_launch_add_up(
        self, tmp_path, mocker
    ):
        deps = _launchable_deps(tmp_path, world={"activate_on_start": False})
        stale = OrphanedGroup(8002, (), (8004,), ())
        launch = OrphanedGroup(9001, (), (9005,), ())
        mocker.patch(
            "tasks.shared.dev.lifecycle.reuse_or_teardown",
            return_value=ReuseOutcome(
                "proceed",
                stop_result=StopResult("clean", left_running=(stale,)),
            ),
        )
        mocker.patch(
            "tasks.shared.dev.lifecycle.teardown",
            return_value=StopResult("clean", left_running=(launch,)),
        )

        result = bring_up(deps)

        assert result.left_running == (stale, launch)

    @pytest.mark.parametrize(
        ("failure", "watcher"),
        [
            ({"launcher": {"write_info": False}}, 9001),
            ({"world": {"activate_on_start": False}}, 9002),
        ],
        ids=["server-not-ready", "frontend-never-active"],
    )
    def test_a_failed_launch_reaps_the_group_of_a_watcher_not_yet_recorded(
        self, tmp_path, failure, watcher
    ):
        deps, _, procs = _launchable_stack(
            tmp_path,
            world={"quit_kills": [9000], **failure.get("world", {})},
            launcher=failure.get("launcher"),
        )
        procs.add(
            9003, 6000.0, parent=1, pgid=watcher, env=_stack_env(deps.dev_dir)
        )

        assert bring_up(deps).kind == "failed"

        assert not procs.is_alive(9003)

    def test_a_frontend_that_stops_after_going_active_has_its_group_reaped(
        self, tmp_path
    ):
        def the_watcher_dies_after_going_active(world, poll):
            if poll >= 2:
                world.statuses["frontend"] = "stopped"
                world.pid_map["frontend"] = []
                world.procs.kill(9002)

        deps, _, procs = _launchable_stack(
            tmp_path,
            world={
                "quit_kills": [9000],
                "status_hook": _after_start(
                    the_watcher_dies_after_going_active
                ),
            },
        )
        procs.add(
            9004, 6000.0, parent=1, pgid=9002, env=_stack_env(deps.dev_dir)
        )

        result = bring_up(deps)

        assert "became active then stopped" in result.message
        assert not procs.is_alive(9004)

    def test_a_launch_starts_a_fresh_diagnostic_log(self, tmp_path):
        deps = _launchable_deps(tmp_path)
        deps.diagnostic_log.write_text("from an earlier run\n")

        bring_up(deps)

        assert "from an earlier run" not in deps.diagnostic_log.read_text()

    def test_a_launch_asked_to_keep_the_log_keeps_it(self, tmp_path):
        deps = _launchable_deps(tmp_path)
        deps.diagnostic_log.write_text("from the stop before\n")

        bring_up(deps, fresh_log=False)

        assert "from the stop before" in deps.diagnostic_log.read_text()

    def test_provisional_state_and_clean_info_before_launch(self, tmp_path):
        procs = FakeProcs()
        world = FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "stopped"},
            pids={"server": [9001], "frontend": [9002]},
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        # a stale server-info.json must be deleted before launch
        deps.server_info_path.write_text('{"stale": true}')
        launcher = FakeLauncher(
            procs,
            pidfile=deps.pidfile,
            server_info_path=deps.server_info_path,
            state_path=deps.state_path,
        )
        deps = dataclasses_replace(deps, launcher=launcher)

        bring_up(deps)

        assert (
            launcher.info_existed_at_launch is False
        )  # stale info deleted first
        assert (
            launcher.state_at_launch is not None
        )  # provisional state written first
        assert (
            launcher.state_at_launch.arbiter_pid is None
        )  # PIDs null pre-launch

    def test_reuses_healthy_session_without_launching(self, tmp_path):
        procs = FakeProcs()
        procs.add(9000, 5000.0)
        world = FakeWorld(
            procs, statuses={"server": "active", "frontend": "active"}
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))
        launcher = FakeLauncher(
            procs,
            pidfile=deps.pidfile,
            server_info_path=deps.server_info_path,
            state_path=deps.state_path,
        )
        deps = dataclasses_replace(deps, launcher=launcher)

        result = bring_up(deps)

        assert result.kind == "reused"
        assert launcher.calls == 0  # no duplicate arbiter

    def test_lock_held_reprobe_reuses_when_healthy(self, tmp_path):
        procs = FakeProcs()
        procs.add(9000, 5000.0)
        world = FakeWorld(
            procs, statuses={"server": "active", "frontend": "active"}
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))
        with workspace_lock(deps.lock_path) as held:
            assert held is True
            result = bring_up(deps)  # cannot take the lock -> re-probe
        assert result.kind == "reused"

    def test_lock_held_fail_fast_when_not_healthy(self, tmp_path):
        procs = FakeProcs()
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        with workspace_lock(deps.lock_path) as held:
            assert held is True
            result = bring_up(deps)
        assert result.kind == "failed"
        assert "another `dev` is starting" in result.message

    def test_degraded_session_teardown_survivor_aborts(self, tmp_path):
        procs = FakeProcs()
        procs.add(
            9000, 5000.0, ignore_sigterm=True, unkillable=True
        )  # survives
        world = FakeWorld(
            procs, statuses={"server": "active", "frontend": "stopped"}
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))
        launcher = FakeLauncher(
            procs,
            pidfile=deps.pidfile,
            server_info_path=deps.server_info_path,
            state_path=deps.state_path,
        )
        deps = dataclasses_replace(deps, launcher=launcher)

        result = bring_up(deps)

        assert result.kind == "failed"  # do not launch a competitor
        assert launcher.calls == 0

    def test_pidfile_never_appears_reaps_handle_and_fails_no_retry(
        self, tmp_path
    ):
        procs = FakeProcs()
        world = FakeWorld(procs)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        launcher = FakeLauncher(
            procs,
            pidfile=deps.pidfile,
            server_info_path=deps.server_info_path,
            state_path=deps.state_path,
            write_pid=False,  # circusd never writes its pidfile
        )
        deps = dataclasses_replace(deps, launcher=launcher)

        result = bring_up(deps)

        assert result.kind == "failed"
        assert "circusd.log" in result.message
        assert launcher.calls == 1  # no retry
        assert 9000 in procs.killed  # launch handle (real arbiter) reaped

    def test_empty_pidfile_keeps_polling_then_succeeds(self, tmp_path):
        procs = FakeProcs()
        world = FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "stopped"},
            pids={"server": [9001], "frontend": [9002]},
        )
        fc = FakeClock()
        deps = _orch_deps(tmp_path, procs=procs, world=world, clock=fc)

        def launcher(argv, *, env, cwd):
            procs.add(9000, 5000.0)
            procs.add(9001, 6000.0, parent=9000)
            procs.add(9002, 6000.0, parent=9000)
            deps.pidfile.write_text("")  # created-but-empty
            deps.server_info_path.write_text(
                json.dumps({"url": "http://127.0.0.1:7777", "port": 7777})
            )
            return FakeHandle(9000)

        # the real pid lands after the 2nd poll-sleep
        original_sleep = fc.sleep

        def sleeper(dt):
            original_sleep(dt)
            if len(fc.sleeps) == 2:
                deps.pidfile.write_text("9000")

        deps = dataclasses_replace(
            deps, launcher=launcher, clock=Clock(sleep=sleeper, now=fc.now)
        )

        result = bring_up(deps)
        assert result.kind == "started"

    def test_readiness_timeout_tears_down_and_fails(self, tmp_path):
        procs = FakeProcs()
        world = FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "stopped"},
            quit_kills=[9000],
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        launcher = FakeLauncher(
            procs,
            pidfile=deps.pidfile,
            server_info_path=deps.server_info_path,
            state_path=deps.state_path,
            write_info=False,  # server never writes server-info.json
        )
        deps = dataclasses_replace(deps, launcher=launcher)

        result = bring_up(deps)

        assert result.kind == "failed"
        assert "server.log" in result.message
        assert not deps.state_path.exists()  # torn down


# ─── bring_up: frontend activation ───────────────────────────


def _after_start(action):
    """Run ``action(world, poll_number)`` on each status poll after start.

    Counting only post-start polls keeps a case independent of how many times
    the earlier launch and readiness steps happen to ask for status.
    """
    polls = 0

    def hook(world):
        nonlocal polls
        if "frontend" not in world.started:
            return
        polls += 1
        action(world, polls)

    return hook


class TestFrontendActivation:
    """Separating "is it up?" from "did it stay up?".

    Neither question had a test: `FakeSupervisor.start` flipped the status to
    active, so every case arrived at the poll loop with the answer already
    yes. These are the cases the check has to tell apart on a loaded machine.
    """

    def _world(self, procs, **kwargs):
        return FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "stopped"},
            pids={"server": [9001], "frontend": [9002]},
            **kwargs,
        )

    def _deps(self, tmp_path, procs, world, **overrides):
        deps = _orch_deps(tmp_path, procs=procs, world=world, **overrides)
        return dataclasses_replace(
            deps,
            launcher=FakeLauncher(
                procs,
                pidfile=deps.pidfile,
                server_info_path=deps.server_info_path,
                state_path=deps.state_path,
            ),
        )

    def test_a_watcher_slow_to_report_active_is_accepted(self, tmp_path):
        procs = FakeProcs()

        def activate_on_the_third_poll(world, poll):
            if poll >= 3:
                world.statuses["frontend"] = "active"

        world = self._world(
            procs,
            activate_on_start=False,
            status_hook=_after_start(activate_on_the_third_poll),
        )

        assert bring_up(self._deps(tmp_path, procs, world)).kind == "started"

    def test_a_transiently_unreachable_supervisor_does_not_fail_it(
        self, tmp_path
    ):
        # The CI failure this fixes. On a loaded runner the status endpoint
        # times out from time to time; the watcher is up, the poll just could
        # not read it. An unreadable poll must not count against the watcher —
        # under the old rule it reset the consecutive-active counter, so a
        # healthy frontend could be torn down for the machine being busy.
        procs = FakeProcs()

        def unreachable_for_two_polls(world, poll):
            world.reachable = poll > 2

        world = self._world(
            procs, status_hook=_after_start(unreachable_for_two_polls)
        )

        assert bring_up(self._deps(tmp_path, procs, world)).kind == "started"

    def test_a_start_refused_while_the_arbiter_is_busy_is_retried(
        self, tmp_path
    ):
        # circus serialises arbiter-level commands and refuses one issued while
        # another is in flight. The readiness gate does not exclude that — the
        # server writes server-info.json from inside start_watchers — so the
        # frontend start routinely lands on a busy arbiter. Left unretried this
        # was the "did not become active" flake: the watcher was never asked to
        # run, so no amount of polling could ever see it active.
        procs = FakeProcs()
        world = self._world(procs, refuse_starts=3)

        result = bring_up(self._deps(tmp_path, procs, world))

        assert result.kind == "started"
        assert world.refused == ["frontend"] * 3
        assert world.started == ["frontend"]

    def test_a_start_refused_past_the_deadline_fails_with_the_reason(
        self, tmp_path
    ):
        # A refusal that never clears is a stuck arbiter, not a transient, and
        # must surface circus's own wording rather than being reported as a
        # watcher that would not activate.
        procs = FakeProcs()
        world = self._world(procs, refuse_starts=10_000, quit_kills=[9000])

        result = bring_up(self._deps(tmp_path, procs, world))

        assert result.kind == "failed"
        assert "could not start the frontend watcher" in result.message
        assert "arbiter is already running" in result.message
        assert world.started == []

    def test_a_watcher_that_never_activates_is_torn_down(self, tmp_path):
        procs = FakeProcs()
        world = self._world(procs, activate_on_start=False, quit_kills=[9000])
        deps = self._deps(tmp_path, procs, world)

        result = bring_up(deps)

        assert result.kind == "failed"
        assert "did not become active" in result.message
        assert "/frontend.log" in result.message
        assert not deps.state_path.exists()

    def test_a_failed_activation_quotes_the_watcher_status_and_log(
        self, tmp_path
    ):
        # The message is the only evidence that survives a CI runner, which
        # discards the workspace (and so frontend.log) with the job.
        procs = FakeProcs()
        world = self._world(procs, activate_on_start=False, quit_kills=[9000])
        deps = self._deps(tmp_path, procs, world)
        deps.dev_dir.mkdir(parents=True, exist_ok=True)
        (deps.dev_dir / "frontend.log").write_text(
            "npm ERR! missing script: dev\n"
        )

        result = bring_up(deps)

        assert "watcher status='stopped'" in result.message
        assert "npm ERR! missing script: dev" in result.message

    def test_a_failed_activation_survives_a_missing_log(self, tmp_path):
        # Evidence gathering runs on the failure path; it must never mask the
        # abort it is describing.
        procs = FakeProcs()
        world = self._world(procs, activate_on_start=False, quit_kills=[9000])
        deps = self._deps(tmp_path, procs, world)

        result = bring_up(deps)

        assert result.kind == "failed"
        assert "did not become active" in result.message
        assert "empty or unreadable" in result.message

    def test_a_watcher_that_dies_during_the_settle_window_fails(self, tmp_path):
        # Active on the first poll, gone by the confirmation poll: the
        # respawn=false start-then-die the settle window exists to catch.
        procs = FakeProcs()

        def stop_after_the_first_poll(world, poll):
            if poll >= 2:
                world.statuses["frontend"] = "stopped"

        world = self._world(
            procs,
            status_hook=_after_start(stop_after_the_first_poll),
            quit_kills=[9000],
        )
        fc = FakeClock()
        deps = self._deps(tmp_path, procs, world, clock=fc)

        result = bring_up(deps)

        assert result.kind == "failed"
        assert "became active then stopped" in result.message
        # The confirmation waited a fixed duration rather than a second poll.
        assert deps.frontend_settle in fc.sleeps
        assert not deps.state_path.exists()

    def test_an_unreadable_settle_poll_does_not_fail_the_watcher(
        self, tmp_path
    ):
        # "Could not read" is not evidence the watcher died, and failing here
        # would reintroduce the same flake one step later. A watcher that did
        # die is reported by do_status as degraded, which is the safety net.
        procs = FakeProcs()

        def unreachable_from_the_settle_poll(world, poll):
            world.reachable = poll < 2

        world = self._world(
            procs, status_hook=_after_start(unreachable_from_the_settle_poll)
        )

        assert bring_up(self._deps(tmp_path, procs, world)).kind == "started"


# ─── teardown / do_stop ──────────────────────────────────────


class TestTeardown:
    def test_clean_quit_removes_artifacts(self, tmp_path):
        procs = FakeProcs()
        procs.add(9000, 5000.0)
        procs.add(9001, 6000.0, parent=9000)
        procs.add(9002, 6000.0, parent=9000)
        world = FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "active"},
            quit_kills=[9000],
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        deps.ini_path.write_text("ini")
        deps.pidfile.write_text("9000")
        write_dev_state(deps.state_path, _healthy_state(deps))

        result = do_stop(deps)

        assert result.kind == "clean"
        assert world.quit_called == 1
        assert not procs.is_alive(9001) and not procs.is_alive(9002)
        assert not deps.state_path.exists()
        assert not deps.ini_path.exists()
        assert not deps.pidfile.exists()

    def test_refused_when_arbiter_identity_mismatches(self, tmp_path):
        procs = FakeProcs()
        procs.add(9000, 9999.0)  # live but a different process (recycled PID)
        world = FakeWorld(
            procs, statuses={"server": "active", "frontend": "active"}
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(
            deps.state_path, _healthy_state(deps)
        )  # records ct 5000.0

        result = do_stop(deps)

        assert result.kind == "refused"
        assert result.pid == 9000
        assert procs.is_alive(9000)  # never signalled
        assert deps.state_path.exists()  # state kept

    def test_survivor_keeps_state_and_sockets(self, tmp_path):
        procs = FakeProcs()
        procs.add(9000, 5000.0, ignore_sigterm=True, unkillable=True)
        world = FakeWorld(
            procs, statuses={"server": "active", "frontend": "active"}
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        result = do_stop(deps)

        assert result.kind == "survivor"
        assert (
            deps.state_path.exists()
        )  # kept so a later dev:stop can quit again

    def test_orphan_reaped_via_recorded_pids_when_arbiter_dead(self, tmp_path):
        # Arbiter already dead; its children reparented (no longer children()).
        procs = FakeProcs()
        procs.add(9001, 6000.0, parent=1)  # reparented to init
        procs.add(9002, 6000.0, parent=1)
        procs.add(9003, 6000.0, parent=9002)  # a lazily-spawned node worker
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(
            deps.state_path, _healthy_state(deps)
        )  # arbiter_pid 9000 (dead)

        result = do_stop(deps)

        assert result.kind == "clean"
        assert not procs.is_alive(9001)
        assert not procs.is_alive(9002)
        assert not procs.is_alive(9003)  # re-enumerated descendant reaped too

    def test_recycled_child_pid_is_skipped(self, tmp_path):
        procs = FakeProcs()
        procs.add(9001, 6000.0, parent=1)  # recorded server, identity ok
        procs.add(
            9002, 7777.0, parent=1
        )  # frontend PID now a recycled, unrelated proc
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        state = _healthy_state(deps)
        state.frontend_start_time = (
            6000.0  # recorded ct != current 7777 -> mismatch
        )
        write_dev_state(deps.state_path, state)

        do_stop(deps)

        assert not procs.is_alive(9001)  # genuine orphan reaped
        assert procs.is_alive(9002)  # recycled PID skipped (identity mismatch)

    def test_null_arbiter_pid_unreachable_is_clean_no_crash(self, tmp_path):
        procs = FakeProcs()
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        state = DevState(
            endpoint="ipc:///tmp/acc-dev-x/e.sock",
            pubsub_endpoint="ipc:///tmp/acc-dev-x/p.sock",
            frontend_port=54321,
            frontend_url="http://127.0.0.1:54321",
            pidfile=str(deps.pidfile),
            ini_path=str(deps.ini_path),
        )  # provisional: all PIDs null
        write_dev_state(deps.state_path, state)

        result = do_stop(deps)

        assert result.kind == "clean"

    def test_no_state_file_is_clean(self, tmp_path):
        procs = FakeProcs()
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        result = do_stop(deps)
        assert result.kind == "clean"

    def test_a_watcher_group_outliving_its_watcher_is_terminated_not_killed(
        self, tmp_path
    ):
        procs = FakeProcs()
        procs.add(
            9003, 6000.0, parent=1, pgid=9002, env=_stack_env(tmp_path / "dev")
        )
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        assert do_stop(deps).kind == "clean"

        assert procs.group_signals == [(9002, signal.SIGTERM)]
        assert procs.killed == []
        assert not procs.is_alive(9003)
        log = deps.diagnostic_log.read_text()
        assert "reaping process group 9002" in log
        assert "9003" in log

    def test_a_watcher_group_member_ignoring_sigterm_is_killed_after_grace(
        self, tmp_path
    ):
        clock = FakeClock()
        procs = FakeProcs(clock=clock)
        procs.add(
            9003,
            6000.0,
            parent=1,
            pgid=9002,
            ignore_sigterm=True,
            env=_stack_env(tmp_path / "dev"),
        )
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world, clock=clock)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        signals = [sent.number for sent in procs.timed_group_signals]
        assert signals == [signal.SIGTERM, signal.SIGKILL]
        terminate, kill = procs.timed_group_signals
        assert kill.at - terminate.at >= deps.grace_kill
        assert not procs.is_alive(9003)

    def test_a_live_watchers_group_is_reaped_beyond_its_children(
        self, tmp_path
    ):
        procs = FakeProcs()
        procs.add(9002, 6000.0, parent=1, pgid=9002)
        procs.add(9003, 6000.0, parent=1, pgid=9002)
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        assert (9002, signal.SIGTERM) in procs.group_signals
        assert not procs.is_alive(9003)

    @pytest.mark.parametrize(
        "zombies_keep_their_group", [True, False], ids=["linux", "macos"]
    )
    def test_a_zombie_watcher_still_names_its_group(
        self, tmp_path, zombies_keep_their_group
    ):
        procs = FakeProcs(zombies_keep_their_group=zombies_keep_their_group)
        procs.add(9002, 6000.0, pgid=9002, zombie=True)
        procs.add(9003, 6000.0, parent=1, pgid=9002)
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        assert (9002, signal.SIGTERM) in procs.group_signals
        assert not procs.is_alive(9003)

    def test_a_dead_watcher_with_an_empty_group_is_never_signalled(
        self, tmp_path
    ):
        procs = FakeProcs()
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        assert procs.group_signals == []
        assert procs.terminated == []

    def test_a_recycled_watcher_pid_leading_its_own_group_is_left_alone(
        self, tmp_path
    ):
        procs = FakeProcs()
        stack = _stack_env(tmp_path / "dev")
        procs.add(9002, 7777.0, parent=1, pgid=9002)
        procs.add(9003, 7777.0, parent=9002, pgid=9002, env=stack)
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9003)
        log = deps.diagnostic_log
        assert not log.exists() or "process group 9002" not in log.read_text()

    def test_an_orphaned_group_holding_a_stranger_is_left_running_and_named(
        self, tmp_path
    ):
        procs = FakeProcs()
        procs.add(
            9003, 6000.0, parent=1, pgid=9002, env=_stack_env(tmp_path / "dev")
        )
        procs.add(
            9004,
            7000.0,
            parent=1,
            pgid=9002,
            command="daemon",
            env={"HOME": "/var/daemon"},
        )
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        result = do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9004)
        assert result.kind == "clean"
        (left,) = result.left_running
        assert (left.pgid, left.strangers, left.unreadable) == (
            9002,
            (9004,),
            (),
        )
        log = deps.diagnostic_log.read_text()
        assert "outside this dev stack [9004]" in log
        assert "could not be read" not in log
        assert "`kill -TERM -9002`" in log

    def test_a_member_whose_environment_cannot_be_read_is_unreadable(
        self, tmp_path
    ):
        procs = FakeProcs()
        procs.add(
            9003, 6000.0, parent=1, pgid=9002, env=_stack_env(tmp_path / "dev")
        )
        procs.add(9005, 6000.0, parent=1, pgid=9002, env=None)
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        result = do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9005)
        (left,) = result.left_running
        assert (left.pgid, left.strangers, left.unreadable) == (
            9002,
            (),
            (9005,),
        )
        log = deps.diagnostic_log.read_text()
        assert "could not be read" in log
        assert "[9005]" in log
        assert "outside this dev stack" not in log

    def test_a_group_of_only_unreadable_members_is_left_running(self, tmp_path):
        procs = FakeProcs()
        procs.add(9005, 6000.0, parent=1, pgid=9002, env=None)
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        result = do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9005)
        (left,) = result.left_running
        assert left.unreadable == (9005,)

    def test_a_member_marked_by_another_workspace_is_a_stranger(self, tmp_path):
        procs = FakeProcs()
        elsewhere = _stack_env(tmp_path / "elsewhere" / "dev")
        procs.add(9003, 6000.0, parent=1, pgid=9002, env=elsewhere)
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9003)

    def test_a_group_whose_members_all_exit_while_inspected_is_left_alone(
        self, tmp_path
    ):
        procs = FakeProcs()
        procs.add(9003, 6000.0, parent=1, pgid=9002, exits_when_inspected=True)
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        assert procs.group_signals == []
        assert procs.terminated == []
        log = deps.diagnostic_log
        assert not log.exists() or "reaping" not in log.read_text()

    def test_a_member_exiting_while_inspected_is_no_stranger(self, tmp_path):
        procs = FakeProcs()
        procs.add(
            9003, 6000.0, parent=1, pgid=9002, env=_stack_env(tmp_path / "dev")
        )
        procs.add(9004, 6000.0, parent=1, pgid=9002, exits_when_inspected=True)
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        assert procs.group_signals == [(9002, signal.SIGTERM)]
        assert not procs.is_alive(9003)

    def test_the_callers_own_group_is_never_signalled(self, tmp_path):
        procs = FakeProcs()
        procs.caller_group = 9002
        procs.add(
            9003, 6000.0, parent=1, pgid=9002, env=_stack_env(tmp_path / "dev")
        )
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9003)
        assert 9002 not in procs.terminated

    @pytest.mark.parametrize("reserved", [0, 1])
    def test_a_watcher_recorded_as_a_reserved_pid_is_never_signalled(
        self, tmp_path, reserved
    ):
        procs = FakeProcs()
        procs.caller_group = 4242
        procs.add(
            9003,
            6000.0,
            parent=1,
            pgid=reserved,
            env=_stack_env(tmp_path / "dev"),
        )
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        state = dataclasses_replace(_healthy_state(deps), frontend_pid=reserved)
        write_dev_state(deps.state_path, state)

        do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9003)
        assert reserved not in procs.terminated
        log = deps.diagnostic_log
        assert not log.exists() or "process group" not in log.read_text()

    def test_lost_state_reaps_the_groups_of_watchers_the_arbiter_names(
        self, tmp_path
    ):
        procs = FakeProcs()
        stack = _stack_env(tmp_path / "dev")
        procs.add(9001, 6000.0, pgid=9001)
        procs.add(9002, 6000.0, pgid=9002)
        procs.add(9003, 6000.0, parent=9001, pgid=9001, env=stack)
        procs.add(9004, 6000.0, parent=9002, pgid=9002, env=stack)
        world = FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "active"},
            pids={"server": [9001], "frontend": [9002]},
            quit_kills=[9001, 9002],
            quit_orphans_children=True,
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)

        assert do_stop(deps).kind == "clean"

        assert procs.group_signals == [
            (9001, signal.SIGTERM),
            (9002, signal.SIGTERM),
        ]
        assert not procs.is_alive(9003)
        assert not procs.is_alive(9004)

    def test_lost_state_reaps_only_the_watchers_the_arbiter_names(
        self, tmp_path
    ):
        procs = FakeProcs()
        stack = _stack_env(tmp_path / "dev")
        procs.add(9001, 6000.0, pgid=9001)
        procs.add(9003, 6000.0, parent=9001, pgid=9001, env=stack)
        world = FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "stopped"},
            pids={"server": [9001]},
            quit_kills=[9001],
            quit_orphans_children=True,
        )
        deps = _orch_deps(tmp_path, procs=procs, world=world)

        assert do_stop(deps).kind == "clean"

        assert procs.group_signals == [(9001, signal.SIGTERM)]
        assert not procs.is_alive(9003)
        assert "could not be identified" not in deps.diagnostic_log.read_text()

    @pytest.mark.parametrize(
        ("world", "reason"),
        [
            ({"lists_pids": False}, "the arbiter could not be reached"),
            (
                {"pids": {"server": [9001], "frontend": [9002]}},
                "it exited before it could be identified",
            ),
        ],
        ids=["arbiter-unreachable", "watcher-exited"],
    )
    def test_lost_state_says_why_a_running_watcher_was_not_identified(
        self, tmp_path, world, reason
    ):
        procs = FakeProcs()
        procs.add(9001, 6000.0, pgid=9001)
        fake_world = FakeWorld(
            procs,
            statuses={"server": "active", "frontend": "active"},
            **{"pids": {"server": [9001]}, **world},
        )
        deps = _orch_deps(tmp_path, procs=procs, world=fake_world)

        do_stop(deps)

        log = deps.diagnostic_log.read_text()
        assert f"frontend watcher could not be identified: {reason}" in log


class TestOrphanedGroup:
    def test_a_group_holding_strangers_and_unreadable_members_names_both(
        self,
    ):
        group = OrphanedGroup(
            9002, ours=(), strangers=(9004,), unreadable=(9005,)
        )

        report = group.left_running_report()

        assert "outside this dev stack [9004] and holds processes" in report
        assert "could not be read" in report
        assert "[9005]" in report


# ─── do_restart seam ─────────────────────────────────────────


class TestDoRestart:
    def test_clean_stop_proceeds_to_bring_up(self, tmp_path, mocker):
        procs = FakeProcs()
        world = FakeWorld(procs)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        mocker.patch(
            "tasks.shared.dev.lifecycle.do_stop",
            return_value=StopResult("clean"),
        )
        mocker.patch(
            "tasks.shared.dev.lifecycle.bring_up",
            return_value=UpResult("started"),
        )
        result = do_restart(deps)
        assert result.kind == "started"

    def test_groups_the_stop_left_running_are_carried_into_the_result(
        self, tmp_path, mocker
    ):
        procs = FakeProcs()
        deps = _orch_deps(tmp_path, procs=procs, world=FakeWorld(procs))
        left = (OrphanedGroup(9002, (), (9004,), ()),)
        mocker.patch(
            "tasks.shared.dev.lifecycle.do_stop",
            return_value=StopResult("clean", left_running=left),
        )
        mocker.patch(
            "tasks.shared.dev.lifecycle.bring_up",
            return_value=UpResult("started"),
        )
        assert do_restart(deps).left_running == left

    def test_groups_the_stop_and_the_start_left_running_add_up(
        self, tmp_path, mocker
    ):
        procs = FakeProcs()
        deps = _orch_deps(tmp_path, procs=procs, world=FakeWorld(procs))
        stopped = OrphanedGroup(8002, (), (8004,), ())
        started = OrphanedGroup(9001, (), (9005,), ())
        mocker.patch(
            "tasks.shared.dev.lifecycle.do_stop",
            return_value=StopResult("clean", left_running=(stopped,)),
        )
        mocker.patch(
            "tasks.shared.dev.lifecycle.bring_up",
            return_value=UpResult("failed", left_running=(started,)),
        )

        assert do_restart(deps).left_running == (stopped, started)

    def test_survivor_aborts_without_relaunch(self, tmp_path, mocker):
        procs = FakeProcs()
        world = FakeWorld(procs)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        mocker.patch(
            "tasks.shared.dev.lifecycle.do_stop",
            return_value=StopResult(
                "survivor", pid=9000, message="still alive"
            ),
        )
        bu = mocker.patch("tasks.shared.dev.lifecycle.bring_up")
        result = do_restart(deps)
        assert result.kind == "failed"
        bu.assert_not_called()

    def test_refused_aborts_without_relaunch(self, tmp_path, mocker):
        procs = FakeProcs()
        world = FakeWorld(procs)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        mocker.patch(
            "tasks.shared.dev.lifecycle.do_stop",
            return_value=StopResult(
                "refused", pid=9000, message="identity mismatch"
            ),
        )
        bu = mocker.patch("tasks.shared.dev.lifecycle.bring_up")
        result = do_restart(deps)
        assert result.kind == "failed"
        bu.assert_not_called()

    def test_the_stops_diagnostics_survive_the_restart(self, tmp_path, mocker):
        procs = FakeProcs()
        deps = _orch_deps(tmp_path, procs=procs, world=FakeWorld(procs))
        deps.diagnostic_log.write_text("from an earlier run\n")

        def stop_that_logs(deps):
            log_diagnostic(deps, "left process group 9002 running")
            return StopResult("clean")

        mocker.patch(
            "tasks.shared.dev.lifecycle.do_stop", side_effect=stop_that_logs
        )
        bring_up = mocker.patch(
            "tasks.shared.dev.lifecycle.bring_up",
            return_value=UpResult("started"),
        )

        do_restart(deps)

        log = deps.diagnostic_log.read_text()
        assert "from an earlier run" not in log
        assert "left process group 9002 running" in log
        bring_up.assert_called_once_with(deps, fresh_log=False)

    def test_a_restart_racing_a_launch_keeps_the_launchs_log(
        self, tmp_path, mocker
    ):
        procs = FakeProcs()
        deps = _orch_deps(tmp_path, procs=procs, world=FakeWorld(procs))
        deps.diagnostic_log.write_text("from the launch in progress\n")
        mocker.patch(
            "tasks.shared.dev.lifecycle.do_stop",
            return_value=StopResult("clean"),
        )
        mocker.patch(
            "tasks.shared.dev.lifecycle.bring_up",
            return_value=UpResult("failed"),
        )

        with workspace_lock(deps.lock_path) as launching:
            assert launching is True
            do_restart(deps)

        assert "from the launch in progress" in deps.diagnostic_log.read_text()

    def test_a_restart_clears_the_log_and_still_launches(self, tmp_path):
        deps = _launchable_after_an_unreachable_arbiter(tmp_path).deps
        deps.diagnostic_log.write_text("from an earlier run\n")

        result = do_restart(deps)

        assert result.kind == "started"
        assert "from an earlier run" not in deps.diagnostic_log.read_text()


# ─── do_status ───────────────────────────────────────────────


def _status_deps(tmp_path, *, statuses, reachable=True, state=None, info=None):
    procs = FakeProcs()
    world = FakeWorld(procs, statuses=statuses, reachable=reachable)
    deps = _orch_deps(tmp_path, procs=procs, world=world)
    if state is not None:
        write_dev_state(deps.state_path, state)
    if info is not None:
        deps.server_info_path.write_text(json.dumps(info))
    return deps


class TestDoStatus:
    def test_both_active_is_healthy_exit_0_with_fields(self, tmp_path):
        deps = _status_deps(
            tmp_path,
            statuses={"server": "active", "frontend": "active"},
            state=_healthy_state(
                _orch_deps(
                    tmp_path, procs=FakeProcs(), world=FakeWorld(FakeProcs())
                )
            ),
            info={"url": "http://127.0.0.1:7777", "port": 7777},
        )
        # rebuild state on the real deps paths
        write_dev_state(deps.state_path, _healthy_state(deps))
        result = do_status(deps)
        assert result.exit_code == 0
        text = "\n".join(result.lines)
        assert "Server:   active" in text
        assert "Frontend: active" in text
        assert "http://127.0.0.1:54321" in text  # frontend URL
        assert "http://127.0.0.1:7777" in text  # API URL
        # log paths printed even when HEALTHY
        assert "/server.log" in text
        assert "/frontend.log" in text

    def test_starting_label_when_frontend_pid_never_recorded(self, tmp_path):
        deps = _status_deps(
            tmp_path, statuses={"server": "active", "frontend": "stopped"}
        )
        state = _healthy_state(deps)
        state.frontend_pid = (
            None  # never recorded => genuinely mid-first-launch
        )
        state.frontend_start_time = None
        write_dev_state(deps.state_path, state)
        result = do_status(deps)
        assert result.exit_code == 3
        assert any("(starting)" in line for line in result.lines)

    def test_settled_dead_frontend_is_degraded_not_starting(self, tmp_path):
        deps = _status_deps(
            tmp_path, statuses={"server": "active", "frontend": "stopped"}
        )
        state = _healthy_state(deps)  # frontend_pid WAS recorded (9002)
        write_dev_state(deps.state_path, state)
        result = do_status(deps)
        assert result.exit_code == 3
        assert not any("(starting)" in line for line in result.lines)

    def test_no_state_is_down_exit_4(self, tmp_path):
        deps = _status_deps(tmp_path, statuses={})
        result = do_status(deps)
        assert result.exit_code == 4

    def test_unreachable_is_down_exit_4(self, tmp_path):
        deps = _status_deps(
            tmp_path,
            statuses={"server": "active", "frontend": "active"},
            reachable=False,
        )
        write_dev_state(deps.state_path, _healthy_state(deps))
        result = do_status(deps)
        assert result.exit_code == 4

    def test_log_paths_printed_on_down_too(self, tmp_path):
        deps = _status_deps(tmp_path, statuses={})
        result = do_status(deps)
        text = "\n".join(result.lines)
        assert "/server.log" in text
        assert "/frontend.log" in text
