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
revision: "14f32b5141ba68c93d27dfb8f8182d0ce25a812f"
repository: "accelerator"
last_updated: "2026-12-13T09:11:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-942] Reap dev-stack watcher process groups so teardown leaves no orphans

## Summary

`dev:stop` finds a watcher's children by listing the children of a
recorded PID. Once a watcher is dead its children are reparented to init,
so they survive the stop. This PR will switch the stop path to reaping
each watcher's process group with the existing `reap_session` helper.

**This draft holds Phase 1 of the plan only.** Phase 1 makes
`reap_session` safe to use where a stop must be clean. Phases 2–4 (the dev
suite's group-signal record, reaping watcher groups in `teardown`, and the
lost-`dev.json` path) will follow on this branch.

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
  for a leader of 0 or 1. It takes the leaderless path only for a safe
  target (`is_safe_group_target`): not reserved, and not the caller's own
  group.
- **`build_group`** now uses the shared `is_safe_group_target` in place of
  its own copy of the rule.
- **Test doubles** (`tests/unit/tasks/shared/doubles.py`). `FakeProc` can
  be a zombie. `FakeProcs` can follow Linux or macOS zombie group
  semantics, and records timed group signals when given a clock.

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
  Its Decision Log (D1–D5) records the choices this phase enforces.
- Research: `meta/research/codebase/2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children.md`

### Deviations from the work item (so far)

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

The plan lists further deviations that belong to later phases: where the
dev unit tests live, the order of the red runs, and reaping a dead
watcher's group only with proof of ownership. They will be added here as
those phases land.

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
- [x] CI unit and integration legs pass on ubuntu and macOS.

## Notes for Reviewers

- The dev stop path does not call `reap_session` yet. That starts in
  Phase 3, so this phase does not change `dev:stop`'s behaviour.
- `group_alive` now scans the process table whenever `killpg` finds the
  group, once per 0.1 s poll while a reap waits. That costs a few
  milliseconds.
- Look closely at the `reap_session` docstring's new precondition. A
  caller that passes a dead leader must already know the live group is
  its own. A group ID alone cannot prove that, because the group may have
  emptied and the ID been reused.
