---
type: "plan"
id: "2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children"
title: "Dev-Stack Teardown Orphans Watcher Children Implementation Plan"
date: "2026-12-12T20:06:26+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-942"
parent: "work-item:PP-942"
derived_from: ["codebase-research:2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children"]
relates_to: ["plan:2026-11-15-PP-956-parallelise-the-serial-test-suites", "plan:2026-10-30-PP-960-build-performance-measurement-harness"]
tags: ["build-system", "dev-task", "circus", "teardown", "processes", "reap-session"]
revision: "6ab3cb0bd5f5190f42e5e34cd051ef75f06d9cd6"
repository: "accelerator"
last_updated: "2026-12-13T19:55:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Dev-Stack Teardown Orphans Watcher Children Implementation Plan

## Overview

`dev:stop` finds a watcher's children by asking for the children of a
recorded PID. That stops working once the watcher is dead: the kernel hands
its children to PID 1. This plan switches the stop path to reaping each
watcher's **process group** instead. Circus starts every watcher with
`os.setsid()`, so the watcher's PID is its group ID, its children inherit the
group, and the group can still be signalled after the watcher has gone. The
existing `reap_session` helper does the reaping. Once a watcher has died,
its group is reaped only if every member carries an environment marker that
circus gives both watchers, which proves the group still belongs to this
stack.

Both bug paths are covered:

- a watcher SIGKILLed out of band while `dev.json` is intact;
- `dev.json` lost while the arbiter is still reachable.

The plan also undoes PP-956's test workarounds, and makes the suite's
escalation record show group signals.

## Current State Analysis

- **Stop is PID-based.** `do_stop` → `teardown` → `kill_arbiter` +
  `reap_descendants` (`tasks/shared/dev/lifecycle.py:673-780`). No dev code
  signals a process group.
- **Out-of-band kill.** `reap_descendants` lists children only of recorded
  watcher PIDs whose identity still matches (`lifecycle.py:757-762`). A dead
  watcher fails that check, so its reparented children are never reached. If
  the arbiter is dead too, the pre-quit `descendants` snapshot is empty
  (`snapshot_targets`, `lifecycle.py:648-670`).
- **Lost `dev.json`.** `_stop_without_state` builds a `DevState` with every
  PID `None` (`lifecycle.py:857-872`), so there are no watcher identities.
  Circus's own `send_signal_process` signals the watcher and then signals
  each child through `send_signal_child`. That re-lists the watcher's direct
  children at signal time (`circus/process.py:538-546`), and a watcher that
  has already exited has none. The children are never signalled.
- **`reap_session`** (`tasks/shared/processes.py:181-222`):
  - **Leaderless path.** When `group_of(leader)` is `None` but the group is
    alive, it sends a group SIGTERM, polls `group_alive`, and sends SIGKILL
    only if the group outlives the grace.
  - **Main path.** It snapshots descendants, sends a group SIGTERM, runs
    `escalate` over the leader and the snapshot, then **unconditionally**
    sends `signal_group(leader, SIGKILL)` (`:209`).
- **`DevDeps.killer`** is typed `ProcessOps` (`lifecycle.py:58`). Production
  passes `PsutilProcessOps`, which already implements `ProcessGroupOps`
  (`tasks/dev.py:56`). The unit double `FakeProcs` also implements it
  (`tests/unit/tasks/shared/doubles.py:45-124`).
- **The dev suite's `EscalationRecorder`**
  (`tests/integration/dev/dev_integration_driver.py:182-217`):
  - it wraps only the six `ProcessOps` methods;
  - it writes `"<signal> <pid>"`, but only when the target is alive.
- **`kill_out_of_band`** (`tests/integration/dev/test_dev_integration.py:161-180`)
  kills a whole subtree. Its only callers are `test_stale_cleanup_after_out_of_band_kill`
  (`:490`) and `test_status_exit_codes` (`:554`).
- **Fake children** never ignore SIGTERM (`fake_process.py:36-51`).
- **The watchers' environment.** Circus copies the arbiter's environment
  into both watchers (`copy_env = true`) and adds `VISUALISER_INFO_PATH` for
  the frontend (`tasks/shared/dev/circus.py`). Processes inherit their
  parent's environment, so a variable set there reaches everything a
  watcher starts.

## Desired End State

- `dev:stop` reaps every recorded watcher's process group: SIGTERM, then
  SIGKILL only for members still alive after `grace_kill`. This holds
  whether the watcher, or the arbiter too, was killed out of band.
- A dead watcher's group is reaped only when every live member carries
  `ACCELERATOR_DEV_STACK` set to this workspace's dev directory. Any other
  group is logged and left running. `dev`, `dev:stop` and `dev:restart`
  each report it, carried as `left_running` on `StopResult` and `UpResult`.
- `dev:restart` clears `dev.log` once, before its stop, so the log records
  both the stop and the start.
- `reap_session` never signals PID 0 or 1, or a leaderless group that is
  the caller's own.
- With `dev.json` lost and the arbiter reachable, `dev:stop` reads each
  watcher's PID from the arbiter before `quit`, then reaps their groups the
  same way.
- `reap_session` never sends a group SIGKILL to an empty group. On its main
  path it waits for the whole group, not just the leader and its listed
  descendants, before deciding.
- `group_alive` means "has a non-zombie member" on macOS and Linux alike.
- The three workaround tests run as the work item describes and pass
  `assert_stopped_cleanly`, which is itself unchanged.
- The escalation record shows group signals as `<signal> group <pgid>`.

Verify with `mise run` (the bare default task) exiting 0, plus the repeated
red and green runs named in Phases 3 and 4.

### Key Discoveries:

- **Requirement 4, taken literally, races.** On `reap_session`'s main path,
  `escalate` waits only for `[leader, *snapshot]`. A reparented group member
  is outside that list. It gets the group SIGTERM, but nothing waits for it,
  so a "SIGKILL only if the group still has members" check, run straight
  after `escalate`, fires while that member is still exiting. The closing
  step must poll `group_alive` until the shared grace deadline, as
  `_reap_leaderless_group` already does (`processes.py:212-222`).
- **Zombies split the platforms.** A zombie is a process that has exited
  but whose parent has not yet collected its exit status.
  - On macOS (checked empirically on Darwin 25.3), `os.getpgid` on a zombie
    raises `ESRCH`, so a zombie leader takes the leaderless path.
    `os.killpg(pgid, 0)` on a group whose only member is a zombie raises
    `EPERM`, so `group_alive` reports such a group as dead.
  - On Linux, a zombie stays a member of its group until it is reaped.
    `getpgid` on it succeeds, which sends a zombie leader down the main
    path, and `killpg(pgid, 0)` succeeds, so today's `group_alive` reports a
    zombie-only group as alive.
  - The new closing wait would therefore spin for the whole grace on Linux
    and then SIGKILL a group that holds only zombies. `build_runner._reap`
    hits this every time: it reaps its own `Popen` child and only calls
    `child.wait()` afterwards. In the dev suite, the recorder would log the
    SIGKILL and fail `assert_stopped_cleanly` on Linux only.
  - `PsutilProcessOps.is_alive` already treats a zombie as dead. Phase 1
    makes `group_alive` follow the same rule on both platforms: a group is
    alive only while it has a non-zombie member. A zombie-only group needs
    no signal, so this cannot leave anything running.
- **The PID-reuse guarantee covers only a group that never emptied.**
  - The kernel will not reuse a PID while a live group has that ID. But
    nothing shows the group has been live without a break since the watcher
    died.
  - A stale `dev.json` survives reboots, and `mise run dev` tears down stale
    state through `teardown`. So it can name a PID since reused by an
    unrelated group. A classic daemon forks, calls `setsid`, forks again and
    lets the first child exit, which leaves exactly a live group whose
    leader is dead.
  - Once the watcher is dead, the group ID carries no history, and no check
    on PIDs or start times can tell the two apart. Only something the
    stack's own processes carry can. Hence the `ACCELERATOR_DEV_STACK`
    marker, set by circus on both watchers and inherited by everything they
    start.
  - A live PID whose identity no longer matches is still skipped
    (`test_recycled_child_pid_is_skipped`,
    `tests/unit/tasks/shared/dev/test_lifecycle.py`).
- **The lost-state path can reuse the bring-up lookup.**
  `_record_watcher_pid` (`lifecycle.py:579-607`) already reads `pids(name)[0]`
  and `create_time`. Extracting that lookup gives the lost-state path the
  same watcher identities `dev.json` would have held. `teardown` then reaps
  both paths the same way.
- **The ordering of PIDs before `quit` is enforced by the fakes.**
  `FakeSupervisor.pids` raises once the world is unreachable, and `quit`
  makes it unreachable. So a unit test that reaps the groups can only pass
  if the PIDs were read first.
- **`escalations()` parsing is two-token today.** A three-token
  `terminate group <pgid>` line makes it raise `ValueError`. That gives the
  new non-fake self-test a genuine red.

## What We're NOT Doing

- Lost `dev.json` **and** an unreachable arbiter: nothing records the PIDs.
- Lost `dev.json` with a reachable arbiter whose watcher has already died
  out of band. Circus no longer lists a PID for that watcher, so its
  orphaned group cannot be found.
- Reaping an orphaned group that holds any live process without the stack
  marker. It is logged and left running.
- Reporting a watcher group that survives the closing SIGKILL, for example
  a member in uninterruptible sleep. `left_running` names only groups the
  stop chose not to signal.
- Descendants that leave the watcher's group with `setsid`.
- Changing or patching circus.
- Changing `grace_kill`, `grace_quit` or any other part of the stop
  sequence. `reap_descendants` keeps its fixed `grace_kill` dwell.
- Loosening `assert_stopped_cleanly`.
- A server-side "child ignores SIGTERM" option. Only the frontend's is
  needed.
- Editing ADR-0041. Its "no orphans" consequence is history; ADRs are
  immutable once accepted.

## Implementation Approach

Bottom-up, one mergeable phase at a time, each driven by a failing test:

1. Make `reap_session` safe to use where a clean stop is required.
2. Teach the dev suite's harness to see group signals.
3. Reap watcher groups in `teardown` (the out-of-band-kill path), proving
   that a dead watcher's group is ours by the stack marker.
4. Feed the lost-state path the watcher identities from the arbiter.

The integration tests that prove each bug, and fail before the fix, live in
the phase that fixes it. That way no phase merges a red suite.

### Deviations from the work item (record in the PR description)

1. **Requirement 4 is implemented as "wait for the group, then SIGKILL only
   a live group".** A bare conditional SIGKILL would SIGKILL reparented
   members moments after their SIGTERM (see Key Discoveries).
2. **One existing `reap_session` test's last assertion is restated.**
   `test_reap_session_signals_the_group_then_kills_what_outlives_the_grace`
   asserted `group_signals[-1] == (100, SIGKILL)`. Both of its processes now
   die from per-PID kills, so no group SIGKILL follows. The test now asserts
   the outcome its name describes. Every other existing test passes
   unchanged.
3. **`build_runner` and `build_group` change slightly.**
   - A group member outside the descendant snapshot that survives SIGTERM
     is now SIGKILLed when the grace period ends, not at once.
   - Every `group_alive` caller now treats a zombie-only group as gone.
     On Linux, an interrupted build's own unreaped leader no longer counts
     as a running build, and a persisted build group holding only zombies
     no longer reads as orphaned.
   - Their tests assert outcomes only and pass unchanged.
4. **The dev unit tests live in
   `tests/unit/tasks/shared/dev/test_lifecycle.py`.** `test_dev.py` only
   covers the invoke adapters. PP-942's criterion is corrected to match.
