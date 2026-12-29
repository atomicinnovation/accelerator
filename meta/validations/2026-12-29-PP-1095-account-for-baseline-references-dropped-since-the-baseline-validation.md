---
type: "plan-validation"
id: "2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline-validation"
title: "Validation Report: Account for the Baseline References Dropped Since the Baseline Implementation Plan"
date: "2026-12-29T19:17:58+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline"
tags: ["build-system", "baseline-coverage", "experiment-ledger", "baseline-inventory", "measure"]
last_updated: "2026-12-29T19:17:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Account for the Baseline References Dropped Since the Baseline

### Implementation Status

✓ Phase 1: Share the ledger entry grammar and read the experiment ledger once - Fully implemented
✓ Phase 2: Apply the ledger's ordinary change records in the coverage check - Fully implemented
✓ Phase 3: Record the misread identity in the inventory's recorded choices - Fully implemented
✓ Phase 4: Record the dropped references in the ledger - Fully implemented; the user's approval of the entries' content is given in the pull request

### Automated Verification Results

✓ `mise run measure:check-coverage -- --run 52288254054/1 --run 52295065038/3 --run 52339719958/1` exits 0 with `Coverage: holds`: no missing reference or check, no fallen lane count, no malformed ledger entry, 7 named commits all accepted, each recorded in its record
✓ The same with `--mapping`: no `missing` reference; 62 `removed by a gate change` and 242 `replaced by a gate change` with an `entry:` heading naming one of the 16 commits (plus PR #358's 30), 7 `renamed by a named commit` each with `recorded in:`, and the frontend reference `still runs` under its `→` identity
✓ `mise run measure:baseline-inventory -- --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check` exits 0
✓ `mise run fix && mise run check` exits 0
✓ `mise run test:unit:tasks`: 13209 passed, 1 skipped (inside the bare `mise run`). A standalone run under a load average near 200 timed out one probe test (`test_workers_spawned_by_the_task_runner_can_load_the_workload`), which passed when re-run alone and in the full run
✓ Bare `mise run` exits 0

### Code Review Findings

#### Matches Plan:

- 16 retrospective gate change entries under `## Gate changes`, after PR #358's entry, in history order. Each is headed `test:unit:tasks at <12-character commit>: <subject>` and carries the dated note. Every item is scoped `everywhere`, and each entry's three check and lane fields read `none`
- 3 ordinary records under `## Ordinary removals and renames`, each holding its full SHA. Its heading begins with the 12-character prefix
- A scratch-workspace check over 19 commits, each commit's first parent, and `d66ee540` confirmed the following:
  - each entry's commit touches a CI path, and no record's commit does;
  - the references each entry or record lists equal the baseline references collected at the commit's first parent but not at the commit;
  - every replacement and every renamed successor is collected at `d66ee540`;
  - no reference is listed twice;
  - together they account for exactly the 311 references that were missing
- The widened convention appears in the ledger's opening paragraph, and the iteration note corrects the earlier "all ordinary" claim

#### Deviations from Plan:

- Every one of the 7 ordinary references is a rename, so none of the records lists a removal
- How a successor was identified is a judgement, recorded as D26. A test the commit's diff rewrote in place is followed to its id at `d66ee540`. A test the diff deleted, or whose cases it replaced with new data, is recorded as removed (62 of the 304)

#### Potential Issues:

- When a successor is classed as replaced rather than removed, that changes the lane's expected count and the replacement check. These are judgements the user reviews in the pull request, for example:
  - `1a9b6e5a68dc`'s queued in-flight case is recorded as removed;
  - `8b0b6d6ddd99`'s 4 re-parametrised cases are recorded as removed

### Manual Testing Required:

1. Review:
  - [ ] The user approves the 16 retrospective entries and the 3 records in the pull request

### Recommendations:

- The work item's conditional baseline-move criterion is not exercised, because the baseline does not move. Leave it for the user to rule on before the item is closed
