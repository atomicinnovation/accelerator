---
type: "plan-validation"
id: "2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits-validation"
title: "Validation Report: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits Implementation Plan"
date: "2027-01-01T21:05:10+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
parent: "plan:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
target: "plan:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
tags: ["work-cli", "work-items"]
last_updated: "2027-01-01T21:39:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Validation Report: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits

This validates phase 2c, the last phase of pull request #391. The result is
`partial` because phases 3 and 4, the two skills, are not built: each has a pull
request of its own.

## Implementation Status

- Phases 1, 2, 2a and 2b: built before, and changed by phase 2c where the plan
  says so.
- Phase 2c, parts 1 to 8: built as planned, one commit or more for each.
- Phases 3 and 4: not started.

## Automated Verification Results

- `mise run cli:check`, `public-api:check`, `pup:check` and the tests of the five
  crates: exit 0 before the commit of each part.
- `mise run fix` changes no file, and `mise run check` and the bare `mise run`
  exit 0, after the line was moved onto the newest `main`. 3,147 tests
  of the five crates pass.
- `item_changes.rs` and its tests: no difference from before the phase.
- `cli/`: 5,257 lines removed and 3,560 added since before the phase.

## Code Review Findings

### Matches the plan

- The commands, the grammar of a reference, the JSON of `list`, the exit codes
  and the order of the checks are as under "The command's interface".
- Every active entry of the Decision Log but D76, which is for phase 3, names a
  line that exists once and tests that exist.

### Deviations from the plan

- Two items with one text can be moved together (D77). The requirement was
  changed first.
- The message for a malformed item does not name the listing. It comes from
  `corpus`, which knows nothing of work items, and ends with "try '--help'".
- Both parsers give one error type, where the plan had one for each.
- More tests went than in the plan's tables, each with its reason below them.
- The reader was shortened in a commit of its own: it builds each section
  directly, without an outline in between.
- No `/review-pr` was run. It reads the pushed pull request, and this is not
  pushed.

### Open

- Nothing for phase 2c. Criterion 19 of the work item now allows the word
  "criteria" inside an example of a reference, and holds.

### After the code review

The numbers in this report are those of phase 2c as it was built. The third
review of the pull request then shortened the messages and the tests: 3,087 tests
of the five crates pass, and the sweep, the killed and opposite moves and the
saves by a second program were run again. Their results are in the description
of the pull request.

## Manual Verification Done

On scratch copies, with the built command, on `62718c2e`:

- All 4,767 boxes of 549 work items, 11 of them nested: a first change of one
  byte, and the file restored by the second, but for 23 `[X]` that come back as
  `[x]`. Each of 552 references lists its own section. 4,794 moves, each of one
  top-level item: only its lines changed place, and none was refused.
- 300 killed moves and 15 rounds of 12 opposite moves: nothing lost, no file half
  written, each move finished by its message.
- 600 saves by a second program, early and late. The ones that a move cannot see
  are those of the known limits in the pull request.
- 29 faults put into the code one at a time, the seven of the plan among them:
  each fails a test.
- Each new message was read from the built command on a sample item.

## Recommendations

- Build phase 4 before phase 3 or with it, as the plan says.
