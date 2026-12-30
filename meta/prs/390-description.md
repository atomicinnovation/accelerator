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
revision: "41c5121d03152dedc792dba3083b04a7029b0256"
repository: "accelerator"
last_updated: "2026-12-30T13:00:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1119] Give the package-installing CI checks a read-only token

## Summary

Five check jobs in `main.yml` install third-party packages while holding the
repository's default token, which can write to almost everything. A
compromised package could have used it to push code or alter releases. Each
job now holds only `contents: read`, and a test fails when any job except the
release approval is left with the default.

## Changes

- **`.github/workflows/main.yml`**: `check-build-system`, `check-docs`,
  `check-measure-harness`, `check-supply-chain` and
  `check-visualiser-frontend` each declare `contents: read`. Nothing else in
  the workflows changes. `approve-release` and every release job are
  untouched.
- **`tests/unit/tasks/test_workflows.py`**: a guard reads every workflow file
  and names any job that holds the default permissions. `approve-release` is
  the one named exception, for as long as it has no `jdx/mise-action` step.
  Permissions declared for the whole workflow count. A second test holds the
  five jobs to exactly `contents: read`.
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
- [x] `mise run fix && mise run check` exits 0 and changes nothing, and the
      bare `mise run` exits 0, on this PR with the whole stack below it. Only
      the stack's PR descriptions changed after that run
- [x] The parsed `main.yml` differs from #387's only by the five
      `permissions:` blocks
- [x] The guard names the job, and no other, when `permissions:` is removed
      from any of the 20 jobs in `main.yml` that declare it
- [x] The guard names a new job without permissions that uses
      `actions/setup-node`, a local composite action, a reusable workflow or
      `JDX/mise-action`
- [x] In this pull request's CI run 52746986070, made before it joined the
      stack, `check-build-system`,
      `check-docs`, `check-supply-chain` and `check-visualiser-frontend`
      succeed, and each log lists only `Contents: read` and `Metadata: read`
- [ ] The first push run on `main` after the merge, as described below

## Notes for Reviewers

- **Stacked, and merged together through #390.** #388, #386, #380, #385, #389,
  #383, #387 and #390 are stacked in this order on #384. This PR sits on #387
  and holds the commits below it until they merge. #390 is merged with a merge
  commit, which brings all eight to `main`. The CI run of this PR therefore
  covers the whole stack.

**What this pull request's CI proves.** The narrower token is enough for
`check-build-system`, `check-docs`, `check-supply-chain` and
`check-visualiser-frontend` in a pull request run. GitHub always adds
`Metadata: read`. The run does not prove the same for `main`, where two
things differ:

- The step that withdraws mise's copy of the token is skipped on `main`. mise,
  and any program a later step runs, can still read the token there. On a
  pull request those steps run with it blank.
- All four jobs restored mise's cache here. A full install and a cache save
  with the narrower token were not tried.

The risk is low: `smoke-runtime` installs its tools and saves its cache with
no granted permission at all.

**What to check after the merge.** On the first push run on `main`, read the
logs of all five jobs: the four above, and `check-measure-harness` on both
`ubuntu-latest` and `macos-latest`. Check that:

- the "GITHUB_TOKEN Permissions" group, under "Set up job", lists only
  `Contents: read` and `Metadata: read`
- no step fails with a 401, a 403 or "Resource not accessible by integration"
- the four jobs succeed. A failure in any of them fails the run and blocks
  the prerelease
- `check-measure-harness` reaches its "Run the measurement harness smoke
  check" step on both systems

`check-measure-harness` runs only on pushes, so this pull request skips it. It
also sets `continue-on-error`, so a green run says nothing about it. If a job
stops early, repeat its check on the next push run. The smoke check can fail
when the tree's own version is not published yet. That has nothing to do with
the token.

**Limits of the guard.** It checks that permissions are declared, not how
broad they are.

**If a job needs more.** Add only the missing permission to that job, and keep
its `permissions:` block. In the same change, take the job out of
`READ_ONLY_CHECKS` in `tests/unit/tasks/test_workflows.py` and add a test for
its new permissions. Otherwise the test that holds it to `contents: read`
fails.
