---
type: "pr-description"
id: "384"
title: "[PP-1100] Pass the grouping task into the runner speed calibration, and record why none can replace it"
date: "2026-12-30T08:50:09+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1100"
parent: "work-item:PP-1100"
relates_to: ["work-item:PP-1076", "work-item:PP-1022", "work-item:PP-1063"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/384"
pr_number: 384
tags: ["build-system", "ci", "measurement"]
revision: "9a2a4821774db580399f4783b8e67816afc17ad4"
repository: "accelerator"
last_updated: "2026-12-30T11:32:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1100] Pass the grouping task into the runner speed calibration, and record why none can replace it

## Summary

`measure:calibrate-speed` sorts CI runners into speed classes by how long one task takes, `test:integration:release-guard`. PP-1022 removed that task's long compile, so PP-1100 looked for a better task to group on. None of the five tasks in the job that run a cargo build qualifies. This PR records that result, lets a later change swap the grouping task, and adds a test that protects today's `ubuntu` classes. What the command prints and writes does not change.

## Changes

- **The caller chooses the grouping task.** `calibration_repetitions` in `tasks/shared/ci_timing/speed_calibration.py` now requires it. The groups, the reason given for a repetition without that task's figure, the entry that `--write` saves and the printed report all use the task passed in. `calibrate_speed` in `tasks/measure.py` is the only production caller, and it still passes `test:integration:release-guard`.
- **Today's `ubuntu` entry is protected.** A checked-in copy of the calibration file is loaded by new tests, which place five single-core figures by it: two fast, two slow and one in neither class.
- **The ledger records the search.** A new entry under "Classifying measure searches" gives the rule, the 37 jobs it was applied to, the three left out, each task's figures, how to recompute them, the two causes found, and the decisions taken. The `release-guard-canary-ubuntu` design note cites it.
- **The README stops asking for an `ubuntu` recalibration.** A comparison can already report `recalibration_needed` for `ubuntu`. "When to recalibrate" in `tasks/README.md` now says to keep the committed classes until PP-1076 lands.
- **PP-1076 takes over the search** for a grouping figure. Its Requirement 1 now lists it as a direction to settle before any calibration experiment is pushed.
- **PP-1100 is closed.** The Linear sync record changes for PP-1100 and PP-1076 only.

The remaining files are the research, plan, reviews and validation report.

## Context

- Work item: `meta/work/PP-1100-group-runner-speed-calibration-on-a-compile-heavy-figure.md`
- Research, with each job's figures: `meta/research/codebase/2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration.md`
- Plan: `meta/plans/2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration.md`
- Validation: `meta/validations/2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration-validation.md`

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at this PR's head, after the rebase onto `main` that brought in #377, and with the commits of #381 and #382 below. Only the three PR descriptions changed after the run
- [x] The calibration file and the five calibration report goldens are unchanged
- [x] With release-guard put back in place of the chosen task, all five new tests of the chosen task fail. With the copied entry's classifying part changed, all five placement tests fail
- [x] The plan's script reproduces the ledger's five figures from the research, and the ledger's run lists match the research's

## Notes for Reviewers

- **This PR is stacked on #382, which is stacked on #381, for the merge order.** It holds the earlier PRs' commits until they merge.
- **`ubuntu` cannot be recalibrated until PP-1076 lands.** The committed classes stay in force and still fit the 37 jobs. A change that invalidates them, such as a new probe checksum, would leave `ubuntu` without classes.
- **Do not run `--write` for `ubuntu` before then.** The likely result is one group observed, which the command saves on `ubuntu`, so it would replace the two committed classes with one.
- **No calibration experiment was run.** In 2,000 random draws from the recorded jobs, no task gave a usable calibration more than 17 times. No script for the draws is kept, so they cannot be repeated.
- **The copied entry is separate from the live one on purpose.** A recalibration may change the live file without failing these tests. A change to the probe's checksum will fail them until the copy is updated.
- **The Linear sync record can conflict** with any other open PR that changes `.accelerator/state/integrations/linear/last-sync.json`, because the file is a single line.
