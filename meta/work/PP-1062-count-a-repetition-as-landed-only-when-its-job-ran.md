---
type: "work-item"
id: "PP-1062"
external_id: "PP-1062"
aliases: ["draft-aeztay"]
title: "Count a repetition as landed only when its job ran"
date: "2026-12-23T00:29:54+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1043", "work-item:PP-1063"]
relates_to: ["work-item:PP-1015", "work-item:PP-1052"]
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-23T10:56:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1062: Count a repetition as landed only when its job ran

**Kind**: Bug
**Status**: Done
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

The fix judges each repetition by its own job. Because a repetition
that no longer counts would otherwise be topped up, the item also
decides what happens to a failed one: the push refuses rather than hide
the failure behind fresh repetitions. `ci-experiment:runs` names why each
repetition did not land, so an operator can tell a runner shortage from
a failing task.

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

Each attempt of the experiment carries one repetition, numbered as the
attempt. The full history, read from GitHub on 2026-12-23:

| Arm | Attempt | Run | Run conclusion | Gate | Repetition job |
|-----|---------|-----|----------------|------|----------------|
| baseline | 1 | 50941781142 | `success` | `success` | `success` |
| baseline | 2 | 51114887796 | `failure` | `failure` | `skipped` |
| baseline | 3 | 51145425368 | `failure` | `success` | `cancelled` |
| baseline | 4 | 51153087570 | `failure` | `success` | `cancelled` |
| baseline | 5 | 51160330197 | `failure` | `success` | `cancelled` |
| baseline | 6 | 51167260402 | `failure` | `success` | `cancelled` |
| baseline | 7 | 51204712292 | `failure` | `success` | `cancelled` |
| candidate | 1 | 51019499274 | `failure` | `failure` | `skipped` |
| candidate | 2 | 51106342399 | `success` | `success` | `success` |
| candidate | 3 | 51149569193 | `failure` | `success` | `cancelled` |
| candidate | 4 | 51156675625 | `failure` | `success` | `cancelled` |
| candidate | 5 | 51163841190 | `failure` | `success` | `cancelled` |
| candidate | 6 | 51170868779 | `success` | `success` | `success` |

The current code counts baseline 6 (attempts 1 and 3–7) and candidate 5
(attempts 2–6); the repetitions that ran are baseline 1 and candidate 2.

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
use, and a candidate with a failed task is never accepted (see Failed
repetitions), so a failed repetition cannot stand in for a sample
either.

In this item "run" means the GitHub workflow run of an attempt, which
holds its gate job and one job per repetition (named
`<slug> / <arm> / <os> / rep <n>`). A repetition is **landed** when it
counts toward an arm's `--repetitions` target, which includes a
repetition still pending (`ArmHistory.landed_repetitions`, as PP-1052
defines it); it is **settled** when it has landed and its job is
finished (`ArmHistory.settled_repetitions`). A repetition whose job
finished with any conclusion other than `success` is neither.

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
- **Landed but not settled** (pending; the existing rule that a pending
  or in-flight attempt counts): the attempt was pushed under 5 minutes ago
  and has no run listed yet, or its repetition job is queued or in
  progress, or its run is in flight and the job is not yet listed. Such
  a repetition counts toward `landed_repetitions`, as today, and not
  toward `settled_repetitions`.
- **Not landed**:
  - its repetition job concluded `cancelled`, whether or not a runner
    picked it up (for want of a runner, or cancelled by hand or by
    GitHub);
  - its repetition job concluded `failure` or `timed_out`: the job ran
    and did not complete its task, which is never accepted as a sample,
    and the push refuses (see Failed repetitions below);
  - its repetition job concluded `skipped`, or is missing from a
    completed run;
  - the gate rejected the attempt, the run was cancelled or failed to
    start, as today.
- A repetition that was cancelled (before or after a runner picked it
  up), skipped or missing from a completed run is not landed and is
  owed again: the next push tops the arm up with a new repetition
  number, as for a rejected attempt today.
- An attempt can land some of its repetitions and not others; the arm's
  counts are summed per repetition, not per attempt.
- When the plan runs on several OSes, a repetition number has one job per
  OS. Repetition *n* is landed and settled only when every OS's job for
  *n* concluded `success`; it is pending (landed, not settled) while any of
  them is queued or in progress or not yet listed in an in-flight run; a
  `failure` or `timed_out` on any OS refuses the push (see Failed
  repetitions); otherwise it is not landed and owed again, with the reason
  of the first OS, in the plan's order, whose job did not succeed.
