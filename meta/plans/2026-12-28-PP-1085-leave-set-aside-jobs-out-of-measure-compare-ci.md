---
type: "plan"
id: "2026-12-28-PP-1085-leave-set-aside-jobs-out-of-measure-compare-ci"
title: "Leave Set-Aside Repetition Jobs Out of measure:compare-ci Implementation Plan"
date: "2026-12-28T17:41:29+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1085"
parent: "work-item:PP-1085"
derived_from: ["codebase-research:2026-12-28-PP-1085-leaving-set-aside-jobs-out-of-measure-compare-ci"]
relates_to: ["plan:2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane"]
reviewer: "Toby Clemson"
tags: ["build-system", "ci", "measurement", "experiments", "compare-ci"]
revision: "63ebdd208d3d365fa67b30f6a6235835e01cb455"
repository: "accelerator"
last_updated: "2026-12-28T18:08:38+00:00"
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
- **Raw-record readers.** Five places read every job of a record:
  the summed-lane veto in `Gathering.lane_count`
  (`figure_gathering.py:307-315`) and the lane jobs it reads, built by
  `FiguresSeen.across` (`:142-145`), `Gathering.admitted_critical_path`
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
from the flag's job IDs and the runs given, refusing an unknown or
repeated job ID. `Gathering` holds it (defaulting to none), so it reaches
every reader through one channel: the admission seam and each raw-record
reader that must not see a set-aside job (the summed-lane veto, the
critical-path admission, the failing-task check). `FiguresSeen`'s lane
jobs keep set-aside jobs: that a job of that name runs the lane is a fact
about the workflow, not one of the job's figures (D12). Everything
downstream of admission follows unchanged.

The new module depends only on `record.py` and `errors.py`. To keep that
so, a run's `<run-id>/<attempt>` moves onto the record as
`CiRunRecord.reference`, and `figure_gathering.run_reference` returns it.

Two phases, each mergeable on its own and in order:

1. **The comparison** — library only; no caller passes set-aside jobs
   yet, so behaviour is unchanged.
2. **The flag and every text that tells an agent to use it** — the task
   flag, its golden, the README (**Comparing runs**, **Failed
   repetitions**, the `ci-experiment:runs` description), the
   `ci-experiment:runs` label and the ledger template land together, so
   no merge leaves one text telling an agent not to give a run the flag
   now handles.

Each step is test-first: the named tests are written and seen failing
before the code that passes them, and each behavioural test states the
outcome without the flag too.

"Listed once" means one `job:` entry per set-aside job of the stratum's
OS; a critical path through such a job adds its own `critical path`
entry, as the CPU-count reasons already do.

## Phase 1: The comparison leaves set-aside jobs out

### Overview

`compare_arms` and `compare_arms_pooled` take `set_aside: SetAsideJobs`
and leave every held job out of the judgement, listing each of the
stratum's OS once with the set-aside reason and its job ID.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/shared/ci_timing/test_set_aside.py` (new)

- `test_named_jobs_are_held_by_their_job_id` — a job of the same name in
  another run, with another ID, is not held.
