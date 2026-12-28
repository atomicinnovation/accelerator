---
type: "pr-description"
id: "357"
title: "[PP-1083] Re-run once a repetition that failed only outside the measured lane"
date: "2026-12-28T03:47:58+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1083"
parent: "work-item:PP-1083"
relates_to: ["work-item:PP-1014", "work-item:PP-1022", "work-item:PP-1085"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/357"
pr_number: 357
tags: ["build-system", "ci", "ci-experiment", "measurement", "experiments", "flakes"]
revision: "9209d735cf8dd34a542edf818eb2470e6bf1f69b"
repository: "accelerator"
last_updated: "2026-12-28T23:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1083] Re-run once a repetition that failed only outside the measured lane

## Summary

Today one failed repetition job, in either arm, rules a ci-experiment slug
out for good. PP-1022's macOS slugs keep dying this way, from flakes in
tests outside the lane they measure (about 8% of macOS repetitions), so a
slug is more likely than not to be ruled out before it reaches its target.
This PR relaxes that guardrail, narrowly and opt-in per slug: a slug that
names its measured lanes may have a baseline failure that lies wholly
outside them set aside and re-run once. Every other failure still rules
the slug out.

## The relaxed guardrail and its exact limits

`ci-experiment:push` sets a failed repetition aside, and pushes one
re-run of it under a new repetition number, only when **all** of these
hold:

- **Baseline arm only.** Every candidate failure still rules the slug
  out: no record of the sources each task declares exists, so a failure
  cannot be shown to lie outside the candidate's changed code.
- **Outside every named measured lane.** The slug named its measured
  lanes at its first push (`--measured-lane <task>`, repeatable, fixed
  thereafter). No failing task may be a measured lane.
- **The measured lane is shown to have passed.** In the failed job's task
  step, every measured lane ran to its end and succeeded.
- **Once per repetition.** A re-run's own failure, on any task, rules the
  slug out, naming both runs.
- **At most 3 per slug.** A fourth failure that would otherwise be set
  aside rules the slug out.
- **Timeouts, set-up and probe failures stay fatal.** The job must have
  concluded `failure` (not `timed_out`) in its task step, with at least
  one failing task read from its log and a failing test read for each.
- **Fail closed on any unprovable input.** A record that cannot be read,
  that disagrees with the run's listing (a job missing or concluding
  differently), a failure attributed to no step, or an unreadable task or
  test rules the slug out, naming every reason it met, and why a record
  could not be read.
- **No re-run on GitHub.** Any run of the slug whose listing shows an
  attempt after the first, whether it failed again, succeeded or is still
  running, rules the slug out: only the harness re-runs a repetition, and
  a record already saved describes the attempt it was read from.
- **A failed run's figures are never used.** A set-aside job lands in no
  speed class, takes no place toward the target or under the cap, and is
  used in no figure the harness or `measure:compare-ci` reports.

## Changes

- **Experiment repetition jobs now run `mise run --continue-on-error`.**
  In both real PP-1022 flakes mise stopped `test:integration:release-guard`
  part way through when another lane failed, so the measured lane could
  never be shown to have passed. The generated experiment workflow
  rewrites each single-line `mise run <task…>` step of the repetition job
  (other than the CPU count report and the speed probe) to pass
  `--continue-on-error`. A failed task still fails the step and the job.
  **PR and `main` CI are unchanged**: `main.yml` is not touched, and
  `tests/unit/tasks/test_continue_on_error_workflow.py` pins that no step
  of any workflow file but the generated experiment's runs `mise` tasks
  (`run`, `r` or `tasks run`) with `-c`, `--continue-on-error` or a
  short-flag group holding `c`, however the invocation is spelt.
- **The CI run record names every failing task with its first failing
  test** (`FailingTask`, `FailureAttribution.failing_tasks`), at record
  `schema_version` 3.
- **A slug records its measured lanes** as `Experiment-Measured-Lane`
  trailers. A later push naming other lanes refuses (exit 1) as a
  conflicting setting does; a lane the CI timing tool does not know
  refuses (exit 1).
- **The judgement** (`tasks/ci_experiment/failed_repetitions.py`) is pure:
  each failed job is judged against every rule, and each failure is set
  aside, held while its run is in flight, or ruled out.
  `failed_repetition_records.py` gathers failures through the record
  port (`recorded_repetitions.py`), and `failure_policy.py` holds the
  policy, chosen once from the slug's settings, which also gives
  `ci-experiment:runs` its lines and whether the slug is ruled out.
- **Push** sets aside and re-runs. The attempt that pushes a re-run
  carries an `Experiment-Re-run` trailer naming the new repetition, the
  failed repetition and the failed run; a re-run that does not land is
  owed again and keeps its marking. Push progress and the dry run report
  each set-aside with every field.
