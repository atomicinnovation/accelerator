---
type: "codebase-research"
id: "2026-12-28-draft-scdk7m-re-run-a-repetition-that-failed-outside-the-measured-lane"
title: "Re-running once a CI experiment repetition that failed only outside the measured lane"
date: "2026-12-28T00:07:01+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1083"
parent: "work-item:PP-1083"
relates_to: ["codebase-research:2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class", "codebase-research:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"]
topic: "How the ci-experiment harness rules out a slug, where task-level results live, and the smallest safe design for one recorded re-run"
tags: ["research", "codebase", "ci-experiment", "ci-timing", "compare-ci", "experiment-ledger", "flakes"]
revision: "bc01cd84de013f7fd00efce19c97ffdacc5819d5"
repository: "accelerator"
last_updated: "2026-12-28T00:07:01+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Re-running once a CI experiment repetition that failed only outside the measured lane

**Date**: 2026-12-28 00:07 UTC
**Author**: Toby Clemson
**Git Commit**: bc01cd84de013f7fd00efce19c97ffdacc5819d5 (working copy on `main@origin` b1e8bba8 plus the commits that created and reviewed it as draft-scdk7m)
**Branch**: none (jj workspace `harness-rerun`)
**Repository**: accelerator

## Research Question

For `PP-1083`: how does the ci-experiment harness decide a slug is
ruled out today; where are task-level results available (job logs, the
task timing records the measure tools read, failing task and test
attribution); how do retries of cancelled, skipped and missing repetitions
work; what must the ledger and `measure:compare-ci` change; does a record
of task sources exist for the changed-code rule; and what is the smallest
safe design?

## Summary

- **Ruling out is one check in `history.py`.** A repetition is FAILED when
  any of its OS jobs concluded `failure` or `timed_out`
  (`FAILED_CONCLUSIONS`, `tasks/ci_experiment/history.py:29`), even inside
  a run cancelled, rejected or failed to start.
  `require_no_failed_repetition` (`history.py:480-485`) raises
  `FailedRepetitionError` (exit 1) for any failed repetition of either arm,
  from two call sites: `_push_step` (`push.py:367-375`, before any wait or
  dry-run branch) and `_await_and_judge` (`push.py:681`, after a waited-on
  run completes). The harness reads job names and conclusions only; it
  never looks at which task failed.
- **Task-level results already exist, one layer over.** The CI timing
  tool's `record_for` (`tasks/shared/ci_timing/read_path.py:32`) builds a
  `CiRunRecord` from a saved run copy (the logs zip included). Each failed
  job's `JobRecord.failure` is a `FailureAttribution` naming the failing
  API step, the first failing task, that task's first failing test, and a
  matched signature or unmatched cause (`record.py:210-230`); every task
  record carries an `outcome`, `FAILED` for each task mise reported
  failing. The harness already calls `record_for` for completed runs, in
  `speed_records.py:90-111`, so a push can read it at about 4 requests per
  uncached run, against the shared 1,000-an-hour budget.
- **Retries already exist for cancellations, and a re-run can ride on
  them.** Nothing stores "owed" repetitions: each push recomputes the
  shortfall from landed (and, for A/A, pending) repetitions, so a
  repetition that did not land simply reappears as shortfall and is pushed
  under the next, never-reused number (`history.py:548-579`). The cap
  counts landed repetitions only (`speed_class_counts.py:337-351`).
- **`measure:compare-ci` admits failed jobs and reads their figures.**
  `JobRecord.completed` is true for `failure` (`record.py:103-106`), so a
  failed job's job time, task times and crate counts all enter the
  figures (`figure_gathering.py:271-297`). Only candidate-arm task
  failures reject (`failing_tasks`, `comparison.py:438-447`, used at
  `:906`); baseline failures are counted as samples. There is no way to
  leave out one job of a run today. So a set-aside failure stays out of
  compare-ci only if the operator never passes its run, which works for
  macOS (one repetition per run) but not for an ubuntu run holding several
  repetitions.
- **No record of task sources exists.** `mise.toml` declares `sources`
  only on a few build and docs tasks; the three integration lanes declare
  only `depends`. Lane-to-test mapping lives only in the invoke task
  bodies (`tasks/test/integration.py`), and design-automation's failing
  tests are TAP names with no file. Under the work item's fallback, every
  candidate-arm failure therefore stays fatal.
