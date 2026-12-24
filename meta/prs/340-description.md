---
type: "pr-description"
id: "340"
title: "[PP-1046] Estimate the release time from prerelease runs, step by step"
date: "2026-12-24T17:48:53+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1046"
parent: "work-item:PP-1046"
relates_to: ["work-item:PP-1014", "work-item:PP-1020", "work-item:PP-1036", "work-item:PP-1066", "work-item:PP-1069"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/340"
pr_number: 340
tags: ["build-system", "ci", "measurement", "release", "ci-timing"]
revision: "ef490a877977684f7ad0db92ca2ac2fbd049c253"
repository: "accelerator"
last_updated: "2026-12-24T17:48:53+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1046] Estimate the release time from prerelease runs, step by step

## Summary

A release cannot be run on demand, so the epic (PP-1014) records the
release time as an estimate. This PR adds `measure:estimate-release` to
the CI timing tool. It estimates the time from release approval to
publication from the recorded `prerelease` steps of `main` runs, and from
committed allowances for the steps only a release runs. It also commits
the first allowances and the first estimate.

**The first estimate is 180.7 min (10844 s) from approval, against the
10–15 minute aim.** Four steps make up 10710 s of it:

| Release job step | Time | Source |
|---|---|---|
| Prepare stable release (`release:prepare`) | 84.2 min (5051 s) | allowance citing "Prepare prerelease" in 51522550007/2 |
| Prepare post-stable prerelease (`prerelease:prepare`) | 72.0 min (4321 s) | median of "Prepare prerelease" over both runs (3590 s, 5051 s) |
| Finalise stable release (`release:finalise`) | 11.4 min (683 s) | allowance citing "Finalise prerelease" in 51522550007/2 |
| Finalise post-stable prerelease (`prerelease:finalise`) | 10.9 min (655 s) | median of "Finalise prerelease" over both runs |

The estimate reads two runs: 51498542558/4 (PR #334's merge) and
51522550007/2 (PR #333's merge). **Both are provisional**, since each is
still awaiting release approval. Their prerelease jobs had succeeded when
they were read. **No release has run on the current pipeline**, so the
three release-only steps (`release:prepare`, `release:sign`,
`release:finalise`) take allowances that cite the matching prerelease
steps as stand-in measurements, and each allowance says so.

The branch also ticks PP-1066's last acceptance criterion, "Runtime-pin
guard on `main`" (details under Changes).

## Changes

- **The command** (`tasks/measure.py`, `mise.toml`).
  `mise run measure:estimate-release -- --run <id>/<attempt> ...
  [--offline] [--copies <root>]` reads the checked-out
  `.github/workflows/main.yml` and the runs. It prints:
  - every release-path step with its source;
  - the total beside the aim;
  - what is incomplete, and any unused allowances;
  - each run read, with its qualification;
  - what the estimate leaves out: job setup, post steps, the runner queue
    and the `accelerator-release` lock wait.

  It is operator-run, and outside `check`, `default` and every workflow.
- **The domain model** (new modules under `tasks/shared/ci_timing/`), each
  test-first:
  - `step_identity.py` identifies a step across commits by what it does,
    not its name. A step that runs only `mise run` is known by its tasks,
    a `uses` step by its action without the version, and any other step
    by its command.
  - `release_path.py` finds the jobs from `approve-release`'s approval up
    to and including `release`. Where the path branches, it takes the
    longer branch.
  - `prerelease_step_times.py` gives each matched step the median of the
    prerelease job's recorded times. Matching steps pool their times, and
    a multi-task step takes the sum of its tasks' medians. A step that its
    own `if:` skips on `main` counts as zero, and the runner-speed probe is
    excluded.
  - `release_step_allowances.py` reads the allowances file strictly. An
    allowance is either cited (it re-reads the run and must hold within
    5%, and the stored measurement must equal the re-read one) or
    accepted, with who accepted it and why. It is named apart from the
    reference-figure `Allowance` in `accuracy.py`.
  - `release_estimate.py` and `release_estimate_report.py` build the
    estimate and its text report.
- **The first allowances**
  (`tasks/shared/ci_timing/release_step_allowances.toml`). There are three
  cited allowances, from run 51522550007/2's "Create prerelease" job:
  5051 s, 13 s and 683 s.
- **Shared pieces pulled out of the accuracy check:**
  `duration_tolerance.py` (the 5% tolerance), `record_lookup.py`, a
  single read-by-reference helper, and `read_workflow_file` beside
  `Workflow`.
- **Fences** (`tests/unit/tasks/test_workflows.py`,
  `tests/unit/tasks/mise_task_graph.py`). A new test fails if any workflow
  runs a `measure:*` task: directly, among parallel tasks, or through a
  task that depends on one. `test:integration:measure`, which the
  `check-measure-harness` job runs on purpose, is outside the prefix.
- **Docs.** `tasks/README.md` documents the command under a new "Release
  estimate" section.
- **Planning artefacts.** These cover PP-1046's research, plan, plan
  review and validation (result: pass). The work item is now `done`, with
  all four criteria ticked.
- **PP-1066.** Its "Runtime-pin guard on `main`" criterion is ticked in the
  work item and in the plan's post-merge box, as its own commit. The
  evidence is scheduled run 51599311981 of `runtime-pin-guard.yml` on
  `main` at 2026-12-24T13:56Z:
  - the mise-action step showed `github_token: ***`;
  - "Withdraw mise's copy of the job token" was skipped (on `main`);
  - "Guard the vendored runtime pins" succeeded, with no 403.
- **Linear sync state** (`.accelerator/state/integrations/linear/last-sync.json`).
  Two records come from earlier pushes: PP-1046's, which also restores a
  baseline it had lost, and PP-1045's. A new work item, PP-1069, records
  the bug behind the lost baseline: a stale write of the sync state drops
  other items' baselines.

## Context

- Work item: `meta/work/PP-1046-estimate-the-release-time-from-prerelease-runs.md`
- Plan: `meta/plans/2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs.md`
- Validation: `meta/validations/2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs-validation.md`
- Research: `meta/research/codebase/2026-12-24-PP-1046-release-time-estimate.md`
- Builds on PP-1020 (the CI timing tool). PP-1036's merge-to-release loop
  will record this estimate in its ledger, and PP-1026, PP-1023, PP-1042
  and PP-1019 are judged in part on it.

## Testing

- [x] Bare `mise run` exited 0 after rebasing onto `main` at b2efb670.
      The `test:unit:tasks` lane had 11767 passed and 1 skipped, and no
      file changed.
- [x] I re-ran the estimate offline on the rebased branch, over the saved
      copies in `~/.local/share/accelerator/pp-1046-release-estimate/copies`.
      With proxies pointed at a dead port it reported 180.7 min (10844 s),
      "Incomplete: none", "Unused allowances: none", both runs qualifying
      and provisional, and `API requests: 0`.
- [x] `shasum -a 256 -c SHA256SUMS` passes over the saved copies.
- [x] The merges since the plan was checked (PRs #335, #315 and #337)
      leave `main.yml` unchanged, so the third criterion holds for the
      workflow as it merges.
- [ ] CI on this PR.

## Notes for Reviewers

- **What the figure is.** It is an estimate of step execution only. It
  leaves out job setup, post steps, queueing and the release lock wait,
  and the report says so. Half of it comes from allowances that borrow
  prerelease timings, so the first real release should replace those
  citations with its own steps.
- **No later run was added.** The `main` push runs after 51581491839
  (51609594601, 51610587217 and 51611409753) were still queued at
  validation, so none had a prerelease job to time.
- **The estimate reads the checked-out workflow**, never a commit through
  VCS. A change to the release path or the prerelease job that creates a
  new release-only step shows up as "Incomplete", with a stanza to paste
  into the allowances file.
- **Linear is not updated yet.** Pushing PP-1046 (now `done`) and PP-1066
  timed out twice, on the credential command (`linear.token_cmd` did not
  finish within 30s), so this branch carries no new sync-state entry for
  either.
