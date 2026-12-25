---
type: "work-item"
id: "PP-1048"
external_id: "PP-1048"
aliases: ["draft-feyt8s"]
title: "Keep a full local build fast after a version bump"
date: "2026-12-20T22:23:48+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "medium"
relates_to: ["work-item:PP-1042", "work-item:PP-958", "work-item:PP-962", "work-item:PP-1024"]
tags: ["build-system", "cargo", "build-time", "local-build"]
last_updated: "2026-12-20T22:23:48+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1048: Keep a full local build fast after a version bump

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As a developer, I want the full local build to stay close to its cold
baseline after I rebase onto a `main` that carries a new version, so that
the rebase does not cost me over an hour of waiting.

On 2026-12-20, a full `mise run` on the PP-1000 branch took 103 minutes.
The recorded baseline on the same host is about 480 seconds for a cold
build. A version bump caused the rebuild. Lanes queuing on one shared
build lock, a busy host, and a possibly missing Developer Tools
exemption then turned it into an hour of waiting.

## Context

- **What happens after a version bump.** All 54 crates in the `cli/`
  workspace inherit their version from `[workspace.package]`. A version
  bump reaches a branch when it is rebased onto `main`, sometimes through
  a rebase started from another jj workspace. Every workspace crate then
  rebuilds in about 13 compile configurations.
- **The lock queue.** Most Rust lanes build into `cli/target`, and they
  queue on its build directory lock. Cargo holds that lock per profile
  directory, for as long as an invocation compiles. So any two debug
  invocations wait for each other, whatever their features or
  toolchain. Some lanes queue on that lock without needing to:
  - `public-api:check` runs 22 nightly `cargo public-api` builds there,
    one after another, although nightly units can never be shared with
    the stable lanes.
  - Three pytest lanes start their own `cargo build` there: entrypoint,
    skill-invocation and tasks.
- **Why it multiplies.** While compiles are fast, the queue only reorders
  work, as PP-958 found. When compiles are slow, every queued lane waits
  for the whole slow compile in front of it. In the 103-minute run, both
  clippy lanes waited about 60 minutes, and then checked their crates in
  a few minutes.
- **The host.** Two things slowed the compiles further. One process used
  about 5.6 of the 16 cores, and the build ran under an IntelliJ IDEA
  build that may not have the Developer Tools exemption. Nothing warned
  about either before the run started.
- **Flaky tests.** Two tests in `test:unit:tasks` fail under that load,
  and pass alone:
  - `tests/unit/tasks/shared/shared_fixtures/test_runs.py` gives a child
    process 5 seconds to import the task tree and report.
  - `tests/unit/tasks/test_rust_cache_workflow.py` reads `tasks/` and runs
    `mise tasks --json` while `mise run` and `format:fix` are running.

## Requirements

1. `public-api:check` builds into its own target directory. Either
   `CARGO_TARGET_DIR` or cargo-public-api's `--target-dir` does this. So
   it never takes the lock on `cli/target`.
2. `test:integration:entrypoint`, `test:integration:skill-invocation` and
   `test:integration:tasks` use the binaries that `build:cli:dev` builds,
   instead of starting `cargo build` themselves. `test:integration:tasks`
   depends on `build:cli:dev`.
3. Measure a separate check-mode target directory for `lint:cli:check` and
   `lint:server:check`. Adopt it only if it cuts their lock waits without
   adding compile time. Record the measurement in the work item.
4. Before the default task starts, warn when either of these is true:
   - the app that launches the build lacks the Developer Tools exemption;
   - the host is already busy.

   The warning names the cause and the remedy, and the run continues.
5. Make `test_runs.py`'s child handshake and `test_rust_cache_workflow.py`
   pass when every core is busy and a `mise run` is in progress.

## Acceptance Criteria

- [ ] Given a quiet host with the Developer Tools exemption, and a
      workspace whose version has just changed, when
      `mise run measure:build -- --host-settings devtools --cache-state cold`
      runs, then the median wall-clock time is at most 528 seconds (the
      480-second cold baseline plus 10 %), and no lane waits more than 240
      seconds for a lock.
- [ ] Given the default task, when `public-api:check` runs, then its cargo
      invocations use a target directory other than `cli/target`. A unit
      test in `tests/unit/tasks` pins this.
- [ ] Given the default task, when the integration lanes run, then no
      pytest test starts `cargo build` against `cli/target`. A
      source-scanning test, like the existing rust-cache rules, enforces
      this.
- [ ] Given a launching app without the Developer Tools exemption, or a
      1-minute load average above half the core count, when `mise run`
      starts, then it prints one warning that names the cause and the
      remedy, and then continues.
- [ ] Given every core busy, when `test_runs.py` and
      `test_rust_cache_workflow.py` run 20 times in a row, then all 20
      runs pass.
- [ ] Given requirement 3's measurement, when the work item is closed,
      then it records the clippy lanes' lock waits and compile time with
      and without the separate directory, and the decision taken.

## Open Questions

- How can a task detect the Developer Tools exemption without Full Disk
  Access to the TCC database? It may have to infer it, for example from
  `syspolicyd` CPU use during a small probe build.
- Is "1-minute load average above half the core count" the right
  threshold for a busy host?

## Dependencies

- Blocked by: none.
- Blocks: none.
- Related: PP-1042 (decoupling the version from compilation would make a
  bump cost a warm build). PP-1024 (recurring flakes, in CI scope).

## Assumptions

- The version decoupling stays in PP-1042. So this item's bar is "a bump
  costs about one cold build", not "a bump costs a warm build".
- The host check warns, and never blocks a run.

## Technical Notes

- Cargo 1.90 takes one exclusive `.cargo-lock` per
  `<target>/<profile>/` directory, and releases it when compilation ends,
  before tests run.
- `tasks/public_api.py:124-180` runs `cargo +nightly public-api` with no
  target directory. `tasks/shared/paths.py:21` defines
  `CLI_TARGET_DIR = cli/target`.
- The pytest lanes' builds go through `tests/support/artefacts.py:81-104`
  and `tests/integration/tasks/test_github.py:702-705`.
  `test:integration:tasks` depends only on `deps:install:python`
  (`mise.toml:338-344`).
- `build:cli:dev` already builds every binary those lanes need, including
  `accelerator-verify` (`tasks/shared/dev_builds.py`).
- PP-958 rejected separate target directories for lanes whose dependency
  units overlap. That reasoning does not apply to the nightly
  `public-api:check`.

## Drafting Notes

- "The time a developer waits" means the wall-clock time of the bare
  `mise run` on the developer's own machine, not CI time.
- The 528-second and 240-second limits come from the recorded baselines.
  The cold record is `build_2026-12-15T093201Z_engywook_cold_devtools.json`.
  Lock waits in those records stayed under about 4 minutes.
- The clippy target directory is "measure, then decide", because PP-958
  rejected separate target directories where dependency units overlap.
- The two flaky tests are in scope by request, although PP-1024 covers
  other flakes.

## References

- Codebase research:
  `meta/research/codebase/2026-12-20-slow-full-local-build-after-a-version-bump.md`
- Earlier research:
  `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Related: PP-1042, PP-958, PP-962, PP-960, PP-1024, PP-953
