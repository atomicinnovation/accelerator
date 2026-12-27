---
type: "work-item"
id: "draft-scdk7m"
title: "Re-run once a repetition that failed only outside the measured lane"
date: "2026-12-27T23:55:41+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022"]
relates_to: ["work-item:PP-1080", "work-item:PP-1063", "work-item:PP-1062", "work-item:PP-1043"]
tags: ["build-system", "ci", "measurement", "experiments", "flakes"]
last_updated: "2026-12-27T23:55:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-scdk7m: Re-run once a repetition that failed only outside the measured lane

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As an agent running a PP-1014 improvement experiment, I want a repetition
whose job failed only on tasks outside the lane the slug measures to be
re-run once, so that a flake in unrelated code no longer rules out a whole
slug. Today one failed repetition, in either arm, rules out the slug for
good. The user decided on 2026-12-27 (option B) to relax that guardrail to
exactly this: one recorded re-run per repetition, with every other failure
still ruling the slug out.

## Context

PP-1022's macOS slugs were ruled out twice by flakes in tests outside the
measured release-guard lane, both in the baseline arm:

- a launcher cache-lock race in `test:integration:entrypoint`, being fixed
  by PP-1082 (PR #353);
- design-automation daemon timeouts in
  `test:integration:design-automation`, worked on in PP-1080 (PRs #350,
  #351, #354), with the mid-lane cause still unattributed. About 8% of
  macOS repetitions hit it.

Earlier, `e1-release-guard-macos-3`, `-4`, `-5` and `-6` (PP-1043) were
each ruled out the same way, by a flake in a task the candidate does not
touch (ledger, Iterations). A macOS experiment needs about 20 runs for 10
repetitions per arm, so at an 8% flake rate per repetition a slug is more
likely than not to be ruled out before it reaches its target, and every
restart re-spends the macOS budget.

The figures PP-1022 is judged by are the `test-integration` job time and
the `test:integration:release-guard` task time, on ubuntu and on 3-CPU
macOS.

The current rule lives in `tasks/README.md`, "The ci-experiment namespace",
**Failed repetitions**: any repetition job concluded `failure` or
`timed_out`, in either arm and any run, makes every `ci-experiment:push`
refuse with exit 1, and the slug can never be pushed again. The harness
already re-pushes, as new repetition numbers, repetitions that were
cancelled, skipped or missing from a completed run (for example a macOS
job GitHub cancelled after 15 minutes without a runner); a repetition
number is never reused. PP-1014's decision rule also requires that "no task
fails in any of its runs".

## Requirements

1. **The measured lane is named.** A slug records the lane or lanes it
   measures, as `mise` task names (for PP-1022,
   `test:integration:release-guard`), fixed at its first push like the job
   and OSes. A slug that names no measured lane keeps today's rule: any
   failed repetition rules it out.
2. **Outside the measured lane, defined.** A failed repetition job failed
   *only outside the measured lane* when all of these hold:
   - the job concluded `failure` (not `timed_out`, and not cancelled);
   - the tasks `mise` reported failing can be read from the job's log, and
     there is at least one;
   - none of those failing tasks is a measured lane;
   - no job step failed outside `mise`'s tasks (set-up, cache restore,
     runner speed probe);
   - in the candidate arm, the failure is not in the candidate's changed
     code (requirement 4).
3. **One re-run.** Such a repetition may be re-run once. The re-run
   replaces it: it fills the repetition's place toward the arm's target,
   and the failed run's figures (job duration and every task time) are
   never used in any comparison, verdict or speed-class placement.
4. **Still ruled out.** Each of the following still rules out the slug,
   as today: a failure inside a measured lane; a job that timed out; a
   failure whose failing tasks cannot be read; a second failure of a
   repetition that was already re-run (whatever the failing task); and, in
   the candidate arm, any failure in the candidate's changed code. A
   failure is in the candidate's changed code when a failing test's file,
   or any source the failing task declares, is among the paths the
   candidate changes relative to the base. When the harness cannot show
   that a candidate-arm failure lies outside those paths, it treats the
   failure as inside them.
5. **Recorded in the harness output.** `ci-experiment:push` and
   `ci-experiment:runs` report every re-run: the arm and repetition, the
   failed run's ID and job, the failing task or tasks and failing test or
   tests, and the run that replaced it. A refusal under requirement 4 names
   which rule it met.
6. **Recorded in the ledger.** The PP-1014 experiment ledger's Iteration
   template gains a field for re-runs, listing each with the arm and
   repetition, the failed run's ID and its failing test, and the replacing
   run's ID, or `none`. The ledger's introduction and the README's
   **Failed repetitions** section describe the new rule.
7. **The decision rule reflects it.** PP-1014's decision rule ("no task
   fails in any of its runs") and `measure:compare-ci` agree with the new
   rule: a failed run that was replaced by a re-run is not one of the
   arm's runs, and is never read for a figure; any failed run that was not
   replaced still blocks acceptance.

## Acceptance Criteria

- [ ] Given a slug whose first push named `test:integration:release-guard`
      as its measured lane, when a baseline repetition's job fails with
      `mise` reporting only `test:integration:design-automation` failing,
      then the next `ci-experiment:push` pushes one re-run of that
      repetition instead of refusing, and prints the failed run's ID, the
      repetition, the failing task and the failing test.
- [ ] Given that re-run lands, when the slug's runs are listed and
      compared, then `ci-experiment:runs` shows the re-run against the
      failed run, the re-run counts toward the arm's target, and
      `measure:compare-ci` neither reads the failed run's job duration
      nor any of its task times.
- [ ] Given a repetition that was already re-run once, when its re-run
      also fails, on any task, then every later push of the slug refuses
      with exit 1, naming both failed runs.
- [ ] Given a repetition whose job failed with a measured lane among the
      failing tasks, when the slug is pushed, then the push refuses with
      exit 1 and no re-run is pushed.
- [ ] Given a repetition job that concluded `timed_out`, or whose failing
      tasks cannot be read from its log, or that failed in a step outside
      `mise`'s tasks, when the slug is pushed, then the push refuses with
      exit 1 and names that reason.
- [ ] Given a candidate repetition that failed in a task whose declared
      sources, or a failing test's file, the candidate changes relative to
      the base, when the slug is pushed, then the push refuses with exit 1
      and names the changed path.
- [ ] Given a slug that named no measured lane, when any repetition fails,
      then the push refuses exactly as it does today.
- [ ] The ledger's Iteration template has a re-runs field, and the
      README's **Failed repetitions** section and PP-1014's decision rule
      state the re-run rule and its limits.

## Open Questions

- Should a slug have an overall cap on re-runs (for example 2 per arm)?
  The user's decision allows one per repetition and sets no slug-wide cap;
  many re-runs in one slug would suggest the flake is systemic rather
  than occasional.
- How exactly is "a source the failing task declares" read: from the
  `tasks/` source declarations, a lane-to-paths table, or something else?
  Research should find what already exists; a path test may miss an
  indirect cause (a candidate change to a shared crate a failing test
  exercises).
- Does the re-run take a new repetition number, marked as replacing the
  failed one (keeping "a repetition number is never reused"), or the
  failed repetition's own number? The requirement is only that it is
  recorded as replacing that repetition.
- Does a re-run push only the failed arm's repetition, or a fresh pair
  across both arms, to keep the pairing macOS attempts rely on?
- Can the existing slugs `release-guard-canary-macos` and
  `release-guard-canary-macos-2` adopt the rule, or must PP-1022 start a
  new slug once it lands? A slug begun before the rule names no measured
  lane, so under requirement 1 it keeps today's rule.

## Dependencies

- Blocked by: none
- Blocks: PP-1022 (its next macOS slug)

## Assumptions

- A re-run is an ordinary attempt for the budget: it counts toward the
  arm's cap of three times the target and toward the daily run and macOS
  limits.
- The rule applies to both arms. In the baseline arm there is no changed
  code, so only requirements 2 and 4's other rules apply there.

## Technical Notes

- The harness: `tasks/ci_experiment/` (failed-repetition handling in its
  history and refusal modules; `runs.py`, `history.py`, `refusals.py`,
  `push.py`).
- Reading failing tasks: `tasks/shared/build_measurement/timeline.py`
  (`tasks_mise_reported_failing`) and `tasks/shared/ci_timing/failures.py`
  and `lanes.py` (`failing_test`), which the CI timing tool already uses
  to attribute a failed job to a task and test.
- The README rule: `tasks/README.md`, "The ci-experiment namespace",
  **Failed repetitions** and **Exit codes**.

## Drafting Notes

- "Outside the measured lane" is drawn narrowly: only a `failure` the log
  attributes wholly to named `mise` tasks, none of them a measured lane.
  Timeouts, set-up failures and unreadable logs stay fatal, because they
  can be caused by the candidate (a slower build) or hide a lane failure.
- The measured lane becomes an explicit property of the slug, since the
  harness today records only the job; "the lane being measured" cannot be
  inferred safely from the job alone.
- "The candidate's changed code" is read as a path overlap between the
  candidate's diff and the failing test or task's sources, failing closed
  when the overlap cannot be shown.
- "Every re-run is recorded" is read as both harness output and a new
  ledger field, as the user asked; the failed run's ID stays in the
  record even though its figures are never used.
- Changing PP-1014's decision rule text is treated as inside the user's
  decision, since the rule "no task fails in any of its runs" would
  otherwise contradict it.
- Parent is PP-1014, which owns the experiment harness and its guardrails
  (as for PP-1062 and PP-1063).
- PP-1082 is named in prose but not linked in the frontmatter: its item
  is on PR #353's branch, not yet on `main`, so a link would dangle.

## References

- Decision: the user's option B, 2026-12-27
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Harness: `tasks/README.md`, "The ci-experiment namespace"
- Related: PP-1014, PP-1022, PP-1043, PP-1062, PP-1063, PP-1080, PP-1082
