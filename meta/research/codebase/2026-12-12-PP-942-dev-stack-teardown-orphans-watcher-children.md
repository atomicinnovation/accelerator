---
type: "codebase-research"
id: "2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children"
title: "How dev:stop reaches watcher process groups, and what PP-942 must change"
date: "2026-12-12T19:46:36+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-942"
parent: "work-item:PP-942"
relates_to: ["codebase-research:2026-11-15-PP-956-parallelise-the-serial-test-suites", "codebase-research:2026-10-30-PP-960-build-performance-measurement-harness", "codebase-research:2026-06-06-PP-123-unified-dev-task-for-visualiser"]
topic: "Dev-stack teardown orphans watcher children (PP-942)"
tags: ["research", "codebase", "build-system", "dev-task", "circus", "teardown", "processes", "reap-session"]
revision: "28f6ad5fb8bf0698d8d2cf0f574985a182a113a6"
repository: "accelerator"
last_updated: "2026-12-12T19:46:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How dev:stop reaches watcher process groups, and what PP-942 must change

**Date**: 2026-12-12T19:46:36+00:00
**Author**: Toby Clemson
**Git Commit**: 28f6ad5fb8bf0698d8d2cf0f574985a182a113a6
**Branch**: working copy (jj change `oonvknwkrwlo`, no bookmark)
**Repository**: accelerator

## Research Question

For work item PP-942 (`meta/work/PP-942-dev-stack-teardown-orphans-watcher-children.md`):
how does `dev:stop` find and signal the watchers' processes today? Why does
it orphan watcher children on the out-of-band-kill path and the lost
`dev.json` path? What do `reap_session`, the dev integration harness, the unit
test doubles and circus itself offer for a group-reaping fix, and where do
they conflict with the work item as written?

## Summary

- **Today's stop is PID-based.** `do_stop` → `teardown` → `kill_arbiter` +
  `reap_descendants` (`tasks/shared/dev/lifecycle.py:673-780`). No dev code
  signals a process group, even though circus `os.setsid()`s every watcher
  unconditionally (`circus/process.py:286`).
- **Out-of-band kill (bug a).** `reap_descendants` walks children only of
  recorded watcher PIDs whose identity still matches (`lifecycle.py:757-762`).
  A SIGKILLed watcher fails that check, so its reparented children are never
  listed. If the arbiter was also killed, `snapshot_targets` records no
  arbiter descendants either.
- **Lost `dev.json` (bug b).** `_stop_without_state` builds a synthetic
  `DevState` with every PID `None` (`lifecycle.py:857-872`). It only ever
  sends circus `status` and `quit`. It never calls `Supervisor.pids`, so
  `reap_descendants` has an empty baseline. Circus's own `stop_children`
  loses the race described below.
- **The circus race, restated precisely.** `send_signal_process` snapshots
  the watcher's children *before* signalling the watcher
  (`circus/watcher.py:700` then `:703`). But each child is then signalled by
  `send_signal_child`, which **re-lists** the watcher's direct children at
  signal time (`circus/process.py:541-542`). A watcher that has already
  exited has none, so `KeyError` → `NoSuchProcess` is swallowed as
  "already dead !" (`watcher.py:717-719`). The work item's wording ("lists
  the watcher's children only *after* it has signalled the watcher") is
  right in effect, and this is the exact mechanism.
- **Reusable machinery exists.**
  - `reap_session` / `_reap_leaderless_group` (`tasks/shared/processes.py:181-222`)
    already handle "group outlives its leader".
  - `PsutilProcessOps` already implements all of `ProcessGroupOps`.
  - The unit double `FakeProcs` (`tests/unit/tasks/shared/doubles.py:45-124`)
    already models pgids and records `group_signals`.
  - The obstacles are typing (`DevDeps.killer: ProcessOps`, `lifecycle.py:58`)
    and the integration `EscalationRecorder`, which wraps only `ProcessOps`.
