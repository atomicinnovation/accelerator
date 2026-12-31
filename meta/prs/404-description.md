---
type: "pr-description"
id: "404"
title: "[PP-1138] Keep the job's identity out of build steps"
date: "2026-12-31T14:55:00+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1138"
parent: "work-item:PP-1138"
relates_to: ["work-item:PP-1139", "work-item:PP-1135"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/404"
pr_number: 404
tags: ["ci", "security", "github-actions", "mise"]
revision: "f8426415529a2f9819e7c434620d26416929df7b"
repository: "accelerator"
last_updated: "2026-12-31T14:55:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1138] Keep the job's identity out of build steps

## Summary

Three jobs in `main.yml` may ask GitHub for a token that proves which job they
are: `prerelease`, `release` and `deploy-docs`. Only their attestation and
Pages actions need it. With this change, the programs that the `run` steps of
these jobs start no longer receive the two variables used to ask for it.

This is not full isolation: GitHub gives the permission to the whole job. A
later item, PP-1139, moves the build into a job without the permission.

**This pull request merges a stack of seven.** From the bottom up it is #401,
#397, #398, #399, #400, #403, #404 (this one). They merge together through this
one, so its base is `main` and its CI runs on all of them. #397 and #398 must
never merge alone.

## Changes

This list covers PP-1138 only. Each of the other six describes its own part.

- **`mise.toml`** removes the two variables. Every `mise run` and `mise exec`
  starts without them. No other place has to remove them.
- **`main.yml`**: the step that computes a job's cache key now starts through
  `mise exec`, in all ten jobs that have it. It was the one step that started a
  program outside mise. Permissions and attestation steps do not change.
- **A test for every workflow file** (`tests/unit/tasks/test_job_identity.py`).
  In a job with the permission, a `run` step may use only `mise run`,
  `mise exec --` and a few plain shell commands. It may not change the folder,
  the shell defaults or mise's own settings. A second test starts the real mise
  and checks that the variables are gone.
- **`tasks/README.md`**: a section on what is removed, where, and what that
  does not cover.
- **`meta/` and the Linear sync record**: the work items PP-1138 and PP-1139,
  the plan, its review, and the descriptions of this stack.

## Context

- Work item:
  `meta/work/PP-1138-keep-the-job-s-identity-out-of-build-steps.md`
- Plan:
  `meta/plans/2026-12-30-PP-1138-keep-the-jobs-identity-out-of-build-steps.md`
- Review: `meta/reviews/prs/404-review-1.md`
- Later item:
  `meta/work/PP-1139-compile-release-files-in-a-job-without-the-identity.md`

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top
      of the stack. Only texts under `meta/` changed after the bare run
- [x] With both variables set, a program started by a task or by `mise exec` has
      neither, while a third variable arrives
- [x] Changed copies of `main.yml` fail the test, which names the job and, for a
      step, the step
- [ ] This pull request's CI
- [ ] The next ordinary `prerelease` run on `main` passes "Prepare prerelease"
      and "Attest binary provenance"

## Notes for Reviewers

- **Not covered:** actions, and what an action starts. GitHub hands them the
  variables directly, and a workflow cannot take those away.
- **This CI does not run the release jobs.** Only the first prerelease after the
  merge shows that they still work. No task in them needs the identity.
- **Tools caches start empty once**, on this pull request and on `main`, because
  their name depends on `mise.toml`. The release jobs have no such cache.
- **How to undo it.** Remove the two lines from `mise.toml` and the test that
  expects them.
