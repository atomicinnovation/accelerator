---
type: "work-item"
id: "PP-942"
title: "Dev-Stack Teardown Orphans Watcher Children"
date: "2026-11-15T23:06:54+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "bug"
priority: "low"
parent: "work-item:PP-953"
blocks: ["work-item:PP-962"]
derived_from: ["plan:2026-11-15-PP-956-parallelise-the-serial-test-suites"]
relates_to: ["work-item:PP-956", "work-item:PP-123"]
external_id: "PP-942"
aliases: ["0371"]
tags: ["build-system", "dev-task", "circus", "teardown"]
last_updated: "2026-12-13T12:15:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-942: Dev-Stack Teardown Orphans Watcher Children

**Kind**: Bug
**Status**: Ready
**Priority**: Low
**Author**: Toby Clemson

## Summary

`dev:stop` can leave members of a watcher's process group running after the
watcher itself has gone. It happens on two paths:

- a watcher was SIGKILLed out of band, with or without the arbiter, while
  `dev.json` is intact;
- `dev.json` was lost while the arbiter was still reachable.

Both break PP-123's promise that no process in a watcher's group survives a
stop. The fix reaps watcher process groups, and needs a small change to the
shared `reap_session` helper (Requirement 4). It also restores the dev
suite's child-spawning coverage and teaches the suite's escalation record
to see group signals.

## Context

The dev stack runs under **circus**, a third-party process supervisor. A
**watcher** is a process circus supervises: the server or the frontend. The
**arbiter** is the circus daemon that supervises them; its `quit` command
stops the watchers and then the arbiter itself. **`dev.json`** is the dev
stack's state file: when the stack starts, the dev task records the arbiter
and watcher PIDs in it. **Our code** means the dev task's stop path
(`tasks/shared/dev/lifecycle.py`), as opposed to the test harness. The dev
integration suite runs **fakes** in place of the real server and frontend:
small stand-in processes that can spawn a child and that log `started` and,
on SIGTERM, `sigterm` before exiting at once. A fake's child is itself a
recorded fake and logs the same events.

PP-956's Phase 1 made the suite record every fake's SIGTERM receipt and
assert that no recorded fake survives a stop. That exposed two paths on
which members of the server and frontend watchers' process groups are
orphaned:

1. **Out-of-band kill.** When a watcher is SIGKILLed outside our code, its
   children are reparented. `reap_descendants`
   (`tasks/shared/dev/lifecycle.py`) lists the children of recorded PIDs
   only, so it can no longer reach them. The same holds when the arbiter is
   killed too.
2. **Lost `dev.json`.** `do_stop` falls back to `_stop_without_state`, which
   has no recorded watcher PIDs. Circus's `stop_children` relies on
   `send_signal_process` → `send_signal_child`, which lists the watcher's
   children only *after* it has signalled the watcher. A watcher that exits
   promptly on SIGTERM, without waiting for its children, is gone by then,
   so its children are never signalled. On the normal path,
   `reap_descendants` hides this race by reaching the children through the
   recorded PIDs.

The suite found this; nobody has reported it in real use. npm usually
forwards SIGTERM and waits for its child, which narrows the second path in
practice, but the gap is still real.

Circus already starts every watcher with `os.setsid()`, so each watcher
leads its own process group and its children inherit it. A group outlives
its leader, so it can still be signalled after the watcher is gone.
`reap_session` in `tasks/shared/processes.py` already reaps exactly that
kind of group.

To keep the suite green, PP-956 worked around the gap in
`tests/integration/dev/test_dev_integration.py`:

- `test_discovery_survives_lost_state_file` runs childless watchers.
- `test_stale_cleanup_after_out_of_band_kill` and `test_status_exit_codes`
  kill a watcher through `kill_out_of_band`, which SIGKILLs the watcher's
  whole subtree instead of just the watcher.

### Reproduction

The setup is the one the dev integration suite uses: its driver
(`tests/integration/dev/dev_integration_driver.py`) brings the stack up with
fakes, and the fakes spawn a child unless told not to.

Out-of-band kill:

1. Start the dev stack with child-spawning watchers.
2. SIGKILL the frontend watcher alone (or the arbiter and both watchers).
3. Run `dev:stop`.
4. Expected: no member of the killed watcher's process group survives.
   Actual: the watcher's child is still running.

Lost `dev.json`:

1. Start the dev stack with child-spawning watchers that exit at once on
   SIGTERM.
