---
type: "plan-validation"
id: "2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving-validation"
title: "Validation Report: Make Prerelease Finalise Survive Main Moving Implementation Plan"
date: "2026-12-24T17:13:08+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving"
tags: ["build-system", "ci", "release", "prerelease", "git"]
last_updated: "2026-12-24T17:13:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Make Prerelease Finalise Survive Main Moving

### Implementation Status

✓ Phase 1: Read the push's outcome, and build the moving-remote harness -
Fully implemented
✓ Phase 2: Merge the built commit into a moved `main`, at most 4 pushes -
Fully implemented
✓ Phase 3: Fail closed on a conflict, naming the paths - Fully implemented
✓ Phase 4: Survive `main` moving while the push is in flight - Fully
implemented
✓ Phase 5: Teach the CI timing tool the new failures - Fully implemented

The one open item is criterion 8 of the work item, the maintainer's field
observation of real prereleases. It can only be judged after the change
merges, so it is not a gap in the implementation.

### Automated Verification Results

✓ `mise run check` passes
✓ `mise run test:unit:tasks` passes
✓ `mise run test:integration:tasks --filter "moving_main or test_release"`
passes
✓ The bare `mise run` exits 0 on the stack rebased onto `main@origin`
(`b2efb67`). The rebase conflicted only in the Linear sync state, which
was merged by key; PP-1033's entry is the only one that differs from
`main`.
✓ `jj diff --from main@origin --stat` lists no `.github/` file, and in
`tasks/release.py` it changes only `_publish`, the two finalise tasks'
calls and the two release kinds (criterion 7)

### Code Review Findings

#### Matches Plan:

- `tasks/shared/push_report.py` parses `--porcelain` per-ref output into a
  `PushReport` and `PushVerdict` with no I/O (D3, D13, D21).
- `tasks/shared/main_publication.py` holds the bounded loop
  (`MAXIMUM_PUSHES = 4`). It confirms every moved-`main` verdict by a
  fetch, a check that the tip moved on and a containment check (D10, D12).
  It merges with the new tip as first parent and B as second parent, with
  a `[skip ci]` message. The tag always stays on B. Every failure is under
  `MainPublicationError` and says what reached the remote.
- A stable release refuses a moved `CHANGELOG.md` through `FrozenFiles`,
  defined in `tasks/release.py` beside prepare (D2, D14).
- `_publish` creates, uploads and verifies the release from B's tree, and
  only then fast-forwards the checkout to the merge commit (D1).
- The code has no force, `+` refspec, rebase, amend, re-tag, unshallow or
  deepening (D4, D7).
- The CI timing signatures `main-kept-moving` and
  `built-commit-conflicts-with-main` come before `rejected-push`.
  `rejected-push` now also matches `non-fast-forward` (D6).
- The acceptance suite `test_finalise_onto_a_moving_main.py` runs every
  case for both finalise tasks against a real bare remote and a depth-1
  `file://` clone. The only exceptions are the CHANGELOG cases, which run
  each task for its own case.

#### Deviations from Plan:

- None of substance. The plan's implementation notes record the
  layout-v1 golden record digests that were refreshed for the new
  signature file.

#### Potential Issues:

- The wording of the in-flight rejection comes from git 2.56 behaviour
  seen locally. GitHub's receive-pack may word it differently. The first
  merge-path and in-flight logs will show the real wording (criterion 8).

### Manual Testing Required:

1. Field observation (criterion 8), after merge:
  - [ ] Record the date the fix reached `main` and the first prerelease
        run after it.
  - [ ] Count prerelease runs until the criterion's threshold is met, and
        confirm none failed because `main` moved.

### Recommendations:

- Merge, then begin the criterion 8 count. Correct Phase 4's reason lists
  if GitHub words the in-flight rejection differently.
