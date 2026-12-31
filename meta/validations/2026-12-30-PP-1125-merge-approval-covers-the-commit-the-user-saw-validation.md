---
type: "plan-validation"
id: "2026-12-30-PP-1125-merge-approval-covers-the-commit-the-user-saw-validation"
title: "Validation Report: A Merge Approval Covers Only the Commit That the User Saw Implementation Plan"
date: "2026-12-31T16:11:20+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-30-PP-1125-merge-approval-covers-the-commit-the-user-saw"
tags: ["skills", "orchestration", "land-pr", "approval"]
last_updated: "2026-12-31T17:48:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: A Merge Approval Covers Only the Commit That the User Saw

The result is partial for one reason: Phase 5 is not part of this validation and
stays open. Phases 1 to 4 are complete. The validator did not build them.

### Implementation Status

✓ Phase 1: Make Room in the Coordinator's Skill - Fully implemented
✓ Phase 2: The Watch Merges Only the Approved Commit - Fully implemented
✓ Phase 3: Record an Approval, End It, and Ask Again - Fully implemented; one
manual check waits for a human reader
✓ Phase 4: Carry the Approval Over - Fully implemented
⚠️ Phase 5: Rehearse, and Close the Criteria - Open. One path of the rehearsal
was run here, not its fourteen cases

### After the Review of the Pull Request

The rest of this report describes the state before that review; the three suites
now have 902 tests, and all pass. The run's lock is now held by a process and
not by a folder, and the watch keeps it from its last reading of the record until
GitHub has answered, so a withdrawal is never lost in between. D39 to D44 in the
plan's Decision Log record this and the other changes: no approval written by
hand, a withdrawn approval kept for the next question, and every changed file
named there.

### Automated Verification Results

All of these ran after the rebase onto `ee0bf67d`.

✓ The three suites: 836 passed, of them 2 new. The report's suite alone: 70
passed
✓ `OW/SKILL.md` has 18,810 bytes, under the limit of 19,000
✓ Neither text search of the plan (`is True`, `text=True`) finds anything
✓ `mise run fix` changes nothing, and `mise run check` exits 0

### Checks Made Again, Apart from the Tests

- **A real pull request, only read.** `question` and `give` ran against #396
  through a wrapper of `gh` that refuses everything but reads. Both named its
  head. Since #396 has merged, its diff against `main` is empty, and `give`
  recorded the approval without a diff and said why. With the base set to the
  commit before the merge, the parts file named the same 35 files as GitHub's
  list, and the size agreed: 6,434 added and 39 removed lines.
- **The whole way, with a stand-in for `gh`** and the scripts as processes: an
  approval, an outside push, status 9, the lapse, the question, a new approval, a
  rebase, status 9, the carry-over, and the merge of the rebased commit. Nothing
  was merged before the new approval or before the carry-over.

### Code Review Findings

#### Matches Plan:

- The scripts follow the plan's listings, apart from what its Decision Log says
- Each rule stands in the one place that the plan's table gives
- The documents say what the scripts do, and each list of exit statuses has 9

#### Faults Found and Fixed Here:

- When the program `accelerator` could not be started, `question` failed, so the
  user would never have been asked. Now only the line about files is left out,
  with the cause
- After a lapse, the question did not say that the run's own commit is not
  known. The work item asks for that in every approval question. The plan's
  listing had the same gap (D38 in the Decision Log)

#### Deviations from Plan:

- None beyond the Decision Log

#### Potential Issues:

- When the run did not start from the approved commit, the lapse records the
  pushed commit as the head and does not ask GitHub. The plan decided this; the
  work item says that the head is the one GitHub names. The question reads the
  head again, so its `Commit:` line is right in any case

### Manual Testing Required:

1. The question after a lapse:
  - [ ] A person who does not know the item reads it and finds it clear
2. Phase 5:
  - [ ] The rehearsal in all fourteen cases

### Recommendations:

- Run Phase 5 before the plan is set to done
