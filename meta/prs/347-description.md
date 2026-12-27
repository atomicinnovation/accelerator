---
type: "pr-description"
id: "347"
title: "[draft-r8d055] Share the test-loopback seam through one crate"
date: "2026-12-26T22:13:47+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1079"
parent: "work-item:PP-1079"
relates_to: ["work-item:PP-1022", "work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/347"
pr_number: 347
tags: ["build-system", "ci", "release-guard", "test-loopback"]
revision: "231e66a8b34a9119e743a765fc69c7247726eed5"
repository: "accelerator"
last_updated: "2026-12-26T23:45:00+00:00"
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
  - `keep_marker!()` reads the marker through `::std::hint::black_box`. It
    carries the one remaining copy of the comment on why the marker is
    read: stripping and LTO keep a read marker's bytes in the binary.
  - Both macros name `::core::concat!` and `::std::hint::black_box` by
    absolute path, so a caller's own names can't change the expansion. The
    crate opens with a `//!` summary and carries no Cargo `description`,
    which in `cli/` marks a dispatched binary.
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
- **Each seamed binary's marker infix lives on the `DevBinary` model.**
  `tasks/shared/dev_builds.py` replaces the `loopback_seam` flag with
  `loopback_marker_infix`, from which `loopback_seam` is derived, and
  `_LOOPBACK_SEAMED` with `_LOOPBACK_MARKER_INFIXES`, keyed by dispatch
  token like its neighbours. The seamed set and each infix now have one
  home, which PP-1022's canary can read too.
- **The five binaries** each depend on the crate, call
  `test_loopback_seam::declare!` with their unchanged infix (`LAUNCHER`,
  `JIRA`, `LINEAR`, `RESEARCH`, `SHORTCUT`), and begin `main` with
  `test_loopback_seam::keep_marker!();`. Each keeps its own
  `test-loopback = []` feature. The launcher's `tracing::warn!` still reads
  `TEST_LOOPBACK_MARKER`.
- **A structural test, `tests/unit/tasks/test_test_loopback_seam.py`.** It
  reads the seamed set and each infix from `tasks/shared/dev_builds.py`
  and checks every seamed crate:
  - it is a workspace member with a `src/main.rs`;
  - its `main.rs` calls `declare!` exactly once, at the top level, with its
    own infix; a commented-out call doesn't count;
  - the first statement in the top-level `fn main` is `keep_marker!();`,
    with comments allowed before it; a `fn main` in a doc example is
    ignored;
  - no file in its `src/` defines a `TEST_LOOPBACK_MARKER` const or
    static.

  The test also refuses any workspace member outside the seamed set that
  depends on the `test-loopback-seam` package. It matches on the resolved
  package name, so a renamed dependency
  (`seam = { package = "test-loopback-seam", ... }`) or one inherited from
  `[workspace.dependencies]` is caught. It looks in `[dependencies]`,
  `[dev-dependencies]` and `[build-dependencies]`, and in each
  `[target.*]` table. It pins the seam's `lib.rs` literals that PP-1022's
  fidelity check will parse: `_TEST_LOOPBACK_MARKER` once, the
  release-only `#[cfg(all(feature = "test-loopback",
  not(debug_assertions)))]` once, and `#[cfg(feature = "test-loopback")]`
  twice, once gating the marker const and once gating its read. Fixtures
  in `tmp_path` show each refusal, including one for each dependency table
  and for renamed and inherited dependencies.
- **`tasks/README.md`**: point 1 of the dispatched sub-binary checklist now
  says that a seamed package maps its token to its infix in
  `_LOOPBACK_MARKER_INFIXES`, depends on `test-loopback-seam`, calls
  `declare!` and starts `main` with `keep_marker!()`. The section on the
  test-loopback release guard now says the guard and marker come from
  `declare!` in `cli/test-loopback-seam`.
- **The work item** `draft-r8d055` (promoted to PP-1079 on 2026-12-27)
  and its review, now in progress. Its `derived_from` link to PP-1022's
  plan is dropped: that plan reaches `main` with PP-1022's own PR, and
  until then the corpus check rejects the reference as dangling. The
  body no longer names paths that aren't on `main` yet: PP-1022's plan,
  design note and research are described as landing with PP-1022's PR,
  and the two decisions the item cited from the design note are stated
  in the item itself.

## Context

- Work item: `meta/work/PP-1079-share-the-test-loopback-seam-across-the-seamed-binaries.md`
  (draft `draft-r8d055` when this PR merged, promoted on 2026-12-27;
  parent PP-1014; blocks PP-1022)
- Implements the seam-crate part of PP-1022's plan, which lands with
  PP-1022's PR.

## Testing

- [x] Red, then green: `mise run test:unit:tasks --filter
      test_test_loopback_seam`. It failed against the copied seams and the
      missing crate, and now passes: 29 tests, covering each refusal
      fixture and the real sources. The review's fixtures (renamed,
      inherited and per-table dependencies, a duplicate or commented-out
      `declare!`, a doc-example `fn main`, a missing member or `main.rs`,
      and each gate in the release contract) were each run against the
      previous logic first and failed there, apart from the duplicate
      `declare!`, which the previous logic already refused.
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
- The pup rule restricts the crate's imports, but the macro bodies expand
  in each caller, so pup can't see what they expand to. The crate is two
  short macros pinned by the structural test. A text scan of `lib.rs` for
  the rule's denied paths would be a second copy of the rule's list, so
  this PR doesn't add one.
- `accelerator work update --remove` wrote `derived_from: []` instead of
  dropping the key, which the corpus validator rejects as an empty
  placeholder. The line was removed by hand.
