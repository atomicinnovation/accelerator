---
type: "plan"
id: "2026-12-28-PP-1085-leave-set-aside-jobs-out-of-measure-compare-ci"
title: "Leave Set-Aside Repetition Jobs Out of measure:compare-ci Implementation Plan"
date: "2026-12-28T17:41:29+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1085"
parent: "work-item:PP-1085"
derived_from: ["codebase-research:2026-12-28-PP-1085-leaving-set-aside-jobs-out-of-measure-compare-ci"]
relates_to: ["plan:2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane"]
tags: ["build-system", "ci", "measurement", "experiments", "compare-ci"]
revision: "63ebdd208d3d365fa67b30f6a6235835e01cb455"
repository: "accelerator"
last_updated: "2026-12-28T17:41:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Leave Set-Aside Repetition Jobs Out of measure:compare-ci Implementation Plan

## Overview

`ci-experiment:push` sets aside, and re-runs once, a baseline repetition
that failed only outside the slug's measured lanes, under the rule that a
set-aside job's figures are used in nothing. `measure:compare-ci` reads
every job of each run it is given, so today a run holding a set-aside job
beside landed repetitions (only on an ubuntu-only slug) is not given to it
at all, and its landed repetitions are lost to the comparison.

This plan gives `measure:compare-ci` a repeatable `--set-aside <job-id>`.
A named job is left out of every figure, speed class, the test-count
guard, every critical path through it and the failing-task check, and is
listed once as left out with its run, job name, job ID and the reason
`set aside by ci-experiment:push for a re-run`. Then `ci-experiment:runs`,
the README and the PP-1014 ledger template stop telling an agent to leave
such a run out, and tell it to give the run with its set-aside jobs.

Without the flag every report and JSON document is byte for byte as
today.

## Current State Analysis

From the codebase research
(`meta/research/codebase/2026-12-28-PP-1085-leaving-set-aside-jobs-out-of-measure-compare-ci.md`):

- **One admission seam.** `Gathering._admitted`
  (`tasks/shared/ci_timing/figure_gathering.py:230-242`) skips a job of
  another OS silently and leaves out a job of the stratum's OS with the
  first stratum reason (`stratum.py:67-70`). Figures, `FiguresSeen`, speed
  placement (and so the too-few-runs counts, computed in
  `comparison_report.py:241-272`), per-repetition lane samples and
  `lanes_ran` read only admitted jobs.
- **Raw-record readers.** Four places read every job of a record:
  the summed-lane veto in `Gathering.lane_count`
  (`figure_gathering.py:307-315`), `Gathering.admitted_critical_path`
  (`:244-265`, which skips path jobs of another OS), `failing_tasks`
  (`comparison.py:438-447`: every OS, runs `--qualifying-only` left out
  included) and `figures_under_test_present` (`comparison.py:295-313`).
  `refuse_misplaced_repetitions` (`comparison.py:282-292`) reads raw jobs
  too.
- **Identity by name.** `JobRecord.job_id` (`record.py:292`) is the GitHub
  job ID, but critical paths (`CriticalPath.jobs`), speed placements,
  `LeftOut.job` and `FailingTask.job` key on the job name.
- **Records are computed once.** `qualification` and `critical_path` are
  worked out from every job when a record is read (`reading.py:276-279`).
- **`--qualifying-only`** leaves a non-qualifying run out whole in
  `Gathering.compared_runs` (`figure_gathering.py:216-228`), before any of
  its jobs reaches admission.
- **Left-out entries.** `SetLeftOut` (`figure_gathering.py:35-41`) becomes
  `LeftOut` (`comparison.py:116-133`) in `attached_to_arms`
  (`comparison.py:488-506`). Neither carries a job ID. `comparison_text`
  dumps every key, nulls included; comparison document version 2 is
  `COMPARISON_DOCUMENT_VERSION` (`comparison.py:67`). The report line is
  `_left_out` (`comparison_report.py:151-163`).
- **Reasons** are `LeftOutReason` (`left_out.py:4-26`), a `@unique
  StrEnum` whose value is the report text.