- `test_job_ids_of_no_given_run_are_refused_together_naming_every_run` —
  two unknown IDs give one `UnknownSetAsideJobError` naming both IDs, each
  `<run-id>/<attempt>` given, in order, and the recovery ("give the run
  holding it with --baseline or --candidate, or drop its --set-aside").
- `test_text_that_is_not_a_job_id_is_refused` — parametrised over
  `04002`, `+4002`, `-4002`, ` 4002`, `4002,`, `0`, `٤٠٠٢` and the empty
  string, each refused by `job_ids_from` with `InvalidJobIdError` naming
  the text quoted (`'4002,' is not a job ID: give the bare number
  ci-experiment:runs lists`); the message for the empty string is pinned
  exactly.
- `test_a_job_id_given_twice_is_refused_naming_it` —
  `RepeatedSetAsideJobError` naming every repeated ID.
- `test_a_job_of_another_os_or_a_gate_is_accepted`.

**File**: `tests/unit/tasks/shared/ci_timing/test_record.py`

- `test_a_run_is_referred_to_by_its_id_and_attempt` —
  `CiRunRecord.reference == "<run-id>/<attempt>"`.

**File**: `tests/unit/tasks/shared/ci_timing/test_comparison.py`

A `TestSetAsideJobs` class. `_compare_per_class` and `_compare_pooled`
gain a `set_aside: Sequence[int] = ()` keyword that builds
`SetAsideJobs.named(set_aside, [*baseline, *candidate])`, so each test
using the `compare` fixture pins both rules. A helper gives one repetition
of an `_experiment_run` its own `job_id` (and, where needed, a failed task
or a lane) through `model_copy(update={"jobs": …})`. Every test asserts
the exact `left_out` tuple, with and without the flag.

- `test_a_set_aside_repetition_gives_no_value_and_is_listed_once` — two
  ubuntu baseline runs of five repetitions, each repetition 2 with its own
  ID; with run A's repetition 2 set aside, the baseline spread has nine
  values and `left_out` holds one entry: figure
  `job:release-guard / ubuntu`, its job name, its job ID, reason
  `SET_ASIDE_FOR_A_RE_RUN`. Run B's repetition 2 still gives its value.
  Without the flag: ten values, nothing left out.
- `test_a_repetition_set_aside_gives_no_lane_count` — repetition 2's
  failing task cut `lane:<leaf>` short: without the flag an entry
  `VALUE_NOT_REPORTED`, `not_reported=LANE_DID_NOT_FINISH` names
  repetition 2; with it only the set-aside entry names repetition 2, the
  lane is judged from four repetitions and is not among the figures not
  judged.
- `test_a_run_sums_a_lane_over_its_jobs_not_set_aside` — a non-experiment
  run whose lane is summed over two admitted jobs, one cut short: without
  the flag the run gives no count; with that job set aside the run's count
  is the other job's count.
- `test_a_set_aside_job_that_did_not_complete_stops_no_count` — a job
  that reported the lane in another compared run, and in this run did not
  complete: without the flag the run gives no count and a
  `DID_NOT_COMPLETE` entry names the job for the lane; with it set aside
  the run gives the sum of its other jobs and the job is listed once,
  with the set-aside reason only.
- `test_a_set_aside_job_still_shows_which_jobs_run_a_lane` — runs A and
  B each hold job X and job Y reporting the lane; run A's X is set aside,
  run B's X did not complete and is not set aside: with and without the
  flag run B gives no count and a `DID_NOT_COMPLETE` lane entry names its
  X, and run A, without the flag, sums X and Y, with it Y alone.
- `test_a_set_aside_job_is_placed_in_no_speed_class` (per class only,
  with a calibrated classification from `speed_class_doubles.py`) — a job
  left out as unclassified, verdict **too few runs**: without the flag a
  `LEFT_OUT_FOR_SPEED` entry names it; with it only the set-aside entry
  does.
- `test_a_set_aside_job_beyond_the_spans_needs_no_recalibration` (per
  class only) — `recalibration_needed` is true without the flag and false
  with it.
- `test_a_set_aside_job_takes_precedence_over_its_cpu_count` — a macOS
  job that ran at 4 CPUs in a 3-CPU stratum, on a run reporting no
  critical path: without the flag listed with the CPU-count reason; with
  it set aside listed once, with the set-aside reason only.
- `test_a_set_aside_job_takes_precedence_over_its_speed` (per class
  only) — a macOS job whose speed is not reported: without the flag a
  `LEFT_OUT_FOR_SPEED` entry names it; with it set aside only the
  set-aside entry does.
- `test_a_failed_task_in_a_set_aside_candidate_job_does_not_reject` —
  with the flag the verdict is not rejected and `failing_tasks` is empty;
  without it the verdict is rejected naming the task.
- `test_a_set_aside_job_in_a_run_left_out_as_not_qualifying` — under
  `qualifying_only`, a non-qualifying candidate run holding a set-aside
  job whose task failed, beside a set-aside gate job: the run is left out
  as not qualifying, its set-aside job is listed after it, the gate is
  not, and the verdict is not rejected; without the flag it is rejected
  naming the task.
- `test_a_critical_path_through_a_set_aside_job_is_left_out` —
  parametrised over a macOS job and an ubuntu job on a macOS run's
  reported path, the path also holding a macOS job at 4 CPUs: with the
  flag the path is left out once with the set-aside reason, naming the
  set-aside job and its ID, not with the CPU-count reason; the macOS job
  also has its `job:` entry, the ubuntu job none. Without the flag the
  path is left out for the CPU count; and on a path with no such job,
  without the flag, the path gives its value.
- `test_a_set_aside_job_of_another_os_is_not_listed` — `--os ubuntu`
  with a macOS job set aside: `left_out` and every spread equal those of
  the comparison without the flag.
- `test_a_task_figure_whose_only_jobs_are_set_aside_is_unknown` — the
  figure under test `task:<job>/<task>` whose every job is set aside is
  refused with `UnknownFigureError`, as when the stratum leaves them out.
- `test_pooled_spreads_hold_no_value_of_a_set_aside_job` (pooled) — a
  set-aside candidate job whose job time and lane count differ from every
  other job's: without the flag the pooled spreads, the `lane:` spread
  included, hold its values and its failed task rejects; with the flag
  they do not, with at least 5 counted runs per arm, and it does not
  reject.

**File**: `tests/unit/tasks/shared/ci_timing/test_comparison.py`
(`TestTheComparisonDocument`)

- `test_a_set_aside_entry_carries_its_job_id` — the dumped entry has
  `"job_id"` after `"job"`, and the reason text.
- `test_no_other_entry_carries_a_job_id_key`.
- `test_a_job_id_belongs_to_a_set_aside_entry_only` — `LeftOut` refuses a
  job ID on another reason, and a set-aside reason without one.

**File**: `tests/unit/tasks/shared/ci_timing/test_comparison_report.py`

- `test_a_set_aside_job_names_its_job_and_job_id` —
  `"  baseline 100/1 job:release-guard / ubuntu: set aside by
  ci-experiment:push for a re-run (release-guard / baseline /
  ubuntu-latest / rep 2, job 4002)"`.
- `test_a_set_aside_job_whose_figure_is_its_name_names_only_its_job_id`
  — `"  baseline 100/1 job:Check cli: set aside by ci-experiment:push for
  a re-run (job 4002)"`.

#### 2. The run's reference on the record

**File**: `tasks/shared/ci_timing/record.py` — `CiRunRecord` gains

```python
@property
def reference(self) -> str:
    return f"{self.run_id}/{self.attempt}"
```

**File**: `tasks/shared/ci_timing/figure_gathering.py` — `run_reference`
returns `record.reference`, so its callers are unchanged.

#### 3. The domain value

**File**: `tasks/shared/ci_timing/set_aside.py` (new; imports only
`record.py` and `errors.py`)

```python
def job_ids_from(texts: Sequence[str]) -> tuple[int, ...]:
    for text in texts:
        if not _JOB_ID.fullmatch(text):
            raise InvalidJobIdError(
                f"{text!r} is not a job ID: give the bare number "
                "ci-experiment:runs lists"
            )
    return tuple(int(text) for text in texts)


@dataclass(frozen=True, slots=True)
class SetAsideJobs:
    job_ids: frozenset[int]

    @classmethod
    def named(
        cls, job_ids: Sequence[int], runs: Sequence[CiRunRecord]
    ) -> Self:
        _refuse_repeated(job_ids)
        given = {job.job_id for run in runs for job in run.jobs}
        unknown = [job_id for job_id in job_ids if job_id not in given]
        if unknown:
            raise _no_job_of_a_run_given(unknown, runs)
        return cls(frozenset(job_ids))

    def holds(self, job: JobRecord) -> bool:
        return job.job_id in self.job_ids


NO_JOB_SET_ASIDE: Final = SetAsideJobs(frozenset())
```

`_JOB_ID` is `re.compile(r"[1-9][0-9]*")` (ASCII digits, no sign or
leading zero). `_no_job_of_a_run_given` builds
`UnknownSetAsideJobError("set-aside jobs <ids> are no job of a run given:
<references>; give the run holding each with --baseline or --candidate,
or drop its --set-aside")`. `_refuse_repeated` raises
`RepeatedSetAsideJobError("set-aside jobs given more than once: <ids>;
name each set-aside job once")`.

**File**: `tasks/shared/ci_timing/errors.py` — add `InvalidJobIdError`,
`UnknownSetAsideJobError` and `RepeatedSetAsideJobError`
(`CiTimingRefusedError` subclasses).

#### 4. The reason and the entry's job ID

**File**: `tasks/shared/ci_timing/left_out.py`

```python
SET_ASIDE_FOR_A_RE_RUN = "set aside by ci-experiment:push for a re-run"
```

**File**: `tasks/shared/ci_timing/figure_gathering.py` — `SetLeftOut`
gains `job_id: int | None = None`. `Gathering.leave_out` keeps its
signature; only a private `_leave_out_set_aside(record, job, figure)`
builds an entry with a job ID.

**File**: `tasks/shared/ci_timing/comparison.py` — `LeftOut` gains, after
`job`:

```python
job_id: int | None = Field(default=None, exclude_if=_absent)
```

where `_absent(value) -> bool` is `value is None`, and a validator beside
`_speed_says_why_a_job_was_left_out_for_speed`:
`_a_job_id_names_a_set_aside_job` (a job ID exactly when the reason is
`SET_ASIDE_FOR_A_RE_RUN`). `attached_to_arms` passes `job_id` through.

**File**: `tasks/shared/ci_timing/comparison_report.py` — `_left_out`
takes its cause from `_cause(entry)`: `({job}, job {id})` when the entry
carries a job ID and its figure is not the job's own, `(job {id})` when it
is, and today's cause otherwise.

#### 5. Leaving the jobs out

**File**: `tasks/shared/ci_timing/figure_gathering.py`

`Gathering` gains `set_aside: SetAsideJobs = NO_JOB_SET_ASIDE` (a default,
so `set_figures` and the baseline inventory are unchanged), and
`_set_aside_jobs_of(record)`, yielding each `compared_jobs(record)` job
the stratum holds and the set-aside jobs hold.

- `_admitted`: after `stratum.holds(job)`, a set-aside job is left out
  with figure `JobFigure(figure_job(job))` before any stratum reason is
  asked.
- `compared_runs`: after leaving a non-qualifying run out, each job of
  `_set_aside_jobs_of(record)` is listed with the set-aside reason (D5).
- `admitted_critical_path`: in a loop of its own before the CPU-count
  loop, the first job on the path, whatever its OS, that the set-aside
  jobs hold leaves the path out with figure `CriticalPathFigure()`, naming
  that job and its ID.
- `lane_count`: the summed-lane veto skips set-aside jobs, so a
  set-aside job never stops its own run giving a count. `FiguresSeen`
  is unchanged (D12).

**File**: `tasks/shared/ci_timing/comparison.py`

- `failing_tasks(records, set_aside)` skips held jobs; the comparisons
  call it with `gathering.set_aside`.
- `compare_arms(…, set_aside: SetAsideJobs = NO_JOB_SET_ASIDE)` builds
  `Gathering(stratum, [], set_aside)`.

**File**: `tasks/shared/ci_timing/comparison_pooled.py` — the same for
`compare_arms_pooled`.

### Success Criteria:

#### Automated Verification:

- [x] Each new test fails before the code that passes it (red), then
  passes.
- [x] `mise run test:unit:tasks --filter "set_aside or comparison or
  compare_ci_golden or set_figures or record"` passes, every existing
  golden unchanged.
- [x] `mise run build-system:check` exits 0.

#### Manual Verification:

- [x] The left-out section of a per-class report and a pooled report from
  a test record with one set-aside job reads naturally, the job listed
  once.

#### Deviations in implementation:

- A per-class judgement shows no lane spread, so the lane tests of
  `TestSetAsideJobs` observe a run's count through the test-count
  regressions instead, with counts chosen so the set-aside job's effect
  shows as a fall (or its absence), in both rules.
- "On a path with no such job, without the flag, the path gives its
  value" is its own test,
  `test_a_critical_path_through_a_set_aside_job_gives_no_value`.
- `test_no_other_entry_carries_a_job_id_key` reads the per-class example
  only: the pooled and uncalibrated examples hold no left-out entry.
- `test_set_aside.py` also pins that no job set aside holds no job and
  that job IDs are read from their text; the empty string's exact message
  is its own test. The unknown-job refusal reads "give the run holding
  each", as the message in step 3 has it.
- A mutation check (removing each of the summed-lane, critical-path,
  not-qualifying and failing-task checks in turn) fails the tests named
  for it.

---

## Phase 2: `measure:compare-ci --set-aside`, and every text that tells an agent to use it

### Overview

The task takes the flag, parses the job IDs at its boundary, builds
`SetAsideJobs` from every run given and passes it to either comparison.
A new golden pins the output. In the same phase the README,
`ci-experiment:runs` and the ledger template stop telling an agent to
leave a run holding a set-aside job out, and tell it which job IDs to
pass.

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
- `test_unknown_set_aside_jobs_exit_one_naming_them_and_every_run`,
  `test_a_set_aside_job_given_twice_exits_one_naming_it` and
  `test_set_aside_text_that_is_not_a_job_id_exits_one_before_reading_runs`
  — `Exit` code 1, `API requests:` on stderr (`API requests: 0` for the
  last).

**File**: `tests/unit/tasks/test_measure.py` (README)

`test_comparing_ci_runs_is_documented` gains the pinned substrings
`[--set-aside <job-id> ...]`, `set aside by ci-experiment:push for a
re-run`, `unless its job was set aside`, `a summed lane's count leaves out a
set-aside job's tests` and `a set-aside job with its
`job_id``. A new `test_a_run_holding_a_set_aside_job_is_given_with_it`
pins `give that run to `measure:compare-ci` with `--set-aside`` and `the
job IDs listed beside it`, and asserts the measure prose no longer holds
"reads every job of each run it is given", "is not given to it" or
"until PP-1085".

**File**: `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py`

`TestSetAsideTaskLevelGolden`, modelled on `TestPostMergeTaskLevelGolden`:
synthetic ubuntu experiment records under the fixture calibration, enough
baseline and candidate runs for the class to be judged, one baseline run
holding five repetitions with distinct job IDs whose repetition 2 failed
in `test:integration:design-automation` and cut a lane short. One test
pins `set-aside-ubuntu.txt` and one `set-aside-ubuntu.json`, each run with
`set_aside=[<repetition 2's ID>]`. A third runs without the flag and
asserts the report holds no set-aside line, holds repetition 2's
lane-did-not-finish line, and its baseline `job:` spread counts one value
more.

**File**: `tests/unit/tasks/ci_experiment/test_commands.py`

`test_runs_lists_a_run_holding_a_set_aside_apart_from_those_that_count`
(`:1269-1284`) and
`test_runs_lists_a_run_with_two_set_aside_repetitions_once`
(`:1423-1435`) expect the new label, and assert no line says `not given
to measure:compare-ci`.

**File**: `tests/unit/tasks/test_experiment_ledger.py`

`test_run_ids_per_arm_are_the_runs_that_count` (`:312-316`) becomes
`test_run_ids_per_arm_are_the_runs_given_to_the_comparison`, pinning "the
runs that count and the runs holding a set-aside job beside landed
repetitions, as ci-experiment:runs lists them" in place of "a run holding
a set-aside job going under Re-runs only".
`test_an_iteration_records_each_re_run_or_none` (`:299-309`) adds "the
job IDs given to measure:compare-ci's --set-aside, or none when its run
was not given" and that "left out of the comparison" is gone.

#### 2. The flag

**File**: `tasks/measure.py` — `compare_ci`:

- `iterable=["baseline", "candidate", "set_aside"]`;
- `help["set_aside"]`: "The GitHub job ID of a job in a --baseline or
  --candidate run that ci-experiment:push set aside for a re-run, as
  ci-experiment:runs lists it beside the run; the job is left out of
  everything the comparison judges. Repeat once per job.";
- parameter `set_aside: list[str] | None = None`;
- parse `job_ids_from(set_aside or ())` before any record is read, so
  malformed text is refused without a request; build both arms' records
  once, then `SetAsideJobs.named(job_ids, every_run)`, and pass it to
  `compare_arms_pooled` or `compare_arms`. The
  docstring gains one sentence on set-aside jobs.

#### 3. The golden

Run the new golden tests, review the output by hand against the work
item's criteria, and commit `set-aside-ubuntu.txt` and
`set-aside-ubuntu.json` under
`tests/unit/tasks/fixtures/ci-timing/compare-ci-golden/`.

#### 4. The `ci-experiment:runs` label

**File**: `tasks/ci_experiment/failed_repetitions.py` — `ArmRuns.described`:

```python
f"{self.arm} runs holding a set-aside job (give each to "
"measure:compare-ci with --set-aside for each job listed beside it; "
"see Failed repetitions): "
```

The line still starts `<arm> runs holding a set-aside job`.

#### 5. Docs

**File**: `tasks/README.md`, **Comparing runs**

- Synopsis: `[--qualifying-only] [--set-aside <job-id> ...]`.
- After the `--qualifying-only` sentence: "`--set-aside` names, by its
  GitHub job ID, a job of a run given that `ci-experiment:push` set aside
  for a re-run (see **Failed repetitions**); repeat it once per job. The
  comparison takes the named jobs on trust, so name only jobs
  `ci-experiment:runs` lists as set aside. A set-aside job is left out of
  every figure, speed class, critical path and the test-count guard, and
  its failing tasks do not reject; each set-aside job of the stratum's OS
  is listed once, with its job ID and the reason `set aside by
  ci-experiment:push for a re-run`, whatever else would have left it out,
  and a run still qualifies or not as without the flag. Job IDs of no run
  given, or one given twice, are refused."
- Test-count guard, after "A run's count sums its admitted jobs of the
  stratum's OS, …": "A summed lane's count leaves out a set-aside job's
  tests, so setting aside a job that ran the lane lowers its run's count,
  and a set-aside job never stops its own run giving a count; a set-aside
  repetition gives no count of its own."
- Failing tasks: "And any task that failed in a candidate run, even one
  `--qualifying-only` left out, rejects, unless its job was set aside."
- JSON: the left-out entries "(each with the record's `not_reported`
  reason when it gives one, a job left out for speed with its `speed`
  placement, and a set-aside job with its `job_id`, a key no other entry
  carries)".

