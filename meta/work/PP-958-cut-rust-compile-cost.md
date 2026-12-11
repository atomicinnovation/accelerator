---
type: "work-item"
id: "PP-958"
title: "Cut Rust compile cost"
date: "2026-10-28T16:18:46+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "task"
priority: "medium"
parent: "work-item:PP-953"
blocks: ["work-item:PP-962"]
relates_to: ["work-item:PP-954", "work-item:PP-959", "work-item:PP-960"]
source: "codebase-research:2026-10-28-full-build-duration-contention-and-slowness"
tags: ["build-system", "performance", "rust"]
last_updated: "2026-12-10T20:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
external_id: "PP-958"
aliases: ["0366"]
---

# PP-958: Cut Rust compile cost

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

A cold `mise run` saturates the CPU. Its Rust work runs in many compile
configurations that share `cli/target/debug` and cannot share artefacts
across configurations. Merging the debug builds into one `cargo build`
cuts cargo invocations and waits on the target lock. Dropping a redundant
clippy pass removes duplicate check units. Trialling lighter debug info may
shorten links and hashing.

## Context

The source research counted 15 compile configurations. A configuration is a
combination of toolchain, target directory, profile, mode, wrapper, package
or binary selection and features. Recounted at `26acd815`, there are 18:
- six stable debug builds: one per `--bin` root reachable from `default`
  (launcher, vcs, work, corpus, research), plus the shim built inside
  pytest;
- the visualiser dev build and two visualiser test configurations;
- three clippy check configurations;
- nightly rustdoc for 17 roots, and the nightly pup-driver check;
- a thin-LTO release build of the fixture-size bins;
- the release-guard lane's release build and release check, in
  `cli/target/release-guard`;
- the instrumented coverage build.

The research said each `--bin` root gets its own feature closure. Cargo's
unit graph shows otherwise:
- The dev builds pass `--bin` without `-p`, and `cli/Cargo.toml` sets no
  `default-members`. Every call therefore selects all 48 members and
  resolves features across all of them.
- The six debug roots hold 1,948 units between them but only 502 distinct
  ones. `kernel` is one unit across all of them.
- The extra `kernel` and `syn` artefacts in `cli/target/debug/deps` come from
  other configurations sharing that directory: clippy check units, the
  visualiser's own resolve, test resolves and nightly checks.

Duplicate units come only from calls that narrow the selection with `-p` or
a member's `--manifest-path`. Those are the visualiser's build, test and
clippy passes, the shim's `-p accelerator-verify` and `public-api:check`'s
per-crate calls.

The merge therefore leaves the compile units roughly where they are: one
build of the binaries tasks consume gives 501 distinct units. What it
removes is invocations. In the research's cold run, 33 cargo invocations
shared `cli/target/debug/.cargo-lock` and tasks waited about 440
task-seconds on it. On CI, the hooks smoke test waited 58.8 s while
`build_shim()` queued on that lock. A merge that also built the five
binaries no task consumes would add about 41 units.

Among the clippy passes, the visualiser `--all-features` pass lints nothing
the workspace `--all-features` pass does not. The visualiser keeps its own
`[lints.clippy]` table in either invocation. Dropping that pass removes about
31 distinct check units.

The CPU was saturated, so the lever is less work and less queueing, not more
parallelism. Separate target directories would remove the lock waits but
compile the shared dependency graph yet again.

Debug binaries are large; the launcher is 76 MB. Lighter debug info for
dependencies could shorten links and hashing, but that has not been measured.

## Requirements

1. Build the stable debug `cli/` binaries that tasks consume in one
   `cargo build` with one feature set:
   - the binaries: the launcher, `accelerator-vcs`, `accelerator-work`,
     `accelerator-corpus`, `accelerator-research`, `accelerator-migrate` and
     the `accelerator-verify` shim;
   - every seamed binary keeps its `test-loopback` feature;
   - the dev build leaves for binaries no task consumes are removed;
   - the visualiser keeps its separate `dev-frontend` build.
2. Make `build_launcher()` run that same cargo command, so after the mise
   build it is a no-op freshness check, while a bare `uv run pytest` still
   builds what it needs. `build_shim()` keeps its `-p accelerator-verify`
   selection, whose units the merged build already holds; behind the
   `build:cli:dev` edge it is a freshness check too.
3. Drop the visualiser's `--all-features` clippy pass, which the workspace
   clippy pass already covers. Keep the default-feature visualiser pass,
   the only one that lints code compiled out under `dev-frontend`.
