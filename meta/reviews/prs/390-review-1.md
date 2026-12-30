---
type: "pr-review"
id: "390-review-1"
title: "[PP-1119] Give the package-installing CI checks a read-only token"
date: "2026-12-30T12:18:38+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:390"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "test-coverage", "documentation"]
review_number: 1
pr_number: 390
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T12:18:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #390 - [PP-1119] Give the package-installing CI checks a read-only token

**Verdict:** COMMENT

The change does what it says. Exactly five jobs gain `contents: read`, nothing else in `main.yml` changes, and no step in those jobs needs more. The guard catches the mistake it was written for. The findings are one small gap in what the documents say about `main`, and two suggestions. None needs to hold the merge.

### Strengths

- ✅ **The narrowing is exact.** Parsed, `main.yml` differs from `main`'s only by the five `permissions:` blocks. `approve-release`, `prerelease` and `release` are the same.
- ✅ **The pull request jobs show the narrower token.** The logs of `check-build-system`, `check-docs`, `check-supply-chain` and `check-visualiser-frontend` list only `Contents: read` and `Metadata: read`. All four passed.
- ✅ **It matters more than the description claims.** On `main` the step that withdraws mise's copy of the token is skipped, so later steps, npm scripts included, have the token in their environment. Until now that token could write to almost everything.
- ✅ **The guard works on the real file.** Removing `permissions:` from any of the 18 installing jobs makes it name that job and no other. A new installing job without permissions is named too, and so is one with an empty `permissions:` key.
- ✅ **The tests would notice a broken guard.** Five deliberate faults in the guard each failed at least one of its three tests.
- ✅ **The description is honest about `check-measure-harness`.** It runs only on pushes and may fail without failing the run, so its logs have to be read after the merge.

### General Findings

- 🔵 **Security** (note, outside this change): eight check and test jobs still run third-party packages with `actions: write`: `test-unit`, `test-integration`, `test-e2e`, `test-visual-regression`, `check-visualiser-server`, `check-cli`, `check-architecture` and `check-attribution`. A rule requires it, so that the cargo guard can delete a bad cache. On `main` all eight leave the token readable by later steps. That scope can delete caches, and `test-e2e` on macOS uses the same `mise-v1` cache prefix as `prerelease` and `release`, which restore it before they sign. A compromised package that deleted that cache, and could also save a new one, could put its own tools into a release job. This was so before this pull request. A separate cache prefix for the release jobs would be a cheap first step.
- 🔵 **Security** (note, outside this change): the repository's default token permission is still `write`, and Actions may approve pull requests. A new job that the guard cannot see starts with that token. Only the maintainer can change the setting, and the work item leaves it out on purpose.

## Inline Comments

### `meta/prs/390-description.md:73-77` — The pull request run does not cover how these four jobs run on `main`

**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

The text says the four jobs' success here shows that the narrower token is enough for them. It shows that for a pull request run. Two things differ on `main`:

- The "Withdraw mise's copy of the job token" step is skipped there, so every later `mise run` uses the token. Here those steps ran with it blank.
- All four restored mise's cache here, so neither a full install nor a cache save was tried with this token.

**Impact**: The risk is low. `smoke-runtime` installs and saves its cache with no granted permission at all. But a reader would think only `check-measure-harness` is left to check on `main`, and a failure in any of these four would block the prerelease.

**Suggestion**: Say that the first `main` run also confirms these four, and that their result is enough to read, because they do fail the run. The work item's line that the jobs' tasks "read no token" needs the same care: on `main`, mise itself reads it.

---

### `tests/unit/tasks/test_workflows.py:790-791` — A rule for every job, with one named exception, would close the guard's blind spots

**Severity**: suggestion | **Confidence**: high | **Lens**: security

🔵 **Security**

The guard sees a job only through a direct `jdx/mise-action` step. I tried four other jobs with no permissions, and it passed them all: `actions/setup-node` with `npm ci`, a local composite action, a call to a reusable workflow, and the same action spelled `JDX/mise-action`. No job does any of this today, and the description says so.

**Impact**: The next job that installs packages another way gets the write-everything default, and nothing reports it.

**Suggestion**: Require every job to declare permissions, except a named set that holds only `approve-release`. The plan rejected the wider rule because it would fail on that job. A named exception avoids that and leaves the job as it is. This can be a follow-up.

---

### `meta/prs/390-description.md:98-99` — Adding a permission also means changing the test

**Severity**: suggestion | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

This says to add only the missing permission and keep the block. `test_a_check_that_only_reads_the_code_holds_a_read_only_token` holds each of the five jobs to exactly `contents: read`, so that fix fails until the job leaves `READ_ONLY_CHECKS`.

**Impact**: Someone fixing a broken `main` in a hurry would meet a second failure.

**Suggestion**: Add "and take the job out of `READ_ONLY_CHECKS`, with a test for its new permissions".

## Per-Lens Results

### Security

**Summary**: The five jobs now hold the least they need. The remaining exposure is in jobs this change leaves alone, and is given as notes.

**Comments**: the guard's blind spots (suggestion).

**General Findings**: `actions: write` in eight jobs, and the repository default (notes).

### Correctness

**Summary**: The parsed diff is exactly five `permissions:` blocks. Checkout needs `contents: read`. No step in the five jobs uploads an artifact, calls the checks API or is given a token by name, other than mise's install.

**Comments**: none.

### Test Coverage

**Summary**: The guard's tests failed for each of five deliberate faults: always installing, never installing, returning nothing, ignoring workflow permissions and ignoring permissions. The exact test pins the five jobs. All 81 tests in the file passed.

**Comments**: none.

### Documentation

**Summary**: The claims checked against the code, the logs and the sync record hold, apart from what a pull request run proves for four of the jobs.

**Comments**: the `main` difference (minor), and the test to change when a job needs more (suggestion).
