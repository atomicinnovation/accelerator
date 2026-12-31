---
type: "pr-review"
id: "395-review-1"
title: "[PP-1133] Run the macOS integration and E2E tests only on main"
date: "2026-12-30T17:59:00+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:395"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "safety", "test-coverage"]
review_number: 1
pr_number: 395
tags: ["ci", "github-actions", "macos"]
last_updated: "2026-12-30T17:59:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #395 - [PP-1133] Run the macOS integration and E2E tests only on main

**Verdict:** COMMENT

Safe to merge. The only failures this lets past a pull request are those that only the macOS integration or E2E tests show, which is the cost already accepted. Nothing gets easier on a push to `main`, in a prerelease or in a release. No critical or major findings, one minor and one suggestion. Neither blocks the merge.

### What was checked

- **Exclusion.** `main.yml` has two events. On `pull_request` the value is `macos-latest`. On `push` it is `none`, which matches no system, so both run. An event added later, such as `workflow_dispatch` or `merge_group`, would also run both.
- **`CI passed`.** It runs with `always()` and needs every result to be `success`. A failed, cancelled or skipped job fails it. It is the only check the ruleset requires. It passed on this pull request with only the Linux jobs of the two tests.
- **`prerelease`.** It needs all three test jobs, and its `if` has no status function, so any need that does not succeed stops it. `release` follows it through `approve-release`.
- **The new tests.** On a scratch copy, each of seven wrong or missing exclusions failed a test. So did dropping any of the three jobs from `prerelease` or `ci-passed`, and an `if` or `continue-on-error` on a test job.
- **The coverage check.** This pull request's own run, with `main` run 52694712179, has no missing test and no fallen lane. It still reports a loss when `main` loses either macOS job or one macOS lane, and when the pull request loses its Linux integration job or its macOS unit job.
- **The experiment harness.** It replaces the whole matrix with its own, so the accepted `exclude` cannot remove a system from an experiment.

### Strengths

- Leaving the jobs out of the matrix, rather than skipping them with an `if`, keeps the strict gate as it was.
- An unknown exclusion expression fails the test, so a changed condition cannot pass unread.
- The ledger names each lane and check, for pull requests only, so `main` is still held to the full baseline.

### Findings

- **Minor**, correctness: a replacement test whose lane is removed from every pipeline is accepted without being seen in any run. No ledger entry does this today.
- **Suggestion**, test coverage: no test holds the `if` of `prerelease`.

### Not proved here

Only the first push to `main` after the merge can show all six test jobs running there.

## Inline Comments

### `tasks/shared/baseline_coverage/references.py:169` — A replacement can be accepted without being seen anywhere

**Severity**: minor | **Confidence**: high | **Lens**: correctness

When the ledger removes the replacement's lane from every pipeline, this condition skips them all. The old test is then reported as "replaced by a gate change", although no run shows the new one. A test with no replacement is reported as missing in the same state.

I tried it on a scratch copy: a replacement everywhere, its lane removed on every run in both pipelines, and the new test in no run. The result was "replaced by a gate change" with no reason given.

No entry does this today. Every lane removed on every run is removed from pull requests only, and `main` still expects the replacement. So it hides nothing now. A later fix could also require one counted sighting of the replacement in some pipeline.

### `tests/unit/tasks/test_workflows.py:1010` — Hold the `if` of `prerelease` too

**Severity**: suggestion | **Confidence**: high | **Lens**: test-coverage

The test holds that `prerelease` needs the three jobs, but not that it obeys them. On a scratch copy I changed its `if` to `always() && github.event_name == 'push'`. A prerelease would then run after a failed macOS job, and all 91 tests in this file still passed.

The gap is older than this pull request. It matters more now, because `main` is the only place that runs these macOS tests. One line would close it: `assert jobs["prerelease"]["if"] == PUSH_ONLY`.

## Per-Lens Results

### Correctness

**Summary**: the exclusion gives the right systems for both events, and the harness and coverage changes do what they say.

**Comments**: the replacement that is never seen (minor).

### Safety

**Summary**: the gate, the prerelease and the release still stop on every result but success. Nothing fails open.

**Comments**: none.

### Test Coverage

**Summary**: the tests catch a wider exclusion and a dropped need. They do not hold the `if` of `prerelease`.

**Comments**: the `if` of `prerelease` (suggestion). Three more losses also pass this test file, all older than this pull request: a `runs-on` fixed to Linux, and an `if` or `continue-on-error` on the test step itself.
