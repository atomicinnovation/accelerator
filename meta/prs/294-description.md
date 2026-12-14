---
type: "pr-description"
id: "294"
title: "[PP-942] Reap dev-stack watcher process groups so teardown leaves no orphans"
date: "2026-12-13T08:40:52+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "work-item:PP-942"
parent: "work-item:PP-942"
relates_to: ["work-item:PP-953", "work-item:PP-962", "work-item:PP-1011"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/294"
pr_number: 294
tags: ["build-system", "dev-task", "teardown", "processes", "reap-session"]
revision: "e91043068e30de07eeceeda6bec2b4753b03a568"
repository: "accelerator"
last_updated: "2026-12-14T13:14:28+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-942] Reap dev-stack watcher process groups so teardown leaves no orphans

## Summary

`dev:stop` finds a watcher's children by listing the children of a
recorded PID. Once a watcher is dead its children are reparented to init,
so they survive the stop. This PR switches the stop path to reaping
each watcher's process group with the existing `reap_session` helper.

**It holds all four phases of the plan.** Phase 1 makes `reap_session`
safe to use where a stop must be clean. Phase 2 lets the dev integration
suite see the group signals the stop sends. Phase 3 reaps each watcher's
process group in `teardown`, which fixes the stop after a watcher is
killed out of band. Phase 4 reads the watcher PIDs from the arbiter when
`dev.json` is lost, which fixes the stop on that path too. The plan has
been validated, and the first review has been answered. Every finding
from both worth fixing is fixed here too, so no follow-up work items
were raised.

## Changes

### Phase 1: `reap_session` waits for the group before its closing SIGKILL

- **`group_alive` ignores zombies** (`tasks/shared/processes.py`). Linux
  keeps an unreaped zombie in its process group, and macOS does not. So
  `killpg(pgid, 0)` alone called a group holding only zombies alive on
  Linux only. A group is now alive only while it has a non-zombie member.
  Members are listed by `getpgid` alone (`_member_pids`), so a member
  whose command line cannot be read still counts. `group_members` builds
  on the same scan.
- **One shared closing step.** The main path and the leaderless path of
  `reap_session` now both end in `_kill_group_if_it_outlives`. It polls
  `group_alive` until a deadline fixed at the first SIGTERM, then sends a
  group SIGKILL only if the group is still alive. Before, the main path
  sent that SIGKILL unconditionally as soon as `escalate` returned.
- **No reserved or self-targeted signals.** `reap_session` returns at once
  for a leader of 0 or 1. A leaderless group is signalled only if it is a
  safe target (`is_safe_group_target`): not reserved, and not the
  caller's own group.
- **`build_group`** now uses the shared `is_safe_group_target` in place of
  its own copy of the rule.
- **Test doubles** (`tests/unit/tasks/shared/doubles.py`). `FakeProc` can
  be a zombie. `FakeProcs` can follow Linux or macOS zombie group
  semantics, and records timed group signals when given a clock.

### Phase 2: the dev suite sees group signals

- **Group entries in the escalation record**
  (`tests/integration/dev/test_dev_integration.py`). A group signal is
  written as `<signal> group <pgid>`, and `escalations()` parses it into
  an `Escalation` with `group=True`. A line of any other shape now raises.
  `assert_stopped_cleanly` is unchanged: it filters on the signal name, so
  it already covers group entries, and a group's ID is its watcher fake's
  PID because circus starts every watcher with `setsid`.
- **`EscalationRecorder` is a full `ProcessGroupOps`**
  (`tests/integration/dev/dev_integration_driver.py`). It passes the group
  queries through, and notes a group signal only while the group is
  alive. It cannot ask whether the leader is alive: a dead watcher's PID
  reads as dead while the group it led lives on.
- Nothing in the stop path signals a group yet, so the suite behaves
  exactly as before.

### Phase 3: reap watcher groups when a watcher was killed out of band

- **A stack marker on every process** (`tasks/shared/dev/circus.py`).
  Circus sets `ACCELERATOR_DEV_STACK` to a SHA-256 digest of the
  workspace's dev directory on both watchers, through `[env:server]` and
  `[env:frontend]`, and everything a watcher starts inherits it. `dev_stack_marker` owns the
  name and the value, so the ini and the stop that checks it agree.
- **The stop can inspect a group** (`tasks/shared/processes.py`,
  `tasks/shared/dev/lifecycle.py`). `PsutilProcessOps` gains
  `group_member_pids`, which reads no command line, and `environment_of`.
  `DevDeps.killer` widens to `ProcessInspectionOps`, a protocol beside
  `PsutilProcessOps` that extends `ProcessGroupOps`, so
  `ProcessGroupOps`, which `build_runner` depends on, is unchanged. The dev suite's recorder passes both through unrecorded.
- **`teardown` reaps each recorded watcher's group**
  (`reap_watcher_groups`) before `reap_descendants`, which stays as it
  was:
  - a reserved PID or the caller's own group is skipped before anything
    else;
  - a watcher whose recorded identity still matches is reaped through
    `reap_session`, zombie or not;
  - a live PID with another identity is skipped as recycled;
  - a dead watcher's live group is surveyed
    (`tasks/shared/dev/ownership.py`). It is reaped, through
    `reap_orphaned_group`, only if at least one member carries this
    workspace's marker and every other live member does too. A member
    that exits during the survey counts as neither.
  - Otherwise the group is logged with its members, left running, and
    returned as `left_running`.
- **Groups left running are reported.** `StopResult` and `UpResult` carry
  `left_running`. `bring_up` copies it from a stale teardown onto every
  result after it, and `do_restart` from its stop. `dev`, `dev:stop` and
  `dev:restart` each print it (`tasks/dev.py`).
- **`dev:restart` keeps the stop's diagnostics.** It clears `dev.log`
  once, before its stop, and starts with `bring_up(fresh_log=False)`.
- **`WatcherIdentity`** names a recorded watcher's PID and start time.
- **The dev suite exercises the bug.** `kill_out_of_band` kills one
  process, not a subtree. `test_status_exit_codes` and
  `test_stale_cleanup_after_out_of_band_kill` now kill only the watchers
  (and the arbiter) and stop inside the test. A new self-test,
  `test_the_clean_stop_check_sees_our_group_kill`, uses a frontend child
  that ignores SIGTERM (`fe_child_ignore_sigterm`) to show that a group
  SIGKILL fails the clean-stop check.
- **PP-942's dev unit-test criterion** now names
  `tests/unit/tasks/shared/dev/test_lifecycle.py`.

### Phase 4: reap watcher groups when `dev.json` is lost

- **The lost-state stop identifies the watchers before `quit`**
  (`tasks/shared/dev/lifecycle.py`). `_stop_without_state` asks the
  reachable arbiter for each watcher's PID and start time, and writes
  them into the synthetic state, before `teardown` sends `quit`. From
  there `reap_watcher_groups` reaps the groups as on the recorded path.
  A watcher the arbiter lists none for is passed over quietly. One it
  cannot identify for another reason is logged with that reason.
- **One lookup for both paths.** `_identify_running_watcher` and
  `_note_watcher` are extracted from `_record_watcher_pid`, which the bring-up still
  uses. Watcher names are typed as `WatcherName`, a `Literal`, and the
  match that records an identity ends in `assert_never`, so pyrefly
  rejects an unknown name.
- **The dev suite exercises the bug.**
  `test_discovery_survives_lost_state_file` drops its childless-watcher
  workaround, so both watchers spawn children again.
- **Test doubles.** `FakeProcs.orphan_children_of` reparents a process's
  children to init, and `FakeWorld(quit_orphans_children=True)` uses it
  to model circus losing its race on `quit`. `FakeLauncher` gives the two
  watchers distinct start times, so the bring-up test pins which watcher
  each one belongs to.
- **Linked work items.** PP-123's `dev:stop` criterion is ticked as
  delivered by PP-942, and its cross-platform criterion notes that PP-942
  delivers its orphan clause. PP-962 no longer lists PP-942 as a draft
  blocker.

### After validation

- **D15 is pinned by behaviour**
  (`tests/unit/tasks/shared/dev/test_lifecycle.py`). The restart test
  mocked `bring_up` and only checked it was asked to keep the log.
  `test_a_launch_starts_a_fresh_diagnostic_log` and
  `test_a_launch_asked_to_keep_the_log_keeps_it` now check the log
  itself.
- **A docstring that restated `reap_watcher_groups`' signature is
  removed.**
- **The dev suite's dead spawn-child switches are removed**
  (`tests/integration/dev/dev_integration_driver.py`). No test turned off
  `server_spawn_child` or `fe_spawn_child` after Phase 4, so the driver
  always passes `--spawn-child` and expects all four roles.
- **The validation report** is added and the plan is marked `done`.
- **The left-running report gives the right reason**
  (`tasks/shared/dev/ownership.py`, `tasks/dev.py`). The survey sorts
  each member of an orphaned group as ours, a stranger, unreadable or
  gone, and `OrphanedGroup` carries `unreadable` beside `strangers`. A
  member whose environment could not be read, or reads empty (macOS npm
  after it rewrites its title), was reported as "from outside this dev
  stack". The log and the printed report now say its environment could
  not be read. The safety rule is unchanged: a group is reaped only when
  every live member proves it carries the marker (D20, D21).
- **`dev:restart` clears `dev.log` only under the workspace lock.** It
  takes the lock without waiting, just for the clear, and keeps the log
  if a launch holds it. It releases the lock before the stop, so
  `bring_up` can take it, and the stop's diagnostics still reach the
  restarted stack's log (D22).
- **Every group a command left running reaches its result.** The three
  teardowns inside a failed launch now share `_abort_failed_launch`,
  which carries their groups onto the failed `UpResult`. `UpResult.preceded_by` adds a stop's groups ahead
  of the result's own, where `bring_up` and `do_restart` used to
  replace them (D23, superseding D16).
- **`group_alive` scans twice before calling a group empty**
  (`tasks/shared/processes.py`). A member that forks after the scan's
  PID snapshot and exits before its group is read hid its child, so
  the closing SIGKILL was skipped. When `killpg` still reaches the group
  but the scan finds no live member, it checks `killpg` and scans once
  more (D24).
- **The `test_sigterm_ignoring_frontend_is_sigkilled` flake is fixed in
  the harness** (`tests/integration/dev/test_dev_integration.py`).
  circus counts its graceful timeout in event-loop polls, so its own
  escalation has no wall-clock bound, and production already handles an
  overrun by signalling the arbiter and reaping the watcher groups. The
  test now waits up to half the driver run's timeout rather than a
  guessed 8 s (D25).
- **The `render_circus_ini` docstring** no longer repeats why the
  watchers carry the stack marker.
- **The Decision Log** anchors D4 to the deadline line before the group
  SIGTERM and D18 also to `assert_never`, and gains D20 to D25.

### Review response

The first review (`meta/reviews/prs/294-review-1.md`, verdict COMMENT)
is answered in full. Every inline thread is resolved. Of the review
body's general and additional findings, all but two are fixed (see Notes
for Reviewers).

