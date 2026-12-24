---
type: "plan-validation"
id: "2026-12-21-PP-1027-record-the-ci-baseline-inventory-validation"
title: "Validation Report: Record the CI Baseline Inventory Implementation Plan"
date: "2026-12-22T21:23:38+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "plan:2026-12-21-PP-1027-record-the-ci-baseline-inventory"
target: "plan:2026-12-21-PP-1027-record-the-ci-baseline-inventory"
tags: ["build-system", "ci", "measurement", "ci-timing", "baseline-inventory"]
last_updated: "2026-12-23T00:00:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Record the CI Baseline Inventory

The plan was validated on 2026-12-22 at the tip of the stack, after
Phase 8 stored each baseline test once in a file per leaf. Every phase
is implemented and every check passed but one: the bare `mise run`
failed at `docs:audit:check` on two npm advisories published that day
against `docs-site/`, which this stack does not touch. PP-1060 fixed
them, and on 2026-12-23, after `main` was merged into the stack, the
bare `mise run` exited 0 end to end and the offline checks passed
again. The result is `pass`.

### Implementation Status

✓ Phase 1: Amend the work items - Fully implemented
✓ Phase 2: Gather the copies root with the evidence copies - Fully implemented
✓ Phase 3: List the window, save the evidence and fetch every named run - Fully implemented
✓ Phase 4: Recorded choices format version 2 - Fully implemented
✓ Phase 5: Baseline qualification, window, workflow and runner-label checks - Fully implemented
✓ Phase 6: Listing, pull-request, window-rule, read-log and budget checks - Fully implemented
✓ Phase 7: Record and commit the inventory - Fully implemented
✓ Phase 8: Store each test once, one file per lane - Fully implemented

### Automated Verification Results

✓ The bare `mise run` exits 0 end to end on 2026-12-23, at the merge of
`main` after PP-1060, on its first attempt. `docs:audit:check` passes,
`format:fix` changed nothing, no known flaky test failed, and the
visualiser fixtures were unchanged.
✓ On 2026-12-22, before that fix, `docs:audit:check` alone failed, on
GHSA-42h4-gpjh-8xhf (`domutils`) and GHSA-mc5p-3gj7-h877
(`es-toolkit`), and every other task of the default task exited 0.
✓ `mise run measure:baseline-inventory -- --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check`
exits 0 and prints `API requests: 0`, with every HTTP proxy pointed at a
closed port and a dummy `GH_TOKEN`. Re-confirmed on 2026-12-23 after the
merge of `main`.
✓ `mise run measure:check-coverage -- --run 50716900970/1 --run 51046993132/7 --run 50624496037/1 --offline --copies "$COPIES" --mapping`
reports `Coverage: holds` and `API requests: 0`, offline. Re-confirmed
on 2026-12-23 after the merge of `main`.
✓ `shasum -a 256 -c "$BASELINE/SHA256SUMS"` passes from `$COPIES` for
all 686 files, and `find "$COPIES" -perm -u+w` prints nothing.
✓ Fresh clone: a throwaway jj workspace at the stack's tip, with the
inventory file, the index and the 24 test files deleted, regenerated
all 26 files offline from the sealed root, printed `API requests: 0`,
and `diff -r` against the committed `meta/measurements/` found no
difference. The workspace was then forgotten and deleted.

### Code Review Findings

#### Matches Plan:

- `meta/measurements/` holds the inventory file in format 2, the 24
  per-leaf test files under `PP-1014-baseline-inventory/tests/`, the
  index and the recorded choices in format 2.
- `tasks/shared/baseline_inventory/` holds the checks of Phases 4 to 6,
  each refusal a subclass naming its remedy kind, which the base class
  requires at definition.
- `macos_cpu_reason` is the renamed `_cpu_reason`, exposed rather than
  copied (D14), with its own test.
- The fixture index shows PP-1033's unmerged marker, each API read's
  start and end, and `106/1` overlapped by `900/1 (probe)`.

#### Deviations from Plan:

- The work item's change-set criterion named less than the stack
  changes: the test of `macos_cpu_reason`, the tests of
  `tasks/README.md`'s prose in `test_measure.py`, the research
  document, this validation and the Linear sync state. It is restated
  to the decided scope, judged against `main`, and its `mise run`
  clause made a criterion of its own (D74).

#### Potential Issues:

- The copies of the window's runs expire from GitHub from about late
  March 2027; regeneration after that depends on the sealed root or
  PP-1029's preservation.
- `test%3Aunit%3Atasks.json` is over jj's 2 MiB snapshot limit, so
  anyone snapshotting it anew needs D60's flag.

### Manual Testing Required:

1. After the `docs-site/` advisory fix merges into this stack:
  - [x] Run the bare `mise run` and confirm it exits 0, then tick the
        work item's `mise run` criterion and Phase 8's.

### Recommendations:

- None outstanding. The work item's status is closed by its own step.