4. Trial `debug = "line-tables-only"` for dependencies through
   `[profile.dev.package."*"]`. Measure cold build time, link time and binary
   size, and adopt it only if it measurably helps.
5. Every test, lint and check that runs today still runs and passes.

## Acceptance Criteria

- [ ] Given a cold `measure:build --runs 3` record of the base and a cold
      `--runs 1` record after this change, on the same base commit, then the
      after run's total of `Compiling`, `Checking` and `Documenting` units is
      lower than every base run's. Totals vary between runs by up to about
      15, because mise tasks sharing `cli/target` race for shared packages
      and cargo prints one line per package per invocation. Each record is
      taken after `pup:check`'s own `cli/.pup` target, which cold mode keeps,
      has been built for the measured tree.
- [ ] Given the tasks reachable from `default`, when their cargo invocations
      are grouped into compile configurations as defined in Context, then
      there are fewer than at the before commit: 18 at `26acd815`, of which
      Requirements 1 and 3 remove five, leaving 13. The shim's `-p`
      selection stays a configuration of its own.
- [ ] Given the tasks reachable from `default`, then the stable debug
      `cargo build`s of `cli/` binaries other than the visualiser and the
      in-pytest shim, in-pytest launcher builds included, all run one
      command; the in-pytest shim's selection holds no unit outside that
      command's.
- [ ] Given six interleaved cold `cargo build`s of the dev build, three with
      the debug-info setting and three without, and cold
      `measure:build --runs 3` records with and without it on the same base
      and host, when they are compared, then the setting is adopted only if
      every targeted build with it uses fewer CPU seconds than every
      targeted build without, and the with record's median wall-clock is no
      more than 2% above the without record's slowest run. Both records are
      kept under `meta/measurements/`.
- [ ] Given `mise run` at the before and after commits on the same base, then
      both exit 0, and every test lane runs at least as many tests after as
      before.
- [ ] Given each feature set below, then its named test still runs and passes
      after the change:
  - `test-loopback` on `jira-cli`, `linear-cli` and `shortcut-cli`: the
    `#![cfg(feature = "test-loopback")]` flow tests in each crate's `tests/`,
    such as `tests/flow_seam.rs`.
  - `test-loopback` on `research-cli`: `test:integration:research`, which runs
    the `accelerator-research` binary built with
    `accelerator-research/test-loopback`.
  - `test-loopback` on the launcher: `mod test_release` in
    `cli/launcher/src/main.rs`, in `test:unit:cli`, and
    `test_a_relocated_root_keeps_only_the_current_versions_footprint` in
    `tests/integration/entrypoint/test_accelerator_entrypoint.py`, which runs
    a `build_launcher()` binary.
  - `test-support` on `config` and `store`: the tests using their
    `test-support` helpers, such as `cli/config/tests/consent.rs` and
    `cli/migrate-cli/tests/migration_0012.rs`.
  - `dev-frontend`: `visualiser/server/tests/spa_serving.rs`.
  - `embed-dist` (default): `embed_tests` and `shipped_frontend_tests` in
    `visualiser/server/src/assets.rs`.
  - `--all-features`: the workspace clippy pass and `test:unit:cli`.
- [ ] Given PP-959's visualiser and launcher no-recompile criteria, when they
      are re-run against the compile configurations this change leaves, then
      they still pass.

## Open Questions

- Answered: losing debugger detail in dependencies is acceptable if the
  debug-info trial pays off. Panics and backtraces keep file and line for
  dependency frames, and workspace crates keep full debug info; what is lost
  is inspecting locals and arguments in a debugger inside non-generic
  dependency code. The trial's decision rule decides adoption.

## Dependencies

- Builds on PP-954, which has landed:
  - Merging the debug builds must keep `test:integration:hooks`'s launcher
    and `accelerator-vcs` builds working.
  - The shim keeps PP-954's `minisign-verify` override.
  - The debug-info trial changes the launcher size that PP-954's speed ratios
    measure against.
- Measured with PP-960's cold cache state:
  - The cold run is `mise run measure:build -- --cache-state cold`.
  - No cold record has been kept, so the before record is taken here.
  - Its warm no-op baseline is recorded at
    `meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`.
- Concurrent: other work merged to `main` changes the compile units this
  item counts. The before and after records are taken on the same base, so
  such merges fall on both sides. If the branch is rebased between the two
  records, retake the before record on the new base.
