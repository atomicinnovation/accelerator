---
type: "work-item"
id: "draft-0j2f3y"
title: "Stop concurrent dev builds racing on a build script on macOS"
date: "2026-12-26T13:02:09+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-1047", "work-item:PP-1043", "work-item:PP-1022"]
tags: ["build-system", "ci", "flakes", "macos"]
last_updated: "2026-12-26T13:02:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-0j2f3y: Stop concurrent dev builds racing on a build script on macOS

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

On macOS, `build:server:dev` sometimes fails inside `mise run
test:integration` because cargo executes the visualiser's build script and
the operating system refuses it as "cannot execute binary file". Other dev
builds run in the same job at the same time, so the failure points to a
race on files under `cli/target/debug/`. One failed repetition rules out a
whole CI experiment, so this flake blocks the macOS experiments and causes
pull-request re-runs.

## Context

**The observed failure.** Run 51871102351 (CI experiment
`e1-release-guard-macos-4`, candidate repetition 1, `macos-latest`, job
running `mise run test:integration`, Rust cache hit) failed in
`build:server:dev`:

```
error: failed to run custom build command for `accelerator-visualiser v1.24.0-pre.141 (…/cli/visualiser/server)`
Caused by:
  process didn't exit successfully: `…/cli/target/debug/build/accelerator-visualiser-810b309f653ba0ba/build-script-build` (exit status: 126)
  --- stderr
  …/build-script-build: …/build-script-build: cannot execute binary file
```

The timeline from the job log (all times 2026-12-26, UTC):

- 00:32:31 `build:server:dev` and `build:cli:dev` start; 00:32:36
  `build:cli:fixture-size`, `test:integration:tasks` and
  `test:integration:dev` start; 00:32:47 `test:integration:deny` starts.
  `test:integration:release-guard` builds throughout, in its own target
  directory, `cli/target/release-guard/`.
- 00:32:47 `build:server:dev` prints "Blocking waiting for file lock on
  build directory": cargo's lock on `cli/target/debug/` is held by
  `build:cli:dev`.
- 00:34:26 `build:cli:fixture-size` finishes its `release` build in
  `cli/target/release/`.
- 00:35:11.66 `build:cli:dev` finishes its cargo build and releases the
  lock. Its task then runs the cargo cache guard (00:35:12.08) and exits at
  00:35:13.77.
- 00:35:11.99 `build:server:dev` takes the lock and compiles the
  workspace crates its `dev-frontend` feature set needs.
- 00:35:13.80 `test:integration:skill-invocation`, `:conformance`,
  `:evals` and `:entrypoint` start; none has reached test collection by the
  failure.
- 00:35:15.05 `build:server:dev` prints "Compiling accelerator-visualiser";
  00:35:15.41 its build script fails with exit status 126.

The message shape "`<path>: <path>: cannot execute binary file`" with exit
status 126 is what `/bin/sh` prints when it is handed a file the kernel
refused to execute (`ENOEXEC`), which macOS's `execvp`/`posix_spawnp`
fall back to. So at the moment cargo executed it, the build script's bytes
were not a complete, valid Mach-O executable. Cargo had taken its
build-directory lock, so either something other than that cargo process
wrote the file without the lock covering it, or the file was already bad
before this cargo process ran it.

**The candidate change cannot have caused it.** The E1 candidate changed
only release-guard, which builds in its own target directory. The failure
is pre-existing.

**How often.** Of the 12 most recent failed runs inspected (macOS CI
experiment repetitions and `main` runs from 2026-12-24 to 2026-12-26), 6 had
failure logs and 1 of those, run 51871102351, shows this failure; the
others failed on other causes or were cancelled. Between 2026-12-22 and
2026-12-26 the CI experiment workflow ran 36 macOS repetitions (15
succeeded). The base rate is therefore roughly one in a few dozen macOS
integration jobs: rare enough that a handful of clean runs proves nothing.
No local occurrence is recorded.

