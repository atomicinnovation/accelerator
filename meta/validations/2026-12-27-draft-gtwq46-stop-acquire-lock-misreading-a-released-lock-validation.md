---
type: "plan-validation"
id: "2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock-validation"
title: "Validation Report: Stop acquire_lock Reading a Just-Released Lock as Unusable Implementation Plan"
date: "2026-12-27T21:01:49+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "work-item:draft-gtwq46"
target: "plan:2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock"
tags: ["build-system", "ci", "flakes", "bootstrap", "bash-3.2", "macos"]
last_updated: "2026-12-27T21:01:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Stop acquire_lock Reading a Just-Released Lock as Unusable Implementation Plan

Validated at revision `949d5cb0` on `main@origin` `b1e8bba8` (a fetch
found main unmoved, so no rebase was needed).

### Implementation Status

✓ Phase 1: Pin the Lock's Behaviour and Add the Seam - Fully implemented
✓ Phase 2: Classify the Lock Path Only by Positive Observations - Fully
implemented
✓ Phase 3: Verification - Implemented locally; the CI legs and the PR
description's CI timings follow from the PR

### Automated Verification Results

✓ Entrypoint lane passes: `mise run test:integration:entrypoint` (102
passed in 81 s), including the six fail-fast kinds, removal and creation
before observations 2 to 6, the live-owner reset, both device-node cases
and the static shape test
✓ Read-only CI set passes: `mise run check` (exit 0; covers
`scripts:check`, `build-system:check` and the surviving-shell mode check)
✓ Stress harness (recorded in the plan's Progress, Phase 3): pre-fix
check 73 and 271 misreads in 100,000; fixed check 0 in 100,000 and 0 in
1,000,000, under macOS `/bin/bash` 3.2.57
⚠️ Bare `mise run`: exits 1 only in `test:unit:cli` on three
hickory-resolver DNS tests that fail identically on unmodified main on
this machine (a zoned link-local IPv6 nameserver); every other lane
passed with `--continue-on-error`. Environment deviation, run by CI.
○ The PR's `macos-latest` and `ubuntu-latest` integration legs: pending
the PR's own CI, which gates the merge

### Code Review Findings

#### Matches Plan:

- `bin/accelerator`: `lock_seam` is chosen once at startup, `:` when
  `ACCELERATOR_LOCK_SEAM` is unset or empty, otherwise the named
  executable with stdin from `/dev/null` and stdout sent to stderr
- `lock_path_is_unusable` is exactly the six positive observations
  (`-L -f -p -S -b -c`), each behind `lock_seam k`, `-L` first; and
  `acquire_lock` calls `lock_seam 0` then the function, with no `-e` or
  `-d` test of the lock path
- The header comment's seam list names the new seam and its trust
  argument
- `tests/integration/support/lock_seam.py` is stdlib-only, run as
  `python -S` through a `/bin/sh` stub with a self-check at setup, and
  `assert_played` checks errors and every `must_fire` rule
- The seam, removal, creation, live-owner (`polls() == 28`), static
  shape and device-node tests match the plan's specification
- The diff to `bin/accelerator` touches only the header comment, the
  seam wiring, `lock_path_is_unusable` and its call site; the file stays
  0755 and bash-3.2-safe

#### Deviations from Plan:

- `_assert_bootstrap_waited_and_succeeded` takes the seam as a third
  argument for its assertion messages, and checks the lock path with
  `os.path.lexists` (D9) rather than `Path.exists` (improvement)
- The device-node test hands the check and `lock_dir` to bash through
  its environment (D12), and takes a block device by `lstat` (D13)
- Bare `mise run` could not exit 0 locally (the DNS environment
  deviation above)

#### Potential Issues:

- None found. The accepted residual (a dead-owner reclaim can remove a
  newer owner's lock) stays out of scope, as the plan states.

### Manual Testing Required:

1. CI:
  - [ ] The PR's `macos-latest` and `ubuntu-latest` integration legs pass
  - [ ] Record the macOS entrypoint lane's wall time against main's
        latest run, and the live-owner test's duration against its 60 s
        timeout, in the PR description

### Recommendations:

- Fill in the macOS timings in the PR description once its CI has run
- Watch for the "cannot create the launcher cache lock" failure in
  post-merge CI under PP-1024; the fix's effect on the original failure
  is inferred from the harness, not observed
