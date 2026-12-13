---
type: "plan-validation"
id: "2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children-validation"
title: "Validation Report: Dev-Stack Teardown Orphans Watcher Children Implementation Plan"
date: "2026-12-13T17:59:02+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children"
tags: ["build-system", "dev-task", "circus", "teardown", "processes", "reap-session"]
last_updated: "2026-12-13T17:59:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Dev-Stack Teardown Orphans Watcher Children Implementation Plan

Validated at revision `a6b79235`. The branch is
`PP-942-dev-stack-teardown-orphans-watcher-children` (draft PR #294,
head `8b957604`).

### Implementation Status

✓ Phase 1: `reap_session` Waits for the Group Before Its Closing SIGKILL. Fully implemented (9/9 criteria).
✓ Phase 2: The Dev Suite Sees Group Signals. Fully implemented (6/6 criteria).
✓ Phase 3: Reap Watcher Groups When a Watcher Was Killed Out of Band. Fully implemented (15/15 criteria).
✓ Phase 4: Reap Watcher Groups When `dev.json` Is Lost. Fully implemented (10/10 criteria).

Every point of the plan's Desired End State is met by the code. An
independent reviewer checked each phase against the plan, file by file.
None found a missing step.

### Automated Verification Results

Re-run at validation time, against `a6b79235`:

✓ Format, lint and types: `mise run check` (exit 0)
✓ Tasks unit tests: `mise run test:unit:tasks` (6204 passed)
✓ Dev integration tests: `mise run test:integration:dev` (25 passed)

Recorded during implementation:

✓ CI run 49140622888 on `2ebae4f5`, the last head with code changes:
  every unit, integration and E2E leg passed on ubuntu-latest and
  macos-latest.
✓ The red steps were seen before each change. The lost-state and
  out-of-band integration tests failed 5 of 5 runs, each with
  `survived the stop`. The Linux-only zombie red step was seen in a
  `python:3.14-slim` container.
✓ The green dev lane passed 5 runs in a row after Phases 3 and 4.
✓ `mise run` (bare default) exited 0 on the 4th attempt. See Potential
  Issues for the three failed attempts.
⏳ CI run 49142890358 on `8b957604` (a meta-only push) was still in
  progress at validation time.

### Code Review Findings

#### Matches Plan:

- `group_alive` means "has a non-zombie member" on both platforms.
  `_member_pids` reads members by `getpgid` alone
  (`tasks/shared/processes.py:115-151`).
- `reap_session` fixes its deadline before the first group SIGTERM.
  `_kill_group_if_it_outlives` sends the closing SIGKILL only if the
  group is still alive at that deadline
  (`tasks/shared/processes.py:234-257`).
- `is_safe_group_target` refuses PID 0, PID 1, and a leaderless group
  that is the caller's own. `build_group._still_running` uses the same
  guard (`tasks/shared/processes.py:197`,
  `tasks/shared/build_measurement/build_group.py:61`).
- The escalation record parses `<signal> group <pgid>`. The recorder
  notes a group signal only while the group is alive.
  `assert_stopped_cleanly` is unchanged
  (`tests/integration/dev/test_dev_integration.py:147-166,214-233`,
  `tests/integration/dev/dev_integration_driver.py:230-233`).
- Every process the stack starts carries `ACCELERATOR_DEV_STACK`
  (`tasks/shared/dev/circus.py:30-36,106-111`).
- `teardown` reaps each recorded watcher's group before
  `reap_descendants`. A dead watcher's group is reaped only when every
  live member carries this stack's marker. Otherwise it is logged,
  returned as `left_running` and printed by `dev`, `dev:stop` and
  `dev:restart` (`tasks/shared/dev/lifecycle.py:752-755,804-871`,
  `tasks/dev.py:91-99`).
- Every signal the stop path sends to a group goes through
  `reap_session`. No new `os.killpg` or `signal_group` call appears in
  the dev stop path.
- `dev:restart` clears `dev.log` once, before its stop
  (`tasks/shared/dev/lifecycle.py:1070-1073`).
- With `dev.json` lost, `_identify_running_watchers` reads each
  watcher's PID and start time from the arbiter before `teardown`
  quits it (`tasks/shared/dev/lifecycle.py:990-1009`).
- The Decision Log's "Enforced at" anchors for D1–D19 each point to a
  real line. D12's anchor is gone, as expected, because D13 supersedes
  it.
- No code comment refers to a plan, a work item or a decision.

#### Deviations from Plan:

All of these are recorded in the plan or in the PR description.

- The `FakeProc` zombie and `zombies_keep_their_group` double changes
  landed with the closing-step commit, not the `group_alive` commit.
  Neutral.
- The step-6 "reap any live group whose watcher is dead" change (D12)
  was committed on its own, then replaced by the ownership check
  (D13). This kept every commit green. Neutral.
- `_bring_up_locked` was split. The launch now sits in
  `_launch_after_teardown`, so the stale teardown's `left_running` is
  copied onto the result in one place. Improvement.
- `TestRestartAdapter` was added; the plan named no such class.
  Neutral.
- PP-962's context paragraph was corrected as well as its Dependencies
  line. Improvement.
- `render_circus_ini` gained an extra docstring sentence explaining the
  marker. Borderline under the comment policy (see Recommendations).
- Commit `ff719546` does not type-check on its own. Its follow-up,
  `e26a8308`, completes it. Three Phase 2 commits lack the
  `Claude-Session:` trailer. Neither was fixed, because both commits
  were already pushed.

