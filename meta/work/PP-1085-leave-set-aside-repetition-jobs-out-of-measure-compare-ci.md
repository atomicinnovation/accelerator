---
type: "work-item"
id: "PP-1085"
external_id: "PP-1085"
aliases: ["draft-k0h1q3"]
title: "Leave set-aside repetition jobs out of measure:compare-ci"
date: "2026-12-28T00:19:42+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1083"]
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-28T01:15:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1085: Leave set-aside repetition jobs out of measure:compare-ci

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As an agent judging a PP-1014 improvement experiment, I want to name to
`measure:compare-ci` the repetition jobs `ci-experiment:push` set aside for
a re-run, so that a run that counts (a completed run holding at least one
landed repetition, as `ci-experiment:runs` lists it) but also holds a
set-aside job can be compared without that job's figures, speed class or failing tasks.

PP-1083 lets the harness set aside, and re-run once, a repetition that
failed only outside the slug's measured lanes, under the rule that a
set-aside job's figures are used in nothing. `measure:compare-ci` reads
every job of each run it is given, so on ubuntu, where one run holds
several repetitions, an agent cannot yet keep that rule.

## Context

PP-1083 (re-run once a repetition that failed only outside the measured
lane) moved the `--set-aside` capability out of its own scope: PP-1022's
next slug is macOS, whose attempts hold one repetition per run, so leaving
a run whose only repetition was set aside out of an arm is enough there.

An ubuntu slug is different. Take a run holding baseline repetitions 1 to
5 in which repetition 2 failed in `test:integration:design-automation` and
was set aside. The run still holds four repetitions that landed. Given
that run, `measure:compare-ci` takes the set-aside job's job time and
task times as values of the arm and places it in a speed class. So, as
PP-1083 is planned (its decision D19), `ci-experiment:runs` lists such a
run apart from the arm's runs that count, as a run holding a set-aside
job that is not given to `measure:compare-ci`, and its four landed
repetitions are left out of the comparison until this item lands. In the candidate arm it would also reject on the job's
failing task: "any task that failed in a candidate run, even one
`--qualifying-only` left out, rejects".

Under PP-1083 as planned, `ci-experiment:push` sets aside baseline
repetitions only, since no record of task sources exists and every
candidate failure rules the slug out. Candidate set-asides become possible
once that record lands. The candidate behaviour here is built so the flag
means the same in either arm.

PP-1083 also adds to `tasks/README.md`'s **Failed repetitions** the rule
that such a run is not compared because `measure:compare-ci` reads every
job of each run it is given, and amends PP-1014's decision
rule so that "no task fails in any of its runs" excludes a repetition job
set aside for a re-run. This item lets `measure:compare-ci` apply that
reading itself.

## Requirements

1. `measure:compare-ci` takes `--set-aside <job-id>`, repeatable. Each
   value is a GitHub Actions job ID of a job in a run given as
   `--baseline` or `--candidate`.
2. A set-aside job is left out of everything the comparison judges:
   - every figure (`job:`, `task:`, `crates:`, `lane:`) and the figure
     under test;
   - every speed class, and the counts of jobs left out for speed that a
     **too few runs** verdict reports;
   - the test-count guard: the job gives no lane count. Where a lane is
     counted per repetition, as in an experiment, each other repetition
     gives its own count; where it is summed over a run, the run sums its
     other admitted jobs. Either way the set-aside job does not stop its
     run giving a count;
   - every critical path through it, which is left out with the same
     reason;
   - the failing-task check, so a failing task in a set-aside candidate job
     does not reject.
3. `--pooled-stratum` honours `--set-aside` in the same way: the job gives
   no value to any figure, lanes included, and its failing tasks do not
   reject.
4. `--set-aside` does not change whether a run qualifies. Under
   `--qualifying-only` a run is kept or left out exactly as without the
   flag, and a set-aside job's failing task does not reject in either case.
5. Each set-aside job of the stratum's OS is listed among the left-out
   entries with its run, job name, job ID and the reason
   `set aside by ci-experiment:push for a re-run`, in the report and in
   the JSON document. The set-aside reason takes precedence over every
   other reason a job could be left out for. A set-aside job of another OS
   is outside the stratum and is not listed, as today.
6. A set-aside job need not have failed: PP-1083 sets aside every OS job
   of a failed repetition, the passing ones included.
7. A `--set-aside` job ID that is not a job of any run given in either arm
   refuses with exit 1, naming the job ID and every run given. A job ID
   given twice refuses with exit 1, naming the job ID.
8. The JSON document stays at comparison document version 2
   (`schema_version` 2): a set-aside entry is a left-out entry whose reason
   is carried in the field that carries other left-out reasons.
9. Without `--set-aside`, every report and JSON document is byte for byte
   as today, which the existing compare-ci goldens pin. A new golden pins
   the report and JSON of a comparison with `--set-aside`.
10. `tasks/README.md` describes `--set-aside` in the **Comparing runs**
    synopsis and prose, with its left-out reason, and does not state that
    `measure:compare-ci` reads every job of each run it is given. Once
    PP-1083 has merged, its **Failed repetitions** section under "The
    ci-experiment namespace" also tells an agent to pass to
    `measure:compare-ci` every set-aside job ID `ci-experiment:runs` lists;
    whichever of the two items merges second adds that pointer, and
    replaces PP-1083's rule that a run holding a set-aside job is not
    compared with passing that run and its set-aside jobs.

