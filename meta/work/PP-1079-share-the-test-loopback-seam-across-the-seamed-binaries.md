---
type: "work-item"
id: "PP-1079"
external_id: "PP-1079"
aliases: ["draft-r8d055"]
title: "Share the test-loopback seam across the seamed binaries"
date: "2026-12-26T21:00:26+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
derived_from: ["plan:2026-12-26-PP-1022-redesign-release-guard"]
blocks: ["work-item:PP-1022"]
relates_to: ["work-item:PP-1022"]
tags: ["build-system", "ci", "release-guard", "test-loopback"]
last_updated: "2026-12-28T10:38:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# PP-1079: Share the test-loopback seam across the seamed binaries

**Kind**: Task
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

Five binaries (`cli/launcher`, `cli/jira-cli`, `cli/linear-cli`,
`cli/research-cli`, `cli/shortcut-cli`) each copy the same test-loopback
seam into `src/main.rs`: the release `compile_error!`, a
`TEST_LOOPBACK_MARKER` const and a `std::hint::black_box` read of it at
the top of `main`. This task moves that seam into one shared crate,
`cli/test-loopback-seam`, and the five binaries onto it, without changing
what any binary does, so that PP-1022's test-loopback canary can take the
seam from the same source as the shipped binaries.

## Context

PP-1022 redesigns `test:integration:release-guard`, whose two release
builds spend about 95% of the lane recompiling the workspace crates the
five seamed binaries depend on. The user decided on 2026-12-26 to replace
them with a tiny canary binary that carries the marker through a shared
seam crate, rather than building the shipped binaries themselves; that
design and its rationale reach `main` with PP-1022's pull request. The
canary is only a faithful stand-in if it gets the seam from the code the
shipped binaries use, which today is five copies.

PP-1022's split rule (its Requirement 1) raises each part that can merge
separately as a sibling item under PP-1014. This part merges to `main` before PP-1022's
gate-change pull request, since it changes no behaviour.

The seam's three parts carry a release-safety contract:

- the `compile_error!` under `all(feature = "test-loopback",
  not(debug_assertions))` stops `test-loopback` compiling into a release
  build, while debug test builds with the feature still compile;
- the marker, `ACCELERATOR_<NAME>_TEST_LOOPBACK_MARKER`, is what
  `_assert_no_test_loopback` (`tasks/build.py`) scans each staged release
  artefact for;
- the `black_box` read keeps the marker's bytes in a stripped, optimised
  binary, so the scan can see it.

The release check these protect is `test:integration:release-guard`'s
`cargo check --release` over the seamed set (the packages
`tasks/shared/dev_builds.py` marks `loopback_seam`, today exactly the five
crates above), which `compile_error!` must refuse for each of them; a
seamed binary outside that set would escape it.

## Requirements

1. A library crate `cli/test-loopback-seam` exporting two macros that
   expand in the calling crate: `declare!("<NAME>")`, which emits the
   `compile_error!` with its release-only gate described in Context and
   the `TEST_LOOPBACK_MARKER` const under the calling crate's own
   `test-loopback` feature; and `keep_marker!()`, which reads the marker
   through `std::hint::black_box` under that feature. The marker suffix
   `_TEST_LOOPBACK_MARKER`, the feature name `test-loopback` and the
   condition `all(feature = "test-loopback", not(debug_assertions))` are
   each written literally in `cli/test-loopback-seam/src/lib.rs`, since
   PP-1022's fidelity check parses them there.
2. The crate is registered by the "Registering a library crate"
   checklist in `tasks/README.md`: workspace membership and lockfile
   sync, inherited fields and `[lints]`, role `technical-library` with
   its row in `tests/unit/tasks/test_crate_dependencies.py`'s
   `_EXPECTED_DECLARATIONS`, a `cli/pup.ron` rule and its command-runner
   alternation entry, a probe pair in
   `tests/integration/pup/test_import_rule.py`, and an exempt entry in
   `tasks/public_api.py`.
3. Each of the five binaries depends on the crate, invokes
   `test_loopback_seam::declare!` with its marker infix (the `<NAME>`
   segment), kept exactly as today, makes
   `test_loopback_seam::keep_marker!();` the first statement in the body
   of `fn main` (comments and blank lines before it are ignored), keeps its own
   `test-loopback = []` feature, and defines no `TEST_LOOPBACK_MARKER`
   (const or static) anywhere in its `src/`. The infixes are:

   | Crate | Marker infix |
   |---|---|
   | `cli/launcher` | `LAUNCHER` |
   | `cli/jira-cli` | `JIRA` |
   | `cli/linear-cli` | `LINEAR` |
   | `cli/research-cli` | `RESEARCH` |
   | `cli/shortcut-cli` | `SHORTCUT` |

   The launcher's `tracing::warn!` keeps reading `TEST_LOOPBACK_MARKER`.