**The earlier, similar race.** PP-1047 fixed lanes that *read* a dev
binary from cargo's output path while a concurrent `cargo build` uplifted
it (unlink then hard-link, the "uplift gap"), by having readers claim a
private copy. That fix covers only Python readers of the binaries in
`DEV_BUILD_NAMES`. It does not cover a build script, which cargo itself
executes from `cli/target/debug/build/<package>-<hash>/`, nor
`accelerator-visualiser`, which `build:server:dev` builds with its own
feature set. The failure here is the same family (concurrent builds sharing
`cli/target/debug/`) but a different mechanism: it is a gap PP-1047 never
set out to close, not a regression of its fix.

**Impact.** The CI experiment harness (PP-1015) rules out a whole
experiment when any repetition fails. This flake cost `e1-release-guard-macos-4`
its result, blocks E1's macOS re-run (PP-1043) and PP-1022's macOS
experiment, and causes pull-request re-runs on macOS.

## Requirements

Root-cause, then fix, the failure so that no build in one CI job or one
local `mise run` can execute a build script or dev binary under
`cli/target/` whose bytes are incomplete because of another concurrent
build or task.

**Reproduction (forced, to be established).** The first step is to find
the writer or the moment that leaves the build script invalid, and turn it
into a forced reproduction on macOS: a sequence that, on `main`, makes
`build:server:dev` (or plain `cargo build -p accelerator-visualiser
--no-default-features --features dev-frontend`) fail with exit status 126
and "cannot execute binary file" every time, or a test that drives the
racing operations in a fixed order and observes the invalid file. The
mechanism is not yet known; the hypotheses to rule in or out are listed in
Technical Notes.

**Reproduction (stress, supporting).** On a macOS machine, a loop that
reruns the concurrent builds of the failed job (`build:server:dev`,
`build:cli:dev`, `build:cli:fixture-size`, with the visualiser's build
script made dirty each iteration so cargo rebuilds and reruns it) for a
fixed number of iterations, counting exit-126 failures. Run on `main` and
after the fix; record both counts. This estimates the rate but does not
prove the fix.

**Expected after the fix.** The forced reproduction no longer fails, and
a deterministic test pins the mechanism so a later change that reopens
the race turns the test red.

**Out of scope.** Other flakes on PP-1024's list (design-automation ARIA,
Vitest RPC and the rest), the uplift-gap readers PP-1047 already fixed, and
release-guard's own design (PP-1022).

## Acceptance Criteria

- [ ] The root cause is recorded in this item's Technical Notes, naming the
      process or step that leaves the build script (or binary) invalid at
      the moment cargo executes it, and why cargo's build-directory lock
      does not prevent it. Each hypothesis in Technical Notes is marked
      confirmed or ruled out, with the evidence (log lines, a forced
      reproduction, or an experiment) that decided it.
- [ ] Given the forced reproduction in Requirements, when it runs on `main`
      on macOS, then it fails with exit status 126 and "cannot execute
      binary file" (or observes the invalid build script) on every run of
      at least 10; when it runs after the fix, then it passes on every run
      of at least 10. If no forced reproduction can be built, Technical
      Notes says why, and the deterministic test below carries the proof
      alone.
- [ ] Given the identified mechanism, a deterministic automated test runs
      in `mise run test` (any OS where the mechanism can occur) and drives
      the racing operations in a fixed order rather than by timing. It
      fails on `main` and passes after the fix.
- [ ] Given the stress reproduction in Requirements, the number of
      iterations and of exit-126 failures is recorded for `main` and for the
      fix, with the same iteration count for both.
- [ ] Given at least 20 repetitions of the macOS `test-integration` job run
      through the CI experiment harness after the fix lands, then none
      fails with "cannot execute binary file" or a build script's exit
      status 126 for a path under `cli/target/`. The run IDs are recorded.
      Repetitions that fail on another cause count only if the job got past
      `build:server:dev`, `build:cli:dev` and `build:cli:fixture-size`.
- [ ] `mise run` exits 0.

## Open Questions

- Which hypothesis in Technical Notes holds is unknown, so the shape of the
  fix (serialising the dev builds, giving `build:server:dev` its own target
  directory, fixing a writer outside cargo, or something else) is decided
  by the root cause, not here.