**File**: `tasks/README.md`, **Failed repetitions** (`:2544-2553`)
becomes: "A set-aside job's figures are used in no figure the harness or
`measure:compare-ci` reports. On macOS each run holds one repetition, so
leaving the set-aside run out of the arm's runs suffices. A run that holds
a set-aside job beside landed repetitions (only on an ubuntu-only slug) is
compared all the same: give that run to `measure:compare-ci` with
`--set-aside` for each of the job IDs listed beside it on the `<arm> runs
holding a set-aside job` line of `ci-experiment:runs`, and record it under
**Run IDs per arm** in the ledger. The arm's `set-aside jobs` line also
names jobs of runs not given, which `measure:compare-ci` refuses."

**File**: `tasks/README.md`, the `ci-experiment:runs` description
(`:2276-2282`): "the runs that count (the completed runs with a landed
repetition and no set-aside job), any run holding a set-aside job beside
landed repetitions apart from them, with its set-aside jobs (both are the
runs to give `measure:compare-ci`, the latter with `--set-aside` for each
job listed beside it; see **Failed repetitions**), …".

#### 6. The ledger template

**File**: `meta/measurements/PP-1014-experiment-ledger.md`

- **Run IDs per arm**: "<the runs with a landed repetition; for a slug
  with measured lanes, the runs that count and the runs holding a
  set-aside job beside landed repetitions, as ci-experiment:runs lists
  them>".