- **A failed launch reaps the groups of watchers it had not recorded**
  (`tasks/shared/dev/lifecycle.py`). Before tearing down,
  `_abort_failed_launch` records every watcher the arbiter still names
  that is not yet in the state (`_record_watchers_not_yet_recorded`).
  `start_frontend` records the frontend as soon as it reports active,
  before the settle window. So a frontend that goes active and then
  stops, the PP-942 scenario itself, still has its group reaped.
  Before, a readiness timeout or a frontend that never went active tore
  down with no identity for that watcher.
- **The stack marker is a digest** (`tasks/shared/dev/circus.py`).
  circus's `Watcher.load_from_config` runs `parse_env_dict` on each
  watcher's environment, which substitutes `$UPPERCASE` names and trims
  spaces. A workspace path containing either reached the watchers
  changed, so no orphaned group in that workspace could prove its
  ownership. The marker is now the SHA-256 digest of the dev directory.
- **The reap of a group whose leader is gone has its own entry point**
  (`tasks/shared/processes.py`). `reap_orphaned_group` reaps only a live,
  leaderless group. It refuses a reserved group, the caller's own group,
  and a group whose leader's PID a process holds again. The dead-watcher
  path calls it directly after its survey, so it can no longer fall
  through to a group or tree reap of a process it never surveyed.
  `reap_session` hands its own gone-leader case to it.
