---
type: "plan-review"
id: "2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children-review-1"
title: "Plan Review: Dev-Stack Teardown Orphans Watcher Children Implementation Plan"
date: "2026-12-12T20:50:06+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "portability", "standards"]
review_number: 1
review_pass: 3
tags: ["build-system", "dev-task", "circus", "teardown", "processes", "reap-session"]
last_updated: "2026-12-12T22:00:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Dev-Stack Teardown Orphans Watcher Children Implementation Plan

**Verdict:** REVISE

The plan puts the fix in the right place. It reuses `reap_session`, widens
`DevDeps.killer` to a protocol both implementations already satisfy, and
feeds the lost-state path through the same watcher-identity seam as
bring-up. Its red steps were traced against the real doubles and fail for
the reasons it gives. Two design gaps recur across lenses:

- Linux counts a zombie-only process group as alive. That undermines the
  new closing wait, and `build_runner` inherits the problem.
- The dead-watcher gate cannot tell our group from an unrelated one that
  reuses a recycled PID named by a stale `dev.json`.

Verification is also Darwin-only, and one new branch has no test.

### Cross-Cutting Themes

- **Linux zombie-only groups read as alive** (flagged by: architecture,
  portability, correctness, safety, test-coverage).
  - `group_alive` is `killpg(pgid, 0)`. On Linux a zombie stays in its
    group until it is reaped, so `_kill_group_outliving` polls for the full
    grace period and then sends a pointless group SIGKILL.
  - `build_runner._reap` reaps its own un-waited `Popen` child, so every
    interrupted build on Linux would stall for 5 s.
  - In the dev suite, `EscalationRecorder` would record `kill group <pgid>`
    and fail `assert_stopped_cleanly` on Linux only.
  - `FakeProcs` models only the macOS semantics.
- **The dead-watcher gate trusts PID-reuse continuity it cannot check**
  (flagged by: safety, correctness, architecture).
  - "Dead PID, live group" is only proof of ownership if the group has
    never emptied since the watcher died.
  - A stale `dev.json` (it survives reboots, and `mise run dev` tears down
    stale state) can name a PID since reused by a daemon's session leader.
    Classic double-fork daemonisation leaves exactly a leaderless group.
- **Two overlapping reapers with no stated split** (flagged by:
  architecture, code-quality). `reap_watcher_groups` and `reap_descendants`
  both walk `watcher_identities`. The latter's docstring and the
  `TargetSet` comments go stale.
- **`WatcherIdentity` half-introduced** (flagged by: code-quality,
  architecture, standards). It is a bare tuple alias, used only in
  Phase 4, and `_note_watcher` has a catch-all `else`.
- **Duplicated `stamp_group_signals`** (flagged by: code-quality, standards,
  test-coverage). It belongs in `tests/unit/tasks/shared/doubles.py`.

### Tradeoff Analysis

- **Safety vs simplicity of the dead-leader gate.** Positive ownership
  evidence, such as an environment marker inherited by every group member,
  closes the recycled-PID hole. It costs a new `ProcessGroupOps` query and
  an ini change. Recommendation: add the marker. The failure it prevents
  (SIGKILLing unrelated user processes) is severe and cannot be undone.

### Findings

#### Major

- 🟡 **Architecture / Portability / Correctness**: On Linux a zombie-only
  group reads as alive, so the closing wait runs the full grace and still
  sends a group SIGKILL
  **Location**: Phase 1; Key Discoveries
  `group_alive` is platform-asymmetric. `build_runner`'s interrupt path and
  the dev suite's clean-stop check both inherit the asymmetry.
- 🟡 **Safety / Correctness**: The dead-watcher gate can signal an unrelated
  group named by a stale `dev.json`
  **Location**: Phase 3, Change 4
  "Dead PID, live group" is proof of ownership only if the group has
  existed without a break since the watcher died.
- 🟡 **Portability**: Zombie semantics and the repeated red/green runs are
  verified on Darwin only
  **Location**: Key Discoveries; Phases 3–4 Success Criteria
  The Linux behaviour is asserted, not checked. Linux CI is where the
  main-path zombie-leader branch runs.
- 🟡 **Test Coverage**: No test would fail if `reap_watcher_groups`
  skipped live watchers
  **Location**: Phase 3
  `reap_descendants` masks the live branch of `_names_our_watcher_group`.

#### Minor

- 🔵 **Safety**: The leaderless path lacks the reserved-PID and caller-group
  guards — Phase 3, Change 4
