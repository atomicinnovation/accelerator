---
type: "plan-validation"
id: "2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease-validation"
title: "Validation Report: Qualify a Main Run on Its Prerelease Implementation Plan"
date: "2026-12-21T11:54:31+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease"
tags: ["build-system", "ci", "measurement", "ci-timing", "qualification"]
last_updated: "2026-12-21T11:54:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Qualify a Main Run on Its Prerelease Implementation Plan

### Implementation Status

✓ Phase 1: Preserve the evidence runs and pin one as a golden copy - Fully implemented
✓ Phase 2: Judge a main run on its merge target - Fully implemented
✓ Phase 3: Record the rule where it is read - Fully implemented

### Automated Verification Results

✓ Full suite: bare `mise run` exits 0 (467 s), leaving the working copy
  unchanged
✓ Golden records: no change under `layout-v1/48501144593/` or
  `layout-v1/7/` since the base
✓ The `50686327383` golden record differs from its Phase 1 version only in
  `qualification` (a raw `diff` shows only that block changing from the
  pending-approval reason to `{"qualifying": true, "reasons": []}`)
✓ Plan frontmatter validates

### Acceptance Criteria

| Criterion | Evidence |
|---|---|
| Evidence runs qualify offline | All four read from `~/.local/share/accelerator/ci-copies/` with `API requests: 0`, the `Provisional:` line, `{"qualifying": true, "reasons": []}`, and conclusion still "not reported (awaiting approval)". `SHA256SUMS` verifies, and a second read is byte-identical for each run. Every macOS job reports 3 CPUs |
| Red, skipped or missing prerelease gives only the red result | `TestAMainRun::test_a_red_skipped_or_missing_prerelease_gives_only_the_red_result` |
| Judged need not green, including transitively | `test_a_judged_need_that_is_not_green_gives_the_red_result`, `test_a_failed_job_judged_only_through_another_need_gives_a_red_result` |
| Unjudged jobs give no reason | `test_an_unjudged_job_gives_no_reason_whatever_its_outcome` (8 cases, every listed job, harness macOS CPU outcomes) |
| Judged macOS job off 3 CPUs gives today's reason | `test_a_judged_macos_job_off_three_cpus_gives_the_same_reason_as_today` |
| Required Linux job incomplete gives red, then the required reason | `test_an_incomplete_required_linux_job_gives_red_then_required_reason` |
| No gate gives only the gate reason | `test_a_main_run_with_no_gate_gives_only_the_gate_reason` |
| Push run without a prerelease keeps whole-run judgement | `test_a_push_run_with_no_prerelease_that_is_not_green_gives_red_result` |
| Approval outcome changes neither qualification nor critical path | `TestAMainRunAwaitingItsReleaseApproval::test_the_approval_outcome_changes_neither_qualification_nor_main_path` |
| Pull-request and workflow-kind fixtures unchanged | Existing qualification tests pass with `merge_target=None`; the golden `7` and `48501144593` records are unchanged |
| Accuracy check | `measure:check-ci-accuracy -- --offline --copies .accelerator-measure/ci`: 140/140, `API requests: 0` |
| Online read rebuilds byte-for-byte offline | `test_an_online_read_of_a_main_run_rebuilds_byte_for_byte_offline` |

### Mutation Checks

Each mutation was applied, the related tests were run, and the change was
reverted. Every mutation turned tests red:

- CPU reason given for every job, not just judged ones: 2 failed
- Merge target given whatever the event: 2 failed
- Instance-name fallback for unlisted jobs removed: 7 failed
- Needs closure limited to direct needs: 3 failed
- `green` treated as `completed`: 4 failed
- `read_run` not passed the merge target: 4 failed
- Merge target result reason always green: 11 failed

### Code Review Findings

#### Matches Plan:

- `Workflow.prerelease`, `needs_closure` and `PRERELEASE_JOB` moved beside
  `REQUIRED_CHECKS_GATE`
- `JobRecord.green`; `MergeTarget`, `merge_target_of` and `_reported_names`
  shared with `required_jobs`; `_whole_run_result_reason`
- `read_run` passes the merge target, and the order of reasons is unchanged
- D81's Status line points to D1. The README states the rule (pinned by
  `test_qualification_is_documented`). Each of the eight coupled items has
  one PP-1050 bullet; PP-1027 is blocked by PP-1050, and PP-1014 lists it

#### Deviations from Plan:

- Some test names were shortened to fit 80 columns, for example
  `..._is_judged_by_instance_name`. D4 records the actual name
- D3: the golden copy trims only its concurrency runs listing (334 KB, not
  under 250 KB)
- D4: a missing single matrix leg is tested as a missing `check` job,
  because GitHub lists every leg

#### Potential Issues:

- None found. No production comments were added.

### Manual Testing Required:

1. The full evidence copies live on one machine until PP-1029 adopts them.

### Recommendations:

- PP-1029 should adopt `~/.local/share/accelerator/ci-copies/` before the
  approvals fail in January 2027.