5. **Each red step runs against the stop path as it stands before that
   test's fix.** Phase 1 changes `reap_session` before any red run, but the
   unchanged stop path never calls `reap_session`, so the red runs fail
   exactly as they would on the original code. The lost-state test's red run
   comes after Phase 3. Phase 3 reaps only recorded watcher identities, and
   the lost-state path has none until Phase 4, so that red run is unaffected
   too.
6. **A dead watcher's group is reaped only with proof of ownership.**
   Requirement 1 says to reap the group. A group with any live member that
   lacks the stack marker is instead logged and left running, because its
   ID may since have been reused (see Key Discoveries).

---

## Phase 1: `reap_session` Waits for the Group Before Its Closing SIGKILL

### Overview

`group_alive` first learns to ignore zombies, so that it means the same
thing on macOS and Linux. Then `reap_session`'s main path and its leaderless
path both end the same way: poll `group_alive` until one deadline, then
SIGKILL the group only if it is still alive. The deadline is fixed when the
first SIGTERM goes out, so the whole reap still fits in one grace period.

### Changes Required:

#### 1. Red: a group holding only zombies is not alive

**File**: `tests/unit/tasks/shared/test_processes.py`
**Changes**: Add to `TestPsutilProcessGroups`. Both tests use real
processes, so they run against each CI platform's own kernel.

```python
def _is_zombie(pid):
    try:
        return psutil.Process(pid).status() == psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False
```

```python
    def test_a_group_whose_only_member_is_a_zombie_is_not_alive(self):
        leader = subprocess.Popen(
            [sys.executable, "-c", "pass"], start_new_session=True
        )
        try:
            assert _deadline_wait(lambda: _is_zombie(leader.pid))
            assert not PsutilProcessOps().group_alive(leader.pid)
        finally:
            leader.wait(timeout=5)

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
            leader.wait(timeout=5)
```

Add a guard alongside them:

```python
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
```

The first test's red is Linux-only: on macOS `killpg` already reports
`EPERM` for a zombie-only group, so it passes there before the change.
Observe the red on Linux, in the ubuntu unit leg of a pushed draft branch
or on any Linux host. The second test passes on both sides of the change. It
guards against filtering so eagerly that a live member is missed. The third
passes before the change too, and fails if the new scan lets a refused
`getpgid` escape.

#### 2. Green: `group_alive` counts only non-zombie members

**File**: `tasks/shared/processes.py`
**Changes**: In `PsutilProcessOps`, add a module-level `_member_pids(pgid)`
that lists every PID whose `os.getpgid` is `pgid`. It skips a process that
vanishes mid-scan, and one whose group `getpgid` refuses to read (only a
security module such as SELinux refuses it), and it never raises. It reads
no command line, so it never drops a member it may not inspect. `group_members` maps those PIDs to `(pid, command)`,
keeping its existing handling of an unreadable command. `group_alive`
requires a member that `is_alive` accepts once `killpg` succeeds.

```python
    def group_alive(self, pgid: int) -> bool:
        # A group with no member this user may signal cannot be this user's,
        # and Linux still counts an unreaped zombie as a member.
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError, PermissionError:
            return False
        return any(self.is_alive(pid) for pid in _member_pids(pgid))
```

**File**: `tests/unit/tasks/shared/doubles.py`
**Changes**: `FakeProc` gains `zombie=False`. A zombie starts not alive.
As in psutil, it keeps its start time, so `identity_matches` still accepts
it. Whether `group_of` still reports its `pgid` depends on the kernel, so
`FakeProcs` takes `zombies_keep_their_group=True`. That is Linux's
behaviour; `False` models macOS, where `getpgid` on a zombie fails.
`group_alive` already counts live members only, so it needs no change.

```python
    def create_time(self, pid):
        p = self.procs.get(pid)
        return p.ct if p and (p.alive or p.zombie) else None

    def identity_matches(self, pid, start):
        ct = self.create_time(pid)
        return ct is not None and abs(ct - start) <= 0.5

    def group_of(self, pid):
        p = self.procs.get(pid)
        if p and p.zombie and self.zombies_keep_their_group:
            return p.pgid
        return p.pgid if p and p.alive else None
```

#### 3. Red: new and extended `reap_session` unit tests

**File**: `tests/unit/tasks/shared/doubles.py`
**Changes**: `FakeProcs` takes an optional `clock`. When it has one,
`signal_group` also records a `TimedGroupSignal`, so tests in both suites
can check when each group signal went out.

```python
class TimedGroupSignal(NamedTuple):
    pgid: int
    number: int
    at: float


class FakeProcs:
    def __init__(self, clock=None):
        ...
        self.clock = clock
        self.timed_group_signals: list[TimedGroupSignal] = []

    def signal_group(self, pgid, number):
        self.group_signals.append((pgid, number))
        if self.clock is not None:
            self.timed_group_signals.append(
                TimedGroupSignal(pgid, number, self.clock.now())
            )
        ...
```

**File**: `tests/unit/tasks/shared/test_processes.py`
**Changes**: Add four tests to `TestReapSession`, extend one and restate
one.

```python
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
```

The zombie-leader test models Linux, where the leader's group is still
reported, so `reap_session` takes its main path with a leader that is
already dead.

Extend the existing orphaned-member test so that it pins when the closing
SIGKILL goes out:

```python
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
```

Restate the end of the existing test:

```python
    def test_reap_session_signals_the_group_then_kills_what_outlives_the_grace(
        self,
    ):
        procs = session_with_leader(ignore_sigterm=True)
        procs.add(101, parent=100, pgid=100, ignore_sigterm=True)
        reap_session(100, procs, FakeClock(), 5.0)
        assert procs.group_signals[0] == (100, signal.SIGTERM)
        assert sorted(procs.killed) == [100, 101]
        assert not procs.group_alive(100)
```

The first three new tests and the extended one fail against today's
unconditional SIGKILL. The shared-grace test is a guard: it passes on both
sides of the change, and fails if the closing step ever starts a fresh grace
of its own.

#### 4. Green: one shared closing step

**File**: `tasks/shared/processes.py`
**Changes**: Fix the deadline before the first signal, and route both paths
through one closing step. Update the `reap_session` docstring in two
places:

- The closing SIGKILL reaches members that are still alive when the grace
  period ends.
- Replace "a group outliving its leader is still signalled by the leader's
  pid, which cannot be reused while the group exists" with the actual
  precondition. A caller passing a dead leader must already know the live
  group is its own: it owns the unreaped child, or the members carry
  something that proves it. A group ID alone cannot, because the group may
  have emptied and the ID been reused.

```python
    snapshot = descendants()
    deadline = clock.now() + grace
    procs.signal_group(leader, signal.SIGTERM)
    escalate([leader, *snapshot], procs, clock, grace, relist=descendants)
    _kill_group_if_it_outlives(leader, procs, clock, deadline=deadline)


def _reap_leaderless_group(
    pgid: int, procs: ProcessGroupOps, clock: Clock, grace: float
) -> None:
    deadline = clock.now() + grace
    procs.signal_group(pgid, signal.SIGTERM)
    _kill_group_if_it_outlives(pgid, procs, clock, deadline=deadline)


def _kill_group_if_it_outlives(
    pgid: int, procs: ProcessGroupOps, clock: Clock, *, deadline: float
) -> None:
    while (remaining := deadline - clock.now()) > 0:
        if not procs.group_alive(pgid):
            return
        clock.sleep(min(_POLL_INTERVAL, remaining))
    if procs.group_alive(pgid):
        procs.signal_group(pgid, signal.SIGKILL)
```

`escalate` keeps its own grace, which starts a moment after the group
SIGTERM. When `escalate` uses its whole grace, the closing step finds the
shared deadline already past and makes one final check. The shared-grace
test pins that bound.

#### 5. Red, then green: `reap_session` never signals a reserved PID or the caller's own group

**File**: `tests/unit/tasks/shared/test_processes.py`
**Changes**: Add to `TestReapSession`:

```python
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
```

Both fail today, through the leaderless path. A reserved PID is worse than
it looks: `reap_tree(1)` would list every orphan the user owns, because
orphans are reparented to init.

**File**: `tasks/shared/processes.py`
**Changes**: Move `_FIRST_ORDINARY_PID` here from `build_group.py`, keep it
private, and export the rule it serves. `reap_session` returns at once for a
reserved leader, and its leaderless branch requires a safe target. A leader
that leads the caller's group is still reaped as a tree, as
`test_a_leader_leading_the_callers_group_gets_no_group_signal` asserts.

```python
_FIRST_ORDINARY_PID = 2


def is_safe_group_target(pgid: int, procs: ProcessGroupOps) -> bool:
    return pgid >= _FIRST_ORDINARY_PID and pgid != procs.own_group()
```

```python
    if leader < _FIRST_ORDINARY_PID:
        return
    group = procs.group_of(leader)
    if (
        group is None
        and is_safe_group_target(leader, procs)
        and procs.group_alive(leader)
    ):
        _reap_leaderless_group(leader, procs, clock, grace)
        return
```

**File**: `tasks/shared/build_measurement/build_group.py`
**Changes**: `_still_running` starts with
`if not is_safe_group_target(pgid, self.procs): return False`. This is a
refactor under the existing `build_group` tests.

### Success Criteria:

#### Automated Verification:

- [x] On Linux, the zombie-only group test fails before the `group_alive` change, and both new `TestPsutilProcessGroups` tests pass after it: `mise run test:unit:tasks --filter "TestPsutilProcessGroups"`
- [x] The three new behaviour tests and the extended orphaned-member test fail before the closing-step change; the shared-grace guard passes: `mise run test:unit:tasks --filter "TestReapSession"`
- [x] All `reap_session` tests pass after it, including the unchanged ones: `mise run test:unit:tasks --filter "TestReapSession"`
- [x] The reserved-PID and caller-group tests fail before step 5 and pass after it: `mise run test:unit:tasks --filter "reserved_leader or callers_own_group"`
- [x] The `build_runner` and `build_group` tests pass unchanged, including after `build_group` moves to the shared guard: `mise run test:unit:tasks --filter "build_runner or build_group"`
- [x] The full unit lane passes: `mise run test:unit:tasks`
- [x] Format, lint and types pass: `mise run build-system:check`
- [x] The pushed branch's unit and integration legs pass on both the ubuntu and the macOS CI runners

#### Manual Verification:

- [x] Diff review: `test_build_runner.py` is untouched, and the only edits to existing `reap_session` tests are the restated and extended assertions.

---

## Phase 2: The Dev Suite Sees Group Signals

### Overview

The escalation record gains group entries: `terminate group <pgid>` and
`kill group <pgid>`. `escalations()` parses them into an `Escalation` with
`group=True`. `assert_stopped_cleanly` filters on the signal name, so it
covers group entries without any change. Its non-fake check compares each
entry's ID with the recorded fake PIDs. For a group entry that ID is the
group's, which equals the watcher fake's PID because circus calls `setsid`
for every watcher. `EscalationRecorder` becomes a full
`ProcessGroupOps`. Nothing in the stop path calls `signal_group` yet, so the
suite behaves exactly as before.

### Changes Required:

#### 1. Red: harness self-tests

**File**: `tests/integration/dev/test_dev_integration.py`
**Changes**: Import `EscalationRecorder` from the driver and `PsutilProcessOps`
(already imported). Add to the harness self-tests section:

```python
def test_the_clean_stop_check_sees_a_group_sigterm_of_a_non_fake(tmp_path):
    unrecorded_pgid = 4242
    dead_fake = f"server {2**31 - 1} 1.0"
    (tmp_path / EVENTS_LOG).write_text(
        f"started {dead_fake}\nsigterm {dead_fake}\n"
    )
    (tmp_path / ESCALATIONS_LOG).write_text(
        f"terminate group {unrecorded_pgid}\n"
    )

    with pytest.raises(AssertionError, match="our code SIGTERMed a non-fake"):
        assert_stopped_cleanly(tmp_path)


def test_the_escalation_record_notes_a_signal_to_a_live_group(tmp_path):
    leader = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
    )
    try:
        recorder = EscalationRecorder(
            PsutilProcessOps(), tmp_path / ESCALATIONS_LOG
        )
        recorder.signal_group(leader.pid, signal.SIGTERM)
        assert escalations(tmp_path) == [
            Escalation("terminate", leader.pid, group=True)
        ]
    finally:
        leader.kill()
        leader.wait()


def test_the_escalation_record_ignores_a_signal_to_a_vanished_group(tmp_path):
    leader = subprocess.Popen(
        [sys.executable, "-c", "pass"], start_new_session=True
    )
    leader.wait()
    recorder = EscalationRecorder(
        PsutilProcessOps(), tmp_path / ESCALATIONS_LOG
    )
    recorder.signal_group(leader.pid, signal.SIGKILL)
    assert escalations(tmp_path) == []
```

These fail today: the first with a `ValueError` from the two-token parse,
the second and third because `EscalationRecorder` has no `signal_group`.

#### 2. Green: parse group entries

**File**: `tests/integration/dev/test_dev_integration.py`
**Changes**:

```python
@dataclasses.dataclass(frozen=True)
class Escalation:
    signal: str
    pid: int
    group: bool = False


def escalations(workspace: Path) -> list[Escalation]:
    record = workspace / ESCALATIONS_LOG
    assert record.exists(), f"no escalation record at {record}"
    return [_escalation(line) for line in record.read_text().splitlines()]


def _escalation(line: str) -> Escalation:
    match line.split():
        case [signal_name, "group", pgid]:
            return Escalation(signal_name, int(pgid), group=True)
        case [signal_name, pid]:
            return Escalation(signal_name, int(pid))
    raise ValueError(f"unreadable escalation record line: {line!r}")
```

#### 3. Green: the recorder signals and records groups

**File**: `tests/integration/dev/dev_integration_driver.py`
**Changes**: `EscalationRecorder` takes a `ProcessGroupOps` and passes the
group queries through. It records a group signal only while the group is
alive. `is_alive` would read a dead watcher's PID as dead even while its
group lives on. Update the class docstring to say it records signals to live
processes and live groups.

```python
_SIGNAL_NAMES = {signal.SIGTERM: "terminate", signal.SIGKILL: "kill"}


class EscalationRecorder:
    def __init__(self, inner: ProcessGroupOps, record: Path) -> None:
        ...

    def group_of(self, pid: int) -> int | None:
        return self._inner.group_of(pid)

    def own_group(self) -> int:
        return self._inner.own_group()

    def group_alive(self, pgid: int) -> bool:
        return self._inner.group_alive(pgid)

    def group_members(self, pgid: int) -> tuple[tuple[int, str], ...]:
        return self._inner.group_members(pgid)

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
```

### Success Criteria:

#### Automated Verification:

- [x] The three new self-tests fail before the green changes: `mise run test:integration:dev --filter "group"`
- [x] They pass after them: `mise run test:integration:dev --filter "group"`
- [x] The existing `assert_stopped_cleanly` self-tests pass unchanged: `mise run test:integration:dev --filter "the_clean_stop_check"`
- [x] The whole dev suite passes: `mise run test:integration:dev`
- [x] Format, lint and types pass: `mise run build-system:check`

#### Manual Verification:

- [x] Diff review: `assert_stopped_cleanly` is untouched.

---

## Phase 3: Reap Watcher Groups When a Watcher Was Killed Out of Band

### Overview

`teardown` gains one step, `reap_watcher_groups`, before `reap_descendants`.
For each recorded watcher identity it decides whether the PID still
addresses that watcher's group:

- **The PID is 0 or 1, or is the caller's own group.** Skip it: a signal
  would reach init or the caller itself.
- **The watcher's identity matches.** Reap it: the PID is still ours. A
  zombie watcher counts too, because a zombie still holds its PID.
- **The PID is alive with a different identity.** Skip it: it has been
  recycled.
- **The watcher is dead and its group is alive.** Survey the members.
  Reap the group only if at least one member carries the stack marker and
  every other live member does too. A member that exits during the survey
  is ignored. If any live member lacks the marker, log the members, leave
  the group running, and report it.
- **Otherwise** (a dead watcher whose group is empty), skip it.

The stack marker is an environment variable, `ACCELERATOR_DEV_STACK`. The
circus ini sets it to the workspace's dev directory on both watchers, and
every process a watcher starts inherits it. Once the watcher has died, the
group ID alone carries no history, so the marker is what proves an orphaned
group belongs to this stack (see Key Discoveries).

Other changes in this phase:

- `DevDeps.killer` widens to `DevProcessOps`, which is `ProcessGroupOps`
  plus `group_member_pids` and `environment_of`.
- The stop path checks Phase 1's `is_safe_group_target` before anything
  else, so a reserved PID or the caller's own group is never surveyed.
- Groups left running travel as `left_running` on `StopResult` and
  `UpResult`, and `dev`, `dev:stop` and `dev:restart` each report them.
- Watcher identities become a `WatcherIdentity` named tuple.
- The two out-of-band tests stop killing subtrees.
- A self-test shows that a group SIGKILL fails the clean-stop check.

`reap_descendants` stays as it is. It still covers the pre-quit arbiter
snapshot and any descendant that left a watcher's group with `setsid`.

### Changes Required:

#### 1. Red: undo the out-of-band workarounds

**File**: `tests/integration/dev/test_dev_integration.py`
**Changes**:

`kill_out_of_band` kills one process only. It has no other callers.

```python
def kill_out_of_band(workspace: Path, pid: int) -> None:
    try:
        victim = psutil.Process(pid)
        start = victim.create_time()
    except psutil.NoSuchProcess:
        return
    with (workspace / KILLED_BY_TEST_LOG).open("a") as log:
        log.write(f"{pid} {start}\n")
    with contextlib.suppress(psutil.NoSuchProcess):
        victim.kill()


def running_roles(workspace: Path) -> set[str]:
    return {
        fake.role for fake in recorded_fakes(workspace) if fake.is_running()
    }
```

```python
def test_stale_cleanup_after_out_of_band_kill(workspace):
    assert_ok(run_driver(workspace, "up"))
    state = read_state(workspace)
    stack = ("arbiter_pid", "server_pid", "frontend_pid")
    for key in stack:
        kill_out_of_band(workspace, state[key])
    assert wait_until(lambda: not any(alive(state[key]) for key in stack))
    assert running_roles(workspace) == {"server-child", "frontend-child"}
    assert run_driver(workspace, "status").returncode == 4
    stop_cleanly(workspace)
    assert not ipc_socket_paths(workspace)[0].exists()
```

```python
def test_status_exit_codes(workspace):
    assert run_driver(workspace, "status").returncode == 4
    assert_ok(run_driver(workspace, "up"))
    assert_ok(run_driver(workspace, "status"))
    kill_out_of_band(workspace, read_state(workspace)["frontend_pid"])
    # Poll rather than a fixed sleep: SIGKILL leaves a zombie until circus (the
    # parent) reaps it, and under parallel-suite load that reap can outlast any
    # fixed wait, so status momentarily still reports both up. respawn=false
    # means once it reads "one" it stays there, so this converges without flap.
    assert wait_until(
        lambda: run_driver(workspace, "status").returncode == 3
    )
    assert "frontend-child" in running_roles(workspace)
    stop_cleanly(workspace)
```

`test_status_exit_codes` now stops inside the test body. So on the red run,
"survived the stop" shows up as a test failure, not a fixture teardown
error. The comments that only restated exit codes are gone.

Run the red step 5 times in a row against the unchanged stop path:

```bash
for run in 1 2 3 4 5; do
  mise run test:integration:dev \
    --filter "test_status_exit_codes or test_stale_cleanup_after_out_of_band_kill"
done
```

Each run must fail both tests with `survived the stop`, naming
`frontend-child` (and, for the stale test, `server-child`).

`test_sigterm_ignoring_frontend_is_sigkilled` asserts
`frontend_pid not in {e.pid for e in escalations(workspace)}`, and from
Phase 2 that set includes group entries too. The assertion still holds
unchanged. Circus signals the frontend's child while the frontend is alive,
then SIGKILLs the frontend. So by the time `reap_watcher_groups` runs, the
frontend's group is empty or holds only zombies, and it is skipped. The
assertion keeps its meaning: our code sent the frontend no signal of either
kind.

#### 2. Red: the group-signal self-test needs an obstinate fake child

**File**: `tests/integration/dev/test_dev_integration.py`

```python
def test_the_clean_stop_check_sees_our_group_kill(unverified_stop_workspace):
    workspace = unverified_stop_workspace
    assert_ok(run_driver(workspace, "up", {"fe_child_ignore_sigterm": True}))
    frontend_pid = read_state(workspace)["frontend_pid"]
    kill_out_of_band(workspace, frontend_pid)
    assert wait_until(lambda: not alive(frontend_pid))

    assert_ok(run_driver(workspace, "stop", {"grace_kill": 0.5}))

    ours = escalations(workspace)
    group_terminate = Escalation("terminate", frontend_pid, group=True)
    assert group_terminate in ours
    after_terminate = ours[ours.index(group_terminate) + 1 :]
    assert any(e.signal == "kill" for e in after_terminate)
    with pytest.raises(AssertionError, match="our code SIGKILLed"):
        assert_stopped_cleanly(workspace)
```

**File**: `tests/integration/dev/fake_process.py`
**Changes**: `spawn_recorded_child(self, *, ignore_sigterm: bool)` appends
`--ignore-sigterm` to the child's argv when set. `parse` gains
`--child-ignore-sigterm` (`store_true`), and `main` passes
`ignore_sigterm=args.child_ignore_sigterm`.

**File**: `tests/integration/dev/dev_integration_driver.py`
**Changes**: In `_frontend_argv`:

```python
    if opts.get("fe_child_ignore_sigterm"):
        argv.append("--child-ignore-sigterm")
```

Before the reaping change this test fails on `group_terminate in ours`,
because nothing sends a group signal yet.

#### 3. Red, then green: both watchers carry the stack marker

**File**: `tests/unit/tasks/shared/dev/test_circus.py`

```python
    def test_both_watchers_carry_the_dev_stack_marker(self):
        spec = _spec()
        ini = render_circus_ini(spec)
        for watcher in ("server", "frontend"):
            assert f"[env:{watcher}]" in ini
            section = ini.split(f"[env:{watcher}]")[1].split("\n[")[0]
            assert f"ACCELERATOR_DEV_STACK = {spec.dev_dir}" in section
```

The test spells the variable out because its name is a contract with every
process the stack starts. It fails today: there is no `[env:server]`
section, and neither section sets the marker.

**File**: `tasks/shared/dev/circus.py`
**Changes**: One function owns both the marker's name and how its value is
formed. The ini renders it, and the stop path compares against it, so the
two cannot drift apart.

```python
class StackMarker(NamedTuple):
    name: str
    value: str


def dev_stack_marker(dev_dir: str | Path) -> StackMarker:
    return StackMarker("ACCELERATOR_DEV_STACK", str(dev_dir))
```

Add an `[env:server]` section, and add the marker to `[env:frontend]`:

```ini
[env:server]
{marker.name} = {marker.value}

[env:frontend]
VISUALISER_INFO_PATH = {spec.server_info_path}
{marker.name} = {marker.value}
```

with `marker = dev_stack_marker(spec.dev_dir)`. `copy_env = true` still
copies the arbiter's environment. Circus adds each `[env:<watcher>]` entry
on top of it.

#### 4. Red, then green: the stop path can inspect a group's members

**File**: `tests/unit/tasks/shared/test_processes.py`
**Changes**: Add `TestPsutilProcessInspection`, and add one test to
`TestPsutilProcessGroups`.

```python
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
            child.wait(timeout=5)

    def test_a_vanished_process_has_no_environment(self):
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait(timeout=5)
        assert PsutilProcessOps().environment_of(child.pid) is None

    def test_an_environment_this_user_may_not_read_is_none(self, mocker):
        mocker.patch.object(
            psutil.Process, "environ", side_effect=psutil.AccessDenied
        )
        assert PsutilProcessOps().environment_of(os.getpid()) is None
```

```python
    def test_a_live_childs_group_lists_its_member_pids(self, grouped_child):
        assert _deadline_wait(
            lambda: PsutilProcessOps().group_member_pids(grouped_child.pid)
            == [grouped_child.pid]
        )
```

**File**: `tasks/shared/processes.py`
**Changes**: `PsutilProcessOps` gains:

```python
    def group_member_pids(self, pgid: int) -> list[int]:
        return _member_pids(pgid)

    def environment_of(self, pid: int) -> dict[str, str] | None:
        try:
            return psutil.Process(pid).environ()
        except psutil.NoSuchProcess, psutil.AccessDenied:
            return None
```

`group_member_pids` reads no command line, so it lists members that
`group_members` would drop as uninspectable. `ProcessGroupOps` is
unchanged, so `build_runner` is untouched.

**File**: `tasks/shared/dev/lifecycle.py`
**Changes**: Add the protocol the stop path needs, and widen
`DevDeps.killer: DevProcessOps`. It is declared here, where it is used,
rather than in `processes.py`. That keeps `ProcessGroupOps`, which
`build_runner` depends on, free of capabilities only the dev stop path
needs.

```python
class DevProcessOps(ProcessGroupOps, Protocol):
    def group_member_pids(self, pgid: int) -> list[int]: ...

    def environment_of(self, pid: int) -> Mapping[str, str] | None: ...
```

**File**: `tests/unit/tasks/shared/doubles.py`
**Changes**: `FakeProc` gains `env=None` and `exits_when_inspected=False`.
The second models a member that exits between the liveness check and the
environment read.

```python
    def group_member_pids(self, pgid):
        return [pid for pid, _ in self._members(pgid)]

    def environment_of(self, pid):
        p = self.procs.get(pid)
        if p and p.exits_when_inspected:
            p.alive = False
        return p.env if p and p.alive else None
```

**File**: `tests/integration/dev/dev_integration_driver.py`
**Changes**: `EscalationRecorder` takes a `DevProcessOps` and passes
`group_member_pids` and `environment_of` through unrecorded.

`tasks/dev.py` needs no change: `PsutilProcessOps` now satisfies
`DevProcessOps`.

#### 5. Red: unit tests for watcher-group reaping

**File**: `tests/unit/tasks/shared/dev/test_lifecycle.py`
**Changes**: Import `pytest`, `signal` and `dev_stack_marker`. Add a helper
and seven tests to `TestTeardown`. `_orch_deps` puts the dev directory at
`tmp_path / "dev"`. `_healthy_state` records server `9001` and frontend
`9002`, both with start time `6000.0`.

```python
def _stack_env(dev_dir):
    name, value = dev_stack_marker(dev_dir)
    return {name: value}
```

```python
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
```

The first four fail today, the zombie test under both kernels' semantics:

- In the third, member `9003` is in the live watcher's group but is not its
  child, so `reap_descendants` never reaches it.
- In the fourth, the watcher is a zombie whose start time still matches. A
  zombie holds its PID, so the group is provably ours, and its unmarked
  member is reaped all the same. Under Linux semantics `reap_session` takes
  its main path; under macOS semantics it takes the leaderless path.

The last two are guards that pass on both sides:

- The empty-group guard pins the "group still alive" check.
- The recycled-PID guard pins the check that skips a live PID with a
  different identity. Without that check, step 6 would reap the group, and
  step 8 would survey it and log it as left running. The log assertion
  catches the second case.

`test_recycled_child_pid_is_skipped` must also stay green.

#### 6. Green: reap the watcher groups

**File**: `tasks/shared/dev/lifecycle.py`
**Changes**:

- Import `reap_session`.
- Introduce `WatcherIdentity`, and use it for `TargetSet.watcher_identities`
  and in `snapshot_targets`. The type now says what the comment on
  `watcher_identities` said, so delete that comment.
- In `teardown`, call `reap_watcher_groups(targets, deps)` just before
  `reap_descendants(state, targets, deps)`.
- `reap_descendants`' docstring now names what it still covers: the
  pre-quit arbiter snapshot, and descendants that left a watcher's group.
  Drop its claim to catch "orphans reparented away from a dead arbiter".

```python
class WatcherIdentity(NamedTuple):
    pid: int
    start_time: float


def reap_watcher_groups(targets: TargetSet, deps: DevDeps) -> None:
    for watcher in targets.watcher_identities:
        if _addresses_our_watcher_group(watcher, deps.killer):
            reap_session(
                watcher.pid, deps.killer, deps.clock, deps.grace_kill
            )


def _addresses_our_watcher_group(
    watcher: WatcherIdentity, killer: DevProcessOps
) -> bool:
    if killer.identity_matches(watcher.pid, watcher.start_time):
        return True
    if killer.is_alive(watcher.pid):
        return False
    return killer.group_alive(watcher.pid)
```

The identity check comes first, so a watcher that dies between two checks
falls through to the group branch instead of being mistaken for a recycled
PID.

#### 7. Red: the dead-watcher branch needs proof of ownership

**File**: `tests/unit/tasks/shared/dev/test_lifecycle.py`
**Changes**: Extend the first step-5 test so that it also checks the audit
trail:

```python
        log = deps.diagnostic_log.read_text()
        assert "reaping process group 9002" in log
        assert "9003" in log
```

Add to `TestTeardown`:

```python
    def test_an_orphaned_group_holding_a_stranger_is_left_running_and_named(
        self, tmp_path
    ):
        procs = FakeProcs()
        procs.add(
            9003, 6000.0, parent=1, pgid=9002, env=_stack_env(tmp_path / "dev")
        )
        procs.add(9004, 7000.0, parent=1, pgid=9002, command="daemon")
        world = FakeWorld(procs, reachable=False)
        deps = _orch_deps(tmp_path, procs=procs, world=world)
        write_dev_state(deps.state_path, _healthy_state(deps))

        result = do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9004)
        assert result.kind == "clean"
        (left,) = result.left_running
        assert (left.pgid, left.strangers) == (9002, (9004,))
        assert "9004" in deps.diagnostic_log.read_text()

    def test_a_member_marked_by_another_workspace_is_a_stranger(
        self, tmp_path
    ):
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
        state = dataclasses_replace(
            _healthy_state(deps), frontend_pid=reserved
        )
        write_dev_state(deps.state_path, state)

        do_stop(deps)

        assert procs.group_signals == []
        assert procs.is_alive(9003)
        assert reserved not in procs.terminated
        log = deps.diagnostic_log
        assert not log.exists() or "process group" not in log.read_text()
```

Each test asserts its safety property first, so a red run fails on the
signal it must not send, never on a missing field. The reserved-PID test
moves the caller's group to `4242`, so PID `1` is refused by the
reserved-PID bound, not by the caller-group check.

Phase 1 already makes `reap_session` refuse a reserved PID and a
leaderless group that is the caller's own. So the dev-side guard shows
up in these tests in other ways:

- In the caller-group test, as a per-PID SIGTERM: `reap_session` falls back
  to a tree reap of the dead watcher's PID.
- In the reserved-PID test, as a survey that logs the reserved group and
  reports it as left running.

Against step 6:

- These fail, and so does the extended first test, because step 6 reaps any
  live group whose watcher is dead and writes no audit line:
  - the stranger test;
  - the other-workspace test;
  - the all-exit test;
  - the caller-group test.
- The all-exit test's `terminated` and log assertions also catch a later
  loss of the "at least one marked member" rule. Without that rule, step 8
  would log a reap. It would then hand `reap_session` a group that has
  emptied, which falls back to a tree reap of the dead PID.
- Two tests are guards that pass against step 6:
  - `test_a_member_exiting_while_inspected_is_no_stranger` fails if a member
    that exits mid-check is counted as a stranger.
  - The reserved-PID test fails if the dev stop path surveys a reserved
    group.

#### 8. Green: guard the dead-watcher branch

**File**: `tasks/shared/dev/lifecycle.py`
**Changes**: Step 8 replaces step 6's `reap_watcher_groups` and removes
`_addresses_our_watcher_group`. Its checks move, guarded, into
`_reap_watcher_group`.

- The decision about an orphaned group is a pure survey of the killer and
  one `StackMarker`, built once per teardown.
- The logging and signalling happen where the survey's result is acted on.
- `reap_watcher_groups` returns the groups it left running, and `teardown`
  records them on the result.

```python
class OrphanedGroup(NamedTuple):
    pgid: int
    ours: tuple[int, ...]
    strangers: tuple[int, ...]


@dataclasses.dataclass
class StopResult:
    kind: str  # "clean" | "refused" | "survivor"
    pid: int | None = None
    message: str | None = None
    left_running: tuple[OrphanedGroup, ...] = ()
```

```python
def reap_watcher_groups(
    targets: TargetSet, deps: DevDeps
) -> list[OrphanedGroup]:
    """Reap each recorded watcher's group; return the groups left running."""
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
    if killer.is_alive(watcher.pid) or not killer.group_alive(watcher.pid):
        return None
    group = _survey_orphaned_group(watcher.pid, marker, killer)
    if group.strangers:
        log_diagnostic(
            deps,
            f"left process group {group.pgid} running: it outlived its "
            f"watcher but holds processes from outside this dev stack "
            f"{group.strangers}; members {killer.group_members(group.pgid)}",
        )
        return group
    if group.ours:
        log_diagnostic(
            deps,
            f"reaping process group {group.pgid}, which outlived its "
            f"watcher: {killer.group_members(group.pgid)}",
        )
        reap_session(group.pgid, killer, deps.clock, deps.grace_kill)
    return None


def _survey_orphaned_group(
    pgid: int, marker: StackMarker, killer: DevProcessOps
) -> OrphanedGroup:
    """Sort a group that outlived its watcher into this stack and strangers.

    A live group's ID cannot be reused, but nothing shows the group has been
    live without a break since the watcher died. If it ever emptied, the ID
    may now belong to an unrelated group, so each member must prove it is
    ours. A member that exits during the survey is neither.
    """
    ours: list[int] = []
    strangers: list[int] = []
    for pid in killer.group_member_pids(pgid):
        if _carries(marker, pid, killer):
            ours.append(pid)
        elif killer.is_alive(pid):
            strangers.append(pid)
    return OrphanedGroup(pgid, tuple(ours), tuple(strangers))


def _carries(marker: StackMarker, pid: int, killer: DevProcessOps) -> bool:
    environment = killer.environment_of(pid)
    if environment is None:
        return False
    return environment.get(marker.name) == marker.value
```

In `teardown`:

```python
    left_running = reap_watcher_groups(targets, deps)
    reap_descendants(state, targets, deps)
    remove_artifacts(state, deps, result, lock_held=lock_held)
    return dataclasses.replace(result, left_running=tuple(left_running))
```

