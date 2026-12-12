---
type: "pr-description"
id: "292"
title: "[PP-958] Build the debug cli binaries in one cargo build and trim compile work"
date: "2026-12-10T18:51:46+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "work-item:PP-958"
parent: "work-item:PP-958"
relates_to: ["work-item:PP-954", "work-item:PP-959", "work-item:PP-960"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/292"
pr_number: 292
tags: ["build-system", "performance", "rust", "cargo", "dev-builds", "clippy", "measurement"]
revision: "4d2ab2c9973896d5d0b4700180f3382b1b956d65"
repository: "accelerator"
last_updated: "2026-12-10T18:51:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-958] Build the debug cli binaries in one cargo build and trim compile work

## Summary

A cold `mise run` saturates the CPU. Before this change, the debug builds of
`cli/` binaries ran as up to five separate cargo invocations, and in-pytest
builds ran alongside them. Every one of them queued on
`cli/target/debug/.cargo-lock`. This PR:

1. merges the debug builds that tasks run into one `cargo build` behind one
   leaf, `build:cli:dev`;
2. lets the hooks lane use the shim that build makes, instead of calling
   cargo itself;
3. drops a redundant visualiser clippy pass;
4. adopts `debug = "line-tables-only"` for dependencies after a measured
   trial.

The result: 13 compile configurations reachable from `default`, down from
18. A cold run counts fewer units: 1883, against 1921–1929 on the base. Cold
local wall-clock is unchanged, within noise. The lock waits it removes
matter most on CI, where every integration lane shares one runner and one
`cli/target`.

## Changes

### One debug build behind one leaf

- **`tasks/shared/dev_builds.py`**: the model of every dispatched sub-binary
  (`LAUNCHER`, `SUBBINARIES`, `_LOOPBACK_SEAMED`, package naming) stays
  whole, because release-guard and the eval toolchain read it. From it,
  `_DEV_BUILT` selects `DEV_BUILD`, the seven binaries tasks run:
  - the launcher;
  - `vcs`, `work`, `corpus`, `research` and `migrate`;
  - the `accelerator-verify` shim.

  New `cargo_build_arguments`, `cargo_package_build_arguments`, `SHIM` and
  `DEV_BUILD_NAMES` replace the per-group `DEV_BUILDS`.
- **`tasks/build.py`**: `cli_dev` runs that one build and no longer takes
  `--group`.
- **`mise.toml`**:
  - The ten `build:cli:<token>:dev` leaves are deleted.
  - Every integration lane and eval that runs a debug cli binary depends on
    `build:cli:dev` alone.
  - `test:integration:entrypoint` and `test:integration:skill-invocation`
    gain that edge. They used to build the launcher in-fixture and race the
    leaves for the lock.
- **`tests/support/artefacts.py`**:
  - `build_launcher()` runs the dev build's exact command, so after the
    mise build it is a freshness check that rebuilds nothing. A narrower
    selection would re-resolve the launcher's build script and relink it.
  - `build_shim()` keeps building `-p accelerator-verify` alone. Its 2
    units already sit inside the merged build, and the full command would
    make bare `test:unit:tasks` runs compile about 500 units.
  - `claim_task_built` now refuses any binary outside `DEV_BUILD`, so a
    stale copy left by a removed leaf can't be claimed silently.
  - The unused `CLI_MANIFEST` is removed.

### The hooks lane claims its shim

- **`tests/integration/hooks/conftest.py`** (new):
  - overrides `shim_bin` with `claim_task_built("accelerator-verify")`;
  - adds a module-scoped autouse guard that fails any hooks test reaching
    `artefacts._cargo_build`.

  On CI, PP-954 measured this lane waiting 58.8 s on the lock for a build
  that was already fresh.

### One visualiser clippy pass

- **`tasks/lint/server.py`**: `lint:server:check` lints the default
  (`embed-dist`) configuration only. `lint:cli:check`'s workspace
  `--all-features` pass already lints the visualiser's `dev-frontend` arms.
  This removes about 31 check units and one cold compile from CI's
  `check-server` job.
- **`.github/workflows/main.yml`** and the `mise.toml` descriptions say
  where each arm is now linted.

### Lighter debug info for dependencies

- **`cli/Cargo.toml`**: `[profile.dev.package."*"] debug = "line-tables-only"`.
  - Backtraces keep file and line, and workspace crates keep full debug
    info.
  - What's lost: inspecting locals and arguments in a debugger inside
    non-generic dependency code.
  - `[profile.release]` and the `minisign-verify` override are untouched.
- Adopted under a rule written into the work item before any measurement.
  Every targeted cold build with the setting had to use fewer CPU seconds
  than every one without, and the full run's median could not rise more
  than 2%. It met both conditions:
  - The worst build with the setting used 203.91 CPU s, against the best
    without at 213.10.
  - The with median was 449.3 s, under a ceiling of 488.0 s.
- `cli/target/debug` shrank from 9.2G to 8.6G, and the launcher from 78.7 MB
  to 74.2 MB.

### Tests

- **`test_dev_builds.py`**:
  - pins `DEV_BUILD`'s exact binaries and arguments, and that the command
    string and argument tuple are one build;
  - pins the shim's package-only selection;
  - checks that no member enables a feature on `minisign-verify`, which is
    what keeps the shim's units inside the merged build.
- **`test_artefacts.py`** (new): `build_launcher()` hands cargo the mise dev
  build's arguments, `build_shim()` hands it the shim alone, and a claim
  outside the dev build fails. The process boundary is stubbed, so no cargo
  runs.
- **`test_eval_toolchain.py`**: every debug binary the eval toolchain names
  is one the dev build makes.
- **`test_mise.py`**: every lane and eval in `_LANES_RUNNING_DEV_BINARIES` /
  `_EVALS_RUNNING_DEV_BINARIES` depends on `build:cli:dev` alone, and it is
  the only cli dev leaf.
- **`test_lint.py`**: one default-feature visualiser pass, and the workspace
  pass keeps `--workspace --all-features` with no exclusion.
- **`test_cargo_profiles.py`**: pins the debug-info setting.
- **`test_registration_docs.py`**: the sub-binary checklist names
  `_DEV_BUILT`.

### Documentation and records

- **`tasks/README.md`**: "Debug builds for the test lanes" is rewritten. The
  sub-binary checklist's point 1 now says: add the token to `_DEV_BUILT` if
  a lane or eval runs the binary.
- **`meta/measurements/`**: five cold records, all on base 1.24.0-pre.121
  (`31a46005`):
  - the before record;
  - the base timing record;
  - the trial's "without" and "with" records;
  - the after record.
- **`meta/work/PP-958-…`**: amended requirements and criteria, plus Drafting
  Notes holding the decision rule, the trial's figures and the verification
  results.
- **`meta/plans/…` and `meta/validations/…`**: the plan with its decision log
  (D1–D9), and the validation report.

## Context

- Work item: `meta/work/PP-958-cut-rust-compile-cost.md`
- Plan: `meta/plans/2026-12-06-PP-958-cut-rust-compile-cost.md`
- Research: `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`
- Validation: `meta/validations/2026-12-06-PP-958-cut-rust-compile-cost-validation.md`

### Why the lanes finish later, though nothing got slower

In a full local run the hooks lane fell from 57.5 s to 4.5 s, yet it ends
later: around 353–439 s instead of 148–171 s. The compile work it used to do
inside its own duration now happens in `build:cli:dev`, which every
dependent lane waits for (85–146 s). After that, the lanes queue for one of
mise's 8 job slots. The work has moved, not grown. Whole-run wall-clock is
the honest measure, and it didn't change: base 446.6 s against tip 449.8 s,
"within noise".

### Why unit totals vary between runs

Runs of one record differ by up to 14 units. mise tasks that share
`cli/target` race for shared packages (`build:server:dev` against
`build:cli:dev`, the two clippy passes, the two visualiser test lanes), and
cargo prints one `Compiling` line per package per invocation. So the
criterion compares the after run with every base run, not with a single
figure.

## Testing

- [x] `mise run` (the bare default) exits 0 at the branch tip, and the
  formatters and safe fixes change nothing. Counts include:
  - `test:unit:tasks`: 6167 passed;
  - `test:unit:cli`: 8848 passed;
  - `test:unit:frontend`: 2697 passed;
  - `test:integration:entrypoint`: 79;
  - `test:integration:skill-invocation`: 158;
  - `test:integration:hooks`: 30;
  - `test:integration:eval-fixtures`: 192;
  - `test:integration:conformance`: 32;
  - `test:integration:release-guard`: 16.
- [x] Each new test that pins changed behaviour failed before its change
  and passes after it. The tests that pin behaviour already in place are
  characterisation tests and passed throughout.
- [x] The collected test IDs lose only the 50 the plan removes on purpose.
  Every non-pytest lane runs at least as many tests as on the base.
- [x] After `mise run build:cli:dev`, the entrypoint test that calls both
  `build_launcher()` and `build_shim()` leaves the mtimes of
  `cli/target/debug/accelerator` and `accelerator-verify` unchanged, so
  neither rebuilds anything.
- [x] A deliberate clippy finding under `#[cfg(feature = "dev-frontend")]`
  is reported by `mise run cli:check` and not by `mise run server:check`.
- [x] Unit graph (`cargo +nightly-2026-01-22 --unit-graph`): the dev build
  holds 503 distinct units. `-p accelerator-verify` holds 2, none outside
  it.
- [x] PP-959's no-recompile checks still pass:
  - no visualiser fingerprint is dirtied under `dist/`;
  - a commit in the main jj workspace dirties no debug `accelerator`
    fingerprint through `.git/HEAD` or `VERGEN_`;
  - a release build does name `.git/HEAD`, as the positive control.
- [ ] CI's `Run integration tests` step duration, on both OS legs, compared
  across a few runs before and after merge. This is where the removed lock
  waits should show.

## Notes for Reviewers

- **Removed tasks.** The `build:cli:<token>:dev` leaves are gone. Use
  `mise run build:cli:dev`. The collaboration, design, linear, jira and
  shortcut debug binaries are no longer built for tests: no task ran them,
  and building them would add about 41 units. Stale copies may linger in
  existing `cli/target/debug` directories; `claim_task_built` refuses those
  names.
- **The hooks lane no longer runs standalone** under a bare `uv run pytest`
  on a tree where `build:cli:dev` hasn't run. Its claims time out with
  "not built". Entrypoint and skill-invocation keep their in-fixture builds,
  so they still run standalone.
- **The shim subset is an invariant.** `build_shim()`'s `-p` selection
  stays inside the merged build only while no workspace member enables a
  feature on `minisign-verify`. `test_dev_builds.py` pins that.
- **Unguarded direct reads.** Four integration suites read
  `cli/target/debug/<bin>` directly rather than claiming, so the claim
  refusal doesn't cover them:
  - `test_profile_invocations.py`;
  - `test_lexer_differential.py`;
  - `test_work_skill_eval_contract.py`;
  - `test_research_guard_registration.py`.

  Every name they read is in `DEV_BUILD`. Moving them onto
  `claim_task_built` is a possible follow-up.
- **Measurement base.** The records measure base `31a46005`; `main` has
  moved on since. Their comparisons hold within that base.
