---
type: "work-item"
id: "PP-1039"
external_id: "PP-1039"
aliases: ["draft-r2yg4q"]
title: "Make the cargo cache self-correcting"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1017", "work-item:PP-1040", "work-item:PP-1016"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-958", "work-item:PP-1023", "work-item:PP-1026", "work-item:PP-1029", "work-item:PP-1033", "work-item:PP-1015", "work-item:PP-1030", "work-item:PP-1020", "work-item:PP-961", "work-item:PP-1024", "work-item:PP-1027", "work-item:PP-1034"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching", "rust", "rust-cache", "urgent"]
last_updated: "2026-12-20T11:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1039: Make the cargo cache self-correcting

**Kind**: Story
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As a developer waiting on CI, I want a restored Rust cache to be valid for
the build that uses it, so that an exact cache hit never recompiles
third-party crates and the Rust jobs get the time the cache promises.

Since 12 December every pull request gets an exact rust-cache hit and
still recompiles 120–670 third-party crates per Rust job, because the
cache key ignores the `[profile.*]` sections of `cli/Cargo.toml` and an
exact hit is never re-saved. Key every rust-cache step on all inputs
that make a restored entry stale, purge the stale `main` entries, cache
cargo-pup's build directory, remove the local `include-flate-compress`
patch, which rebuilds five crates on every run, and guard against an
exact hit that recompiles. The work ships as two pull requests: the key
fix first, then the guard. Pull request 1 is urgent. It may merge before
the epic's CI timing tool exists, and its time saving is measured on
re-runs of pull request 1 itself. Expected saving, in each task's
execution time: 1.5–3.5 min on ubuntu and 5–9 min on macOS for each of
`build:cli:dev` and `test:unit:cli`. Each other Rust job is predicted to
save about 1–1.5 min of job execution time; that figure is recorded, not
a target.

## Context

Child of PP-1014, group "Stage 1: tuning what exists"; item [1] of the
research's ranked list. The epic's "Measurement approach" defines the
decision rule, the experiment ledger and the CI timing tool; its "Goals
and targets" define a qualifying run; its "Cache plan" defines the purge.