- **Smallest safe design.** Classify each failed repetition from the
  saved run record: eligible when it concluded `failure`, its failing
  step is not the probe or a set-up step, every task with outcome
  `FAILED` is outside the slug's measured lanes, each has a failing test,
  it is in the baseline arm (since no sources record exists, every
  candidate failure stays fatal), and its repetition is not itself a
  re-run. An eligible failure is set aside and owed like a cancelled one;
  the next attempt of that arm carries an optional
  `Experiment-Re-run-Of` trailer naming the failed repetition and run, so
  a failure of that attempt is a second failure. The measured lane is an
  optional `Experiment-Measured-Lane` trailer. All new code stays outside
  the gate closure. `measure:compare-ci` gains a way to set aside named
  jobs, the Iteration template a **Re-runs** field, and the README the
  rule. Because candidate failures stay fatal, PP-1014's decision rule
  ("no task fails in any of its [the candidate's] runs") holds unchanged
  in substance; only a clarifying sentence is needed.

## Detailed Findings

### How a slug is ruled out today

- `RepetitionJobs` (`history.py:209-305`) holds a repetition's expected
  jobs, one per OS, named `<slug> / <arm> / <os> / rep N`
  (`repetition_job.py:5-20`). `failed_job` (`:233-238`) returns the first
  job concluded in `FAILED_CONCLUSIONS`; `outcome()` (`:257-267`) tests
  failed before pending, landed and the unsuccessful outcomes (MISSING,
  CANCELLED, SKIPPED, `:284-296`).
  `outcome_of_an_attempt_not_landed()` (`:269-274`) still reports FAILED
  in a rejected, cancelled or failed-to-start run.
- `_judge_of` (`history.py:418-439`): a run concluded `success` is never
  read (`JobsNotRead.RUN_SUCCEEDED`), so every repetition counts as
  LANDED.
- `RunTracker.run_for` (`runs.py:203-208`) reads the jobs of an in-flight
  run for history, so a fresh push or `ci-experiment:runs` sees a failure
  mid-run; a push already waiting polls `run_status` every 30 s
  (`schedule.py:17, 140-158`) without reading jobs and sees the failure
  only when the run completes.
- `FailedRepetitionError` (`history.py:442-464`) names each failure
  (`_failure_line`, `:467-477`), adds `gh run cancel` advice for a run in
  flight, and ends with `ExperimentSettings.new_slug_command`
  (`design.py:55-81`), substituting `<fixed-base>`/`<candidate-on-fixed-base>`
  when the baseline failed and `<fixed-candidate>` otherwise.
- `ci-experiment:runs` composes its output in `commands.py:447-517`
  (`runs_with`, `_attempt_line`, `_not_landed_detail`, `_run_line`) and
  ends with `PUSH_REFUSES_A_FAILED_SLUG` (`:473-477`) when any attempt
  failed. Push progress for a judged run is `_report_judged`
  (`push.py:727-738`).

### Retries for cancelled, skipped and missing repetitions

- `RepetitionTally(landed, pending)` (`history.py:143-165`) counts only
  LANDED and PENDING; every other standing counts toward nothing.
- A/A experiments top up by `ArmHistory.lacking_toward(target)`
  (`history.py:573-574`, `top_up.py:95-96`). Others top up by speed class
  from LANDED repetitions of completed runs (`push.py:464-510`,
  `speed_class_counts.py:350-351`), with room under a cap of three times
  the target less the landed repetitions (`speed_class_counts.py:23,
  337-342`).
- Numbers only grow: `next_first_repetition` is one more than the
  highest repetition of any attempt (`history.py:548-553`); attempt
  numbers likewise (`:541-546`).
- macOS pushes single-repetition attempts, alternating or paired
  (`schedule.py:64-85`, `push.py:566-592`); repetition numbers are per
  arm and not matched across arms.
- Loop guards: `RunnerShortageError` after 2 waits lost to cancellation
  (`push.py:247-286`); `RepetitionsNotLandingError` after 3 attempts of
  one arm landing nothing (`push.py:289-315`). `_require_landed`
  (`push.py:741-761`) raises `RunCancelledError` for a run cancelled as a
  whole.
- Why failures were made fatal: PP-1062's plan
  (`meta/plans/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md`,
  D4) rejected "top the failed repetition up like a cancelled one" because
  "a failed task is never a timing sample and rules a candidate out;
  topping it up would hide the failure", and PP-1062 put "any way to
  override the failed-repetition refusal" out of scope. The user's option
  B of 2026-12-27 supersedes that for failures outside the measured lane;
  the design answers the original worry by recording every set-aside
  failure rather than hiding it.

### What a slug records, and where a measured lane would live

