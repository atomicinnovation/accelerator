import os
import signal
import subprocess
import sys
import time

import psutil
import pytest

from tasks.shared.processes import (
    PsutilProcessOps,
    escalate,
    pid_identity_matches,
    reap_orphaned_group,
    reap_session,
    reap_tree,
)
from tests.unit.tasks.shared.doubles import FakeClock, FakeProcs


class TestPidIdentityMatches:
    def test_exact_match(self, mocker):
        proc = mocker.Mock()
        proc.create_time.return_value = 1000.0
        mocker.patch.object(psutil, "Process", return_value=proc)
        assert pid_identity_matches(123, 1000.0, tolerance=0.5) is True

    def test_drift_within_tolerance(self, mocker):
        proc = mocker.Mock()
        proc.create_time.return_value = 1000.3
        mocker.patch.object(psutil, "Process", return_value=proc)
        assert pid_identity_matches(123, 1000.0, tolerance=0.5) is True

    def test_mismatch_recycled_pid(self, mocker):
        proc = mocker.Mock()
        proc.create_time.return_value = 2000.0
        mocker.patch.object(psutil, "Process", return_value=proc)
        assert pid_identity_matches(123, 1000.0, tolerance=0.5) is False

    def test_dead_pid_returns_false(self, mocker):
        mocker.patch.object(
            psutil, "Process", side_effect=psutil.NoSuchProcess(123)
        )
        assert pid_identity_matches(123, 1000.0, tolerance=0.5) is False


class TestEscalate:
    def test_targets_are_terminated_first(self):
        procs, clock = FakeProcs(), FakeClock()
        procs.add(10)
        escalate([10], procs, clock, 5.0, relist=tuple)
        assert procs.terminated == [10]
        assert procs.killed == []

    def test_what_outlives_the_grace_is_killed(self):
        procs, clock = FakeProcs(), FakeClock()
        procs.add(10, ignore_sigterm=True)
        escalate([10], procs, clock, 5.0, relist=tuple)
        assert procs.killed == [10]
        assert clock.t >= 5.0

    def test_what_relist_finds_during_the_grace_is_terminated(self):
        procs, clock = FakeProcs(), FakeClock()
        procs.add(10, ignore_sigterm=True)
        appeared = iter([(), (11,)])

        def relist():
            procs.add(11)
            return next(appeared, ())

        escalate([10], procs, clock, 5.0, relist=relist)
        assert 11 in procs.terminated
        assert not procs.is_alive(11)


class AdvancingClock(FakeClock):
    def now(self):
        self.t += 0.07
        return self.t

    def sleep(self, dt):
        if dt < 0:
            raise ValueError("sleep length must be non-negative")
        super().sleep(dt)


class TestEscalateOnAMovingClock:
    def test_the_grace_never_sleeps_a_negative_length(self):
        procs = FakeProcs()
        procs.add(10, ignore_sigterm=True)
        escalate([10], procs, AdvancingClock(), 0.58, relist=tuple)
        assert procs.killed == [10]


class TestReapTree:
    def test_the_leader_and_its_children_are_terminated(self):
        procs, clock = FakeProcs(), FakeClock()
        procs.add(10)
        procs.add(11, parent=10)
        reap_tree(10, procs, clock, 5.0)
        assert procs.terminated == [10, 11]
        assert not procs.is_alive(11)

    def test_a_child_outliving_the_grace_is_killed(self):
        procs, clock = FakeProcs(), FakeClock()
        procs.add(10)
        procs.add(11, parent=10, ignore_sigterm=True)
        reap_tree(10, procs, clock, 5.0)
        assert procs.killed == [11]

    def test_an_exited_leader_is_a_no_op_beyond_its_own_signal(self):
        procs, clock = FakeProcs(), FakeClock()
        reap_tree(10, procs, clock, 5.0)
        assert procs.killed == []


