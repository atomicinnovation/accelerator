---
type: "codebase-research"
id: "2026-12-28-PP-1085-leaving-set-aside-jobs-out-of-measure-compare-ci"
title: "How measure:compare-ci judges each job, and where set-aside jobs can be left out"
date: "2026-12-28T17:38:34+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1085"
parent: "work-item:PP-1085"
topic: "How measure:compare-ci judges each job, and where set-aside jobs can be left out"
tags: ["research", "codebase", "measure", "compare-ci", "ci-timing", "ci-experiment", "set-aside"]
revision: "c499fb17e0063bcb2adb6402a3e77b5041040f46"
repository: "accelerator"
last_updated: "2026-12-28T17:38:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How measure:compare-ci judges each job, and where set-aside jobs can be left out

**Date**: 2026-12-28T17:38:34+00:00
**Author**: Toby Clemson
**Git Commit**: c499fb17e0063bcb2adb6402a3e77b5041040f46
**Branch**: workspace `compare-ci-set-aside`, on `main@origin` (c68d717d)
**Repository**: accelerator

## Research Question

For PP-1085: how does `measure:compare-ci` build records and judge each job,
where can jobs named by a new `--set-aside <job-id>` be left out of every
figure, speed class, the test-count guard, critical paths and the
failing-task check while being listed once as left out, and which
`ci-experiment:runs`, README and ledger texts (and the tests pinning them)
must change?

## Summary

- `compare_ci` (`tasks/measure.py:4133-4248`) builds one `CiRunRecord` per
  run reference through `record_for`, then calls `compare_arms`
  (`tasks/shared/ci_timing/comparison.py:815-937`) or `compare_arms_pooled`
  (`tasks/shared/ci_timing/comparison_pooled.py:52-110`). Refusals are
  `CiTimingRefusedError` subclasses turned into exit 1 by `counted_refusals`
  (`measure.py:4006-4015`).
- Every `JobRecord` carries its GitHub `job_id: int` (`record.py:292`), but
  nothing downstream keys on it: speed placements, `FiguresSeen.lane_jobs`,
  critical paths (`CriticalPath.jobs` is a tuple of **names**),
  `LeftOut.job` and `FailingTask.job` all use the job name.
- A job is admitted or left out in one place, `Gathering._admitted`
  (`figure_gathering.py:230-242`): a job of another OS is skipped silently;
  a job of the stratum's OS gets the first stratum reason (did not complete,
  then CPU count). Everything downstream — figures, `FiguresSeen`, speed
  placement and therefore the too-few-runs counts, per-repetition lane
  samples, `lanes_ran` — reads only admitted jobs.
- Four places read raw record jobs instead and would still see a set-aside
  job if it were only dropped at admission: `lane_count`'s stratum veto
  (`figure_gathering.py:307-315`), `admitted_critical_path`
  (`figure_gathering.py:244-265`, which skips other-OS path jobs and has no
  job-ID check), `failing_tasks` (`comparison.py:438-447`, all OSes,
  qualifying or not), and `figures_under_test_present`
  (`comparison.py:295-313`). `refuse_misplaced_repetitions`
  (`comparison.py:282-292`) also reads raw jobs, rightly: a run given as the
  wrong arm is refused whatever is set aside.
- Pre-filtering records (dropping the job from `record.jobs`) handles most
  of this but silently admits a critical path through the dropped job
  (`jobs_on_the_path` skips missing names, `figure_gathering.py:101-108`;
  the path's `execution_seconds` is stored in the record and still includes
  the job), produces no left-out entry, and cannot reach a job inside a run
  `--qualifying-only` leaves out whole.
- `LeftOut` (`comparison.py:116-133`) has no job-ID field, and
  `comparison_text` is `model_dump_json(indent=2)`, which prints every key,
  nulls included. A new always-present key would change every `.json`
  golden and `fixtures/ci-timing/comparison-example.json` (pinned for key
  order by `test_measure.py:5044-5053`). pydantic is 2.14.2, which supports
  `Field(exclude_if=...)`, so a `job_id` key printed only when set keeps
  every existing document byte for byte.
