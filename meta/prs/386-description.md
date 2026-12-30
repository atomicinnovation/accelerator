---
type: "pr-description"
id: "386"
title: "[PP-1022] Record the merge-to-prerelease comparison and close the item"
date: "2026-12-30T10:09:41+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1022"
parent: "work-item:PP-1022"
relates_to: ["work-item:PP-1014", "work-item:PP-1046", "work-item:PP-1050", "work-item:PP-1095", "work-item:PP-1106"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/386"
pr_number: 386
tags: ["build-system", "ci", "release-guard", "measurement"]
revision: "590ebbb76eaf6e064b8f125c8b09552e97e55553"
repository: "accelerator"
last_updated: "2026-12-30T13:00:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1022] Record the merge-to-prerelease comparison and close the item

## Summary

This PR records the last post-merge evidence for PP-1022, the release-guard redesign merged in PR #358, and closes the item. The merge-to-prerelease comparison shows a **regression**: median working time rose by 155.5 s, over the 42 s limit. It is recorded as a shortfall. A revert was proposed, and the user declined it on 2026-12-30, because it would lose a larger saving on every pull request. Only records change; there is no code.

## Changes

- **Ledger, `release-guard-canary-ubuntu`**: a new notes item gives every run, attempt and reading of the comparison, with the per-run values behind the job medians, and a dated line gives the user's decision. The coverage check is recorded once more. The Post-merge comparison and Status fields are complete.
- **Ledger, macOS iterations**: `release-guard-canary-macos-3` is complete. `release-guard-canary-macos` and `-2`, still marked open, are closed as superseded by it.
- **Work item**: the last two criteria, coverage and the post-merge comparisons, are ticked with their evidence. The item is done.
- **Plan**: Phase 7's follow-through is ticked, D50 and D51 record the decision, and the plan is done. The validation report's result is now `pass`, with the slowdown and the unchecked first stable release listed.
- **Linear sync record**: only PP-1022's entry changes.

## The comparison

Working time is the longest job the prerelease needs plus the "Create prerelease" job, without runner queue or release-lock wait. The user chose it because PP-1046 and the epic count time that way. The after side is `v1.24.0-pre.146` to `-pre.152` and `-pre.154`.

| Before side | Median before | Median after | Change |
| --- | --- | --- | --- |
| **6 runs after PR #335 (judged)** | 3383 s | 3538.5 s | **+155.5 s, over the 42 s limit** |
| All 8 runs before the merge | 3929 s | 3538.5 s | −390.5 s |

Two of the 8 earlier runs were built with the thin LTO that PR #335 removed, so they are not like for like. The ledger also gives the elapsed time from the push and the timing tool's own critical path.

- The "Create prerelease" job's median, where PR #358 adds its work, fell by 88 s. The macOS unit job's rose by 154 s. Changes in medians do not add up, so neither is a part of the 155.5 s.
- PR #358 has a known cost of about 97 s in macOS's `test:unit:tasks`, recorded on 2026-12-29 with its revert already declined. It comes from the pull-request comparison and was not measured again here.
- **How much of the rise is unexplained is not quantified.** The 97 s cannot be taken off the 154 s, because two of the eight after runs, `-pre.152` and `-pre.154`, already carry its fix, PP-1106 (PR #374).

These figures show why, against the same 6 runs before:

| After runs | macOS unit job | Working time |
| --- | --- | --- |
| 6 without the fix | 1334.5 s to 1612 s, +277.5 s | 3383 s to 3706.5 s, +323.5 s |
| 2 with the fix | 1335 s and 1255 s | 3145 s and 3269 s |

The samples are small, and the job's time varies widely from run to run. No cause is claimed, and the figures do not show that the fix removed the rise.

**The user's decision.** On 2026-12-30 the user chose option A: record the shortfall, decline the revert and close the item. The user had been told that about 57 s of the rise was not explained. The review of this PR then showed that this figure does not hold. Told this the same day, and that the unexplained part has no reliable number and can be larger, the user kept the decision.

## Context

- Work item: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Plan: `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`, D50 and D51
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`, "Post-merge, the merge-to-prerelease comparison (2026-12-30, UTC)"

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top of the stack, #390, which holds this PR's commits. Only the stack's PR descriptions changed after that run.
- [x] `mise run test:unit:tasks --filter 'ledger or coverage or inventory or documentation'`, on this PR in the stack: 2039 passed.
- [x] The comparison's medians, and the split by PP-1106's fix, recomputed from the saved run records.
- [x] `measure:check-coverage` over runs 52288254054/1, 52295065038/3 and 52339719958/1, offline: `Coverage: holds`.
- [x] Frontmatter validation passes on the work item, the plan and the validation report.
- [x] Each sync preview showed one update and no creation, and each sync changed only PP-1022's entry.

## Notes for Reviewers

- **Stacked, and merged together through #390.** #388, #386, #380, #385, #389, #383, #387 and #390 are stacked in this order on #384. This PR sits on #388 and holds the commits below it until they merge. #390 is merged with a merge commit, which brings all eight to `main`.
- **`-pre.140` was read by hand.** GitHub answered HTTP 502 for part of its job listing, so the timing tool could not build its record. Its times come from attempt 7's own job listing, and its CPU counts from the job logs.
- **`-pre.154` came from a third attempt and counts.** PP-1050 judges an attempt on its prerelease and the jobs that needs, and all of them succeeded.
- **`-pre.153` does not count**, because its prerelease job failed. Its log shows the guard checks passing before that.
- **The first stable release has no named check yet.** The `release` job calls the same guard functions as the prerelease, but has not run since the merge. PP-1044 already reads that release's log, so it is the natural place to add one.
- **Two plan boxes stay unticked**: the coverage check over the experiment's own runs. The tool does not count experiment runs, so that mapping was checked by hand.
