---
type: "pr-description"
id: "291"
title: "Unblock CI: settle the cli test build, clear serde's advisories and stop fixture git's background maintenance"
date: "2026-12-09T00:55:22+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/291"
pr_number: 291
tags: ["ci", "build-system", "cargo", "test-unit-cli", "dependencies", "cargo-deny", "flaky-tests", "vcs-fixtures"]
revision: "d702de64d04bbf9159dec14b64898e92c96780fb"
repository: "accelerator"
last_updated: "2026-12-09T10:32:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Unblock CI: settle the cli test build, clear serde's advisories and stop fixture git's background maintenance

## Summary

Three problems were failing open PRs for reasons unrelated to their own
changes:

1. **macOS unit tests failed on every PR that changes `cli/Cargo.lock`**
   (#258, #281, #287, #289, #290). All the tests passed, but
   `test:unit:cli`'s recompile guard failed: `nextest recompiled after the
   build step`.
2. **`Check supply chain` fails on `main`.** `serde_json` 1.0.151 carries
   three advisories, and `serde`, `serde_core` and `serde_derive` 1.0.229
   have been yanked.
3. **A fixture race:** a test that copies a git repository straight after
   committing to it can fail with `No such file or directory`.

Each fix is a separate commit.

## Changes

### Settle the cli test build before the shared fixtures are built

- **`tasks/test/cli.py`**: the build step (`cargo test … --no-run
  --message-format=json`) now runs through `_settled_build`. If the first
  build printed a `Compiling` line, it builds once more and uses the
  second build's unit listing. The build step also runs with
  `CARGO_TERM_QUIET=false`, the same setting nextest's step already
  forces, so a quiet cargo config cannot hide a compile.
- **`tests/unit/tasks/test_rust.py`**: new tests cover three cases: a
  build step that compiled builds again before the fixtures; one that
  compiled nothing builds once; and a quiet cargo config cannot hide a
  build-step compile. Two existing tests pinned the build step's exact
  environment; they now allow `CARGO_TERM_QUIET`.
- **`tasks/README.md`**: the shared VCS fixtures section describes the
  second build and why it is there.

### Move serde_json and serde past their advisories and yanked releases

- **`cli/Cargo.lock`**: `serde_json` 1.0.151 → 1.0.157 clears
  RUSTSEC-2026-0649, -0650 and -0659. `serde`, `serde_core` and
  `serde_derive` 1.0.229 → 1.0.230 replace yanked releases. I made it with
  `cargo update -p serde_json -p serde -p serde_core -p serde_derive`,
  and no other package moved.
- **`licenses/accelerator-third-party-notices.txt`**: regenerated with
  `mise run notices:update`. Only those four version lines change.

### Stop fixture git leaving a background maintenance behind each commit

- **`cli/vcs-test-support/src/hermetic.rs`**: `Hermetic::git` and
  `Hermetic::git_allow_failure` repeated the same per-call git settings.
  Both now use one constant, `FIXTURE_GIT_SETTINGS`, which adds
  `maintenance.auto=false`.
- **`cli/vcs-test-support/tests/hermetic_git.rs`**: a new test shows that
  git run through the hermetic environment reads `maintenance.auto` as
  `false`.

## Context

### Why the build step builds twice

The lane builds twice. The build step compiles the workspace tests and
runs the `shared-fixtures` bin from that build. Nextest then runs the
tests, and the recompile guard fails if nextest compiles anything,
because the fixtures would then come from different binaries than the
tests.

A CI run with `CARGO_LOG=cargo::core::compiler::fingerprint=info` showed
what happens when `Cargo.lock` changes:

1. `Swatinem/rust-cache` finds no exact key and restores `main`'s cache
   (`full match: false`). That cache has no fingerprint for `zerocopy`'s
   build-script run (`…/.fingerprint/zerocopy-d515c2acfc5fb96c/run-build-script-build-script-build`).
2. The build step reruns that build script. Cargo had already judged the
   `zerocopy` library and everything above it fresh before the script
   ran, so it rebuilds none of them.
3. Nextest's build compares timestamps. The script's output is newer
   than the library, so it reports `StaleDependency { name:
   "build_script_build", … }`. It rebuilds `zerocopy`, `ahash`,
   `ppv-lite86`, `rand_chacha`, `jj-lib` and the workspace crates above
   them, and the guard fails.

A single build cannot settle this; the build that follows always can.
The extra build puts that next build inside the build step. On a warm
target directory the first build compiles nothing, so the second never
runs.

### Why fixture git disables automatic maintenance

Since git 2.47, `git commit` starts `git maintenance run --auto --quiet
--detach` and returns while that process is still running. Even with
nothing to do, the process creates and deletes
`.git/objects/maintenance.lock`. `copy_part` lists a directory and then
copies each entry, so a copy that starts as the commit returns can list
the lock and then find it gone:

```
copying /tmp/.tmpYkZQTC/.git to /tmp/.tmprIu2JS/.git: No such file or directory (os error 2)
```

That is how `work-adapters::rekey_run
in_a_real_repository::a_whole_run_makes_exactly_the_counted_mutations`
failed on Ubuntu in this PR's earlier run. Its template commits, and the
test copies it straight away. A Python poller of `.git/objects` saw
`maintenance.lock` appear after `git commit` returned, and with `-c
maintenance.auto=false` it saw no lock at all.

## Testing

- [x] `mise run test:unit:tasks`: 6105 passed.
- [x] `mise run build-system:check`: format, lint and types clean.
- [x] `mise run deny:check`: `advisories ok, bans ok, licenses ok,
  sources ok`.
- [x] `mise run cli:check`: rustfmt and clippy clean.
- [x] `mise run test:unit:cli`: 8567 passed, coverage lines 94.31%,
  functions 93.67%, regions 93.05%.
- [x] Reproduced the partial-cache state locally: deleted `zerocopy`'s
  `run-build-script-build-script-build` fingerprint in
  `cli/target/llvm-cov-target` and ran `mise run test:unit:cli`.
  `zerocopy` compiled in both builds of the build step, nextest
  compiled nothing, and the guard passed.
- [x] In CI, on this PR's previous push, `Run unit tests
  (macos-latest)` restored a partial cache (`full match: false`) and
  passed with no recompile.
- [x] `hermetic_git_never_starts_background_maintenance` failed before
  the change and passes after it.
- [ ] Full `mise run` was not run.

## Notes for Reviewers

- This PR supersedes #287. #287 can't pass on its own: its
  `Cargo.lock` change makes macOS unit tests hit the recompile guard,
  and it doesn't cover the yanked serde releases.
- The build step builds at most twice, never in a loop. A second build
  that still compiled would be a genuine mismatch, and nextest's guard
  would report it as before.
- About 20 test files outside `vcs-test-support` run `git` with
  `Command::new("git")` directly, mostly under `work-cli/tests/`. They
  are exposed to the maintenance race only if they copy or scan `.git`
  right after a commit. I haven't audited them.
- `Run integration tests (macos-latest)` fails intermittently on
  design-automation's snapshot and screenshot tests: in 4 of the last 16
  completed runs, across unrelated branches, sometimes with
  `daemon-stopping` from the Playwright daemon. It predates this PR and
  needs its own investigation.
- The macOS timing test `accelerator-research::fetch_doi
  public_pool_calls_start_without_needless_waits` has needed retries.
  Its gaps were 250–500 ms against a 210 ms interval plus a 100 ms
  allowance.