- `Swatinem/rust-cache` v2 never hashes the root `Cargo.toml` of a virtual
  workspace (issue #268), and `cli/` is one. Edits to its `[profile.*]`,
  `[patch]` or `[workspace.dependencies]` sections leave the key
  unchanged. The fix (PR #395, merged 23 October 2026) is in no release
  yet.
- rust-cache skips saving on an exact hit and has no force-save input,
  so a stale entry is never replaced.
- The `main` entries were saved on 10 December. This repository's pull
  request #292, merged on 12 December, then set
  `[profile.dev.package."*"] debug = "line-tables-only"`. Every
  main-based pull request since restores the old entries and rebuilds the
  dependency graph. A run with a fresh key (49756386066) compiled 1 crate
  against 667 for the stale key (49881498629).
- The local `[patch.crates-io]` copy of `include-flate-compress` is a path
  crate, so it and its four dependants `include-flate-codegen`,
  `include-flate`, `rust-embed-utils` and `rust-embed` rebuild on every
  run, even on an exact hit.
- `pup:check` compiles about 125 third-party crates on every run, with
  stale and fresh keys alike. cargo-pup 0.1.8 runs `cargo check
  --target-dir .pup` from `cli/`, so it builds into `cli/.pup`, which no
  rust-cache step caches.
- Only `test-integration` reports its CPU count (`host:cpu-counts`), so
  past macOS runs of `test-unit` cannot be split by runner size.
- PP-1017 owns what is saved and evicted by policy (save only on `main`,
  experiment prefixes, quotas). This item owns key correctness, the
  one-off purge and the deletion the guard triggers when it finds a stale
  entry. PP-1028 owns caching the toolchain download; this item only
  makes the toolchain part of the key.

## Requirements

In this item, the **key** is the whole key rust-cache computes (see
Technical Notes). The **`key` input** is the part this item sets through
the action's `key` or `shared-key` input. A **stratum** is one OS and
runner size: ubuntu, or macOS on 3 CPUs. There is one exception: in the
baseline arm of `test:unit:cli`, the macOS stratum takes past jobs of
any runner size, because past `test-unit` jobs report no CPU count.

1. Every rust-cache step in `.github/workflows/main.yml` — in the
   `test-unit`, `test-integration`, `test-e2e`, `test-visual-regression`,
   `check-visualiser-server`, `check-cli`, `check-architecture`,
   `check-attribution`, `prerelease` and `release` jobs — keys on every
   input that makes a restored entry stale: the inputs that change
   cargo's fingerprints, and the pins of the tools rust-cache restores.
   These are:
   - the `cli` root manifest's `[profile.*]`, `[patch]` and
     `[workspace.dependencies]` sections, through the **manifest hash**,
     a hash of those three sections only, at the start of the `key`
     input, or of the `shared-key` input when a step sets one, since
     `shared-key` replaces `key` in the pinned rust-cache. The manifest
     hash stays after a rust-cache release contains PR #395;
   - every **hashed variable**: a variable whose name starts with
     `CARGO`, `CC`, `CFLAGS`, `CXX`, `CMAKE` or `RUST`, which the pinned
     rust-cache hashes. Each is set in a workflow, job or step `env:`
     block, or through `$GITHUB_ENV`, at or before the rust-cache step;
   - every toolchain the job's tasks use, which rust-cache hashes when it
     is installed before the rust-cache step. This item adds a step to
     `check-architecture` that runs `mise run deps:install:nightly`
     before rust-cache;
   - the pins that decide a **fingerprint variable** a task sets itself.
     A fingerprint variable changes cargo's fingerprints; Technical Notes
     list them. A task sets it inside its own process, where rust-cache
     cannot see it, unlike a hashed variable. For the instrumented
     `test:unit:cli` build, the pin is the cargo-llvm-cov pin from
     `mise.toml`;
   - the pins of the tools rust-cache restores from `${CARGO_HOME}/bin`:
     `PUP_VERSION`, `PUBLIC_API_VERSION` and `ABOUT_VERSION` in
     `tasks/shared/rust.py`, for each job that installs that tool. They
     are here because an exact hit is never re-saved, so a pin bump would
     rebuild the tool on every run; PP-1028 caches downloads, not
     binaries that `cargo install` builds. The stale `check-architecture`
     comment "Both tools are rebuilt from source each run" is corrected.

   The last two go in the job's **pin fragment**: the part of the `key`
   input after the manifest hash, in `shared-key` when the step sets one.
   A step before rust-cache holds a table of the pins each job depends
   on. It reads only that job's pins and writes them as a step output, so
   a change to any other line of `mise.toml` or `tasks/shared/rust.py`
   leaves the `key` input unchanged. A job that depends on no pin has an
   empty pin fragment. Toolchain pins (the stable Rust pin in `mise.toml`
   and `RUST_NIGHTLY`) are not in the pin fragment, because rust-cache
   hashes every installed toolchain itself.
2. Delete the stale `main` rust-cache entries once, as the first step of
   the epic's cache plan and before pull request 1 merges. Every
   `v0-rust` entry on `refs/heads/main` in the recorded list below counts
   as stale and is deleted. An agent runs
   it with `gh cache delete`, using a token with cache-delete rights that
   Toby Clemson provides. Before the purge, the agent records in pull
   request 1's description:
   - the output of `gh cache list --ref refs/heads/main --key v0-rust
     --json id,key,createdAt,lastAccessedAt --limit 1000`;
   - the **baseline arm**: every job of a pull-request run from the
     merge of #292 until the purge whose rust-cache step restored a key
     that the list above shows with a `createdAt` before 12 December. A
     run can have some jobs in the arm and others not. Every such job is
     in the arm; reference runs from the research's appendix are listed
     first. For each job, the record gives its run ID, stratum, restored
     key, job duration, the mise `Finished in` time of each Rust task,
     each lane's test count, and the third-party crates each build
     compiled (`Compiling` and `Checking` lines). It also gives a count
     of jobs per stratum. A macOS job outside every stratum is labelled
     "macOS, 5 CPUs" or "macOS, unknown CPUs". It is recorded but not
     counted in any stratum, apart from the `test:unit:cli` exception in
     the stratum definition.

   After the merge, the manifest hash in the key means no run restores an
   entry with a pre-fix key. Such entries, on pull-request refs or saved
   on `main` between the purge and the merge, expire after 7 days without
   use.
3. The `check-architecture` rust-cache step also caches cargo-pup's build
   directory, through `cli -> .pup` in its `workspaces` input. The
   `test-unit` job gets a step that runs `mise run host:cpu-counts`, as
   `test-integration` already does. `test:unit:cli` is timed in
   `test-unit` and `build:cli:dev` in `test-integration`, so both report
   a CPU count. PP-1020 takes over the step when it adds CPU counts to
   every job.
4. A shared cargo-invocation helper in `tasks/shared/` runs every
   **compiling cargo call** in a job with a rust-cache step: `cargo
   build`, `check`, `clippy`, `test`, `nextest`, `llvm-cov`, `pup` and
   `public-api`. Calls that compile nothing, such as `cargo metadata`,
   `deny`, `fmt`, `about`, `install` and `llvm-cov show-env`, need not
   use it. The helper guards each compiling call that can emit cargo's
   JSON messages. A compiling call that cannot is an **unguarded call**:
   the helper still runs it, without the guard, and it is listed in the
   helper with the reason. The helper is a standing build-system
   convention, and it stays after this item closes.

   When the workflow reports an exact hit through an environment
   variable, the guard lists the third-party crates cargo actually
   compiled (`fresh: false` in
   `--message-format=json-render-diagnostics` output). An **exact hit**
   is rust-cache's `cache-hit` output being `true` (`full match: true` in
   its log). A **third-party crate** is a package whose source is a
   registry, git or sparse index. On every run, the guard writes the job
   cache prefix it computes to the job log, whatever the hit state. Two
   **skip rules** apply:
   - the **out-of-cache rule**: the guard skips a build whose target
     directory lies outside every directory rust-cache caches;
   - the **path-dependency rule**: the guard skips a third-party crate
     when a path crate in its `cargo metadata` dependency closure also
     has `fresh: false` in the same build.
5. When the guard finds a recompile, it acts by ref and **job class**.
   The job classes are **test or check jobs** (the eight jobs in
   requirement 1 other than `prerelease` and `release`) and
   **release-path jobs** (`prerelease` and `release`).
   - On a run whose `github.ref` is not `refs/heads/main` (a pull request
     or any other branch), it writes a warning annotation and a
     job-summary line, and deletes nothing.
   - On a run whose `github.ref` is `refs/heads/main`, whatever its
     event, in a test or check job, it fails the job and deletes every
     `main` entry with the job's **job cache prefix** (defined in
     Technical Notes), so the next `main` run saves a fresh entry.
   - On such a run in a release-path job, it deletes those entries and
     writes a warning annotation, but does not fail the job, so a cache
     fault never loses a version.

   If a deletion fails, a test or check job on `main` fails with an error
   that names the entries it could not delete. A release-path job writes
   a warning instead. Pull request 2 grants `actions: write` to all ten
   jobs in requirement 1, since each runs on `refs/heads/main`. It passes
   the job token to every step that runs the guard as `GH_TOKEN`.