- PP-959 has landed, so this item re-checks its no-recompile criteria; see
  Acceptance Criteria.
- Blocks: 0370 (PP-962), whose condition records must measure the build
  after this change.

## Assumptions

- Cold and incremental compile cost matters even though warm no-op runs are
  dominated by tests. The research measured incremental Rust work at about
  20 s on top of the test floor.

## Technical Notes

**The debug builds today**
- One cargo build per binary group is defined at
  `tasks/shared/dev_builds.py:55-78`.
  - `cargo_build_command` already accepts many binaries.
  - The registry is `DISPATCHED_SUBBINARIES` in `tasks/shared/paths.py:35-47`.
- Only the launcher, vcs, work, corpus, research and migrate dev leaves have
  consumers; migrate is consumed only by the `eval:*` tasks. The
  collaboration, design, linear, jira and shortcut leaves exist only because
  `test_every_dev_build_has_a_leaf_running_it` requires one leaf per group.
- `_CLI_DEV_BUILDS` and `_EVAL_CLI_DEV_BUILDS` in
  `tests/unit/tasks/test_mise.py` pin each lane to its minimal set of build
  tasks. So do the leaf tests at `:226-242` and `test_dev_builds.py:35-39`.
  Merging the builds replaces those sets with one shared edge. Sub-binary
  checklist point 1 in `tasks/README.md` changes with them.
- No lane needs a per-binary debug build. The overwrite hazard in
  `tasks/README.md` applies only to one `target/debug/<bin>` built with
  different features, and every binary already has one feature set in debug.
  Only the visualiser needs a different set.

**The in-pytest builds**
- They are at `tests/support/artefacts.py:68-107`.
- `build_launcher()` already runs the same arguments as `build:cli:dev`.
- `build_shim()` runs `-p accelerator-verify`, which no mise task matches.
  - Suites behind the `build:cli:dev` edge find the shim fresh. The unit
    and integration tasks suites, which have no edge, still build it.
  - The hooks lane claims the mise-built shim and builds nothing.
  - `shim_bin` in `tests/integration/support/installation_fixtures.py` is
    the single switch point.
- The merged build's selection changes the launcher's build-script chain:
  vergen, time and 9 other units. A narrower in-pytest selection would
  rebuild them and relink the launcher, so both sides must run the same
  selection.

**What the measurement sees**
- `measure:build` counts only cargo output that appears under a mise
  `[task]` prefix.
- It does not see:
  - `build_launcher()` and `build_shim()`, which run with `--quiet` and
    captured output;
  - the release-guard lane's builds, about 1,038 units, which pytest
    captures.
- Moving the shim build into the mise build adds its units to the counted
  total.

**Clippy and features**
- The two visualiser clippy passes are at `tasks/lint/server.py:15-18`, and
  the workspace pass at `tasks/lint/cli.py:5-8`.
- `test-loopback` is declared by five packages: the launcher, `jira-cli`,
  `linear-cli`, `shortcut-cli` and `research-cli`. `tasks/README.md:550`
  lists four, omitting `shortcut`.
- `flow_seam.rs`'s
  `a_loopback_override_is_refused_without_the_test_feature` in jira, linear
  and shortcut is `cfg(not(feature = "test-loopback"))`. It compiles out
  under `test:unit:cli`'s `--all-features` and runs in no lane today, so
  Requirement 5 does not cover it.

**Profiles and debug info**
- Profile overrides are at `cli/Cargo.toml:298-305`: release, plus the dev
  `minisign-verify` override.
- A named package beats `"*"`, so the trial composes with that override.
- No new line may start with `minisign-verify` (the shim drift marker), and
  no `[profile.release]` comment may name both `panic` and `abort`.
- Dev-profile pins go in `tests/unit/tasks/test_cargo_profiles.py`.
- Do not override `debug-assertions`: PP-959's `development_build` gate in
  `cli/launcher/tests/version.rs` assumes it.
- On macOS the dev profile defaults to `split-debuginfo = "unpacked"`, so
  the linker does not copy debug info; the debug-info trial's link-time gain
  is likely larger on Linux.

**Comparing records**
- Comparing the before and after cold records:
  `mise run measure:compare-builds -- <before> <after>`. Its unit-totals lines
  carry the counts, and its wall-clock line carries the median change.
