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
revision: "4e833ff513a46dcffa91ebf295b7685b8ac2ea78"
repository: "accelerator"
last_updated: "2026-12-30T10:09:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1022] Record the merge-to-prerelease comparison and close the item

## Summary

This PR records the last post-merge evidence for PP-1022, the release-guard redesign merged in PR #358, and closes the item. The merge-to-prerelease comparison shows a **regression**: median working time rose by 155.5 s, over the 42 s limit. It is recorded as a shortfall. A revert was proposed, and the user declined it on 2026-12-30, because it would lose a larger saving on every pull request. Only records change; there is no code.

## Changes

- **Ledger, `release-guard-canary-ubuntu`**: a new notes item gives every run, attempt and reading of the comparison, and a dated line gives the user's decision. The coverage check is recorded once more. The Post-merge comparison and Status fields are complete.
- **Ledger, macOS iterations**: `release-guard-canary-macos-3` is complete. `release-guard-canary-macos` and `-2`, still marked open, are closed as superseded by it.
- **Work item**: the last two criteria, coverage and the post-merge comparisons, are ticked with their evidence. The item is done.
- **Plan**: Phase 7's follow-through is ticked, D50 and D51 record the decision, and the plan is done. The validation report's result is now `pass`, with the slowdown listed.
- **Linear sync record**: only PP-1022's entry changes.

## The comparison

Working time is the longest job the prerelease needs plus the "Create prerelease" job, without runner queue or release-lock wait. The user chose it because PP-1046 and the epic count time that way. The after side is `v1.24.0-pre.146` to `-pre.152` and `-pre.154`.

| Before side | Median before | Median after | Change |
| --- | --- | --- | --- |
| **6 runs after PR #335 (judged)** | 3383 s | 3538.5 s | **+155.5 s, over the 42 s limit** |
| All 8 runs before the merge | 3929 s | 3538.5 s | −390.5 s |

Two of the 8 earlier runs were built with the thin LTO that PR #335 removed, so they are not like for like. The ledger also gives the elapsed time from the push and the timing tool's own critical path.

- The "Create prerelease" job, where PR #358 adds its work, fell by 88 s.
- The macOS unit job rose by about 154 s.
- About 97 s of that rise is put down to PR #358's known cost in `test:unit:tasks`, recorded on 2026-12-29 with its revert already declined. PP-1106, its follow-up, merged in PR #374.
- The other roughly 57 s is **not explained**. The user accepted this knowingly.

## Context

- Work item: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Plan: `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`, D50 and D51
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`, "Post-merge, the merge-to-prerelease comparison (2026-12-30, UTC)"

## Testing

- [x] `mise run fix`, then `mise run check`: both exit 0. `check` passed again once every file was in place.
- [x] `test:unit:tasks`, filtered to the ledger, coverage and inventory tests: 1876 passed.
- [x] `measure:check-coverage` over runs 52288254054/1, 52295065038/3 and 52339719958/1, offline: `Coverage: holds`.
- [x] Frontmatter validation passes on the work item, the plan and the validation report.
- [x] The sync preview showed one update and no creation, and the sync changed only PP-1022's entry.
- Bare `mise run` was not run, because only records change.

## Notes for Reviewers

- **`-pre.140` was read by hand.** GitHub answered HTTP 502 for part of its job listing, so the timing tool could not build its record. Its times come from attempt 7's own job listing, and its CPU counts from the job logs.
- **`-pre.154` came from a third attempt and counts.** PP-1050 judges an attempt on its prerelease and the jobs that needs, and all of them succeeded.
- **`-pre.153` does not count**, because its prerelease job failed.
- **The 97 s was not measured again.** It comes from the pull-request comparison, and `-pre.152` and `-pre.154` already carry PP-1106's fix.
- **Two plan boxes stay unticked**: the coverage check over the experiment's own runs. The tool does not count experiment runs, so that mapping was checked by hand.