- History comes from the attempt commits: `vcs.py:201-226, 330-354`.
  `ExperimentRecord.from_description` (`history.py:57-79`) reads the
  `Experiment-Base`, `Experiment-Baseline` and `Experiment-Candidate`
  trailers and returns `None` unless all are present, which makes an
  attempt unreadable (`vcs.py:337-338`). Job, OSes, timeout and cache
  policy come from the pushed workflow (`run_plan.py:46-69`,
  `generator.py:369-376`).
- `_settings` (`push.py:773-811`) compares given against kept values and
  raises `ConflictingSettingError` (`push.py:138-152`); `_first_settings`
  (`push.py:814-829`) requires the first-push values.
- A new trailer must be optional (old attempts lack it), so
  `from_description` must treat it apart from the required three.

### The gate closure

- `gate_closure` (`harness.py:13-33`) is pinned by
  `tests/unit/tasks/ci_experiment/test_gate_closure.py:22-39`:
  `actions_state, annotations, branches, budget, cache_actions, gate,
  gate_job, gate_reasons, gh, guard, job_token, publishing, refusals,
  run_plan, wall_clock, workflow`. Editing any of them makes every slug on
  an older base refuse with `HarnessDiffersError`
  (`admission.py:55-63, 130-137`). `history.py`, `push.py`, `commands.py`,
  `design.py`, `vcs.py`, `speed_records.py` and `speed_class_counts.py`
  are outside it and may import `tasks.shared`.
- New refusals therefore belong in `history.py` or a new module, not in
  `refusals.py`.
- `_require_the_gate_untouched` (`admission.py:140-145`) refuses an
  attempt tree whose `tasks/ci_experiment/` differs from its base's, so
  the change must merge to `main` before any slug uses it.

### Task-level results

- `read_run`/`job_record` (`tasks/shared/ci_timing/reading.py:160-245`)
  split each job log by step and run three readers; failure attribution
  is stored only for jobs concluded `failure` (`reading.py:218-220`).
- Failing tasks: `tasks_mise_reported_failing`
  (`tasks/shared/build_measurement/timeline.py:295`) reads mise's
  coloured `[task]` prefix lines ending `exited with status N` or
  `ERROR task failed`, in first-seen order. `attribute_failure`
  (`failures.py:197-225`) keeps only the **first** as
  `FailureAttribution.task: str | None`; `None` is not marked as
  not-reported. Every task's `TaskRecord.outcome` is `FAILED` when mise
  reported it failing (`task_records.py:44-57`), so all failing tasks are
  available from `job.tasks`.
- Failing test: `failing_test(task, prefixed)` (`lanes.py:227`) reads one
  task's runner output by `LANE_RUNNERS` format (`lanes.py:45-75`):
  pytest node IDs with the file (`tests/integration/entrypoint/test_….py::…`),
  nextest names, libtest paths, TAP point names for design-automation
  (no file), Playwright and Vitest with the file. It returns
  `Reported(name)`, `NotReported(NO_FAILING_TEST_NAMED)`, or `None` for a
  single-check lane or a task that is not a lane. Only the first failing
  task's test is recorded.
- Failing step: the first API step concluded `failure`
  (`failures.py:187-194`), by its API step name; a probe
  (`mise run host:runner-speed`, `ci_log_contract.py:23`), cache or set-up
  step is named as such, but nothing marks "the task step". The probe
  task is dropped from task records (`task_records.py:48`) but not from
  failing-task attribution.
- Logs: one archive per attempt (`run_copy.py:102-106`), saved under
  `.accelerator-measure/ci/<run>/attempt-<n>/`; an expired log fails the
  fetch unless a saved copy holds it (`gh_api.py:64-70`). `record_for`
  refuses a run not yet completed (`run_copy.py:414-435`).
- `failure_signatures.toml` matches by step, task list and a regex over
  the failing step's lines; it has no signatures for the daemon flake or
  the cache-lock race and is not needed by this design.

### `measure:compare-ci`

- Entry `compare_ci` (`tasks/measure.py:4168`) builds records with
  `record_for` from `<run-id>[/<attempt>]` references
  (`run_reference.py:13-29`) and calls `compare_arms`
  (`comparison.py:815`) or `compare_arms_pooled`
  (`comparison_pooled.py:52`).
- Admission is `Gathering._admitted` (`figure_gathering.py:230-242`):
  experiment gate jobs dropped by name, jobs off the stratum's OS skipped,
  `DID_NOT_COMPLETE` for anything but `success`/`failure`, CPU-count
  checks, then `LEFT_OUT_FOR_SPEED` per class. A failed job is admitted.