- A repetition is judged by its job's conclusion alone, never by
  whether a runner name is present.
- `ci-experiment:runs` keeps its current line for an attempt whose
  repetitions all landed. Only when a repetition of an attempt did not land
  does that attempt's line add how many of its repetitions landed and list
  each that did not with its reason: `cancelled`, `failed` (for `failure`
  or `timed_out`), `skipped`, or `missing` (absent from a completed run).
  The arm totals are landed repetitions, as defined above.
- `ci-experiment:push`, after waiting on a run, reports the run's gate
  outcome and its landed repetitions separately: the progress line
  states whether the gate passed, gives each arm's landed count by the
  rule above, and lists each repetition of that run that did not land
  with its reason. Then it carries on as for any arm short of its
  target: it pushes a top-up with the next repetition number, or
  refuses if a repetition failed.

### Failed repetitions

A candidate with any failed task is never accepted: the epic PP-1014's
decision rule accepts a candidate only on valid timing samples with no
regression, and this item takes a failed task to rule the candidate
out (decided on 2026-12-23). A top-up would hide the failure behind
fresh repetitions, so a failed repetition stops the push rather than
being topped up:

- When any attempt of the experiment has a repetition job that
  concluded `failure` or `timed_out`, `ci-experiment:push` refuses:
  it pushes nothing, exits with code 1, and its message names the
  attempt, the repetition and the job (`<slug> / <arm> / <os> / rep
  <n>`). The refusal applies equally when the push finds the failure in
  the recorded history before pushing and when it finds it while
  waiting on a run it pushed; `--dry-run` refuses the same way.
- `ci-experiment:runs` does not refuse: it reports the failed
  repetition as not landed, with the reason `failed`, alongside the
  arm's counts.
- A repetition whose job concluded `cancelled` (before or after a
  runner picked it up) or `skipped`, or that is missing from a
  completed run, does not trigger the refusal.
- The refusal is experiment-wide: a failed repetition in either arm
  refuses a push, even one that would top up only the other arm.
- The check reads the repetition jobs of every completed run, whatever
  the run's conclusion, including a run concluded `cancelled` (for
  example, cancelled by hand after one repetition failed). A failed
  repetition in such a run refuses too.
- The refusal identifies the attempt by its arm and attempt number (as
  in its bookmark `ci-experiment/<slug>/<arm>/<n>`).
- The refusal gives the reason by the arm that failed: a failed
  candidate task rules the candidate out; a failed baseline task leaves
  the experiment without a valid baseline. Either way the slug can no
  longer be pushed: fix the task, then start a new slug.

### Out of scope

- Re-trying or re-queuing cancelled jobs, or choosing another runner
  label when hosted macOS runners are short.
- Changing the gate job, the 5-minute run-listing patience or the budget
  limits.
- Any way to override the failed-repetition refusal (for example, a
  flag to accept or retry a failed repetition); the slug can no longer
  be pushed, so the operator fixes the task, then starts a new
  experiment slug.
- Correcting the E1 ledger's macOS counts, which the PP-1043 operator
  records by hand.

## Acceptance Criteria

