---
type: "plan-validation"
id: "2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator-validation"
title: "Validation Report: Build the Baseline Inventory Model and Generator Implementation Plan"
date: "2026-12-22T01:34:30+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
parent: "plan:2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator"
target: "plan:2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator"
tags: ["build-system", "ci", "measurement", "ci-timing", "baseline-inventory"]
last_updated: "2026-12-22T01:34:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Build the Baseline Inventory Model and Generator

The plan was validated after `main` was merged in, bringing PP-1050's
main-run qualification, the gate fixes and the `conclusion` parameter on
the CI timing doubles.

### Implementation Status

✓ Phase 1: The shared inventory module - Fully implemented
✓ Phase 2: Single-set figures from the comparison code - Fully implemented
✓ Phase 3: Recorded choices, copy digests and the ancestry check - Fully implemented
✓ Phase 4: Jobs and baseline checks - Fully implemented
✓ Phase 5: Derived runs, tests, references, lanes and invariants - Fully implemented
✓ Phase 6: Figures - Fully implemented
✓ Phase 7: Assembly and the index document - Fully implemented
⚠️ Phase 8: The task, the committed fixture, fences and the README -
Implemented; the bare `mise run` is blocked only by the parse5 advisory
in `docs-site`, which PP-1053 fixes

### Automated Verification Results

✓ `mise run test:unit:tasks --filter "baseline_inventory or ci_timing or test_measure or test_mise or test_workflows"`
  passes after the merge, both before and after the fixes below
✓ `mise run build-system:check` exits 0
✓ `mise run measure:baseline-inventory -- --copies … --choices … --output … --check`
  passes on the refreshed fixture and prints `API requests: 0`
✓ Every dependency of `default` except `docs:audit:check`, run together
  in one `mise run` invocation (`build:frontend`, `build:server:dev`,
  `format:fix`, `lint:check`, `types:check`, `deny:check`, `pup:check`,
  `public-api:check`, `notices:check`, `docs:build`,
  `docs:generate:check`, `test`), exits 0. No known flaky test failed,
  and no file was reformatted and no fixture drifted.
✗ `docs:audit:check` fails only on GHSA-wp8c-jm64-5g84 (parse5, high),
  which PP-1053 fixes in a separate pull request

### Code Review Findings

#### Matches Plan:

- The inventory takes each run's qualification from the record that the
  merged tool builds (`derive_runs` refuses a run whose
  `qualification.qualifying` is false), so it uses PP-1050's
  `judgement_of` rule without restating it.
- The macOS sections off 3 CPUs select `macos-latest` jobs (`OperatingSystem.MACOS`).
  The Intel class (`MACOS_INTEL`) has its own stratum and is outside the
  rule, matching PP-1027's amended wording.
- The `compare-ci` golden was committed in its own change before
  `comparison.py` changed, and no golden file has changed since.
- The branch's file set against `main` is the planned code, D17's
  `history.py`, and planning documents and sync state. Nothing is under
  `meta/measurements/`.

#### Deviations from Plan:

- D63: the inventory fixture now saves a run with a failed job as a
  failed run. Run 107, whose macOS harness failed, used to claim
  success. Under PP-1050 it qualifies honestly and still enters the set.
  Its copy digest, and so the expected index, changed.
- D64: index format 1's digest was re-pinned in place rather than bumped,
  because only fixture data changed and format 1 has never been released.
- D65: Phase 8's change-set criterion was restated to the decided scope
  and ticked.
- D13's note on `AWAITED_APPROVAL` was updated: since PP-1050, a `main`
  run whose release approval is waiting qualifies, so the reason can
  arise in the set.

#### Potential Issues:

- After PP-1050, the tool's qualification checks CPU counts on judged
  jobs only. So a qualifying `main` run could hold an unjudged
  `macos-latest` job, such as the harness, that ran off 3 CPUs. PP-1051
  would leave that job out of the 3-CPU spreads without listing it in a
  section off 3 CPUs. PP-1027 adds the generator check that refuses such
  a run, by decision recorded there, so PP-1051 leaves it alone.

### Manual Testing Required:

1. Once PP-1053 has merged:
  - [ ] Run the bare `mise run` and confirm it exits 0, then tick Phase
        8's `mise run` criterion.

### Recommendations:

- Re-verify the bare `mise run` after PP-1053 merges.
- PP-1027's amended work item lives in another change. Expect to
  reconcile it with this branch's copy of `meta/work/PP-1027-…` when
  the two meet.