- **The task** `compare_ci` (`tasks/measure.py:4133-4248`) declares
  repeatable flags through `iterable=` and help text through `help=`;
  refusals are `CiTimingRefusedError` subclasses
  (`tasks/shared/ci_timing/errors.py`) turned into exit 1 by
  `counted_refusals` (`measure.py:4006-4015`).
- **`ci-experiment:runs`** builds its per-arm lines in `ArmRuns.described`
  (`tasks/ci_experiment/failed_repetitions.py:628-646`), labelling a run
  holding a set-aside job `(not given to measure:compare-ci; see Failed
  repetitions)`.
- **Texts that say such a run is not compared:** README **Failed
  repetitions** (`tasks/README.md:2544-2553`), the `ci-experiment:runs`
  description (`:2276-2282`), and the ledger Iteration template's **Run IDs
  per arm** and **Re-runs** placeholders
  (`meta/measurements/PP-1014-experiment-ledger.md:49-57`).

## Desired End State

- `mise run measure:compare-ci -- … --set-aside <job-id> [--set-aside
  <job-id> …]` leaves each named job out of everything the comparison
  judges, per speed class and under `--pooled-stratum`, and lists each
  named job of the stratum's OS once with the set-aside reason and its job
  ID, in the report and the JSON (still `schema_version` 2).
- A set-aside job ID that is no job of a given run, or one given twice,
  refuses with exit 1.
- Every existing compare-ci golden passes unchanged; a new task-level
  golden pins an ubuntu comparison with one set-aside baseline repetition
  of a multi-repetition run.
- `ci-experiment:runs` tells an agent to give a run holding a set-aside
  job to `measure:compare-ci` with `--set-aside` for each of its jobs; the
  README and the ledger template say the same.

Verify with `mise run test:unit:tasks`, `mise run check` and, at the end,
the bare `mise run`.

### Key Discoveries:

- A set-aside check at `_admitted`, before the stratum's reasons, gives
  the job one entry and keeps it out of every downstream consumer at once
  (`figure_gathering.py:230-242`).
- Pre-filtering records instead would silently admit a critical path
  through the dropped job: `jobs_on_the_path` skips missing names
  (`figure_gathering.py:101-108`) and the path's `execution_seconds` is
  stored in the record.
- pydantic is 2.14.2; `Field(default=None, exclude_if=...)` omits a key
  whose value is unset, verified locally, so a `job_id` key can appear on
  set-aside entries alone without changing any existing document.
- Test builders: `_experiment_run` (`tests/unit/tasks/shared/ci_timing/test_comparison.py:1863-1891`),
  `job_record`/`run_record` (`tests/unit/tasks/shared/ci_timing/doubles.py:520-656`,
  `job_id` defaults to 1), the `compare` fixture that runs a test per class
  and pooled (`test_comparison.py:240-251`), and
  `TestPostMergeTaskLevelGolden`
  (`tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py:433-472`),
  which stubs `record_for` to run the task on synthetic records.

## What We're NOT Doing

- **Recomputing a run's qualification or stored critical path.**
  `--set-aside` does not change whether a run qualifies (requirement 4),
  and a path through a set-aside job is left out rather than recomputed.
- **Changing `figures_under_test_present` or
  `refuse_misplaced_repetitions`.** The first only decides whether the
  figure under test exists at all; the second refuses a run given as the
  wrong arm whatever is set aside.
- **A ready-made compare-ci command line from `ci-experiment:runs`.** Only
  its label's instruction changes.
- **Candidate set-asides in `ci-experiment:push`.** The flag treats both
  arms alike; the harness still sets aside baseline repetitions only.
- **Carrying a job ID on any left-out entry other than a set-aside one.**
  Doing so would change every existing document.
- **Editing the PP-1083 plan.** It is a record; its D4 and D19 are
  superseded here (D10 below).

## Implementation Approach

Model the set-aside jobs as a domain value, `SetAsideJobs`, built once
from the flag's values and the runs given, refusing an unknown or repeated
job ID. The comparison takes it (defaulting to none) and leaves a held job
out at the admission seam and at each raw-record reader that must not see
it. Everything downstream of admission follows unchanged.

