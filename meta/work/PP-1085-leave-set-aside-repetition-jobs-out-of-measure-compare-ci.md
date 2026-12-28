---
type: "work-item"
id: "PP-1085"
external_id: "PP-1085"
aliases: ["draft-k0h1q3"]
title: "Leave set-aside repetition jobs out of measure:compare-ci"
date: "2026-12-28T00:19:42+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1083"]
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-28T17:30:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1085: Leave set-aside repetition jobs out of measure:compare-ci

**Kind**: Story
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As an agent judging a PP-1014 improvement experiment, I want to name to
`measure:compare-ci` the repetition jobs `ci-experiment:push` set aside for
a re-run, so that a run holding a set-aside job beside landed repetitions
can be compared without that job's figures, speed class or failing tasks,
and its landed repetitions are no longer left out of the comparison.

PP-1083 (merged in PR #357) lets the harness set aside, and re-run once, a
repetition that failed only outside the slug's measured lanes, under the
rule that a set-aside job's figures are used in nothing.
`measure:compare-ci` today reads every job of each run it is given, so on
ubuntu, where one run holds several repetitions, the harness keeps that
rule only by not giving such a run to the comparison at all.

## Context

A run holding a set-aside job beside landed repetitions arises only on an
ubuntu-only slug. On macOS each run holds one repetition, so leaving the
set-aside run out of the arm suffices.

Take an ubuntu run holding baseline repetitions 1 to 5 in which repetition
2 failed in `test:integration:design-automation` and was set aside. The run
still holds four landed repetitions. Given that run, `measure:compare-ci`
takes repetition 2's job time and task times as values of the arm and
places that job in a speed class; in the candidate arm it would also
reject on the job's failing task ("any task that failed in a candidate
run, even one `--qualifying-only` left out, rejects").

So, as merged (PP-1083 decision D19):

- `tasks/README.md`'s **Failed repetitions** says such a run is not given
  to `measure:compare-ci` and not recorded under **Run IDs per arm** in the
  ledger until PP-1085 lets it leave a job out, so its landed repetitions
  are left out of the comparison;
- `ci-experiment:runs` lists, per arm, the runs that count (the completed
  runs with a landed repetition and no set-aside job, described in the
  README as "the runs to give `measure:compare-ci`"), then such runs apart
  from them under `<arm> runs holding a set-aside job (not given to
  measure:compare-ci; see Failed repetitions)`, then the arm's set-aside
  job IDs;
- the PP-1014 experiment ledger's Iteration template puts a run holding a
  set-aside job under **Re-runs** only.

This item lets `measure:compare-ci` leave the set-aside jobs out itself,
and turns each of those three texts into "give that run, with each of its
set-aside jobs named by `--set-aside`".

`ci-experiment:push` sets aside baseline repetitions only, since no record
of task sources exists and every candidate failure rules the slug out.
The flag nevertheless means the same in either arm, so that a later
candidate set-aside needs no change here; the candidate behaviour is
deliberately in scope.

## Requirements

1. `measure:compare-ci` takes `--set-aside <job-id>`, repeatable. Each
   value is a GitHub Actions job ID of a job in a run given as
   `--baseline` or `--candidate`.
2. A set-aside job is left out of everything the comparison judges:
   - every figure (`job:`, `task:`, `crates:`, `lane:`) and the figure
     under test;
   - every speed class, and the counts of jobs left out for speed that a
     **too few runs** verdict reports;
   - the test-count guard: the set-aside job gives no lane count and does
     not stop its run giving one. Where a lane is counted per repetition,
     as in an experiment, each other repetition gives its own count; where
     it is summed over a run, the run sums its other admitted jobs;
   - every critical path: a path through a set-aside job, whatever that
     job's OS, is left out with the set-aside reason of requirement 5;
   - the failing-task check, so a failing task in a set-aside candidate job
     does not reject.
3. `--pooled-stratum` honours `--set-aside` in the same way: the set-aside
   job gives no value to any figure, lanes included, and its failing tasks
   do not reject.
4. `--set-aside` does not change whether a run qualifies. Under
   `--qualifying-only` a run is kept or left out exactly as without the
   flag, and a set-aside job's failing task does not reject whether its
   run is kept or left out.
5. Each set-aside job of the stratum's OS is listed among the left-out
   entries, once, with its run, job name, job ID and the reason
   `set aside by ci-experiment:push for a re-run`, in the report and in
   the JSON document. The set-aside reason takes precedence over every
   other reason a job could be left out for, those of the stratum (did not
   complete, another or no reported CPU count) and of speed included. A
   set-aside job of another OS is accepted, is outside the stratum and is
   not listed, as a job of another OS is not listed today.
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
   the report and JSON of an ubuntu comparison in which one baseline
   repetition job of a multi-repetition run is set aside.
10. `ci-experiment:runs` keeps listing a run holding a set-aside job apart
    from the runs that count, but its label tells the agent to give the
    run to `measure:compare-ci` with `--set-aside` for each of its listed
    set-aside jobs, rather than saying it is not given.
11. `tasks/README.md`:
    - **Comparing runs** describes `--set-aside` in the synopsis and prose,
      with its left-out reason; nothing in the README states that
      `measure:compare-ci` reads every job of each run it is given; and the
      rule that any task that failed in a candidate run rejects, and the
      test-count guard's rules for when a run gives no count, both leave
      out a job named by `--set-aside`;
    - **Failed repetitions** replaces the rule that a run holding a
      set-aside job beside landed repetitions is not given to
      `measure:compare-ci` and not recorded under **Run IDs per arm**, and
      that its landed repetitions are left out of the comparison, with:
      give that run, and pass every set-aside job ID `ci-experiment:runs`
      lists for the arm as `--set-aside`;
    - the `ci-experiment:runs` description names the runs to give
      `measure:compare-ci` as the runs that count and the runs holding a
      set-aside job, the latter with their set-aside jobs as `--set-aside`.
12. The PP-1014 experiment ledger's Iteration template records a run
    holding a set-aside job beside landed repetitions under **Run IDs per
    arm**; its **Re-runs** field asks for that run's set-aside job IDs, as
    given to `--set-aside`, instead of the landed repetitions left out of
    the comparison; and its introduction still points to **Failed
    repetitions** for the rule.

## Acceptance Criteria

- [ ] Given an ubuntu baseline run holding five repetition jobs of which
      repetition 2's job failed in `test:integration:design-automation`,
      when `measure:compare-ci --os ubuntu` is given that run with
      `--set-aside` naming repetition 2's job, then that job gives no value
      to any figure, is placed in no speed class, and is listed as left out
      with its run, job name, job ID and the reason
      `set aside by ci-experiment:push for a re-run`; the other four
      repetitions give their values as without the flag, and without the
      flag repetition 2's job gives values and takes a speed class.
- [ ] Given that run, where repetition 2's failing task cut `lane:<leaf>`
      short, then without `--set-aside` repetition 2's count of the lane is
      listed as a left-out value with the record's reason (the lane did not
      finish), and with `--set-aside` naming its job the test-count guard
      judges the lane from the other four repetitions, does not list the
      lane as not judged, and lists no left-out value of repetition 2.