- **Five conflicts with the work item as written.** Each is detailed under
  Open Questions:
  1. Requirement 4 (a conditional closing SIGKILL) breaks an existing
     `reap_session` test's last assertion.
  2. The new "group is SIGKILLed only after the grace" unit test needs a
     member outside the descendant snapshot.
  3. The new group-signal self-test needs a fake child that ignores SIGTERM,
     which the harness cannot produce today.
  4. The recorder's record-only-if-alive rule would drop group signals keyed
     by a dead watcher.
  5. The dev-stop unit tests live in `tests/unit/tasks/shared/dev/test_lifecycle.py`,
     not `tests/unit/tasks/test_dev.py`.

## Detailed Findings

### The stop path today (`tasks/shared/dev/lifecycle.py`)

- **Entry**, `do_stop` (`:849-854`). It reads `dev.json` and calls
  `_stop_without_state` if that returns `None`, otherwise
  `teardown(state, deps, lock_held=False)`.
- **`snapshot_targets`** (`:648-670`) runs before any signal:
  - If the recorded arbiter is alive but its identity mismatches, the stop
    is refused.
  - If the arbiter is alive and matches, `descendants =
    killer.children(arbiter_pid)` (recursive, as `(pid, create_time)` pairs).
  - `watcher_identities` holds `(server_pid, server_start_time)` and
    `(frontend_pid, frontend_start_time)`, only where both are recorded.
- **`kill_arbiter`** (`:707-750`):
  - It probes `status`, then sends `quit` if the arbiter is reachable.
  - With an `arbiter_pid` it waits up to `grace_quit` for death, then sends
    `terminate` and waits `grace_kill`, then `kill` and waits `grace_kill`.
  - With `arbiter_pid is None` it waits until the endpoint is unreachable.
  - The dev.log lines `"still alive after SIGKILL"` and `"endpoint still
    reachable after quit"` come from here.
- **`reap_descendants`** (`:753-780`) is the only place watcher subtrees are
  reached:
  ```python
  baseline = dict(targets.descendants)
  for wpid, wstart in targets.watcher_identities:
      if not deps.killer.identity_matches(wpid, wstart):
          continue
      baseline.setdefault(wpid, wstart)
      for cpid, cct in deps.killer.children(wpid):
          baseline.setdefault(cpid, cct)
  # terminate identity-matched; fixed _sleep(grace_kill); kill identity-matched
  ```
  The sleep is a fixed dwell, not a poll. Identity matching accepts zombies
  (`processes.py:19-34`).
- **On `survivor`**, `reap_descendants` is skipped. On `clean`,
  `remove_artifacts` (`:783-796`) unlinks `dev.json`, the ini file, the
  pidfile and (under the lock) the sockets.
- **`_stop_without_state`** (`:857-872`) finds the arbiter only through the
  deterministic ipc endpoint (`endpoints.py:14-30`). If the probe fails it
  cleans up and returns `"Dev stack not running."`. Otherwise it runs
  `teardown(synthetic, ...)`, where `arbiter_pid=None` and there are no
  watcher identities.
- **`DevDeps`** (`:45-86`):
  - `killer: ProcessOps`, `clock: Clock`.
  - `grace_quit=5.0` ("covers circus's own 2 s graceful_timeout + reaping").
  - `grace_kill=2.0` ("our SIGTERM grace before SIGKILL").
  - Production construction is `tasks/dev.py:51-74`, with
    `killer=PsutilProcessOps()`.
- **`dev.json`** (`tasks/shared/dev/state.py:11-36`) holds one PID and one
  `create_time` per watcher, plus the arbiter's. It stores no pgid, and
  doesn't need to, because pgid == watcher PID.

### The `Supervisor` and the `pids` lookup (`tasks/shared/dev/circus.py`)

- **The protocol** (`:110-116`) has `status`, `pids(name)`, `start` and
  `quit`.
- **`CircusSupervisor.pids`** (`:152-156`) sends `list name=<name>` and
  returns `resp.get("pids", [])`.
  - On the circus side, `list` with a name returns
    `{"pids": [p.pid for p in watcher.get_active_processes()]}`
    (`circus/commands/list.py:54-60`).
  - These are the watcher processes circus spawned, **not** their children.
  - An unknown watcher comes back as `{"status": "error", ...}` rather than
    raising. `_call` passes it through and `pids` yields `[]`.
