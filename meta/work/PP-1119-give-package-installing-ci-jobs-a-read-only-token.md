---
type: "work-item"
id: "PP-1119"
external_id: "PP-1119"
aliases: ["draft-k91ztd"]
title: "Give package-installing CI jobs a read-only token"
date: "2026-12-30T06:58:04+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1066", "work-item:PP-1067"]
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T06:58:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1119: Give package-installing CI jobs a read-only token

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Five jobs in `.github/workflows/main.yml` install and run third-party
packages while holding a job token (the run's built-in `GITHUB_TOKEN`) that
can write to almost everything in the repository. They declare no
`permissions:`, so they get the repository's default, which is `write`. Each
gets `contents: read`, and a test fails when any job that installs packages
is left with the repository's default permissions.

## Context

On 2026-12-30 (UTC) the maintainer, Toby Clemson, decided to narrow three
jobs that declare no permissions: `check-build-system`, `check-docs` and
`check-measure-harness`.
They only read the code, but a compromised package in one of them could use
the token to push code, change releases or alter pull requests.

Reading every workflow file found two more jobs in the same state,
`check-supply-chain` and `check-visualiser-frontend`. The guard the
maintainer asked for would fail on them, so they belong here too.

| Job without `permissions:` | Installs packages | In this item |
| --- | --- | --- |
| `check-build-system` | yes | yes, named in the decision |
| `check-docs` | yes | yes, named in the decision |
| `check-measure-harness` | yes | yes, named in the decision |
| `check-supply-chain` | yes | yes, the guard requires it |
| `check-visualiser-frontend` | yes | yes, the guard requires it |
| `approve-release` | no, it runs two `echo` commands | no |

Every other job in `main.yml` declares its own permissions, and
`runtime-pin-guard.yml`, the only other workflow, declares them for the
workflow and for its one job.

The logs of `main` run 52667541532 (2026-12-30) confirm the default: the
"GITHUB_TOKEN Permissions" group of each of the five jobs lists
`Contents: write`, `Actions: write`, `Packages: write` and more.

## Requirements

1. `check-build-system`, `check-docs`, `check-measure-harness`,
   `check-supply-chain` and `check-visualiser-frontend` each declare
   `contents: read` and no other permission.
2. A unit test covers every workflow file in `.github/workflows` and fails,
   naming the job, when a job that installs packages holds the repository's
   default permissions. A job installs packages when it has a
   `jdx/mise-action` step, which is how every installing job in the
   repository installs them. A job's permissions may be declared on the job
   or on its workflow.
3. Nothing else in the workflows changes.

Out of scope:

- The repository's default token permission, which only the
  maintainer can change.
- `approve-release`, which installs nothing.
- The breadth of permissions other jobs already declare.

## Acceptance Criteria

- [x] Given `main.yml`, when the workflow tests run, then they confirm that
      each of the five jobs declares exactly `contents: read`.
- [x] Given any workflow file in `.github/workflows`, when the guard runs,
      then it passes with every job that has a `jdx/mise-action` step
      holding declared permissions.
- [x] Given a copy of `main.yml` with `permissions:` removed from one
      installing job, when the guard runs over it, then it fails and names
      that job.
- [x] Given a workflow that declares permissions for the whole workflow,
      with an installing job that declares none of its own, when the guard
      runs over it, then it passes.
- [x] Given the change's own pull request, when its CI run completes, then
      `check-build-system`, `check-docs`, `check-supply-chain` and
      `check-visualiser-frontend` succeed, and the "GITHUB_TOKEN
      Permissions" group in each log lists only `Contents: read` and
      `Metadata: read`, which GitHub always adds.
- [x] Given the first push run on `main` after the merge, when the logs of
      all five jobs are read, `check-measure-harness` on both
      `ubuntu-latest` and `macos-latest`, then each permissions group lists
      only the same two permissions, and no step fails with a 401, a 403 or
      "Resource not accessible by integration". The other four jobs
      succeed, and `check-measure-harness` reaches its "Run the measurement
      harness smoke check" step on both systems. If a job stops earlier, its
      check is repeated on the next push run. `check-measure-harness` runs
      only on pushes and may fail without failing the run, so its result
      alone says nothing.
      Evidence, read on 2026-12-30 (UTC): run 52770717043, the push of merge
      commit `51a301ba` (PR #390), attempt 1. All six jobs succeeded. Each
      log lists only `Contents: read` and `Metadata: read`, and none holds a
      401, a 403 or "Resource not accessible by integration":
      `check-build-system` (job 163334481609), `check-supply-chain`
      (163334481915), `check-visualiser-frontend` (163334481736),
      `check-docs` (163334481863), and `check-measure-harness` on
      `ubuntu-latest` (163334481631) and `macos-latest` (163334481610).
      The smoke check step succeeded on both systems. The run as a whole
      failed because three other macOS jobs were cancelled.
- [x] Given the change's diff, when `.github/workflows` is read, then the
      only differences are the `permissions:` blocks added to the five jobs.
- [x] Given the change, when `mise run` runs locally, then it exits 0.

## Open Questions

None that block the work.

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The maintainer's decision to protect jobs that install packages extends to the
  two further jobs, because the guard cannot pass without them.

## Technical Notes

What each job uses, and why `contents: read` is enough:

- **Checkout** needs `contents: read`. All five set
  `persist-credentials: false`, so no later step has git credentials.
- **mise's cache** does not use the job token's permissions.
  `smoke-runtime` declares `permissions: {}` and is the only job on
  `macos-15-intel`, yet the `mise-v1-macos-x64-macos15-…` caches on
  `refs/heads/main` exist, the latest saved on 2026-12-29 at 23:07 UTC. So
  a job with no granted permission both saves and restores the cache.
- **mise's GitHub token** only authenticates reads of public releases, to
  get the higher rate limit. The same `smoke-runtime` job installed its
  tools without a cache in order to save one. `build-docs` already pairs
  `contents: read` with the same install step.
- **Artifacts**: none of the five uploads or downloads one.
- **Annotations**: none of the five calls the checks API. Annotations made
  by printing `::error` go through the runner's log, not the token.
- **What the jobs run**: `build-system:check`, `scripts:check`,
  `docs:check`, `deny:check`, `frontend:check` and
  `test:integration:measure` ask for no token themselves. The measurement
  harness downloads the published launcher from a public release URL with
  no credentials (`bin/accelerator`), and the repository is public.
- **mise on `main`**: the step that withdraws mise's copy of the token is
  skipped there. mise, and any program a later step runs, can still read the
  token on `main`. On a pull request those steps run with it blank.
- **What the pull request run did not try**: the four jobs that ran there
  restored mise's cache. A full install and a cache save with the narrower
  token were not tried, so the first run on `main` has to confirm all five
  jobs.

The guard fits `tests/unit/tasks/test_workflows.py`, beside
`test_every_mise_action_installs_the_mise_floor`, which already covers every
workflow file. `Job.effective_permissions` and
`Permissions.is_repository_default` in `tasks/ci_experiment/workflow.py`
already model a job's own and inherited permissions.

The guard goes further than Requirement 2 asks. It names every job that
holds the repository's default, however the job installs packages. The one
exception is `approve-release`, for as long as it has no `jdx/mise-action`
step. This closes the gap that the first drafting note describes.

The CI experiment generator replaces the permissions of the job it copies
(`narrow_permissions` in `tasks/ci_experiment/generator.py`), so generated
workflows do not change.

## Drafting Notes

- "Installs packages" is read as "has a `jdx/mise-action` step". A job that
  installed packages another way would escape the guard; none does today.
- "Declares no permissions" is read as "holds the repository's default", so
  a workflow-level declaration counts.
- The guard does not judge how broad a declared permission is.
- No parent is set: the CI epic, PP-1014, is about speed and reliability.

## References

- Related: PP-1066, which gave mise the job token in every workflow and
  withdraws mise's copy of it off `main`
- Related: PP-1067, follow-ups to PP-1066 on confining the job token