Three phases, each mergeable on its own and in order: the comparison
(library only, no caller passes set-aside jobs yet), the task flag with its
golden and the **Comparing runs** docs, then `ci-experiment:runs`, the
**Failed repetitions** docs and the ledger template. Each step is
test-first: the named tests are written and seen failing before the code
that passes them.

## Phase 1: The comparison leaves set-aside jobs out

### Overview

`compare_arms` and `compare_arms_pooled` take `set_aside: SetAsideJobs`
and leave every held job out of the judgement, listing each of the
stratum's OS once with the set-aside reason and its job ID.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/shared/ci_timing/test_set_aside.py` (new)

- `test_named_jobs_are_held_by_their_job_id`
- `test_a_job_id_of_no_given_run_is_refused_naming_it_and_every_run` —
  `UnknownSetAsideJobError`, message names the ID and each
  `<run-id>/<attempt>` given, in order.
- `test_text_that_is_not_a_job_id_is_refused_as_no_job_of_a_given_run`
- `test_a_job_id_given_twice_is_refused_naming_it` —
  `RepeatedSetAsideJobError`.
- `test_a_job_of_another_os_or_a_gate_is_accepted`.

**File**: `tests/unit/tasks/shared/ci_timing/test_comparison.py`

A `TestSetAsideJobs` class. `_compare_per_class` and `_compare_pooled`
gain a `set_aside: Sequence[int] = ()` keyword that builds
`SetAsideJobs.named` from the given records, so each test using the
`compare` fixture pins both rules. A helper gives one repetition of an
`_experiment_run` its own `job_id` (and, where needed, a failed task or a
lane) through `model_copy(update={"jobs": …})`.

- `test_a_set_aside_repetition_gives_no_value_and_is_listed_once` — an
  ubuntu baseline run of five repetitions with repetition 2 set aside:
  the baseline spread has four values, and `left_out` holds exactly one
  entry for it: figure `job:release-guard / ubuntu`, its job name, its job
  ID, reason `SET_ASIDE_FOR_A_RE_RUN`. Parametrised with no set-aside,
  where the spread has five values and nothing is left out.
- `test_a_repetition_set_aside_gives_no_lane_count` — repetition 2's
  failing task cut `lane:<leaf>` short: without the flag an entry
  `VALUE_NOT_REPORTED`, `not_reported=LANE_DID_NOT_FINISH` names
  repetition 2; with it no entry names repetition 2 beyond its set-aside
  entry, the lane is judged from four repetitions and is not among the
  figures not judged.
- `test_a_run_sums_a_lane_over_its_jobs_not_set_aside` — a non-experiment
  run whose lane is summed over two admitted jobs, one cut short: without
  the flag the run gives no count; with that job set aside the run's count
  is the other job's count.
- `test_a_set_aside_job_that_did_not_complete_is_listed_once_and_stops_no_count`
  — a set-aside job that also did not complete is listed once, with the
  set-aside reason only, and does not veto the run's summed lane count.
- `test_a_set_aside_job_is_placed_in_no_speed_class` (per class only,
  with a calibrated classification from `speed_class_doubles.py`) — a job
  that would be left out as unclassified, with **too few runs**: with the
  flag no `LEFT_OUT_FOR_SPEED` entry names it and it is listed with the
  set-aside reason.
- `test_a_set_aside_job_takes_precedence_over_its_speed_and_cpu_count` —
  a macOS (3 CPU) set-aside job whose speed is not reported, and one that
  ran at 4 CPUs, are each listed once with the set-aside reason only.
- `test_a_failed_task_in_a_set_aside_candidate_job_does_not_reject` —
  with the flag the verdict is not rejected and `failing_tasks` is empty;
  without it the verdict is rejected naming the task.
- `test_a_set_aside_job_in_a_run_left_out_as_not_qualifying` — under
  `qualifying_only`, a non-qualifying candidate run holding a set-aside
  job whose task failed: the run is left out as not qualifying, its
  set-aside job is listed after it, and the verdict is not rejected;
  without the flag it is rejected naming the task.