- `ci-experiment:runs` builds its label in `ArmRuns.described`
  (`tasks/ci_experiment/failed_repetitions.py:628-646`); two
  `test_commands.py` tests pin its text. The ledger template's set-aside
  clause is pinned by `test_experiment_ledger.py:312-316`. No README test
  pins any sentence that has to change.

## Detailed Findings

### The task (`tasks/measure.py`)

- Declared `@task(name="compare-ci", iterable=["baseline", "candidate"],
  help={...})` (`measure.py:4133-4182`). A repeatable `--set-aside` joins
  `iterable=` and the `help` dict, keyed by `set_aside`.
- Body (`:4195-4248`): `Stratum.parse`, `FigureUnderTest.parse`,
  `records(...)` closure over `record_for(repository,
  RunReference.parse(reference), transport, source, offline=...,
  signatures=...)`, then the pooled or per-class call and
  `comparison_text`/`arm_comparison_report`.
- `test_each_argument_has_help` (`test_measure.py:5181-5195`) asserts the
  exact `help` key set, and `test_repeated_flags_reach_the_task`
  (`:5229-5259`) parses argv through invoke's parser; both name the
  repeatable flags and change with a new one.
- Invoke passes a repeatable flag's values as `list[str]`; a job ID must be
  parsed to `int` (GitHub job IDs are positive integers).

### Records (`tasks/shared/ci_timing/record.py`)

- `CiRunRecord` (`:372-392`) and `JobRecord` (`:291-318`) are frozen,
  strict pydantic models (`RecordModel`,
  `tasks/shared/build_measurement/record_model.py:7-8`); copies use
  `model_copy(update=...)`.
- `JobRecord`: `job_id`, `name`, `os`, `cpu_count`, `runner_speed`,
  `execution_seconds`, `conclusion`, `tasks`, `lanes`, `failure`; `ran`,
  `completed`, `green`.
- `critical_path` and `qualification` are computed once at read time
  (`reading.py:276-279`) from every job of the run. Removing a job later
  recomputes neither — which matches PP-1085 requirement 4 (`--set-aside`
  does not change whether a run qualifies).

### Admission and left-out entries

- `Gathering` (`figure_gathering.py:175-335`) is a frozen dataclass holding
  the stratum and a mutable `left_out: list[SetLeftOut]`; it is also built
  by `set_figures` (`comparison.py:464-485`, used by the baseline
  inventory), so any new field needs a default.
- `compared_runs` (`:216-228`): under `qualifying_only` a non-qualifying run
  is left out whole with `RUN_DOES_NOT_QUALIFY` (figure and job `None`) and
  never reaches `_admitted`.
- `_admitted` (`:230-242`): `stratum.holds(job)` (OS only, `stratum.py:72-73`)
  else skip silently; then `stratum.reason_to_leave_out(job)`
  (`stratum.py:67-70`: `DID_NOT_COMPLETE`, then `OFF_THE_STRATUMS_CPU_COUNT`
  / `CPU_COUNT_NOT_REPORTED`) gives one entry with
  `figure=JobFigure(figure_job(job))`, `job=job.name`.
- Reasons: `LeftOutReason` (`left_out.py:4-26`), a `@unique StrEnum`
  whose value is the report text. No set-aside member exists.
- `SetLeftOut` (`figure_gathering.py:35-41`) → `LeftOut` via
  `attached_to_arms` (`comparison.py:488-506`). Order in `compare_arms`
  (`:920-928`): admission entries (`gathering.left_out[:admission]`,
  snapshot at `:839`), then speed entries, then the rest. Nothing
  deduplicates: a job that did not complete is listed once as `job:` and
  again as `lane:<leaf>` from `lane_count`.

### Figures and the test-count guard