- **Re-runs**: "<for each repetition set aside and re-run: arm, failed
  repetition, failed run and job, each failing task with its failing test,
  the re-run's repetition and run, and the job IDs given to
  measure:compare-ci's --set-aside, or none when its run was not given; or
  none>".
- The introduction keeps "used in no figure the harness or
  `measure:compare-ci` reports" and its pointer to **Failed
  repetitions**.

### Success Criteria:

#### Automated Verification:

- [x] The new and updated tests fail first, then pass.
- [x] `mise run test:unit:tasks --filter "compare_ci or comparing_ci or
  set_aside or test_commands or experiment_ledger or measure"` passes;
  every existing golden unchanged.
- [x] `mise run check` exits 0.
- [x] The bare `mise run` exits 0.

#### Manual Verification:

- [x] `mise run measure:compare-ci -- --help` lists `--set-aside` with
  its help text.
- [x] On saved copies (`--offline`), naming a job ID of no given run
  refuses with exit 1 naming the ID and every run.
- [x] `mise run ci-experiment:runs -- --slug <a slug with measured lanes>`
  prints as before when no run holds a set-aside job.
- [x] **Comparing runs**, **Failed repetitions**, the `ci-experiment:runs`
  description and the ledger template read as one rule.

#### Deviations in implementation:

- `test_a_set_aside_job_is_left_out_of_the_comparison` is parametrised
  over `pooled_stratum`, so it is also the pooled test the plan names
  `test_a_set_aside_job_is_left_out_of_a_pooled_comparison`.
- The golden's arms each hold a second, top-up run, so the fast class is
  judged (6 baseline repetitions with the flag, 7 without, 7 candidate).
  The contrast test pins repetition 2's lane-did-not-finish line in full
  and reads the spread's values from the JSON.
- The `ci-experiment:runs` label is wrapped to 80 columns, so D10's
  anchor follows the line that now holds it.
- The `ci-experiment:runs` manual check ran against
  `release-guard-canary-macos-3`, whose runs hold no set-aside job (no
  slug yet does). It exited 0 and printed each attempt, 5 landed
  repetitions an arm, the runs that count and `set-aside jobs: none` for
  each arm, with no holding line: the label, the only text changed, is
  printed only for an arm holding such a run. The offline checks used the
  committed `main` and `pull-request` fixture copies; setting aside their
  `Assemble vendored runtime` job moved its entry from the speed reason to
  the set-aside reason and lowered the too-few-runs count by one.
- After PR review 1: the README's test-count-guard sentences are split
  apart and its refusal sentence also names text that is not a bare job
  ID; **Comparing runs** says a reader of comparison document version 2
  accepts a left-out reason or key it does not know; the ledger's
  **Re-runs** field reads "(none when its run was not given)"; a set-aside
  entry is built through `Gathering.leave_out`, which takes an optional
  `job_id`.