- **A group left running says how to deal with it**
  (`tasks/shared/dev/ownership.py`, `tasks/dev.py`).
  `OrphanedGroup.left_running_report()` owns the whole sentence and
  names how to inspect the group (`pgrep -lg <pgid>`) and stop it
  (`kill -TERM -<pgid>`). The CLI names `dev.log` by its full path.
- **Watcher identification says why it failed.**
  `_identify_running_watcher` returns a `WatcherIdentity` or an
  `UnidentifiedWatcher` reason: the arbiter was unreachable, it listed
  none, or the watcher exited first.
- **Group ownership has its own module**, `tasks/shared/dev/ownership.py`
  (`MemberOwnership`, `OrphanedGroup`, `survey_orphaned_group`). Its
  protocol moved beside `PsutilProcessOps` as `ProcessInspectionOps`.
  `MemberOwnership.FOREIGN` became `STRANGER`, matching `strangers`.
- **An empty environment is unread at the platform boundary.**
  `PsutilProcessOps.environment_of` returns `None` for one, and notes
  why: on macOS psutil reads it from the argv block, which a title
  rewrite empties. `_ownership_of` checks `is None`.
- **Smaller tidy-ups.** `ProcessGroupOps.group_alive` states its
  "has a non-zombie member" meaning; `_is_reserved_pid` gives that rule
  one spelling; `_group_outlived_its_watcher` names the guard;
  `_abort_failed_launch` raises rather than returning the error for its
  callers to raise; `snapshot_targets` reads recorded identities through
  `_recorded_watcher`.