4. The explanatory comment each `main.rs` carries about why the marker is
   read (that stripping and LTO keep a read marker's bytes in the binary)
   moves once onto `keep_marker!`.
5. Point 1 of the dispatched sub-binary checklist in `tasks/README.md`
   says a seamed package depends on `test-loopback-seam`, invokes
   `declare!` and starts `main` with `keep_marker!()`.
6. A structural unit test, `tests/unit/tasks/test_test_loopback_seam.py`,
   reads the seamed set (the packages `tasks/shared/dev_builds.py` gives a
   loopback marker infix) and enforces, for each seamed crate: its `main.rs`
   invokes `test_loopback_seam::declare!` with the infix in the table
   above; `keep_marker!();` is the first statement of its `fn main`;
   no file in its `src/` defines `TEST_LOOPBACK_MARKER`. It also enforces
   that every workspace member whose `Cargo.toml` depends on the
   `test-loopback-seam` package, in any dependency table and under any
   dependency name, is in the seamed set, so a new seamed binary
   cannot escape the five-crate release check.
7. Out of scope, staying in PP-1022: the canary crate, the canary's
   exemption from requirement 6's reverse check, the fidelity check and
   the release-guard lane's rewrite.

## Acceptance Criteria

Carried from PP-1022's third acceptance criterion, for this part: the
shared seam crate is used by all five seamed binaries, with no seamed
binary's `main.rs` defining its own marker `const`.

- [x] Given the five seamed crates, when
      `rg '(const|static)( mut)? TEST_LOOPBACK_MARKER' cli/{launcher,jira-cli,linear-cli,research-cli,shortcut-cli}/src`
      runs, then it finds nothing, and each `main.rs` invokes
      `test_loopback_seam::declare!` with the infix in requirement 3's
      table.
- [x] Given `tests/unit/tasks/test_test_loopback_seam.py`, when it runs
      on fixture sources in `tmp_path`, then it fails on each of: a
      `main.rs` that defines its own marker const; a `src/` submodule
      that defines a marker static; a `main.rs` that does not invoke
      `declare!`; one that invokes it with an infix other than its own;
      a `main` that does not start with `keep_marker!()`; and a workspace
      member that depends on `test-loopback-seam` but is not in the
      seamed set. It passes on the real sources.
- [x] Given the change, when the pull request's `test-integration` job
      runs on `ubuntu-latest` and on `macos-latest`, then
      `test:integration:release-guard`, unchanged, passes its 16 tests on
      each: the marker survives in each of the five release binaries, the
      default builds are clean, the release check refuses `test-loopback`
      for each of the five, and the launcher still embeds its commit and
      build time. Satisfied by the pull request's required checks at
      merge: the merge is gated on every check passing.
- [x] Given the change, when `mise run cli:check` (inherited fields and
      `[lints]`), `mise run deny:check`, `mise run
      lint:crate-dependencies:check` (role and `_EXPECTED_DECLARATIONS`
      row), `mise run public-api:check` (exempt entry) and
      `mise run test:integration:pup` (the `pup.ron` rule, its
      command-runner alternation entry and the probe pair) run, then each
      exits 0, and `cli:check` lints the crate as a workspace member;
      `mise run` then leaves `cli/Cargo.lock` unchanged (lockfile sync).
- [x] Given `cli/test-loopback-seam/src/lib.rs`, then it contains
      `_TEST_LOOPBACK_MARKER`, `feature = "test-loopback"` and
      `all(feature = "test-loopback", not(debug_assertions))` literally,
      asserted by the structural test.
- [x] Given the change, when `rg -i 'stripping and LTO'` runs over the
      five seamed crates' `src/` and over `cli/test-loopback-seam/src`,
      then it finds no match in the former and exactly one, on
      `keep_marker!`, in the latter.
- [x] Given the change, point 1 of the dispatched sub-binary checklist in
      `tasks/README.md` names `test-loopback-seam`, `declare!` and
      `keep_marker!()`.
- [x] `mise run` exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: PP-1022, whose gate-change pull request merges only after
  this task's pull request is on `main`.
- When `/sync-work-items` promotes this draft onto a tracker key, PP-1022
  gains it in `blocked_by`, and PP-1022's documents, which reach `main`
  with its pull request, take the key.
- PP-1022's fidelity check reads `cli/test-loopback-seam/src/lib.rs` for the literal text requirement 1
  fixes; this task's structural test pins it, and PP-1022's fidelity
  tests pin it again.

## Assumptions

- The macros expanding in the calling crate keep `compile_error!` and the
  `cfg(feature = "test-loopback")` gates evaluated per crate, so the
  release refusal still fires for each binary on its own feature; the
  unchanged release-guard lane is the check that this holds.

## Technical Notes

- Implementation follows the part of PP-1022's plan that covers the seam
  crate, test first; the plan reaches `main` with PP-1022's pull request.
- A `dead_code` warning raised inside an external macro's expansion is
  suppressed, so the compiler would not catch a missing `keep_marker!()`;
  the structural test does.
- The user accepted on 2026-12-26 that the macro defines
  `TEST_LOOPBACK_MARKER` without naming it at the call site, since the
  launcher's `tracing::warn!` reads the marker by that name.
- PP-1022 names its canary package `test-loopback-canary` and adds it, by that exact name and with its own failing fixture,
  as the one exemption to requirement 6's reverse check.

## Drafting Notes

- Kind is `task`: a behaviour-preserving refactor with no user-facing
  outcome, delivered for PP-1022.
- Priority is `high`, matching PP-1022, which it blocks.
- PP-1022 also blocks PP-1021, PP-1041 and PP-1031; none of them touches
  the seam, so under the split rule none is blocked by this task.

## References

- Parent: PP-1014
- Related: PP-1022
- Plan: `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`, with
  PP-1022's design note and research, which reach `main` with PP-1022's
  pull request