---

## Testing Strategy

### Unit Tests:

- Domain value: holding by ID (a same-named job in another run is not
  held), refusal of malformed text (before any run is read), of every
  unknown ID together, of repeated IDs, and acceptance of other-OS and
  gate jobs.
- Comparison, through the `compare` fixture so each case covers per-class
  and pooled where they agree: figures, per-repetition and summed lane
  counts, lane jobs, speed classes, the too-few-runs counts and
  recalibration, precedence over stratum, speed and CPU-count reasons
  (inside the critical path too), critical paths through a job of either
  OS, failing tasks with and without `--qualifying-only`, other-OS and
  gate jobs, a task figure whose only jobs are set aside.
- Every behavioural test states the outcome without the flag too and
  asserts the exact `left_out` tuple, so it cannot pass if the flag does
  nothing.
- Document and report: the `job_id` key and the line's job ID only on
  set-aside entries, enforced by a validator.

### Integration Tests:

- Task level: `TestCompareCiTask` with the `records` stub, per class and
  pooled, and the refusals.
- Goldens: every existing pair unchanged; `set-aside-ubuntu` pins the
  report and the document, and a contrast pins what the flag changes.
- `ci-experiment:runs` label and the ledger template tests.

### Manual Testing Steps:

1. `mise run measure:compare-ci -- --help`: `--set-aside` is listed.
2. Run an offline comparison on saved copies with and without a
   `--set-aside` naming one of their jobs and compare the left-out
   sections.