- [ ] Given a non-experiment ubuntu run whose lane `lane:<leaf>` is summed
      over two admitted jobs, one of which a failing task cut short, then
      without `--set-aside` the run gives no count for the lane, and with
      `--set-aside` naming that job the run's count is the other job's
      count.
- [ ] Given a comparison whose verdict is **too few runs** and whose
      counts of jobs left out for speed include a job left out as
      unclassified, when that job is named with `--set-aside`, then the
      counts no longer include it and it is listed with the set-aside
      reason.
- [ ] Given a candidate run holding a set-aside job whose task failed, then
      with `--set-aside` naming the job the failed task does not reject and
      is not among the failing candidate tasks in the report or the JSON,
      and without `--set-aside` the verdict is rejected naming the task, as
      today.
- [ ] Given a `--pooled-stratum` comparison with at least 5 counted runs
      in each arm, one candidate run holding a set-aside job whose task
      failed and whose job and lane values differ from every other job's,
      then with `--set-aside` naming the job the failed task does not
      reject, the job's values are absent from every pooled spread, the
      `lane:` spread included, and the job is listed with the set-aside
      reason; without it the verdict is rejected naming the task.
- [ ] Given `--qualifying-only` and a candidate run that does not qualify
      and holds a set-aside job whose task failed, then with `--set-aside`
      naming the job the run is still left out as not qualifying and the
      failed task does not reject, and without it the verdict is rejected
      naming the task.
- [ ] Given a macOS run whose only repetition's macOS job passed but was
      set aside, because its ubuntu job failed, when compared with
      `--os macos --cpus 3` and `--set-aside` naming the macOS job, then
      the job gives no value, takes no speed class, and is listed with the
      set-aside reason; when that job's speed is also not reported, or it
      ran at another CPU count, it is listed once, with the set-aside
      reason only.
