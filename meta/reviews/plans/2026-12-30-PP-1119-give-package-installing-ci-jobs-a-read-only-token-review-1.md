---
type: "plan-review"
id: "2026-12-30-PP-1119-give-package-installing-ci-jobs-a-read-only-token-review-1"
title: "Plan Review: Give Package-Installing CI Jobs a Read-Only Token Implementation Plan"
date: "2026-12-30T07:09:21+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-30-PP-1119-give-package-installing-ci-jobs-a-read-only-token"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["security", "test-coverage", "correctness", "code-quality"]
review_number: 1
review_pass: 2
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T07:09:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Give Package-Installing CI Jobs a Read-Only Token Implementation Plan

**Verdict:** COMMENT

The plan is a small, sound least-privilege change, written test first. Its
claims about the workflows and the workflow model match the code. No lens
found anything critical or major; the findings sharpen the guard's own tests
and the check that waits for the merge.

### Cross-Cutting Themes

- **The harness check has no outcome for an early stop** (flagged by: test
  coverage, correctness) — the work item says to repeat the check on the next
  push run, and the plan left that out.
- **The guard's first test is loose** (flagged by: test coverage, code
  quality) — it checks membership because the five jobs still offend when it
  is written, and nothing tightened it afterwards.

### Findings

#### Critical

None.

#### Major

None.

#### Minor

- 🔵 **Test Coverage**: The guard's tests rely on the live `main.yml`, so one
  is loose and one case is only covered incidentally
  **Location**: Phase 1, Section 1
  That the guard ignores a job that installs nothing rested on
  `approve-release` happening to declare no permissions.
- 🔵 **Code Quality**: The new tests land under an unrelated section banner
  **Location**: Phase 1, Section 1
  Above `_PINNED_ACTION` is inside the runtime assembly and smoke section.

#### Suggestions

- 🔵 **Test Coverage, Correctness**: The harness check omits the work item's
  repeat instruction
  **Location**: Phase 1, Manual Verification
- 🔵 **Code Quality**: The membership assertion is only needed until the
  workflow is edited
  **Location**: Phase 1, Section 1
- 🔵 **Security**: The guard accepts an explicit `write-all` on an installing
  job
  **Location**: Phase 1, Section 1

### Strengths

- ✅ Each job gets exactly the scope `build-docs` already uses with the same
  checkout and install steps.
- ✅ The guard finds installing jobs by their `jdx/mise-action` step, so a new
  one is covered without editing a list.
- ✅ It reuses the existing workflow model, which treats an empty
  `permissions:` as the default and `permissions: {}` as declared.
- ✅ An exact check on the five jobs stops any of them being widened later.
- ✅ The expected failures are stated case by case, and the CI logs, not the
  unit tests, are the evidence that the token is sufficient.

### Recommended Changes

1. **Test that the guard ignores a job that installs nothing** (addresses:
   the guard's tests rely on the live `main.yml`)
2. **Tighten the first test once the jobs are narrowed** (addresses: the
   membership assertion)
3. **Give the tests their own section** (addresses: the unrelated banner)
4. **Carry over the repeat rule** (addresses: the harness check)
5. **State that `write-all` is out of scope, with the reason** (addresses:
   the guard accepts `write-all`)

## Per-Lens Results

### Security

**Summary**: Sound hardening. Exactly these five installing jobs lack
permissions, none passes the token to a step beyond the mise install, and all
set `persist-credentials: false`.

**Findings**:

- **Suggestion, high confidence** — Phase 1, Section 1. The guard flags only
  the repository default, so `permissions: write-all` on another or a future
  installing job would pass. Optionally reject `is_write_all` too; leaving it
  out is reasonable given the scope.

### Test Coverage

**Summary**: The strategy is proportionate: a guard over every workflow file,
exact assertions for the five jobs, and direct tests of the guard.

**Findings**:

- **Minor, high confidence** — Phase 1, Section 1. The first test can only
  assert membership, and the rule that a job installing nothing is ignored
  has no test of its own. If `approve-release` later declared permissions,
  dropping the install condition would fail no test.
- **Suggestion, high confidence** — Manual Verification. The harness check
  does not say to repeat it if a job stops before the smoke-check step.

### Correctness

**Summary**: The predicate separates declared, inherited and absent
permissions correctly, and the six predicted failures follow from the tests.

**Findings**:

- **Suggestion, medium confidence** — Manual Verification. The harness check
  has no outcome for a job that stops before its smoke step.

### Code Quality

**Summary**: The guard is a pure function over an existing model, and its
names state the intent without comments.

**Findings**:

- **Minor, high confidence** — Phase 1, Section 1. The tests are filed under
  the runtime smoke jobs' banner. Give them their own, just before
  `Pull-request contention`.
- **Suggestion, medium confidence** — Phase 1, Section 1. After the workflow
  edit, change the membership check to the exact list.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30T07:09:21+00:00

**Verdict:** APPROVE

The same four reviewers read the revised plan again.

### Previously Identified Issues

- 🔵 **Test Coverage**: The guard's tests rely on the live `main.yml` —
  Resolved. A new test takes the permissions off `deploy-docs`, which installs
  nothing, and checks that the guard ignores it.
- 🔵 **Code Quality**: The new tests land under an unrelated section banner —
  Resolved. They have their own section.
- 🔵 **Test Coverage, Correctness**: The harness check omits the repeat
  instruction — Resolved.
- 🔵 **Code Quality**: The membership assertion is only needed until the
  workflow is edited — Resolved. Section 4 replaces it with the exact result.
- 🔵 **Security**: The guard accepts an explicit `write-all` — Declined, and
  the reviewer accepted that. The work item leaves the breadth of declared
  permissions out of scope, no workflow uses `write-all`, and the plan now
  says so.

### New Issues Introduced

None.

### Assessment

The plan is ready to implement. Its revised code was run in a scratch copy of
the repository: exactly the six expected cases failed before the workflow
edit, and all 81 tests in `test_workflows.py` passed after it. Removing the
guard's install condition made the new `deploy-docs` test fail, as it should.