3. Read the rewritten README sections and ledger template together.

## Performance Considerations

One set lookup per job at admission, per path job, per lane-job and per
failing-task check; negligible.

## Migration Notes

None. The document stays at version 2 and gains a key, and a reason
value, only on set-aside entries. Ledger entries already recorded keep
their wording.

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Set-aside jobs are left out at admission and at each raw-record reader, through `Gathering`

- **Decided in**: plan; plan review 1
- **Status**: active
- **Alternatives**: drop the jobs from each record before comparing; pass
  the set-aside jobs to each reader separately
- **Why**: one check at `_admitted` keeps the job out of every consumer
  of admitted jobs and gives it one entry; dropping it from the record
  would silently admit a critical path through it and list nothing.
  Holding it on `Gathering` gives every reader one channel.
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
  of it; a job of another OS is outside the stratum as today. A path
  through a set-aside job is left out for it before its CPU counts are
  asked.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `def _admitted(`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_set_aside_job_takes_precedence_over_its_cpu_count`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_set_aside_job_takes_precedence_over_its_speed`

### D4: Only a set-aside entry carries a job ID, within document version 2

- **Decided in**: plan; plan review 1
- **Status**: active
- **Alternatives**: a `job_id` on every job entry (changes every
  document); the ID inside the job name (overloads a field); a new
  document version
- **Why**: requirement 5 names the job ID; requirement 9 keeps every
  document without the flag byte for byte; requirement 8 keeps version 2.
  A key omitted when absent meets all three, and a validator ties it to
  the set-aside reason so no other entry can gain it.