- `add_job_figures` (`figure_gathering.py:271-297`) gives one value per
  admitted job; `figure_job` folds repetition names into
  `<slug> / <os>` (`:70-71`).
- Task figure names gain `#<step>` only when `FiguresSeen.task_steps` saw
  several steps across admitted jobs (`:155-162`), so leaving a job out
  can rename a task figure — harmless, but a reason goldens must be
  regenerated from the flag's own fixture rather than reasoned about.
- `_lane_samples` (`:87-98`): one summed sample over admitted
  non-repetition jobs, and one sample per admitted repetition job
  (`LaneFigure(leaf, "<slug> / <os>")`).
- `lane_count` (`:299-335`), for the summed sample only, loops over raw
  `run.record.jobs`: a job whose name is in `seen.lane_jobs[leaf]`, held by
  the stratum, with a stratum reason, vetoes the run's count and adds a
  left-out entry. A set-aside job that also did not complete would still
  veto there. A job cut short by a failing task gives `VALUE_NOT_REPORTED`
  with `LANE_DID_NOT_FINISH` (`:326-328`, and `lanes.py:102-121`).
- For a repetition job, the cut-short entry carries
  `figure=LaneFigure(leaf, repetitions_of)` (`:306`); a repetition job not
  admitted gives no sample and no lane entry.
- Consequence of the requirement that the run still gives a summed count:
  the count leaves out the set-aside job's tests, so if that job ran the
  lane, the candidate's lowest count can fall below the baseline's and
  register `LOWEST_COUNT_FELL` (`comparison.py:755-788`).

### Speed classes and the too-few-runs counts

- `_SpeedPlacement.classed` (`comparison.py:558-571`) places every admitted
  job, keyed by name; `LeftOutForSpeed` gives a `LEFT_OUT_FOR_SPEED` entry
  with `speed` set (`:573-590`).
- The too-few-runs counts are computed in the report
  (`comparison_report.py:241-272`, `_jobs_left_out_for_speed` /
  `_no_class_judged`) from entries with `speed` set and figure not
  `critical path`. A job never admitted never reaches them.

### Critical paths

- `CriticalPath.jobs` holds names (`record.py:321-325`, built at
  `job_graph.py:207`); `jobs_on_the_path` resolves them over `record.jobs`
  and skips missing names and jobs that did not run.
- `admitted_critical_path` (`figure_gathering.py:244-265`) is shared by
  both comparisons (pooled via `gather_critical_path`, `:369-376`; per
  class via `_SpeedPlacement.path_class`, `comparison.py:606-656`, which
  calls it first). It gives `PATH_NOT_REPORTED`, or a CPU reason for a path
  job of the stratum, and `continue`s past jobs of another OS (`:255-256`).
  A set-aside check over every path job, whatever its OS, placed here takes
  precedence over the per-class speed, no-stratum and span reasons.
- In `path_class`, a stratum job that was not admitted gets no placement
  and is skipped (`:624-625`), so admission alone would not leave the path
  out.

### Failing candidate tasks

- `failing_tasks(candidate)` (`comparison.py:438-447`) reads raw candidate
  records: every OS, admitted or not, runs `--qualifying-only` left out
  included. Called at `comparison.py:906` and `comparison_pooled.py:84`.
  Any entry rejects (`overall_verdict` `:791-808`; pooled `_verdict`
  `comparison_pooled.py:43`). It needs the set-aside job IDs to skip them.

### Report and JSON

- `_left_out` (`comparison_report.py:151-163`): `"  {arm} {run}[
  {figure}]: {reason}[, as {not_reported}][ ({job})]"`, the job suffix
  omitted when `figure == f"job:{job}"`. No job ID is shown anywhere today.
- `COMPARISON_DOCUMENT_VERSION = 2` (`comparison.py:67`), pinned by
  `test_comparison.py:1753-1755`.
- JSON prints all seven `LeftOut` keys, nulls included
  (`records-ubuntu.json:188-224`).

### Goldens and test builders