class SpawningClock(FakeClock):
    def __init__(self, on_first_sleep):
        super().__init__()
        self.on_first_sleep = on_first_sleep

    def sleep(self, dt):
        if not self.sleeps:
            self.on_first_sleep()
        super().sleep(dt)


def session_with_leader(**leader):
    procs = FakeProcs()
    procs.caller_group = 1
    procs.add(100, pgid=100, **leader)
    return procs


class TestReapSession:
    def test_reap_session_signals_the_group_then_kills_what_outlives_the_grace(
        self,
    ):
        procs = session_with_leader(ignore_sigterm=True)
        procs.add(101, parent=100, pgid=100, ignore_sigterm=True)
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals[0] == (100, signal.SIGTERM)
        assert sorted(procs.killed) == [100, 101]
        assert not procs.group_alive(100)

    def test_reap_session_terminates_children_that_appear_during_the_grace(
        self,
    ):
        procs = session_with_leader(ignore_sigterm=True)
        clock = SpawningClock(lambda: procs.add(102, parent=100, pgid=102))
        reap_session(100, procs, clock, 5.0)
        assert 102 in procs.terminated
        assert not procs.is_alive(102)

    def test_an_orphaned_group_member_is_killed_by_the_closing_group_signal(
        self,
    ):
        clock = FakeClock()
        procs = FakeProcs(clock=clock)
        procs.add(100, pgid=100)
        procs.add(103, pgid=100, ignore_sigterm=True)
        reap_session(100, procs, clock, 5.0)
        assert 103 not in procs.killed
        assert not procs.is_alive(103)
        signals = [sent.number for sent in procs.timed_group_signals]
        assert signals == [signal.SIGTERM, signal.SIGKILL]
        terminate, kill = procs.timed_group_signals
        assert kill.at - terminate.at >= 5.0

    def test_a_group_whose_members_all_obey_sigterm_is_not_killed(self):
        procs = session_with_leader()
        procs.add(101, parent=100, pgid=100)
        procs.add(103, pgid=100)
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals == [(100, signal.SIGTERM)]
        assert not procs.group_alive(100)

    def test_a_member_exiting_during_the_grace_is_not_killed(self):
        procs = session_with_leader()
        procs.add(103, pgid=100, ignore_sigterm=True)

        def member_exits():
            procs.procs[103].alive = False

        reap_session(100, procs, SpawningClock(member_exits), 5.0)
        assert procs.group_signals == [(100, signal.SIGTERM)]

    def test_a_zombie_leader_takes_the_main_path_without_a_group_kill(self):
        procs = FakeProcs()
        procs.add(100, pgid=100, zombie=True)
        procs.add(103, parent=1, pgid=100)
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals == [(100, signal.SIGTERM)]
        assert not procs.is_alive(103)

    def test_the_closing_kill_shares_the_grace_of_the_first_sigterm(self):
        clock = FakeClock()
        procs = session_with_leader(ignore_sigterm=True)
        procs.add(103, pgid=100, ignore_sigterm=True)
        reap_session(100, procs, clock, 5.0)
        assert procs.group_signals[-1] == (100, signal.SIGKILL)
        assert clock.now() == pytest.approx(5.0)

    def test_a_descendant_outside_the_group_is_reaped_from_the_snapshot(self):
        procs = session_with_leader()
        procs.add(104, parent=100, pgid=104)
        reap_session(100, procs, FakeClock(), 5.0)
        assert 104 in procs.terminated
        assert not procs.is_alive(104)

    def test_a_vanished_group_is_not_an_error(self):
        procs = session_with_leader()
        procs.procs[100].alive = False
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals == []

    def test_a_leader_in_the_callers_group_gets_no_group_signal(self):
        procs = FakeProcs()
        procs.caller_group = 1
        procs.add(100, pgid=1)
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals == []
        assert procs.terminated == [100]

    def test_a_leader_leading_the_callers_group_gets_no_group_signal(self):
        procs = FakeProcs()
        procs.caller_group = 100
        procs.add(100, pgid=100)
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals == []
        assert procs.terminated == [100]

    def test_a_leader_already_gone_is_reaped_without_a_group_signal(self):
        procs = FakeProcs()
        procs.caller_group = 1
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals == []

    def test_a_group_outliving_its_leader_is_terminated_then_killed(self):
        procs = FakeProcs()
        procs.caller_group = 1
        procs.add(105, pgid=100, ignore_sigterm=True)
        clock = FakeClock()
        reap_session(100, procs, clock, 5.0)
        assert procs.group_signals == [
            (100, signal.SIGTERM),
            (100, signal.SIGKILL),
        ]
        assert clock.t >= 5.0
        assert not procs.group_alive(100)

    def test_a_group_outliving_its_leader_that_obeys_sigterm_is_not_killed(
        self,
    ):
        procs = FakeProcs()
        procs.caller_group = 1
        procs.add(105, pgid=100)
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals == [(100, signal.SIGTERM)]

    @pytest.mark.parametrize("reserved", [0, 1])
    def test_a_reserved_leader_is_never_signalled(self, reserved):
        procs = FakeProcs()
        procs.caller_group = 4242
        procs.add(103, parent=1, pgid=reserved)
        reap_session(reserved, procs, FakeClock(), 5.0)
        assert procs.group_signals == []
        assert procs.terminated == []

    def test_the_callers_own_group_is_never_signalled_without_its_leader(
        self,
    ):
        procs = FakeProcs()
        procs.caller_group = 4242
        procs.add(103, parent=1, pgid=4242)
        reap_session(4242, procs, FakeClock(), 5.0)
        assert procs.group_signals == []
        assert procs.is_alive(103)


