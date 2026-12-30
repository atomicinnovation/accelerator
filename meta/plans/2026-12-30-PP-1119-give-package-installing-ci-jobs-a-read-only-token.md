---
type: "plan"
id: "2026-12-30-PP-1119-give-package-installing-ci-jobs-a-read-only-token"
title: "Give Package-Installing CI Jobs a Read-Only Token Implementation Plan"
date: "2026-12-30T07:05:04+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1119"
parent: "work-item:PP-1119"
tags: ["ci", "security", "github-actions"]
revision: "21d9b11597290f6f3299d30d3a7ce7eca32435c1"
repository: "accelerator"
last_updated: "2026-12-30T07:09:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Give Package-Installing CI Jobs a Read-Only Token Implementation Plan

## Overview

Five jobs in `.github/workflows/main.yml` install third-party packages while
holding the repository's default token, which can write. This plan gives each
one `contents: read` and adds a test that fails when any installing job is
left with the default. It is one phase, written test first.

## Current State Analysis

- `check-build-system`, `check-supply-chain`, `check-visualiser-frontend`,
  `check-measure-harness` and `check-docs` in `main.yml` have a
  `jdx/mise-action` step and no `permissions:`. The workflow declares none
  either, so they get the repository's default.
- Every other installing job in `main.yml`, and the one job in
  `runtime-pin-guard.yml`, declares its permissions.
- `approve-release` declares none but installs nothing, so it is out of
  scope.
- No existing test covers a job that declares no permissions.

## Desired End State

Each of the five jobs declares exactly `contents: read`, and
`tests/unit/tasks/test_workflows.py` fails, naming the job, when a job with a
`jdx/mise-action` step in any workflow file holds the default.

### Key Discoveries:

- `tasks/ci_experiment/workflow.py` already models what the guard needs:
  `Job.effective_permissions` falls back to the workflow's permissions, and
  `Permissions.is_repository_default` is true when neither declares any.
  `MISE_ACTION` names the action, and `Step.action` drops the pinned commit.
  Other tests in `tests/unit/tasks` already import from this module.
- `test_every_mise_action_installs_the_mise_floor` in
  `tests/unit/tasks/test_workflows.py` shows the pattern for a test over every
  workflow file.
- `contents: read` is enough for all five jobs. The evidence is in the work
  item's Technical Notes. The strongest is `smoke-runtime`, which declares
  `permissions: {}` and still installs mise's tools and saves its cache.
- `main.yml` puts a job's `permissions:` straight after `runs-on:`.

These tests and the workflow edit were tried in a scratch copy of the
repository. Before the edit, the six expected cases failed. After it, all 81
tests in `test_workflows.py` passed, as did the CI experiment, rust-cache,
job-token and continue-on-error workflow tests.

## Decisions

- 2026-12-30, coordinator: the item covers all five jobs. The user's test
  cannot pass without `check-supply-chain` and `check-visualiser-frontend`.
- 2026-12-30, coordinator: `approve-release` stays untouched. The user keeps
  the release approval to themselves.

## What We're NOT Doing

- Changing the repository's default token permission.
- Adding permissions to `approve-release`.
- Judging how broad a declared permission is, `write-all` included. No
  workflow uses `write-all`, and the five jobs are held to an exact set.
- Detecting packages installed without `jdx/mise-action`. No job does that
  today.
- Changing generated CI experiment workflows, which already set their own
  permissions.

## Implementation Approach

The guard's tests come first, then the guard, which then fails on the real
`main.yml` and names the five jobs. The workflow edit makes it pass. The test
and the edit land together, because the guard fails without the edit.

## Phase 1: Guard and narrow the installing jobs' tokens

### Changes Required:

#### 1. Test the guard, then write it

**File**: `tests/unit/tasks/test_workflows.py`

Import the workflow model beside the other `tasks` imports:

```python
from tasks.ci_experiment.workflow import MISE_ACTION, Workflow
```

Just before the `Pull-request contention` banner, start a section for these
tests, in the file's existing style. Add three tests of the guard and run
them. They fail because the guard does not exist:

```python
# --- Job token permissions ---------------------------------------------


def _main_workflow_without_permissions_on(job_name):
    workflow = Workflow.load(WORKFLOW.read_text())
    del workflow.document["jobs"][job_name]["permissions"]
    return workflow


def test_the_permissions_guard_names_an_installing_job_that_declares_none():
    workflow = _main_workflow_without_permissions_on(DOCS_BUILD_JOB)

    assert DOCS_BUILD_JOB in _installing_jobs_holding_the_default_token(
        workflow
    )


def test_the_permissions_guard_ignores_a_job_that_installs_nothing():
    workflow = _main_workflow_without_permissions_on(DOCS_DEPLOY_JOB)

    assert DOCS_DEPLOY_JOB not in _installing_jobs_holding_the_default_token(
        workflow
    )


def test_the_permissions_guard_accepts_permissions_set_for_the_workflow():
    workflow = _main_workflow_without_permissions_on(DOCS_BUILD_JOB)
    workflow.document["permissions"] = {"contents": "read"}

    assert _installing_jobs_holding_the_default_token(workflow) == []
```

The first test checks membership only because the five jobs still offend at
this point. Section 4 tightens it.

Then add the guard above them, under the banner, and all three tests pass:

```python
def _installs_packages(job):
    return any(step.action == MISE_ACTION for step in job.steps)


def _installing_jobs_holding_the_default_token(workflow):
    return [
        job.id
        for job in workflow.jobs.values()
        if _installs_packages(job)
        and job.effective_permissions.is_repository_default
    ]
```

#### 2. Run the guard over the real workflows

**File**: `tests/unit/tasks/test_workflows.py`

Add both tests below to the end of the same section. The first fails for
`main.yml`, naming the five jobs, and passes for `runtime-pin-guard.yml`. The
second fails for each job:

```python
@pytest.mark.parametrize(
    "workflow_path",
    workflow_paths(REPO_ROOT / ".github/workflows"),
    ids=lambda path: path.name,
)
def test_every_job_that_installs_packages_declares_its_permissions(
    workflow_path,
):
    workflow = Workflow.load(workflow_path.read_text())

    assert _installing_jobs_holding_the_default_token(workflow) == []


READ_ONLY_CHECKS = (
    "check-build-system",
    "check-docs",
    "check-measure-harness",
    "check-supply-chain",
    "check-visualiser-frontend",
)


@pytest.mark.parametrize("job_name", READ_ONLY_CHECKS)
def test_a_check_that_only_reads_the_code_holds_a_read_only_token(wf, job_name):
    assert wf["jobs"][job_name].get("permissions") == {"contents": "read"}
```

#### 3. Narrow the five jobs

**File**: `.github/workflows/main.yml`

In each of the five jobs, add this straight after `runs-on:`, and change
nothing else:

```yaml
    permissions:
      contents: read
```

#### 4. Tighten the guard's first test

**File**: `tests/unit/tasks/test_workflows.py`

With the five jobs narrowed, the job under test is the only offender, so
replace the membership check with the exact result:

```python
def test_the_permissions_guard_names_an_installing_job_that_declares_none():
    workflow = _main_workflow_without_permissions_on(DOCS_BUILD_JOB)

    assert _installing_jobs_holding_the_default_token(workflow) == [
        DOCS_BUILD_JOB
    ]
```

### Success Criteria:

#### Automated Verification:

- [x] Before step 3, `mise run test:unit:tasks --filter 'test_workflows'`
      fails for exactly six cases: the guard on `main.yml` and the five
      read-only checks
- [x] After step 3, the same command passes, and again after step 4
- [x] The build system checks, `actionlint` included, pass:
      `mise run build-system:check`
- [x] The diff of `.github/workflows` holds only the five `permissions:`
      blocks
- [x] The full local run exits 0: `mise run`

#### Manual Verification:

- [x] On the pull request's CI run, `check-build-system`, `check-docs`,
      `check-supply-chain` and `check-visualiser-frontend` succeed, and the
      "GITHUB_TOKEN Permissions" group in each log lists only
      `Contents: read` and `Metadata: read`