- **Tests.** `_launchable_stack` takes world and launcher overrides.
  New unmocked tests cover the stale teardown's `left_running` and the
  restart's log. A group holding both a stranger and an unreadable member
  names both. `OrphanedGroup` fixtures are built by keyword. A new
  integration test pins that circus starts each watcher leading its own
  process group (`setsid`), which reaping a watcher's group by its PID
  rests on.

### Unrelated planning housekeeping in this branch

The five oldest commits are planning housekeeping for other work items.
They only touch `meta/` and `.accelerator/state/`, and change no code:

- `587e307c` (PP-953)
- `a070d2bf` (PP-962, PP-1011, PP-958, PP-961). It also records on the
  PP-942 work item that PP-942 blocks PP-962.
- `e3afdd89` (PP-962)
- `d983f301` (PP-1011)
- `535441b6` (PP-962, PP-1011)

They were already on this workspace's history beneath the PP-942 work and
were kept rather than rewritten.

## Context

- Work item: `meta/work/PP-942-dev-stack-teardown-orphans-watcher-children.md`
- Plan: `meta/plans/2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children.md`.
  Its Decision Log (D1–D25) records the choices these phases and the
  fixes after validation enforce.
- Research: `meta/research/codebase/2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children.md`
- Validation: `meta/validations/2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children-validation.md`
  (result: pass)
- Review: `meta/reviews/prs/294-review-1.md` (verdict: COMMENT, seven
  lenses)

### Deviations from the work item

1. **Requirement 4 is implemented as "wait for the group, then SIGKILL
   only a live group".** `escalate` waits only for the leader and its
   listed descendants. A bare conditional SIGKILL straight after it would
   kill reparented members moments after their SIGTERM.
2. **One existing `reap_session` test's last assertion is restated.**
   `test_reap_session_signals_the_group_then_kills_what_outlives_the_grace`
   asserted `group_signals[-1] == (100, SIGKILL)`. Both of its processes
   now die from per-PID kills, so no group SIGKILL follows. The test now
   asserts the outcome its name describes. The orphaned-member test is
   extended to pin when the closing SIGKILL goes out. Every other existing
   test is unchanged.
3. **`build_runner` and `build_group` change slightly.**
   - A group member outside the descendant snapshot that survives SIGTERM
     is now SIGKILLed when the grace ends, not at once.
   - Every `group_alive` caller now treats a zombie-only group as gone. On
     Linux, an interrupted build's own unreaped leader no longer counts as
     a running build. A persisted build group holding only zombies no
     longer reads as orphaned.
   - Their tests assert outcomes only and pass unchanged.
4. **The dev unit tests live in
   `tests/unit/tasks/shared/dev/test_lifecycle.py`.** `test_dev.py` only
   covers the invoke adapters. PP-942's criterion is corrected to match.
