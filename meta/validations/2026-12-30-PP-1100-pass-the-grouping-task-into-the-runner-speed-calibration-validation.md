---
type: "plan-validation"
id: "2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration-validation"
title: "Validation Report: Pass the Grouping Task into the Runner Speed Calibration Implementation Plan"
date: "2026-12-30T08:46:30+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration"
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-30T08:46:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Pass the Grouping Task into the Runner Speed Calibration

Validated after the branch was rebased onto main at `fffc8178`, which gave no conflict.

### Implementation Status

✓ Phase 1: Pass the Grouping Task In - Fully implemented
✓ Phase 2: Protect Today's Ubuntu Entry - Fully implemented
✓ Phase 3: Record the Search in the Ledger - Fully implemented

### Automated Verification Results

✓ `mise run test:unit:tasks --filter "calibration or calibrate_speed or speed_classes or experiment_ledger"`: 273 passed
✓ `mise run fix && mise run check` exits 0 and changes no file; it includes `build-system:check`
✓ The bare `mise run` exits 0 on the rebased branch
✓ `SPEED_GROUPING_TASK` appears in production code only at its definition and in `tasks/measure.py`
✓ `runner_speed_calibration.toml` and the fixture both have sha256 `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`
✓ The diff against main touches neither `runner_speed_calibration.toml` nor any golden; its only change under the fixtures is the new copy
✓ The research document has the sha256 the ledger entry gives
✓ The script extracted from the plan prints the plan's expected output exactly, and the ledger's table agrees with it

### Code Review Findings

#### Matches Plan:

- `calibration_repetitions` requires the grouping task. The groups, the missing-figure reason, the entry and the report all read the task passed in, and only `calibrate_speed` passes release-guard
- With the constant put back in the lookup, the reason and the entry of `speed_calibration.py`, all five tests of the chosen task fail
- With the fixture's `classifying_part` changed to `all-core`, all five placement tests fail
- The ledger's run lists were compared with the research's appendix: the 19 fast, 18 slow and 3 left-out runs are the same, and the three were left out as cold, between the classes and beyond the slow class
- The later of the two debug builds has a class gap of 3.3% and the widest gap inside a class for `build:cli:fixture-size` is 10.6%, both as the ledger says
- The design note's bullet has its dated line, and decision 7 is unchanged

#### Deviations from Plan:

None found.

#### Potential Issues:

- The goldens do not show an entry's `grouping_task`, so a wrong task there is caught only by the unit test of `entry_of`
- The tests' first failures before each change were not seen again; the two mutations above stand in for them
- The 2,000 random draws were not repeated, since no script for them is kept. The CI runs were not read again: that each was warm and that each checkout includes `d66ee540` rests on the research document

### Manual Testing Required:

None.

### Recommendations:

None.