## Acceptance Criteria

- [ ] Given an ubuntu baseline run holding five repetition jobs of which
      repetition 2's job failed in `test:integration:design-automation`,
      when `measure:compare-ci --os ubuntu` is given that run with
      `--set-aside` naming repetition 2's job, then that job gives no value
      to any figure, is placed in no speed class, and is listed as left out
      with its run, job name, job ID and the reason
      `set aside by ci-experiment:push for a re-run`; the other four
      repetitions give their values as without the flag.
- [ ] Given that run, where repetition 2's failing task cut
      `lane:<leaf>` short, when repetition 2's job is set aside, then the
      test-count guard judges the lane from the other four repetitions and
      does not list the lane as not judged.
- [ ] Given a comparison whose verdict is **too few runs** and whose
      counts of jobs left out for speed include a job left out as
      unclassified, when that job is named with `--set-aside`, then the
      counts no longer include it and it is listed with the set-aside
      reason.
- [ ] Given a candidate run holding a set-aside job whose task failed, when
      `measure:compare-ci` is given that run with `--set-aside` naming the
      job, then the failed task does not reject and is not among the
      failing candidate tasks in the report or the JSON.
- [ ] Given a `--pooled-stratum` comparison with at least 5 counted runs
      in each arm, one candidate run holding a set-aside job whose task
      failed, then with `--set-aside` naming the job the failed task does
      not reject, and without it the verdict is rejected naming the task.
- [ ] Given `--qualifying-only` and a candidate run that does not qualify
      and holds a set-aside job whose task failed, then with `--set-aside`
      naming the job the run is still left out as not qualifying and the
      failed task does not reject, and without it the verdict is rejected
      naming the task.
- [ ] Given the same candidate run without `--set-aside`, then the verdict
      is rejected naming the failed task, as today.
- [ ] Given a macOS run whose only repetition's macOS job passed but was
      set aside, because its ubuntu job failed, when compared with
      `--os macos --cpus 3` and `--set-aside` naming the macOS job, then
      the job gives no value, takes no speed class, and is listed with the
      set-aside reason; and when that job's speed is also not reported, it
      is listed with the set-aside reason rather than speed not reported.
- [ ] Given a macOS run whose critical path runs through a job, and which
      reports that path without `--set-aside`, when the job is named with
      `--set-aside`, then the path is left out with the set-aside reason.
- [ ] Given `--set-aside` naming a job ID that belongs to no run given in
      either arm, then `measure:compare-ci` refuses with exit 1 and names
      the job ID and every run given; given the same job ID twice, it
      refuses with exit 1 and names the job ID.
- [ ] Given `--json`, then the document's `schema_version` is 2 and each
      set-aside job appears among the left-out entries with its run, job
      name, job ID and the set-aside reason.
- [ ] Given no `--set-aside`, then every existing compare-ci golden passes
      unchanged, and a new golden pins a comparison with `--set-aside`.
- [ ] `tasks/README.md`'s **Comparing runs** synopsis and prose describe
      `--set-aside` and its left-out reason, and the README does not state
      that `measure:compare-ci` reads every job of each run it is given.
- [ ] Given PP-1083 has merged, then the README's **Failed repetitions**
      section tells an agent to pass every set-aside job ID
      `ci-experiment:runs` lists.

## Open Questions

None.

## Dependencies

- Blocked by: none. The flag takes job IDs from any source, so the code
  can land before or after PP-1083. The set-aside job IDs that
  `ci-experiment:runs` lists, and the **Failed repetitions** section's
  re-run rule, exist only once PP-1083 has merged. If this item lands
  first, it documents the flag under **Comparing runs** and PP-1083, whose
  plan records this, adds the pointer and no warning.
- Blocks: none recorded. PP-1022 is judged on ubuntu as well as on 3-CPU
  macOS; a verdict from any ubuntu slug whose `ci-experiment:runs` lists a
  set-aside job inside a run that counts should wait for this item, or be
  judged with that run left out by hand.

## Assumptions

- The flag is given by job ID rather than by repetition, since
  `measure:compare-ci` takes runs, not slugs, and a job ID is what
  `ci-experiment:runs` lists.
- The input matches PP-1083 requirement 6: bare GitHub Actions job IDs,
  every OS job of a set-aside repetition, as `ci-experiment:runs` lists
  them per arm. A change there needs this item
  revisited.
- A set-aside job counts toward nothing, including the test-count guard,
  because PP-1083 says its figures are used in nothing.

## Technical Notes

- Entry point: `compare_ci` in `tasks/measure.py` builds each arm's
  `CiRunRecord`s through `record_for`, then calls `compare_arms` or
  `compare_arms_pooled`. Leaving the set-aside jobs out of the records
  before comparing, while carrying them as left-out entries, is one
  approach.
- Goldens: `tests/unit/tasks/fixtures/ci-timing/compare-ci-golden/` and
  `test_compare_ci_golden.py`.

## Drafting Notes

- Scope is limited to `measure:compare-ci`; teaching `ci-experiment:runs`
  to print a ready-made compare-ci command line is left out.
- Priority is medium: PP-1022's next slug is macOS and does not need it,
  but the first ubuntu slug that sets aside a repetition does.

## References

- Source: `meta/plans/2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane.md` (What We're NOT Doing, D4)
- Related: PP-1083, PP-1014, PP-1022
- Harness docs: `tasks/README.md`, "Comparing runs" and "The ci-experiment namespace"
