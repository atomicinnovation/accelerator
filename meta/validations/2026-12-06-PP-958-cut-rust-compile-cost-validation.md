---
type: "plan-validation"
id: "2026-12-06-PP-958-cut-rust-compile-cost-validation"
title: "Validation Report: Cut Rust Compile Cost Implementation Plan"
date: "2026-12-10T18:25:58+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-06-PP-958-cut-rust-compile-cost"
tags: ["build-system", "performance", "rust", "cargo", "dev-builds", "clippy", "measurement"]
last_updated: "2026-12-10T18:25:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Cut Rust Compile Cost Implementation Plan

Validated at `511ad595` ("Record PP-959's launcher check against PP-958's
dev build"), on base `9a0a13a2` (main `31a46005`, 1.24.0-pre.121).

### Implementation Status

✓ Phase 1: Take the before record - Fully implemented (retaken after the
  rebase; superseded as the unit baseline, as recorded)
✓ Phase 2: Drop the visualiser `--all-features` clippy pass - Fully
  implemented
✓ Phase 3: Merge the debug builds into one `build:cli:dev` - Fully
  implemented
✓ Phase 4: Let the hooks lane claim the mise-built shim - Fully implemented
✓ Phase 5: Trial lighter debug info for dependencies - Fully implemented;
  setting adopted per the rule
✓ Phase 6: Verify the end state - Fully implemented

### Automated Verification Results

✓ `mise run` (bare default) exits 0 at `511ad595`. The formatters and safe
  fixes changed nothing, and the working copy stayed empty.
✓ This covers `check`, `test:unit:tasks`, every integration lane named in
  Phases 3–4, `test:unit:cli`, `test:unit:visualiser` and `lint:cli:check`.
✓ All five kept records parse, carry `cache_state: cold`, and have
  `contains_failure: false` and `exit_status: 0` on every run.

### Code Review Findings

#### Matches Plan:

- `tasks/lint/server.py` runs one default-feature clippy pass, and the `fix`
  docstring points at `cli:check`. `test_lint.py` pins both passes.
- `tasks/shared/dev_builds.py` keeps the whole model (`LAUNCHER`,
  `SUBBINARIES`, `_LOOPBACK_SEAMED`, package naming) and selects
  `DEV_BUILD` through `_DEV_BUILT`. It adds `SHIM`, `DEV_BUILD_NAMES`,
  `cargo_build_arguments` and `cargo_package_build_arguments`.
- `tasks/build.py`'s `cli_dev` runs the one build with no `--group`.
- `mise.toml` has a single `build:cli:dev` leaf. Every lane and eval in
  `_LANES_RUNNING_DEV_BINARIES` / `_EVALS_RUNNING_DEV_BINARIES` depends on it
  alone, entrypoint and skill-invocation included.
- `tests/support/artefacts.py`:
  - `build_launcher()` runs `cargo_build_arguments(DEV_BUILD)`;
  - `build_shim()` runs `-p accelerator-verify`;
  - `claim_task_built` refuses names outside `DEV_BUILD_NAMES`;
  - `CLI_MANIFEST` is gone.
- `tests/integration/hooks/conftest.py` refuses `_cargo_build` for each
  module and overrides `shim_bin` with a claim.
- `cli/Cargo.toml` carries `[profile.dev.package."*"] debug =
  "line-tables-only"`, pinned by `test_cargo_profiles.py`. The release
  profile and the `minisign-verify` override are untouched.
- No `build:cli:<token>:dev` name remains outside `meta/` history.
- The README section and checklist point 1 are rewritten as planned.
- The work item carries:
  - the amended requirements and criteria;
  - the decision rule, recorded before the trial records;
  - the trial outcome, sizes and rebuild times;
  - the verification figures.
- The record figures agree with the Drafting Notes:
  - **Base timing record:** `build:cli:dev` compiled 36, 36 and 371 units,
    so it lost no launcher race. Unit totals were 1929, 1929 and 1921.
  - **After record:** 1883 units, lower than every base run.
  - **Trial:** the "with" median is 449.3 s, under the 488.0 s ceiling
    (2% above the "without" slowest run, 478.5 s).

#### Deviations from Plan:

- The base timing record replaces Phase 1's record as the unit baseline.
  Phase 1's record counted about 112 units of `pup:check` catching up on
  `cli/.pup` after the rebase. Recorded in the plan and the work item.
- The run-to-run tolerance was widened from the shim's 2 units to about 15
  (observed: up to 14). mise tasks sharing `cli/target` race for shared
  packages. Recorded in both documents.
- A fresh after record was taken rather than reusing the "with" record,
  whose first run counted `pup:check`'s catch-up after the `Cargo.toml`
  change (2316 units).
- Two renames that ruff requires: the docstring in `dev_builds.py` (D205)
  and `_CargoReachedError` (N818).

#### Potential Issues:

- **Dependent lanes finish later in a full run.** The lanes behind
  `build:cli:dev` now start only after it ends (85–146 s on the tip, against
  a 59–64 s span for the base's leaves), then queue for mise's 8 job slots.
  Whole-run wall-clock is unchanged ("within noise", +3.2 s), so this is
  reordering, not cost. Still, `build:cli:dev` is now on the critical path
  of more lanes.
- **Direct reads bypass the claim refusal.** `test_profile_invocations.py`,
  `test_lexer_differential.py`, `test_work_skill_eval_contract.py` and
  `test_research_guard_registration.py` read `cli/target/debug/<bin>`
  directly, so the refusal does not guard them. Today every name they read
  is in `DEV_BUILD`. This is documented in the README and Migration Notes.
- **The hooks lane no longer runs standalone** on a tree where
  `build:cli:dev` has not run. A claim times out after 5 s with "not built"
  (accepted cost, D7).
- **`build:cli:dev` units swing between runs** (299 to 400 in the "without"
  record) because it races `build:server:dev` for shared packages. Totals
  stay within 14, but per-leaf counts are not a stable signal for future
  measurements.

### Manual Testing Required:

The plan's manual checks are all marked done, and the work item records
their outcomes. None needs repeating unless the tree changes. To re-confirm
on the final tree:

1. In-pytest builds stay no-ops:
   - [ ] After `mise run build:cli:dev`, the mtimes of
     `cli/target/debug/accelerator` and `cli/target/debug/accelerator-verify`
     are unchanged by
     `uv run pytest tests/integration/entrypoint -k relocated_root_keeps_only`.
2. Clippy coverage:
   - [ ] A deliberate finding under `#[cfg(feature = "dev-frontend")]` is
     reported by `mise run cli:check` and not by `mise run server:check`.
3. CI:
   - [ ] Compare the `Run integration tests` step duration on both OS legs
     across a few runs before and after this branch.

### Recommendations:

- Watch the CI integration job's duration after merge. Locally the gain is
  neutral, so the 58.8 s hooks lock wait on CI is where the change should
  pay off.
- Consider moving the four direct `cli/target/debug` readers onto
  `claim_task_built` in a follow-up, so the refusal covers every debug
  binary a suite runs.
