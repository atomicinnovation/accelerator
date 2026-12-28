---
type: "plan-validation"
id: "2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane-validation"
title: "Validation Report: Re-run Once a Repetition That Failed Only Outside the Measured Lane Implementation Plan"
date: "2026-12-28T03:46:13+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane"
tags: ["build-system", "ci", "ci-experiment", "measurement", "experiments", "flakes"]
last_updated: "2026-12-28T03:46:13+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Re-run Once a Repetition That Failed Only Outside the Measured Lane

### Implementation Status

✓ Phase 1: The CI timing record names every failing task with its failing test - Fully implemented
✓ Phase 2: A slug records its measured lanes - Fully implemented
✓ Phase 3: Judging a failed repetition - Fully implemented
✓ Phase 4: Push sets aside and re-runs - Fully implemented (manual checks need a real push after merge)
✓ Phase 5: `ci-experiment:runs` reports set-asides and the runs that count - Fully implemented (manual check left for after merge)
✓ Phase 6: The ledger and PP-1014's decision rule - Fully implemented

### Automated Verification Results

✓ `mise run fix` changes nothing beyond one test's layout (committed)
✓ `mise run check` exits 0
✓ Bare `mise run` exits 0 (12669 unit tests of `tasks/` passed, 1 skipped)
✓ `mise run test:unit:tasks --filter test_commands` passes
✓ `mise run test:unit:tasks --filter test_experiment_ledger` passes (34)
✓ `EXPECTED_CLOSURE` in `test_gate_closure.py` is unchanged against `main@origin`
✓ Every active Decision Log entry's `Enforced at` anchor appears on exactly
  one line of its file (D19's anchor followed the `ArmRuns` reshaping)

### Code Review Findings

#### Matches Plan:

- `runs_with` takes the record port and gets `SlugFailures` from
  `failed_repetition_policy(measured).reported(...)`, so a ruled-out
  failure is printed, not raised; the measured lanes are read from the
  attempts as push reads them.
- Set-asides and held failures print in the shapes the plan gives; per
  arm, for a slug with measured lanes only, the runs that count, the runs
  holding a set-aside job (only when there is one) and the set-aside job
  IDs, all described by `ArmRuns`.
- `PUSH_REFUSES_A_FAILED_SLUG` prints only when a failure rules the slug
  out; a slug naming no measured lane prints exactly as before and reads
  no record (pinned by an exact-output test).
- An unreachable record exits 75 and an unmatched re-run marking exits 1.
- The ledger's Iteration template has **Re-runs**, **Run IDs per arm**
  names the runs that count, every Iteration entry carries **Re-runs**,
  and the introduction states the rule; PP-1014's decision rule gains the
  plan's sentences and is synced to Linear.

#### Deviations from Plan:

- `ArmRuns.holding_a_set_aside` maps each run to its set-aside job IDs
  (D35), so the line naming such a run comes from `ArmRuns` with its jobs.
- A ruled-out failure prints as `ruled out: ` followed by the line the
  push's refusal gives it (D36).
- The ledger introduction names every rule-out case, not only those the
  plan's sketch listed, so it covers requirement 7 literally.

#### Potential Issues:

- None blocking. A slug's re-run figures stay out of
  `measure:compare-ci` only by not giving it the set-aside run; a run
  holding a set-aside beside landed repetitions (ubuntu-only slugs) is
  left out of the comparison until PP-1085.

### Manual Testing Required:

1. After merge (needs a real push):
  - [ ] A pushed repetition job's log shows `mise run --continue-on-error`
  - [ ] PP-1022's next macOS slug, pushed with
    `--measured-lane test:integration:release-guard`, sets aside and
    re-runs an outside-lane flake
  - [ ] `mise run ci-experiment:runs -- --slug release-guard-canary-macos`
    prints as before
2. Documents:
  - [ ] The ledger reads coherently; PP-1014 on Linear shows the sentences

### Recommendations:

- Run the post-merge checks on PP-1022's next macOS slug and record its
  first re-run in the ledger's **Re-runs** field.
