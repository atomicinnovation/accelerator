---
type: "pr-description"
id: "347"
title: "[draft-r8d055] Share the test-loopback seam through one crate"
date: "2026-12-26T22:13:47+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "draft-r8d055"
parent: "work-item:draft-r8d055"
relates_to: ["work-item:PP-1022", "work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/347"
pr_number: 347
tags: ["build-system", "ci", "release-guard", "test-loopback"]
revision: "231e66a8b34a9119e743a765fc69c7247726eed5"
repository: "accelerator"
last_updated: "2026-12-26T22:13:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [draft-r8d055] Share the test-loopback seam through one crate

## Summary

Five binaries (`cli/launcher`, `cli/jira-cli`, `cli/linear-cli`,
`cli/research-cli`, `cli/shortcut-cli`) each carried a copy of the same
test-loopback seam in `src/main.rs`: the release `compile_error!`, a
`TEST_LOOPBACK_MARKER` const and a `std::hint::black_box` read of it at the
top of `main`. This PR moves that seam into one library crate,
`cli/test-loopback-seam`, and moves the five binaries onto it without
changing what any of them does. PP-1022's test-loopback canary can then
take the seam from the same source as the shipped binaries. This PR has to
merge before PP-1022's gate-change PR.

## Changes

- **New crate `cli/test-loopback-seam`** exporting two `macro_rules!`
  macros that expand in the calling crate:
  - `declare!("<NAME>")` emits the `compile_error!` under
    `all(feature = "test-loopback", not(debug_assertions))` and the
    `TEST_LOOPBACK_MARKER` const,
    `ACCELERATOR_<NAME>_TEST_LOOPBACK_MARKER`, under the caller's own
    `test-loopback` feature.
  - `keep_marker!()` reads the marker through `std::hint::black_box`. It
    carries the one remaining copy of the comment on why the marker is
    read: stripping and LTO keep a read marker's bytes in the binary.
- **The crate's registration**, by the "Registering a library crate"
  checklist in `tasks/README.md`:
  - workspace membership, with `cli/Cargo.lock` synced;
  - inherited manifest fields and `[lints] workspace = true`;
  - role `technical-library`, with its `_EXPECTED_DECLARATIONS` row;
  - a `cli/pup.ron` rule, `test_loopback_seam_names_a_marker_only`, that
    denies `std::process`, `std::fs`, `std::net`, `reqwest` and `hyper`,
    plus its entry in the command-runner alternation;
  - a probe pair in `tests/integration/pup/test_import_rule.py`: a
    filesystem import is refused, and `use std::hint::black_box` is
    allowed;
  - an exempt entry in `tasks/public_api.py`, because the crate's whole
    surface is two macros.
- **The five binaries** each depend on the crate, call
  `test_loopback_seam::declare!` with their unchanged infix (`LAUNCHER`,
  `JIRA`, `LINEAR`, `RESEARCH`, `SHORTCUT`), and begin `main` with
  `test_loopback_seam::keep_marker!();`. Each keeps its own
  `test-loopback = []` feature. The launcher's `tracing::warn!` still reads
  `TEST_LOOPBACK_MARKER`.
- **A structural test, `tests/unit/tasks/test_test_loopback_seam.py`.** It
  reads the seamed set from `tasks/shared/dev_builds.py` and checks every
  seamed crate:
  - its `main.rs` calls `declare!` exactly once, with its own infix;
  - the first statement in `fn main` is `keep_marker!();`, with comments
    allowed before it;
  - no file in its `src/` defines a `TEST_LOOPBACK_MARKER` const or
    static.

  The test also refuses any workspace member that depends on
  `test-loopback-seam` but is outside the seamed set. It pins the three
  literals in the seam's `lib.rs` that PP-1022's fidelity check will parse.
  Fixtures in `tmp_path` show each refusal.
- **`tasks/README.md`**: point 1 of the dispatched sub-binary checklist now
  says that a seamed package depends on `test-loopback-seam`, calls
  `declare!`, starts `main` with `keep_marker!()`, and adds its infix to
  the structural test.
- **The work item** `draft-r8d055` and its review, now in progress. Its
  `derived_from` link to PP-1022's plan is dropped: that plan reaches
  `main` with PP-1022's own PR, and until then the corpus check rejects the
  reference as dangling. The body still names the plan's path.

## Context

- Work item: `meta/work/drafts/draft-r8d055-share-the-test-loopback-seam-across-the-seamed-binaries.md`
  (parent PP-1014; blocks PP-1022)
- Implements Phase 4 of PP-1022's plan,
  `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`, which lands
  with PP-1022's PR.

## Testing

- [x] Red, then green: `mise run test:unit:tasks --filter
      test_test_loopback_seam`. It failed against the copied seams and the
      missing crate, and now passes: 16 tests, covering each refusal
      fixture and the real sources.
- [x] Red, then green: `mise run test:integration:pup --filter
      test_loopback_seam_rule`. The refusal probe failed until the rule
      existed. The full pup lane passes: 158 tests.
- [x] Red, then green: `test_crate_dependencies.py` and the public-API
      coverage guard in `test_rust.py` both failed on the new member until
      it was registered.
- [x] `mise run test:integration:release-guard`, unchanged, passes its 16
      tests locally on macOS. That covers the marker surviving in each
      release binary, clean default builds, the release check refusing
      `test-loopback` for each of the five, and the launcher's build stamp.
- [x] `mise run cli:check`, `mise run deny:check`,
      `mise run lint:crate-dependencies:check` and
      `mise run public-api:check` exit 0.
- [x] `mise run fix && mise run check` exits 0.
- [x] Bare `mise run` exits 0 and leaves `cli/Cargo.lock` unchanged.
- [x] `rg '(const|static)( mut)? TEST_LOOPBACK_MARKER'` over the five
      crates' `src/` finds nothing. `rg -i 'stripping and LTO'` finds one
      match, on `keep_marker!`, and none in the five crates.
- [ ] `test:integration:release-guard` passes its 16 tests in this PR's
      `test-integration` job on both `ubuntu-latest` and `macos-latest`.
      This waits on CI and is the one acceptance criterion still open.

## Notes for Reviewers

- Both macros expand in the calling crate, so `cfg(feature =
  "test-loopback")` and the `compile_error!` are still evaluated per
  binary. The unchanged release-guard lane is the check that this holds.
- The marker const is defined by `declare!` and isn't named at the call
  site. The user accepted this, since the launcher's `tracing::warn!`
  needs the name.
- A `dead_code` warning inside an external macro's expansion is
  suppressed, so the compiler wouldn't catch a missing `keep_marker!()`.
  The structural test catches it instead.
- The structural test's reverse check is what stops a new seamed binary
  escaping the five-crate release check. PP-1022 adds its canary as the one
  exemption.
- `accelerator work update --remove` wrote `derived_from: []` instead of
  dropping the key, which the corpus validator rejects as an empty
  placeholder. The line was removed by hand.