- `test_a_critical_path_through_a_set_aside_job_is_left_out` —
  parametrised over a macOS job and an ubuntu job on a macOS run's
  reported path: with the flag the path is left out with the set-aside
  reason naming that job and its ID; the ubuntu job has no job entry of
  its own. Without the flag the path gives its value.
- `test_a_set_aside_job_of_another_os_is_not_listed` — `--os ubuntu`
  with a macOS job set aside: `left_out` and every spread equal those of
  the comparison without the flag.
- `test_pooled_spreads_hold_no_value_of_a_set_aside_job` (pooled) — a
  set-aside candidate job whose job time and lane count differ from every
  other job's: no pooled spread, the `lane:` spread included, holds its
  value; with at least 5 counted runs per arm its failed task does not
  reject, and without the flag it does.

**File**: `tests/unit/tasks/shared/ci_timing/test_comparison.py`
(`TestTheComparisonDocument`)

- `test_a_set_aside_entry_carries_its_job_id` — the dumped entry has
  `"job_id"` after `"job"`, and the reason text.
- `test_no_other_entry_carries_a_job_id_key`.

**File**: `tests/unit/tasks/shared/ci_timing/test_comparison_report.py`

- `test_a_set_aside_job_names_its_job_and_job_id` —
  `"  baseline 100/1 job:release-guard / ubuntu: set aside by
  ci-experiment:push for a re-run (release-guard / baseline /
  ubuntu-latest / rep 2, job 4002)"`.
- `test_a_set_aside_job_whose_figure_is_its_name_names_only_its_job_id`
  — `"  baseline 100/1 job:Check cli: set aside by ci-experiment:push for
  a re-run (job 4002)"`.

#### 2. The domain value

**File**: `tasks/shared/ci_timing/set_aside.py` (new)

```python
@dataclass(frozen=True, slots=True)
class SetAsideJobs:
    job_ids: frozenset[int]

    @classmethod
    def named(
        cls, job_ids: Sequence[str], runs: Sequence[CiRunRecord]
    ) -> Self:
        refuse_repeated_job_ids(job_ids)
        given = {job.job_id for run in runs for job in run.jobs}
        for text in job_ids:
            if not _is_job_id(text) or int(text) not in given:
                raise UnknownSetAsideJobError(
                    f"set-aside job {text} is no job of a run given: "
                    f"{', '.join(map(run_reference, runs))}; name the job "
                    "ID of a job in a --baseline or --candidate run"
                )
        return cls(frozenset(map(int, job_ids)))

    def holds(self, job: JobRecord) -> bool:
        return job.job_id in self.job_ids


NO_JOB_SET_ASIDE: Final = SetAsideJobs(frozenset())
```

