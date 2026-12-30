---
type: "plan-validation"
id: "2026-12-26-PP-1022-redesign-release-guard-validation"
title: "Validation Report: Redesign Release-Guard as a Test-Loopback Canary Implementation Plan"
date: "2026-12-28T10:44:04+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-26-PP-1022-redesign-release-guard"
tags: ["build-system", "ci", "release-guard", "test-loopback", "gate-change"]
last_updated: "2026-12-30T10:53:06+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Redesign Release-Guard as a Test-Loopback Canary Implementation Plan

### Implementation Status

✓ Phase 1: Draft the design note - Fully implemented
✓ Phase 2: The user's approval point - Fully implemented
✓ Phase 3: Fresh baseline, final macOS figures and the prediction - Fully implemented
✓ Phase 4: Share the test-loopback seam - Fully implemented (PR #347, PP-1079)
✓ Phase 5: Implement the gate change, test first - Fully implemented; its
three manual cross-compile records are copied into the pull request
description, which lists them
✓ Phase 6: The experiment - Implemented; step 4 (`measure:check-coverage`
over the arms) cannot run, since the tool counts no experiment run, and the
mapping was checked by hand on every candidate repetition
✓ Phase 7: Pull-request ready - Fully implemented: the user approved
PR #358, which merged on 2026-12-28 as `d66ee540`. The follow-through
after merge is complete (2026-12-30): the named runs per OS, the three
post-merge prereleases, none firing the 22 s falsifier, the asset scan's
accepted stand-in evidence, the coverage check and both post-merge
comparisons are recorded. Both comparisons have a shortfall; the user
declined both reverts

### Automated Verification Results

✓ Bare `mise run` exits 0 at `18a5e353` (719 s; `test:unit:tasks` 12966
passed, 1 skipped); the commits after it change only `meta/`
✓ After the response to PR #358's first review, bare `mise run` exits 0
again (684 s; `test:unit:tasks` 13012 passed, 1 skipped), with
`test:integration:release-guard` passing 13 tests
✓ `mise run fix` made no change to the tree
✓ Every active Decision Log entry's `Enforced at` anchor appears on exactly
one line of its file, after D25's and D30's anchors were repointed
✓ `accelerator corpus frontmatter validate` passes on PP-1022, PP-1079 and
PP-1014
✓ `cargo metadata --locked` accepts the lockfile after the canary's entry
moved to `1.24.0-pre.145`
✓ `measure:check-coverage`, offline on 2026-12-30 over runs
52288254054/1, 52295065038/3 and 52339719958/1: `Coverage: holds`
✓ On 2026-12-30, on `main` at `5d8825a9` with only `meta/` changed:
`mise run fix` and `mise run check` exit 0, and `test:unit:tasks`
filtered to the ledger, coverage and inventory tests passes (1876). Bare
`mise run` was not repeated

### Code Review Findings

#### Matches Plan:

- The canary lane, fidelity check, build-stamp checks on the host and four
  staged launchers, `greppable` on the build timestamp, the cross-compiled
  canary scan and the widened cache rule are on the branch, as Phase 5's
  Progress records
- `guarded_release_check` and its five cases are unchanged; the lane keeps
  its name, task, job and target dir
- No job, task, cache key or required check is added; `prerelease` and
  `release` reach `test-integration` through `needs` with no `always()`
- Both OSes accepted under PP-1063's rule: ubuntu fast class 324 → 245 s,
  macOS 727 → 534 s, the latter on the user's decision of 2026-12-28 (D31)

#### Deviations from Plan:

- The measured candidates (`8f439ddf`, `9d239782`) differ from the merged
  revision in four `tasks/ci_experiment/` import lines (D27)
- The two OSes were measured on different `main` bases (D29)
- Step 4 of Phase 6 was done by hand, not by `measure:check-coverage`
- The pull-request comparison's before side is the 12-run fresh
  baseline, not the 8 runs before the merge (D44)
- The merge-to-prerelease comparison is judged by working time, without
  queue and lock waits, on the user's decision, where Requirement 5 says
  elapsed time; and against 6 like-for-like runs before the merge, not 8
  (D50)

#### Potential Issues:

- Merge to prerelease got slower: against the 6 like-for-like runs,
  median working time rose from 3383 s to 3538.5 s, 155.5 s, over the
  42 s limit. The "Create prerelease" job's median fell by 88 s and the
  macOS unit job's rose by 154 s. About 97 s is put down to PR #358's
  known cost in `test:unit:tasks`, from the pull-request comparison; it
  was not measured again in these runs and cannot be taken off the 154 s,
  because 2 of the 8 later runs already carry its fix. How much of the
  rise is unexplained is not quantified. The user declined the revert on
  2026-12-30 when told that about 57 s was not explained, a figure the
  review of PR #386 then showed does not hold. The user confirmed the
  decision the same day on the corrected figures (D51)
- The canary and seam's unit time inside the shipped cross-compiles was
  21.2 s locally, above its 0–15 s share of the release-path prediction;
  the 22 s falsifier on the separately timed work judges the first three
  post-merge prereleases
- The ubuntu slow class is untested
- The new release-path checks are shown working only on prereleases. The
  `release` job calls the same functions, but has not run since the
  merge, and no open item names these checks for the first stable
  release. PP-1044 already reads that release's log for its cache fix, so
  it is the natural place to add them

### Manual Testing Required:

1. Before merge:
  - [x] The user approves the pull request, by an approving review or a
        dated line in the design note
2. After merge:
  - [x] A named post-change run per OS passes the lane
  - [x] `measure:check-coverage` over named post-change pull-request and
        `main` runs reports nothing unaccounted for
  - [x] The last prerelease before merge and the first after scan the same
        assets (the asset lists match; the user accepted the stand-in
        evidence for the silent scan on 2026-12-28)
  - [x] The first post-merge prerelease log shows the host launcher check,
        the four-launcher build-stamp check and the cross-compiled canary
        scan on all four triples
  - [x] The separately timed release-path work stays within 22 s in each
        of the first three post-merge prereleases
  - [x] The pull-request comparison over 8 runs each side, and the
        merge-to-prerelease comparison over 8 `main` runs each side

### Recommendations:

- Close the plan and PP-1022, with the two shortfalls on record: every
  PP-1022 criterion is met or decided by the user. Two of the plan's
  Phase 6 boxes stay unticked on purpose, step 4 and its success
  criterion, `measure:check-coverage` over the experiment's own runs. The
  tool counts no experiment run, so the mapping was checked by hand
