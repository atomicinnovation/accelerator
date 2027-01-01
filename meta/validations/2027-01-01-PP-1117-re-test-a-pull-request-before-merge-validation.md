---
type: "plan-validation"
id: "2027-01-01-PP-1117-re-test-a-pull-request-before-merge-validation"
title: "Validation Report: Re-Test a Pull Request Before Its Merge Implementation Plan"
date: "2027-01-01T18:24:06+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2027-01-01-PP-1117-re-test-a-pull-request-before-merge"
tags: ["skills", "orchestration", "land-pr", "ci"]
last_updated: "2027-01-01T18:24:06+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Re-Test a Pull Request Before Its Merge

Validated in the session that wrote the code, on the line as moved onto
`main` at `fbedce03b7c4`. Six criteria of the work item are to be checked by
reading a document in review. They stay open until somebody else has read them.

### Implementation Status

- Phase 1, which merges make a result stale: fully implemented
- Phase 2, the watch ends as stale: fully implemented
- Phase 3, watches take turns: fully implemented
- Phase 4, two re-tests, then the user: fully implemented
- Phase 5, check again what waits for the user's merge: fully implemented
- Phase 6, the second fetch, a rehearsal and the close: fully implemented

### Automated Verification Results

| Command | Result |
|---|---|
| `orchestrate-work` tests, alone | 829 passed |
| `land-pr` tests, alone | 211 passed |
| `report-progress` tests, alone | 70 passed |
| `mise run fix` | exit 0, no file changed |
| `mise run check` | exit 0 |
| `mise run` | exit 0, no file changed |
| `accelerator config context --skill land-pr` | names `meta/` and `.accelerator/state/` |

`orchestrate-work/SKILL.md` has 19,155 bytes, below the 19,300 of the plan.
Each `Enforced at` anchor of the Decision Log is on exactly one line of its
file, and each test that it names exists.

### The Recorded Case on GitHub

The real `GitHub` class, with read-only calls, compared #371 at
`a9d6826d9ed5` and its run 52651989110 with #374. It named #374, with
`task_source_scan.py` and its test.

### The Rehearsal

The real scripts ran against a stand-in for `gh`. Nothing reached GitHub. The
updates were made by changing the stand-in's pull request, not by `/land-pr`.

| Case | How it ended |
|---|---|
| One stale end | 10, `re-test 1`, `dispatch a update`, a new watch, merged |
| Two watches started together | one merged; the other waited for its turn, then ended with 10 |
| A third stale end, re-test once more | the question, then `re-test 3`, and merged |
| A third stale end, merged as it stands | a landing did not start its watch; after the user's merge it was reported as merged |
| A third stale end, paused | blocked over a landing; after the release the watch ended with 10, and the same question came |
| A related landing while the user's merge is awaited | the watch started again and ended with 10 |
| An unrelated landing while the user's merge is awaited | the watch started again and ended as ready, with nothing to ask |

### Code Review Findings

#### Matches Plan

- Each rule is in the one place that the plan gives it.
- Every line that Appendix B adds is in its document.

#### Deviations from Plan

The plan lists them under "Deviations While Implementing". The one that changes
behaviour: an answer of GitHub that is no JSON, and a list of the base's runs
that cannot be read, now count as an outage and are tried again. Before, they
ended the watch with 7.

#### Potential Issues

- When the user has merged and the watch reports it, the wait for that merge
  stays in the register until the coordinator releases it. Each tick prints
  `check` for it until then. The rules say to release it when the user says so,
  but the row for `merged` does not mention it.

### Criteria of the Work Item

- **Proved by tests or commands**: 1 to 17, 22, 25 and 26, as the plan's table
  "Criteria and Evidence" says.
- **Left open for the review**: 18, 19, 20, 21, 23 and 24. Document tests cover
  their main points, and the author of the change read them against the
  Requirements.

### Manual Testing Required

- [ ] Read `landing.md`, section 5 of `orchestrate-work/SKILL.md`,
      `land-pr/SKILL.md`, `briefs.md` and the glossary for the six open criteria

### Recommendations

- Mark the waits for the user's merge in any open run, as the plan's Migration
  Notes say, before the new scripts are used.
- Stop each watch that runs from an older checkout first: it takes no turn.