- Each repetition job adds one value to `JobFigure("<slug> / <os>")` and
  its task figures (`figure_gathering.py:341-348`), so an ubuntu run of N
  repetitions gives N samples.
- `failing_tasks` (`comparison.py:438-447`) runs over every non-gate job
  of the **candidate** records, admitted or not, and makes the verdict
  REJECTED (`comparison.py:791-803`; pooled `comparison_pooled.py:43,
  84-88`). Baseline failures never reject
  (`test_a_failed_task_in_the_baseline_does_not_reject`).
- Natural slot for a set-aside: `Gathering._admitted` with a new
  `LeftOutReason`, plus `failing_tasks` and the four raw readers that
  bypass admission: `figures_under_test_present` (`comparison.py:305-310`),
  `FiguresSeen.across` lane jobs (`figure_gathering.py:142-145`),
  `lane_count` (`:307-315`) and `jobs_on_the_path` (`:101-108`).
  `Gathering` is a frozen dataclass built as `Gathering(stratum, [])` in
  both comparisons and `set_figures` (`comparison.py:464-485`).
  `JobRecord.job_id` (`record.py:268`) is unique across runs, so a
  job-ID form is unambiguous; `<run-id>/<job-id>` would collide with the
  existing `<run-id>/<attempt>` shape.
- PP-1020's plan already expected this: D84 ("rerun it, or drop it from
  the arm") and D57 ("the operator can rerun"),
  `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`.

### Task sources

- No task-to-paths record exists. `tasks/shared/sources.py` holds
  `SURVIVING_SHELL_SOURCES` and file walking; `LANE_RUNNERS` maps lanes to
  output formats; the baseline inventory
  (`meta/measurements/PP-1014-baseline-inventory/tests/*.json`) maps lanes
  to test names, not paths; `main.yml` has no path filters.
- Test homes: `tests/integration/entrypoint/` (3 files),
  `tests/integration/release_guard/test_release_guard.py`, and
  `skills/design/inventory-design/scripts/playwright/` (`test-run.js`,
  `daemon-runtime.test.js` and the code they exercise), all hard-coded in
  `tasks/test/integration.py:122-150, 306-320, 407`.

### Ledger

- The Iteration template (`meta/measurements/PP-1014-experiment-ledger.md:27-53`)
  has no field for failed repetitions; past entries mark them in **Run IDs
  per arm** (`… (rep 11) failed`, a `not landed:` sub-bullet) and explain
  rule-outs in **Decision** and **Status** (`e1-release-guard-macos-3` to
  `-6`, lines 556-780).
- `tests/unit/tasks/test_experiment_ledger.py` pins each template's field
  list (`FIELDS_BY_KIND`, `:18`; `:130-132`) and checks that records
  follow their templates (`:135`). Adding **Re-runs** to the Iteration
  template means updating `FIELDS_BY_KIND` and adding `- **Re-runs**:
  none` to every existing Iteration entry, unless the test lets the field
  be absent in older entries.

## Code References

- `tasks/ci_experiment/history.py:29` — `FAILED_CONCLUSIONS`
- `tasks/ci_experiment/history.py:57-79` — trailers, all required today
- `tasks/ci_experiment/history.py:209-305` — `RepetitionJobs` outcomes
- `tasks/ci_experiment/history.py:442-485` — `FailedRepetitionError`, `require_no_failed_repetition`
- `tasks/ci_experiment/history.py:548-579` — repetition numbering
- `tasks/ci_experiment/push.py:367-375, 673-700` — the two refusal call sites
- `tasks/ci_experiment/push.py:464-510` — landed repetitions for speed-class top-up
- `tasks/ci_experiment/push.py:773-829` — first-push settings and conflicts
- `tasks/ci_experiment/speed_records.py:90-111` — `record_for` per completed run
- `tasks/ci_experiment/speed_class_counts.py:23, 266-281, 337-351` — placement and cap
- `tasks/ci_experiment/commands.py:447-517` — `ci-experiment:runs` output
- `tests/unit/tasks/ci_experiment/test_gate_closure.py:22-39` — gate closure pin
- `tasks/shared/ci_timing/record.py:103-106, 210-230, 267-282` — completed, attribution, job record
- `tasks/shared/ci_timing/failures.py:187-225` — failing step, task, test, cause
- `tasks/shared/ci_timing/lanes.py:45-75, 227-251` — lane runners, `failing_test`
- `tasks/shared/build_measurement/timeline.py:295` — `tasks_mise_reported_failing`
- `tasks/shared/ci_timing/figure_gathering.py:216-348` — admission and figures
- `tasks/shared/ci_timing/comparison.py:438-447, 791-803, 906` — failing candidate tasks
- `tasks/measure.py:4168-4248` — `compare_ci`
- `tests/unit/tasks/test_experiment_ledger.py:18, 125-135` — template pins

