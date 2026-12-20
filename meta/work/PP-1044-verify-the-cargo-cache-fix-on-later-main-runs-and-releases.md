---
type: "work-item"
id: "PP-1044"
external_id: "PP-1044"
aliases: ["draft-h4786m"]
title: "Verify the cargo cache fix on later main runs and releases"
date: "2026-12-20T10:44:03+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
derived_from: ["plan:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"]
relates_to: ["work-item:PP-1039"]
tags: ["build-system", "ci", "caching", "rust-cache"]
last_updated: "2026-12-20T10:44:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1044: Verify the cargo cache fix on later main runs and releases

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

PP-1039 made the cargo cache self-correcting and is done, but some of its
checks can only be made on `main` runs and events that have not happened
yet: the rest of the 8 qualifying runs, the first `release` run and the
first real tool-pin bump. This task records each of them when it happens,
and replaces the `prerelease` fixture key the guard's tests still take from
before the change.

## Context

PP-1039's plan (`meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`,
"Open follow-ups") lists the checks that waited for later `main` runs. The
runs after its four pull requests (#306, #309, #310, #312) settled these:

- The first `prerelease` exact hit (run 50531386176, attempt 2) restored
  with `full match: true` and compiled no third-party crate; so did the
  `prerelease` of runs 50553964818 and 50556450134.
- Runs 50531386176 and 50553964818 each followed a version-only bump
  (1.24.0-pre.127 and pre.128) and every rust-cache step restored with
  `full match: true`, keeping the manifest-hash segment.
- The `prerelease` sign step's `env:` shows `MISE_GITHUB_TOKEN:` blank in
  runs 50531386176, 50553964818 and 50556450134, where every other step
  shows the `***` that mise-action exported through `$GITHUB_ENV`.

Four of the 8 qualifying `main` runs exist: 50432304878, 50531386176,
50553964818 and 50556450134. Every rust-cache primary key in them starts
`v0-rust-9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e-`.
No `release` run and no tool-pin bump has happened since #306 merged.

## Requirements

1. Record the next four qualifying `main` runs' manifest-hash segments.
2. Record the first `release` run's cache, guard and sign-step evidence.
3. Record the first real tool-pin bump's next warm run.
4. Replace the `prerelease` entry under `key_without_key_input` in
   `tests/unit/tasks/fixtures/rust-cache/keys.toml` with a real `[[key]]`
   from run 50531386176.

Each record goes on this work item, with its run IDs.

## Acceptance Criteria

- [ ] Given 8 qualifying `main` runs since #306 merged (the epic's
      definition: required jobs completed, `prerelease` succeeded, the run
      ended green, and every macOS job that logs `host:cpu-counts` reports
      3 CPUs), then in each run every rust-cache step's primary key
      (the line after `Cache Key:` in its log) starts with `v0-rust-`
      followed by the manifest hash, and that segment is the same in every
      step of the run. 4 of 8 exist (listed in Context); runs 5 to 8 are
      recorded with their IDs. A manifest change between runs may change
      the hash, but not within a run.
- [ ] Given the first `release` job on `main` whose rust-cache step logs
      `full match: true`, then its log has no `Compiling` or `Checking`
      line for a crate outside the `cli/` workspace (a line whose path is
      not under the checkout), and each `cargo cache guard: job cache
      prefix …` line it logs is a prefix of the key in its rust-cache log.
      The run ID, its primary key and its `ACCELERATOR_RUST_CACHE_KEY` are
      recorded.
- [ ] Given the first `release` run, then the `env:` blocks of its "Sign
      stable release" and "Sign post-stable prerelease" steps show
      `MISE_GITHUB_TOKEN:` with no value, while its other steps show
      `MISE_GITHUB_TOKEN: ***`.
- [ ] Given the first `main` commit that changes a pin of a tool CI
      builds with `cargo install` (`PUP_VERSION`, `PUBLIC_API_VERSION` or
      `ABOUT_VERSION` in `tasks/shared/rust.py`), then the next `main` run
      after the one that saved the new key restores it with `full match:
      true` in every job that installs the tool (`check-architecture` for
      cargo-pup and cargo-public-api, `check-attribution` for
      cargo-about), and that job's `deps:install:*` step logs the tool's
      version probe at the new pin (such as `cargo-pup version <new pin>`)
      and no `Compiling` or `Installing` line for the tool.
- [ ] Given run 50531386176's `prerelease` key, then `keys.toml` holds it
      as a `[[key]]` with `run = 50531386176`,
      `primary = "v0-rust-9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e-cargo-zigbuild-0.22.3-ziglang-0.16.0-prerelease-Darwin-arm64-3eccf5f7-eaddbe4b"`,
      and environment `ACCELERATOR_RUST_CACHE_KEY =
      "9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e-cargo-zigbuild-0.22.3-ziglang-0.16.0"`,
      `GITHUB_JOB = "prerelease"`, `RUNNER_OS = "macOS"`,
      `RUNNER_ARCH = "ARM64"`; the pre-change `prerelease` key is gone; the
      test listing every job with a real key includes `prerelease`; and
      `mise run test:unit:tasks --filter job_cache_prefix` passes.

## Open Questions

None.

## Dependencies

- Blocked by: the user approving a release (`Approve release` waits on
  each `main` run), for the `release` criteria.
- Blocked by: a tool-pin bump, which nothing schedules.

## Assumptions

- The epic's qualifying-run definition counts a run that ended green after
  a re-run of a flaky job, as 50531386176 did (attempt 2, after the macOS
  `test-integration` Playwright flake).

## Technical Notes

- Logs are read with `gh api --allow-escape-sequences
  repos/atomicinnovation/accelerator/actions/jobs/<job-id>/logs`; strip ANSI
  codes before matching `Compiling` lines. A test-parameter line such as
  `test_cargo_command.py::…[   Compiling serde v1.0.0]` in `test-unit` is
  not a compile.
- Runner logs never print `RUNNER_OS` or `RUNNER_ARCH`; the `prerelease`
  job runs on `macos-latest` (macOS, ARM64), which its key's
  `Darwin-arm64` segment confirms.
- With `prerelease` moved to `[[key]]`, `key_without_key_input` is empty;
  `release` keeps its format test through `JobCachePrefix` directly
  (`test_an_empty_key_input_renders_no_segment`). Once the first `release`
  run logs a key, it can join `[[key]]` too.

## Drafting Notes

- Split from PP-1039 so that item could close: its work item already said
  these follow-ups "do not keep the item open".
- The `tasks/github.py` forensic-alert annotations under `mise run` are
  not tracked here: #312 fixed them and `ANNOTATIONS_NOT_RAISED` guards the
  workflow; seeing one raised needs a forensic alert, which no check can
  provoke.
- The epic's post-merge comparison of the 8 qualifying runs with the
  prediction stays with PP-1014's experiment ledger, not here.

## References

- Source: `meta/work/PP-1039-make-the-cargo-cache-self-correcting.md`
- Plan: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- Validation: `meta/validations/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting-validation.md`
- Related: PP-1039, PP-1014
