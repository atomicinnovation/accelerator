---
type: "pr-description"
id: "321"
title: "[PP-1050] Judge a main run on its prerelease so runs awaiting release approval qualify"
date: "2026-12-21T12:27:49+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1050"
parent: "work-item:PP-1050"
relates_to: ["work-item:PP-1014", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1029"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/321"
pr_number: 321
tags: ["build-system", "ci", "measurement", "ci-timing", "qualification"]
revision: "95f7b1a26b5a983a28f2409b4cce3b481b1752ba"
repository: "accelerator"
last_updated: "2026-12-21T13:04:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1050] Judge a main run on its prerelease so runs awaiting release approval qualify

## Summary

Since PP-1045 merged, every green `main` run stops at the `Approve release`
environment approval, with `Create prerelease` and every job it needs green.
The CI timing tool judged a run on its whole-run conclusion, so it marked each
such run non-qualifying ("an environment approval is still pending"). If the
approval is rejected, or GitHub fails it after 30 days, the run turns red, so
it could never qualify. As a result, no `main` run ever qualified. PP-1027's
baseline inventory could not gather its `main` runs, and the epic's post-merge
checks over qualifying `main` runs could never be met. Approving releases is
not an option, because releases are not cut from these runs.

This PR judges a `main` run on what the epic defines as its merge target: the
prerelease and every job it needs.

## Changes

- **The qualification rule for a `main` run** (D1, D5). A `push` run whose
  workflow defines a `prerelease` job is judged on the prerelease and every
  job it needs, transitively, and on every job the `CI passed` gate needs.
  All of them must have succeeded, and only their macOS jobs are held to 3
  CPUs. The run's own result and every other job, such as the approval-gated
  jobs, are never judged. Each other reason is unchanged: a required job
  that did not finish, and a missing `CI passed` gate. Pull-request
  qualification is unchanged, and a `push` run without a prerelease is still
  judged on its whole-run conclusion.
- `tasks/shared/ci_timing/qualification.py`: a run is judged by a
  `Judgement` (D8). `WholeRun` judges every job on the run's conclusion; a
  `MergeTarget` holds the job names it judges and gives the red-result
  reason when any of them is not green. `judgement_of` picks one.
  `required_jobs` and the merge target share one way to map workflow job
  keys to reported job names, including matrix instances.
- `tasks/shared/ci_timing/workflow.py`: `Workflow.prerelease()`,
  `Workflow.needs_closure(job)`, and `Workflow.main_run_prerelease(event)`,
  which alone decides whether a run is a `main` run, for qualification and
  for the critical path (D7). The conventions are named by how each job is
  found: `PRERELEASE_JOB_KEY` (moved here) and `REQUIRED_CHECKS_GATE_NAME`
  (D9).
- `tasks/shared/ci_timing/job_graph.py`: `critical_path_record` reads the
  attempt's event as a `RunEvent` and asks the workflow whether the run is
  a `main` run. No record changes.
- `tasks/shared/ci_timing/record.py`: `JobRecord.green`.
- `tasks/shared/ci_timing/reading.py`: `read_run` passes the judgement to
  `qualify`.
- `tasks/README.md`: states the qualification rule, including what the
  required jobs are and that a workflow with no gate never qualifies. A doc
  test pins it.
- **Evidence.** A trimmed golden copy of run `50686327383` (attempt 1) is
  committed under `tests/unit/tasks/fixtures/ci-timing/layout-v1/`. Only its
  concurrency runs listing is trimmed.
- **Work items.** PP-1050 was created on this branch, so its whole life cycle
  rides along: the work item, its review, the research, the plan, the plan
  review and the validation. PP-1027 is now blocked by PP-1050, and the
  epic PP-1014 lists PP-1050 ahead of the baseline. The eight items that
  would change the merge target each get one PP-1050 bullet. PP-1020 plan's D81
  Status line points to D1.

## Context

- Work item: `meta/work/PP-1050-qualify-a-main-run-on-its-prerelease-not-on-its-release.md`
- Research: `meta/research/codebase/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- Plan: `meta/plans/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- Validation: `meta/validations/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease-validation.md`
- Epic: PP-1014. This unblocks PP-1027.

## Testing

- [x] Bare `mise run` exits 0 after rebasing onto current `main`.
- [x] The four evidence runs (`50686327383`, `50708091811`, `50710528049`,
  `50716900970`) are kept read-only with a `SHA256SUMS` file at
  `~/.local/share/accelerator/ci-copies/`. All four now read offline with
  `API requests: 0` and `{"qualifying": true, "reasons": []}`, while their
  conclusion still reads "not reported (awaiting approval)". A second read
  of each is byte-identical, and every macOS job reports 3 CPUs.
- [x] The `50686327383` golden record differs from its pre-fix version only
  in its `qualification` block. The other golden records (`48501144593`
  and `7`) are byte-identical.
- [x] Accuracy check: `measure:check-ci-accuracy -- --offline` gives 140/140
  with `API requests: 0`.
- [x] Unit tests cover these cases:
  - A red, skipped or missing prerelease gives only the red result.
  - A judged need that is not green gives the red result, including a need
    judged only through another need, and a job only the gate needs.
  - The live `main.yml`'s gate needs no job outside the prerelease's
    closure; the failure names the job and explains why (D6).
  - An unjudged job gives no reason, whatever its outcome.
  - A judged macOS job that did not run on 3 CPUs gives its CPU reason.
  - A required Linux job that did not complete gives the red result, then
    the required-job reason.
  - A run with no gate gives only the gate reason.
  - A `push` run without a prerelease is still judged on its whole-run
    conclusion.
  - The approval's outcome changes neither the qualification nor the main
    path.
  - An online read of a `main` run rebuilds byte-for-byte offline.
- [x] Mutation checks: seven mutations each turned tests red. They were: a
  CPU reason given for unjudged jobs, a merge target given for every event,
  no instance-name fallback, direct needs only, `green` treated as
  `completed`, `read_run` not passing the target, and the target always
  green. After review, three more did: judging the prerelease's closure
  without the gate's needs, removing a gate need from `prerelease` in
  `main.yml`, and a whole-run judgement that judges no job.

## Notes for Reviewers

- The full copies of the four evidence runs exist only on one machine,
  outside the repository, at `~/.local/share/accelerator/ci-copies/`.
  PP-1029 should adopt them before their approvals fail in January 2027.
- The golden copy is 334 KB, not under 250 KB, because only the
  concurrency runs listing could be trimmed.
- A single missing matrix leg is tested as a missing `check` job, because
  GitHub lists every leg.
- `.accelerator/state/integrations/linear/last-sync.json` changes
  because PP-1050 was synced to Linear.