2. Delete `dev.json`.
3. Run `dev:stop`.
4. Expected: every watcher's child receives SIGTERM and none survives.
   Actual: the children are never signalled and keep running.

## Requirements

1. **Out-of-band kill.** When `dev.json` is intact and a watcher has been
   SIGKILLed outside our code, whether or not the arbiter was killed too,
   `dev:stop` reaps the members of that watcher's process group. It sends
   SIGTERM first. Only if members are still alive after `grace_kill` (our
   SIGTERM grace, see Technical Notes) does it send SIGKILL, to the group
   or to the surviving members; either is acceptable.
2. **Lost `dev.json`.** When the arbiter is still reachable, `dev:stop` gets
   the watcher PIDs from it before sending `quit`, then reaps their process
   groups as in Requirement 1.
3. **Reuse `reap_session`.** Reuse `reap_session` (or the group primitives
   behind it) instead of writing new reaping code, unless it turns out not
   to fit. If it doesn't fit, the PR description records why.
4. **No SIGKILL to an empty group.** `reap_session` sends its closing group
   SIGKILL only to a group that still has members. A SIGKILL to an empty
   group reaches nobody, so this changes nothing anyone can observe for
   `build_measurement/build_runner.py`. But it keeps a clean stop, one in
   which every member exits within `grace_kill`, free of SIGKILLs from our
   code, so it passes `assert_stopped_cleanly`. This requirement applies
   only when the dev stop path reaps through `reap_session`; if Requirement
   3's fallback is used, it lapses.
5. **Undo PP-956's workarounds.**
   - `test_discovery_survives_lost_state_file` runs child-spawning watchers
     again.
   - `test_status_exit_codes` and `test_stale_cleanup_after_out_of_band_kill`
     kill processes, not subtrees: the first SIGKILLs the frontend watcher
     alone, the second SIGKILLs the arbiter and both watchers, each on its
     own. Both kill through `kill_out_of_band`, which kills the whole
     subtree, so the helper itself changes: either it gains a process-only
     mode, or a separate helper kills a single process.
   - The escalation record (the log of every SIGTERM and SIGKILL our code
     sends) also records group signals, each keyed by the process-group ID,
     which is the watcher's PID. So group reaping is visible to
     `assert_stopped_cleanly`.
   - `assert_stopped_cleanly` itself is not loosened. Today it asserts that
     our code sent no SIGKILL; that our code sent SIGTERM only to fakes;
     that no fake survives; that every fake the test did not kill logged
     SIGTERM; and that `dev.log` shows no timeout-branch output. A recorded
     group SIGTERM counts as a SIGTERM of the watcher, which is a fake. A
     recorded group SIGKILL counts as a SIGKILL by our code and fails the
     check.

## Acceptance Criteria

- [ ] **Watcher killed out of band.** Given a running dev stack with
      `dev.json` intact whose frontend watcher has a child, when the
      frontend watcher alone is SIGKILLed and `dev:stop` runs, then no
      member of that watcher's process group survives, and each member that
      outlived the watcher received SIGTERM from our code before any SIGKILL
      from our code.
- [ ] **Arbiter and watchers killed.** Given a running dev stack with
      `dev.json` intact, when the arbiter and both watchers have been
      SIGKILLed while their children are alive and `dev:stop` runs, then no
      member of either watcher's process group survives, and each member
      that outlived its watcher received SIGTERM from our code before any
      SIGKILL from our code.
- [ ] **Lost `dev.json`.** Given a running dev stack whose watchers exit
      promptly on SIGTERM without waiting for their children, as the suite's
      fakes do, and whose `dev.json` has been deleted, when `dev:stop` runs,
      then every member of each watcher's process group received SIGTERM and
      none survives.