#### Potential Issues:

None of these is a safety problem. On every path the reviewers traced,
a group is signalled only once it is proven to be this stack's.

1. **D15's truncation flag has no test of its behaviour.**
   `test_the_stops_diagnostics_survive_the_restart` mocks `bring_up`
   and asserts only `fresh_log=False`
   (`tests/unit/tasks/shared/dev/test_lifecycle.py:1164`). Deleting or
   inverting `if fresh_log:` (`tasks/shared/dev/lifecycle.py:286`)
   would fail no unit test. *Addressed after validation (see
   Recommendations).*
2. **`do_restart` now clears `dev.log` without holding the workspace
   lock.** Before, the log was cleared only inside `_bring_up_locked`,
   with the lock held. A restart racing a `dev` that is mid-launch can
   wipe that launch's log lines (`tasks/shared/dev/lifecycle.py:1070`).
3. **The report gives the wrong reason when a member's environment
   can't be read.** It still says the group "holds processes from
   outside this dev stack" (`tasks/dev.py:97`,
   `tasks/shared/dev/lifecycle.py:833`). The member may be the stack's
   own and simply unreadable. This happens on macOS, where npm
   rewrites its process title and `environ()` returns no marker, as
   seen in Phase 3's real-stack check. The outcome is safe (the group
   is left running and reported), but the stated reason is wrong.
   Such members may also leave orphans that a real stack could have
   reaped.
4. **A fork during the scan can be missed.** Suppose a member forks
   after `_member_pids` takes its `psutil.pids()` snapshot, then exits
   before its own group is read. `group_alive` then reports the group
   empty. The new child never got the SIGTERM, and now gets no SIGKILL
   either. The old unconditional group SIGKILL would have caught it.
   This needs a fork inside the grace period, so it is very unlikely.
5. **A PID can be reused between reading it and reading its start
   time.** In `_running_watcher`
   (`tasks/shared/dev/lifecycle.py:638-645`), a stranger's start time
   could be recorded as the watcher's in that window of microseconds.
   Bring-up's `_record_watcher_pid` has had the same window from the
   start.
6. **Some `left_running` groups never reach the result.** The groups
   left running by the teardowns inside a failed launch
   (`tasks/shared/dev/lifecycle.py:443,466,603`) are logged but never
   reach the `UpResult`. `do_restart` overwrites the started result's
   `left_running` rather than combining it (`:1074`).
7. **A timing flake under full parallel load.**
   `test_sigterm_ignoring_frontend_is_sigkilled` failed in one of the
   four bare `mise run` attempts. Circus took about 6 s to stop the
   server. The arbiter outlived the 8 s wait, so the existing SIGTERM
   fallback signalled the arbiter. That fallback predates this plan.
   The other two failed attempts were in
   `test:integration:design-automation`, which this branch doesn't
   touch.
8. **Dead test options.** Nothing sets `server_spawn_child` or
   `fe_spawn_child` (`tests/integration/dev/dev_integration_driver.py:116,131,159,161`)
   any more. *Removed after validation.*

### Manual Testing Required:

All of this plan's manual criteria were run during implementation,
with evidence recorded in the plan:

1. Out-of-band kill against a real stack:
   - [x] SIGKILL to the frontend npm process left vite and esbuild in
     its group. `dev:stop` logged the reap, and `pgrep -g` printed
     nothing afterwards.
2. Lost `dev.json` against a real stack:
   - [x] With `dev.json` deleted, `dev:stop` reaped both watcher
     groups. `pgrep -g` printed nothing for either group, and no
     process, port or socket was left.
3. Still worth doing before merge:
   - [ ] Check that CI run 49142890358 on `8b957604` passes.
   - [ ] On a Linux host, repeat the out-of-band kill against a real
     stack. Run against a real stack, it has only been seen on macOS.

### Recommendations:

Addressed after validation, each in its own commit:

- ✓ D15 now has tests of its behaviour.
  `TestBringUp::test_a_launch_starts_a_fresh_diagnostic_log` and
  `test_a_launch_asked_to_keep_the_log_keeps_it` check the log itself.
  Each of three mutants of `if fresh_log:` (inverted, always true,
  always false) fails at least one of them.
- ✓ The `reap_watcher_groups` docstring is gone.
- ✓ The dead `server_spawn_child` and `fe_spawn_child` options are
  removed, along with the `opts` parameters they left unused.
- After these changes: `mise run build-system:check` passes,
  `mise run test:unit:tasks` passes (6206) and
  `mise run test:integration:dev` passes (25).

Still open:

- Give the left-running report a reason that tells "a stranger in the
  group" apart from "a member we could not read". Capture the npm
  title-rewrite finding as a follow-up work item, since it limits how
  much a real stack can reap on macOS.
- Decide whether `do_restart` should clear the log while holding the
  workspace lock.
- Under the comment policy, review the extra docstring sentence at
  `tasks/shared/dev/circus.py:54-56`.
- Optionally, anchor D4 to the line that computes the deadline before
  the group SIGTERM (`tasks/shared/processes.py:235`), and D18 to
  `assert_never` (`tasks/shared/dev/lifecycle.py:658`).
- Capture the `test_sigterm_ignoring_frontend_is_sigkilled` flake as
  its own work item.
- Set PP-942's work-item status to done when PR #294 merges.