class TestReapOrphanedGroup:
    def test_a_group_outliving_its_leader_is_terminated_then_killed(self):
        procs = FakeProcs()
        procs.add(105, pgid=100, ignore_sigterm=True)
        clock = FakeClock()

        reap_orphaned_group(100, procs, clock, 5.0)

        assert procs.group_signals == [
            (100, signal.SIGTERM),
            (100, signal.SIGKILL),
        ]
        assert clock.t >= 5.0

    @pytest.mark.parametrize("group", [100, 7], ids=["own-group", "other"])
    def test_a_group_whose_leader_pid_is_alive_again_is_left_alone(self, group):
        procs = FakeProcs()
        procs.add(100, pgid=group)
        procs.add(105, parent=1, pgid=100)

        reap_orphaned_group(100, procs, FakeClock(), 5.0)

        assert procs.group_signals == []
        assert procs.terminated == []
        assert procs.is_alive(105)

    @pytest.mark.parametrize("pgid", [0, 1, 4242], ids=["0", "1", "caller"])
    def test_a_reserved_or_the_callers_group_is_never_signalled(self, pgid):
        procs = FakeProcs()
        procs.caller_group = 4242
        procs.add(105, parent=1, pgid=pgid)

        reap_orphaned_group(pgid, procs, FakeClock(), 5.0)

        assert procs.group_signals == []
        assert procs.is_alive(105)


def _deadline_wait(predicate, seconds=25.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


def _is_zombie(pid):
    try:
        return psutil.Process(pid).status() == psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False


@pytest.fixture
def grouped_child():
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
    )
    yield child
    child.kill()
    child.wait(timeout=60)