- [ ] Given a macOS run that reports its critical path without
      `--set-aside`, then with `--set-aside` naming a macOS job on the path
      the path is left out with the set-aside reason; and with
      `--set-aside` naming only an ubuntu job on the path, the path is left
      out with the set-aside reason and the ubuntu job is not listed.
- [ ] Given `--os ubuntu` and `--set-aside` naming the macOS job of a given
      run, then the command exits 0, the job is not among the left-out
      entries in the report or the JSON, and every figure is as without
      the flag.
- [ ] Given `--set-aside` naming a job ID that belongs to no run given in
      either arm, then `measure:compare-ci` refuses with exit 1 and names
      the job ID and every run given; given the same job ID twice, it
      refuses with exit 1 and names the job ID.
- [ ] Given `--json`, then the document's `schema_version` is 2 and each
      set-aside job of the stratum's OS appears among the left-out entries
      with its run, job name, job ID and the set-aside reason.
- [ ] Given no `--set-aside`, then every existing compare-ci golden passes
      unchanged; and a new golden pins, in report and JSON, an ubuntu
      comparison with one set-aside baseline repetition job of a
      multi-repetition run, showing its set-aside left-out line and entry.
- [ ] Given a slug with measured lanes and a run holding a set-aside job
      beside landed repetitions, then `ci-experiment:runs` lists that run
      apart from the runs that count with its set-aside jobs, under a
      label that says to give it to `measure:compare-ci` with
      `--set-aside` for each, and the output does not say the run is not
      given to `measure:compare-ci`.
- [ ] `tasks/README.md`'s **Comparing runs** synopsis and prose describe
      `--set-aside` and its left-out reason, its failing-task and
      test-count-guard rules leave out a job named by `--set-aside`, and
      the README does not state that `measure:compare-ci` reads every job
      of each run it is given.
- [ ] `tasks/README.md`'s **Failed repetitions** tells an agent to give a
      run holding a set-aside job beside landed repetitions to
      `measure:compare-ci` with every set-aside job ID `ci-experiment:runs`
      lists for the arm as `--set-aside`, and no longer says such a run is
      not given to it, not recorded under **Run IDs per arm**, or that its
      landed repetitions are left out of the comparison; the
      `ci-experiment:runs` description says the same.
- [ ] The PP-1014 experiment ledger's Iteration template records such a
      run under **Run IDs per arm** and no longer under **Re-runs** only;
      its **Re-runs** field asks for the run's set-aside job IDs and no
      longer for landed repetitions left out of the comparison; and its
      introduction still names **Failed repetitions**.

## Open Questions

None.

## Dependencies

- Blocked by: none. PP-1083 (merged in PR #357) supplies the set-aside
  job IDs `ci-experiment:runs` lists and the **Failed repetitions** rule
  this item rewrites.
- Blocks: PP-1022's ubuntu slugs, softly. A verdict from any ubuntu slug
  whose `ci-experiment:runs` lists a run holding a set-aside job should
  wait for this item, or be judged with that run's landed repetitions left
  out, as the merged rule says.
- Supersedes: PP-1083 decisions D4 and D19 (a run holding a set-aside job
  is not compared until this item); the PP-1083 plan is a record and is
  not edited.

## Assumptions

- The flag is given by job ID rather than by repetition, since
  `measure:compare-ci` takes runs, not slugs, and a job ID is what
  `ci-experiment:runs` lists.
- The input matches PP-1083 requirement 6: bare GitHub Actions job IDs,
  every OS job of a set-aside repetition, as `ci-experiment:runs` lists
  them per arm. A change there needs this item revisited.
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
- The `ci-experiment:runs` label is built in
  `tasks/ci_experiment/failed_repetitions.py` (the arm's runs
  `described`).
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`.

## Drafting Notes

- Teaching `ci-experiment:runs` to print a ready-made compare-ci command
  line is left out; only its label's instruction changes.
- Priority is medium: PP-1022's next slug is macOS and does not need it,
  but the first ubuntu slug that sets aside a repetition does.

## References

- Harness docs: `tasks/README.md`, "Comparing runs" and "The ci-experiment
  namespace" (**Failed repetitions** and the `ci-experiment:runs`
  description)
- Source: `meta/plans/2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane.md` (What We're NOT Doing, D4, D19)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Related: PP-1083, PP-1014, PP-1022
