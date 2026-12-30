---
type: "plan-validation"
id: "2026-12-29-PP-1110-read-every-lanes-test-layout-in-the-changes-the-test-file-rule-validation"
title: "Validation Report: Read Every Lane's Test Layout in the Changes-the-Test-File Rule Implementation Plan"
date: "2026-12-30T02:17:21+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-29-PP-1110-read-every-lanes-test-layout-in-the-changes-the-test-file-rule"
tags: ["build-system", "baseline-coverage", "measurement"]
last_updated: "2026-12-30T02:17:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Read Every Lane's Test Layout in the Changes-the-Test-File Rule

### Implementation Status

✓ Phase 1: An explicit layout decision for every lane - Fully implemented
✓ Phase 2: The Playwright layout - Fully implemented
✓ Phase 3: The nextest layout - Fully implemented
✓ Phase 4: The libtest layout - Fully implemented

### Automated Verification Results

✓ `mise run test:unit:tasks`: 13372 passed, 1 skipped. This holds every test the four phases' filters name
✓ `mise run build-system:check` exits 0
✓ `mise run measure:check-coverage -- --run 52288254054/1 --run 52295065038/3 --run 52339719958/1` exits 0: no missing reference or check, no fallen lane count, no malformed ledger entry, and the 7 recorded renames all accepted. PP-1095's validation recorded the same outcome before this change
✓ Bare `mise run` exited 0 in the implementation session, on the same code; it was not repeated for this report

That the new tests failed before their code was not re-checked: it is the implementation session's record.

### A Check Against the Real Tree

A scratch script, not kept, looked up every reference of the committed inventory through the live jj history, at the baseline commit, and read the file each lookup named:

- `test:unit:cli`: all 17,695 references (both operating systems) name a file that holds the test function's name
- `test:unit:visualiser` and `test:integration:visualiser`: the same for all 1,480 and 292
- Playwright, Vitest and pytest: each named file is in the parent tree, except for 1,590 `test:unit:tasks` references in the 30 `ci_timing` test files the baseline commit itself adds
- the only references with no layout are the 316 of the two design automation lanes and `test:integration:fixture-size`
- no identity failed to fit its layout

### Code Review Findings

#### Matches Plan:

- `test_layouts.py` decides a layout, or none, for each of the 25 `LANE_RUNNERS` lanes, and guard tests in both directions name a lane found on one side only
- The judge receives `TestLayouts` and knows nothing of Cargo. The rule names every lookup outcome and ends in `assert_never`
- The nextest layout reads the crate map and the paths from the recorded commit's first parent, so a commit that deletes a whole crate is accepted
- Only the modules of the target's own root file are searched, as Requirement 2 and D13 say
- A lane whose identities name their files reads no tree, and each commit's tree is read once for all its references
- `--removed` and `--renamed` arguments are still not held to the rule
- PP-1095's pytest and Vitest tests keep their expectations. Two of them only pass the new `test_layouts` argument
- `tasks/README.md` describes the five layouts and the three kinds of rejection as the code behaves

#### Deviations from Plan:

- `candidate_files` and `CandidateTestFiles` became `file_of` and `TestFile`, as Phase 3 foresaw
- The parent trees are shared between the Rust layouts through `ParentWorkspaces`, recorded as D15

#### Potential Issues:

- The visualiser server's directory is a constant, so a record at a commit whose parent held it elsewhere is rejected as not locatable (D14)
- A `path` set on a `[[bin]]` or `[[test]]`, and a `#[path]` module, are not followed. The plan leaves both out, and the README says so
- The remedy for a libtest file that cannot be located mentions the `cli/` workspace, whose manifests that layout does not read. The words still point at the right tree

### Manual Testing Required:

None. The plan's manual checks, the README against the code and the coverage check's unchanged outcome, were repeated for this report.

### Recommendations:

- None before the pull request
