---
type: "work-item"
id: "draft-aeztay"
title: "Count a repetition as landed only when its job ran"
date: "2026-12-23T00:29:54+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1043"]
relates_to: ["work-item:PP-1015", "work-item:PP-1052", "work-item:PP-1043"]
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-23T00:29:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-aeztay: Count a repetition as landed only when its job ran

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

`ci-experiment:push` and `ci-experiment:runs` count a repetition that
never ran as landed. When an attempt's gate job succeeds, the harness
counts every repetition the attempt carries, whatever happened to the
repetition jobs, so a repetition GitHub cancelled before any runner
picked it up, or one whose task failed, adds to the arm's landed
repetitions. The harness then believes the epic PP-1014's 5-repetition
target is met and pushes no top-up, so an experiment can stop short of
the samples the decision rule needs while reporting that it has them.

## Context

Found during the PP-1043 E1 spike on 2026-12-22 (slug
`e1-release-guard-macos`). From 19:10 UTC, GitHub cancelled 8 of 9 macOS
repetition jobs after 15 minutes because no hosted macOS runner was
acquired ("The job was not acquired by Runner of type hosted even after
multiple attempts", with a notice about macOS arm64 capacity):

- baseline runs 51145425368 (rep 3), 51153087570 (rep 4), 51160330197
  (rep 5), 51167260402 (rep 6) and 51204712292 (rep 7);
- candidate runs 51149569193 (rep 3), 51156675625 (rep 4) and
  51163841190 (rep 5).

Each of those runs completed with conclusion `failure`; its gate job
concluded `success` on an `ubuntu-latest` runner, and its one repetition
job concluded `cancelled` with no runner name, 15 minutes after the gate.
`ci-experiment:push` reported each as "gate passed" and added it to the
landed repetitions: it counted baseline 6 and candidate 5 landed where
only 1 baseline repetition (run 50941781142) and 2 candidate repetitions
(runs 51106342399 and 51170868779) had actually run. With the target of
5 per arm apparently met, a re-run of the push would have pushed no
top-up. The spike operator counted the real repetitions by hand to carry
on.

The cause is in how the harness classifies an attempt's run:

- `RunTracker._classified` (`tasks/ci_experiment/runs.py`) gives a
  completed run whose conclusion is `success` the state `GATE_PASSED`.
  For any other conclusion except `cancelled` and `startup_failure`, it
  finds the gate job and gives the run `GATE_PASSED` whenever the gate
  job's conclusion is `success`. It never reads the repetition jobs.
- `standing_of` (`tasks/ci_experiment/history.py`) maps `GATE_PASSED` to
  `AttemptStanding.LANDED`, and `ArmHistory.landed_repetitions` and
  `settled_repetitions` then add every repetition of the attempt's plan.
- `_settle` (`tasks/ci_experiment/push.py`) adds the same count after
  waiting on a run, from `AttemptRunState.GATE_PASSED`, and
  `_require_landed` treats the run as landed.

The existing unit test
`test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate`
(`tests/unit/tasks/ci_experiment/test_runs.py`) pins this: a run
concluded `failure` with a successful gate and a failed repetition is
classified `GATE_PASSED`. The `tasks/README.md` description of
`--repetitions` states the same rule ("or whose run passed its gate").

The rule was written when an attempt's run could fail after its gate
only by a repetition's task failing, and before a hosted runner shortage
was seen. Neither outcome yields a timing sample the decision rule can
use, and the epic's rule that a failed task is never accepted means a
failed repetition cannot stand in for a sample either.

In this item "run" means the GitHub workflow run of an attempt, which
holds its gate job and one job per repetition (named
`<slug> / <arm> / <os> / rep <n>`), and "landed" means counted toward an
arm's `--repetitions` target. The vocabulary is PP-1015's.

## Requirements

### Reproduction

1. Push an experiment attempt with `ci-experiment:push` whose repetition
   jobs need a runner that is not available (live, a macOS repetition
   during a hosted macOS shortage).
2. Let the gate job succeed and GitHub cancel the repetition jobs for
   want of a runner, so the run completes with conclusion `failure`.
3. Run `ci-experiment:runs -- --slug <slug>`, or re-run the push with
   the same `--repetitions` target.

### Actual behaviour

- The attempt is reported as "gate passed" and every repetition it
  carries counts as landed.
- The arm's landed repetitions exceed the repetitions that ran, and the
  push plans no top-up for the repetitions that never ran.
- The same holds for a repetition whose job ran and failed.

### Expected behaviour

A repetition's standing follows its own repetition job, not the gate:

- **Landed and settled**: its repetition job completed with conclusion
  `success`.
- **Counted but not settled** (the existing rule that a pending or
  in-flight attempt counts): the attempt was pushed under 5 minutes ago
  and has no run listed yet, or its repetition job is queued or in
  progress, or its run is in flight and the job is not yet listed. Such
  a repetition counts toward `landed_repetitions`, as today, and not
  toward `settled_repetitions`.
- **Not landed**:
  - its repetition job concluded `cancelled`, whether or not a runner
    picked it up (cancelled for want of a runner, timed out, or cancelled
    by hand);
  - its repetition job concluded `failure` (or `timed_out`): a failed
    task is never accepted as a sample;
  - its repetition job concluded `skipped`, or is missing from a
    completed run;
  - the gate rejected the attempt, the run was cancelled or failed to
    start, as today.
- A repetition that has not landed is owed again: the next push tops the
  arm up with a new repetition number, as for a rejected attempt today.
- An attempt can land some of its repetitions and not others; the arm's
  counts are summed per repetition, not per attempt.
- `ci-experiment:runs` shows, for each attempt whose gate passed, how
  many of its repetitions landed and which did not, naming why
  (cancelled, failed, skipped), so an operator can tell a runner shortage
  from a failing task.
- `ci-experiment:push`, after waiting on a run, reports the landed
  counts by the same rule, and the progress line no longer calls a run
  "gate passed" as if that meant landed.

### Out of scope

- Re-trying or re-queuing cancelled jobs, or choosing another runner
  label when hosted macOS runners are short.
- Changing the gate job, the 5-minute run-listing patience or the budget
  limits.
- Deciding whether a failed repetition should stop the push rather than
  be topped up (see Open Questions).
- Correcting the E1 ledger's macOS counts, which the PP-1043 operator
  records by hand.

## Acceptance Criteria

- [ ] Given a recorded attempt run of one repetition, completed with
      conclusion `failure`, whose gate job concluded `success` and whose
      repetition job concluded `cancelled` with no runner name (the live
      run 51145425368's shape), when `ci-experiment:runs` reports the
      arm, then the attempt counts 0 landed repetitions and the arm's
      total excludes it. This test fails on the current code.
- [ ] Given an `ubuntu-latest` arm with attempt 1 carrying repetitions
      1–5, whose gate passed, with repetition 1 `success` and repetitions 2–5
      `cancelled`, when `ci-experiment:push -- --repetitions 5 --dry-run`
      is planned for that arm, then it plans an attempt carrying
      repetitions 6–9. This test fails on the current code.
- [ ] Given the same history, when `ArmHistory` is built, then both
      `landed_repetitions` and `settled_repetitions` are 1. This test
      fails on the current code.
- [ ] Given a completed run whose gate passed and whose repetition job
      concluded `failure`, when the arm's history is read, then the
      repetition does not count as landed. This replaces the
      `GATE_PASSED` case of
      `test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate`
      and fails on the current code.
- [ ] Given a completed run whose gate passed and whose repetition job
      concluded `skipped`, or whose repetition job is missing from the
      jobs listing, then the repetition does not count as landed.
- [ ] Given an in-flight run whose gate passed, with one repetition job
      `queued`, one `in_progress` and one already concluded `cancelled`,
      then the queued and in-progress repetitions count toward
      `landed_repetitions` but not `settled_repetitions`, and the
      cancelled one counts toward neither.
- [ ] Given an attempt pushed under 5 minutes ago with no run listed,
      then its repetitions still count toward `landed_repetitions` and
      not `settled_repetitions` (unchanged behaviour; passes before and
      after the fix).
- [ ] Given a completed run with conclusion `success`, then every
      repetition it carries counts as landed and settled (unchanged
      behaviour).
- [ ] Given an alternating push that waits on a run whose gate passed and
      whose repetition was cancelled, when the push settles it, then the
      progress line's landed counts exclude that repetition, the line
      names the repetition as not landed and why, and the push does not
      treat the attempt as landed.
- [ ] Given the live-run fixture of baseline attempts 1–7 and candidate
      attempts 1–6 with the conclusions recorded in Context (baseline 1
      and candidate 2 and 6 `success`; the rest cancelled or rejected),
      when `ci-experiment:runs` reports the experiment, then it reports
      baseline 1 and candidate 2 landed repetitions.
- [ ] PP-1052's fix stays intact: every test it added (including those in
      `tests/unit/tasks/ci_experiment/test_vcs.py` and the `runs` and
      `push` tests over a real `JjExperimentRepository` with an `@git`
      bookmark) passes unchanged, so an attempt named by several remote
      bookmarks is still counted once.
- [ ] `tasks/README.md` states the new definition of a landed repetition
      where it describes `--repetitions` and `ci-experiment:runs`.
- [ ] A manual check against the live experiment `e1-release-guard-macos`:
      `ci-experiment:runs -- --slug e1-release-guard-macos` reports the
      landed counts the operator counted by hand (baseline 1, candidate 2
      as of 2026-12-23 00:25 UTC, plus any repetitions landed since), and
      `ci-experiment:push -- --slug e1-release-guard-macos --repetitions 5
      --dry-run` plans the repetitions each arm still lacks.
- [ ] `mise run` exits 0.

## Open Questions

- Should a repetition whose task failed stop `ci-experiment:push` with a
  refusal, as a rejected gate does, rather than be topped up like a
  cancelled one? A failing task is usually a change to make, not noise,
  and topping it up spends runner minutes repeating the failure. This
  item only stops it counting; the lean is to report it distinctly now
  and decide the refusal separately.

## Dependencies

- Blocks: PP-1043 (E1's macOS half cannot reach 5 landed repetitions per
  arm while the harness over-counts).
- Related: PP-1015 (built the harness), PP-1052 (the other landed-count
  bug, whose fix must be kept).

## Assumptions

- A repetition job's conclusion is the only signal of whether it
  produced a timing sample; the harness need not read the job's logs or
  timings to decide it landed.
- Each repetition is one job named `<slug> / <arm> / <os> / rep <n>`, as
  `name_by_repetition` in `tasks/ci_experiment/generator.py` writes it,
  so a job can be matched to its repetition by name.

## Technical Notes

- The jobs listing `_gate_job_of` already pages through
  (`repos/<repo>/actions/runs/<id>/jobs`) also holds the repetition
  jobs, so reading them adds no request for a run that is not `success`.
  A run whose conclusion is `success` has every job succeeded and can
  still be classified without the listing.
- The attempt's standing could carry the repetitions that landed rather
  than a single state, so that `ArmHistory` sums per repetition; `_settle`
  in `push.py` should derive its counts from the same place instead of
  re-deriving them from `AttemptRunState.GATE_PASSED`.
- Live shape, read on 2026-12-23 from
  `repos/atomicinnovation/accelerator/actions/runs/51145425368/jobs`:
  gate `completed`/`success` with a runner name; repetition
  `completed`/`cancelled`, `started_at` 19:11:29Z, `completed_at`
  19:26:30Z, empty `runner_name`. Run conclusion `failure`.

## Drafting Notes

- Treated every non-`success` repetition conclusion as not landed,
  including a `cancelled` job that did reach a runner (a timeout or a
  hand cancel): a partly run repetition yields no usable timing either.
- Took "the epic's rule that a failed task is never accepted" to mean a
  failed repetition is never a sample, so it cannot count toward the
  target. Whether it should also stop the push is left open rather than
  decided here.
- Kept the existing rule that pending and in-flight repetitions count
  toward the target (so a push does not double-push while a run is
  queued), and extended it per repetition rather than per attempt.
- Put the README wording change in scope because it states the defective
  rule as the intended one.

## References

- PP-1043 E1 spike resume notes, 22–23 Dec 2026 (operator's scratch
  notes, not committed)
- Code: `tasks/ci_experiment/runs.py` (`RunTracker._classified`),
  `tasks/ci_experiment/history.py` (`standing_of`, `ArmHistory`),
  `tasks/ci_experiment/push.py` (`_settle`, `_require_landed`),
  `tests/unit/tasks/ci_experiment/test_runs.py`, `tasks/README.md`
- Related: PP-1014, PP-1015, PP-1043, PP-1052