- [x] Given a recorded attempt run of one repetition, completed with
      conclusion `failure`, whose gate job concluded `success` and whose
      repetition job concluded `cancelled` with no runner name (the live
      run 51145425368's shape), when `ci-experiment:runs` reports the
      arm, then the attempt counts 0 landed repetitions, the arm's
      total excludes it, and the output lists repetition 1 as not landed
      with the reason `cancelled`. This test fails on the current code.
- [x] Given the same run but with a runner name on the cancelled
      repetition job (a hand cancel after it started), when
      `ci-experiment:runs` reports the arm, then the attempt counts 0
      landed with the reason `cancelled`, and when `ci-experiment:push --
      --repetitions 1 --dry-run` is planned, then it plans a top-up
      carrying repetition 2.
- [x] Given a baseline arm whose repetitions run on `ubuntu-latest`,
      with attempt 1 carrying repetitions 1–5, whose gate passed, with repetition 1 `success` and repetitions 2–5
      `cancelled`, when `ci-experiment:push -- --repetitions 5 --dry-run`
      is planned for that arm, then it plans an attempt carrying
      repetitions 6–9. This test fails on the current code.
- [x] Given the same history, when `ArmHistory` is built, then both
      `landed_repetitions` and `settled_repetitions` are 1. This test
      fails on the current code.
- [x] Given a completed run whose gate passed and whose repetition job
      concluded `failure`, when the arm's history is read, then the
      repetition does not count as landed. This replaces the
      `GATE_PASSED` case of
      `test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate`
      and fails on the current code.
- [x] Given an arm history in which attempt 2's run passed its gate and
      its repetition 3 job (`<slug> / <arm> / <os> / rep 3`) concluded
      `failure`, when `ci-experiment:push -- --repetitions 5` (with or
      without `--dry-run`) is run, then it pushes nothing, exits with code
      1, and its message names attempt 2, repetition 3 and that job.
      The same holds for a repetition job concluded `timed_out`. This
      test fails on the current code, which tops the arm up instead.
- [x] Given a run concluded `cancelled` whose gate passed and whose
      repetition 2 job concluded `failure` before the run was cancelled,
      when `ci-experiment:push` is run, then it refuses with exit code 1
      and names that attempt, repetition 2 and its job.
- [x] Given a failed repetition job in the baseline arm and a candidate
      arm short of its target, when `ci-experiment:push -- --repetitions
      5` is run, then it refuses with exit code 1 and names the baseline
      job.
- [x] Given an alternating push waiting on a run it pushed, when that
      run's repetition job concludes `failure`, then the push stops
      before pushing another attempt, exits with code 1 and names the
      attempt, the repetition and the job.
- [x] Given the same history with the failed repetition, when
      `ci-experiment:runs` reports the arm, then it exits 0 and shows
      the repetition as not landed with the reason `failed`.
- [x] Given a history whose only non-landed repetitions were cancelled
      (with or without a runner) or skipped, when `ci-experiment:push`
      is planned, then it does not refuse and plans the top-up.
- [x] Given a completed run whose gate passed and whose repetition job
      concluded `skipped`, or whose repetition job is missing from the
      jobs listing, then the repetition does not count as landed and
      `ci-experiment:runs` lists it with the reason `skipped` or
      `missing`.
- [x] Given an in-flight run whose gate passed and whose jobs listing
      does not yet include repetition 2, then repetition 2 counts toward
      `landed_repetitions` but not `settled_repetitions`.
- [x] Given an in-flight run whose gate passed, with one repetition job
      `queued`, one `in_progress` and one already concluded `cancelled`,
      then the queued and in-progress repetitions count toward
      `landed_repetitions` but not `settled_repetitions`, and the
      cancelled one counts toward neither.
- [x] Given an attempt pushed under 5 minutes ago with no run listed,
      then its repetitions still count toward `landed_repetitions` and
      not `settled_repetitions` (unchanged behaviour; passes before and
      after the fix).
- [x] Given a completed run with conclusion `success`, then every
      repetition it carries counts as landed and settled (unchanged
      behaviour).
- [x] Given an alternating push (one that pushes an attempt, waits for
      its run, then pushes the next) that waits on a run whose gate passed and
      whose repetition was cancelled, when the push settles it, then the
      progress line states that the gate passed, its landed counts
      exclude that repetition, it lists the repetition as not landed with
      the reason `cancelled`, and the push then pushes a top-up carrying
      the next repetition number for that arm.
- [x] Given a fixture of the 13 attempts in the Context table, when
      `ci-experiment:runs` reports the experiment, then it reports
      baseline 1 and candidate 2 landed repetitions (the current code
      reports baseline 6 and candidate 5).
- [x] In the output criteria above, tests assert the counts, the
      repetition numbers, the job names and the reason tokens
      (`cancelled`, `failed`, `skipped`, `missing`), not the surrounding
      wording.
- [x] PP-1052's fix stays intact: every test it added (including those in
      `tests/unit/tasks/ci_experiment/test_vcs.py` and the `runs` and
      `push` tests over a real `JjExperimentRepository` with an `@git`
      bookmark) passes unchanged, so an attempt named by several remote
      bookmarks is still counted once.
- [x] Given a plan on `macos-latest` and `ubuntu-latest`, then repetition
      *n* is landed and settled only when both its jobs concluded
      `success`; it is landed but not settled while either is queued or in
      progress; it is not landed, with the reason `cancelled`, when one was
      cancelled and the other succeeded; and a `failure` on either refuses
      `ci-experiment:push`.