## Dependencies

- Blocked by: none.
- Blocks (in effect, not recorded as a link): the macOS runs of E1
  (PP-1043) and PP-1022's macOS experiment cannot conclude while one
  repetition in a few dozen fails on this.

## Assumptions

- The failure needs a concurrent build or task in the same job; a single
  cargo invocation alone, with nothing else touching `cli/target/`, does not
  produce it. If the root cause turns out to be a corrupt Rust cache entry
  or a cargo/toolchain defect, the fix is still in scope, but its shape
  changes (for example, rejecting or evicting the cache entry, or working
  around the toolchain).
- macOS is where it has been seen; whether Linux can hit it is part of the
  root cause, not assumed either way.

## Technical Notes

Hypotheses to rule in or out:

1. **A writer outside cargo's lock.** Some process other than the running
   cargo writes, copies, restores or deletes files under
   `cli/target/debug/build/` while `build:server:dev` holds the lock: for
   example a task step after a cargo build, a test lane, or anything that
   copies into the target directory. The job log shows no lane that does so
   near 00:35:15, but the log shows only what the tasks print.
2. **A corrupt cache entry.** The Rust cache restored
   (`ACCELERATOR_RUST_CACHE_HIT: true`) a truncated or otherwise invalid
   `build-script-build` (or its `build_script_build-<hash>` original) that
   cargo then judged fresh and ran. Check whether other jobs that restored
   the same cache key (`c261ba7c…`) ran the same build script successfully,
   and whether cargo printed "Compiling" because it rebuilt the script or
   only because it reran it (`cargo build -v` output in a reproduction says
   which).
3. **Two cargo processes on the same build directory without the same
   lock.** For example one cargo using a different `--target-dir`,
   `CARGO_TARGET_DIR` or build-dir setting that still resolves build
   scripts into `cli/target/debug/build/`, or a cargo subcommand that does
   not take the build-directory lock.
4. **A macOS-specific exec of a freshly linked file.** The linker or
   cargo's hard-link/copy step leaves the file momentarily invalid on
   APFS (or under the runner's security scanning) when executed straight
   after linking, independent of other processes. Upstream cargo and rustc
   issues are worth searching for this signature.

Code to start from: `tasks/build.py` (`server_dev`, `cli_dev`,
`cli_fixture_size_check`), `tasks/shared/cargo.py` (`run_cargo` and the
cache guard it calls), `tasks/shared/dev_builds.py`,
`cli/visualiser/server/build.rs`, and the `test:integration` dependency
list in `mise.toml`. PP-1047's claim helpers
(`tasks/shared/` and `tests/support/artefacts.py`) are the existing remedy
for readers, not for cargo's own execution of a build script.

## Drafting Notes

- Treated the failure as a race between concurrent work in one job, as the
  brief frames it, but kept a corrupt cache entry and a toolchain defect as
  explicit hypotheses because the log shows `build:server:dev` held cargo's
  build-directory lock when it failed, which weakens the simplest race
  story.
- Read exit status 126 with the doubled-path "cannot execute binary file"
  message as the shell's `ENOEXEC` fallback, so the file was not a valid
  executable at exec time, rather than a permissions problem (which would
  print "Permission denied").
- Counted occurrences from the 12 most recent failed runs inspected (6 with
  failure logs), not from every run, to stay within a small number of
  read-only GitHub requests. The real count over all runs may be higher.
- Set the post-fix macOS evidence at 20 repetitions: enough to be a
  meaningful smoke check at the observed rate without the macOS minutes of
  a statistically decisive count, which is why the forced reproduction and
  the deterministic test carry the proof.
- Kept PP-1043 and PP-1022 as related rather than blocked-by links, as the
  brief asked, and described the blocking effect in Dependencies.

## References

- Failed run: https://github.com/atomicinnovation/accelerator/actions/runs/51871102351
- Parent: PP-1024
- Related: PP-1047 (the uplift-gap fix for readers of dev binaries),
  PP-1043 (E1), PP-1022 (release-guard redesign), PP-1015 (the CI
  experiment harness)
