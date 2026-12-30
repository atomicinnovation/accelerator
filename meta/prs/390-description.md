---
type: "pr-description"
id: "390"
title: "[PP-1119] Give the package-installing CI checks a read-only token"
date: "2026-12-30T12:09:21+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1119"
parent: "work-item:PP-1119"
relates_to: ["work-item:PP-1066", "work-item:PP-1067"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/390"
pr_number: 390
tags: ["ci", "security", "github-actions"]
revision: "41291b5879ec8be0cf497be5616714b4a6a9de34"
repository: "accelerator"
last_updated: "2026-12-30T12:09:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1119] Give the package-installing CI checks a read-only token

## Summary

Five check jobs in `main.yml` install third-party packages while holding the
repository's default token, which can write to almost everything. A
compromised package could have used it to push code or alter releases. Each
job now holds only `contents: read`, and a test fails when a job that installs
packages is left with the default.

## Changes

- **`.github/workflows/main.yml`**: `check-build-system`, `check-docs`,
  `check-measure-harness`, `check-supply-chain` and
  `check-visualiser-frontend` each declare `contents: read`. Nothing else in
  the workflows changes. `approve-release` and every release job are
  untouched.
- **`tests/unit/tasks/test_workflows.py`**: a guard reads every workflow file
  and names any job with a `jdx/mise-action` step that holds the default
  permissions. A second test holds the five jobs to exactly `contents: read`.
- **`meta/` and the Linear sync record**: the work item, plan, reviews and
  validation. In `last-sync.json` only PP-1119's entry changes.

## Context

- Work item:
  `meta/work/PP-1119-give-package-installing-ci-jobs-a-read-only-token.md`
- Plan:
  `meta/plans/2026-12-30-PP-1119-give-package-installing-ci-jobs-a-read-only-token.md`

The maintainer named three of the jobs. `check-supply-chain` and
`check-visualiser-frontend` were in the same state, and the guard cannot pass
without them.

## Testing

- [x] The workflow tests pass: `mise run test:unit:tasks --filter
      'test_workflows'`
- [x] `mise run fix && mise run check` exits 0 and changes nothing
- [x] The bare `mise run` exited 0 on the commit that changes the workflow
      and the tests. Only `meta/` and the sync record changed after it
- [x] The parsed `main.yml` differs from `main`'s only by the five
      `permissions:` blocks
- [x] The guard names the job when `permissions:` is removed from any one of
      the 18 installing jobs in `main.yml`, and when a new installing job
      without it is added
- [ ] This pull request's CI logs, as described below
- [ ] The first push run on `main` after the merge, as described below

## Notes for Reviewers

**What this pull request's CI proves.** `check-build-system`, `check-docs`,
`check-supply-chain` and `check-visualiser-frontend` run here with the
narrower token, so their success shows that it is enough for them. In each
log, open "Set up job" and read the "GITHUB_TOKEN Permissions" group. It
should list only `Contents: read` and `Metadata: read`, which GitHub always
adds.

**What only a run on `main` can prove.** `check-measure-harness` runs only on
pushes, so this pull request skips it. It also sets `continue-on-error`, so a
failure does not fail the run: a green run on `main` says nothing about this
job. On the first push run after the merge, read its logs on both
`ubuntu-latest` and `macos-latest`, and check that:

- the permissions group lists only the same two permissions
- the job reaches its "Run the measurement harness smoke check" step
- no step fails with a 401, a 403 or "Resource not accessible by integration"

If either job stops before that step, repeat the check on the next push run.
The smoke check can fail when the tree's own version is not published yet.
That has nothing to do with the token.

**Limits of the guard.** It checks that permissions are declared, not how
broad they are. It recognises an installing job by its `jdx/mise-action` step,
so a job that installs packages another way escapes it. No job does today.

**If a job needs more.** Add only the missing permission to that job, and keep
its `permissions:` block.