- **`_record_watcher_pid`** (`lifecycle.py:579-607`) is the only caller of
  `pids`, and only during bring-up. Its pattern is `pids(name)[0]` plus
  `killer.create_time(pid)`, written into the state. Mirroring it is the
  natural way to fill a synthetic state on the lost-`dev.json` path.
- **The watchers** are `server` (autostart) and `frontend` (autostart off,
  started via `sup.start`). Both have `numprocesses=1`, `respawn=false`,
  `stop_children=true` and `graceful_timeout=2` (`circus.py:67`, `:81`). The
  ini docstring already says circus "signals by PID, not by process group"
  (`circus.py:35-36`).

### Circus 0.19.0 internals (`.venv/lib/python3.14/site-packages/circus/`)

- **Version.** `pyproject.toml:14` sets a floor of `circus>=0.19.0`, and
  `uv.lock:160-161` resolves 0.19.0 (psutil 7.2.2).
- **`setsid`.** `preexec()` calls `os.setsid()` with no flag to disable it
  (`process.py:273-286`). Only Windows skips the preexec. Circus never calls
  `killpg`.
- **Stopping one process**, `kill_process` (`watcher.py:721-763`):
  1. With `stop_children`, it calls `send_signal_process(process,
     SIGTERM)` (non-recursive).
  2. It polls `is_alive()` until `graceful_timeout`.
  3. Only if the process outlives the timeout does it call
     `send_signal_process(SIGKILL, recursive=True)`. Even then
     `send_signal_child` matches only *direct* children, so grandchildren
     are skipped.
- **Quit.** `Arbiter.stop` → `_stop_watchers` (`arbiter.py:579-591`,
  `:770-780`) starts every watcher's `_stop` in priority order and runs them
  **concurrently** via `gen.multi`. It does nothing for descendants that
  outlive their watcher. `reap_processes` only `waitpid`s circusd's own
  children, and is skipped once `_stopping` is set.

### `reap_session` and friends (`tasks/shared/processes.py`)

- **Protocols.**
  - `ProcessOps` (`:37-45`): `is_alive`, `create_time`, `identity_matches`,
    `children`, `terminate`, `kill`.
  - `ProcessGroupOps(ProcessOps)` (`:48-55`) adds `signal_group`,
    `group_of`, `own_group`, `group_alive` and `group_members`.
  - `PsutilProcessOps` (`:58-136`) implements both:
    - `signal_group` is `os.killpg` with `ProcessLookupError` and
      `PermissionError` suppressed;
    - `group_alive` is `os.killpg(pgid, 0)`;
    - `group_of` is `os.getpgid`, or `None` on `ProcessLookupError`.
- **`reap_session(leader, procs, clock, grace)`** (`:181-209`) chooses a
  path:
  1. **Leaderless.** If `group_of(leader) is None` and
     `group_alive(leader)`, it calls `_reap_leaderless_group` (`:212-222`).
     That sends a group SIGTERM, polls `group_alive` every 0.1 s until
     `grace`, and sends a group SIGKILL **only if the group is still alive**.
  2. **Tree fallback.** If `group != leader or group == own_group()`, it
     calls `reap_tree`. This includes a dead leader with an empty group, in
     which case it `terminate`s the leader PID.
  3. **Main path.** It snapshots `children(leader)`, sends a group SIGTERM,
     runs `escalate([leader, *snapshot], relist=descendants)` (which polls,
     then kills survivors per PID), and then **unconditionally** sends
     `signal_group(leader, SIGKILL)` (`:209`).
- **The safety argument** (docstring `:191-193`): "a group outliving its
  leader is still signalled by the leader's pid, which cannot be reused while
  the group exists".
- **Callers.** In production, only `build_measurement/build_runner.py:107`
  calls it. There, `_reap` calls it after `poll()`, so a reaped leader
  reaches the leaderless path. `build_runner` tests assert outcomes only:
  whether the group ends dead or alive, and whether the file is remembered or
  forgotten. None asserts a signal sequence.