- [ ] On the first push run on `main` after the merge, the logs of all five
      jobs, `check-measure-harness` on both `ubuntu-latest` and
      `macos-latest`, list the same two permissions, and none of their steps
      fails with a 401, a 403 or "Resource not accessible by integration".
      The other four jobs succeed, and `check-measure-harness` reaches its
      smoke-check step on both systems. If a job stops earlier, repeat its
      check on the next push run

The pull request run does not cover everything the four jobs do on `main`.
There, later steps can still read mise's copy of the token, and a job may
install in full and save its cache. The harness check has to wait for the
merge, because that job runs only on pushes to `main`. Read its logs rather than its result: it may fail without
failing the run, and it fails today when the tree's own version is not
published yet, which has nothing to do with the token.

## Testing Strategy

Three tests cover the guard itself: it names an installing job that declares
no permissions, ignores such a job when it installs nothing, and accepts
permissions declared for the whole workflow. The CI logs are the evidence
that the narrower token is enough.

## Migration Notes

If a job turns out to need more, add only the missing permission to that job.
Do not remove its `permissions:` block. Take the job out of
`READ_ONLY_CHECKS` in `tests/unit/tasks/test_workflows.py` in the same change,
and add a test for its new permissions.

## References

- Work item:
  `meta/work/PP-1119-give-package-installing-ci-jobs-a-read-only-token.md`
- Similar test: `test_build_docs_runs_unprivileged` in
  `tests/unit/tasks/test_workflows.py`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Give each of the five jobs its own `contents: read`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - declare the permission once for the whole workflow
  - declare `permissions: {}`, as `smoke-runtime` does
- **Why**: a workflow-level block would also change `approve-release`, which
  the user keeps to themselves. `contents: read` is what checkout documents
  as its need, and it does not depend on the repository staying public.
- **Cost**: the same two lines appear in five jobs.
- **Enforced at**:
  - `.github/workflows/main.yml` — `check-build-system:`
  - `.github/workflows/main.yml` — `check-supply-chain:`
  - `.github/workflows/main.yml` — `check-visualiser-frontend:`
  - `.github/workflows/main.yml` — `check-measure-harness:`
  - `.github/workflows/main.yml` — `check-docs:`
- **Pinned by**: `tests/unit/tasks/test_workflows.py::test_a_check_that_only_reads_the_code_holds_a_read_only_token`

### D2: Treat a `jdx/mise-action` step as the sign that a job installs packages

- **Decided in**: plan
- **Status**: superseded by D3
- **Alternatives**:
  - require every job to declare permissions, whatever it installs
  - look for install commands in each job's steps
- **Why**: every installing job uses this action today. Requiring it of every
  job would fail on `approve-release`, which is out of scope.
- **Cost**: a job that installs packages another way escapes the guard.
- **Enforced at**: `tests/unit/tasks/test_workflows.py` — `return any(step.action == MISE_ACTION for step in job.steps)`
- **Pinned by**: `tests/unit/tasks/test_workflows.py::test_the_permissions_guard_ignores_a_job_that_installs_nothing`

### D3: Require every job but `approve-release` to declare its permissions

- **Decided in**: review of the pull request
- **Status**: active
- **Supersedes**: D2
- **Alternatives**:
  - keep looking only at jobs with a `jdx/mise-action` step
  - exempt `approve-release` whatever it does
- **Why**: a job that installs packages another way no longer escapes. The
  named exception leaves `approve-release` as it is, and ends if that job
  gains a `jdx/mise-action` step, so the guard is never weaker than before.
- **Cost**: a new job that installs nothing must declare its permissions too.
- **Enforced at**: `tests/unit/tasks/test_workflows.py` — `def _may_hold_the_default_token(job):`
- **Pinned by**:
  - `tests/unit/tasks/test_workflows.py::test_the_permissions_guard_names_a_job_that_declares_none`
  - `tests/unit/tasks/test_workflows.py::test_the_permissions_guard_names_an_exempt_job_that_installs_packages`
  - `tests/unit/tasks/test_workflows.py::test_every_job_but_the_release_approval_declares_its_permissions`