- It does not check that both records share a base commit.
- The unit graph method in the 2026-12-06 research counts distinct units
  without compiling, so it can check a selection before a cold run.

## Drafting Notes

- Grouped B2 and B5, agreed in conversation. The B5 spike becomes a measured
  trial step within this task rather than a separate spike.
- The research gives no numeric target for fewer configurations or units.
  "Fewer than the recorded baseline" is the measurable form available.
- Requirement 2 changed from dropping the in-pytest builds to sharing the
  mise build's command, because `build_launcher()` exists so suites run
  standalone under bare pytest.
- The feature list now includes `test-support`; `--all-features` is treated
  as a combination rather than a feature. The vendored
  `include-flate-compress` defaults are out of scope, since no lane toggles
  them.
- PP-954 moved from `blocked_by` to `relates_to` once it landed, and PP-960
  was added to `relates_to` as the measurement dependency.
- The debug-info trial compares records from one host; which host is not
  fixed here.

Revised 2026-12-06 after codebase research
(`meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`).

**Decisions:**
- The build merge is kept for fewer invocations and lock waits. Its scope is
  narrowed to the binaries tasks consume, because building every binary adds
  about 41 units.
- The configuration definition stays the research's own, recounted at 18.
  It counts invocation shapes, not duplicated work, which the units
  criterion carries.
- "Align the clippy feature sets" became dropping the visualiser
  `--all-features` pass. That is the only alignment that loses no lint
  coverage.
- A criterion that every in-scope debug build runs one command was added,
  since neither the units nor the configuration count shows contention.

- The shim keeps its `-p accelerator-verify` selection. Its two units are
  already in the merged build, and the full command would make
  `test:unit:tasks` compile the whole dev build for a 2-unit binary.

**Corrections and answers:**
- The second open question is answered: no lane builds a cli binary on its
  own. The shipped release is one `cargo zigbuild --release` over the whole
  workspace, so a unified debug build matches how release builds them, and a
  missing feature declaration surfaces in neither.
- The feature-test list is corrected:
  - `-p accelerator-research --features test-loopback` belongs to
    `arxiv_queue_stress`, not `test:integration:research`.
  - `path_normalisation_tests` runs in both feature modes.
  - The `consent.rs` items are helpers.
  - The launcher test is named.

**Debug-info trial decision rule** (recorded before any trial record was
taken):
- Adopt `[profile.dev.package."*"] debug = "line-tables-only"` only when
  both hold:
  - every one of three targeted cold builds of the dev build with the
    setting uses fewer user + system CPU seconds than every one of three
    without it, the six interleaved without, with, without, with, without,
    with. With no real effect that happens by chance 1 time in 20. CPU
    seconds decide it, because the full `mise run` saturates the CPU, so
    work saved, not a lone build's critical path, is what carries over;
  - the "with" `measure:build --runs 3` cold record's median wall-clock is
    no more than 2% above the "without" record's slowest run.
- Any other result reverts the setting. Both records are kept either way.

**Debug-info trial outcome: adopted.** All three records were taken back to
back on 2026-12-10, in this workspace, on base `zqmsykks` (`9a0a13a2`),
main `31a46005` (1.24.0-pre.121), with IntelliJ closed:
- base timing record:
  `build_2026-12-10T161100Z_engywook_cold_devtools.json`, at `9a0a13a2`.
  None of its three runs lost the launcher race: `build:cli:dev` compiled
  36, 36 and 371 units.
- "without" record:
  `build_2026-12-10T163440Z_engywook_cold_devtools.json`, at the tip of the
  structural changes;
- "with" record:
  `build_2026-12-10T170318Z_engywook_cold_devtools.json`, at the setting's
  commit.

Targeted cold builds of the dev build, user + system CPU seconds (wall):

| Order | Without | With |
|---|---|---|
| 1 | 229.49 (21.76) | 202.16 (19.09) |
| 2 | 213.10 (20.71) | 203.54 (19.96) |
| 3 | 213.14 (20.50) | 203.91 (19.14) |

- Every build with the setting used fewer CPU seconds than every build
  without it: the slowest with, 203.91, against the fastest without,
  213.10.
- Full runs: "without" 448.1, 449.8 and 478.5 s; "with" 473.3, 449.3 and
  431.9 s. The with median, 449.3 s, is under the ceiling of 2% above the
  without slowest, 488.0 s. `compare-builds` calls the change "within
  noise".