- **`ci-experiment:runs`** shows each set-aside (arm, failed repetition,
  failed run and job, every failing task with its test, and its re-run:
  not yet pushed, owed again after a re-run that did not land, failed,
  pending, or its repetition and run), lists per arm the
  run IDs that count and the set-aside job IDs, and lists apart any run
  holding a set-aside job beside landed repetitions. Its "push refuses
  this slug" line appears only when a failure rules the slug out.
- **Documents**: the README's **Failed repetitions**, **Exit codes**,
  push and runs bullets; the PP-1014 ledger's Iteration template gains a
  **Re-runs** field (every existing entry gains `- **Re-runs**: none`) and
  its introduction states the rule; PP-1014's decision rule states it and
  is synced to Linear.

## Who gets the new rule

- **Existing slugs must be finished from a workspace at their base.** A
  slug that names no measured lane refuses on any failure exactly as
  before and reads no record (pinned by tests). But every slug begun
  before this PR, including PP-1022's `release-guard-canary-macos-2`,
  was begun with repetition jobs that stop at the first failed task, so
  a push of it from this harness refuses with
  `BegunStoppingAtTheFirstFailedTaskError` (exit 1) rather than mix job
  definitions; finish it from a workspace at its base, or start a new
  slug.
- **What decides the rule is the pushing workspace's harness.** A first
  push naming measured lanes refuses a base whose harness has no
  `tasks/ci_experiment/failed_repetitions.py`
  (`BaseCannotJudgeMeasuredLanesError`, exit 1), so a slug with measured
  lanes starts from a base that includes this PR. A workspace from
  before this PR ignores the measured lanes: pushing such a slug from one
  adds attempts that stop at the first failed task, after which this
  harness refuses the slug as above. Push a slug with measured lanes
  only from a workspace that includes this PR.

## Evidence: the two real PP-1022 failures

Both flakes were saved as trimmed CI run copies and are judged in tests,
with measured lane `test:integration:release-guard`:

| Run / job | Failing task (first test) | As logged | Run with `--continue-on-error` |
|---|---|---|---|
| 52134378830 / 161208653022 | `test:integration:design-automation` (`a click that navigates to an internal host is refused`) | ruled out: release-guard cut off after 5 min 15 s, so not shown to pass | set aside if release-guard passes; ruled out if it fails or the job times out |
| 52111435318 / 161135326512 | `test:integration:entrypoint` (`test_concurrent_cold_cache_slow_downloader_all_succeed`) | ruled out: release-guard cut off after 8 min 1 s, so not shown to pass | the same |

Each otherwise meets every rule: it failed in its task step, in the
baseline arm, naming one failing task outside the measured lane with a
failing test. Without `--continue-on-error` neither flake that motivated
this work could ever be set aside.

## Context

- Work item: `meta/work/PP-1083-re-run-once-a-repetition-that-failed-only-outside-the.md`
- Plan: `meta/plans/2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane.md`
  (its Decision Log, D1 to D44, records every choice)
- Validation: `meta/validations/2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane-validation.md`
- Follow-ups: PP-1085 (`measure:compare-ci --set-aside`, so a run holding
  a set-aside job beside landed repetitions can be compared); a record
  of task sources, for candidate re-runs.

## Testing

- [x] Strict red-green per concept: the judgement is tested per rule, per
  arm, across OSes, for re-run standings and the cap; push end to end
  through the fake repository, GitHub and record reader; `runs` for every
  field and line; the ledger's template, entries and introduction.
- [x] `test_gate_closure.py` passes with `EXPECTED_CLOSURE` byte for byte
  unchanged.
- [x] The first review's findings, each change test first: a GitHub
  re-run after the record was read (failed again and succeeded), two
  measured lanes, the base check, a mixed begun-stopping history, failed
  and cancelled re-run standings, and the widened pin; tests pinning
  existing behaviour were shown to fail against mutants.
- [x] `mise run check` and bare `mise run` exit 0.
- [ ] After merge, a pushed experiment repetition job's log shows `mise
  run --continue-on-error` (needs a real push).
- [ ] After merge, PP-1022's next macOS slug, started with
  `--measured-lane test:integration:release-guard` from a base including
  this PR, sets aside and re-runs an outside-lane flake (needs a real
  push).

## Notes for Reviewers

- PP-1083 stays in progress. Two acceptance criteria stay open: a
  candidate re-run once a record of task sources exists (no such record
  exists, so every candidate failure is fatal, as the item's fallback
  says), and the measured lane running to its end beside an outside-lane
  failure in a real experiment job, which needs a push after merge. The
  other 18 are met by tests.
- On an ubuntu-only slug a run can hold a set-aside job beside landed
  repetitions; until PP-1085 lands such a run is not given to
  `measure:compare-ci`, so its landed repetitions are left out of the
  comparison. On macOS each run holds one repetition, so leaving the
  set-aside run out suffices.
- That a failed task still fails the step under `mise run -c` depends on
  mise's exit status, which only a real push confirms in CI; checked by
  hand with mise 2026.10.8, a task depending on one failing and one
  passing task ran both and exited 3.