- **The PP-960 scoping.** PP-960's as-built notes record that the five group
  operations were moved into `ProcessGroupOps` and that "the dev lifecycle
  stays on `ProcessOps`"
  (`meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md:4083-4102`).
  Widening `DevDeps.killer` reverses that deliberate scoping. The work item's
  Technical Notes anticipate this.
- **A sibling precedent.** `host_server.py:138-149` deliberately uses
  `reap_tree`, not group signals.

### The dev integration harness (`tests/integration/dev/`)

**The fakes** (`fake_process.py`):
- **Events log.** Every event is a line `"<event> <role> <pid> <create_time>"`
  in `fakes.log`. `started` is written only after the SIGTERM disposition is
  installed.
- **On SIGTERM** a fake logs `sigterm` and calls `os._exit(0)`. It doesn't
  wait for its child, which is what makes the lost-state race reliable.
- **Child spawning.** `--spawn-child` spawns a `<role>-child` with a plain
  `Popen`, with no `start_new_session`, so the child stays in the watcher's
  group.
- **The child is always obedient.** It is **never** given `--ignore-sigterm`
  (`:36-51`).

**The driver** (`dev_integration_driver.py`):
- **Options.**
  - `server_spawn_child` and `fe_spawn_child` default to on.
  - `server_ignore_sigterm` and `fe_ignore_sigterm` exist.
  - There is no child-ignores-SIGTERM option.
- **`_build_deps`** (`:237-295`) sets `killer=EscalationRecorder(PsutilProcessOps(), ws/escalations.log)`,
  `grace_quit=6.0`, `grace_kill=0.5` and `probe_timeout=2.0`.
- **`EscalationRecorder`** (`:182-217`):
  - It wraps only the six `ProcessOps` methods.
  - `terminate`/`kill` write `"terminate <pid>"`/`"kill <pid>"` **only if
    `is_alive(pid)`**, which rejects zombies.
  - It has no `signal_group`, so passing it where `ProcessGroupOps` is
    expected would fail type-checking (pyrefly) and at runtime.

**Test helpers** (`test_dev_integration.py`):
- **`kill_out_of_band`** (`:161-180`) lists `[root, *root.children(recursive=True)]`,
  records every `(pid, create_time)` in `killed-by-test.log`, and then
  SIGKILLs each one. It has no process-only mode.
- **`assert_stopped_cleanly`** (`:210-229`) checks, in this order:
  1. the record exists;
  2. no `kill` entry (`"our code SIGKILLed"`);
  3. every `terminate` PID is a fake PID (`"our code SIGTERMed a non-fake"`);
  4. no fake `is_running` (`"survived the stop"`);
  5. every fake the test didn't kill logged `sigterm` (`"stopped without
     SIGTERM"`);
  6. no `TIMEOUT_BRANCH_EVIDENCE` text in `dev.log` (`:43-49`, guarded by
     `test_every_timeout_branch_evidence_line_is_still_logged`).
- **Matching is by PID only.** So a group entry keyed by a watcher PID
  passes check 3, as the work item intends.

**The three tests with PP-956 workarounds:**

| Test | Lines | Workaround |
|---|---|---|
| `test_discovery_survives_lost_state_file` | `:475-483` | `server_spawn_child`/`fe_spawn_child` set to `False` (`:478`), with an explanatory comment at `:476-477` |
| `test_stale_cleanup_after_out_of_band_kill` | `:486-500` | `kill_out_of_band` on arbiter, server and frontend. The arbiter's subtree kill already takes the watchers and children |
| `test_status_exit_codes` | `:549-563` | `kill_out_of_band(frontend_pid)` kills `frontend-child` too. The stop happens in the `workspace` fixture's teardown (`:278-287`), not in the test body |

**The self-tests to keep unchanged:**
- **`..._sees_our_forced_kill`** (`:609-623`) SIGKILLs the arbiter with
  `os.kill` and starts the server with `server_ignore_sigterm`. Stop then
  records `terminate` and `kill` of `server_pid` via `reap_descendants`.
- **`..._sees_a_sigterm_of_a_non_fake`** (`:626-635`) uses a hand-written
  log containing `terminate 4242`.