6. Remove the `include-flate-compress` patch: update
   `include-flate-compress` and `include-flate` to 0.3.5, resolve zstd to
   0.14.3 or later, delete `cli/patches/include-flate-compress` and
   `[patch.crates-io]`, and keep `deny:check` green.
7. A test under `tests/unit/tasks/` fails when:
   - (a) a rust-cache step lacks the manifest hash at the start of its
     `key` input;
   - (b) a hashed variable is first set after the rust-cache step of its
     job. The test detects workflow, job and step `env:` blocks, and
     writes to `$GITHUB_ENV` in `run:` scripts. A third-party action that
     writes to `$GITHUB_ENV` is a known blind spot, which the guard
     covers;
   - (c) a rust-cache step comes before the install of any toolchain its
     job's tasks use. The test works out those toolchains from the tasks
     each job runs, so `check-architecture` needs nightly for `pup:check`
     and `public-api:check`;
   - (d) a task sets a fingerprint variable, unless the (task, variable)
     pair is a **named exception** whose deciding pins are all in the
     job's pin fragment. The test detects environment assignments in
     `tasks/`, the shared helper included, and `[env]` tables in
     `mise.toml`, which mise applies to task processes;
   - (e) the rust-cache action is pinned to a commit other than the one
     whose job cache prefix was verified against real keys;
   - (f) a task in a job with a rust-cache step makes a compiling cargo
     call outside the shared helper;
   - (g) a job with a rust-cache step does not pass that step's
     `cache-hit` output to the guard's environment variable;
   - (h) one of the ten jobs in requirement 1 lacks `actions: write`;
   - (i) a step that runs the guard does not have the job token in its
     environment as `GH_TOKEN`.

   Each case has a fixture that breaks only that rule, and the test
   reports that rule for it. A fixture that breaks no rule passes. Cases
   (a) to (e) also cover `prerelease` and `release`, which no
   pull-request run shows.
8. Tests under `tests/unit/tasks/`:
   - drive the guard with fixture cargo JSON, fixture `cargo metadata`
     output and a fake cache client. There is one test for each case: no
     exact hit, an exact hit with no recompile, the pull-request warning,
     the `main` failure with deletion, the release-path warning with
     deletion, a failed deletion in each job class, and each skip rule.
     The deletion tests check that exactly the entries with the job cache
     prefix are deleted. The no-hit and clean-hit tests check that there
     is no annotation, no summary line and no deletion;
   - drive the real cache client against a stub `gh` that records its
     arguments: the listing by job cache prefix with `--ref
     refs/heads/main` and a `--limit` of 1000, each `gh cache delete`, and
     a failed delete. An entry with the same prefix on a pull-request ref
     is not deleted;
   - check that the list of unguarded calls has exactly the expected
     contents, so that adding a call to it is a reviewed test change;
   - check that the job cache prefix the guard builds for each job is a
     prefix of real keys copied from rust-cache logs of the pinned
     commit. Each fixture key is stored with the inputs it was built from
     (`key` or `shared-key` input, job id, OS and arch), and the test
     builds the prefix from those inputs. `prerelease` and `release` may
     use keys from before this change to verify the format; the
     follow-up checks confirm their new keys;
   - drive the pin-fragment step. The expected pins come from what each
     job runs (its `deps:install:<tool>` steps for `pup`, `public-api` and
     `cargo-about`, and the instrumented build), not from the step's own
     table. `deps:install:nightly` adds no pin. Each job gets exactly those
     pins, a job with no pin gets an empty fragment, and a change to an
     unrelated line leaves every fragment unchanged.