- 🔵 **Safety**: `build_runner` on Linux waits the full grace (Deviation 3
  understates this) — Implementation Approach
- 🔵 **Correctness**: A watcher dying between `is_alive` and
  `identity_matches` is skipped — Phase 3, Change 4
- 🔵 **Correctness**: Lost `dev.json` plus an already-dead watcher is an
  unlisted gap — What We're NOT Doing
- 🔵 **Correctness**: The lost-state red run rests on a race in circus —
  Phase 4, Change 1
- 🔵 **Architecture**: Teardown cannot report a surviving watcher group —
  Phase 3 / Desired End State
- 🔵 **Architecture / Code Quality**: Two overlapping reapers with no stated
  split — Phase 3
- 🔵 **Code Quality / Standards**: `WatcherIdentity` is a bare alias, used
  partially — Phase 4, Change 3
- 🔵 **Code Quality / Standards / Test Coverage**: `stamp_group_signals` is
  duplicated — Phase 3, Change 2
- 🔵 **Code Quality**: The lost-state lookup swallows failures silently —
  Phase 4, Change 3
- 🔵 **Code Quality / Test Coverage**: The shared-deadline invariant is
  neither enforced nor tested — Phase 1
- 🔵 **Standards**: `_kill_group_outliving` breaks the subject-first
  argument order — Phase 1
- 🔵 **Standards**: "adopt" clashes with the plan's reparenting vocabulary
  — Phase 4, Change 3
- 🔵 **Standards**: The group-kill self-test has no red verification step
  — Phase 3 Success Criteria
- 🔵 **Standards**: The `test_status_exit_codes` snippet drops the comment
  its prose says to keep — Phase 3, Change 1
- 🔵 **Test Coverage**: Lost-state edge cases are untested, and TestBringUp
  ignores start times — Phase 4
- 🔵 **Test Coverage**: An existing pid-set assertion now also matches
  group entries — Phase 2
- 🔵 **Test Coverage**: The doubles model only macOS zombies — Testing
  Strategy
- 🔵 **Test Coverage**: The green loop repeats only the changed tests —
  Phase 3 Success Criteria
- 🔵 **Test Coverage**: Unclear red failures, and a red criterion that
  overstates — Phase 3
- 🔵 **Portability**: `ps -g` is not a portable process-group selector —
  Phase 3 Manual Verification

#### Suggestions

- 🔵 **Safety**: Log group members before a dead-leader reap
- 🔵 **Code Quality**: The `watchers` variable includes the arbiter
- 🔵 **Code Quality**: `FakeWorld` reaches into `FakeProcs` internals
- 🔵 **Code Quality / Architecture**: Watcher names are string literals
  with a catch-all `else`
- 🔵 **Architecture**: The clean-stop check relies on pgid equalling the
  watcher PID
- 🔵 **Standards**: The new `kill_out_of_band` docstring restates the code
- 🔵 **Test Coverage**: A new `reap_session` test near-duplicates an
  existing one

### Strengths

- ✅ Group reaping goes through the existing `reap_session`, with a diff
  check that the stop path adds no direct `os.killpg`/`signal_group` calls.
- ✅ Phase 1 merges two copies of the poll-then-SIGKILL loop into one
  closing step, bounded by a deadline fixed at the first SIGTERM.
- ✅ Widening `DevDeps.killer` to `ProcessGroupOps` keeps the injection
  seam; production and fake implementations already satisfy it.
- ✅ Phase 4 reuses bring-up's watcher lookup, so both stop paths reach one
  `teardown`. The fakes enforce "read PIDs before `quit`".
- ✅ Every red step traced against the real doubles fails for the stated
  reason. The red runs are repeated five times to show a timing-dependent
  bug reproduces.
- ✅ The plan correctly identifies that a literal "SIGKILL only a live
  group" check would race reparented members.
- ✅ Deviations, scope exclusions and the performance tradeoff are stated
  explicitly; the mise task names and `--filter` expressions are all real.
- ✅ The dev suite's cleanup SIGKILLs every recorded fake, so the new
  SIGTERM-ignoring child cannot leak.

### Recommended Changes

1. **Make "group alive" mean "has a non-zombie member" on both platforms**
   (addresses: Linux zombie-only groups; `build_runner` stall; doubles model
   only macOS). Add a zombie state to `FakeProc`, and verify on Linux.
2. **Require positive evidence of ownership on the dead-leader branch**
   (addresses: dead-watcher gate; caller-group guards; audit trail).
