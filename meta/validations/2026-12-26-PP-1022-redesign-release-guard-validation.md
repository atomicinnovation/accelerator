---
type: "plan-validation"
id: "2026-12-26-PP-1022-redesign-release-guard-validation"
title: "Validation Report: Redesign Release-Guard as a Test-Loopback Canary Implementation Plan"
date: "2026-12-28T10:44:04+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-26-PP-1022-redesign-release-guard"
tags: ["build-system", "ci", "release-guard", "test-loopback", "gate-change"]
last_updated: "2026-12-28T18:10:00+00:00"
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
⚠️ Phase 6: The experiment - Implemented; step 4 (`measure:check-coverage`
over the arms) cannot run, since the tool counts no experiment run, and the
mapping was checked by hand on every candidate repetition
⚠️ Phase 7: Pull-request ready - Implemented: the user approved PR #358,
which merged on 2026-12-28 as `d66ee540`; of the follow-through after
merge, the named runs per OS and prerelease 1 are recorded, and the
coverage check, the asset scan's acceptance, prereleases 2 and 3 and the
post-merge comparisons are pending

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

#### Potential Issues:

- The canary and seam's unit time inside the shipped cross-compiles was
  21.2 s locally, above its 0–15 s share of the release-path prediction;
  the 22 s falsifier on the separately timed work judges the first three
  post-merge prereleases
- The ubuntu slow class is untested

### Manual Testing Required:

1. Before merge:
  - [x] The user approves the pull request, by an approving review or a
        dated line in the design note
2. After merge:
  - [x] A named post-change run per OS passes the lane
  - [ ] `measure:check-coverage` over named post-change pull-request and
        `main` runs reports nothing unaccounted for
  - [ ] The last prerelease before merge and the first after scan the same
        assets (the asset lists match; the silent scan's evidence waits on
        the user's acceptance)
  - [x] The first post-merge prerelease log shows the host launcher check,
        the four-launcher build-stamp check and the cross-compiled canary
        scan on all four triples
  - [x] The separately timed release-path work stays within 22 s in each
        of the first three post-merge prereleases: 15.6 s (an upper
        bound, from buffered timestamps), 5.6 s and 4.6 s, read as
        defined (2026-12-29)
  - [ ] The pull-request comparison over 8 runs each side, and the
        merge-to-prerelease comparison over 8 `main` runs each side

### Recommendations:

- Keep PP-1022 in progress until the follow-through is recorded in the
  ledger iterations
- Keep the plan's status open until then; this validation is `partial`
  only because of items that cannot happen before merge