- `test_compare_ci_golden.py`: record-level goldens (`RECORD_GOLDENS`,
  `:256-260`; `golden_records()` `:221-230` from `_golden_run` `:92-194`),
  pooled record-level, task-level from saved copies, and
  `TestPostMergeTaskLevelGolden` (`:433-472`), which stubs
  `measure_module.record_for` with synthetic records and runs
  `compare_ci_task` — the template for a task-level `--set-aside` golden.
  Goldens are hand-committed; no regeneration helper exists.
- `_golden_run` gives one ubuntu repetition per run and every job
  `job_id=1` (`doubles.py:529` default), so it cannot express a
  multi-repetition run with one set-aside job.
- `_experiment_run` (`test_comparison.py:1863-1891`) builds a gate plus one
  repetition per `seconds` entry; `**job_fields` go to every repetition,
  so distinct IDs need `model_copy(update={"jobs": ...})` as at
  `:2211-2213`.
- `compare` fixture (`test_comparison.py:240-251`) runs every test both per
  class and pooled; left-out assertions compare whole `LeftOut` tuples.
- Task tests: `TestCompareCiTask` (`test_measure.py:4928-5259+`), with a
  `records` fixture stubbing `record_for`; refusals asserted with
  `pytest.raises(Exit, match=...)`, `code == 1`, and `API requests:` on
  stderr.
- Shared builders: `tests/unit/tasks/shared/ci_timing/doubles.py`
  (`job_record` `:520-576`, `run_record` `:618-656`, `lane_record`,
  `task_record`, `main_path`, `pull_request_path`).

### `ci-experiment:runs`

- `ArmRuns` (`tasks/ci_experiment/failed_repetitions.py:585-646`):
  `counting`, `holding_a_set_aside: Mapping[int, tuple[int, ...]]`,
  `set_aside_job_ids`; `described` emits `<arm> runs that count: …`, then
  (only when non-empty) `<arm> runs holding a set-aside job (not given to
  measure:compare-ci; see Failed repetitions): <run> (jobs <ids>)…`, then
  `<arm> set-aside jobs: …`. One caller:
  `SetAsideOutsideMeasuredLanes.reported`
  (`tasks/ci_experiment/failure_policy.py:99-115`).
- Pinned by `test_commands.py:1269-1284` and `:1423-1435` (the latter
  matches lines by the prefix `baseline runs holding a set-aside job`).
  `test_failed_repetitions.py:1174-1244` checks fields only.

### README (`tasks/README.md`)

- Comparing-runs synopsis `:1242-1248`; left-out prose `:1250-1268`.
- Test-count guard "A run gives no count when …" `:1370-1372`.
- "And any task that failed in a candidate run, even one
  `--qualifying-only` left out, rejects." `:1373-1374`.
- `ci-experiment:runs` description "the runs to give
  `measure:compare-ci`" `:2276-2282`.
- **Failed repetitions** "reads every job … not given to it, and not
  recorded under **Run IDs per arm** … until PP-1085 …; its landed
  repetitions are left out of the comparison" `:2544-2553` (the only
  occurrence of "reads every job").
- `test_comparing_ci_runs_is_documented` (`test_measure.py:1611-1644+`)
  pins substrings of the section; none of the sentences above. Adding
  `[--set-aside <job-id> ...]` to the synopsis keeps every pinned
  substring.

### PP-1014 experiment ledger (`meta/measurements/PP-1014-experiment-ledger.md`)