3. **Add the missing tests**: the live-watcher group branch, the
   shared-deadline bound, partial lost-state identities, TestBringUp start
   times, and red verification for the group-kill self-test.
4. **Tidy the model**: a `WatcherIdentity` NamedTuple from Phase 3, an
   exhaustive `_note_watcher`, a shared stamping helper in `doubles.py`,
   subject-first argument order, and clearer names.
5. **Correct the prose**: scope gaps, Deviation 3, the `reap_descendants`
   role, the comment kept in `test_status_exit_codes`, `pgrep -g`, and the
   race-dependence of the lost-state red run.

## Per-Lens Results

### Architecture

**Summary**: The fix sits in the right place and reuses the shared helper.
The main concern is that Phase 1 makes `group_alive` the deciding signal for
a helper whose other consumer runs on Linux, where `group_alive` counts
zombies.

**Findings**:
- 🟡 major / medium — Phase 1: the closing step depends on `group_alive`,
  which counts zombies as alive on Linux. This affects `build_runner`.
- 🔵 minor / medium — Phase 3, Change 4: the dead-watcher gate is weaker
  than the identity gate, and the plan does not say so.
- 🔵 minor / medium — Phase 3: two overlapping reaping strategies with no
  stated division.
- 🔵 minor / medium — Phase 3 / Desired End State: teardown cannot report a
  watcher group that survives.
- 🔵 suggestion / medium — Phase 4, Change 3: use `WatcherIdentity`
  consistently and avoid string dispatch.
- 🔵 suggestion / low — Phase 2: the clean-stop check relies on the group
  ID equalling the watcher PID.

### Code Quality

**Summary**: The plan is well structured, reuses existing primitives and
removes a duplicated loop. Its concerns are moderate: overlapping reapers,
identity modelled as a bare tuple, a copied test helper, and silent
lost-state failures.

**Findings**:
- 🔵 minor / medium — Phase 3, Change 4: two overlapping reaping steps
  with no stated split.
- 🔵 minor / high — Phase 4, Change 3: `WatcherIdentity` is a bare alias,
  applied only partially.
- 🔵 minor / high — Phase 3, Change 2: `stamp_group_signals` is copied
  rather than shared.
- 🔵 minor / medium — Phase 4, Change 3: the lost-state lookup silently
  swallows failures.
- 🔵 minor / medium — Phase 1, Change 2: the main path relies on two
  deadlines computed independently.
- 🔵 suggestion / medium — Phase 1: `_kill_group_outliving`'s name and
  argument order.
- 🔵 suggestion / high — Phase 3, Change 1: `watchers` includes the arbiter.
- 🔵 suggestion / medium — Phase 4, Change 2: `FakeWorld` reaches into
  `FakeProcs` internals.
- 🔵 suggestion / medium — Phase 4, Change 3: watcher names are string
  literals with a catch-all `else`.

### Test Coverage

**Summary**: The plan is strongly test-driven, and every red step fails for
the stated reason. The gaps are unguarded branches: the live-watcher gate,
the shared deadline, lost-state partial identities, and Linux zombie
semantics.

**Findings**:
- 🟡 major / high — Phase 3: no test fails if live watchers are skipped by
  `reap_watcher_groups`.
- 🔵 minor / high — Phase 1: the shared-deadline invariant has no test.
- 🔵 minor / high — Phase 4: lost-state edge cases are untested, and the
  refactor guards ignore start times.
- 🔵 minor / medium — Phase 2: the `test_sigterm_ignoring_frontend_is_sigkilled`
  pid-set assertion now matches group entries.
- 🔵 minor / medium — Key Discoveries: the doubles and repeated runs cover
  only macOS zombie semantics.
- 🔵 minor / medium — Phase 3 Success Criteria: the green loop repeats only
  the changed tests.
- 🔵 minor / high — Phase 3: unclear red failures, and an overstated red
  criterion for the guard test.
- 🔵 suggestion / high — Phases 1 and 3: a duplicated stamping helper and a
  near-duplicate `reap_session` test.

### Correctness

**Summary**: The control flow holds against the real code, and every traced
test is red-then-green. Two gaps matter: the dead-watcher gate's ownership
assumption, and Linux zombie-only groups.

**Findings**:
- 🟡 major / medium — Phase 3, Change 4: the dead-watcher gate cannot tell
  our group from a recycled one.
- 🟡 major / medium — Phase 1: on Linux the closing wait runs the full
  grace and still sends a group SIGKILL.
