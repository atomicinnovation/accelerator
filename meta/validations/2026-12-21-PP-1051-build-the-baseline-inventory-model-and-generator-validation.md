---
type: "plan-validation"
id: "2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator-validation"
title: "Validation Report: Build the Baseline Inventory Model and Generator Implementation Plan"
date: "2026-12-22T01:34:30+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "plan:2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator"
target: "plan:2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator"
tags: ["build-system", "ci", "measurement", "ci-timing", "baseline-inventory"]
last_updated: "2026-12-22T10:28:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Build the Baseline Inventory Model and Generator

The plan was validated after `main` was merged in, bringing PP-1050's
main-run qualification, the gate fixes and the `conclusion` parameter on
the CI timing doubles. It was completed after a second merge of `main`
brought PP-1053's fix for the parse5 advisory. A follow-up then fixed
the two work-item criteria the validation left open: the sections off 3
CPUs (D66) and the change-set scope.

### Implementation Status

✓ Phase 1: The shared inventory module - Fully implemented
✓ Phase 2: Single-set figures from the comparison code - Fully implemented
✓ Phase 3: Recorded choices, copy digests and the ancestry check - Fully implemented
✓ Phase 4: Jobs and baseline checks - Fully implemented
✓ Phase 5: Derived runs, tests, references, lanes and invariants - Fully implemented
✓ Phase 6: Figures - Fully implemented
✓ Phase 7: Assembly and the index document - Fully implemented
✓ Phase 8: The task, the committed fixture, fences and the README - Fully implemented

### Automated Verification Results

✓ `mise run test:unit:tasks --filter "baseline_inventory or ci_timing or test_measure or test_mise or test_workflows"`
  passes after the merge, both before and after the fixes below
✓ `mise run build-system:check` exits 0
✓ `mise run measure:baseline-inventory -- --copies … --choices … --output … --check`
  passes on the refreshed fixture and prints `API requests: 0`
✓ The bare `mise run` exits 0 end to end, `docs:audit:check` included,
  after the merge of `main` that brought PP-1053. It passed on the first
  run: no known flaky test failed, no file was reformatted and no
  fixture drifted.
✓ After the D66 fix and the scope amendment, the bare `mise run` exited 0
  again on its first run, with no file reformatted and no fixture
  drifted; the fixture regeneration `--check` still passes, with the
  expected files unchanged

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
- D66: the macOS sections off 3 CPUs now draw on every run of the
  inventory, in the set or left out, not only the runs left out. An
  unjudged `macos-latest` job of a qualifying run in the set, such as the
  harness, that ran off 3 CPUs is listed in the section for its CPU
  count and stays out of the 3-CPU spreads, so the work item's figures
  criterion holds in PP-1051 itself. The committed fixture holds no such
  run: its expected files and both format digests are unchanged.
- The work item's change-set criterion was amended to the decided scope,
  as D65 did for Phase 8's: it names `history.py` (D17), the CI timing
  modules the comparison changes touched, the related work items and
  `.accelerator/state/integrations/linear/last-sync.json`.
- D13's note on `AWAITED_APPROVAL` was updated: since PP-1050, a `main`
  run whose release approval is waiting qualifies, so the reason can
  arise in the set.

#### Potential Issues:

- After PP-1050, the tool's qualification checks CPU counts on judged
  jobs only, so a qualifying `main` run can hold an unjudged
  `macos-latest` job, such as the harness, that ran off 3 CPUs. Resolved
  by D66: PP-1051 lists that job in the section for its CPU count.
  PP-1027 still adds the generator check that refuses such a run from
  its set, by decision recorded there.

### Review Response (PR #326)

The review of PR #326 (`meta/reviews/prs/326-review-1.md`) was answered
on this branch before merge. Its behaviour changes are recorded as D67 to
D76:

- D67: a run missing from the default copies root is refused with
  `fetch it first with mise run measure:ci-run <run>`, while the root is
  still read read-only and offline (D59).
- D68: `NotRun` records where a check did not run as one `venue`,
  `PipelineVenue | ScheduledWorkflowVenue`, replacing the nullable
  `pipeline` and `scheduled_workflow`. The fixture's JSON was regenerated
  and inventory format 1's digest re-pinned in place.
- D69: the index format digest hashes the index rendered from the
  assembly tests' synthetic runs, not the expected fixture index, so a
  refresh of the fixture's data no longer trips it. Index format 1's
  digest was re-pinned in place, and the README states the bump rule.
- D70: the inventory's commits are full SHAs (`CommitSha`); inventory
  format 1's digest was re-pinned in place again.
- D71 and D72: an inventory listing one test in more than one entry, and
  recorded choices naming a run more than once, are refused.
- D73: a stratum's figures are chosen by type; `SetLeftOut` holds a typed
  `Figure`.
- D74: a run whose critical path crosses a macOS job off 3 CPUs is left
  out of the 3-CPU critical-path section and shown in its CPU count's
  section.
- D75: the inventory reads a workflow's jobs from one parse.
- D76: remedies name the command and paths to rerun; a later-format
  inventory is refused as newer than the checkout, and a missing choices
  file is told to be recorded.

The committed fixture's index and the compare-ci goldens are unchanged.
The structural findings left are captured in PP-1057.

After these changes, `mise run test:unit:tasks --filter "baseline_inventory
or ci_timing or test_measure or test_mise or test_workflows"` passes,
`mise run build-system:check` exits 0, the fixture regeneration `--check`
passes with `API requests: 0`, and the bare `mise run` exited 0 on its
first run with no file reformatted and no fixture drifted.

### Manual Testing Required:

None. The bare `mise run`, the last open check, passed once PP-1053 had
merged.

### Recommendations:

- PP-1027's amended work item lives in another change. Expect to
  reconcile it with this branch's copy of `meta/work/PP-1027-…` when
  the two meet.
