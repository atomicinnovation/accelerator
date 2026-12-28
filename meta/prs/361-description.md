---
type: "pr-description"
id: "361"
title: "[PP-1085] Let measure:compare-ci leave out the jobs set aside for a re-run"
date: "2026-12-28T19:03:54+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1085"
parent: "work-item:PP-1085"
relates_to: ["work-item:PP-1014", "work-item:PP-1022", "work-item:PP-1083"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/361"
pr_number: 361
tags: ["build-system", "ci", "measurement", "experiments", "compare-ci"]
revision: "b64130527dedf04c74bb5d62194295c5c5791a22"
repository: "accelerator"
last_updated: "2026-12-28T19:03:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1085] Let measure:compare-ci leave out the jobs set aside for a re-run

## Summary

Since PP-1083, `ci-experiment:push` may set aside, and re-run once, a
baseline repetition that failed only outside the slug's measured lanes,
under the rule that a set-aside job's figures are used in nothing. But
`measure:compare-ci` reads every job of each run it is given, so on an
ubuntu-only slug a run holding a set-aside job beside landed repetitions
could not be given to it at all, and its landed repetitions were lost to
the comparison. This PR gives `measure:compare-ci` a repeatable
`--set-aside <job-id>` that leaves each named job out of everything the
comparison judges, and points `ci-experiment:runs`, the README and the
PP-1014 ledger template at it.

Without the flag every report and JSON document is byte for byte as
before: every existing compare-ci golden passes unchanged.

## What a set-aside job is left out of

A job named by `--set-aside` (its GitHub job ID, as `ci-experiment:runs`
lists it beside the run):

- gives no value to any `job:`, `task:` or `crates:` figure, and takes no
  speed class, so it is not counted among the jobs left out for speed or
  in the too-few-runs counts, and needs no recalibration;
- gives no lane count of its own; in a run whose lane is summed over
  several jobs it is left out of the sum and never stops its own run
  giving a count (so setting aside a job that ran the lane lowers that
  run's count);
- leaves out any critical path running through it, whatever the job's
  OS, before the path's CPU counts are asked;
- does not reject the verdict with a failed task, even in a run
  `--qualifying-only` leaves out.

Each set-aside job of the stratum's OS is listed once among the left-out
entries, with its run, job name, job ID and the reason `set aside by
ci-experiment:push for a re-run`, whatever else would have left it out.
A job of another OS is not listed. Whether a run qualifies, and its
stored critical path, are not recomputed.

A job ID of no run given, or one given twice, or text that is not a bare
job ID, refuses with exit 1; malformed text is refused before any request.

## Changes

- **`tasks/shared/ci_timing/set_aside.py`** (new): the `SetAsideJobs`
  domain value, built once from the flag's job IDs and every run given,
  and `job_ids_from`, which parses the flag's text.
- **`figure_gathering.py`**: `Gathering` holds the set-aside jobs (none by
  default) and checks them at admission, ahead of the stratum's reasons;
  at the critical-path admission; in the summed-lane veto; and for runs
  left out as not qualifying. `failing_tasks` skips them. Both
  `compare_arms` and `compare_arms_pooled` take them.
- **The document**: a left-out entry gains a `job_id` key on set-aside
  entries only (omitted, not null, on every other entry, so existing
  documents are unchanged), tied to the new reason by a validator;
  `schema_version` stays 2. The report line names the job and its ID.
- **`CiRunRecord.reference`** gives a run's `<run-id>/<attempt>`, so the
  new module depends only on the record and the errors.
- **`measure:compare-ci`** takes `--set-aside`, with help text and a
  docstring sentence.
- **`ci-experiment:runs`**: the label on a run holding a set-aside job
  now says to give it to `measure:compare-ci` with `--set-aside` for each
  job listed beside it, instead of saying it is not given.
- **Documents**: the README's **Comparing runs** (synopsis, flag,
  test-count guard, failing tasks, JSON), **Failed repetitions** and the
  `ci-experiment:runs` description; the PP-1014 ledger template records
  such a run under **Run IDs per arm** and its **Re-runs** field asks for
  the job IDs given to `--set-aside`.

## Context

- Work item: `meta/work/PP-1085-leave-set-aside-repetition-jobs-out-of-measure-compare-ci.md`
  (marked done; every acceptance criterion met)
- Plan: `meta/plans/2026-12-28-PP-1085-leave-set-aside-jobs-out-of-measure-compare-ci.md`
  (Decision Log D1 to D12; D10 supersedes PP-1083's D4 and D19)
- Validation: `meta/validations/2026-12-28-PP-1085-leave-set-aside-jobs-out-of-measure-compare-ci-validation.md`
- Research: `meta/research/codebase/2026-12-28-PP-1085-leaving-set-aside-jobs-out-of-measure-compare-ci.md`

## Testing

- [x] Test first throughout: `TestSetAsideJobs` covers each rule per class
  and pooled through the `compare` fixture, asserting the exact left-out
  entries both with and without the flag; `test_set_aside.py` covers the
  domain value and its refusals; the document and report tests pin the
  `job_id` key and line.
- [x] A mutation check, removing each of the summed-lane, critical-path,
  not-qualifying and failing-task checks in turn, fails the tests named
  for it.
- [x] A new task-level golden, `set-aside-ubuntu` (report and JSON), pins
  an ubuntu comparison with one set-aside baseline repetition of a
  five-repetition run; a contrast test pins what the flag changes. Every
  existing golden is unchanged.
- [x] `measure:compare-ci --help` lists `--set-aside`; offline, an unknown
  job ID refuses naming the ID and every run.
- [x] `ci-experiment:runs --slug release-guard-canary-macos-3` prints as
  before (no run there holds a set-aside job).
- [x] `mise run check` and the bare `mise run` exit 0.
- [ ] The new `ci-experiment:runs` label seen live, once an ubuntu-only
  slug holds a run with a set-aside job beside landed repetitions (pinned
  by tests until then).

## Notes for Reviewers

- The flag takes the named jobs on trust: it checks only that each is a
  job of a run given, not that `ci-experiment:push` set it aside. The
  README says to name only jobs `ci-experiment:runs` lists as set aside.
- A set-aside job still shows which jobs run a lane (D12), so a job of
  that name the stratum left out in another run still stops that run
  giving an undercount.
- A version-2 reader with a closed reason list or key set rejects a
  document made with `--set-aside` (D4); no document made without it
  changes.
- Unblocks PP-1022's ubuntu slugs: a verdict from one whose runs include a
  set-aside job can now use that run's landed repetitions.