- **`..._sees_a_survivor`** (`:638-659`) uses a directly-spawned `child`
  fake.

**Running and isolation.** Run the suite with `mise run test:integration:dev
[--filter <-k expr>]`. It runs pytest `-n auto`, with workspace-hashed ipc
socket paths for isolation.

### Unit test surface

- **`tests/unit/tasks/test_dev.py`** covers only the invoke adapters (it
  patches `do_stop`).
- **The real stop tests** are in `tests/unit/tasks/shared/dev/test_lifecycle.py`,
  in `TestTeardown`, `:639-759`. Its local doubles are:
  - `FakeWorld` and `FakeSupervisor` (`:23-103`). `pids` reads
    `world.pid_map`, and every call raises when the world is unreachable.
  - `FakeLauncher`.
  - `_orch_deps` (`:170-204`), which builds a real `DevDeps` with
    `killer=procs` (a `FakeProcs`), a `FakeClock`-backed `Clock`, and
    `grace_kill=0.5`.
- **Gaps today:**
  - No test sets `pgid`, so the group part of `FakeProcs` is unused here.
  - No unit test covers `_stop_without_state` with a reachable arbiter
    (`test_no_state_file_is_clean`, `:754-759`, uses `reachable=False`).
  - Nothing tests `CircusSupervisor.pids` parsing.
- **Shared doubles.** `FakeClock` and `FakeProcs` live in
  `tests/unit/tasks/shared/doubles.py`.
  - `FakeProcs.signal_group` records `(pgid, signal)` and marks members dead
    unless `ignore_sigterm`/`unkillable`.
  - `group_of` returns `None` for a dead PID, so the fake has no zombie
    leader state.

## Code References

- `tasks/shared/dev/lifecycle.py:45-86`: `DevDeps` (`killer: ProcessOps` at `:58`, graces at `:83-86`)
- `tasks/shared/dev/lifecycle.py:579-607`: `_record_watcher_pid`, the `pids` + `create_time` pattern
- `tasks/shared/dev/lifecycle.py:648-670`: `snapshot_targets`
- `tasks/shared/dev/lifecycle.py:673-704`: `teardown`
- `tasks/shared/dev/lifecycle.py:707-750`: `kill_arbiter`
- `tasks/shared/dev/lifecycle.py:753-780`: `reap_descendants`, the identity gate that loses killed watchers
- `tasks/shared/dev/lifecycle.py:849-872`: `do_stop` and `_stop_without_state`
- `tasks/shared/dev/circus.py:110-116`, `:152-156`: `Supervisor` protocol and `CircusSupervisor.pids`
- `tasks/shared/dev/state.py:11-36`: `DevState`
- `tasks/shared/processes.py:37-55`: `ProcessOps` and `ProcessGroupOps`
- `tasks/shared/processes.py:146-178`: `escalate` and `reap_tree`
- `tasks/shared/processes.py:181-222`: `reap_session` and `_reap_leaderless_group` (the unconditional SIGKILL is at `:209`)
- `tasks/shared/build_measurement/build_runner.py:99-111`: the other `reap_session` caller
- `tasks/dev.py:51-74`: production `DevDeps`
- `tests/unit/tasks/shared/doubles.py:11-124`: `FakeClock` and `FakeProcs`
- `tests/unit/tasks/shared/test_processes.py:127-219`: `session_with_leader` and `TestReapSession`
- `tests/unit/tasks/shared/dev/test_lifecycle.py:23-204`, `:639-759`: dev doubles and `TestTeardown`
- `tests/integration/dev/fake_process.py:26-59`, `:101-118`: fake lifecycle and flags
- `tests/integration/dev/dev_integration_driver.py:103-134`, `:182-217`, `:237-295`: argv options, `EscalationRecorder`, `_build_deps`
- `tests/integration/dev/test_dev_integration.py:161-229`: `kill_out_of_band`, `killed_by_test`, `assert_stopped_cleanly`
- `tests/integration/dev/test_dev_integration.py:475-500`, `:549-563`, `:609-659`: the workaround tests and the self-tests
- `.venv/lib/python3.14/site-packages/circus/process.py:273-286`, `:538-546`: `setsid` and `send_signal_child`
- `.venv/lib/python3.14/site-packages/circus/watcher.py:691-763`: `send_signal_process` and `kill_process`
- `.venv/lib/python3.14/site-packages/circus/commands/list.py:54-60`: `list <name>` → `pids`