- [ ] **Dev suite.** Given `tests/integration/dev/test_dev_integration.py`,
      when it runs:
  - `test_discovery_survives_lost_state_file` runs with child-spawning
    watchers;
  - `test_status_exit_codes` SIGKILLs the frontend watcher alone, and
    `test_stale_cleanup_after_out_of_band_kill` SIGKILLs the arbiter and
    both watchers, each process on its own and not its subtree; in both,
    the watchers' children are still alive when `dev:stop` runs;
  - `test_status_exit_codes` verifies "Watcher killed out of band",
    `test_stale_cleanup_after_out_of_band_kill` verifies "Arbiter and
    watchers killed", and `test_discovery_survives_lost_state_file`
    verifies "Lost `dev.json`";
  - all three pass `assert_stopped_cleanly`;
  - the red step: the updated tests, with PP-956's workarounds undone, run
    against the unchanged stop path in `tasks/shared/dev/lifecycle.py` and
    the unchanged `reap_session`. Each fails `assert_stopped_cleanly` with
    "survived the stop", naming a watcher's child, on every one of 5
    consecutive runs. The fakes exit at once on SIGTERM, which makes the
    lost-state race reliable;
  - the `assert_stopped_cleanly` self-tests
    (`test_the_clean_stop_check_sees_our_forced_kill`,
    `test_the_clean_stop_check_sees_a_sigterm_of_a_non_fake`,
    `test_the_clean_stop_check_sees_a_survivor`) pass unchanged;
  - a new self-test shows that group signals reach the escalation record:
    given a stack with `dev.json` intact whose frontend watcher has been
    SIGKILLed out of band and whose surviving child ignores SIGTERM, when
    `dev:stop` runs with a short `grace_kill`, then the escalation record
    holds a group terminate keyed by the watcher's PID followed by a kill
    (to the group or to the child), and `assert_stopped_cleanly` fails with
    "our code SIGKILLed";
  - a new self-test shows a group SIGTERM to a non-fake is still caught:
    given an escalation record holding a group terminate keyed by a PID
    that is not a recorded fake, `assert_stopped_cleanly` fails with "our
    code SIGTERMed a non-fake".
- [ ] **Dev unit tests.** Given
      `tests/unit/tasks/shared/dev/test_lifecycle.py`, when it runs, then unit
      tests with test-double process-group ops assert that:
  - for a watcher group that outlives its leader and whose members all exit
    within `grace_kill`, the stop sends one group SIGTERM and no SIGKILL;
  - for a watcher group that outlives its leader and has a member still
    alive after `grace_kill`, the stop sends a group SIGTERM, and sends a
    SIGKILL only once the test-double clock has advanced by `grace_kill`;
  - with no recorded state and a reachable arbiter, the watcher PIDs are read
    from the arbiter before `quit` is sent, and their groups are then reaped.
- [ ] **`reap_session` unit tests.** Given
      `tests/unit/tasks/shared/test_processes.py`, when it runs, then:
  - when the leader and every member exit within the grace period, no group
    SIGKILL is sent;
  - when a member ignores SIGTERM, the group is SIGKILLed only after the
    grace period;
  - the existing `reap_session` tests still pass;
  - `tests/unit/tasks/shared/build_measurement/test_build_runner.py`
    passes unchanged.
- [ ] **Reuse.** The dev stop path adds no new function that signals a
      process group: group signals go through `ProcessGroupOps.signal_group`
      via `reap_session` or `_reap_leaderless_group`. Otherwise, the PR
      description names the gap that prevented this.
- [ ] **PP-123.** PP-123's `dev:stop` criterion ("both processes and all
      their child processes terminate, the `circus` arbiter exits, and no
      process in the recorded server/frontend process groups survives") is
      ticked and refers to PP-942. Its cross-platform criterion is not
      ticked, since it also covers `dev:status` and macOS/Linux parity, but
      gains a note that its "`dev:stop` leaves no orphaned node/server
      processes" clause is delivered by PP-942.

## Open Questions

None.

## Dependencies

- Blocked by: none. It builds on PP-956's dev-suite harness (fakes, the
  escalation record, `assert_stopped_cleanly`, `kill_out_of_band`), which
  has already merged.
- Blocks: PP-962, whose condition records (its committed build measurements
  under each host setting) must measure the build as epic PP-953 leaves it.
  A **warm no-op `default` run** is a bare `mise run` with nothing changed
  since the last one; a change is **build-changing** if it can alter what
  that run does or how long it takes.
  This item counts as build-changing in PP-962's sense, not because of
  Requirement 4, but because it changes the dev integration suite that
  every warm no-op `default` run executes: watchers spawn children again,
  and `dev:stop` reaps their groups. That can change how long the run
  takes. PP-962 is medium priority and cannot finish until this item lands,
  so this item is scheduled by PP-962's need, not by its own low priority.
- External: circus. The fix relies on two circus behaviours, and any circus
  upgrade must keep both:
  - circus starts each watcher with `os.setsid()`;
  - before `quit`, a reachable arbiter's `pids` command returns each
    watcher's live PIDs (the lost-`dev.json` path).
- Shared code: `reap_session` is also used by
  `build_measurement/build_runner.py`. Requirement 4 must leave that
  runner's behaviour unchanged.