class TestPsutilProcessGroups:
    def test_signalling_a_vanished_group_raises_nothing(self):
        child = subprocess.Popen(
            [sys.executable, "-c", "pass"], start_new_session=True
        )
        child.wait(timeout=60)
        PsutilProcessOps().signal_group(child.pid, signal.SIGTERM)

    def test_a_vanished_group_is_not_alive(self):
        child = subprocess.Popen(
            [sys.executable, "-c", "pass"], start_new_session=True
        )
        child.wait(timeout=60)
        assert not PsutilProcessOps().group_alive(child.pid)

    def test_a_group_this_user_cannot_signal_is_not_alive(self, mocker):
        mocker.patch.object(os, "killpg", side_effect=PermissionError)
        assert not PsutilProcessOps().group_alive(4242)

    def test_a_group_whose_only_member_is_a_zombie_is_not_alive(self):
        leader = subprocess.Popen(
            [sys.executable, "-c", "pass"], start_new_session=True
        )
        try:
            assert _deadline_wait(lambda: _is_zombie(leader.pid))
            assert not PsutilProcessOps().group_alive(leader.pid)
        finally:
            leader.wait(timeout=60)

    def test_a_group_with_a_zombie_leader_and_a_live_member_is_alive(self):
        leader = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import subprocess, sys; subprocess.Popen("
                "[sys.executable, '-c', 'import time; time.sleep(30)'])",
            ],
            start_new_session=True,
        )
        try:
            assert _deadline_wait(lambda: _is_zombie(leader.pid))
            assert PsutilProcessOps().group_alive(leader.pid)
        finally:
            PsutilProcessOps().signal_group(leader.pid, signal.SIGKILL)
            leader.wait(timeout=60)

    def test_a_process_whose_group_cannot_be_read_is_skipped(
        self, grouped_child, mocker
    ):
        read_group = os.getpgid

        def refusing(pid):
            if pid != grouped_child.pid:
                raise PermissionError
            return read_group(pid)

        mocker.patch.object(os, "getpgid", side_effect=refusing)
        assert PsutilProcessOps().group_alive(grouped_child.pid)

    def test_a_member_forked_after_the_first_scan_began_keeps_it_alive(
        self, grouped_child, mocker
    ):
        assert _deadline_wait(
            lambda: PsutilProcessOps().group_alive(grouped_child.pid)
        )
        everyone = psutil.pids()
        snapshots = iter([[]])
        mocker.patch.object(
            psutil, "pids", side_effect=lambda: next(snapshots, everyone)
        )

        assert PsutilProcessOps().group_alive(grouped_child.pid)

    def test_a_live_childs_group_is_alive(self, grouped_child):
        assert _deadline_wait(
            lambda: PsutilProcessOps().group_alive(grouped_child.pid)
        )

    def test_a_live_childs_group_lists_its_members(self, grouped_child):
        ops = PsutilProcessOps()
        assert _deadline_wait(
            lambda: any(
                "time.sleep(30)" in command
                for _, command in ops.group_members(grouped_child.pid)
            )
        )
        assert [pid for pid, _ in ops.group_members(grouped_child.pid)] == [
            grouped_child.pid
        ]

    def test_a_live_childs_group_lists_its_member_pids(self, grouped_child):
        assert _deadline_wait(
            lambda: (
                PsutilProcessOps().group_member_pids(grouped_child.pid)
                == [grouped_child.pid]
            )
        )

    def test_a_live_childs_group_is_its_pid(self, grouped_child):
        ops = PsutilProcessOps()
        assert ops.group_of(grouped_child.pid) == grouped_child.pid
        assert ops.own_group() == os.getpgrp()


class TestPsutilProcessInspection:
    def test_a_live_childs_environment_is_readable(self):
        child = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            env={**os.environ, "PROBE": "present"},
        )

        def probe():
            environment = PsutilProcessOps().environment_of(child.pid)
            return (environment or {}).get("PROBE")

        try:
            assert _deadline_wait(lambda: probe() == "present")
        finally:
            child.kill()
            child.wait(timeout=60)

    def test_a_vanished_process_has_no_environment(self):
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait(timeout=60)
        assert PsutilProcessOps().environment_of(child.pid) is None

    def test_an_environment_this_user_may_not_read_is_none(self, mocker):
        mocker.patch.object(
            psutil.Process, "environ", side_effect=psutil.AccessDenied
        )
        assert PsutilProcessOps().environment_of(os.getpid()) is None

    def test_an_empty_environment_is_none(self, mocker):
        mocker.patch.object(psutil.Process, "environ", return_value={})
        assert PsutilProcessOps().environment_of(os.getpid()) is None