## Architecture Insights

- **Two ways to find a watcher's processes, only one of which survives the
  watcher.** "The children of a PID" is a parent→child relation, and it
  breaks the moment the parent dies, because the kernel reparents the
  children to PID 1. "The members of a process group" is a label each
  process carries. It survives its leader, and it can only be addressed by
  the leader's old PID, which the kernel won't hand to anyone else while the
  group lives. PP-942 is the move from the first to the second, and it
  is the reason `_reap_leaderless_group` exists.
- **Identity gating stays essential.** The "PID can't be reused while the
  group lives" guarantee only covers a *live* group. When the group is empty,
  the PID can be recycled:
  - If the recycled PID is a group leader, `reap_session` takes its main
    path against a stranger.
  - If it isn't, `reap_session` takes the tree path and `terminate`s it.
  - So the dev stop must only hand a watcher PID to `reap_session` when that
    PID is either dead (`is_alive` false, or `group_of` `None`) or still
    matches its recorded `create_time`. A live PID with a mismatched identity
    must be skipped, as `test_recycled_child_pid_is_skipped` already pins for
    the descendant path.
- **One gate for both paths.** On the lost-state path, reading
  `pids(name)` and `create_time` *before* `quit` gives the synthetic state
  the same watcher identities `dev.json` would have held. Both bug paths can
  then converge on one reap step inside `teardown`.
- **Seams are injected everywhere.** `Clock` and `ProcessGroupOps` are
  injected, so every new behaviour is unit-testable with `FakeProcs` and
  `FakeClock`, following `TestReapSession`'s pattern.
- **The escalation record is the only way the clean-stop check sees our
  signals.** Anything sent outside `killer` is invisible to it. So group
  signals must go through `killer.signal_group`, which is also what the
  "Reuse" acceptance criterion requires.

## Historical Context

- `meta/plans/2026-11-15-PP-956-parallelise-the-serial-test-suites.md:197-199`
  and `:262-272` describe both gaps as known, out of scope, and raised as
  0371/PP-942. `:383-418` defines the recorder (including "only when alive"),
  `:446-450` `kill_out_of_band`, `:455-497` `assert_stopped_cleanly`, and
  `:668-679` the drop of `grace_kill` to 0.5, with the rule "raise
  `grace_kill`, don't weaken the assertion".