- On completion: update PP-123 as the "PP-123" acceptance criterion
  describes.

## Assumptions

- **Circus makes each watcher a group leader.** Circus's preexec calls
  `os.setsid()` for every watcher, so each watcher's PID is its process
  group ID.
- **Children stay in the watcher's group.** That holds for the suite's fakes
  and for npm → node → esbuild. It fails for a child that calls `setsid`
  itself. Such a child is not a member of the watcher's group, and these
  criteria do not cover it. `reap_session` reaches it through its
  descendant snapshot (the list of descendants it takes before sending any
  signal), but only while the leader is alive.
- **The arbiter reports the right PIDs.** Before `quit`, the arbiter's
  `pids` command for each watcher returns the PIDs the dev task would have
  recorded in `dev.json`.

## Technical Notes

- **Circus.** Watchers are started with `os.setsid()` in
  `circus/process.py`'s preexec. The child-signalling race is in
  `circus/watcher.py` (`send_signal_process`) and `circus/process.py`
  (`send_signal_child`).
- **Reaping helpers.** `reap_session` and `_reap_leaderless_group` live in
  `tasks/shared/processes.py`. With the leader alive, `reap_session` today
  ends with an unconditional `signal_group(leader, SIGKILL)`; with the
  leader gone, `_reap_leaderless_group` already SIGKILLs only a group that is
  still alive. Requirement 4 brings the first case into line with the
  second.
- **The grace period.** `grace_kill` (`DevDeps`, 2 s) is our SIGTERM grace
  before SIGKILL. `grace_quit` covers circus's own shutdown and is not used
  for group reaping.
- **The killer's type.** `DevDeps.killer` is typed `ProcessOps`. Group
  reaping will probably widen it to `ProcessGroupOps`. The dev suite's
  `EscalationRecorder` (`tests/integration/dev/dev_integration_driver.py`)
  then wraps `signal_group` as well.
- **Where the PIDs come from.** The lost-state path could take the watcher
  PIDs from `Supervisor.pids(name)`, which `_record_watcher_pid` already
  uses.
- **The out-of-band killer.** `kill_out_of_band` lists
  `root.children(recursive=True)` before signalling anything, so every
  caller kills the subtree. A watcher-only kill must skip that listing but
  still record the watcher's identity in the killed-by-test record (the log
  of processes the test itself killed), so that `assert_stopped_cleanly` can
  tell the test's kill apart from ours.

## Drafting Notes

- **Kind and priority.** Filed as a low-priority bug: the suite found it,
  nobody has hit it, and it needs an out-of-band kill or a lost state file
  to show up. Its scheduling follows PP-962 (see Dependencies).
- **Relation to PP-123.** PP-123 (done) is background and is not reopened.
  This item delivers its `dev:stop` criterion and the orphan clause of its
  cross-platform criterion (see the "PP-123" acceptance criterion).
- **Approach.** Group-based reaping through `reap_session` is a mild
  preference, not a constraint.
- **One item, two paths.** The out-of-band and lost-`dev.json` paths could
  land separately, but they share the group-reaping mechanism and close the
  same PP-123 promise, so they stay together. If one path stalls, split the
  lost-`dev.json` path into a follow-up. That follow-up also changes the dev
  suite, so it inherits the `blocks: PP-962` relationship.
- **The group SIGKILL.** Once the escalation record also records group
  signals (Requirement 5), a group SIGKILL from `reap_session` would show
  up as "our code SIGKILLed" and fail a clean stop.
  Two fixes were considered: let `assert_stopped_cleanly` accept a group
  SIGKILL, or skip the group SIGKILL when the group is empty. The second was
  chosen, inside `reap_session` itself (Requirement 4), because the first
  would loosen the check the acceptance criteria are judged by.
- **Tests named, not numbered.** The suite's tests are cited by function
  name because positional numbers shift whenever a test is added or moved.
- **Out of scope.**
  - Lost `dev.json` **and** an unreachable arbiter: nothing records the PIDs
    or groups, so nothing can be reaped.
  - Descendants that leave the watcher's group with `setsid`.
  - Changing or patching circus itself.
  - Production defaults (`grace_kill`, `grace_quit`) and any other part of
    the stop sequence.

## References

- Source: `meta/plans/2026-11-15-PP-956-parallelise-the-serial-test-suites.md`
  (Phase 1, the negative-path record's known gaps)
- Related: PP-956, PP-123