Some notes on how this behaves:

- **Workspaces are kept apart.** The marker's value is the workspace's dev
  directory, so one workspace's stop never reaps another workspace's
  groups.
- **What counts as ours.** A member counts as ours only if it carries the
  marker. A member that is still alive without one, including one whose
  environment cannot be read, is a stranger. A group with no member proven
  ours is never reaped.
- **The safety guard is checked twice.** The dev stop path checks
  `is_safe_group_target` before any survey, so a reserved PID never reaches
  the survey or the log. `reap_session` checks it again (Phase 1), which
  protects every caller.

#### 9. Red, then green: every command that stops the stack reports groups left running

**File**: `tests/unit/tasks/shared/dev/test_lifecycle.py`
**Changes**: Add to `TestDoRestart`:

```python
    def test_groups_the_stop_left_running_are_carried_into_the_result(
        self, tmp_path, mocker
    ):
        procs = FakeProcs()
        deps = _orch_deps(tmp_path, procs=procs, world=FakeWorld(procs))
        left = (OrphanedGroup(9002, (), (9004,)),)
        mocker.patch(
            "tasks.shared.dev.lifecycle.do_stop",
            return_value=StopResult("clean", left_running=left),
        )
        mocker.patch(
            "tasks.shared.dev.lifecycle.bring_up",
            return_value=UpResult("started"),
        )
        assert do_restart(deps).left_running == left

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
```

Add to `TestBringUp`, reusing the happy-path test's set-up:

```python
    def test_groups_a_stale_teardown_left_running_are_reported(
        self, tmp_path, mocker
    ):
        ...
        left = (OrphanedGroup(9002, (), (9004,)),)
        mocker.patch(
            "tasks.shared.dev.lifecycle.reuse_or_teardown",
            return_value=ReuseOutcome(
                "proceed", stop_result=StopResult("clean", left_running=left)
            ),
        )

        result = bring_up(deps)

        assert result.kind == "started"
        assert result.left_running == left
```

**File**: `tests/unit/tasks/test_dev.py`
**Changes**: Add one test each to `TestUpAdapter`, `TestStopAdapter` and the
restart adapter's tests. Each returns a result whose `left_running` holds
`OrphanedGroup(9002, (), (9004,))`, and asserts that the printed output
names group `9002` and stranger `9004`.

All of these fail before the change: neither result type has
`left_running`, `do_restart` truncates nothing itself, and `bring_up` takes
no `fresh_log`.

**File**: `tasks/shared/dev/lifecycle.py`
**Changes**:

- `UpResult` gains `left_running: tuple[OrphanedGroup, ...] = ()`.
- `reuse_or_teardown` returns `ReuseOutcome("proceed", stop_result=result)`
  after a clean teardown.
- `_bring_up_locked` copies `outcome.stop_result.left_running` onto every
  result it returns after that teardown.
- `bring_up` takes `fresh_log: bool = True` and passes it to
  `_bring_up_locked`, which truncates `dev.log` only when it is set.
- `do_restart` truncates `dev.log` once, before its stop, so the log covers
  both the stop and the start:

```python
def do_restart(deps: DevDeps) -> UpResult:
    _truncate_diagnostic_log(deps)
    result = do_stop(deps)
    if result.kind == "clean":
        started = bring_up(deps, fresh_log=False)
        return dataclasses.replace(started, left_running=result.left_running)
    ...
```

Keep `do_restart`'s docstring.

**File**: `tasks/dev.py`
**Changes**: One helper renders the groups for all three commands, next to
"Dev stack stopped.". `up` and `restart` call it before acting on the
result's kind, so the report survives a failed launch. `stop` calls it after
printing its message.

```python
def _report_groups_left_running(
    left_running: tuple[OrphanedGroup, ...],
) -> None:
    for group in left_running:
        print(
            f"Left process group {group.pgid} running: it outlived its "
            f"watcher but holds processes from outside this dev stack "
            f"{list(group.strangers)}. See the dev diagnostic log, dev.log."
        )
```

#### 10. Correct PP-942's unit-test path

**File**: `meta/work/PP-942-dev-stack-teardown-orphans-watcher-children.md`
**Changes**: In the "Dev unit tests" criterion, replace
`tests/unit/tasks/test_dev.py` with
`tests/unit/tasks/shared/dev/test_lifecycle.py`. Update `last_updated`.

### Success Criteria:

#### Automated Verification:

- [x] Red step: 5 consecutive runs of the filtered `test_status_exit_codes or test_stale_cleanup_after_out_of_band_kill` lane each fail both tests with `survived the stop`, naming a watcher's child
- [x] Red step: the group-kill self-test fails on its missing group SIGTERM before step 6: `mise run test:integration:dev --filter "test_the_clean_stop_check_sees_our_group_kill"`
- [x] The stack-marker test fails before the ini change and passes after it: `mise run test:unit:tasks --filter "dev_stack_marker"`
- [x] The inspection tests fail before `group_member_pids` and `environment_of` exist and pass after them: `mise run test:unit:tasks --filter "TestPsutilProcessInspection or group_lists_its_member_pids"`
- [x] The first four step-5 tests fail before step 6 (the zombie test under both kernels' semantics), and the empty-group and recycled-PID guards pass on both sides: `mise run test:unit:tasks --filter "TestTeardown"`
- [x] The step-7 tests fail before step 8, except the exiting-member and reserved-PID guards, which pass on both sides: `mise run test:unit:tasks --filter "TestTeardown"`
- [x] All of `TestTeardown` passes after step 8: `mise run test:unit:tasks --filter "TestTeardown"`
- [x] The step-9 tests fail before step 9 and pass after it: `mise run test:unit:tasks --filter "left_running or diagnostics_survive_the_restart"`
- [x] All of `TestDoRestart`, `TestBringUp` and the `tasks/dev.py` adapter tests pass: `mise run test:unit:tasks --filter "TestDoRestart or TestBringUp or Adapter"`
- [x] Green: 5 consecutive passing runs of the whole dev lane: `mise run test:integration:dev`
- [x] The full unit lane passes: `mise run test:unit:tasks`
- [x] Format, lint and types pass (pyrefly checks the widened `killer` and `EscalationRecorder`): `mise run build-system:check`
- [x] The pushed branch's unit and integration legs pass on both the ubuntu and the macOS CI runners

#### Manual Verification:

- [x] With a real `mise run dev` stack, SIGKILL the frontend's npm process alone, then run `mise run dev:stop`. Confirm that `pgrep -g <frontend_pid>` prints nothing, and that `.accelerator/tmp/dev/dev.log` records the reaped group and its members.
  - 2026-12-13, macOS: frontend npm 94554 led group 94554 with vite 94606
    and esbuild 94607. After `kill -KILL 94554`, vite was reparented to
    PID 1 and both stayed in the group. `dev:stop` logged `reaping process
    group 94554, which outlived its watcher` with both members; afterwards
    `pgrep -g 94554` printed nothing (exit 1), and no arbiter, server,
    vite or esbuild process or listener remained.
- [x] Diff review: no new function in the dev stop path calls `os.killpg` or `signal_group` directly. Group signals go through `reap_session`.
  - Reviewed `reap_watcher_groups`, `_reap_watcher_group`,
    `_survey_orphaned_group`, `_carries`, `teardown`, `reuse_or_teardown`,
    `bring_up`, `_bring_up_locked`, `_launch_after_teardown`,
    `snapshot_targets`, `do_restart`, `dev_stack_marker`,
    `render_circus_ini`, `_report_groups_left_running`, `up`, `stop`,
    `restart`, `PsutilProcessOps.group_member_pids` and
    `PsutilProcessOps.environment_of`. The only new signalling calls are
    the two `reap_session` calls in `_reap_watcher_group`; the per-PID
    `terminate`/`kill` calls in the stop path are unchanged.

---

## Phase 4: Reap Watcher Groups When `dev.json` Is Lost

### Overview

Before `teardown` sends `quit`, `_stop_without_state` asks the reachable
arbiter for each watcher's PID and start time, and writes them into the
synthetic state. From there Phase 3's `reap_watcher_groups` does the rest.
The bring-up lookup in `_record_watcher_pid` is extracted so both paths
share it. Finally, PP-123 and PP-962 are updated.

### Changes Required:

#### 1. Red: child-spawning watchers on the lost-state test

**File**: `tests/integration/dev/test_dev_integration.py`

```python
def test_discovery_survives_lost_state_file(workspace):
    assert_ok(run_driver(workspace, "up"))
    arbiter = read_state(workspace)["arbiter_pid"]
    (workspace / ".accelerator/tmp/dev/dev.json").unlink()
    stop_cleanly(workspace)
    assert not alive(arbiter)
```

Run it 5 times in a row before the green change:

```bash
for run in 1 2 3 4 5; do
  mise run test:integration:dev --filter "test_discovery_survives_lost_state_file"
done
```

Every run must fail with `survived the stop`, naming a watcher's child. The
failure depends on circus losing a race:

1. `send_signal_process` lists the watcher's children.
2. It signals the watcher.
3. `send_signal_child` lists the children again before signalling each
   one, and finds none once the watcher has exited.

The fakes exit as soon as they get SIGTERM, so they almost always win that
race. If a red run passes, the race was not reproduced on that run.
Investigate before moving on rather than discounting it.

#### 2. Red: unit tests for the lost-state path

**File**: `tests/unit/tasks/shared/doubles.py`
**Changes**: `FakeProcs` gains `orphan_children_of(pid)`, which reparents
`pid`'s direct children to PID 1.

```python
    def orphan_children_of(self, pid):
        for proc in self.procs.values():
            if proc.parent == pid:
                proc.parent = 1
```

**File**: `tests/unit/tasks/shared/dev/test_lifecycle.py`
**Changes**: Give `FakeWorld` a `quit_orphans_children` flag. It models
circus losing its race: when set, `do_quit` orphans each `quit_kills`
watcher's direct children instead of killing them, then kills the watcher.

```python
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
```

```python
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
        assert "frontend" in deps.diagnostic_log.read_text()
```

`FakeSupervisor.pids` raises once `quit` has made the world unreachable. So
these tests pass only if the PIDs were read before `quit`.

`FakeLauncher` gives both watchers one `child_ct`, so a swap of the two
start times would go unnoticed. Replace it with `server_ct=6000.0` and
`frontend_ct=6100.0`. Then extend `TestBringUp`'s happy-path test to assert
that `server_start_time` is `6000.0` and `frontend_start_time` is `6100.0`.
It passes on both sides of the change, and guards the refactor of
`_record_watcher_pid` against dropping or swapping start times.

#### 3. Green: identify the running watchers before `quit`

**File**: `tasks/shared/dev/lifecycle.py`
**Changes**: Extract the lookup from `_record_watcher_pid`, reuse it there,
and call it from `_stop_without_state`, after the probe and before
`teardown`. Type watcher names as `WatcherName` through
`_record_watcher_pid`, `_running_watcher` and `_note_watcher`, so that
pyrefly rejects an unknown name.

```python
WatcherName = Literal["server", "frontend"]
WATCHERS: tuple[WatcherName, ...] = ("server", "frontend")


def _running_watcher(
    endpoint: str, deps: DevDeps, name: WatcherName
) -> WatcherIdentity | None:
    sup = deps.client_factory(endpoint, timeout=deps.probe_timeout)
    try:
        pids = sup.pids(name)
    except SupervisorUnreachableError:
        pids = []
    finally:
        _maybe_close(sup)
    if not pids:
        return None
    start = deps.killer.create_time(pids[0])
    return None if start is None else WatcherIdentity(pids[0], start)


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


def _record_watcher_pid(
    launched: LaunchedArbiter, deps: DevDeps, name: WatcherName
) -> None:
    identity = _running_watcher(launched.endpoint, deps, name)
    if identity is None:
        return
    _note_watcher(launched.state, name, identity)
    write_dev_state(deps.state_path, launched.state)


def _identify_running_watchers(state: DevState, deps: DevDeps) -> None:
    for name in WATCHERS:
        identity = _running_watcher(state.endpoint, deps, name)
        if identity is None:
            log_diagnostic(
                deps,
                f"dev-state lost and the running {name} watcher could not be "
                f"identified (the arbiter was unreachable or listed none, or "
                f"the watcher exited first), so its process group cannot be "
                f"reaped",
            )
        else:
            _note_watcher(state, name, identity)
```

Keep `_record_watcher_pid`'s existing docstring: it explains why the
recording is incremental. In `_stop_without_state`:

```python
    if _probe_status(synthetic, deps, timeout=deps.probe_timeout) is None:
        remove_artifacts(synthetic, deps, StopResult("clean"), lock_held=False)
        return StopResult("clean", message="Dev stack not running.")
    _identify_running_watchers(synthetic, deps)
    return teardown(synthetic, deps, lock_held=False)
```

#### 4. Close out the linked work items

**File**: `meta/work/PP-123-unified-dev-task-for-visualiser.md`
**Changes**:

- Tick the `dev:stop` criterion ("both processes and all their child
  processes terminate … no process in the recorded server/frontend process
  groups survives") and append "(delivered by PP-942)".
- Leave the cross-platform criterion unticked, and add a note that its
  "`dev:stop` leaves no orphaned node/server processes" clause is delivered
  by PP-942.
- Update `last_updated`.

**File**: `meta/work/PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build.md`
**Changes**: On line 364, replace "and 0371 (PP-942), a draft" with wording
that says it is done. Update `last_updated`.

### Success Criteria:

#### Automated Verification:

- [x] Red step: 5 consecutive runs of `mise run test:integration:dev --filter "test_discovery_survives_lost_state_file"` each fail with `survived the stop`, naming a watcher's child
- [x] The two new lost-state unit tests fail before the green change: `mise run test:unit:tasks --filter "test_lost_state"`
- [x] The extended `TestBringUp` happy path passes on both sides of the refactor: `mise run test:unit:tasks --filter "test_happy_path_starts_records_pids"`
- [x] All of `TestTeardown` and `TestBringUp` pass after it: `mise run test:unit:tasks --filter "TestTeardown or TestBringUp"`
- [x] Green: 5 consecutive passing runs of the whole dev lane: `mise run test:integration:dev`
- [x] Every edited work item's frontmatter is valid: `accelerator corpus frontmatter validate --file <path>` for PP-123, PP-942 and PP-962
- [x] The pushed branch's unit and integration legs pass on both the ubuntu and the macOS CI runners
  - CI run 49140622888 on `2ebae4f5` passed, every job green or skipped.
- [x] Done: `mise run` exits 0 end to end

#### Manual Verification:

- [x] With a real `mise run dev` stack, note both watchers' PIDs, delete `.accelerator/tmp/dev/dev.json` and run `mise run dev:stop`. Confirm that `pgrep -g <pid>` prints nothing for either watcher.
  - 2026-12-13, macOS: server 65217 led group 65217 alone; frontend npm
    65219 led group 65219 with vite 65270 and esbuild 65272. After
    deleting `dev.json`, `dev:stop` printed `Dev stack stopped.` and
    `dev.log` stayed empty, so the arbiter named both watchers before
    `quit`. Afterwards `pgrep -g 65217` and `pgrep -g 65219` each printed
    nothing (exit 1), no arbiter, server, npm, vite or esbuild process or
    listener remained, and the socket directory was removed.
- [x] PP-123 shows the ticked criterion and the note; PP-962 no longer calls PP-942 a draft.
  - PP-123's `dev:stop` criterion is ticked with "(delivered by PP-942)",
    and its cross-platform criterion, still unticked, notes that PP-942
    delivers its orphan clause. PP-962 calls 0371 (PP-942) done in its
    Dependencies list and in its context, where the plan named only the
    Dependencies line.

---

## Testing Strategy

### Unit Tests:

- **`group_alive`** (`test_processes.py`, real processes):
  - a zombie-only group is not alive;
  - a zombie leader with a live member is alive.
- **Process inspection** (`test_processes.py`): a live child's environment
  is readable; a vanished process has none; an unreadable environment is
  `None`; a group lists its member PIDs.
- **`reap_session`** (`test_processes.py`):
  - no group SIGKILL when every member exits within the grace;
  - no group SIGKILL when a member exits part-way through it;
  - no group SIGKILL when a zombie leader (Linux semantics) takes the main
    path;
  - a group SIGKILL only at or after the deadline when a member ignores
    SIGTERM;
  - the closing SIGKILL shares the first SIGTERM's grace;
  - PIDs 0 and 1, and a leaderless group that is the caller's own, are
    never signalled.

  The existing leaderless, tree-fallback and caller-group tests are
  unchanged.
- **The circus ini** (`test_circus.py`): both watchers carry the stack
  marker.
- **Dev stop** (`test_lifecycle.py`, `TestTeardown`):
  - a group outliving its watcher gets one SIGTERM and no SIGKILL;
  - a SIGTERM-ignoring member is SIGKILLed only after `grace_kill`;
  - a live watcher's group is reaped beyond its children;
  - a zombie watcher still names its group, under Linux and macOS zombie
    semantics;
  - a dead watcher with an empty group gets no signal at all;
  - an orphaned group is reaped and logged when its members carry this
    stack's marker;
  - an orphaned group holding a stranger, or a member marked by another
    workspace, is left running, logged and named in the stop's message;
  - a member exiting mid-survey is no stranger, and a group whose members
    all exit is left alone;
  - a recycled live watcher PID leading its own group is left alone;
  - the caller's own group and PIDs 0 and 1 are never signalled;
  - a recycled live PID is still skipped;
  - with lost state and a reachable arbiter, the PIDs come from the arbiter
    before `quit`, and each named watcher's group is reaped;
  - a watcher the arbiter does not name is logged.
- **Bring-up** (`TestBringUp`): recorded start times survive the refactor;
  groups a stale teardown left running reach the result.
- **Restart** (`TestDoRestart`): groups the stop left running reach the
  result, and the stop's diagnostics survive the restart.
- **Adapters** (`test_dev.py`): `dev`, `dev:stop` and `dev:restart` each
  print the groups left running.

### Integration Tests:

- `test_status_exit_codes`: the frontend watcher alone is killed; stop is
  clean and `frontend-child` received SIGTERM.
- `test_stale_cleanup_after_out_of_band_kill`: the arbiter and both watchers
  are killed one at a time; both children are reaped cleanly.
- `test_discovery_survives_lost_state_file`: child-spawning watchers, lost
  `dev.json`, clean stop.
- Self-tests:
  - a group SIGKILL fails the clean-stop check;
  - a group SIGTERM to a non-fake fails it;
  - the recorder records live groups only;
  - the three existing checks are unchanged.
- The whole dev lane runs 5 times in a row in Phases 3 and 4, and on both
  CI platforms.

### Manual Testing Steps:

1. Run `mise run dev`, SIGKILL the frontend's npm PID alone, run
   `mise run dev:stop`, and confirm with `pgrep -g` that its group is
   empty.
2. Run `mise run dev`, delete `dev.json`, run `mise run dev:stop`, and
   confirm that both groups are empty.
3. Run `mise run dev` and then `mise run dev:stop` with nothing killed, and
   confirm the stop still completes promptly.

## Performance Considerations

- **A normal stop barely changes.** Each watcher group is reaped one after
  the other. When its members obey SIGTERM, a reap returns after one or two
  0.1 s polls. In the dev suite, where `grace_kill` is 0.5 s, the stop gains
  a fraction of a second.
- **The worst case is longer.** Only when members ignore SIGTERM does each
  group take the full `grace_kill`, two in all.
- **`group_alive` now scans the process table** whenever `killpg` finds the
  group, once per 0.1 s poll. That costs a few milliseconds on a developer
  machine.
- **The ownership check reads each member's environment once**, and only
  for a dead watcher's group.
- **`reap_descendants` keeps its fixed `grace_kill` dwell.**
- **PP-962 classes this as build-changing.** The dev integration suite runs
  in every warm no-op `default` run, and its watchers spawn children again.

## Migration Notes

`dev.json`'s format is unchanged: a watcher's group ID is its recorded PID.

A stack started before this change has no `ACCELERATOR_DEV_STACK` marker.
If one of its watchers is killed out of band, the stop logs the orphaned
group and leaves it running instead of reaping it. `dev`, `dev:stop` and
`dev:restart` each name it. Live watchers are
unaffected. Restarting such a stack once (`mise run dev:stop`, then
`mise run dev`) brings it under the new behaviour.

## References

- Work item: `meta/work/PP-942-dev-stack-teardown-orphans-watcher-children.md`
- Codebase research: `meta/research/codebase/2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children.md`
- PP-956 plan (the harness): `meta/plans/2026-11-15-PP-956-parallelise-the-serial-test-suites.md`
- PP-960 plan (the origin of `reap_session`): `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md`
- `reap_session` and `_reap_leaderless_group`: `tasks/shared/processes.py:181-222`
- The stop path: `tasks/shared/dev/lifecycle.py:648-872`
- The circus race: `.venv/lib/python3.14/site-packages/circus/watcher.py:691-719`, `circus/process.py:538-546`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: A process group is alive only while it has a non-zombie member

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `killpg(pgid, 0)` as the whole test, as before
- **Why**: Linux keeps an unreaped zombie in its group while macOS does
  not, so the bare `killpg` probe called a zombie-only group alive on Linux
  only. The closing group SIGKILL would then wait out the whole grace and
  signal a group that needs none.
- **Cost**: every `group_alive` call that finds the group scans the process
  table.
- **Enforced at**: `tasks/shared/processes.py` —
  `return any(self.is_alive(pid) for pid in _member_pids(pgid))`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_processes.py::TestPsutilProcessGroups::test_a_group_whose_only_member_is_a_zombie_is_not_alive`
  - `tests/unit/tasks/shared/test_processes.py::TestPsutilProcessGroups::test_a_group_with_a_zombie_leader_and_a_live_member_is_alive`

### D2: Group membership is read from `getpgid` alone

- **Decided in**: plan
- **Status**: active
- **Alternatives**: list members through `psutil.process_iter`, reading
  each command line as `group_members` did
- **Why**: a member whose command line this user may not read is still a
  member; dropping it would make a live group read as dead. A process whose
  group `getpgid` refuses to read is skipped rather than raised.
- **Cost**: a member only a security module hides from `getpgid` is not
  counted.
- **Enforced at**: `tasks/shared/processes.py` —
  `def _member_pids(pgid: int) -> list[int]:`
- **Pinned by**: `tests/unit/tasks/shared/test_processes.py::TestPsutilProcessGroups::test_a_process_whose_group_cannot_be_read_is_skipped`

### D3: `reap_session` waits for the group, then SIGKILLs it only if it is still alive

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep the unconditional closing group SIGKILL
  - check `group_alive` once, straight after `escalate`
- **Why**: `escalate` waits only for the leader and its listed
  descendants. A reparented member gets the group SIGTERM but nothing waits
  for it, so a check made at once would SIGKILL it while it is still
  exiting.
- **Cost**: a member outside the descendant snapshot that ignores SIGTERM
  is now SIGKILLed when the grace ends, not at once.
- **Enforced at**: `tasks/shared/processes.py` —
  `_kill_group_if_it_outlives(leader, procs, clock, deadline=deadline)`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_processes.py::TestReapSession::test_a_group_whose_members_all_obey_sigterm_is_not_killed`
  - `tests/unit/tasks/shared/test_processes.py::TestReapSession::test_a_member_exiting_during_the_grace_is_not_killed`
  - `tests/unit/tasks/shared/test_processes.py::TestReapSession::test_a_zombie_leader_takes_the_main_path_without_a_group_kill`
  - `tests/unit/tasks/shared/test_processes.py::TestReapSession::test_an_orphaned_group_member_is_killed_by_the_closing_group_signal`

### D4: The closing group SIGKILL shares the grace of the first SIGTERM

- **Decided in**: plan
- **Status**: active
- **Alternatives**: give the closing wait a fresh grace of its own after
  `escalate`
- **Why**: the whole reap must still fit in one grace period, so callers'
  stop budgets hold.
- **Cost**: when `escalate` uses its whole grace, the closing step makes
  only one final liveness check.
- **Enforced at**:
  - `tasks/shared/processes.py` — `deadline = clock.now() + grace`, the
    line before `procs.signal_group(leader, signal.SIGTERM)` in
    `reap_session` (the same text recurs in `escalate` and
    `_reap_leaderless_group`)
  - `tasks/shared/processes.py` —
    `pgid: int, procs: ProcessGroupOps, clock: Clock, *, deadline: float`
- **Pinned by**: `tests/unit/tasks/shared/test_processes.py::TestReapSession::test_the_closing_kill_shares_the_grace_of_the_first_sigterm`

### D5: `reap_session` never signals a reserved PID or the caller's own leaderless group

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave the guard to each caller, as `build_group` did
  with its own copy of the reserved-PID bound
- **Why**: `killpg(0)` signals the caller's own group, a reserved leader
  reaped as a tree would list every orphan reparented to init, and a
  leaderless group that is the caller's own would signal the caller. One
  shared rule protects every caller.
- **Cost**: none beyond one comparison per call.
- **Enforced at**:
  - `tasks/shared/processes.py` —
    `def is_safe_group_target(pgid: int, procs: ProcessGroupOps) -> bool:`
  - `tasks/shared/processes.py` — `if leader < _FIRST_ORDINARY_PID:`
  - `tasks/shared/build_measurement/build_group.py` —
    `if not is_safe_group_target(pgid, self.procs):`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_processes.py::TestReapSession::test_a_reserved_leader_is_never_signalled`
  - `tests/unit/tasks/shared/test_processes.py::TestReapSession::test_the_callers_own_group_is_never_signalled_without_its_leader`

### D6: The escalation record writes a group signal as its own entry, `<signal> group <pgid>`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: record a group signal as `<signal> <pgid>`, the same
  shape as a per-process signal
- **Why**: the self-tests must tell a group signal from a signal to the
  leader's PID alone. The clean-stop check still covers group entries
  without change, because it filters on the signal name and a group's ID is
  its watcher fake's PID.
- **Cost**: the parser rejects any record line of another shape, so a new
  entry kind needs a new case.
- **Enforced at**: `tests/integration/dev/test_dev_integration.py` —
  `case [signal_name, "group", pgid]:`
- **Pinned by**: `tests/integration/dev/test_dev_integration.py::test_the_clean_stop_check_sees_a_group_sigterm_of_a_non_fake`

### D7: The recorder notes a group signal only while the group is alive

- **Decided in**: plan
- **Status**: active
- **Alternatives**: note it only while the leader's PID is alive, as the
  recorder does for a per-process signal
- **Why**: once a watcher has died its PID reads as dead, while the group
  it led can live on. Checking the leader would hide exactly the group
  signals the dev suite must see; noting every group signal would count a
  signal to a group that had already emptied.
- **Cost**: none beyond one group-liveness check per group signal.
- **Enforced at**: `tests/integration/dev/dev_integration_driver.py` —
  `if self._inner.group_alive(pgid):`
- **Pinned by**:
  - `tests/integration/dev/test_dev_integration.py::test_the_escalation_record_notes_a_signal_to_a_live_group`
  - `tests/integration/dev/test_dev_integration.py::test_the_escalation_record_ignores_a_signal_to_a_vanished_group`

### D8: Circus gives both watchers an environment marker naming this workspace's dev directory

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - trust a dead watcher's group ID alone, because the kernel will not
    reuse it while the group is live
  - compare members' start times or command lines with the watcher's
- **Why**: once a watcher is dead its group ID carries no history: the
  group may have emptied and the ID been reused, for example by a
  daemon after a reboot left `dev.json` stale. Only something the stack's
  own processes carry, and pass on to what they start, can prove an
  orphaned group is ours. One function owns the marker's name and value,
  so the ini that sets it and the stop that checks it cannot drift.
- **Cost**: a stack started before this change carries no marker, so an
  orphaned group of its own is left running until it is restarted once.
- **Enforced at**: `tasks/shared/dev/circus.py` —
  `def dev_stack_marker(dev_dir: str | Path) -> StackMarker:`
- **Pinned by**: `tests/unit/tasks/shared/dev/test_circus.py::TestRenderCircusIni::test_both_watchers_carry_the_dev_stack_marker`

### D9: The dev stop path's extra process capabilities live in its own protocol

- **Decided in**: plan
- **Status**: active
- **Alternatives**: add `group_member_pids` and `environment_of` to
  `ProcessGroupOps` in `tasks/shared/processes.py`
- **Why**: only the dev stop path needs to list a group's members without
  their command lines, or read a member's environment. Declaring
  `DevProcessOps` where it is used keeps `ProcessGroupOps`, which
  `build_runner` depends on, free of them.
- **Cost**: the dev suite's recorder and the unit double implement two more
  pass-through methods.
- **Enforced at**: `tasks/shared/dev/lifecycle.py` —
  `class DevProcessOps(ProcessGroupOps, Protocol):`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_processes.py::TestPsutilProcessInspection::test_a_live_childs_environment_is_readable`
  - `tests/unit/tasks/shared/test_processes.py::TestPsutilProcessGroups::test_a_live_childs_group_lists_its_member_pids`

### D10: Teardown reaps each recorded watcher's process group through `reap_session`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep finding a watcher's children by the PID of a watcher that may be
    dead
  - signal the group directly from the dev stop path
- **Why**: circus starts every watcher with `setsid`, so its PID is its
  group ID and its children stay in the group after it dies, when they can
  no longer be listed as its children. `reap_session` already waits for
  the group and SIGKILLs only what outlives the grace. `reap_descendants`
  runs afterwards, unchanged, for the pre-quit arbiter snapshot and any
  descendant that left its watcher's group.
- **Cost**: a stop waits up to `grace_kill` once more per watcher group
  whose members ignore SIGTERM.
- **Enforced at**: `tasks/shared/dev/lifecycle.py` —
  `def reap_watcher_groups(`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_watcher_group_outliving_its_watcher_is_terminated_not_killed`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_watcher_group_member_ignoring_sigterm_is_killed_after_grace`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_live_watchers_group_is_reaped_beyond_its_children`
  - `tests/integration/dev/test_dev_integration.py::test_status_exit_codes`
  - `tests/integration/dev/test_dev_integration.py::test_stale_cleanup_after_out_of_band_kill`

### D11: A watcher whose recorded identity still matches is reaped first, zombie or not

- **Decided in**: plan
- **Status**: active
- **Alternatives**: check whether the watcher is alive before its identity
- **Why**: a zombie still holds its PID, so a matching start time proves
  the group is ours. Checking identity first also means a watcher that
  dies between two checks falls through to the dead-watcher branch rather
  than being mistaken for a recycled PID. A live PID whose identity no
  longer matches is skipped.
- **Cost**: none.
- **Enforced at**: `tasks/shared/dev/lifecycle.py` —
  `if killer.identity_matches(watcher.pid, watcher.start_time):`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_zombie_watcher_still_names_its_group`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_recycled_watcher_pid_leading_its_own_group_is_left_alone`

### D12: A dead watcher's group is reaped whenever it is still alive

- **Decided in**: plan
- **Status**: superseded by D13
- **Alternatives**: require proof that the group still belongs to this
  stack
- **Why**: the first step towards reaping the group a watcher killed out
  of band leaves behind; an empty group is never signalled.
- **Cost**: a group whose ID was reused after the watcher's group emptied
  would be reaped too.
- **Enforced at**: `tasks/shared/dev/lifecycle.py` —
  `return killer.group_alive(watcher.pid)`
- **Pinned by**: `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_dead_watcher_with_an_empty_group_is_never_signalled`

### D13: A dead watcher's group is reaped only when its live members all carry this stack's marker

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D12
- **Alternatives**:
  - reap a dead watcher's group whenever it is alive, as D12 did
  - reap only the members that carry the marker, by PID
- **Why**: nothing shows a dead watcher's group has been live without a
  break since the watcher died, so its ID may now belong to an unrelated
  group. A member proves it is ours by carrying `ACCELERATOR_DEV_STACK`
  set to this workspace's dev directory. A member that exits during the
  survey is neither ours nor a stranger, and a group with no member
  proven ours is never reaped. A group holding a stranger is logged with
  its members, left running, and returned as `left_running`.
- **Cost**: a group holding a live process the stop cannot prove is ours,
  including one whose environment it may not read, keeps running and must
  be stopped by hand.
- **Enforced at**:
  - `tasks/shared/dev/lifecycle.py` —
    `group = _survey_orphaned_group(watcher.pid, marker, killer)`
  - `tasks/shared/dev/lifecycle.py` —
    `return environment.get(marker.name) == marker.value`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_watcher_group_outliving_its_watcher_is_terminated_not_killed`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_an_orphaned_group_holding_a_stranger_is_left_running_and_named`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_member_marked_by_another_workspace_is_a_stranger`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_group_whose_members_all_exit_while_inspected_is_left_alone`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_member_exiting_while_inspected_is_no_stranger`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_dead_watcher_with_an_empty_group_is_never_signalled`

### D14: The dev stop path refuses an unsafe group target before it looks at the group

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rely on `reap_session`'s own guard alone
- **Why**: `reap_session` refuses a reserved PID and the caller's own
  leaderless group, but the dev stop path would still survey such a
  group, log it and report it as left running, or fall back to a tree
  reap of the dead watcher's PID. Checking `is_safe_group_target` first
  keeps a reserved PID or the caller's group out of the survey and the
  log altogether.
- **Cost**: one comparison per recorded watcher.
- **Enforced at**: `tasks/shared/dev/lifecycle.py` —
  `if not is_safe_group_target(watcher.pid, killer):`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_the_callers_own_group_is_never_signalled`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_watcher_recorded_as_a_reserved_pid_is_never_signalled`

### D15: `dev:restart` clears `dev.log` once, before its stop

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the start clear the log, as `bring_up` always had
- **Why**: the stop now logs a group it reaped or left running. A restart
  whose start cleared the log would erase that record moments after
  reporting it.
- **Cost**: `bring_up` gains a `fresh_log` flag that only `do_restart`
  turns off.
- **Enforced at**:
  - `tasks/shared/dev/lifecycle.py` —
    `started = bring_up(deps, fresh_log=False)`
  - `tasks/shared/dev/lifecycle.py` — `if fresh_log:`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestDoRestart::test_the_stops_diagnostics_survive_the_restart`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestBringUp::test_a_launch_starts_a_fresh_diagnostic_log`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestBringUp::test_a_launch_asked_to_keep_the_log_keeps_it`

### D16: Groups a stop left running travel on the result of every command that stops the stack

- **Decided in**: plan
- **Status**: superseded by D23
- **Alternatives**: record them only in `dev.log`
- **Why**: a group left running is a process the user must stop by hand,
  so the command that left it must be able to say so. `dev` tears a stale
  stack down before it starts, and `dev:restart` stops before it starts,
  so `UpResult` carries the stop's `left_running` as `StopResult` does,
  even when the launch that follows fails.
- **Cost**: two result types gain a field, and `bring_up` copies it onto
  every result it returns after a stale teardown.
- **Enforced at**:
  - `tasks/shared/dev/lifecycle.py` —
    `return ReuseOutcome("proceed", stop_result=result)`
  - `tasks/shared/dev/lifecycle.py` —
    `result, left_running=stale_teardown.left_running`
  - `tasks/shared/dev/lifecycle.py` —
    `return dataclasses.replace(started, left_running=result.left_running)`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestBringUp::test_groups_a_stale_teardown_left_running_are_reported`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestDoRestart::test_groups_the_stop_left_running_are_carried_into_the_result`

### D17: `dev`, `dev:stop` and `dev:restart` each print the groups left running

- **Decided in**: plan
- **Status**: active
- **Alternatives**: print them only from `dev:stop`
- **Why**: each of the three commands can stop a stack and leave a group
  running. `dev` and `dev:restart` print the report before acting on the
  result's kind, so it survives a launch that fails afterwards. One helper
  renders it for all three, pointing at `dev.log` for the members.
- **Cost**: none.
- **Enforced at**: `tasks/dev.py` — `def _report_groups_left_running(`
- **Pinned by**:
  - `tests/unit/tasks/test_dev.py::TestUpAdapter::test_groups_left_running_are_reported`
  - `tests/unit/tasks/test_dev.py::TestStopAdapter::test_groups_left_running_are_reported`
  - `tests/unit/tasks/test_dev.py::TestRestartAdapter::test_groups_left_running_are_reported_when_the_start_fails`

### D18: Watcher names are a closed type, checked exhaustively

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep watcher names as plain strings, with an `else`
  branch that treats any name other than `server` as the frontend
- **Why**: the bring-up record and the lost-state stop now share one lookup
  and one place that writes a watcher's identity into the state. A
  `Literal` name with `assert_never` lets pyrefly reject an unknown name,
  where the old `else` would have recorded it as the frontend.
- **Cost**: adding a watcher means extending the type and the match.
- **Enforced at**:
  - `tasks/shared/dev/lifecycle.py` —
    `WatcherName = Literal["server", "frontend"]`
  - `tasks/shared/dev/lifecycle.py` — `assert_never(name)`
- **Pinned by**: `tests/unit/tasks/shared/dev/test_lifecycle.py::TestBringUp::test_happy_path_starts_records_pids_and_returns_started`

### D19: With `dev.json` lost, the stop reads each watcher's identity from the arbiter before `quit`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - leave the lost-state stop to circus's own `quit`, as before
  - survey every process carrying the stack marker, without the arbiter
- **Why**: circus re-lists a watcher's children only after signalling the
  watcher, and finds none once it has exited, so its children were never
  signalled. Read before `quit`, the arbiter gives the same watcher
  identities `dev.json` would have held, and `reap_watcher_groups` then
  reaps both paths the same way. A watcher the arbiter cannot name is
  logged.
- **Cost**: a watcher that died out of band before a lost-state stop is
  not listed by circus, so its orphaned group is not found.
- **Enforced at**: `tasks/shared/dev/lifecycle.py` —
  `_identify_running_watchers(synthetic, deps)`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_lost_state_reaps_the_groups_of_watchers_the_arbiter_names`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_lost_state_reaps_only_the_watchers_the_arbiter_names`
  - `tests/integration/dev/test_dev_integration.py::test_discovery_survives_lost_state_file`

### D20: A member whose environment cannot be read is unreadable, not a stranger

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - keep filing every live member without the marker as a stranger
  - count an unreadable member as ours
- **Why**: a member proves it is ours only by showing the marker, so an
  unreadable member must still keep its group from being reaped. But
  calling it a process from outside this dev stack states a reason the
  stop does not know. On macOS it is usually the stack's own npm, whose
  environment cannot be read once it rewrites its process title. The
  survey sorts each member as ours, foreign, unreadable or gone, and
  `OrphanedGroup` carries the unreadable members beside the strangers,
  so the log and the printed report each give the reason that applies.
- **Cost**: `OrphanedGroup` gains a field. A group holding an unreadable
  member is still left running and must be stopped by hand.
- **Enforced at**:
  - `tasks/shared/dev/lifecycle.py` — `return MemberOwnership.UNREADABLE`
  - `tasks/shared/dev/lifecycle.py` — `if group.holds_unproven_members:`
  - `tasks/dev.py` — `watcher but {group.why_left_running()}`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_member_whose_environment_cannot_be_read_is_unreadable`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_group_of_only_unreadable_members_is_left_running`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_an_orphaned_group_holding_a_stranger_is_left_running_and_named`
  - `tests/unit/tasks/test_dev.py::TestStopAdapter::test_an_unreadable_member_is_reported_as_unreadable`
  - `tests/unit/tasks/test_dev.py::TestStopAdapter::test_a_stranger_is_reported_as_from_outside_the_stack`

### D21: An empty environment counts as unreadable

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: count an empty environment as proof the member is
  foreign, since it carries no marker
- **Why**: everything the stack starts inherits the marker along with
  the rest of its environment, so a member of ours never really has an
  empty one. psutil reads an empty environment on macOS for a process
  that rewrote its title, and on Linux for a zombie. The stop cannot
  tell either from a process started with no environment, so an empty
  read shows nothing about ownership. A member whose environment reads
  empty and that has exited is gone, as before.
- **Cost**: a process genuinely started with an empty environment is
  reported as unreadable, not foreign. Either way its group is left
  running.
- **Enforced at**: `tasks/shared/dev/lifecycle.py` — `if not environment:`
- **Pinned by**: `tests/unit/tasks/shared/dev/test_lifecycle.py::TestTeardown::test_a_member_whose_environment_cannot_be_read_is_unreadable[empty]`

### D22: `dev:restart` clears `dev.log` only while it holds the workspace lock

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - clear the log without the lock, as D15 first did
  - hold the lock across the whole stop and start
  - wait for the lock before clearing
- **Why**: a `dev` mid-launch holds the lock while it writes to
  `dev.log`, so a clear made without the lock can wipe that launch's
  lines. The restart takes the lock without waiting, clears the log only
  if it got the lock, and releases it before the stop. `bring_up` then
  takes the lock itself, and is still asked to keep the log, so D15
  holds. Holding the lock across the stop and start would change how a
  restart races a `dev`, which this finding did not call for.
- **Cost**: a restart racing a launch keeps the old log lines. A `dev`
  that tries the lock in the moment the restart holds it reports that
  another `dev` is starting.
- **Enforced at**: `tasks/shared/dev/lifecycle.py` —
  `with workspace_lock(deps.lock_path) as no_launch_running:`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestDoRestart::test_a_restart_racing_a_launch_keeps_the_launchs_log`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestDoRestart::test_a_restart_clears_the_log_and_still_launches`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestDoRestart::test_the_stops_diagnostics_survive_the_restart`

### D23: Every group a command left running reaches its result, once each

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D16
- **Alternatives**:
  - carry only the first stop's groups, as D16 did
  - collect the groups from `dev.log` instead of from each teardown
- **Why**: a launch that fails tears its own stack down, and that
  teardown can leave a group running. Its groups were logged but never
  reached the `UpResult`, and `bring_up` and `do_restart` replaced the
  result's groups with the earlier stop's. Each teardown inside a launch
  now puts its groups on the failed result through one helper, and
  `UpResult.preceded_by` puts a stop's groups ahead of the result's own,
  so each group appears once, in the order it was left.
- **Cost**: none beyond one helper and one method.
- **Enforced at**:
  - `tasks/shared/dev/lifecycle.py` —
    `def preceded_by(self, stop: StopResult) -> UpResult:`
  - `tasks/shared/dev/lifecycle.py` —
    `return result.preceded_by(stale_teardown)`
  - `tasks/shared/dev/lifecycle.py` — `return started.preceded_by(result)`
  - `tasks/shared/dev/lifecycle.py` — `left_running=stop.left_running,`
  - `tasks/shared/dev/lifecycle.py` —
    `return ReuseOutcome("proceed", stop_result=result)`
- **Pinned by**:
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestBringUp::test_groups_a_failed_launchs_teardown_left_running_are_reported`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestBringUp::test_groups_left_running_by_the_stale_teardown_and_the_launch_add_up`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestBringUp::test_groups_a_stale_teardown_left_running_are_reported`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestDoRestart::test_groups_the_stop_and_the_start_left_running_add_up`
  - `tests/unit/tasks/shared/dev/test_lifecycle.py::TestDoRestart::test_groups_the_stop_left_running_are_carried_into_the_result`

### D24: `group_alive` scans a signallable group twice before calling it empty

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - trust `killpg(pgid, 0)` alone on macOS, where it already fails for a
    group holding only zombies
  - rescan until `killpg` fails, which never ends on Linux for a group
    holding only zombies
  - restore the unconditional closing group SIGKILL
- **Why**: a member that forks after a scan's PID snapshot and exits
  before its own group is read leaves its child out of that scan, so the
  group read as empty and the child, forked after the group SIGTERM, got
  no SIGKILL either. When `killpg` still reaches the group but the scan
  finds no live member, a second `killpg` and scan see the child. On
  macOS a successful `killpg` means a live member exists, so the second
  scan runs only when it can find one. On Linux it also runs for a
  zombie-only group, which is rare and cheap. Both scans report only
  members that are live and in the group, so the change cannot make a
  dead group read as alive.
- **Cost**: a member that forks and exits during both scans in a row can
  still be missed. On Linux a zombie-only group costs a second scan.
- **Enforced at**: `tasks/shared/processes.py` —
  `for _ in range(_GROUP_SCANS):`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_processes.py::TestPsutilProcessGroups::test_a_member_forked_after_the_first_scan_began_keeps_it_alive`
  - `tests/unit/tasks/shared/test_processes.py::TestPsutilProcessGroups::test_a_group_whose_only_member_is_a_zombie_is_not_alive`

### D25: A test of circus's own escalation waits for the arbiter as long as half a driver run

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - raise production's `grace_quit`
  - widen the test's budget to another guessed figure
  - stop the test from checking that the stop never signalled the
    arbiter
- **Why**: circus counts `graceful_timeout` in event-loop polls, not
  seconds, and stops its watchers on one thread, so its own SIGTERM to
  SIGKILL escalation has no wall-clock bound. Production handles an
  overrun as designed: it signals the arbiter, then reaps the watcher
  groups. So the defaults stay, and only the test's 8 s was a guess.
  Pausing the arbiter for 10 s once it logs `Arbiter exiting` reproduces
  the flake every time with 8 s, and passes with this budget. The stop
  returns as soon as the arbiter exits, so a quick circus costs nothing;
  half the driver's timeout leaves the other half for a stop whose
  fallback does fire to fail as a finding, not as a timeout.
- **Cost**: a circus that really hangs makes this test take about a
  minute to fail.
- **Enforced at**: `tests/integration/dev/test_dev_integration.py` —
  `CIRCUS_ESCALATION_PATIENCE = DRIVER_TIMEOUT / 2`
- **Pinned by**: `tests/integration/dev/test_dev_integration.py::test_sigterm_ignoring_frontend_is_sigkilled`