`refuse_repeated_job_ids` raises `RepeatedSetAsideJobError` naming each
repeated ID ("set-aside job <id> given more than once; name each
set-aside job once"). `_is_job_id` accepts a decimal without a leading
zero, as `RunReference.parse` does for run IDs.

**File**: `tasks/shared/ci_timing/errors.py` — add
`UnknownSetAsideJobError` and `RepeatedSetAsideJobError`
(`CiTimingRefusedError` subclasses).

#### 3. The reason and the entry's job ID

**File**: `tasks/shared/ci_timing/left_out.py`

```python
SET_ASIDE_FOR_A_RE_RUN = "set aside by ci-experiment:push for a re-run"
```

**File**: `tasks/shared/ci_timing/figure_gathering.py` — `SetLeftOut`
gains `job_id: int | None = None`; `Gathering.leave_out` takes `job_id`.

**File**: `tasks/shared/ci_timing/comparison.py` — `LeftOut` gains, after
`job`:

```python
job_id: int | None = Field(default=None, exclude_if=_unset)
```

and `attached_to_arms` passes `job_id` through.

**File**: `tasks/shared/ci_timing/comparison_report.py` — `_left_out`
takes its cause from a `_cause(entry)` that adds `job <id>` when the entry
carries a job ID: `({job}, job {id})`, or `(job {id})` when the figure is
the job's own.

#### 4. Leaving the jobs out

**File**: `tasks/shared/ci_timing/figure_gathering.py`

`Gathering` gains `set_aside: SetAsideJobs = NO_JOB_SET_ASIDE` (a default,
so `set_figures` and the baseline inventory are unchanged), and a
`_leave_out_set_aside(record, job, figure)` that records the set-aside
reason with the job's name and ID.

- `_admitted`: after `stratum.holds(job)`, a held set-aside job is left
  out with figure `JobFigure(figure_job(job))` before any stratum reason
  is asked.
- `compared_runs`: after leaving a non-qualifying run out, each of its
  jobs the stratum holds and the set-aside jobs hold is listed with the
  set-aside reason (D5).
- `admitted_critical_path`: before the CPU-count loop, any job on the
  path, whatever its OS, that the set-aside jobs hold leaves the path out
  with figure `CriticalPathFigure()`, naming that job and its ID.
- `lane_count`: the summed-lane veto skips set-aside jobs.

**File**: `tasks/shared/ci_timing/comparison.py`

- `failing_tasks(records, set_aside)` skips held jobs.
- `compare_arms(…, set_aside: SetAsideJobs = NO_JOB_SET_ASIDE)` builds
  `Gathering(stratum, [], set_aside)` and calls
  `failing_tasks(candidate, set_aside)`.

**File**: `tasks/shared/ci_timing/comparison_pooled.py` — the same for
`compare_arms_pooled`.

### Success Criteria:

#### Automated Verification:

- [ ] Each new test fails before the code that passes it (red), then
  passes.
- [ ] `mise run test:unit:tasks --filter "set_aside or comparison or
  compare_ci_golden or set_figures"` passes, every existing golden
  unchanged.
- [ ] `mise run build-system:check` exits 0.

#### Manual Verification:

- [ ] The left-out section of a per-class report and a pooled report from
  a test record with one set-aside job reads naturally, the job listed
  once.

---

## Phase 2: `measure:compare-ci --set-aside`

### Overview

The task takes the flag, builds `SetAsideJobs` from every run given and
passes it to either comparison. A new golden pins the output, and the
**Comparing runs** docs describe it.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/test_measure.py` (`TestCompareCiTask`)

- `test_each_argument_has_help` and `test_repeated_flags_reach_the_task`
  name `set_aside` / `--set-aside`.
- `test_a_set_aside_job_is_left_out_of_the_comparison` — with the
  `records` stub, a candidate run holding a job whose task failed: with
  `set_aside=[<its id>]` the report lists it with the set-aside reason and
  the verdict is not rejected; without, rejected.
- `test_a_set_aside_job_is_left_out_of_a_pooled_comparison` — the same
  with `pooled_stratum=True`.
- `test_an_unknown_set_aside_job_exits_one_naming_it_and_every_run` and
  `test_a_set_aside_job_given_twice_exits_one_naming_it` — `Exit` code 1,
  `API requests:` on stderr.
- `test_comparing_ci_runs_is_documented` gains the pinned substrings
  `[--set-aside <job-id>]` and `set aside by ci-experiment:push for a
  re-run`, and asserts the measure prose no longer holds "reads every job
  of each run it is given".

**File**: `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py`

`TestSetAsideTaskLevelGolden`, modelled on `TestPostMergeTaskLevelGolden`:
synthetic ubuntu experiment records under the fixture calibration, enough
baseline and candidate runs for the class to be judged, one baseline run
holding five repetitions with distinct job IDs whose repetition 2 failed
in `test:integration:design-automation` and cut a lane short. One test
pins `set-aside-ubuntu.txt` and one `set-aside-ubuntu.json`, each run with
`set_aside=[<repetition 2's ID>]`; a third asserts the report without the
flag differs (repetition 2 gives a value).

#### 2. The flag

**File**: `tasks/measure.py` — `compare_ci`:

- `iterable=["baseline", "candidate", "set_aside"]`;
- `help["set_aside"]`: "The GitHub job ID of a job ci-experiment:push set
  aside for a re-run, in a run given; it is left out of everything the
  comparison judges. Repeat once per job.";
- parameter `set_aside: list[str] | None = None`;
- build both arms' records once, then
  `SetAsideJobs.named(set_aside or (), [*baseline_records,
  *candidate_records])`, and pass it to `compare_arms_pooled` or
  `compare_arms`. The docstring gains one sentence on set-aside jobs.

#### 3. The golden

Run the new golden tests, review the output by hand against the work
item's criteria, and commit `set-aside-ubuntu.txt` and
`set-aside-ubuntu.json` under
`tests/unit/tasks/fixtures/ci-timing/compare-ci-golden/`.

#### 4. Docs

**File**: `tasks/README.md`, **Comparing runs**

- Synopsis: `[--qualifying-only] [--set-aside <job-id> ...]`.
- Prose after the `--qualifying-only` sentence: "`--set-aside` names, by
  its GitHub job ID, a job of a run given that `ci-experiment:push` set
  aside for a re-run (see **Failed repetitions**); repeat it once per job.
  The job is left out of every figure, speed class, critical path and the
  test-count guard, and its failing tasks do not reject; each set-aside
  job of the stratum's OS is listed once, with its job ID and the reason
  `set aside by ci-experiment:push for a re-run`, whatever else would
  have left it out, and a run still qualifies or not as without the flag.
  A job ID of no run given, or one given twice, is refused."
- Test-count guard: "A run gives no count when a job that ran the lane in
  any compared run, and was not set aside, was left out of it by the
  stratum, …".
- Failing tasks: "And any task that failed in a candidate run, even one
  `--qualifying-only` left out, rejects, unless its job was set aside."
- JSON: the left-out entries are described with "a set-aside job with its
  `job_id`".

### Success Criteria:

#### Automated Verification:

- [ ] The new task, golden and docs tests fail first, then pass.
- [ ] `mise run test:unit:tasks --filter "compare_ci or comparing_ci or
  set_aside"` passes; every existing golden unchanged.
- [ ] `mise run check` exits 0.

#### Manual Verification:

- [ ] `mise run measure:compare-ci -- --help` lists `--set-aside` with
  its help text.
- [ ] On saved copies (`--offline`), naming a job ID of no given run
  refuses with exit 1 naming the ID and every run.

---

## Phase 3: `ci-experiment:runs`, Failed repetitions and the ledger give such a run with its set-aside jobs

### Overview

Nothing tells an agent any longer to leave a run holding a set-aside job
out of the comparison.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/ci_experiment/test_commands.py`

`test_runs_lists_a_run_holding_a_set_aside_apart_from_those_that_count`
(`:1269-1284`) and
`test_runs_lists_a_run_with_two_set_aside_repetitions_once`
(`:1423-1435`) expect the new label, and a new assertion that no line says
`not given to measure:compare-ci`.

**File**: `tests/unit/tasks/test_experiment_ledger.py`

`test_run_ids_per_arm_are_the_runs_that_count` (`:312-316`) pins "the
runs that count and the runs holding a set-aside job beside landed
repetitions, as ci-experiment:runs lists them" in place of "a run holding
a set-aside job going under Re-runs only";
`test_an_iteration_records_each_re_run_or_none` (`:299-309`) adds "the
set-aside job IDs given to measure:compare-ci" and that "left out of the
comparison" is gone.

**File**: `tests/unit/tasks/test_measure.py`

A test that the measure prose holds "give that run to
`measure:compare-ci` with `--set-aside`" and no longer holds "is not
given to it".

#### 2. The label

**File**: `tasks/ci_experiment/failed_repetitions.py` — `ArmRuns.described`:

```python
f"{self.arm} runs holding a set-aside job (give to measure:compare-ci "
"with --set-aside for each job; see Failed repetitions): "
```

The line still starts `<arm> runs holding a set-aside job`.

#### 3. Docs

**File**: `tasks/README.md`

- **Failed repetitions** (`:2544-2553`) becomes: "A set-aside job's
  figures are used in no figure the harness or `measure:compare-ci`
  reports. On macOS each run holds one repetition, so leaving the
  set-aside run out of the arm's runs suffices. A run that holds a
  set-aside job beside landed repetitions (only on an ubuntu-only slug) is
  compared all the same: give that run to `measure:compare-ci` with
  `--set-aside` for each of its set-aside jobs, every set-aside job ID
  `ci-experiment:runs` lists for the arm, and record it under **Run IDs
  per arm** in the ledger. `ci-experiment:runs` lists such a run apart
  from each arm's runs that count, with its set-aside jobs."
- The `ci-experiment:runs` description (`:2276-2282`): "the runs that
  count (the completed runs with a landed repetition and no set-aside
  job), any run holding a set-aside job beside landed repetitions apart
  from them, with its set-aside jobs (both are the runs to give
  `measure:compare-ci`, the latter with `--set-aside` for each of its
  set-aside jobs; see **Failed repetitions**), …".

#### 4. The ledger template

**File**: `meta/measurements/PP-1014-experiment-ledger.md`

- **Run IDs per arm**: "<the runs with a landed repetition; for a slug
  with measured lanes, the runs that count and the runs holding a
  set-aside job beside landed repetitions, as ci-experiment:runs lists
  them>".
- **Re-runs**: "<for each repetition set aside and re-run: arm, failed
  repetition, failed run and job, each failing task with its failing test,
  the re-run's repetition and run, and the set-aside job IDs given to
  measure:compare-ci's --set-aside; or none>".
- The introduction keeps "used in no figure the harness or
  `measure:compare-ci` reports" and its pointer to **Failed
  repetitions**.

### Success Criteria:

#### Automated Verification:

- [ ] The updated tests fail on the old label, template and README, then
  pass.
- [ ] `mise run test:unit:tasks --filter "test_commands or
  experiment_ledger or measure"` passes.
- [ ] `mise run check` exits 0.
- [ ] The bare `mise run` exits 0.

#### Manual Verification:

- [ ] `mise run ci-experiment:runs -- --slug <a slug with measured lanes>`
  prints as before when no run holds a set-aside job.
- [ ] The **Failed repetitions** section, the `ci-experiment:runs`
  description and the ledger template read as one rule.

---

## Testing Strategy

### Unit Tests:

- Domain value: holding by ID, refusal of unknown, malformed and repeated
  IDs, acceptance of other-OS and gate jobs.
- Comparison, through the `compare` fixture so each case covers per-class
  and pooled where they agree: figures, per-repetition and summed lane
  counts, speed classes and the too-few-runs counts, precedence over
  stratum and speed reasons, critical paths through a job of either OS,
  failing tasks with and without `--qualifying-only`, other-OS jobs.
- Every behavioural test states the outcome without the flag too, so it
  cannot pass if the flag does nothing.
- Document and report: the `job_id` key and the line's job ID only on
  set-aside entries.

### Integration Tests:

- Task level: `TestCompareCiTask` with the `records` stub, per class and
  pooled, and the refusals.
- Goldens: every existing pair unchanged; `set-aside-ubuntu` pins the
  report and the document.

### Manual Testing Steps:

1. `mise run measure:compare-ci -- --help`: `--set-aside` is listed.
2. Run an offline comparison on saved copies with and without a
   `--set-aside` naming one of their jobs and compare the left-out
   sections.
3. Read the rewritten README sections and ledger template together.

## Performance Considerations

One set lookup per job at admission, per path job and per failing-task
check; negligible.

## Migration Notes

None. The document stays at version 2 and gains a key only on set-aside
entries. Ledger entries already recorded keep their wording.

## Decision Log

### D1: Set-aside jobs are left out at admission and at each raw-record reader

- **Decided in**: plan
- **Status**: active
- **Alternatives**: drop the jobs from each record before comparing
- **Why**: one check at `_admitted` keeps the job out of every consumer
  of admitted jobs and gives it one entry; dropping it from the record
  would silently admit a critical path through it and list nothing.
- **Cost**: three further checks (critical path, summed-lane veto,
  failing tasks).
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `def _admitted(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs`

### D2: Set-aside jobs are named by GitHub job ID

- **Decided in**: plan
- **Status**: active
- **Alternatives**: by repetition, or by job name
- **Why**: `measure:compare-ci` takes runs, not slugs, and a job ID is
  what `ci-experiment:runs` lists; names repeat across runs.
- **Cost**: the comparison keys on names elsewhere, so the ID is matched
  on the `JobRecord` and the name carried onward.
- **Enforced at**: `tasks/shared/ci_timing/set_aside.py` — `def holds(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_set_aside.py::test_named_jobs_are_held_by_their_job_id`

### D3: The set-aside reason precedes every other reason; another OS's job is not listed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: list the first stratum reason, as for other jobs
- **Why**: the job's figures are used in nothing, whatever else is true
  of it; a job of another OS is outside the stratum as today.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `def _admitted(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_set_aside_job_takes_precedence_over_its_speed_and_cpu_count`

### D4: Only a set-aside entry carries a job ID

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a `job_id` on every job entry (changes every
  document); the ID inside the job name (overloads a field); a new
  document version
- **Why**: requirement 5 names the job ID; requirement 9 keeps every
  document without the flag byte for byte. A key omitted when unset meets
  both and stays within version 2.
- **Cost**: the key appears on one kind of entry only.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` — `job_id: int | None = Field(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_no_other_entry_carries_a_job_id_key`

### D5: A set-aside job in a run `--qualifying-only` leaves out is still listed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the run's entry cover it
- **Why**: requirement 5 lists each set-aside job of the stratum's OS;
  the run's entry says why the run is left out, not that the job was set
  aside.
- **Cost**: such a run has one entry more.
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `def compared_runs(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_set_aside_job_in_a_run_left_out_as_not_qualifying`

### D6: Qualification and the stored critical path are not recomputed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: re-qualify the run without the set-aside job
- **Why**: requirement 4; a path through a set-aside job is left out
  rather than recomputed, since its time includes the job.
- **Cost**: a run disqualified only by a set-aside job stays
  disqualified under `--qualifying-only`.
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `def admitted_critical_path(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_critical_path_through_a_set_aside_job_is_left_out`

### D7: The figure-under-test presence check still reads every job

- **Decided in**: plan
- **Status**: active
- **Alternatives**: skip set-aside jobs there too
- **Why**: it decides only whether the figure exists; a figure whose only
  jobs are set aside then shows as no run in any class, which names the
  cause, rather than as an unknown figure.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` — `def figures_under_test_present(`
- **Pinned by**: existing `figures_under_test_present` tests, unchanged

### D8: Set-aside job IDs are checked once, before comparing

- **Decided in**: plan
- **Status**: active
- **Alternatives**: check inside each comparison, as repeated runs are
- **Why**: one value built from every run given serves both comparisons;
  text that is not a job ID is no job of a given run, so it shares that
  refusal.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/set_aside.py` — `def named(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_set_aside.py::test_a_job_id_of_no_given_run_is_refused_naming_it_and_every_run`

### D9: A summed lane counts the run's other jobs

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the run gives no count
- **Why**: requirement 2: the set-aside job does not stop its run giving
  a count. If the job ran tests of the lane, the run's count is lower,
  and the guard judges it as any other count.
- **Cost**: a set-aside job that ran a summed lane can lower its run's
  count.
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `def lane_count(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_run_sums_a_lane_over_its_jobs_not_set_aside`

### D10: A run holding a set-aside job is given with its set-aside jobs

- **Decided in**: plan
- **Status**: active; supersedes PP-1083 D4 and D19
- **Alternatives**: list such runs among the runs that count
- **Why**: keeping them apart shows which runs need `--set-aside`;
  "runs that count" keeps the README's meaning.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `"with --set-aside for each job; see Failed repetitions): "`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_run_holding_a_set_aside_apart_from_those_that_count`

## References

- Work item: `meta/work/PP-1085-leave-set-aside-repetition-jobs-out-of-measure-compare-ci.md`
- Work item review: `meta/reviews/work/PP-1085-leave-set-aside-repetition-jobs-out-of-measure-compare-ci-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-28-PP-1085-leaving-set-aside-jobs-out-of-measure-compare-ci.md`
- Related plan: `meta/plans/2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane.md` (D4, D19, D35)
- Related work item: `meta/work/PP-1083-re-run-once-a-repetition-that-failed-only-outside-the.md` (requirement 6)
- Measurement ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Harness docs: `tasks/README.md`, **Comparing runs** and **Failed repetitions**