5. **Each red step ran against the stop path as it stood before that
   test's fix.** Phase 1 changed `reap_session` before any red run, but
   the stop path did not call `reap_session` until Phase 3, so the red
   runs failed exactly as they would have on the original code.
6. **A dead watcher's group is reaped only with proof of ownership.**
   Requirement 1 says to reap the group. A group with any live member
   that lacks the stack marker is instead logged, left running and
   reported, because its ID may since have been reused.
7. **PP-962 is corrected in two places, not one.** The plan named only
   its Dependencies line, but its context also counted PP-942 among the
   children of 0361 still in draft.

## Testing

- [x] `mise run test:unit:tasks` passes (6177 tests).
- [x] `mise run check` passes, and so does `mise run build-system:check`.
- [x] Each new behaviour was red before its change:
  - the three new `reap_session` behaviour tests and the extended
    orphaned-member test;
  - the reserved-PID and caller's-group tests.
- [x] The shared-grace guard passed on both sides of the change, as the
  plan intends.
- [x] Linux zombie semantics were checked in a `python:3.14-slim`
  container. The zombie-only group test failed there before the
  `group_alive` change (it passes on macOS either way). Afterwards it and
  every `TestPsutilProcessGroups` and `TestReapSession` test passed.
- [x] The `build_runner` and `build_group` tests pass unchanged.
- [x] CI unit and integration legs pass on ubuntu and macOS (Phase 1).
- [x] Phase 2: the three new harness self-tests were red before their
  change (a `ValueError` from the two-token parse, and no
  `EscalationRecorder.signal_group`) and pass after it. The existing
  `assert_stopped_cleanly` self-tests and the whole dev lane
  (`mise run test:integration:dev`, 24 tests) pass.
- [x] CI unit and integration legs pass on ubuntu and macOS (Phase 2).
- [x] Phase 3, red before green:
  - `test_status_exit_codes` and
    `test_stale_cleanup_after_out_of_band_kill` failed on 5 consecutive
    runs with `survived the stop`, naming `frontend-child` (and
    `server-child` for the stale test);
  - the group-kill self-test failed on its missing group SIGTERM;
  - the stack-marker and process-inspection tests failed before their
    changes;
  - the first four watcher-group `TestTeardown` tests failed before
    the reaping (the zombie test under Linux and macOS semantics); the
    empty-group and recycled-PID guards passed on both sides;
  - the ownership tests failed before the survey, except the
    exiting-member and reserved-PID guards, which passed on both sides;
  - the `left_running`, restart-log and adapter tests failed before
    their changes.
- [x] Phase 3, green: the whole dev lane (25 tests) passed 5 runs in a
  row; `mise run test:unit:tasks` (6202 tests), `mise run check` and
  `mise run build-system:check` pass.
- [x] Phase 3, by hand on macOS: in a real `mise run dev` stack, a
  SIGKILL to the frontend's npm process alone left vite and esbuild
  running in its group. `dev:stop` logged the reap of that group and
  its two members, and `pgrep -g` printed nothing afterwards.
- [x] CI unit and integration legs pass on ubuntu and macOS (Phase 3),
  along with every other job in the run.
- [x] Phase 4, red before green:
  - `test_discovery_survives_lost_state_file`, with child-spawning
    watchers, failed on 5 consecutive runs with `survived the stop`,
    naming `server-child` and `frontend-child`;
  - the two lost-state `TestTeardown` tests failed before the change;
  - the extended bring-up happy path passed on both sides of the
    refactor.
- [x] Phase 4, green: the whole dev lane (25 tests) passed 5 runs in a
  row; `mise run test:unit:tasks` (6204 tests) and
  `mise run build-system:check` pass; `mise run` exits 0 end to end.
- [x] Phase 4, by hand on macOS: with `dev.json` deleted from a real
  `mise run dev` stack, `dev:stop` left both watcher groups empty
  (`pgrep -g` printed nothing for either).
- [x] CI unit and integration legs pass on ubuntu and macOS (Phase 4),
  along with every other job in the run.
- [x] After validation: each of three mutants of `if fresh_log:`
  (inverted, always true, always false) fails at least one of the new
  D15 tests. `mise run check` passes, and so do
  `mise run test:unit:tasks` (6206 tests) and
  `mise run test:integration:dev` (25 tests).
- [x] CI unit and integration legs pass on ubuntu and macOS (after
  validation).