- 🔵 minor / low — Phase 3, Change 4: a watcher dying between `is_alive`
  and `identity_matches` is skipped.
- 🔵 minor / medium — What We're NOT Doing: lost `dev.json` plus an
  already-dead watcher is not listed.
- 🔵 minor / low — Phase 4, Change 1: the red run's "every run fails" rests
  on a race in circus.

### Safety

**Summary**: The plan narrows SIGKILL use and keeps live-watcher identity
gating. The new dead-leader path checks no continuity and lacks the
reserved-PID and caller-group guards that `build_group.py` applies.

**Findings**:
- 🟡 major / medium — Phase 3, Change 4: the dead-leader gate can signal an
  unrelated group named by a stale `dev.json`.
- 🔵 minor / medium — Phase 3 / Phase 1: the leaderless path lacks the
  `pid < 2` and `own_group` guards.
- 🔵 minor / medium — Deviation 3: on Linux, `build_runner`'s interrupt
  path always waits the full grace.
- 🔵 suggestion / high — Phase 3, Change 4: leave an audit trail before
  signalling a group whose leader is gone.

### Portability

**Summary**: The group-reuse argument holds on both kernels, and no new
platform calls are added. Zombie semantics are the weak point: Linux and
macOS disagree on whether a zombie-only group is alive, and only Darwin was
checked.

**Findings**:
- 🟡 major / high — Key Discoveries / Phase 1: `group_alive` is
  platform-asymmetric for zombie-only groups.
- 🟡 major / medium — Phases 3–4: zombie semantics and the repeated runs
  are verified on Darwin only.
- 🔵 minor / high — `FakeProcs` encodes only Darwin zombie semantics.
- 🔵 minor / high — Phase 3 Manual Verification: `ps -g` is not a portable
  process-group selector.

### Standards

**Summary**: The plan follows project conventions closely. Its task names
and filters are all real, and its code fits in 80 columns with no stale
references. The issues are small: placement, naming, one red step with no
verification, and one snippet that contradicts its prose.

**Findings**:
- 🔵 minor / high — Phase 3, Change 2: `stamp_group_signals` is duplicated.
- 🔵 minor / medium — Phase 1: `_kill_group_outliving` breaks the argument
  order its neighbours use.
- 🔵 minor / medium — Phase 4: "adopt" conflicts with the reparenting
  meaning.
- 🔵 minor / medium — Phase 4: the `WatcherIdentity` alias is not used
  where identities already live.
- 🔵 minor / high — Phase 3 Success Criteria: the group-kill self-test has
  no red verification.
- 🔵 minor / high — Phase 3, Change 1: the snippet drops the comment the
  prose says to keep.
- 🔵 suggestion / low — Phase 3, Change 1: the `kill_out_of_band` docstring
  restates the code.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-12T21:27:24+00:00

**Verdict:** COMMENT

Two design decisions were taken between passes. First, `group_alive` now
means "has a non-zombie member" on both platforms. Second, a dead watcher's
orphaned group is reaped only with proof of ownership, through an
`ACCELERATOR_DEV_STACK` environment marker that circus sets on both
watchers.

### Previously Identified Issues

- 🟡 **Architecture / Portability / Correctness**: Linux zombie-only groups
  read as alive — Resolved. `group_alive` now ignores zombies; real-process
  tests and a `FakeProc` zombie state were added.
- 🟡 **Safety / Correctness**: The dead-watcher gate can signal an unrelated
  group — Resolved by the stack marker.
- 🟡 **Portability**: Verified on Darwin only — Resolved. Each phase
  requires the ubuntu and macOS CI legs to pass, and the Linux red is
  observed in CI.
- 🟡 **Test Coverage**: The live-watcher branch was untested — Resolved.
- 🔵 All minor findings and suggestions from pass 1 — Resolved, as each
  re-reviewing lens confirmed.

### New Issues Introduced

All were minor and were fixed in the plan after this pass:

- 🔵 **Safety / Correctness**: The ownership proof passed vacuously when no
  member could be inspected. The survey now enumerates members by PID with
  `member_pids` and requires at least one marked member.
- 🔵 **Portability / Correctness**: A member exiting mid-survey made the
  whole group a stranger. `is_alive` is now re-checked after a failed
  marker read.
- 🔵 **Standards / Test Coverage / Correctness**: The PID-0 test used an
  unimported `dataclasses.replace`. It now uses `dataclasses_replace`,
  parametrised over PIDs 0 and 1.