## Architecture Insights

- The harness judges repetitions from job conclusions; the CI timing tool
  judges runs from logs. The re-run rule needs the second's attribution
  inside the first's judgement, which the harness already does for speed
  classes through `speed_records.py`, outside the gate closure.
- History is reconstructed from attempt commits on every push, so any
  durable fact (the measured lane, which attempt is a re-run) must be
  written into the attempt commit, as a trailer, or derived the same way
  each time.
- "Owed" is not a stored state but a recomputed shortfall. Setting a
  failure aside and letting the top-up owe it again reuses the retry path
  for cancellations unchanged.

## Smallest safe design

1. **Measured lane.** `--measured-lane <task>` (repeatable) on the first
   push, recorded as an optional `Experiment-Measured-Lane` trailer on
   every attempt and checked by `_settings` like the job; absent on old
   slugs, which keep today's rule.
2. **Classify a failed repetition** in a new module outside the gate
   closure, from the completed run's record (`record_for`, already used by
   push): eligible when the job concluded `failure`; the failing step is
   not the probe or a set-up step (the failing step is the one whose lines
   hold the failing tasks); every task with outcome `FAILED` is outside
   the measured lanes; each such task has a `Reported` failing test; the
   arm is the baseline (candidate failures stay fatal while no task-sources
   record exists); and the attempt is not a re-run. Anything else, or a
   record that cannot be read, stays a `FailedRepetitionError`. A failure
   in a run still in flight is pending until the run completes.
3. **Re-run.** An eligible failure is set aside and counted like a
   cancelled repetition, so the existing top-up owes it again; the next
   attempt of that arm carries an optional `Experiment-Re-run-Of: <rep>
   <run-id>` trailer. A failure of an attempt carrying it is fatal; a
   cancellation of it leaves the re-run owed again, still marked.
4. **Report.** Push and `ci-experiment:runs` print each set-aside failure
   with arm, repetition, run, job, failing tasks and tests, and its
   re-run; `ci-experiment:runs` lists the run IDs that count and the
   set-aside job IDs.
5. **compare-ci.** `--set-aside <job-id>` (repeatable), applied in
   `Gathering._admitted`, `failing_tasks` and the four raw readers, with a
   new `LeftOutReason`. For macOS alone, omitting the failed run is enough,
   so this step can follow as its own item if the first slice serves
   single-repetition (macOS) attempts only.
6. **Ledger and docs.** A **Re-runs** field in the Iteration template
   (with `test_experiment_ledger.py` and existing entries updated), the
   README's **Failed repetitions** and **Exit codes**, and a sentence in
   PP-1014's decision rule that a set-aside baseline repetition is not one
   of the arm's runs.

## Historical Context

- `meta/work/PP-1062-count-a-repetition-as-landed-only-when-its-job-ran.md`
  and `meta/plans/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md`
  (D2, D4, D11, D12, D16) — the failed-repetition rule and its rationale;
  cancellations owed again.
- `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
  — speed classes on top of PP-1062's outcomes; compare-ci rejects on any
  failed candidate task.
- `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md` (D57, D84)
  — the comparison expects an operator to rerun or drop a flaky run.
- `meta/work/PP-1024-fix-recurring-flakes-and-schedule-time-driven-checks.md`
  — the flake attribution procedure, deferred and unwritten.
- `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md` and
  the ledger's `e1-release-guard-macos-3` to `-6` — the rule-outs that
  motivate the change; `-6` gave a verdict from repetitions landed before
  the failure.

## Related Research

- `meta/research/codebase/2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class.md`
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`

## Open Questions

- The work item's assumption that a re-run "takes room under the arm's
  cap" does not match the harness: the cap counts landed repetitions
  only, so a re-run takes room only once it lands. The plan should follow
  the harness.
- All failing tasks are in the record, but a failing test only for the
  first. Either `FailureAttribution` gains a failing test per failing
  task, or the classifier calls `failing_test` per task on the saved copy.
- Telling the task step from set-up steps: by the failing step's API name
  against the job's `main.yml` steps, or by "the failing step is the one
  holding the failing tasks and is not the probe". The plan should pick
  one and pin it.
- Whether to ship compare-ci's `--set-aside` in the same change or as a
  follow-up, with the first slice covering single-repetition (macOS)
  attempts only.
- Whether an eligible failure whose arm already met its target needs a
  re-run at all, or is recorded as set aside with none.