- [x] Second round after validation, red before green:
  - the unreadable-member tests (refused and empty environment), the
    only-unreadable-members test and the adapter's unreadable report
    failed before the survey change; the stranger test, given a
    readable environment, failed on the missing `unreadable` field;
  - `test_a_restart_racing_a_launch_keeps_the_launchs_log` failed with
    the launch's line wiped; `test_a_restart_clears_the_log_and_still_launches`
    passed on both sides, guarding against a lock held into `bring_up`;
  - the failed-launch tests (not ready, start refused, never active) and
    the two "add up" tests failed with groups missing from the result;
  - `test_a_member_forked_after_the_first_scan_began_keeps_it_alive`
    failed with `group_alive` reporting a live group empty;
  - with the arbiter paused for 10 s after it logged `Arbiter exiting`,
    `test_sigterm_ignoring_frontend_is_sigkilled` failed every time with
    the old 8 s budget and passed with the new one. The pause was only a
    local reproduction and is not committed.
- [x] Second round, green: `mise run fix && mise run check` pass;
  `mise run test:unit:tasks` (6219 tests) passes;
  `mise run test:integration:dev` (25 tests) passed 5 runs in a row;
  the bare `mise run` exits 0.
- [x] CI unit and integration legs pass on ubuntu and macOS (second
  round after validation).
- [x] Review response, red before green:
  - the three failed-launch reap tests (server not ready, frontend never
    active, frontend active then stopped) failed with the marked orphan
    still alive;
  - the report, marker, empty-environment, `reap_orphaned_group` and
    watcher-identification tests failed before their changes.
- [x] Review response, tests of behaviour that already existed were each
  checked by mutation. Each of these fails a new test: carrying no stop
  result out of `reuse_or_teardown`, giving only the last reason for a
  group left running, and letting a restart's launch start a fresh log.
- [x] Review response, green: `mise run test:unit:tasks` (6236 tests)
  and `mise run build-system:check` pass; `mise run test:integration:dev`
  (26 tests) passes; the bare `mise run` exits 0.
- [ ] CI for the review response was still running when this was
  written.

## Notes for Reviewers

- `dev:stop` reaps each watcher's process group. With `dev.json` lost it
  reads the watcher PIDs from the arbiter before `quit`. With `dev.json`
  lost and the arbiter unreachable, nothing records them, so their groups
  cannot be found.
- A stack started before Phase 3 carries no stack marker, and one started
  before the review response carries the raw path rather than its
  digest. If one of its watchers is killed out of band, the stop logs
  the orphaned group and leaves it running, and `dev`, `dev:stop` and
  `dev:restart` name it with how to stop it. A watcher still alive is
  reaped as before, since that needs no marker. Restarting such a stack
  once brings it under the new behaviour.
- `group_alive` now scans the process table whenever `killpg` finds the
  group, once per 0.1 s poll while a reap waits, and a second time when
  the first scan finds no live member. That costs a few milliseconds.
- Look closely at `reap_orphaned_group`, the only path that signals a
  group whose leader is gone. Its caller must already know the group is
  its own. A group ID alone cannot prove that, because the group may
  have emptied and the ID been reused. The dev stop proves it with the
  member survey. `build_runner` proves it by owning the child: it reaches
  this path through `reap_session` once it has waited for that child, or
  on macOS for a zombie child whose group cannot be read.
- A member whose environment cannot be read still keeps its group from
  being reaped. On macOS that includes the stack's own npm once it
  rewrites its process title, so such a group is left running and
  reported, now with the right reason. Reaping it would mean taking an
  unreadable member as proof of ownership, which this PR does not do.
- Two review findings are left as they are. Groups left running are not
  recorded for a later `dev:stop` or `dev:status`: once a group empties
  its ID can be reused, so a stored ID would need the survey again, and
  the printed report already says how to inspect and stop the group.
  Who clears `dev.log` stays split between `do_restart` and
  `bring_up(fresh_log=...)`, because a restart must keep its stop's
  diagnostics through the launch, and a test pins that by the log.
- One validation finding is left as it is: a PID can be reused between
  `_identify_running_watcher` reading a watcher's PID and its start
  time. It
  predates this PR, the window is microseconds, and bring-up has the
  same one.