- **Cost**: unlike `not_reported` and `speed`, the key is absent rather
  than null on other entries; the README says so. A version-2 reader with
  a closed reason list or key set rejects a document made with
  `--set-aside`.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` — `def _a_job_id_names_a_set_aside_job(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_no_other_entry_carries_a_job_id_key`

### D5: A set-aside job in a run `--qualifying-only` leaves out is still listed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the run's entry cover it
- **Why**: requirement 5 lists each set-aside job of the stratum's OS;
  the run's entry says why the run is left out, not that the job was set
  aside. Gates are never listed, as in a compared run.
- **Cost**: such a run has one entry more per set-aside job.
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

### D7: Whether a figure under test exists is judged as today

- **Decided in**: plan; plan review 1
- **Status**: active
- **Alternatives**: skip set-aside jobs in `figures_under_test_present`
- **Why**: the check only decides whether the figure exists. A `job:`
  figure whose only jobs are set aside stays present (it reads every job)
  and shows as no run in any class; a `task:` figure follows admitted
  jobs, so one whose only jobs are set aside is refused as
  unknown, exactly as when the stratum leaves those jobs out.
- **Cost**: the two kinds of figure differ, as they do today.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` — `def figures_under_test_present(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_task_figure_whose_only_jobs_are_set_aside_is_unknown`

### D8: Job IDs are parsed before any run is read, and checked once before comparing

- **Decided in**: plan; plan review 1
- **Status**: active
- **Alternatives**: parse inside the domain value; check inside each
  comparison, as repeated runs are
- **Why**: the domain value takes job IDs, not text, so `job_ids_from`
  parses the flag's text first and refuses malformed text before any
  request, with advice that fits it; one value built from every run given
  then serves both comparisons, naming every unknown ID at once.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/set_aside.py` — `def named(`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_set_aside.py::test_job_ids_of_no_given_run_are_refused_together_naming_every_run`
  - `tests/unit/tasks/test_measure.py::TestCompareCiTask::test_set_aside_text_that_is_not_a_job_id_exits_one_before_reading_runs`

### D9: A summed lane counts the run's other jobs

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the run gives no count
- **Why**: requirement 2: the set-aside job does not stop its run giving
  a count. If the job ran tests of the lane, the run's count is lower,
  and the guard judges it as any other count; the README says so.
- **Cost**: a set-aside job that ran a summed lane can lower its run's
  count.
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `def lane_count(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_run_sums_a_lane_over_its_jobs_not_set_aside`

### D10: A run holding a set-aside job is given with the job IDs listed beside it

- **Decided in**: plan; plan review 1
- **Status**: active; supersedes PP-1083 D4 and D19
- **Alternatives**: list such runs among the runs that count; tell the
  agent to pass the arm's whole set-aside list
- **Why**: keeping them apart shows which runs need `--set-aside`, and
  "runs that count" keeps the README's meaning. The arm's list also names
  jobs of runs not given, which the flag refuses.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/failed_repetitions.py` — `"measure:compare-ci with --set-aside for each job listed "`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_run_holding_a_set_aside_apart_from_those_that_count`

### D11: The flag and every text that tells an agent to use it land in one phase

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**: the README, label and ledger in a phase of their own
- **Why**: between two such phases the README would document the flag in
  one section and say a run holding a set-aside job is not compared in
  another.
- **Cost**: Phase 2 is larger.
- **Enforced at**: this plan's phasing
- **Pinned by**: `tests/unit/tasks/test_measure.py::test_a_run_holding_a_set_aside_job_is_given_with_it`

### D12: A set-aside job still shows which jobs run a lane

- **Decided in**: plan review 1, pass 2
- **Status**: active
- **Alternatives**: leave set-aside jobs out of `FiguresSeen`'s lane jobs
- **Why**: that a job of a given name runs a lane is a fact about the
  workflow, not one of the set-aside job's figures; it lets the veto stop
  another run, whose job of that name the stratum left out, from giving
  an undercount. Only the set-aside job's own run is not stopped.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `def lane_count(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSetAsideJobs::test_a_set_aside_job_still_shows_which_jobs_run_a_lane`

## References

- Work item: `meta/work/PP-1085-leave-set-aside-repetition-jobs-out-of-measure-compare-ci.md`
- Work item review: `meta/reviews/work/PP-1085-leave-set-aside-repetition-jobs-out-of-measure-compare-ci-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-28-PP-1085-leaving-set-aside-jobs-out-of-measure-compare-ci.md`
- Related plan: `meta/plans/2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane.md` (D4, D19, D35)
- Related work item: `meta/work/PP-1083-re-run-once-a-repetition-that-failed-only-outside-the.md` (requirement 6)
- Measurement ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Harness docs: `tasks/README.md`, **Comparing runs** and **Failed repetitions**