9. The work ships as two pull requests:
   - **Pull request 1** (the key fix): requirements 1, 3 and 6, and cases
     (a) to (e) of requirement 7. The purge (requirement 2) runs before
     it merges. The patch removal and the `.pup` cache are in it on
     purpose: the zero-recompile criterion needs both.
   - **Pull request 2** (the guard): requirements 4, 5 and 8, and cases
     (f) to (i) of requirement 7. It adds the helper first, then moves the
     tasks onto it, then turns the guard on. Before it merges, a temporary
     commit on it sets `RUSTFLAGS` in the shared helper, so every guarded
     call sees it, without changing the key. Before the re-run, pull
     request 2's description records the **expected warning jobs**: every
     test or check job that makes a guarded call that no skip rule
     covers, worked out from the helper's guarded calls. On that commit's
     exact-hit re-run, each expected warning job, `pup:check` included,
     writes the guard's warning annotation and job-summary line. Code in
     the shared helper counts as a task, so the workflow test is expected
     to fail on that commit (case (d)). Pull
     request 2's description records the re-run's ID and the jobs that
     warned. The commit is then removed.
   - This item stays one story, though the two pull requests release
     different blocked items (see Dependencies). The guard only makes
     sense as the second half of a key that can still go stale.

## Acceptance Criteria

These criteria decide when the item is done.

- [x] Given any change to the `[profile.*]`, `[patch]` or
      `[workspace.dependencies]` sections of `cli/Cargo.toml`, when CI
      runs, then every rust-cache step computes a new key, and the first
      `main` run after that change merges saves a new entry. Given a
      change only to `[workspace.package].version`, the manifest hash
      does not change. The evidence for the save is that `gh cache list
      --ref refs/heads/main` shows, for each job that ran, an entry whose
      key starts with `v0-rust-` followed by the new manifest hash. Pull
      request 1, which changes `[patch]`, shows the new keys on its first
      run for every job that runs on a pull request.
      Requirement 7 case (a) covers `prerelease` and `release`.
      (#306 run 50196028545; main run 50432304878 saved all 11; the
      version-only bumps in 50531386176 and 50553964818 restored with
      `full match: true`; plan Phase 4 steps 5 and 10.)