- The with record's first run also rebuilt `pup:check`'s own
  `cli/.pup` target (127 compiled, 354 checked), which cold mode does not
  delete, after the `Cargo.toml` change. That run counted against the
  setting.
- `cli/target/debug`: 9.2G without, 8.6G with.
- Launcher: 78,653,328 bytes without, 74,236,352 with. PP-954's speed
  ratios were measured against 76 MB.
- Launcher incremental rebuild, the `accelerator` bin unit after touching
  `cli/launcher/src/main.rs`: 0.54 s without, 0.49 s with.

**Unit baseline.** The Phase 1 before record,
`build_2026-12-10T155755Z_engywook_cold_devtools.json`, counted 2041 units.
About 112 of them were `pup:check` rebuilding its own `cli/.pup` target,
which cold mode keeps, for the first time after the rebase onto 1.24.0-pre.121
(18 compiled and 142 checked, against 2 and 46 in every later run). The
base timing record, whose runs count 1929, 1929 and 1921, is the unit
baseline instead. The Phase 1 record keeps supplying the test counts and the
collected test IDs. Runs of one record differ by up to 14: the "without"
record's runs moved shared packages between `build:server:dev` and
`build:cli:dev`, between `lint:server:check` and `lint:cli:check`, and
between the two visualiser test lanes, so the 2-unit shim-race tolerance
was too tight.

**Verification, 2026-12-10.**
- Units: the after record,
  `build_2026-12-10T173440Z_engywook_cold_devtools.json`, counted 1883
  (1286 compiling, 580 checking, 17 documenting), against 1929, 1929 and
  1921 in the base timing record. `build:cli:dev` printed 298 lines, against
  306 summed over the five racing leaves in the Phase 1 record.
- Wall-clock, base timing against "without": 446.6 s to 449.8 s, +3.2 s,
  "within noise". After record: 441.4 s.
- Lane durations, base timing against "without": hooks 57.5 to 4.5 s,
  entrypoint 77.2 to 88.0 s, skill-invocation 66.7 to 55.1 s, evals 4.7 to
  2.0 s. The lanes finish later, not slower:
  - On the base, entrypoint and skill-invocation started at 11 to 19 s and
    built the launcher themselves; their runs ended by 81 to 90 s. Hooks and
    evals ended by 148 to 171 s.
  - On the tip, every lane waits for `build:cli:dev`, which ended at 115, 85
    and 146 s, then queues for one of mise's 8 job slots. The four lanes
    ended at 353 to 384 s, 156 to 171 s and 400 to 439 s in the three runs.
  - The debug-build leaves spanned 59 to 64 s on the base. `build:cli:dev`
    took 85 to 146 s on the tip, because it now builds all seven binaries
    and races `build:server:dev` for shared packages.
- Lock waits under mise prefixes: on the base, the five leaves waited 150
  to 180 s between them in each run; on the tip `build:cli:dev` waited 0.6
  to 46 s. `public-api:check`, `lint:server:check` and the visualiser test
  lanes still wait the longest on both.
- Compile configurations reachable from `default`: 13, against 18. D, the
  merged debug build from `build:cli:dev` and `build_launcher()`; D', the
  shim's `-p` selection; V1 to V3; C2 and C3; I1; N1 and N2; R1 to R3.
- Unit graph, `cargo +nightly-2026-01-22 --unit-graph`: the dev build holds
  503 distinct units; `-p accelerator-verify` holds 2, none outside it.
  `build_launcher()` passes the dev build's arguments exactly.
- Tests: every non-pytest lane ran as many tests as in the Phase 1 record.
  The collected test IDs lost only the 50 the plan removes; 44 new tests
  and five build-record parameters were added.
- PP-959: no fingerprint for `accelerator-visualiser` was dirty outside
  `pup:check`'s lane; the debug launcher reports an unknown commit and
  build time.
- PP-959's launcher check: after a `mise run` in the build-system
  workspace, a commit in the main workspace moved `.git/HEAD`. The next
  `mise run` with fingerprint logging compiled nothing in `build:cli:dev`
  and named neither `.git/HEAD` nor a `VERGEN_` variable; the only dirty
  `accelerator` lines were `pup:check`'s own. A release build of the
  launcher, fresh before the commit, named the main workspace's
  `.git/HEAD` as stale after it. The commit was then abandoned.

## References

- Source: `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Research: `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`
- Parent: PP-953
- Related: PP-954, PP-959, PP-960