- 🔵 **Test Coverage**: Missing tests were added:
  - another workspace's marker;
  - `environment_of` raising `AccessDenied`;
  - the reap audit log;
  - distinct start times per watcher, in `TestBringUp`;
  - a zombie watcher reaped through the identity branch.
- 🔵 **Code Quality / Architecture**: The ownership predicate wrote the
  log. The survey is now a pure function returning `OrphanedGroup`, and
  `_reap_orphaned_group` logs and signals.
- 🔵 **Code Quality / Standards**: The guard repeated the magic number `2`.
  `FIRST_ORDINARY_PID` and `is_safe_group_target` are now shared with
  `build_group`.
- 🔵 **Architecture**: The marker's value was derived in two places.
  `dev_stack_marker()` now owns both its name and its value.
- 🔵 **Architecture**: The `reap_session` docstring overstated the safety
  of the leaderless path. It now states the caller's precondition.
- 🔵 **Code Quality**: The lost-state diagnostic conflated three causes. It
  now names all three.
- 🔵 **Standards**: The `--filter "environment"` criterion was too broad.
  It now targets the `TestPsutilProcessInspection` class.
- 🔵 **Standards**: `timed_group_signals` changed tuple shape. It now
  records `TimedGroupSignal(pgid, number, at)`.
- 🔵 **Safety**: A group left running was reported only in `dev.log`. The
  clean stop's message now names it.

### Assessment

No critical or major findings remain, and every finding raised in pass 2
has been addressed in the plan. The plan is ready for implementation.

## Re-Review (Pass 3) — 2026-12-12T21:44:57+00:00

**Verdict:** COMMENT

All seven lenses re-ran against the pass-2 fixes. There were no critical
or major findings, and every pass-2 fix was confirmed correct. One design
decision was taken by the user: a group the stop leaves running is carried
as typed data through `StopResult` and `UpResult`, and `dev`, `dev:stop`
and `dev:restart` each report it.

### Previously Identified Issues

- 🔵 All pass-2 findings — Resolved, as each lens confirmed. This includes
  the vacuous ownership proof, members exiting mid-survey, the PID-0 test's
  import, the predicate that logged, and the marker owned in one place.

### New Issues Introduced

All minor, all fixed in the plan after this pass:

- 🔵 **Architecture / Safety / Correctness / Code Quality**: A group left
  running was reported only by `dev:stop`. `dev:restart` dropped it and
  then truncated `dev.log`. Fixed by the user's decision:
  - typed `left_running` on both result types;
  - one renderer in `tasks/dev.py`;
  - `dev:restart` clears `dev.log` before its stop.
- 🔵 **Architecture**: `reap_session` relied on its callers for the
  reserved-PID and caller-group guard. Phase 1 now refuses both inside
  `reap_session`, and `is_safe_group_target` moved into Phase 1.
- 🔵 **Test Coverage**: Two guards were unpinned, the "at least one marked
  member" rule and the recycled-live-PID skip. Both are now pinned, through
  `terminated` and log assertions and a recycled-PID guard test. The
  stranger test now asserts its safety property before its message.
- 🔵 **Code Quality**: The plan has been restructured:
  - the list comprehension with side effects is now an explicit loop;
  - step 8 says it replaces step 6's predicate;
  - the marker is built once and passed to a survey that needs only the
    killer.
- 🔵 **Standards**: Three naming and visibility fixes:
  - `member_pids` is now `group_member_pids`, and its test lives in
    `TestPsutilProcessGroups`;
  - `_FIRST_ORDINARY_PID` stays private;
  - `reap_watcher_groups` returns the `OrphanedGroup`s left running.

  Standards also preferred declaring `DevProcessOps` in `processes.py`.
  Architecture praised its placement next to the code that uses it, so it
  stays in `lifecycle.py`, with the reason stated in the plan.
- 🔵 **Safety**: The plan did not say how `_member_pids` handles a refused
  `getpgid`. It now skips the PID and never raises, and a guard test pins
  this.
- 🔵 **Portability**: The fake zombie modelled only Linux. `FakeProcs`
  takes `zombies_keep_their_group`, and the zombie-watcher test runs under
  both kernels' semantics.

While editing, I corrected three red/guard claims of my own:

- the reserved-PID dev test is a guard, because Phase 1 already protects
  `reap_session`;
- the all-exit test's red comes from its group signal;
- the recycled-PID guard needed a log assertion to catch a survey.

### Assessment

The plan has been stable across three passes. The last two produced only
minor findings, and every one is addressed. It is ready for implementation.