- [x] Before the purge, pull request 1's description, or the committed
      record under `meta/measurements/` it links to, holds the pre-purge
      cache list and every field requirement 2 names for each
      baseline-arm job, with a count of jobs per stratum.
      (`meta/measurements/2026-12-18-PP-1039-baseline-arm.md`, linked
      from #306; plan Phase 4 steps 1 and 2.)
- [x] Given each exact-hit re-run of pull request 1 used in the timing
      comparison, then each build in the 8 test or check jobs, on every
      OS each job runs on, `pup:check` included, compiles zero
      third-party crates. The evidence is the `Compiling` and `Checking`
      lines for third-party crates. A build
      that the out-of-cache rule covers is not counted.
      (#306 attempts 3 to 9, 74 exact-hit jobs; plan Phase 4 step 7.)
- [x] Given the first `prerelease` run on `main` with an exact hit after
      pull request 1 merges, then each of its builds compiles zero
      third-party crates, by the same evidence.
      (Run 50531386176 attempt 2; plan Phase 4 step 10.)
- [x] Given pull request 1's runs, then every `test-unit` job logs a
      `host:cpu-counts` line. The rust-cache log of every job lists the
      pinned stable rustc version among the hashed toolchains, and the log
      of `check-architecture` also lists the nightly rustc version.
      (#306 run 50196028545; plan Phase 4 step 5.)
- [x] Given at least 5 exact-hit re-runs of pull request 1 per task and
      stratum, then the epic's decision rule has been applied to
      `build:cli:dev` and `test:unit:cli`, and its verdict is recorded with
      the measured figures. The figures it is judged against are the ones
      requirement 2 records, from the merge of #292. The verdict is one
      of:
      - **accepted**: the median mise `Finished in` time is below the
        minimum of the baseline arm in the same stratum, with no
        regression;
      - **missed saving**: no regression, but the median is not below
        the minimum. Pull request 1 still merges on the correctness
        criteria, and the shortfall is recorded in the ledger;
      - **regression**, as the epic defines it: pull request 1 does not
        merge until the regression is explained and removed.

      On macOS, only re-runs whose `host:cpu-counts` line shows 3 CPUs
      count. A re-run whose entry was evicted is a miss, and does not
      count. If a stratum has fewer than 5 baseline-arm jobs, the
      comparison uses all of them and the shortfall is recorded. Run
      49756386066 shows the expected fresh-key time; it is not in the
      baseline arm. Other Rust jobs are judged only by the regression
      check. A macOS job that reports no CPU count, such as `test-e2e`, is
      recorded but not judged until PP-1020 adds CPU counts to every job.
      (Three cells accepted, macOS `test:unit:cli` a missed saving, no
      regression; #306's "Decision-rule verdict"; plan Phase 4 step 8,
      D15 to D17.)
- [x] The measured saving is recorded in the experiment ledger, or in pull
      request 1 if the ledger does not exist yet. The record gives the
      patch removal's effect separately, as the compile counts of
      `include-flate-compress`, `include-flate-codegen`, `include-flate`,
      `rust-embed-utils` and `rust-embed` per job, in run 49756386066
      against the exact-hit re-runs of pull request 1.
      (The ledger, PP-1015, does not exist yet: #306's "Patch removal
      effect" and the measurement record; plan Phase 4 step 8.)
- [x] Given pull request 1 has merged, then the `check-architecture`
      workflow no longer says that the tools are rebuilt from source each
      run. (Validation, "Matches Plan".)
- [x] Given an exact hit on which cargo compiles a third-party crate that
      no skip rule covers, then the guard behaves as requirement 5 says
      for the run's ref and job class. The tests in requirement 8 verify
      each case. On the temporary commit in requirement 9, the jobs that
      warn are exactly the expected warning jobs recorded before the
      re-run. (`test:unit:tasks` in the validation; probe run
      50470744705 and re-probe 50500660089; plan Phase 8 steps 5 and 6.)
- [x] Given the first `main` run after pull request 2 merges, then in
      each job that runs, the job cache prefix the guard logs is a prefix
      of the key in that job's rust-cache log. In each of those jobs, the
      guard also runs its read-only `gh cache list --ref refs/heads/main
      --key <job cache prefix>` with the job token, and logs the number of
      matching entries. This proves the real client and token work
      without deleting anything.
      (Run 50531386176; plan Phase 8 step 9.)
- [x] Given a build that the out-of-cache rule covers, then the guard
      does not check it. (Guard tests, plan Phase 5; D28.)
- [x] Given a third-party crate that the path-dependency rule covers,
      then the guard does not report it. (Guard tests, plan Phase 5;
      D27.)
- [x] Given a change to `RUST_NIGHTLY` in `tasks/shared/rust.py`, then
      the `check-architecture` rust-cache step computes a new key.
      (Case (c); nightly rustc in #306 run 50196028545.)
- [x] Given a change to the stable Rust pin in `mise.toml`, then every
      rust-cache step computes a new key. (Case (c); stable rustc in
      every job of #306 run 50196028545.)
- [x] Given a change to the cargo-llvm-cov pin in `mise.toml`, then the
      rust-cache key of each job that runs the instrumented build changes,
      and the key of every other job does not. (Pin-fragment tests,
      plan Phase 1.)
- [x] Given a change to `PUP_VERSION`, `PUBLIC_API_VERSION` or
      `ABOUT_VERSION`, then the rust-cache key of each job that installs
      that tool changes. (Pin-fragment tests, plan Phase 1.)
- [x] Given a change to a line of `mise.toml` or `tasks/shared/rust.py`
      that holds no pin any job depends on, then no `key` input changes.
      (Pin-fragment tests, plan Phase 1.)
- [x] The pin-change criteria above are verified as follows. The
      cargo-llvm-cov, tool-pin and unrelated-line criteria are verified by
      the pin-fragment tests in requirement 8. The `RUST_NIGHTLY` and
      stable Rust criteria are verified by requirement 7 case (c) and the
      rustc lines in the rust-cache logs: stable in every job, and
      nightly in `check-architecture`. (Pin-fragment tests, plan Phase
      1; case (c), plan Phase 2; rustc lines in #306 run 50196028545.)
- [x] Given pull request 1 has merged, then `cli/patches/include-flate-compress`
      and `[patch.crates-io]` are gone, `Cargo.lock` resolves
      `include-flate-compress` 0.3.5 or later and zstd 0.14.3 or later,
      and `deny:check` passes. (Validation, "Matches Plan" and
      `deny:check`; plan Phase 3.)
- [x] Given the purge has run, then none of the cache IDs in the recorded
      pre-purge list remains on `refs/heads/main`. This criterion can be
      checked before pull request 1 merges. (Confirmed at
      2026-12-18T15:02:55Z; plan Phase 4 step 4.)
- [ ] Given pull request 1 has merged, then in the first 8 qualifying
      `main` runs, the key that each rust-cache step that runs computes
      (its primary key in the log) starts with `v0-rust-` followed by the
      manifest hash. That segment is the same in every step of
      a run; keys on the commit before the merge have no such segment. A
      run qualifies by the epic's definition, with one change until
      PP-1020 adds CPU counts to every job: the 3-CPU condition for macOS
      jobs is checked only on the jobs that report a CPU count.
      (4 of 8 so far: 50432304878, 50531386176, 50553964818 and
      50556450134.)
      → tracked in draft-h4786m (criterion 1)
- [x] Given the fixture for any case in requirement 7, then the workflow
      test fails and reports that case; given the current workflow and
      tasks, it passes. (Cases (a) to (j) in `test:unit:tasks`;
      validation; plan Phases 2 and 7.)

**Follow-up checks.** These are recorded when they happen, and do not
keep the item open. Work item draft-h4786m tracks the first three, with
the rest of the 8-run check and the `prerelease` key for the guard's
`keys.toml` fixture:

- The first `release` run on `main` with an exact hit after pull request
  1 merges compiles zero third-party crates.
- In the first `release` run after pull request 2 merges, the job cache
  prefix the guard logs is a prefix of the key in its rust-cache log.
- At the first real tool-pin bump after pull request 1 merges, the next
  warm run
  restores the new binary without building it.
- The epic's comparison of the 8 qualifying runs after each merge with
  the prediction, which the epic tracks.

## Open Questions

None.

## Dependencies

- Blocked by: a writable Actions cache, until pull request 2 is verified
  on `main`. At the current rate the organisation's Actions budget runs
  out between 22 and 28 December, and the cache then becomes read-only.
  Toby Clemson raises the budget before then. The purge and pull request
  1's measurement re-runs run only while the cache is writable, so that
  `main` does not stay cold and each re-run can restore its entry. Pull
  request 2 does not merge while the cache is read-only, because the
  guard would delete entries that nothing replaces.
- Depends on two GitHub behaviours this item does not control:
  - cache eviction under the 250 GB limit, which can evict pull request
    1's entry between re-runs, so more re-runs may be needed;
  - the runner size `macos-latest` assigns, 3 or 5 CPUs, which PP-1034
    probes, so more re-runs may be needed to reach 5 on 3 CPUs.
- Needs: a token with cache-delete rights on the repository, which Toby
  Clemson provides before an agent runs the purge.
- Needs: the logs of the research's reference runs and of the other
  baseline-arm runs, which expire around early to mid-March 2027 unless
  PP-1029 archives them. Requirement 2 records the figures from them
  before the purge, so the decision rule does not wait for PP-1020 or
  PP-1027.
- Needs: the RustSec advisory database, which `deny:check` reads. If a
  new advisory unrelated to this change fails `deny:check` before pull
  request 1 merges, a scoped cargo-deny exception with its reason lets it
  proceed. PP-1024 plans to move such time-driven checks to a schedule.
- Coordinates with: PP-1033, the other urgent item. Both change the
  `prerelease` job in `.github/workflows/main.yml`. Whichever merges
  second rebases onto the other's changes to that job.
- Blocks, after pull request 1: PP-1022, PP-1017 and PP-1040, which need
  a correct key. The `blocks` field names the whole item, so this split
  is tracked here.
- Blocks, after pull request 2: PP-1021 and PP-1016, which restructure
  the jobs the guard covers (sharding the integration job, and building
  once to fan out). Items that only add cargo calls or jobs, such as
  PP-1022 and PP-1026, are consumers, not blocked by pull request 2; a
  new rust-cache job joins the list in requirement 1 and its
  workflow-test cases.
- Consumers. Every item that adds a compiling cargo call in a job with a
  rust-cache step must run it through the shared helper. Every item that
  adds or reorders a rust-cache step must pass the workflow test's cases
  for it. If an item
  that adds a compiling cargo call merges before pull request 2, pull
  request 2 moves its calls onto the helper. If it is still open when
  pull request 2 merges, it moves its own calls when it rebases. This
  includes PP-1026, PP-1023, PP-1028, PP-1021 and PP-1016, and also:
  - PP-1017: a shared key keeps the manifest hash at the start of
    `shared-key`, and the guard's job cache prefix follows it;
  - PP-1040: a linker flag a task sets is a fingerprint variable, so it
    needs a named exception with its pins in the pin fragment;
  - PP-1022: any new per-package `cargo check` calls go through the
    helper;
  - PP-1015: experiment key prefixes compose with the manifest-hash key,
    and an experiment run never deletes `main` entries;
  - PP-1030: merging jobs changes job ids, so the workflow test's job
    list changes with them;
  - PP-1020: the timing tool parses the key format before and after this
    change, may reuse the guard's list of compiled crates, and extends
    CPU counts to every job.
- PP-958: `tests/unit/tasks/test_cargo_profiles.py` pins the dev profiles
  whose changes the manifest hash now carries into the key.
- PP-961: this item adds no CI-only task. The guard is idle locally,
  because the exact-hit variable is unset there.

## Assumptions

- No rust-cache step other than `check-architecture`'s runs before the
  install of a toolchain its job uses.
- No separate `server` workspace exists: the visualiser server is the
  `cli/visualiser/server` member, so the `cli` key covers it.
- A guard failure on `main` costs one red run and one cold rebuild before
  the cache recovers (risk accepted).
- The job cache prefix is the format of the pinned rust-cache commit
  (`c19371144df3bb44fab255c43d04cbc2ab54d1c4`). A rust-cache upgrade,
  for example to a release with PR #395, re-verifies it; the workflow
  test enforces this.
- Caching `cli/.pup` and guarding `cargo pup` rely on cargo-pup 0.1.8:
  it builds into `--target-dir .pup` and passes extra arguments through
  to `cargo check`. A `PUP_VERSION` bump re-verifies both.
- The first real deletion under a job token happens at the first real
  stale entry on `main`. Before then, the stub `gh` tests, case (i) and
  the read-only listing on the first `main` run after pull request 2
  cover it (risk recorded).
- Caching `cli/.pup` adds one nightly `cargo check` dependency tree to
  the `check-architecture` entry. The cache plan's storage estimate
  absorbs it.
- Including 5-CPU runs in the macOS baseline arm of `test:unit:cli` only
  lowers its minimum, so the comparison stays strict.

## Technical Notes

- rust-cache key: `prefix-key` (default `v0-rust`), then either the
  `shared-key` input, or the `key` input followed by the job id; then
  runner OS and arch, an environment hash (rustc versions and hashed
  variables), and a hash of the member manifests, `Cargo.lock`,
  `.cargo/config.toml` and `rust-toolchain(.toml)` files. Only variables
  visible to the rust-cache step are hashed, names and values both. The
  rustc versions cover every toolchain `rustup toolchain list` shows, not
  only the default, so nightly is in the key when it is installed first.
  The
  restore fallback key stops after the environment hash, so a new
  manifest hash or pin fragment never falls back to an older entry.
- Job cache prefix: `v0-rust-<key input>-<job id>-<OS>-<arch>-`, where
  the job id is the job's key in `.github/workflows/main.yml`, such as
  `test-unit`, not GitHub's numeric job ID. When a step sets `shared-key`
  the prefix is `v0-rust-<shared-key>-<OS>-<arch>-`. It
  includes the manifest hash and pin fragment, and is distinct from
  rust-cache's `prefix-key` input, which is only `v0-rust`.
- Cargo fingerprints include the rustc version, the profile, LTO, compile
  mode, target kind, features, `RUSTFLAGS` from any source, and the
  target triple. Registry crates are not mtime-checked.
- Guard filter: `cargo build --message-format=json-render-diagnostics |
  jq -r 'select(.reason=="compiler-artifact" and .fresh==false and
  (.package_id|test("^(registry|git|sparse)\\+"))) | .package_id'`.
- The guard is part of the shared helper. The workflow passes
  rust-cache's `cache-hit` output to it as an environment variable, the
  guard's environment variable in requirement 7 case (g).
- cargo-pup 0.1.8 passes extra cargo arguments through to its
  `cargo check` (`src/main.rs`), so the helper can add the message-format
  flag to `cargo pup`. cargo-pup sets `RUSTC_WORKSPACE_WRAPPER`, which
  applies only to workspace members, so third-party fingerprints in
  `cli/.pup` stay stable between runs.
- The path-dependency rule keeps a future `[patch]` from failing `main`.
- rust-cache exposes only `cache-hit`, not the restored key, so the guard
  rebuilds the job cache prefix and deletes the matching entries from
  `gh cache list --ref refs/heads/main --key <job cache prefix>`.
- `gh cache list` returns 30 entries unless `--limit` is given.
- The `include-flate-compress` patch existed only to raise zstd past
  RUSTSEC-2026-0391 and RUSTSEC-2026-0398. Upstream 0.3.5 requires
  `zstd ^0.14.0`, and `rust-embed` 8.12.0 accepts `include-flate ^0.3`,
  so a lockfile update replaces it.
- Fingerprint variables the workflow test checks in tasks: `RUSTFLAGS`,
  `RUSTDOCFLAGS`, `CARGO_ENCODED_RUSTFLAGS`, `CARGO_BUILD_RUSTFLAGS`,
  `CARGO_TARGET_<triple>_RUSTFLAGS`, `CARGO_PROFILE_*`,
  `CARGO_INCREMENTAL` and `CARGO_BUILD_TARGET`.
- (`test:unit:cli`, `RUSTFLAGS`) is a named exception: the task sets
  `RUSTFLAGS` from `cargo llvm-cov show-env` for its instrumented build in
  `cli/target/llvm-cov-target`. Its value depends on the toolchain and the
  cargo-llvm-cov pin, so the pin is in the pin fragment.
- rust-cache's `cache-bin` (default `true`) already saves the tools that
  `cargo install` puts in `${CARGO_HOME}/bin`, and each install task
  skips the build when the pinned binary is present. On `main` run
  50016151574, `deps:install:pup` took 0.76 s and
  `deps:install:cargo-about` 2.25 s. A tool pin bump on an exact hit
  rebuilds the tool every run, because an exact hit is never re-saved;
  hence the tool pins join the key.
- Measuring before the merge: pull request 1's first run misses, since
  its key is new, and saves an entry under the pull request's ref. Each
  re-run (`gh run rerun <run-id>`) then restores it as an exact hit.
- Diagnose a dirty crate with `cargo build -v` (`Dirty` lines) or
  `CARGO_LOG=cargo::compiler::fingerprint=trace`.
- Moving the profiles to `cli/.cargo/config.toml` was rejected: cargo
  reads config from its working directory, and the tasks run cargo from
  the repository root with `--manifest-path`, so the profiles would
  silently stop applying.

## Drafting Notes

- The guard warns on pull requests and fails on `main`, because only
  `main` entries are restored by other branches; a pull request's own
  entries serve only that pull request (user decision).
- The `hashFiles` key was chosen over pinning rust-cache to an unreleased
  commit containing PR #395 (user decision).
- "Self-correcting" covers every fingerprint input, not only the profile
  sections (user decision).
- Scope covers every rust-cache step, including `prerelease` and
  `release` (user decision).
- The split with PP-1017 is kept; PP-1017 follows next (user decision).
- After the first review: the guard stays in this item rather than a
  sibling story; the time saving is judged by the epic's decision rule on
  `build:cli:dev` and `test:unit:cli`, measured on re-runs of the pull
  request; and the guard warns without failing in `prerelease` and
  `release` (user decisions).
- After the second review: `cli/.pup` is cached here rather than exempt;
  the work ships as two pull requests, the key fix first; and an agent
  runs the purge with a token the user provides (user decisions).
- After the third review: only compiling cargo calls go through the
  helper; the pin-change criteria are verified by the unit and workflow
  tests plus pull request 1's own manifest change (user decisions). The
  item has grown past the research's "S" estimate for [1].
- After the fourth review: the item stays one story despite the two pull
  requests; `test-unit` reports its CPU count from pull request 1, and
  the macOS baseline for `test:unit:cli` includes every runner size
  (user decisions).
- After the fifth review: if pull request 1 fails the decision rule, it
  still merges on the correctness criteria, and the shortfall is
  recorded (user decision).
- After the sixth review: that applies to a missed saving only; a
  regression, as the epic defines it, blocks pull request 1 until it is
  explained and removed (user decision).
- After the seventh review: the remaining findings were fixed, the
  review was approved and the status set to ready (user decision).
- After plan review 1: the key hashes only the profile, patch and
  workspace-dependency sections of `cli/Cargo.toml`, because every
  prerelease bumps the workspace version (user decision).
- After plan Phase 4 step 2: the baseline window starts at the merge of
  #292, because earlier jobs on 12 December restored entries that still
  matched (user decision).

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Review: `meta/reviews/work/PP-1039-make-the-cargo-cache-self-correcting-review-1.md`
- Related: PP-1017, PP-1028, PP-1016, PP-958, PP-1023, PP-1026, PP-1029,
  PP-1033, PP-1015, PP-1030, PP-1020, PP-961, PP-1024, PP-1027, PP-1034
- rust-cache issue #268: https://github.com/Swatinem/rust-cache/issues/268
- rust-cache PR #395: https://github.com/Swatinem/rust-cache/pull/395
- cargo-pup 0.1.8 target directory: https://github.com/DataDog/cargo-pup/blob/v0.1.8/src/main.rs
- Cargo fingerprints: https://doc.rust-lang.org/nightly/nightly-rustc/src/cargo/compiler/fingerprint/mod.rs.html
- Cargo JSON messages: https://doc.rust-lang.org/cargo/reference/external-tools.html