- [x] Repetition jobs of an in-flight run are read when an arm's history is
      built, never while the push polls a run every 30 seconds:
      `test_polling_counts_every_request_until_the_hours_limit` passes
      unchanged, and a test pins the request cost of `ci-experiment:runs`
      (one per attempt, one more for the jobs of each run in flight or not
      succeeded, one more for each rejected attempt's gate reasons), which
      the `runs` docstring and the README's API-request paragraph state.
- [x] `tasks/README.md` states the new definition of a landed repetition
      where it describes `--repetitions` and `ci-experiment:runs`.
- [x] A manual check against the live experiment `e1-release-guard-macos`:
      the verifier records, per arm, the runs whose repetition job
      concluded `success` (baseline 1 and candidate 2 as of 2026-12-23,
      per the Context table), then `ci-experiment:runs -- --slug
      e1-release-guard-macos` reports exactly those counts, and
      `ci-experiment:push -- --slug e1-release-guard-macos --repetitions 5
      --dry-run` plans 5 minus that count for each arm (or refuses, if a
      repetition has since failed). If the experiment no longer exists,
      the Context-table fixture criterion stands in for this check.
- [x] `mise run` exits 0.

## Open Questions

None. Whether a failed repetition should stop the push was decided on
2026-12-23: it refuses (see Failed repetitions). Three questions raised by
the codebase research were settled on 2026-12-23: `ci-experiment:runs`
adds per-repetition detail only when a repetition did not land; on a
multi-OS plan a repetition lands only when every OS's job succeeded; and
in-flight runs' jobs are read only when a history is built, never when
polling.

## Dependencies

- Blocked by: none. The harness code it fixes is merged on main, and
  PP-1052's fix is in place.
- Blocks: PP-1043 (E1's macOS half cannot reach 5 landed repetitions per
  arm while the harness over-counts). When this item is promoted and gets
  its ID, add it to PP-1043's `blocked_by`. Also PP-1063, whose
  per-class count reads this item's per-repetition outcomes.
- Related: PP-1015 (built the harness), PP-1052 (the other landed-count
  bug, whose fix must be kept).
- Affects every experiment run on the harness (the experiment children
  of PP-1014): once this lands, an experiment with a failed repetition
  refuses further pushes, and landed counts may fall. The PP-1043
  operator and any other in-flight experiment's operator should be told
  when it lands.
- The manual check needs read access to the GitHub Actions API and the
  `e1-release-guard-macos` experiment still in place.

## Assumptions

- A repetition job's conclusion is the only signal of whether it
  produced a timing sample; the harness need not read the job's logs or
  timings to decide it landed.
- Each repetition has one job per OS of the plan, named
  `<slug> / <arm> / <os> / rep <n>`, as
  `name_by_repetition` in `tasks/ci_experiment/generator.py` writes it,
  so a job can be matched to its repetition by name. When the gate
  fails, GitHub lists the repetition matrix as a single `skipped` job
  with its name unexpanded (`<slug> / <arm> / ${{ matrix.os }} / rep
  ${{ matrix.rep }}`), but such an attempt is already not landed by its
  gate.
- GitHub may report a job that exceeds its `timeout-minutes` as
  `cancelled` rather than `timed_out`. The harness goes by the
  conclusion alone, so such a job is topped up; only a `timed_out` or
  `failure` conclusion refuses.

## Technical Notes

- The jobs listing `_gate_job_of` already pages through
  (`repos/<repo>/actions/runs/<id>/jobs`) also holds the repetition
  jobs, so reading them adds no request for a run that is not `success`.
  A run whose conclusion is `success` has every job succeeded and can
  still be classified without the listing.
- The pending criteria need the jobs of an in-flight run, which today
  cost nothing extra. They are read only when an arm's history is built
  (`RunTracker.run_for`), costing one more request per in-flight attempt,
  and never on the 30-second poll (`run_status`) or while waiting for a
  freshly pushed run to be listed (decided on 2026-12-23).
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
  including a `cancelled` job that did reach a runner (a hand cancel,
  or a timeout GitHub reports as `cancelled`): a partly run repetition
  yields no usable timing either.
- Took a failed task to rule a candidate out, so a failed repetition is
  never a sample and cannot count toward the target, and, by decision,
  it stops the push: topping it up would hide the failure.
- Kept the existing rule that pending and in-flight repetitions count
  toward the target (so a push does not double-push while a run is
  queued), and extended it per repetition rather than per attempt.
- Put the README wording change in scope because it states the defective
  rule as the intended one.

## References

- GitHub Actions runs and jobs of the `e1-release-guard-macos`
  experiment (the Context table), read on 2026-12-23
- Code: `tasks/ci_experiment/runs.py` (`RunTracker._classified`),
  `tasks/ci_experiment/history.py` (`standing_of`, `ArmHistory`),
  `tasks/ci_experiment/push.py` (`_settle`, `_require_landed`),
  `tests/unit/tasks/ci_experiment/test_runs.py`, `tasks/README.md`
- Related: PP-1014, PP-1015, PP-1043, PP-1052