- `meta/decisions/ADR-0041-circus-dev-process-supervision.md:86-92` records
  that circus `setsid`s each process but signals by PID, and reaches
  descendants only via `stop_children`. Its positive consequence ("no
  orphans", `:115-116`) holds only on the happy path. Lines `:131-139` keep
  circus-specific code inside `circus.py` behind `Supervisor`.
- `meta/plans/2026-06-06-PP-123-unified-dev-task-for-visualiser.md:855-881`
  is the origin of the "children of recorded PIDs" teardown design.
  `meta/work/PP-123-unified-dev-task-for-visualiser.md:166-170` holds the
  `dev:stop` criterion and `:184-189` the cross-platform criterion. Both are
  unticked, as is every PP-123 criterion, although its status is done.
- `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md:1562-1624`
  is the original design of `reap_session`, with the always-closing group
  SIGKILL. `:4083-4102` gives its as-built departures: the leaderless path,
  and keeping the dev lifecycle on `ProcessOps`.
- `meta/work/PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build.md`
  is blocked by PP-942. Its line 364 still calls 0371 "a draft", which is
  now stale.

## Related Research

- `meta/research/codebase/2026-11-15-PP-956-parallelise-the-serial-test-suites.md`
  covers `reap_descendants`' fixed `grace_kill` dwell, and the fact that
  escalation left no trace before PP-956.
- `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`
  covers the origins of `reap_session`.
- `meta/research/codebase/2026-06-06-PP-123-unified-dev-task-for-visualiser.md`
  (`:272`) says the teardown scope is the children of the recorded PIDs, not
  a global grep.

## Open Questions

1. **Requirement 4 versus "existing `reap_session` tests still pass".**
   `test_reap_session_signals_the_group_then_kills_what_outlives_the_grace`
   (`test_processes.py:135-143`) runs a leader and child that both ignore
   SIGTERM, but are killable.
   - `escalate` SIGKILLs both per PID, so the group is empty before the
     closing signal.
   - Under a conditional SIGKILL, `group_signals[-1] == (100, SIGKILL)`
     fails, while `not group_alive(100)` still holds.
   - Either the work item's criterion bends for this one assertion, or the
     test is restated in terms of outcome. Its name already describes the
     outcome.
   - `test_an_orphaned_group_member_is_killed_by_the_closing_group_signal`
     stays green, because its member is outside the snapshot and the group
     is still alive.
2. **The new `reap_session` unit test: "when a member ignores SIGTERM, the
   group is SIGKILLed only after the grace period".** With the leader alive,
   a member that is a listed descendant is killed per PID by `escalate`, not
   by the group signal. The group SIGKILL fires only for a member outside the
   descendant snapshot, such as a reparented orphan (like 103) or a
   `FakeProcs` member with no `parent`. On the leaderless path the existing
   `test_a_group_outliving_its_leader_is_terminated_then_killed` already
   covers it.
3. **A fake child that ignores SIGTERM.** The new self-test needs "a
   surviving child that ignores SIGTERM". `spawn_recorded_child` never
   passes `--ignore-sigterm` (`fake_process.py:36-51`), and the PP-956 plan
   (`:303`) states children never ignore it. That needs a new driver option,
   for example `fe_child_ignore_sigterm`, threaded through `_frontend_argv`
   and the child spawn.
4. **What the recorder writes for group signals.**
   - `_note_if_alive` checks `is_alive(pid)`. For a group keyed by a dead
     watcher's PID that check is false, so the entry would be dropped. The
     group wrapper should gate on `group_alive(pgid)`.
   - The entry format is also open. Recording group signals as plain
     `terminate <pgid>`/`kill <pgid>` makes the existing checks 2 and 3
     cover them unchanged. A distinct tag (for example `terminate-group`)
     is more explicit, but `assert_stopped_cleanly`'s `signal == "kill"`
     filter would then have to include it.
   - The self-test's "a group terminate keyed by the watcher's PID followed
     by a kill" suggests the format should be able to tell group entries
     apart.
5. **Where the dev unit tests go.** The work item names
   `tests/unit/tasks/test_dev.py`, but that file only exercises the adapters.
   The natural home is `TestTeardown` in
   `tests/unit/tasks/shared/dev/test_lifecycle.py`, using `_orch_deps` and
   `FakeProcs` with `pgid` set.
6. **Zombie watcher leaders.** When only the frontend watcher is SIGKILLed
   and the arbiter is alive, circus reaps it eventually.
   `test_status_exit_codes` waits for `status == 3`, and its comment notes
   the reap can lag. If the leader is still a zombie at stop time,
   `os.getpgid` may still succeed on it, which sends `reap_session` down the
   main path rather than the leaderless one. That is benign, but under
   Requirement 4 it is exactly the case where the closing SIGKILL would hit
   an empty group. Whether `getpgid` on a zombie succeeds on macOS hasn't
   been checked empirically. `FakeProcs.group_of` returns `None` for any
   non-live process, so it doesn't model this case.
7. **The red step for `test_status_exit_codes`.** Its stop runs in the
   `workspace` fixture's teardown, so on the red run "survived the stop"
   shows up as a pytest teardown **error**, not a test failure. To make the
   red and green steps read as the criterion states, the test may need to
   call `stop_cleanly` itself.
8. **How long the stop takes.** `reap_descendants` sleeps a fixed
   `grace_kill`. `reap_session` polls and returns early. If group reaping
   replaces or follows the fixed dwell, the warm no-op `default` run's dev
   lane changes duration. That matters to PP-962's build-changing
   classification, but it doesn't block anything.
