---
type: "work-item"
id: "PP-1083"
external_id: "PP-1083"
aliases: ["draft-scdk7m"]
title: "Re-run once a repetition that failed only outside the measured lane"
date: "2026-12-27T23:55:41+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "in-progress"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022"]
relates_to: ["work-item:PP-1080", "work-item:PP-1063", "work-item:PP-1062", "work-item:PP-1043"]
tags: ["build-system", "ci", "measurement", "experiments", "flakes"]
last_updated: "2026-12-31T15:59:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1083: Re-run once a repetition that failed only outside the measured lane

**Kind**: Story
**Status**: In Progress
**Priority**: High
**Author**: Toby Clemson

## Summary

As an agent running a PP-1014 improvement experiment, I want
`ci-experiment:push` to re-run, once, a repetition whose job failed only on
tests outside the lane the slug measures, so that a flake in unrelated code
no longer rules out a whole slug. Today one failed repetition, in either
arm, rules out the slug for good. Toby Clemson decided on 2026-12-27
(option B) to relax that guardrail to exactly this: one recorded re-run per
repetition, with every other failure still ruling the slug out. A job that
timed out, or failed in a step other than the one running the job's tasks,
did not fail "on tests" and is outside the relaxation.

## Context

**The decision.** Toby Clemson's option B, given on 2026-12-27 to the agent
driving PP-1022: allow one recorded re-run of a repetition that fails only
on a test outside the lane being measured. The re-run replaces it; every
re-run is recorded with the failed run's ID and failing test; a second
failure of the same repetition, a failure inside the measured lane, or any
failure in the candidate's changed code still rules out the slug; the
job-duration figure of a failed run is never used. The decision was given
in conversation; this item is its written record.

**Why.** PP-1022's macOS slugs were ruled out twice by flakes in tests
outside the measured release-guard lane, both in the baseline arm:

- a launcher cache-lock race in `test:integration:entrypoint`, being fixed
  by PP-1082 (PR #353);
- design-automation daemon timeouts in
  `test:integration:design-automation`, worked on in PP-1080 (PRs #350,
  #351, #354). Its cause is still unattributed: the tests time out part
  way through the lane rather than at its start. About 8% of macOS
  repetitions hit it.

Earlier, the ledger's Iterations `e1-release-guard-macos-3`, `-4`, `-5` and
`-6` (PP-1043, in `meta/measurements/PP-1014-experiment-ledger.md`) were
each ruled out the same way, by a flake in a task the candidate does not
touch. A macOS experiment needs about 20 runs for 10 repetitions per arm,
so at an 8% flake rate per repetition a slug is more likely than not to be
ruled out before it reaches its target, and every restart re-spends the
macOS budget.

The figures PP-1022 is judged by are the `test-integration` job time and
the `test:integration:release-guard` task time, on ubuntu and on 3-CPU
macOS.

**Today's rule.** `tasks/README.md`, "The ci-experiment namespace",
**Failed repetitions**: any repetition job concluded `failure` or
`timed_out`, in either arm and any run, makes every `ci-experiment:push`,
dry runs included, refuse with exit 1, and the slug can never be pushed
again; a push already waiting on a run stops for good. The harness already
re-pushes, as new repetition numbers in new attempts, repetitions that were
cancelled, skipped or missing from a completed run; a repetition number is
never reused. PP-1014's decision rule requires that "no task fails in any
of its runs". `measure:compare-ci` judges the run IDs it is given for each
arm.

## Requirements

Terms used below:

- A **repetition job** is one job of one repetition, on one OS. A run on
  ubuntu can hold several repetitions; on macOS each attempt's run holds
  one.
- A **re-run** is a newly pushed repetition, with a new repetition number,
  in a new attempt of the failed repetition's arm, on every OS the slug
  runs, recorded as replacing the failed one. It is not GitHub's "re-run failed jobs", which would
  keep the run ID.
- The **task step** is the step of the repetition job that runs the job
  under test's `mise` tasks, as in `main.yml`. Set-up, cache restore and
  the runner speed probe (`mise run host:runner-speed`) are other steps.

1. **The measured lane is named.** A slug records the lane or lanes it
   measures, as `mise` task names (for PP-1022,
   `test:integration:release-guard`), given at its first push and fixed
   thereafter, like the job and OSes: a later push naming different lanes
   refuses with exit 1, as a conflicting job does. A slug that names no
   measured lane keeps today's rule: any failed repetition rules it out.
2. **Eligible for a re-run.** A failed repetition job is eligible when all
   of these hold:
   - it concluded `failure`, not `timed_out`;
   - the step that failed is the task step;
   - the tasks `mise` reported failing can be read from the job's log,
     there is at least one, and for each a failing test can be read;
   - none of those failing tasks is a measured lane;
   - in the candidate arm only, the failure is not in the candidate's
     changed code (requirement 4);
   - its repetition has not already been re-run;
   - the slug has set aside fewer than 3 repetitions before it, in either
     arm.
3. **The push re-runs it.** `ci-experiment:push`, a fresh push or one
   already waiting on the run, pushes one re-run for each eligible failure
   in place of refusing, and carries on topping up as usual. A dry run
   lists the re-runs it would push and exits 0. A re-run is an ordinary
   attempt for every limit: like any repetition, it takes room under the
   arm's cap of three times the target once it lands, and it counts
   toward the daily run and macOS limits. A re-run owed when the arm has
   reached its cap is reported as cap reached, as any owed attempt is
   today; the slug is not ruled out. An eligible failure in an arm that
   has already met its target is set aside, recorded and counted toward
   the slug's limit of 3, but needs no re-run.
   The failed repetition's jobs, on every OS, are set aside; other
   repetitions in the same run land or not as they would today. The set-aside job lands in no
   speed class, takes no place toward the target, and its job duration and
   task times are used in no figure the harness or the ledger reports.
4. **Still ruled out.** Each of these still makes every push of the slug
   refuse with exit 1, naming the rule it met:
   - a failing task that is a measured lane;
   - a job that timed out, or failed in a step other than the task step;
   - failing tasks, or a failing test for one of them, that cannot be read;
   - a failure of a repetition that was already re-run, whatever its task;
   - a failure that would otherwise be eligible once the slug has set
     aside 3 repetitions: many failures outside the measured lane signal a
     broader problem the experiment should not paper over;
   - in the candidate arm, a failure in the candidate's changed code. It
     is in the changed code when a failing test's file, or any source the
     failing task declares, is among the paths the candidate changes
     relative to the base. When the harness cannot show the failure lies
     outside those paths, including when the task declares no sources or
     a failing test's file cannot be found, it treats it as inside them. If the repository holds no record of
     task sources at all, every candidate-arm failure counts as inside the
     changed code.
   These conditions apply to both arms, except the changed-code rule,
   which applies to the candidate arm only.
5. **A re-run that does not land.** A re-run cancelled, skipped or missing
   from its run is owed again, as any repetition is today, and still
   counts as its repetition's one re-run: a failure of the repeated
   attempt is a second failure.
6. **Recorded in the harness output.** `ci-experiment:push` and
   `ci-experiment:runs` report every re-run, pushed or pending, with: the
   arm; the failed repetition's number; the failed run's ID and job; every
   failing task, each with the first failing test its runner names; and
   the re-run's repetition number and run ID once it has one.
   `ci-experiment:runs` lists, per arm, the run IDs that count, without
   any run whose only repetition was set aside, and the job IDs of the
   set-aside jobs.
7. **Recorded in the ledger.** The PP-1014 experiment ledger's Iteration
   template gains a **Re-runs** field listing, for each re-run, the same
   fields as requirement 6, or `none`. The ledger's introduction, the
   README's **Failed repetitions** and **Exit codes** sections, and
   PP-1014's decision rule each state: one re-run per repetition; the
   eligibility conditions of requirement 2; the rule-out cases of
   requirement 4; and that a set-aside job's figures are never used.
8. **The decision rule agrees.** PP-1014's decision rule reads "no task
   fails in any of its runs" as excluding a repetition job set aside for a
   re-run under this rule. Teaching `measure:compare-ci` to accept the
   set-aside jobs and leave them out of every figure, class and failure
   check is moved to a follow-up item: PP-1022's macOS slugs hold one
   repetition per run, so leaving a set-aside run out of the arm is
   enough. Until then, the README states that `measure:compare-ci` reads
   every job of each run it is given.
9. **Repetition jobs run every task to its end.** In CI experiment
   repetition jobs only, the task step runs its tasks with `mise run
   --continue-on-error`, so a task that fails outside the measured lane
   does not stop the measured lane, which can then be shown to have
   passed. A failed task still fails the step and the job (`failure`).
   PR and `main` CI, as `main.yml` defines them, do not change. Both arms
   of a slug share the one job definition; a slug whose attempts were
   pushed without the flag is finished as it began (from a workspace at
   its base) or started again.

## Acceptance Criteria

- [x] Given a slug whose first push named `test:integration:release-guard`
      as its measured lane, when a later push names a different measured
      lane, then it refuses with exit 1, as for a conflicting job.
- [x] Given that slug, when baseline repetition 3's job fails with `mise`
      reporting only `test:integration:design-automation` failing, and a
      failing test read for it, then the next `ci-experiment:push` records
      exactly one re-run against repetition 3, in the baseline arm, with a
      new repetition number, and prints: baseline, repetition 3, the failed run's ID and
      job, the failing task and test, and the new repetition number.
- [x] Given a push already waiting on that run, when the run completes,
      then that push pushes the re-run and carries on; and a `--dry-run`
      of the slug lists the re-run it would push and exits 0.
- [x] Given the re-run lands, then `ci-experiment:runs` shows it against
      the failed run with every field of requirement 6; the per-class
      counts include the re-run and not the failed job; and the run IDs it
      lists for the baseline arm leave out the failed run, which held only
      that repetition.
- [x] Given a failed job in which two tasks outside the measured lane
      failed, then both tasks and their failing tests are reported.
- [x] Given a record of task sources exists, and a candidate repetition
      failed only in `test:integration:design-automation`, and neither
      that task's declared sources nor the failing test's file is among
      the candidate's changed paths, when the slug is pushed, then one
      re-run is pushed.
      Not applicable, as Dependencies says: no record of task sources exists,
      so the condition cannot arise. The next criterion covers that case, and
      the path test follows as its own item.
- [x] Given no record of task sources exists, when any candidate
      repetition fails, then the push refuses with exit 1 and names the
      changed-code rule.
- [x] Given a candidate repetition whose failing task's declared sources,
      or failing test's file, the candidate changes relative to the base,
      or whose failing task declares no sources, or a failing test whose
      file cannot be found, when the slug is pushed,
      then the push refuses with exit 1, names the changed-code rule and,
      where there is one, the changed path.
- [x] Given a slug run on ubuntu and macOS, when a repetition's ubuntu
      job fails eligibly and its macOS job passes, then both jobs are set
      aside and the re-run is pushed on both OSes.
- [x] Given a repetition that was already re-run once, when its re-run
      fails, on any task, then every later push of the slug refuses with
      exit 1, naming both failed runs.
- [x] Given a re-run cancelled for want of a runner, when the slug is
      pushed, then the re-run is pushed again, and a failure of that
      attempt rules the slug out as a second failure.
- [x] Given a repetition whose failing tasks include a measured lane, when
      the slug is pushed, then the push refuses with exit 1, names the
      measured-lane rule, and pushes no re-run.
- [x] Given a repetition job that concluded `timed_out`, or failed in the
      runner speed probe or set-up step, or whose failing tasks or failing
      test cannot be read from its log, when the slug is pushed, then the
      push refuses with exit 1 and names that reason.
- [x] Given a slug that named no measured lane, when any repetition fails,
      then the push refuses exactly as it does today.
- [x] Given an arm one landed repetition short of its cap, when an
      eligible failure's re-run lands, then the next push reports the cap
      reached; and the failed repetition itself took no room.
- [x] Given a slug that has set aside 3 repetitions, when a fourth
      repetition fails in a way that would otherwise be eligible, then the
      push refuses with exit 1 and names the limit of 3.
- [x] Given an arm that has already met its target, when one of its
      repetitions fails eligibly, then the push reports it as set aside,
      counts it toward the limit of 3, and pushes no re-run for it.
- [ ] Given a slug started from a base that includes this item, when its
      repetition job is generated, then its task step runs `mise run
      --continue-on-error <task>`, while no job of `main.yml` passes
      `--continue-on-error`; and when a task outside the measured lane
      fails, the measured lane still runs to its end and the job
      concludes `failure`.
- [x] Given a slug whose earlier attempts' repetition jobs stop at the
      first failed task, when it is pushed from a harness that would add
      `--continue-on-error`, then the push refuses with exit 1 and says to
      finish it from a workspace at its base or start a new slug.
- [x] The ledger's Iteration template has a **Re-runs** field with the
      fields of requirement 6, and the ledger's introduction, the README's
      **Failed repetitions** and **Exit codes** sections and PP-1014's
      decision rule each state the four points listed in requirement 7.

## Open Questions

None. The questions raised while drafting are settled under Decisions.

## Decisions

- **Timeouts, set-up and probe failures stay fatal**, as the user's
  wording is "fails only on a test" outside the measured lane. Decided
  in: plan (coordinator, 2026-12-28).
- **At most 3 set-asides per slug**, in addition to at most one re-run
  per repetition; a fourth eligible failure rules the slug out, since many
  failures outside the measured lane signal a broader problem the
  experiment should not paper over. Decided in: plan (coordinator,
  2026-12-28).
- **An eligible failure in an arm that has already met its target** still
  counts toward the limit and is recorded, but needs no re-run. Decided
  in: plan (coordinator, 2026-12-28).
- **`measure:compare-ci --set-aside <job-id>` is a follow-up item**:
  PP-1022's macOS runs hold one repetition per run, so leaving the run
  out suffices. Decided in: plan (coordinator, 2026-12-28).
- **One failing test per failing task**: the CI timing tool's runner
  readers each name only the first failing test, so every failing task is
  recorded with its first failing test rather than every failing test.
  Decided in: plan (coordinator, 2026-12-28).
- **Repetition jobs run with `--continue-on-error`**: in both real
  PP-1022 flakes mise stopped `test:integration:release-guard` mid-test
  when another lane failed, so the measured lane could not be shown to
  have passed and neither flake would be set aside. In CI experiment
  repetition jobs only, tasks run with `mise run --continue-on-error`;
  PR and `main` CI do not change. Decided in: plan (the user's decision
  of 2026-12-28, option A).
- **Task sources**: research found no record of the sources each task
  declares, so every candidate-arm failure counts as inside the changed
  code (requirement 4's fallback); the path test follows as its own item.

## Dependencies

- Blocked by: none. Research found no record of task sources, so this
  item ships the fail-closed fallback (and its criterion), the criterion
  for a candidate re-run does not apply, and the path test follows as its
  own item; building such a record is not in this item's scope.
- Blocks: PP-1022. Its next macOS slug can use the rule only once this has
  merged to `main` and the slug starts from a base that includes it: a
  first push naming measured lanes refuses a base whose harness has no
  `tasks/ci_experiment/failed_repetitions.py`. The existing slugs
  `release-guard-canary-macos` and `release-guard-canary-macos-2` name no
  measured lane and keep today's rule, finished from a workspace at their
  base, since a newer harness refuses a slug begun stopping at the first
  failed task. PP-1022's `blocked_by` names this item.
- Other experiments: every PP-1014 slug in flight when this merges is
  pushed from a workspace at its own base, under the rule its base holds;
  the amended decision rule applies to verdicts recorded after the merge.
- External: GitHub Actions job logs, which the eligibility test reads, are
  kept for the repository's retention period; a log that has expired or
  cannot be fetched makes the failure unreadable and so fatal. Reading the
  logs counts against the harness's shared limit of 1,000 GitHub API
  requests an hour; a read refused for the limit waits (exit 75), as other
  reads do.

## Assumptions

- A re-run is an ordinary attempt for the budget (requirement 3); the user
  set no different accounting. The harness's cap counts landed
  repetitions only, so a re-run takes room once it lands.
- The rule applies to both arms; only the changed-code rule is
  candidate-only.

## Technical Notes

- The harness: `tasks/ci_experiment/` (failed-repetition handling in its
  history and refusal modules; `runs.py`, `history.py`, `refusals.py`,
  `push.py`).
- Reading failing tasks and tests: `tasks/shared/build_measurement/timeline.py`
  (`tasks_mise_reported_failing`) and `tasks/shared/ci_timing/failures.py`
  and `lanes.py` (`failing_test`), which the CI timing tool already uses
  to attribute a failed job to a task and test.
- `measure:compare-ci` already names a figure under test (`--figure`),
  which may be where the measured lane belongs as well as in the slug. It
  takes run references (`<run-id>` or `<run-id>/<attempt>`), not jobs, so
  naming set-aside jobs to it is new.
- The README rule: `tasks/README.md`, "The ci-experiment namespace",
  **Failed repetitions** and **Exit codes**.

## Drafting Notes

- "Outside the measured lane" is drawn narrowly: only a `failure` in the
  task step that the log attributes wholly to named `mise` tasks, each
  with a readable failing test, none a measured lane. Timeouts, set-up and
  probe failures and unreadable logs stay fatal, as they can be caused by
  the candidate (a slower build) or hide a lane failure. This is stricter
  than the three rule-out cases the decision lists; it reads "fails only
  on a test" literally.
- Requiring a readable failing test follows from the decision's "recorded
  with the failing test": a re-run that could not be recorded that way is
  not allowed.
- The measured lane becomes an explicit property of the slug, since the
  harness today records only the job.
- Excluding the set-aside job's task times, not only its job duration,
  extends the decision's wording; it follows from "the re-run replaces
  it".
- A re-run covers the whole repetition, on every OS the slug runs, so a
  repetition never lands on one OS from the failed attempt and on another
  from the re-run.
- The re-run's mechanism (a new repetition number in the failed arm only)
  keeps the existing rules that a repetition number is never reused and
  that a top-up pushes only what an arm lacks; a fresh pair across both
  arms would add a repetition that did not fail.
- Changing PP-1014's decision rule text is treated as inside the user's
  decision, since "no task fails in any of its runs" would otherwise
  contradict it.
- Parent is PP-1014, which owns the experiment harness and its guardrails
  (as for PP-1062 and PP-1063).
- PP-1082 is named in prose but not linked in the frontmatter: its item
  is on PR #353's branch, not yet on `main`, so a link would dangle.

## References

- Decision: Toby Clemson's option B, 2026-12-27 (stated under Context)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Harness: `tasks/README.md`, "The ci-experiment namespace"
- Codebase research: `meta/research/codebase/2026-12-28-draft-scdk7m-re-run-a-repetition-that-failed-outside-the-measured-lane.md`
- Plan: `meta/plans/2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane.md`
- Related: PP-1014, PP-1022, PP-1043, PP-1062, PP-1063, PP-1080, PP-1082