- Introduction `:13-23`; Iteration template **Run IDs per arm** `:49-53`
  ("a run holding a set-aside job going under Re-runs only") and
  **Re-runs** `:54-57` ("and any landed repetitions of that run left out of
  the comparison").
- `tests/unit/tasks/test_experiment_ledger.py:312-316`
  (`test_run_ids_per_arm_are_the_runs_that_count`) pins "a run holding a
  set-aside job going under Re-runs only" and must change with the
  template; `:299-309` pins the Re-runs field's other phrases (not "left
  out of the comparison"); `:331-343` pins the opening's "used in no figure
  the harness or `measure:compare-ci` reports" and "**Failed
  repetitions**".

## Code References

- `tasks/measure.py:4133-4248` — `compare_ci` task
- `tasks/measure.py:4006-4015` — `counted_refusals` (refusal → exit 1)
- `tasks/shared/ci_timing/errors.py:1-152` — refusal classes
  (`RepeatedRunError` `:75`)
- `tasks/shared/ci_timing/comparison.py:116-133` — `LeftOut`
- `tasks/shared/ci_timing/comparison.py:271-292` — run and repetition refusals
- `tasks/shared/ci_timing/comparison.py:438-447` — `failing_tasks`
- `tasks/shared/ci_timing/comparison.py:815-937` — `compare_arms`
- `tasks/shared/ci_timing/comparison_pooled.py:52-110` — `compare_arms_pooled`
- `tasks/shared/ci_timing/figure_gathering.py:35-41` — `SetLeftOut`
- `tasks/shared/ci_timing/figure_gathering.py:175-335` — `Gathering`
  (`_admitted` `:230-242`, `admitted_critical_path` `:244-265`,
  `lane_count` `:299-335`)
- `tasks/shared/ci_timing/left_out.py:4-26` — `LeftOutReason`
- `tasks/shared/ci_timing/comparison_report.py:151-163` — left-out line
- `tasks/shared/ci_timing/record.py:291-318` — `JobRecord`
- `tasks/ci_experiment/failed_repetitions.py:585-646` — `ArmRuns`
- `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py:433-472` —
  task-level golden from synthetic records
- `tests/unit/tasks/shared/ci_timing/test_comparison.py:1863-1891` —
  `_experiment_run`
- `tests/unit/tasks/test_measure.py:4928-5259` — `TestCompareCiTask`
- `tests/unit/tasks/ci_experiment/test_commands.py:1269-1284`, `:1423-1435`
- `tests/unit/tasks/test_experiment_ledger.py:312-316`

## Architecture Insights

- The comparison has one admission seam (`_admitted`) and a small number
  of deliberate raw-record readers. A set-aside check belongs at the
  admission seam (so it precedes every stratum reason and keeps other-OS
  jobs unlisted) plus each raw reader that must not see the job: the
  summed-lane veto, the critical-path admission and the failing-task
  check. `figures_under_test_present` only decides whether the figure
  exists at all; leaving it reading raw jobs keeps a figure "present"
  when its only jobs are set aside, which then surfaces as no run in any
  class rather than an unknown figure.
- Identity in the comparison is by job name; the GitHub job ID enters only
  through the new flag. Matching set-aside IDs against
  `JobRecord.job_id`, then carrying the name onward, keeps that
  convention.
- `--qualifying-only` leaves a run out whole before admission. A set-aside
  job inside such a run reaches no admission entry, so listing it (as the
  item's "each set-aside job of the stratum's OS is listed") needs a
  separate pass over the left-out runs, or an explicit decision that the
  run-level entry covers it.

## Historical Context

- `meta/plans/2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane.md`
  — D4 (`--set-aside` is a follow-up item) and D19 (a run holding a
  set-aside job is not compared until PP-1085), enforced at
  `failed_repetitions.py` and pinned by the two `test_commands.py` tests
  above.
- `meta/work/PP-1083-re-run-once-a-repetition-that-failed-only-outside-the.md`
  — requirement 6: set-aside job IDs are bare GitHub job IDs, every OS job
  of the repetition.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

- Where the job ID goes in a set-aside entry: a `job_id` key on `LeftOut`
  printed only when set (`Field(exclude_if=...)`) keeps existing documents
  byte for byte and stays within `schema_version` 2; the report line would
  add it (e.g. `job <id>`) only for set-aside entries.
- Whether a set-aside job inside a run `--qualifying-only` leaves out is
  listed with the set-aside reason beside the run's `the run does not
  qualify` entry, or covered by it.
