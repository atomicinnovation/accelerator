---
type: "plan"
id: "2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"
title: "Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan"
date: "2026-12-23T02:27:33+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1063"
parent: "work-item:PP-1063"
derived_from: ["codebase-research:2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class"]
relates_to: ["work-item:PP-1043", "work-item:PP-1015", "work-item:PP-1020", "work-item:PP-1045", "work-item:PP-1050", "work-item:PP-1014", "plan:2026-12-20-PP-1045-ci-cpu-count-and-test-identities", "plan:2026-12-20-PP-1020-build-the-ci-timing-tool", "plan:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"]
tags: ["build-system", "ci", "measurement", "experiments"]
revision: "14d935d9c31978583808014e667fd818363bd2df"
repository: "accelerator"
last_updated: "2026-12-24T00:16:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan

## Overview

E1 showed that GitHub's ubuntu runners, all reporting 4 CPUs, fall into two
speed groups about 25% apart, and that a comparison of 10 runs per arm can be
decided by which arm drew more slow runners. This plan gives every measured
job a short, deterministic runner-speed probe, records its figures, calibrates
speed classes for the ubuntu stratum from an A/A calibration experiment, and
then has `measure:compare-ci` judge the arms within each class, and
`ci-experiment:push` top up a class too thin to judge.

The calibration's outcome decides how much is built. Phases 1 to 5 are built
whatever it is. Phases 6 and 7 are built only when the calibration holds or
observes one group. If it fails, the item closes after Phase 5, on the
failure path the work item names.

Phases:

1. The runner-speed probe task (`host:runner-speed`).
2. Record the probe and keep it out of the judged timings (record version 2).
3. Run the probe in every measured job and require it of experiments.
4. Compute a calibration (`measure:calibrate-speed` and the calibration file).
5. Calibrate the ubuntu stratum and check the probe on macOS (live).
6. Judge the arms within speed classes (comparison document version 2).
7. Top up a thin class (starts only after PP-1062 merges).

## Current State Analysis

The research (`meta/research/codebase/2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class.md`)
covers the code in detail. In short:

- **CPU-count step pattern.** `host:cpu-counts` (`tasks/host.py:22-37`,
  `mise.toml:947-949`) has no `depends`, and runs on the `build` dependency
  group that mise's postinstall installs (invoke, psutil). Its contract line
  is defined once in `tasks/shared/ci_log_contract.py:3-4`, and read by
  `tasks/shared/ci_timing/cpu_count.py`.
- **Generator.** It copies the job under test's steps from `main.yml`, and
  refuses a job without the CPU-count step straight after
  `jdx/mise-action` (`tasks/ci_experiment/generator.py:21, 75-81, 155-174`).
  It inserts nothing.
- **Workflow invariant.** It is test-only
  (`tests/unit/tasks/cpu_count_report_rules.py`,
  `tests/unit/tasks/test_cpu_count_report_workflow.py`). It applies to
  `main.yml` and to every workflow a `ci-experiment/**` push runs, and
  `test_generator.py:459-501` applies it to every generated workflow.
- **CPU-count step in `main.yml`.** Eighteen jobs run
  `mise run host:cpu-counts` (the research's table). Three more,
  `ci-passed`, `approve-release` and `deploy-docs`, report in the `getconf`
  shell form, without mise.
- **The record.** `CiRunRecord.schema_version` is `Literal[1]`
  (`record.py:311`). `JobRecord` has required `cpu_count` and `rust_cache`
  readings. `parse_record` has no production caller, and every reader
  rebuilds the record from the saved copy (`tasks/README.md:1052-1057`).
- **Execution time.** A job's execution time and the critical path's job
  execution both run from the job's API `started_at` to `completed_at`
  (`reading.py:187-189`, `job_graph.py:51-55`). Nothing subtracts a step.
  Every coloured mise `[task]` transcript, in any step, becomes a
  `TaskRecord` (`task_records.py:43-60`), and then a task figure.
- **`compare_arms`** (`comparison.py:778-837`):
  - It admits a job by `Stratum.reason_to_leave_out`.
  - It decides `TOO_FEW_RUNS` before a failed task can reject
    (`:817-821`).
  - It judges the lane test count only as a `LaneFigure` with at least 5
    values (`:666-688`).
  - Its document is `ArmComparison.schema_version: Literal[1]`.
- **The baseline inventory** uses `Stratum` and `set_figures`
  (`tasks/shared/baseline_inventory/figures.py:52-56, 173`). Its JSON schema
  holds no left-out reason. Its format digests
  (`tests/unit/tasks/fixtures/baseline-inventory/format-digests.toml`) hang
  on `BaselineInventory.model_json_schema()` and on the index probe's
  rendering.
- **`ci-experiment:push`** counts landed repetitions per arm against
  `--repetitions` (`push.py:59, 68`; `history.py:129-143`). It waits for
  runs to complete only for macOS (`push.py:341-350`), and has no cap.
  PP-1062 (`workspaces/harness-landed`; Phase 1 implemented, Phases 2 and 3
  not yet) gives each repetition number a `RepetitionOutcome`, and in its
  Phase 2 the settled and landed counts per repetition.
- **E1's ubuntu draw.** It is 20 warm repetitions, split by the 10% rule
  into fast 9 (6 baseline, 3 candidate) and slow 11 (4 baseline,
  7 candidate). The repetitions carry no probe, so they serve as fixture
  figures only.

## Desired End State

When all seven phases are done (calibration holds or one group observed):

- Every measured `main.yml` job and every experiment repetition job runs
  `mise run host:runner-speed` straight after `mise run host:cpu-counts`. The
  generator refuses a job under test without it, and the workflow invariant
  pins it.
- The probe prints one contract line with each part's figure, its lowest and
  highest repeat, and the pinned checksum. It never fails its step on a
  healthy runner.
- The CI run record is at schema version 2, and each job carries a
  `runner_speed` reading. The probe step's duration is out of the job's
  execution time and out of the critical path, and the probe yields no task
  figure.
- `mise run measure:calibrate-speed` computes a calibration from an A/A
  experiment's saved records, reports the result, and with `--write` writes
  the stratum's entry in `tasks/shared/ci_timing/runner_speed_calibration.toml`.
  The ubuntu entry is committed, with its ledger entry.
- `measure:compare-ci`:
  - places each job in a speed class and judges each class on its own;
  - reports thin classes with the runs each arm needs;
  - applies the failed-task and lane test-count guards over the whole
    stratum;
  - writes comparison document version 2;
  - keeps today's pooled rule only behind the explicit `--pooled-stratum`
    flag, whose report and document say the comparison was pooled across
    speed classes (decision 27).
- `ci-experiment:push` waits for pending repetitions. It then tops up the
  class with the smallest summed shortfall, up to a cap of three times the
  target per arm.
- `tasks/README.md` documents all of it, and PP-1014's "Stratification" and
  "Decision rule" bullets agree with it.
- `mise run` exits 0.

On a failed calibration, the end state is Phases 1 to 4 merged, with
`measure:calibrate-speed` reporting "fails" and writing nothing. The ledger
records the failure and why it failed, and a follow-up work item under
PP-1014 owns a working probe.

### Key Discoveries:

- The generator inherits steps from `main.yml`, so adding the probe step
  there carries it into every experiment. Only the refusal rule changes
  (`generator.py:166-174`).
- Because the probe is a `mise run` task, the CPU-count rule
  (`cpu_count_report_rules.py:39-45`) already forces it after the CPU
  report.
- `ci_timing` may import only `tasks/shared` (D99, `test_imports.py`), and
  `host:cpu-counts` needs only the build group. So the workload and its
  pinned checksum are split by role: the contract (parts and checksum) in
  `tasks/shared/ci_log_contract.py`, which the reader imports, and the
  workload in `tasks/shared/runner_speed_probe.py` (stdlib and psutil),
  which `tasks/host.py` imports (decision 8).
- `set_figures` (the baseline inventory's path) must stay stratum-wide.
  Speed placement therefore sits in `compare_arms` only, not in
  `Stratum.reason_to_leave_out`, which also keeps the lane rule
  (`comparison.py:487-496`) and the inventory unaffected.
- `ApiJob.steps` carry step names. The workflow maps a name to its command
  (`workflow.py:209-225`), so the probe step is found by its command, as the
  generator finds it.
- `tomlkit` is already a dependency (`pyproject.toml:19`), so it can write
  the calibration file. Figures are stored as decimal strings, so that
  `Fraction` comparisons ("exactly twice the guard band") reproduce.
- The harness has no refusal for identical arms. An A/A experiment is
  `--base X --candidate X`, and a test pins that it is accepted.

## What We're NOT Doing

- No probe in the three shell-form jobs (`ci-passed`, `approve-release`,
  `deploy-docs`) and none in the experiment gate job.
- No upgrade of a saved `record.json` in `parse_record` (decision 2).
- No change to `host:cpu-counts`'s task figure, which is recorded today. Only
  the probe is kept out of task figures.
- No calibration of macOS strata; they stay one class. No calibration of
  `ubuntu-24.04`, `ubuntu-24.04-arm` or `macos-15-intel` labels; jobs on
  those labels in a stratum calibrated on `ubuntu-latest` are left out as
  uncalibrated (`RUNNER_LABEL_NOT_CALIBRATED`), without asking for
  recalibration.
- No speed classes in the baseline inventory, `measure:check-coverage` or
  `measure:check-ci-accuracy`.
- No pooled default for `measure:compare-ci` once Phase 6 merges, and no
  pooled mode but the explicit `--pooled-stratum` flag kept for PP-1017
  (decision 27).
- No hardware or region detection from the runner's "Set up job" log; at most
  it is recorded as corroboration in the ledger.
- No change to PP-1062's outcome rules; Phase 7 only reads them.

## Implementation Approach

Strict red-green-refactor in every phase: each change below starts from the
failing test that demands it. The domain vocabulary follows the work item
throughout: *probe*, *part*, *figure*, *repeat*, *checksum*, *speed group*,
*speed class*, *observed span*, *class span*, *guard band*, *classifying
part*, *warm/cold*, *placed/unclassified/uncalibrated*, *too thin*,
*shortfall*, *cap*. No code comment cites a work item, ADR or phase.

Phases 1 to 3 are the "probe and record" increment the work item asks to
merge early, so that probe-bearing `main.yml` runs build up. They are
ordered so that each phase is safe to merge alone:

- the probe task exists before any workflow runs it;
- the record keeps the probe out of figures before `main.yml` runs it.

Phase 4 has no live dependency. Phase 5 is live and needs Phases 1 to 3 on
`main`, because the harness's trust boundary refuses an attempt whose
`tasks/ci_experiment/` differs from its base. Phase 6 may be developed
alongside Phase 5, but merges only once Phase 5's outcome is "holds" or "one
group observed". Phase 7 starts only after PP-1062 merges.

## Planning Decisions

1. **Which jobs run the probe (coordinator).** Exactly the `main.yml` jobs
   that run `mise run host:cpu-counts`, 18 today. The generator carries the
   step into experiments. The invariant is shaped to match: every job of a
   held workflow with a `mise run host:cpu-counts` step has the probe as its
   very next step. The shell-form jobs run no probe. The work item is
   amended.
2. **Older records (coordinator).** Records are always rebuilt from saved
   copies. A copy saved before the probe rebuilds at version 2, with every
   job's speed not reported. `parse_record` gains no upgrade path. It
   accepts version 2 only, and its refusal test now covers versions 1 and 3.
   The README states the CI record's version rule (a shape change bumps the
   version, with no upgrade, because the record is never an input). The
   criterion is reworded in the work item.
3. **Execution time (coordinator).** Today's definition stays: the job's API
   start to its completion, less the probe step's duration. The critical
   path's job execution changes the same way. A probe step that did not run,
   or has no timestamps, subtracts nothing. The criterion is pinned in the
   work item.
4. **Calibration arms (coordinator).** Calibration runs as an A/A
   experiment, with two identical arms on the existing harness
   (`--base X --candidate X`). `calibrate-speed` pools both arms'
   repetitions. The work item is amended.
5. **Probe safety on `main` (coordinator).** The probe step never fails a
   job on a healthy runner. The task wraps the workload, and on any error
   prints `runner speed: not measured (<why>)` and exits 0. The reader
   records speed not reported with the reason `PROBE_DID_NOT_MEASURE`,
   keeping the probe's `<why>` (decision D33 superseded the original
   reading of the line as `NO_RUNNER_SPEED_LINE`). The step stays unconditional, with no `continue-on-error`,
   matching the CPU-count step (PP-1045 D4), so the generator and the
   invariant need one form. PP-1050's qualification reads job conclusions,
   so it is unaffected. Such a job is left out of comparisons as speed not
   reported. Tests:
   - a failing workload exits 0 with no contract line;
   - a fixture job with that line reads as speed not reported;
   - a fixture `main` run with it qualifies.
6. **Lane test-count guard (coordinator).** It is judged over the whole
   stratum, whatever the speed class. It uses the stratum's admission only
   (`Stratum.reason_to_leave_out`: completion and CPU count), never a speed
   reason. So a run whose lane-running job is unclassified, uncalibrated or
   speed not reported still gives its count. Lanes leave the per-class
   figures. The guard judges a lane once the baseline has at least one
   count for it, with no 5-run minimum, because the verdict order puts
   rejection before "too few runs":
   - a candidate count below the baseline's lowest is a regression;
   - a lane no candidate run ran is "absent from the candidate".

   Tests pin both "a speed-left-out run still counts toward the guard" and
   "the guard rejects with fewer than 5 runs".
7. **Sequencing with PP-1062 (coordinator).** Only Phase 7 reads PP-1062's
   per-repetition outcomes (its Phase 2), and it starts only after PP-1062
   merges. Phases 1 to 6 proceed independently. Harness and generator
   changes merge to `main` before a live experiment uses them.
8. **Where the probe's parts live (planner).** Three modules, named by
   role:
   - `tasks/shared/ci_log_contract.py`, the existing contract seam, holds
     what a reader needs: `ProbePart`, `PINNED_CHECKSUM`, the label, the
     line pattern, the probe task name and the probe command.
   - `tasks/shared/runner_speed_probe.py` holds the workload:
     `SHIPPED_WORKLOAD`, the repeat counts, the unit, the measuring,
     `workload_checksum` and `probe_line`. It uses the stdlib and psutil
     only, the packages of the build group, so `host:runner-speed` needs no
     `depends`. `tasks/host.py` imports the names it needs, never the
     module.
   - `tasks/shared/ci_timing/runner_speed_line.py` holds the reader,
     `runner_speed_reading(lines)`. It imports only the contract.

   A test pins `workload_checksum(SHIPPED_WORKLOAD) == PINNED_CHECKSUM`.
   The generator mirrors the command as `PROBE_RUNNER_SPEED`, as it mirrors
   `REPORT_CPU_COUNTS`, and a test pins that the two agree.
9. **The three parts are named from the start (planner).**
   `ProbePart(StrEnum)` has `ALL_CORE = "all-core"`,
   `SINGLE_CORE = "single-core"` and `MEMORY = "memory"`, and
   `SHIPPED_WORKLOAD = (ProbePart.ALL_CORE,)`. Growing the workload to three
   parts then changes the checksum and the workload, but not the record's
   shape, so it needs no second version bump.
10. **The all-core part's work is per CPU (planner).** Each of the
    `psutil.cpu_count()` worker processes runs the same fixed unit (iterated
    SHA-256 from a fixed seed). A repeat's time is the wall time for all of
    them.
    - The unit's round count is an argument of the worker function, with
      `UNIT_ROUNDS` as its default, so tests pass a reduced count that
      spawned workers see. The worker pool is injected (`pool_factory`).
      The default, `WorkerPool`, wraps a `multiprocessing` spawn-context
      `Pool` sized by the logical CPU count, because a `Pool` can be
      terminated and a `ProcessPoolExecutor` cannot.
    - The checksum covers each part's name, whether it runs on every CPU
      or on one, and its unit digest, and every worker's
      digest must agree with the parent's. The line carries the checksum of
      the digests the run produced, so it equals `PINNED_CHECKSUM` on every
      runner whatever its CPU count, and the reader's comparison is real. A
      disagreement is a workload error (decision 5).
    - One warm-up repeat is discarded; then `REPEATS = 5`. Phase 1 first
      tuned the one unit to about 0.5 s a repeat on this machine; each
      part's unit is now sized against the 20 s ubuntu budget (D43, D44).
11. **Contract line format (planner).** One line:

    `runner speed: all-core 1.2345 s (lowest 1.2001 s, highest 1.3002 s); checksum 9f86d081884c7d65`

    Further parts repeat the `<part> <figure> s (lowest …, highest …)`
    group, separated by `; `, in workload order, before the checksum. The
    pattern accepts only `ProbePart` names, so a line naming another part
    does not match. The first matching line in a log is read. Figures are
    printed to 4 decimal places, and the record stores them as floats that
    round-trip through `str`. Every figure is converted with `exactly()`
    before any grouping, guard-band, separation or placement arithmetic.
12. **The probe's time and task figure (planner).** `task_records` drops
    transcripts named `host:runner-speed` only. One domain function,
    `probe_step_seconds(api_job, workflow_job)` in
    `tasks/shared/ci_timing/probe_step.py`, sums the execution of the steps
    whose mapped command is `mise run host:runner-speed`, counting 0 for a
    step that was skipped or has no timestamps. `reading.py` and
    `job_graph.py` both call it. The step stays in `JobRecord.steps`.
13. **Record shape (planner).** The job record gains one reading:

    ```python
    class ProbePartFigure(RecordModel):
        part: ProbePart
        figure_seconds: float
        lowest_seconds: float
        highest_seconds: float

    class RunnerSpeed(RecordModel):
        parts: tuple[ProbePartFigure, ...]
    ```

    `JobRecord.runner_speed: Reading[RunnerSpeed]` is required, beside
    `cpu_count`. The checksum is validated on reading, never stored.
    `NotReportedReason` gains, in Phase 2 and nowhere later:
    - `NO_RUNNER_SPEED_LINE` ("the job's log has no runner speed line");
    - `RUNNER_SPEED_CHECKSUM_DIFFERS` ("the runner speed line's checksum
      differs from the probe's pinned checksum").

    Reasons that come from comparing a reading with a calibration are not
    record reasons; they are speed placement reasons (decision 20).
14. **Warmth (planner).** A repetition is warm when its `rust_cache` is
    `Reported` and every restore has `full_match`. A `NotReported` cache
    reading is cold, because the record cannot vouch for it.
15. **Calibration input (planner).** `calibrate-speed` reads the
    repetition jobs of the stratum from the experiment's runs.
    - **Which runs.** `--experiment` names the slug. The experiment is
      resolved by the harness's own read side, in a new
      `tasks/ci_experiment/calibration_runs.py`:
      `calibration_runs(slug, attempt_branches, run_tracker) ->
      CalibrationRuns` takes the two narrow ports `runs_with` takes. It
      reads the slug's attempts through `AttemptBranches.history` and each
      `PushedAttempt.record` (the harness's trailer parsing), and the
      attempts' settled runs through the `RunTracker`, as
      `ci-experiment:runs` does. The same module offers
      `live_calibration_ports()`, extracted from `_live_ports`, which
      `_live_ports` then uses too, so the task never reaches
      `commands.py`. It refuses with `NotAnAaExperimentError`
      unless every attempt's baseline and candidate are the same commit.
      `CalibrationRuns` is plain data: the run references, each run's arm
      and the arms' landed counts as the harness counts them.
    - `tasks/measure.py`, the task shell, calls it and passes that data to
      the pure core in `speed_calibration.py`, which imports nothing from
      `ci_experiment`. This adds one edge, `tasks/measure.py` →
      `tasks.ci_experiment.calibration_runs`, which an import test pins;
      `ci_timing` still imports only `tasks/shared`.
    - Without `--run`, every settled run of the slug is read, and the
      report lists them. `--run` narrows the set, and a run that is not
      the slug's is refused with `RunNotInExperimentError`. With
      `--offline`, `--run` is required (`RunsRequiredOfflineError`), the
      attempts are read through a new non-fetching history read,
      `AttemptBranches.local_history`, and no run standings exist, so the
      arms' landed counts are unknown: a too-few-warm-yet result then
      prints no push command, and says to calibrate online for one.
    - **Which repetitions are considered.** Only repetition jobs that ran
      are considered. Jobs that did not run are listed apart and take no
      place. The considered jobs are ordered by repetition number, then
      baseline before candidate, and the first
      `MAXIMUM_CALIBRATION_REPETITIONS = 40` are taken. Later ones are
      listed as ignored.
    - **Usable and warm.** A considered repetition with no probe line, or
      no release-guard figure, is unusable: it is listed, takes no part,
      and still counts toward the 40. A usable repetition is warm or cold
      (decision 14). The cold count is the usable repetitions that are not
      warm.
    - The grouping figure is the `test:integration:release-guard` task's
      `Finished in` time, a named constant `SPEED_GROUPING_TASK`. All usable
      repetitions must share one runner label set, or the task refuses.
16. **Results of a calibration (planner).** Every result carries one
    `CalibrationSelection`: the considered, unusable, ignored and
    did-not-run repetitions and the cold count. `calibrate` returns one of
    five result types, each holding only what it means:
    - `Holds(selection, separations, classifying_part, why, classes)`;
    - `OneGroupObserved(selection, classes)`, whose classifying part is
      all-core;
    - `Fails(selection, separations)`;
    - `TooFewWarmYet(selection, warm_needed, repetitions_to_ask_for)`;
    - `TooCold(selection)`.

    `CalibrationOutcome` (`HOLDS`, `ONE_GROUP_OBSERVED`, `FAILS`) names the
    first three in the file and the ledger. `entry_of(result, stratum) ->
    CalibrationEntry | None` yields an entry for `Holds`, and for
    `OneGroupObserved` outside macOS, and `write_calibration_entry` accepts
    only a `CalibrationEntry`, so nothing else can be written.

    With `warm` warm among `considered`, the warm still needed is
    `20 - warm`, and the places left are `40 - considered`:
    - fewer places left than warm needed is `TooCold`, at once;
    - otherwise, below 20 warm, it is `TooFewWarmYet`. Its
      `repetitions_to_ask_for` is a total target per arm: the larger arm's
      landed count, as the harness counts it, plus half the warm needed,
      rounded up. It always exceeds what has landed, so the push it prints
      always pushes, even while the harness counts did-not-run repetitions
      as landed. The report prints it as a short-form
      `ci-experiment:push` command;
    - 40 considered with fewer than 20 warm is `TooCold`.

    `TooFewWarmYet` writes nothing and is no attempt. `TooCold` writes
    nothing, and is the only result Phase 5's too-cold rule counts.
17. **Separation (planner).** Groups come from the release-guard figures
    (the 10% rule). A part separates when, with the groups ordered by that
    part's figures, the order matches the release-guard order and every
    adjacent gap is `Separated` with `gap > 2 * guard_band`. With a guard
    band of 0, the figures must not interleave and the gap must be
    positive; the multiple then counts as unbounded, and ties between
    unbounded multiples go to the all-core part. A part whose group order
    differs from the release-guard order does not separate, so no two class
    spans can intersect. Among parts with equal multiples, the earlier in
    `ProbePart` order classifies, which puts all-core first.
18. **Class names (planner).** Classes are ordered fastest first (lowest
    classifying figure).
    - One class is `one group`, and two are `fast` and `slow`.
    - Three or more are `fast`, `middle 1`, …, `slow`.
    - An uncalibrated stratum's single class is `every runner
      (uncalibrated)`.

    The names are written to the calibration file and printed as they are.
19. **Calibration file format (planner).** The file is
    `tasks/shared/ci_timing/runner_speed_calibration.toml`, loaded and
    written by `tasks/shared/ci_timing/calibration_file.py`. It has
    `format_version = 1`, and one `[[stratum]]` table per calibrated
    stratum. Each table holds:
    - `os`, and `cpus` for macOS only;
    - `runner_label`, `probe_checksum`, `outcome`, `classifying_part` and
      `why_this_part`;
    - `guard_band_seconds`, `grouping_task`, `experiment` and `runs`;
    - `[[stratum.class]]` tables, each with `name`,
      `observed_lowest_seconds`, `observed_highest_seconds`,
      `lowest_seconds` and `highest_seconds` (the class span).

    Seconds are decimal strings. The loader follows `load_reference_figures`
    (`accuracy.py:601-625`): named refusals, unknown keys refused, duplicate
    strata refused, and any `format_version` but 1 refused. A change to the
    file's shape bumps `format_version`, and the loader reads one version
    only, because the file is regenerated, never upgraded. `tomlkit` writes
    the file, replacing only the stratum's own table. The comparison
    document names the file's path and sha256, as it names the failure
    signatures (`failures.py:138-170`).
20. **Placement (planner).** `tasks/shared/ci_timing/speed_classes.py` owns
    the applied calibration. `CalibratedClassification` is built from a file
    entry and has `place(job) -> Placed | LeftOutForSpeed`. For a job in a
    calibrated stratum, the first rule that holds decides, with a
    `SpeedLeftOutReason`:
    1. Speed not reported → `SPEED_NOT_REPORTED`, with the record's reason.
    2. The entry's `probe_checksum` is not `PINNED_CHECKSUM` →
       `CALIBRATED_ON_ANOTHER_PROBE`, which sets `recalibration_needed`.
    3. `runner_labels != (runner_label,)` → `RUNNER_LABEL_NOT_CALIBRATED`,
       which does not set `recalibration_needed`.
    4. Figure within a class span (closed interval, exact arithmetic) →
       placed.
    5. Figure between two adjacent class spans → `UNCLASSIFIED`.
    6. Otherwise → `BEYOND_CLASS_SPANS`, which sets `recalibration_needed`.

    Rules 2, 3 and 6 are the work item's "uncalibrated", named apart so
    that only the cases a recalibration would cure ask for one. A reported
    reading whose checksum matches an entry's always holds the entry's
    classifying part, because the checksum fixes the parts, so no rule for
    a missing part is needed.

    `UncalibratedClassification.place` places a reported speed in `every
    runner (uncalibrated)`, and an unreported one is `SPEED_NOT_REPORTED`.
    `classification_for(stratum, calibration_file)` returns the stratum's
    `CalibratedClassification`, or an `UncalibratedClassification`. In the
    comparison, a job left out for speed has the reason
    `LEFT_OUT_FOR_SPEED` and carries its `SpeedLeftOut`, so the placement
    vocabulary is defined once. A left-out line for `UNCLASSIFIED` or
    `BEYOND_CLASS_SPANS` shows the classifying figure and the nearest class
    spans.
21. **Critical paths by class (planner).** A run's critical path is judged in
    a class when every path job is placed in a class of its own stratum,
    those of the stratum in that same class, and the path jobs of each
    other stratum fall in one class of it across every path of the class in
    both arms (D77). A path job left out for speed leaves the path out with
    that reason, path jobs in two classes of a stratum leave it out as
    `PATH_SPANS_SPEED_CLASSES`, and a class whose paths cross another
    stratum's classes leaves them all out as
    `PATH_CROSSES_ANOTHER_STRATUMS_SPEED_CLASSES`. Critical paths are judged
    only in macOS strata (D60), which this item leaves as one class.
22. **Class verdicts (planner).** `ClassVerdict` has the members
    `TOO_THIN = "too thin"`, `REJECTED`, `ACCEPTED` and `WITHIN_NOISE`,
    kept apart from `Verdict` because a class is "too thin" while a
    comparison has "too few runs". One function, `_overall_verdict`, maps
    them. A class's runs per arm are the values of the figure under test
    placed in it. A class with no runs in either arm is not listed. Within
    a judged class, any other figure with fewer than 5 values in either arm
    is listed as not judged, as today.
23. **Top-up outcome when capped (planner).** `ClassesTooThin` is returned
    when some stratum's target is unmet and every arm with a positive
    shortfall in its class to top up has no room, whatever `--arm` names.
    When `--arm` names only arms with nothing to push while another arm
    could push, push reports `nothing to push for <arm>; the <other> arm
    can push <n>` and pushes nothing. `ClassesTooThin`
    prints `cap reached (<cap> per arm): the experiment cannot be judged at
    this target`, then each stratum's class counts per arm, then `record it
    as too few runs, or raise the cap with:` and a short-form push command
    whose `--repetitions` gives the arm with the largest shortfall room for
    it. It exits 0 like "nothing to push", because it is a final state, not
    a refusal to retry, but its line differs.
24. **Top-up reads records through a port (planner).** `ExperimentPorts`
    gains `repetition_speeds: RepetitionSpeeds`, which yields, per settled
    run, each repetition job's `(os label, repetition number) →
    JobRecord`. Its adapter, `tasks/ci_experiment/speed_records.py`, calls
    `record_for`, saving copies under the default root, with the default
    failure signatures, loaded in `_live_ports` as `compare-ci` loads them
    without `--signatures`; a malformed signatures file refuses the push
    with its named refusal. It is wired in
    `commands.py::_live_ports` with a `GhApiTransport` whose `run` reserves
    each request against the harness's `ApiRequestRecord`, so the hourly
    limit covers it and the transport's error mapping is reused. A saved
    copy of a settled run is never fetched again, in this push step or a
    later one, and every speed read of a step finishes before that step
    pushes.
25. **Experiment strata (planner).** `Stratum.of_runner_os(label)`, beside
    `Stratum` in the new `tasks/shared/ci_timing/stratum.py`, maps an OS
    label:
    - `ubuntu-*` → `Stratum(ubuntu)`;
    - `macos-*` other than intel → `Stratum(macos,
      cpus=QUALIFYING_MACOS_CPUS)`;
    - `macos-*-intel` → `Stratum(macos-intel)`.

    The harness and the comparison share it. The harness admits each
    repetition's job through `Stratum.reason_to_leave_out` (completion and
    CPU count), as `compare_arms` does, before placing it, so a macOS job
    on another CPU count lands in no class.
26. **Ubuntu waits too (planner).** Once Phase 7 merges, every push step
    waits for unsettled attempts before working out a push, as macOS pushes
    do today, and prints `waiting for <n> pending repetitions` while it
    does. `_awaited_before_macos_pushes` becomes `_awaited_before_pushing`.
    This is a behaviour change for ubuntu-only experiments, and is
    documented.
27. **PP-1017 stays judgeable by the pooled rule (coordinator).** PP-1017
    is the one improvement the epic exempts from the per-class rule, and it
    may be judged after Phase 6 merges. So `measure:compare-ci` keeps an
    explicit pooled mode, `--pooled-stratum`:
    - It applies today's pre-PP-1063 rule unchanged, over every admitted job
      of the stratum, whatever its runner speed reading. No job is left out
      for speed, and no calibration is read.
    - It is never the default. Without the flag, every comparison is judged
      within speed classes, and nothing falls back to pooling.
    - Its report opens with, and its verdict line carries, "pooled across
      speed classes": the verdict may have been decided by the runner draw.
      The document records `pooled_across_speed_classes: true`.
    - Its help and the README say it exists only for the exception the epic
      records for PP-1017, and that the ledger entry of any comparison made
      with it says it was pooled.

    Tests pin that the old rule's results are reproduced and that the
    warning is present (Phase 6).
28. **Alternation picks by actual push (planner).** `alternating_arm` picks,
    among the arms whose actual push `min(wanted, room)` is positive, the
    one with the larger push, with baseline on a tie, instead of the one
    with fewer landed repetitions. `room_under_cap(arm) = max(0,
    TOP_UP_CAP_MULTIPLE * target - landed)`, with `TOP_UP_CAP_MULTIPLE = 3`.
29. **The probe is time-bounded (planner).** The probe's measuring has an
    internal deadline, `PROBE_DEADLINE_SECONDS = 60`: one budget for the
    whole measurement, counted on a monotonic clock from the pool's
    creation, with each repeat's `AsyncResult.get(timeout=...)` given the
    time that remains. With pool start-up, it stays well inside the step's
    2 minutes, so a slow runner reaches `not measured`, not the step
    timeout. On expiry `WorkerPool` calls
    the pool's `terminate()` and then `join()`, which kill and reap every
    worker, and the task prints `runner speed: not measured (timed out after
    60 s)`, keeping decision 5's exit 0. As a backstop
    against a hang the task cannot catch, the step carries
    `timeout-minutes: 2`, so a hung probe cannot hold the release
    concurrency group for GitHub's 360-minute default. The one form the
    generator and the invariant require is therefore `name`, `run` and
    `timeout-minutes: 2`, unconditional and without `continue-on-error`.
30. **Experiments started before the probe (planner).** The generator reads
    the job under test from the arm's own `main.yml`, so a slug whose arms
    predate Phase 3 is refused on its next push. For a slug with pushed
    history, `RunnerSpeedNotProbedError`'s message says to finish the slug
    from a workspace at its base, whose generator does not require the
    probe, or to start a new slug. Its repetitions then read as speed not
    reported.
31. **An A/A experiment tops up by landed count (planner).** Every
    experiment whose baseline and candidate are the same commit, whether a
    calibration, a probe check or a noise check such as `aa-check-cli`,
    tops up by landed repetitions per arm against `--repetitions`, as
    today, places nothing, and prints `A/A experiment: counting landed
    repetitions, not speed classes`. An A/A experiment measures the runners
    themselves, so topping it up by the calibration it may be checking
    would presume its answer. The rule is chosen once per push as a target
    policy, `LandedCountTarget` or `SpeedClassTarget`, behind one interface
    that `_next_attempt` and the stopping checks call: `actual_push(arm)`
    (room included), `final_state() -> NothingToPush | ClassesTooThin |
    None`, `refusal() -> ExperimentRefusedError | None` and
    `progress_lines()`. `LandedCountTarget` has no cap beyond
    `--repetitions`, never returns `ClassesTooThin` and never refuses for
    placement; `SpeedClassTarget` implements decisions 23, 28 and 32. So
    `ClassCounts` never sees an A/A experiment, and push never branches on
    the policy's type. The README says so.
32. **Unplaceable repetitions stop the top-up (planner).** Before topping
    up, push refuses with `RepetitionsCannotBePlacedError` when an arm has
    at least `target` settled repetitions in a stratum and none of them is
    placed. The refusal names the commonest left-out reason and its remedy:
    - `CALIBRATED_ON_ANOTHER_PROBE` or `BEYOND_CLASS_SPANS`: recalibrate
      with `measure:calibrate-speed`;
    - `UNCLASSIFIED`: the runners fall between the class spans, so
      recalibrate if it persists;
    - `RUNNER_SPEED_CHECKSUM_DIFFERS`: the arms ran a different probe from
      this workspace's, so push from a workspace whose probe matches the
      arms', or start a new slug from a base that runs the current probe;
    - `NO_RUNNER_SPEED_LINE`: arms begun before the probe print no runner
      speed line, so finish the slug from a workspace at its base or start
      a new slug; if the arms do run the probe, look in a repetition job's
      log for why its probe step printed nothing;
    - `PROBE_DID_NOT_MEASURE`: the probe printed no figures, so look in a
      repetition job's log for `runner speed: not measured (...)` and fix
      the probe;
    - `RUNNER_LABEL_NOT_CALIBRATED`: that runner label is not calibrated,
      so start a new slug with `--os <the calibrated label>`.

    `measure:compare-ci`'s left-out line for `NO_RUNNER_SPEED_LINE` gives
    the same pointer to the job's log.

    Push also refuses with
    `RepetitionsNotLandingError` when an arm's last
    `MAXIMUM_ATTEMPTS_WITHOUT_LANDING = 3` attempts in one invocation landed
    nothing. Neither changes PP-1062's outcome rules; both only stop
    pushing.
33. **An uncalibrated ubuntu stratum is never silent (planner).** A
    comparison in a stratum with no calibration entry prints
    `stratum not calibrated: every runner is judged as one class` before
    its classes, and its document's per-class judgement has `calibration:
    null`. Once Phase 5 commits the ubuntu entry, a test over the committed
    file fails if the entry is removed.

## Phase 1: The Runner-Speed Probe Task

### Overview

Add `mise run host:runner-speed`. It runs the shipped workload with no input
from the repository, cache or network, prints the contract line, and never
exits non-zero because of the workload.

### Changes Required:

#### 1. The contract

**File**: `tasks/shared/ci_log_contract.py`
**Changes**: Add (decision 8):

- `ProbePart`, with three members (decision 9);
- `PINNED_CHECKSUM: Final`;
- `RUNNER_SPEED = "runner speed"`;
- `RUNNER_SPEED_LINE`, a compiled pattern capturing the part groups and the
  checksum, accepting only `ProbePart` names (decision 11);
- `RUNNER_SPEED_TASK = "host:runner-speed"`;
- `RUNNER_SPEED_COMMAND = f"mise run {RUNNER_SPEED_TASK}"`.

#### 2. The workload

**File**: `tasks/shared/runner_speed_probe.py` (new, stdlib and psutil only)
**Changes**:

- `SHIPPED_WORKLOAD`, `REPEATS = 5`, `WARM_UP_REPEATS = 1` and
  `PROBE_DEADLINE_SECONDS = 60` (decision 29).
- `UNIT_ROUNDS`, the iterated SHA-256 count per unit, tuned once. The
  worker function takes `rounds` as an argument, defaulting to it
  (decision 10).
- `PartMeasurement(part, figure, lowest, highest)`. The figure is the median
  of the timed repeats, taken with `statistics.median_low`, so that it is
  always one of them.
- `measure_part(part, *, timed_repeat, repeats=REPEATS,
  warm_up=WARM_UP_REPEATS) -> PartMeasurement`, with `timed_repeat`
  injected for tests. The warm-up repeats are timed and discarded.
- `measure_workload(workload, *, rounds=UNIT_ROUNDS,
  pool_factory=WorkerPool, deadline=PROBE_DEADLINE_SECONDS) ->
  ProbeMeasurement`, holding each part's measurement and the checksum of
  the unit digests the run produced. The pool is created before timing,
  and terminated on the deadline (decision 29).
- `workload_checksum(workload, *, rounds=UNIT_ROUNDS) -> str`: the SHA-256
  of each part's unit digest, in order, as 16 hex digits, computed
  in-process.
- `ProbeFailedError(Exception)`, raised when a worker's digest disagrees,
  and `ProbeTimedOutError(ProbeFailedError)`.
- `probe_line(measurement) -> str` (decision 11).

#### 3. The task

**Files**: `tasks/host.py`, `mise.toml`
**Changes**:

- Add `@task(name="runner-speed") def probe_runner_speed(context)`. It
  measures `SHIPPED_WORKLOAD` and prints `probe_line`. On any `Exception`
  from measuring, it prints `runner speed: not measured (<why>)` and
  returns.
- Add `[tasks."host:runner-speed"]` with `run = "invoke host.runner-speed"`
  and no `depends`.

#### 4. Tests (red first)

**File**: `tests/unit/tasks/test_host_runner_speed.py` (new)

- A part whose timed repeats take 3, 1 and 2 units has the figure 2, the
  lowest 1 and the highest 3.
- A `timed_repeat` yielding 99 and then five ordinary values gives a figure,
  lowest and highest none of which is 99, and is called
  `WARM_UP_REPEATS + REPEATS` times.
- With a reduced `rounds` passed in, the task's output matches
  `RUNNER_SPEED_LINE`, has each part's figure between its lowest and
  highest, and carries `workload_checksum(SHIPPED_WORKLOAD, rounds=<the
  reduced count>)`. The worker receives the count as an argument, so the
  spawned processes run it.
- `workload_checksum(SHIPPED_WORKLOAD) == PINNED_CHECKSUM`, computed from one
  real unit per part, in-process. This is the only test of the real unit.
- With an in-process `pool_factory`, run from `tmp_path` with
  `socket.socket` patched to raise, the line carries the reduced count's
  checksum. The patch reaches the work, because nothing spawns.
- Each of these makes the task return normally, printing
  `runner speed: not measured (...)` and no line matching the contract:
  - a `timed_repeat` that raises;
  - an injected pool whose workers return a digest that disagrees;
  - an injected pool whose worker never returns, with a deadline of 0.1 s
    (`timed out`);
  - an injected pool whose repeats each take 40% of a 1 s budget, so that
    no single repeat exceeds it but together they do (`timed out`).
- With the default `WorkerPool`, a very large `rounds` and a deadline of
  0.1 s, the task prints `not measured (timed out ...)`, returns within
  5 s, and leaves no live child process
  (`multiprocessing.active_children()` is empty).
- `deps:install:python` is not in `host:runner-speed`'s task closure, and
  `runner_speed_probe` imports only the stdlib, psutil and the contract.
  The test models on `test_host_cpu_counts.py:67-83`.
- `tests/unit/tasks/test_mise.py`: the new task is registered without
  `depends`, as `host:cpu-counts` is.
- `test_measure.py`'s README phrase tests gain
  `test_runner_speed_probe_is_documented`, pinning `host:runner-speed`, the
  line's `runner speed:` label, `checksum` and `not measured`.

#### 5. README

**File**: `tasks/README.md`
**Changes**: A "Runner speed probe" paragraph in "#### CI timing", beside
"The record", red first by the doc test above. It gives the command, the
line format, what the checksum means and when it changes (only with the
workload), that the probe never fails its step and is time-bounded, and
that it runs locally the same way. The README documents the CPU-count step
nowhere today; this paragraph names it as the step the probe follows.

### Success Criteria:

#### Automated Verification:

- [x] New tests pass: `mise run test:unit:tasks --filter runner_speed`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full suite passes: `mise run`
      (passes since the stack merged `main` after PRs #329, #330 and #331:
      PP-1062's work item is now on the branch, and the bare `mise run`
      exits 0)

#### Manual Verification:

- [x] `mise run host:runner-speed` prints one contract line with the pinned
      checksum, in under 10 s on this machine.
- [x] Run twice from a subdirectory and with networking off, it prints the
      same checksum, with figures within a few percent of each other.
- [x] `UNIT_ROUNDS` is tuned so that a repeat takes about 0.5 s here, and the
      value is recorded in the commit description.

---

## Phase 2: Record the Probe and Keep It Out of the Judged Timings

### Overview

Read the probe line into `JobRecord.runner_speed`, bump the record to
version 2, and take the probe out of execution time, the critical path and
the task figures. No workflow runs the probe yet, so live records change
only in version and in the new field reading "not reported".

### Changes Required:

#### 1. The reading

**Files**: `tasks/shared/ci_timing/runner_speed_line.py` (new reader),
`tasks/shared/ci_timing/record.py`, `tasks/shared/ci_timing/reading.py`
**Changes**:

- The reader is `runner_speed_reading(lines) -> Reading[RunnerSpeed]`. It
  mirrors `cpu_count.py`: it strips ANSI and searches. The first matching
  line is `Reported`, unless its checksum differs from `PINNED_CHECKSUM`,
  which is `NotReported(RUNNER_SPEED_CHECKSUM_DIFFERS)`. No matching line is
  `NotReported(NO_RUNNER_SPEED_LINE)`.
- `ProbePartFigure`, `RunnerSpeed` and the two new reasons (decision 13).
- `JobRecord.runner_speed`.
- `CiRunRecord.schema_version: Literal[2] = CI_RUN_RECORD_VERSION`, with the
  named constant.
- In `reading.py`, `_LogReadings` gains `runner_speed`. `unreadable()`
  propagates its reason, and `_readings_of` and `job_record` fill it.

#### 2. Probe step out of execution time and the critical path

**Files**: `tasks/shared/ci_timing/probe_step.py` (new),
`tasks/shared/ci_timing/reading.py`, `tasks/shared/ci_timing/job_graph.py`
**Changes**:

- `probe_step_seconds(api_job, workflow_job)` (decision 12).
- `job_record`'s `execution` becomes the API span less
  `probe_step_seconds`.
- `JobGraph.from_workflow` passes each job and its workflow job to
  `probe_step_seconds`, and `_GraphJob` gains `probe_seconds`.
  `execution_seconds` subtracts it, so the chain selection and `_path_of`
  both read the probe-free time.

#### 3. No task figure for the probe

**File**: `tasks/shared/ci_timing/task_records.py`
**Changes**: `_step_task_records` skips the transcript named
`RUNNER_SPEED_TASK`, and only that one.

#### 4. Tests (red first)

- **Contract lines** (`tests/unit/tasks/shared/ci_timing/test_runner_speed_line.py`,
  new):
  - A fixture line after GitHub's timestamp alone, and one after a timestamp
    and a coloured `[host:runner-speed]` prefix, are each `Reported` with
    every part's figure, lowest and highest.
  - A three-part line is `Reported` with all three parts' figures, lowest
    and highest, in workload order.
  - `probe_line` output for three measurements reads back to the same
    figures.
  - A line naming a part that is not a `ProbePart` does not match, and reads
    as `NotReported(NO_RUNNER_SPEED_LINE)`.
  - Of two contract lines in one log, the first is read.
  - A line whose checksum differs is `NotReported(RUNNER_SPEED_CHECKSUM_DIFFERS)`.
  - The `not measured` line and a log without the line are both
    `NotReported(NO_RUNNER_SPEED_LINE)`.
- **The probe step** (`test_probe_step.py`, new, and `test_reading.py`):
  - A fixture job with a 12 s probe step has an execution time 12 s less
    than its API start to completion.
  - A probe step that was skipped, and one without timestamps, subtract
    nothing.
  - No `TaskRecord` names `host:runner-speed`, and the same fixture's
    `host:cpu-counts` task record is still present.
  - A job without a probe step keeps today's execution time.
- **The critical path** (`test_job_graph.py`): a fixture run whose path job
  has a 12 s probe step has a path 12 s shorter than the same run with the
  probe step's command renamed. A skipped probe step leaves the path
  unchanged. With two parallel chains whose raw spans make chain A
  critical, a long probe step in A makes the path follow chain B.
- **Probe safety** (`test_qualification.py`): a `main` fixture run whose
  jobs print `not measured` qualifies, and its jobs' speed reads as not
  reported.
- **Older copies** (`test_run_copy.py`): the `layout-v1` copies, saved before
  the probe, rebuild at `schema_version` 2. Every job that ran reads
  `NotReported(NO_RUNNER_SPEED_LINE)`; a job that did not run, or has no
  log, keeps the reason its other readings carry (`JOB_DID_NOT_RUN` or
  `NO_JOB_LOG`).
- **Version** (`test_record.py`): `parse_record` refuses versions 1 and 3,
  naming the file. This replaces the "version 2 is refused" test.
- **The double** (`doubles.py`): `job_record` gains `runner_speed`,
  defaulting to a reported all-core figure of `1.0` s, so that comparison
  tests place their jobs. `NO_RUNNER_SPEED_LINE` is available as a named
  double.
- **Documentation** (`test_measure.py`): `test_ci_timing_is_documented`
  gains the phrases for the runner speed reading, the probe-free execution
  time and the record's version rule.

#### 5. Golden and version bumps

The CI run record's version rule (decision 2): a shape change bumps the
version, with no upgrade. Adding a member to a reason enum is a shape
change, which is why every new `NotReportedReason` lands in this phase.
Regenerate and review:

- `tests/unit/tasks/fixtures/ci-timing/record-example.json`, and
  `example_record()` in `test_record.py` (`schema_version` 2, a reported
  `runner_speed`);
- `tests/unit/tasks/fixtures/ci-timing/layout-v1/48501144593/attempt-1/record.json`;
- `tests/unit/tasks/fixtures/ci-timing/layout-v1/50686327383/attempt-1/record.json`;
- `tests/unit/tasks/fixtures/ci-timing/layout-v1/7/attempt-2/record.json`.

The copy layout stays `layout_version` 1, because the logs are already in
every copy. The comparison document is unchanged in this phase, because job
and task figures from the existing copies are unchanged: no copy has a probe
step.

The baseline inventory's digests (`format-digests.toml`) are expected
unchanged, because its schema holds no record field this phase adds. The
digest tests must pass untouched. If the index probe's digest moves, re-pin
the current index digest by the README's rule, and say so in the commit.

`reference_figures.toml` is unchanged; `measure:check-ci-accuracy` offline
still passes.

#### 6. README

**File**: `tasks/README.md`
**Changes**:

- "The record" lists the runner speed reading, and states the record's
  `schema_version`, 2, which the README does not state today.
- State that execution time and the critical path exclude the probe step,
  and that the probe yields no task figure.
- Set out the CI record's version rule.
- The comparison document's documented `schema_version` (1, in "The
  decision rule.") is left alone; Phase 6 changes it.

### Success Criteria:

#### Automated Verification:

- [x] CI timing tests pass: `mise run test:unit:tasks --filter ci_timing`
- [x] Baseline inventory digest tests pass unchanged: `mise run test:unit:tasks --filter TestTheFormatDigests`
      (`--filter format_digest` selects no test, so the lane refuses it)
- [x] Offline accuracy check passes: `mise run measure:check-ci-accuracy -- --offline`
      (Passes on 2026-12-24 (UTC): an online `measure:check-ci-accuracy`
      saved copies of the 27 reference runs under `.accelerator-measure/ci/`
      (its first pass met one GitHub HTTP 502 and a second fetched the
      missing pages), then `--offline` printed `Figures: 140; ok 140, MISS
      0, UNMAPPED 0, UNALLOWED 0, UNREADABLE 0` with `API requests: 0`. The
      reference runs' logs expire from mid-February to mid-March 2027.)
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full suite passes: `mise run`
      (passes since the stack merged `main` after PRs #329, #330 and #331:
      PP-1062's work item is now on the branch, and the bare `mise run`
      exits 0)

#### Manual Verification:

- [x] `mise run measure:ci-run -- <a recent main run> --offline` writes a
      version 2 record, with every job's speed not reported and execution
      times equal to the version 1 record's. (Run with `--copies` over a
      scratch copy of the `layout-v1` main run 50686327383, which the
      implementing workspace's default root lacks: the version 2 record
      equals the version 1 record but for `schema_version` and
      `runner_speed`. The same copy given a 5 s probe step and a probe line
      in `Check build system` reads that job's speed as reported, its
      execution 5 s shorter, and every other job's unchanged.)
- [x] Whoever holds the baseline copies reruns `measure:baseline-inventory
      --check` and confirms the committed inventory still regenerates.
      (The committed inventory is on `main@origin` (PR #329), which this
      branch predates, so the check ran on a throwaway merge of the working
      copy with `main@origin`, abandoned afterwards, against the sealed
      copies at `~/.local/share/accelerator/pp-1014-baseline/copies`, offline,
      with HTTP proxies pointed at a closed port and a dummy token: it
      exited 0, checked every inventory file, and printed `API requests: 0`
      at record version 2. The inventory does not move. Since the stack
      merged `main`, the check also passes on the branch itself, offline
      against the same sealed copies.)

---

## Phase 3: Run the Probe in Every Measured Job and Require It of Experiments

### Overview

Add the probe step to the 18 `main.yml` jobs, make the generator refuse a
job under test without it, and extend the workflow invariant. Merging this
phase (after Phases 1 and 2) starts probe-bearing `main.yml` runs.

### Changes Required:

#### 1. `main.yml`

**File**: `.github/workflows/main.yml`
**Changes**: Straight after each `mise run host:cpu-counts` step (test-unit,
test-integration, test-e2e, test-visual-regression, check-build-system,
check-visualiser-server, check-cli, check-supply-chain, check-architecture,
check-attribution, check-visualiser-frontend, check-measure-harness,
check-docs, assemble-runtime, smoke-runtime, prerelease, release,
build-docs), add the one form of decision 29:

```yaml
      - name: Probe the runner's speed
        run: mise run host:runner-speed
        timeout-minutes: 2
```

#### 2. The generator's refusal

**File**: `tasks/ci_experiment/generator.py`
**Changes**:

- Add `PROBE_RUNNER_SPEED = "mise run host:runner-speed"`.
- Add `RunnerSpeedNotProbedError(ChangeRequiredError)`. Its message says
  the job does not run the probe, unconditionally, with
  `timeout-minutes: 2`, straight after its CPU-count step, so its
  repetitions could not be placed in a runner speed class. For a slug with
  pushed history it adds decision 30's advice.
- `_reports_cpu_counts_once_its_tools_are_installed` becomes a check over a
  window of three steps. The window is split into two named predicates:
  - `_reports_cpu_counts_once_its_tools_are_installed`;
  - `_probes_runner_speed_after_reporting_cpu_counts`.
- `_require_testable` raises the new error after the CPU-count check.

#### 3. The workflow invariant

**Files**: `tests/unit/tasks/runner_speed_probe_rules.py` (new),
`tests/unit/tasks/test_runner_speed_probe_workflow.py` (new)
**Changes**:

- `jobs_without_a_runner_speed_probe(workflow)` lists every job with a
  `mise run host:cpu-counts` step whose next step is not the probe in the
  one form.
- `jobs_probing_after_another_task(workflow)` lists jobs that run another
  `mise run` task before the probe. It uses `tasks_run_by_step`, excluding
  `host:cpu-counts`.
- Both are applied to `workflows_held_to_the_cpu_count_report`.
- The CPU-count rule's `runs_another_task` already excludes only
  `host:cpu-counts`. The probe follows the report, so that rule holds as it
  is.

#### 4. Tests (red first)

- **Generator refusals** (`test_generator.py`), parametrised mutations of
  `check-cli`'s steps, each raising `RunnerSpeedNotProbedError` with its
  message:
  - the probe step removed;
  - the probe moved after the cache-key step;
  - the probe given `if:`;
  - the probe given `continue-on-error: true`;
  - the probe's `timeout-minutes` removed or changed;
  - the probe placed before the CPU-count step.
- **Pre-probe slugs** (`test_push.py`): topping up a slug with pushed
  history whose arm's `main.yml` lacks the probe is refused with
  `RunnerSpeedNotProbedError`, whose message gives decision 30's advice.
- **Generated workflows** (`test_generator.py:459-501`): every generated
  workflow, across job × OS × arm × cache policy, has no finding under the
  new rules, and its repetition job runs the probe straight after the
  CPU-count step.
- **Constants agree**: `PROBE_RUNNER_SPEED == ci_log_contract.RUNNER_SPEED_COMMAND`.
- **Refusal registry** (`test_commands.py:170-252`): `_refusals()` lists
  `RunnerSpeedNotProbedError`, so the exit-code test covers it.
- **The invariant** (`test_runner_speed_probe_workflow.py`): mutation tables
  on a deep copy of `main.yml` (probe removed, moved after another task,
  conditional, `continue-on-error`, no timeout) each produce a finding
  naming the job. So does the synthetic `ci-experiment/**` workflow whose
  repetition job lacks the probe, or runs it after another `mise run` task.
  The real `main.yml` has no finding, and the jobs held to the probe rule
  are exactly the jobs running `mise run host:cpu-counts`, a non-empty set.
  No job count is pinned, so items adding a probed job pass.
- **A/A design** (`test_push.py`): a first push with `--candidate` equal to
  `--base` is accepted, and generates both arms from the same commit. This
  pins decision 4 before Phase 5 relies on it.

#### 5. README

**File**: `tasks/README.md`
**Changes**:

- The experiment section says the generator requires the probe in its one
  form, names the refusal, and gives decision 30's advice for slugs begun
  before the probe.
- The "Exit codes." paragraph lists `RunnerSpeedNotProbedError` among the
  refusals that exit 1.
- The "Runner speed probe" paragraph says which jobs probe, by rule: every
  `main.yml` job that runs `mise run host:cpu-counts`, and every experiment
  repetition job, each with the step's timeout.

### Success Criteria:

#### Automated Verification:

- [x] Generator and invariant tests pass: `mise run test:unit:tasks --filter "generator or runner_speed_probe or cpu_count_report"`
- [x] Harness command tests pass: `mise run test:unit:tasks --filter test_commands`
- [x] Read-only CI checks pass: `mise run check`
- [x] Full suite passes: `mise run`
      (passes since the stack merged `main` after PRs #329, #330 and #331:
      PP-1062's work item is now on the branch, and the bare `mise run`
      exits 0)
      (`mise run --continue-on-error` fails only on
      `accelerator-corpus::frontmatter_goldens this_repositorys_own_corpus_is_clean`,
      the `blocked_by` PP-1062 dangling reference, as in Phase 2;
      `test:unit:cli` without that test passes, 8847 tests)

#### Manual Verification:

- [x] After merge, a `main` run's 18 measured jobs each log one probe line
      with the pinned checksum.
      (Read on 2026-12-24 (UTC) with `measure:ci-run` from main runs
      51522550007 and 51498542558, both after PR #334. The 18 probe steps
      of `main.yml` expand to 23 jobs through the matrices; in 51522550007
      each of the 23 logs exactly one probe line, every one with checksum
      `cd057ad050d3ab64`, and none says `not measured`.)
- [x] Every ubuntu probe step takes at most 20 s (D44), and every macOS one at
      most 20 s (D83), read from `measure:ci-run`'s per-step times.
      (Holds on ubuntu and on `macos-latest`: in both runs the ubuntu
      steps, `ubuntu-24.04` and `ubuntu-24.04-arm` included, take 8 to
      16 s and the `macos-latest` steps 9 to 13 s. It does not hold on
      `macos-15-intel`: the one job there, `Smoke vendored runtime
      (darwin-x64, macos-15-intel)`, took 55 s and 64 s, within the
      2-minute step timeout and still measured, but over the macOS budget
      and near the probe's 60 s deadline. Left open for a decision on the
      Intel macOS stratum's workload or budget.)
      (The user accepted the Intel macOS budget miss on 2026-12-24:
      nothing depends on Intel readings today. PP-1068 owns sizing the probe's
      workload for Intel macOS runners, leaving the ubuntu calibration's
      workload and checksum unchanged.)
- [x] `measure:ci-run` on that run records each job's runner speed as
      reported, and the probe step is absent from its execution time.
      (All 23 jobs of each run read as reported. Each job's execution time
      is its steps' total less roughly the probe step, e.g. `Check
      architecture` 124 s against 133 s of steps with a 12 s probe.)
- [x] The run qualifies under PP-1050 (`Qualification.qualifying`).
      (Both records: `qualifying: true`, no reasons.)
- [x] `mise run ci-experiment:push -- --dry-run ...` for one supported job
      shows the probe step in the generated repetition job.
      (Not run: no `ci-experiment:push` was allowed in this session. After
      merge, `ci-experiment:generate -- --slug probe --arm baseline
      --attempt 1 --job check-cli --os ubuntu-latest` from a workspace on
      `main@origin` puts `mise run host:runner-speed` with
      `timeout-minutes: 2` straight after `mise run host:cpu-counts`.)
      (Before merge, offline: `ci-experiment:generate` for `check-cli` and
      `test-integration` on ubuntu and `test-unit` on macOS puts the probe,
      with `timeout-minutes: 2`, straight after the repetition job's
      CPU-count step, and the gate job keeps its shell-form report with no
      probe. Comparing `main.yml` before and after, job by job, shows that
      the 18 jobs gained only the probe step after `host:cpu-counts`, and
      that `ci-passed`, `approve-release` and `deploy-docs` are untouched.)
      (Checked live instead of by dry run: in run 51706407896, the job
      `top-up-check-ubuntu-1 / candidate / ubuntu-latest / rep 6` that
      `ci-experiment:push` generated runs step 6 "Probe the runner's
      speed", 16 s, straight after step 5 "Report the runner's CPU
      counts". The generator's placement is pinned by
      `test_generator.py::test_the_generator_runs_the_probe_the_contract_names`
      and
      `test_generator.py::test_every_generated_workflow_probes_its_runner_after_its_cpu_counts`,
      and push's refusal of arms that do not probe by
      `test_push.py::test_a_first_push_of_arms_that_do_not_probe_is_refused`
      and
      `test_push.py::test_topping_up_a_slug_begun_before_the_probe_says_how_to_finish_it`.)

---

## Phase 4: Compute a Calibration

### Overview

Add `measure:calibrate-speed`, the calibration domain, the calibration file's
model, loader and writer, and the ledger's calibration templates. Everything
here works from saved records, and nothing is live.

### Changes Required:

#### 1. The calibration domain

**File**: `tasks/shared/ci_timing/speed_calibration.py` (new)
**Changes**:

- `SPEED_GROUPING_TASK = "test:integration:release-guard"`,
  `MAXIMUM_CALIBRATION_REPETITIONS = 40`, `MINIMUM_WARM_REPETITIONS = 20`
  and `SPEED_GROUP_GAP = Fraction(1, 10)`.
- `calibration_repetitions(records, stratum)` (decisions 14 and 15)
  returns, per considered job, a `UsableRepetition(run, job, repetition,
  arm, warm, grouping_seconds, runner_labels, speed)` with every figure
  required and converted with `exactly()`, or an
  `UnusableRepetition(run, job, repetition, arm, reasons)` listing every
  reason: the probe reading's not-reported reason, a missing grouping
  figure, or both. Only usable repetitions reach `speed_groups` and
  `guard_band`. Repetitions the stratum's admission leaves out (for
  example a 4-CPU macOS job) are listed apart, with their reason.
- `speed_groups(warm) -> tuple[SpeedGroup, ...]`: sorted by grouping
  figure, split wherever `next - previous > previous * SPEED_GROUP_GAP`.
- `guard_band(part, warm) -> Fraction`: the widest
  `highest_seconds - lowest_seconds` over the warm repetitions.
- `PartSeparation(part, guard_band, adjacent_gaps, order_matches)`, where
  each gap is `Separated(gap, multiple)` or `Interleaved(overlap)`.
  `separates` follows decision 17.
- `CalibrationOutcome(StrEnum)`: `HOLDS = "holds"`,
  `ONE_GROUP_OBSERVED = "one group observed"` and `FAILS = "fails"`.
- `CalibrationSelection`, and the five result types of decision 16. The
  classifying part is the largest narrowest-gap multiple, with ties broken
  by `ProbePart` order (decision 17). Classes carry their observed span and
  class span (decision 18).
- `calibrate(repetitions, stratum, landed_per_arm) -> CalibrationResult`,
  the union of the five.
- `entry_of(result, stratum) -> CalibrationEntry | None` (decision 16).

#### 2. The calibration file

**File**: `tasks/shared/ci_timing/calibration_file.py` (new)
**Changes**:

- `RUNNER_SPEED_CALIBRATION_FILE = Path(__file__).with_name("runner_speed_calibration.toml")`.
- The persisted models are `CalibrationFile` and `CalibrationEntry`, with
  `EntryClass(name, observed: Span, class_span: Span)` and `Span(lowest,
  highest)` as `Fraction` (decision 19).
- `load_calibration_file(path) -> CalibrationFile`: the file may be absent,
  which reads as no strata calibrated. Every other refusal is named.
- `write_calibration_entry(path, entry: CalibrationEntry) ->
  ReplacedEntry | None` uses `tomlkit`, replacing only that stratum's
  table, and serialises the entry as given; `entry_of` sets its
  `probe_checksum` from the repetitions' validated readings, equal to
  `PINNED_CHECKSUM` by construction. It returns the
  outcome and class names of the entry it replaced, if any. The file is not
  committed in this phase.
- Applying an entry to jobs is not this module's concern; Phase 6's
  `speed_classes.py` builds its `CalibratedClassification` from an entry.

#### 3. The task

**Files**: `tasks/measure.py`, `mise.toml`
**Changes**:

- Add `@task(name="calibrate-speed")` with the arguments `--experiment`
  (required), `--run` (iterable `<run-id>[/<attempt>]`, optional, narrowing
  the slug's runs; required with `--offline`), `--os`, `--cpus`, `--write`,
  `--offline`, `--copies`, `--signatures` and `--repository`, each with
  help.
- The experiment's runs and A/A check come from `calibration_runs`
  (decision 15), and the records from `record_for`, as in `compare_ci`.
- The report is rendered by `tasks/shared/ci_timing/calibration_report.py`
  (new), as `comparison_report.py` renders comparisons. It prints:
  - the runs read;
  - each considered repetition's run, repetition, arm, probe figures with
    lowest and highest, probe step time, grouping figure, warm or cold,
    and group;
  - the unusable, ignored and did-not-run repetitions;
  - each part's guard band and adjacent gaps (shortfall or overlap on
    "fails", and a group order that does not match);
  - the result: the outcome, the classifying part and why, and the classes;
    or too few warm yet, with the short-form push command for the total
    target per arm; or too cold, with the cold count.
- Without `--write` it writes nothing, and its last line says what
  `--write` would write. With `--write`, it writes the entry when
  `entry_of` yields one, and its last line names the path, says to commit
  it with its ledger entry, and, when it replaced an entry, what it
  replaced, for example `replaces holds (fast, slow) with one group
  observed (one group)`. With `--write` and nothing to write, its last line
  is `--write: nothing written, because the result is <result>`.
- Every result exits 0, and a refusal exits 1.
- Add `[tasks."measure:calibrate-speed"]` with
  `depends = ["deps:install:python"]`. Keep it out of `check` and `default`,
  add it to the measure-reaching list in `test_mise.py:281-301`, and add it
  to the each-argument-has-help test.

#### 4. The ledger templates

**Files**: `meta/measurements/PP-1014-experiment-ledger.md`,
`tests/unit/tasks/test_experiment_ledger.py`
**Changes**:

- Add the template kind "Runner speed calibration", with the fields:
  stratum and runner label, probe checksum, experiment slug and base
  commit, run IDs per arm, a per-repetition table, the cold count, guard
  band per part, result, classifying part and why, and status.
- The result field is one of the three outcomes or "too cold"; "too few
  warm yet" is never recorded. On "fails" it also holds which parts were
  tried and how far each fell short. A too-cold attempt is an entry of this kind, written
  before anything is re-run.
- Add the template kind "Runner speed probe check", with the fields: OS
  label, runner CPU count, experiment slug, run IDs, each repetition's
  checksum and probe step time, and status (passed, or pending with its
  follow-up item).
- Add the sections `## Runner speed calibrations` and `## Runner speed
  probe checks`, one per kind, as the ledger's "a section per kind" rule
  requires, and add both to `RECORD_SECTIONS`.
- The ledger's opening paragraph, which lists the kinds of entry, names
  the two new kinds.
- The test pins both templates' fields, as decision 21 of PP-1015 pinned the
  others.

#### 5. Tests (red first)

**File**: `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py`
(new), using fixture records from `doubles.py` with release-guard task
records and probe figures:

- Release-guard figures that include 800, 820, 900, 1,000 and 1,100 s split
  those five into {800, 820, 900} and {1,000, 1,100}.
- A gap of exactly 10% of the lower figure, with figures not exact in
  binary (for example 0.7 and 0.77), stays one group, and a gap one step
  above it splits.
- Two groups whose all-core figures lie more than twice the guard band apart
  hold, with each class span widened by the guard band.
- A gap of exactly twice the guard band fails, and so does a smaller gap or
  interleaved figures. The exact-boundary case uses figures that are not
  exact in binary, so it fails only with `exactly()` arithmetic.
- When two parts both separate, the one with the larger multiple classifies;
  on an equal multiple, all-core classifies; with single-core and memory
  equal and all-core lower, single-core classifies.
- Three groups of which only one adjacent pair separates fail.
- Three groups that separate in release-guard order but whose classifying
  figures order them differently fail.
- Three groups that separate are named `fast`, `middle 1` and `slow`.
- One group is "one group observed", with one class named `one group`, the
  all-core part classifying, and writes an entry on ubuntu but not on
  macOS.
- "Fails" writes no entry.
- A cold repetition takes no part in any group or guard band.
- Warm all-core spreads of 0.2, 0.5 and 0.3, and a cold one of 2.0, give a
  guard band of 0.5. A group observed from 4.0 to 4.4 then has the class
  span 3.5 to 4.9.
- 40 considered repetitions of which 19 are warm are too cold, with a cold
  count of 21, and write nothing. 20 warm among the first 40 give an
  outcome.
- 30 considered repetitions, 15 landed per arm, with 15 warm are too few
  warm yet: 5 warm needed, and a target of 18 per arm.
- 36 considered repetitions, 20 landed per arm as the harness counts them
  (4 did not run), with 16 warm ask for a target of 22 per arm, more than
  has landed.
- 38 considered repetitions with 17 warm are too cold at once: 3 warm
  needed, 2 places left.
- Repetitions given out of order are taken by repetition number, then
  baseline before candidate; the 41st and later are ignored and listed.
- 41 considered repetitions whose first is unusable take the first 40, the
  unusable one among them.
- A repetition that did not run, before 40 that ran, is listed apart and
  takes no place among the 40.
- A repetition without a probe line, or without a release-guard figure, is
  unusable and listed. Repetitions built from E1's fixture figures, which
  carry no probe, are all unusable and write nothing.
- Mixed runner labels are refused.
- `rust_cache` not reported is cold.
- With a zero guard band (decision 17): touching figures (a gap of 0)
  fail; a positive gap holds; two parts with zero bands that both separate
  pick all-core.

The file's tests (`test_calibration_file.py`, new):

- writing then loading round-trips exact decimals and the probe checksum;
- writing one stratum keeps another's table, and replacing a stratum's
  entry returns the outcome and classes it replaced;
- `entry_of` yields nothing for `Fails`, `TooFewWarmYet`, `TooCold`, and
  `OneGroupObserved` on macOS;
- an absent file is no calibration;
- unknown keys, duplicate strata, a missing field, a malformed decimal and
  a `format_version` other than 1 are each refused, naming the file.

In `test_measure.py`:

- the task reads fixture copies offline and prints the report; a report
  golden (`calibration-report-golden/`) per result type pins its rows,
  guard bands and gaps, the shortfall or overlap on "fails", a group order
  that does not match, the cold count, the unusable repetitions with all
  their reasons, and, for too few warm yet, the exact push command with
  the target of 18;
- `--offline` without `--run` is refused with `RunsRequiredOfflineError`,
  and offline too few warm yet prints no push command;
- with `--write`, it writes the entry into a monkeypatched path for
  "holds", and leaves the path untouched for "fails", "too cold" and "too
  few warm yet";
- without `--write`, it leaves the path untouched for "holds";
- with `--write` over an existing entry, the last line names what it
  replaced, and with nothing to write, says so;
- through fake harness ports, a `--run` that is not the slug's is refused
  with `RunNotInExperimentError`, and attempts whose records name
  different baseline and candidate commits are refused with
  `NotAnAaExperimentError`, each exiting 1; without `--run`, every settled
  run of the slug is read and listed;
- an import test pins that `speed_calibration.py` imports nothing from
  `ci_experiment`, and that `tasks/measure.py` reaches it only through
  `calibration_runs`;
- `test_runner_speed_calibration_is_documented` pins
  `measure:calibrate-speed`, its usage block, `runner_speed_calibration.toml`,
  `--write`, the three outcomes, "too cold", "too few warm yet" and "every
  result exits 0".
- `test_workflows.py`'s `CI_TIMING_TASK_BODIES` gains
  `measure.calibrate_speed.body`, red first, so the guard keeping CI timing
  tasks out of every workflow covers it.

#### 6. README

**File**: `tasks/README.md`
**Changes**:

- A "Runner speed calibration" subsection in "#### CI timing", with a usage
  block (`--experiment`, `--run`, `--os`/`--cpus`, `--write`, `--offline`,
  which needs `--run`), its prerequisites (the slug's attempts read through
  jj, its runs through `gh`), its named refusals (`NotAnAaExperimentError`,
  `RunNotInExperimentError`, `RunsRequiredOfflineError`, mixed runner
  labels), and that every result exits 0 and a refusal exits 1. It covers
  the A/A experiment and how its runs are resolved from the slug, warm and cold, the
  10% gap rule, guard bands and separation, the results, `--write`, and the
  file's format and version rule. It describes no comparison behaviour,
  which Phase 6 documents with the code.
- When to recalibrate:
  - when the runner label changes;
  - when the probe workload or the pinned Python changes;
  - when GitHub announces a change to the runner image.

  Phase 6 adds "when a comparison reports it". Recalibrating is a
  deliberate commit, with its ledger entry.
- `measure:calibrate-speed` joins the task lists in "### The measure
  namespace" and the "#### CI timing" opening, which then says "All six".

### Success Criteria:

#### Automated Verification:

- [x] Calibration tests pass: `mise run test:unit:tasks --filter "speed_calibration or calibration_file or calibrate_speed"`
- [x] Ledger template test passes: `mise run test:unit:tasks --filter experiment_ledger`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full suite passes: `mise run`
      (passes since the stack merged `main` after PRs #329, #330 and #331:
      PP-1062's work item is now on the branch, and the bare `mise run`
      exits 0)

#### Manual Verification:

- [x] `mise run measure:calibrate-speed -- --help` lists every argument with
      help.
- [x] Run against E1's slug, it refuses with `NotAnAaExperimentError` and
      exits 1, because E1's arms differ.
      (Run offline, `--experiment e1-release-guard-ubuntu --os ubuntu
      --offline --run 1`, reading the attempts as last fetched, so no jj
      fetch or `gh` request reached GitHub; the online run fetches from
      `origin` first, and was not made.)

#### Implementation notes:

- The task's tests live in `tests/unit/tasks/test_calibrate_speed_task.py`,
  not `test_measure.py`, so the `calibrate_speed` filter selects them. They
  read records through a monkeypatched `record_for`, as `compare-ci`'s
  verdict tests do, and pin the arguments it is given (repository, copies
  source, `--offline`, signatures), rather than building saved copies of
  generated experiment workflows. The report goldens replace the
  monkeypatched calibration file's path with `<calibration file>`.
- `calibration_runs` takes `now` and `narrowed_to` beside its two ports;
  `offline_calibration_runs` reads through a `LocalAttemptHistory` port and
  raises `RunsRequiredOfflineError` itself. A slug with no attempts is
  refused with the harness's `UnknownSlugError`. Its tests are in
  `tests/unit/tasks/ci_experiment/test_calibration_runs.py`, which the
  filter above does not select; `test_commands.py` lists the three new
  refusals in its exit-code test.
- `live_harness()` (repository, origin, request record and counted `gh`)
  is the piece extracted from `_live_ports`, which uses it;
  `live_calibration_ports()` builds on it. It lives in
  `tasks/ci_experiment/live_harness.py` (decision D35).
- `experiment_jobs.repetition_number` reads a repetition's number from its
  job name. `PartSeparation` keeps the group order its figures give
  (`group_order`), so the report can show an order that does not match.
- An unusable repetition is listed inline among the considered ones, with
  every reason. Fails names its groups `group 1`, `group 2` …, fastest
  first by release-guard figure.
- Decision Log entries D19 to D31 record this phase.
- The stack then merged `main` after PRs #329 (PP-1027), #330 (PP-1015)
  and #331 (PP-1062). The calibration's per-arm counts moved onto
  PP-1062's landed and pending tally (D32).

---

## Phase 5: Calibrate the Ubuntu Stratum and Check the Probe on macOS

### Overview

This phase is live. Run the A/A calibration experiment on ubuntu, calibrate
from it, record it in the ledger, and run the macOS live check. Its outcome
decides whether Phases 6 and 7 are built.

Preconditions:
- Phases 1 to 4 merged to `main`.
- `main`'s Rust cache entries present.
- The experiment gate admits the runs, and the user's `gh` login works.

### Steps

1. **Push the A/A experiment** with the shipped (all-core) workload:

   `mise run ci-experiment:push -- --slug speed-calibration-ubuntu-1 --base <main commit with Phases 1-3> --candidate <same commit> --job test-integration --os ubuntu-latest --repetitions 10`

   Re-run the same command (without `--base`, `--candidate`, `--job` and
   `--os`) until both arms have landed 10 repetitions.
2. **Calibrate**:

   `mise run measure:calibrate-speed -- --experiment speed-calibration-ubuntu-1 --os ubuntu`

   Without `--run`, it reads every settled run of the slug. Without
   `--write`, it only reports.
   - **Too few warm yet**: run the push command it prints, whose
     `--repetitions` is the total target per arm, and calibrate again. This is not a
     too-cold attempt, and needs no ledger entry.
   - **Too cold** (20 warm can no longer be reached within 40 considered,
     which may come before 40): append a "Runner
     speed calibration" entry with the experiment ID, the cold count and the
     result "too cold" before anything is re-run. Run again under
     a new slug once `main`'s Rust cache entries are back. After two
     too-cold attempts, the item waits on PP-1017 or on the user raising the
     Actions cache budget, and the ledger says which.
   - A push PP-1062 refuses for a failed repetition is restarted under a new
     slug, and does not count as one of the two experiments.
3. **Outcome**:
   - **Holds or one group observed**: re-run step 2 with `--write`, and
     commit the written `runner_speed_calibration.toml` entry with the
     ledger entry. Check that
     every probe line carried the pinned checksum, and that every probe step
     took at most 20 s (D44) on runners of every group observed. Phases 6 and 7
     proceed.
   - **Fails (first experiment)**: record the entry, then add the
     single-core and memory parts to `SHIPPED_WORKLOAD`, re-pin
     `PINNED_CHECKSUM`, and re-tune so that the
     whole probe stays within 20 s on slow runners (D44). Each change starts from
     a failing test in `test_host_runner_speed.py`. Merge to `main`, then run
     the second experiment, `speed-calibration-ubuntu-2`, from step 1.
   - **Fails (second experiment)**: follow the failure path:
     1. The ledger entry says which parts were tried, and how far each
        overlapped or fell short of twice its guard band.
     2. Create the follow-up work item under PP-1014, citing the entry.
     3. Add it to `blocked_by` of every item in PP-1063's `blocks`, and to
        PP-1014's child list.
     4. Make sure `tasks/README.md` documents the probe, its figures and
        `measure:calibrate-speed`, which the follow-up item reuses, and no
        speed classes in comparisons. Phase 4 documented no comparison
        behaviour, so nothing is removed.
     5. Close PP-1063 done. Phases 6 and 7 are not built.
4. **macOS live check**:

   `mise run ci-experiment:push -- --slug speed-probe-macos --arm baseline --base <same commit> --candidate <same commit> --job test-unit --os macos-latest --repetitions 3`

   The check passes when at least 3 repetitions land on 3-CPU runners, each
   with the pinned checksum and a probe step of at most 20 s (D83). `mise run
   measure:calibrate-speed -- --experiment speed-probe-macos --os macos
   --cpus 3`, without `--write`, reports each repetition's probe figures
   and probe step time. `test-unit` runs no release-guard task, so every
   repetition is listed unusable with all its reasons; a differing checksum
   shows there as `RUNNER_SPEED_CHECKSUM_DIFFERS`, and 4-CPU repetitions are
   listed as left out by admission. The result line (too few warm yet, with
   its push command) is expected for a probe check and is ignored. Record it in
   the ledger as a "Runner speed probe check" entry. If the runners or the gate do not admit it, record the check
   as pending, create the follow-up item under PP-1014, and carry on with
   ubuntu's evidence.

### Success Criteria:

#### Automated Verification:

- [x] On "holds" or "one group observed", the committed file loads, and a
      new test over it passes (`test_committed_calibration.py`, red first
      against the file as committed): every entry's `probe_checksum` is
      `PINNED_CHECKSUM`, each class span is its observed span widened by
      exactly `guard_band_seconds`, classes are ordered fastest first with
      spans that do not meet, "one group observed" has exactly one class
      named `one group`, and an ubuntu entry exists (decision 33):
      `mise run test:unit:tasks --filter "calibration_file or committed_calibration"`
- [x] The ledger template test passes with the new entry:
      `mise run test:unit:tasks --filter experiment_ledger`
- [x] Full suite passes: `mise run`

#### Manual Verification:

- [x] The ledger entry carries, for every repetition: its run ID, its probe
      figures with their lowest and highest, its release-guard figure,
      whether it was warm, and its group. It also carries each part's guard
      band, the outcome, and (on "holds") the classifying part and why.
- [x] The calibration file's label, outcome, classifying part, spans, guard
      band, experiment and run IDs agree with the ledger entry.
- [x] On "holds", every adjacent gap of classifying figures exceeds twice
      the guard band. On "one group observed", the file has one class.
- [x] The macOS check is recorded as passed, or as pending with its
      follow-up item.
      (Deferred, and recorded so in the ledger's `speed-calibration-ubuntu-2`
      entry: hosted macOS runners are scarce, and E1's
      `e1-release-guard-macos-2` is already landing probe-bearing macOS
      repetitions whose probe lines can stand in for the check. No
      follow-up item exists yet.)
      (Read on 2026-12-25 (UTC) with `measure:ci-run` from
      E1's `e1-release-guard-macos-2` landed repetitions, as
      `measure:calibrate-speed` refuses an experiment that is not A/A:
      runs 51706940578, 51713722233, 51762957631, 51701341666 and
      51718254100 each ran on a 3-CPU `macos-latest` runner, each probe
      line carried checksum `cd057ad050d3ab64`, and the probe steps took
      11 to 16 s, within the 20 s macOS budget (D83). Recorded as passed in the
      ledger's `e1-release-guard-macos-2` probe check entry.)

#### Implementation notes:

- The first experiment, `speed-calibration-ubuntu-1`, ran on 2026-12-23
  (UTC): 10 warm repetitions per arm of `test-integration` on
  `ubuntu-latest`, base and candidate `1258340c` (D37), runs 51436053438
  and 51436053999, every repetition succeeded and every probe line carried
  the pinned checksum.
- Its result is **fails**. The release guard split the 20 repetitions into
  two groups (12 from 734.93 to 950.09 s, 8 from 1100.7 to 1206.81 s). The
  all-core figures order them as the release guard does and do not
  interleave (0.5664 to 0.9715 s, then 1.0205 to 1.4125 s), but their gap,
  0.049 s, is 0.17 guard bands against a guard band of 0.2905 s, short by
  0.532 s of twice it. The ledger records it under "Runner speed
  calibrations"; nothing was written to the calibration file.
- The probe step took 7 to 14 s; 9 of the 20 steps exceeded the 10 s the
  plan budgets, in both groups: candidate rep 10, among the fastest of
  group 1, took 11 s.
- Work stopped at the fails result, by the coordinator's instruction to
  report rather than adapt the design: the first-experiment fails path
  (single-core and memory parts, a re-pinned checksum, the second
  experiment) is not started, and the macOS live check is deferred with
  it. The automated test over the committed file applies only on "holds"
  or "one group observed", so it was written red and then removed.
- The user then chose the first-experiment fails path, with the probe
  step's ubuntu budget raised from 10 s to 20 s (D44) and the separation
  rule kept (D45). The workload now ships the all-core, single-core and
  memory parts (D38 to D43). After the PR's review, each compute part has
  a unit of its own size (D43), the memory part builds its buffers outside
  the sweeps it times (D46), the one-CPU parts run in one lone worker
  (D40), and the checksum covers each part's name and spread (D47); it is
  re-pinned to `cd057ad050d3ab64`. Locally (16 CPUs) `mise run
  host:runner-speed` takes 5.6 to 7.4 s, with all-core 0.57 to 0.90 s,
  single-core 0.058 to 0.066 s and memory 0.023 to 0.024 s a repeat. The
  second experiment, `speed-calibration-ubuntu-2`, waits for this change
  to merge to `main`, and the macOS live check runs with it.
- When reading `speed-calibration-ubuntu-2`, record for each part whether
  its guard band comes from one repetition's single outlier repeat, as both
  widest spreads in the first experiment did, by comparing `highest -
  figure` with `figure` for each repetition: an excess that stays about
  the same whatever the figure points to stalls of a fixed length, which a
  part's median ignores but its guard band does not. The all-core part is
  unchanged, so an all-core fail is not new evidence on its own. If an
  ubuntu probe step exceeds 20 s, the experiment is still read, and the
  step times go to the user before Phase 6 starts.
- The second experiment, `speed-calibration-ubuntu-2`, ran on 2026-12-24
  (UTC): 10 warm repetitions per arm of `test-integration` on
  `ubuntu-latest`, base and candidate `9435838d` (the merge of PR #334),
  runs 51554964779 and 51554964640. Every repetition succeeded, and all 20
  probe lines carried the pinned checksum `cd057ad050d3ab64`.
- Its result is **holds**, on the single-core part. The release guard
  split the repetitions into fast (15, 720.22 to 970.35 s) and slow (5,
  1087.29 to 1127.39 s). Single-core's gap, 0.0141 s, is 3.13 guard bands
  against a guard band of 0.0045 s, beyond twice it by 0.0051 s. All-core
  falls short again (gap 0.0545 s, 0.17 guard bands against 0.3116 s), and
  memory's groups overlap by 0.0888 s. The ubuntu entry, classes fast
  (0.0474 to 0.083 s) and slow (0.0881 to 0.1087 s), is written to
  `runner_speed_calibration.toml`, and `test_committed_calibration.py`
  covers it.
- Stalls: every part's guard band comes from one repetition's single
  outlier repeat. For all-core, five more repetitions in both groups carry
  excesses of 0.18 to 0.27 s on figures from 0.76 to 1.07 s, the
  fixed-length stalls of the first experiment. Single-core's next largest
  excess is 0.0019 s against the band's 0.0043 s.
- The probe step took 8 to 16 s, within the 20 s budget (D44): fast
  runners 8 to 14 s, slow runners 13 to 16 s.
- The macOS live check is still deferred, by the coordinator's
  instruction to run ubuntu only.

---

## Phase 6: Judge the Arms Within Speed Classes

### Overview

`measure:compare-ci` places every admitted job of the stratum in a speed
class, and judges each class on its own. It applies the failed-task and lane
test-count guards over the whole stratum, reorders the verdicts, and writes
comparison document version 2. Today's pooled rule survives only behind the
explicit `--pooled-stratum` flag (decision 27). This phase merges only after
Phase 5 holds or observes one group.

### Changes Required:

#### 0. Refactors under the existing tests

These come first, each with today's tests passing unchanged:

- `LeftOutReason` moves from `comparison.py` into
  `tasks/shared/ci_timing/left_out.py`. `Stratum` and
  `cpu_count_reason_to_leave_out` move into
  `tasks/shared/ci_timing/stratum.py`, which imports `left_out.py`;
  `InvalidStratumError` stays in `errors.py`. `comparison.py` re-exports
  nothing, so the importers change to the new modules: `tasks/measure.py`,
  `comparison_report.py`, `baseline_inventory/figures.py`,
  `baseline_inventory/index_document.py`, and the tests
  `test_comparison.py`, `test_comparison_report.py`, `test_set_figures.py`,
  `test_compare_ci_golden.py`, `baseline_inventory/test_figures.py` and
  `baseline_inventory/test_assembly.py`. An import-only edit to a test
  still counts as the test passing unchanged.
- The three gatherers are public, in
  `tasks/shared/ci_timing/figure_gathering.py`, so `comparison`,
  `comparison_pooled` and `set_figures` each depend on a named interface,
  not on another module's internals.
  Dependencies then run one way: `comparison` → `speed_classes` →
  `calibration_file` and `stratum` → `left_out`.
- `_gather` splits into three composable parts:
  `gather_job_and_task_figures`, `gather_lane_counts` and
  `gather_critical_path`. `set_figures` composes all three, as today.
- Today's `compare_arms` body moves unchanged into `compare_arms_pooled`
  in `tasks/shared/ci_timing/comparison_pooled.py` (Change 2a), composing
  all three parts as today and sharing `comparison.py`'s gatherers and
  document models.

#### 1. Placement

**File**: `tasks/shared/ci_timing/speed_classes.py` (new)
**Changes** (decision 20):

- `SpeedLeftOutReason(StrEnum)`, with `SPEED_NOT_REPORTED`,
  `CALIBRATED_ON_ANOTHER_PROBE`, `RUNNER_LABEL_NOT_CALIBRATED`,
  `UNCLASSIFIED` and `BEYOND_CLASS_SPANS`, and
  `sets_recalibration_needed`, true for the second and the last.
- `SpeedLeftOut`, a tagged union whose variants each fix their own
  reasons with a `Literal`:
  - `SpeedNotReported(not_reported)`;
  - `NotCalibratedFor(reason: Literal[CALIBRATED_ON_ANOTHER_PROBE,
    RUNNER_LABEL_NOT_CALIBRATED])`;
  - `NotPlaceable(reason: Literal[UNCLASSIFIED, BEYOND_CLASS_SPANS],
    classifying_figure, nearest_spans)`.
- `Placed(speed_class)` and `LeftOutForSpeed(speed: SpeedLeftOut)`.
- `RunnerSpeedClassification`, a `Protocol` with `place(job)`, which
  `compare_arms` and the harness take.
- `CalibratedClassification`, built from a `CalibrationEntry`, implementing it.
  It compares with `exactly()`.
- `UncalibratedClassification`, implementing it.
- `classification_for(stratum, calibration_file)`.

#### 2. The comparison

**File**: `tasks/shared/ci_timing/comparison.py`
**Changes**:

- In `left_out.py`, `LeftOutReason` gains two members:
  `LEFT_OUT_FOR_SPEED` and `PATH_SPANS_SPEED_CLASSES`. A `LeftOut` whose
  reason is `LEFT_OUT_FOR_SPEED` carries `speed: SpeedLeftOut`, defined in
  `speed_classes.py` (Change 1), and leaves its own `not_reported` empty,
  so the record's reason is held once. A model validator ties `speed` to
  `LEFT_OUT_FOR_SPEED` both ways.
- `compare_arms` gains `classification: RunnerSpeedClassification`. Admission through `Stratum` is unchanged.
- `compare_arms` reads as a short pipeline:
  1. admit the runs, as today;
  2. place each admitted job (`_ClassedRun`); jobs left out for speed are
     listed as `LEFT_OUT_FOR_SPEED` with their `SpeedLeftOut`;
  3. `_judge_class(...) -> SpeedClassComparison` per class, composing
     `gather_job_and_task_figures` and `gather_critical_path` over the
     jobs placed in it;
  4. `_test_count_guard(...)` over every admitted job;
  5. `_failing_tasks`, unchanged, since it already reads every candidate
     job;
  6. `_overall_verdict(...)`.
- The figures under test that count as present (`_check_present`) come from
  every admitted job, whatever its placement, so a figure whose every job is
  left out for speed gives "too few runs", never an unknown-figure refusal.
- `_critical_path_class(run)` follows decision 21.
- `_test_count_guard` composes `gather_lane_counts` over every admitted
  job, whatever its placement, with its own `lanes_ran` over those jobs. It
  keeps today's lane semantics: a candidate run without the lane gives 0, a
  lane moved to another job of the OS has not fallen, a matrix leg is not
  absent from the other, a lane cut short by a failing sibling gives no
  value, and a count not reported is left out. It differs from today only
  in judging a lane once the baseline has at least one count (decision 6):
  - a candidate count below the baseline's lowest is a regression;
  - a lane no admitted candidate job ran is "absent from the candidate";
  - a lane that admitted candidate jobs ran, but none with a reported
    count, is listed in `test_count_not_judged`;
  - a lane only the candidate ran is not judged by the guard.
- `_overall_verdict` gives:
  1. **rejected**: a failing task, a test-count regression, or a class
     whose `ClassVerdict` is rejected;
  2. **too few runs**: no class judged;
  3. **accepted**: every judged class accepted;
  4. **within noise**.
- The document is version 2, with its judgement as a tagged union:

  ```python
  class SpeedClassComparison(RecordModel):
      speed_class: str
      baseline_runs: int
      candidate_runs: int
      baseline_needs: int
      candidate_needs: int
      spreads: tuple[FigureSpread, ...]
      regressions: tuple[Regression, ...]
      not_judged: tuple[NotJudged, ...]
      verdict: ClassVerdict

  class CalibrationSource(RecordModel):
      path: str
      sha256: str
      runner_label: str
      classifying_part: ProbePart

  class PerSpeedClassJudgement(RecordModel):
      kind: Literal["per speed class"] = "per speed class"
      calibration: CalibrationSource | None
      speed_classes: tuple[SpeedClassComparison, ...]
      test_count_regressions: tuple[Regression, ...]
      test_count_not_judged: tuple[NotJudged, ...]
      recalibration_needed: bool

  class PooledJudgement(RecordModel):
      kind: Literal["pooled across speed classes"] = (
          "pooled across speed classes"
      )
      spreads: tuple[FigureSpread, ...]
      regressions: tuple[Regression, ...]
      not_judged: tuple[NotJudged, ...]

  class ArmComparison(RecordModel):
      schema_version: Literal[2] = COMPARISON_DOCUMENT_VERSION
      stratum: Stratum
      figure_under_test: str
      qualifying_only: bool
      baseline_runs: tuple[str, ...]
      candidate_runs: tuple[str, ...]
      judgement: Annotated[
          PerSpeedClassJudgement | PooledJudgement,
          Field(discriminator="kind"),
      ]
      left_out: tuple[LeftOut, ...]
      failing_candidate_tasks: tuple[FailingTask, ...]
      verdict: Verdict

      pooled_across_speed_classes: bool
  ```

  `calibration` is `None` only in an uncalibrated stratum (decision 33).
  `pooled_across_speed_classes` is a stored field, because `RecordModel`
  forbids extra keys and a serialised computed field would not validate
  back. A model validator ties it to `judgement.kind` both ways, so the
  JSON carries the marker decision 27 requires, no mixed shape can be
  built, and every document round-trips. The figure under test's spread in each class gives each arm's
  lowest, median and highest judged timing.
- `set_figures` keeps today's figures; only its gathering is composed from
  the split parts.

#### 2a. The pooled mode (decision 27)

**File**: `tasks/shared/ci_timing/comparison_pooled.py` (new)
**Changes**:

- `compare_arms_pooled(baseline, candidate, stratum, figure_under_test, *,
  qualifying_only)` is today's rule, moved unchanged in Change 0. It keeps
  today's verdict order (too few runs before a failed task), today's lane
  figures with their 5-run minimum, and today's admission, with no speed
  placement.
- Its document is the version 2 `ArmComparison` with a `PooledJudgement`
  holding today's `spreads`, `regressions` and `not_judged`.
- `compare_arms` never calls `compare_arms_pooled`, and no verdict of it
  falls back to pooling.

#### 3. The report and the task

**Files**: `tasks/shared/ci_timing/comparison_report.py`, `tasks/measure.py`
**Changes**:

- In an uncalibrated stratum, the report opens with `stratum not
  calibrated: every runner is judged as one class` (decision 33).
- The report prints, per class:
  - its runs per arm;
  - its spreads;
  - its verdict;
  - its regressions, or, when too thin, the runs each arm needs and, until
    Phase 7 merges, `to top it up, raise the experiment's --repetitions by
    <the largest need> and re-run ci-experiment:push`. Phase 7 changes this
    line to `re-run ci-experiment:push; it tops up the class nearest its
    target`.

  Then come the test-count guard and the left-out list. A left-out line for
  `UNCLASSIFIED` or `BEYOND_CLASS_SPANS` gives the classifying figure and
  the nearest class spans, for example `unclassified: all-core 1.4200 s,
  between fast (up to 1.3000 s) and slow (from 1.5500 s)`. Then come the
  failing tasks.
- When no class is judged, a line before the verdict counts the left-out
  jobs by reason per arm, for example `no class judged: 10 baseline and 10
  candidate jobs left out as speed not reported`.
- When `recalibration_needed`, a line names the jobs and figures that set
  it, and points to `measure:calibrate-speed` and the README's "Runner
  speed calibration" subsection. A runner label not calibrated never sets
  it.
- The overall verdict line stays `Verdict: <verdict>`.
- `compare_ci` passes `classification_for(stratum,
  load_calibration_file(RUNNER_SPEED_CALIBRATION_FILE))`, the path a module
  constant that tests monkeypatch. Its help names the per-class judging.
- `compare_ci` gains `--pooled-stratum` (default false). With it, the task
  calls `compare_arms_pooled` and reads no calibration. Its help says it
  judges the whole stratum as one pool by the rule from before speed
  classes, ignoring runner speed, and exists only for the epic's one
  recorded exception. An experiment begun before the probe, such as E1, is
  not judged with it: it is finished and judged from a workspace at its
  base, whose `measure:compare-ci` is the rule it was planned under
  (decision 30).
- A pooled report's first line is `pooled across speed classes: runner speed
  is not judged, so the verdict may have been decided by the runner draw`,
  and its verdict line reads `Verdict: <verdict> (pooled across speed
  classes)`. Otherwise it prints today's report.

#### 4. Tests (red first)

**Files**: `tests/unit/tasks/shared/ci_timing/test_speed_classes.py` (new)
and `test_comparison.py`, with fixtures from E1's figures (decision 18's
`fast` and `slow`). Every test passes its classification explicitly, never
the committed file.

- **Placement** (`test_speed_classes.py`): given classes `fast` and `slow`
  and a guard band, each of these holds on either side of a class:
  - a figure within the observed span, or beyond it by no more than the
    guard band, is placed;
  - a figure exactly on each class span's lowest and highest, read as a
    float from a record, is placed;
  - a figure between the two class spans is unclassified, with its figure
    and nearest spans;
  - a figure past the outermost class span is beyond the class spans, and
    the comparison reports recalibration needed;
  - a job on the label `ubuntu-24.04` is `RUNNER_LABEL_NOT_CALIBRATED`, and
    the comparison does not report recalibration needed;
  - an entry whose `probe_checksum` is not `PINNED_CHECKSUM` leaves every
    job out as `CALIBRATED_ON_ANOTHER_PROBE`, with recalibration needed;
  - a job without a probe line is left out as speed not reported, and so is
    one without a probe line on another label (rule 1 before rule 3);
  - a job on another label against an entry on another probe is
    `CALIBRATED_ON_ANOTHER_PROBE` (rule 2 before rule 3), so recalibration
    is asked for;
  - parametrised over every `SpeedLeftOutReason`,
    `sets_recalibration_needed` is true exactly for
    `CALIBRATED_ON_ANOTHER_PROBE` and `BEYOND_CLASS_SPANS`.

  In an uncalibrated stratum, every reported figure is placed in `every
  runner (uncalibrated)` and nothing is unclassified.
  `classification_for` over a file holding only an ubuntu entry returns an
  `UncalibratedClassification` for 3-CPU macOS, and the ubuntu entry for ubuntu.
- **E1's draw** (baseline 6 fast and 4 slow, candidate 3 fast and 7 slow,
  with in-class medians as E1 measured them): too few runs. The fast class
  is short by 2 candidate runs and the slow class by 1 baseline run, and no
  regression is named.
- **Equal arms, uneven draw**: at least 5 runs per arm in both classes,
  release-guard spanning E1's ranges with E1's medians, everything else
  equal, and more slow runs in the candidate. The verdict is within noise,
  with no regression, while a pooled computation over the same values would
  put the candidate median more than 5% up. The test asserts the pooled
  figure, to show why.
- **One class judged**: 6 runs per arm in the fast class, with the candidate
  median below the baseline minimum; 2 baseline and 3 candidate slow runs.
  The verdict is accepted on the fast class alone, and the slow class is too
  thin, short by 3 baseline and 2 candidate runs.
- **Thin and empty classes**: a class with 0 baseline and 3 candidate runs
  is too thin, needing 5 and 2. In a three-class calibration, a class with
  no runs in either arm is not listed.
- **Rejected** names the class and the figure for each of: a task more than
  5% up in one judged class, a crate count more than 5% up, and a job
  median above the baseline maximum.
- **Every judged class accepting** is accepted; one accepting and one within
  noise is within noise. `_overall_verdict`'s mapping is pinned for each
  combination of class verdicts and guards.
- **All left out**: a task figure under test whose every job is speed not
  reported gives too few runs, with those jobs left out, and the report's
  "no class judged" line counts them by reason per arm.
- **Failed tasks**: a candidate run with a failed task, in a too-thin class
  or left out for speed (each speed reason), with no class judged, is
  rejected. This flips
  `test_a_failed_task_in_too_few_runs_is_listed_but_judges_nothing` into
  `test_a_failed_task_rejects_even_when_no_class_is_judged`, a deliberate
  change of behaviour.
- **Test-count guard** (decision 6). Today's lane tests are retargeted at
  the per-class `compare_arms`, asserting `test_count_regressions`:
  - `:349` (a run's count sums its admitted jobs of the OS), `:570` (a
    fallen lowest count is rejected), `:857` (a job whose log was not read
    gives no lane value), `:1620` (each repetition counts its own lane) and
    `:1653` (a repetition without the lane counts zero);
  - `:586` (equal lowest is no fall), `:594` (absent from the candidate),
    `:610` (absent from one candidate run falls to zero), `:623` (moved to
    another job), `:647` (matrix leg), `:719` and `:759` (a job the
    stratum's admission leaves out gives no value), `:783` (cut short by a
    failing sibling) and `:926` (a count not reported is left out) keep
    their expectations, moved into the guard's fields;
  - `:667` (`test_a_lane_is_judged_only_with_5_runs_admitting_a_job_of_its_os`)
    is inverted into
    `test_the_test_count_guard_judges_a_lane_with_fewer_than_5_runs`, a
    deliberate change of behaviour.

  New guard tests:
  - A fast-class candidate run whose lane count is below the stratum's
    baseline lowest, which lies in the slow class, is rejected.
  - One below the fast-class baseline's lowest but not the stratum's is not
    rejected by the guard.
  - A candidate run left out for each speed reason, whose lane count is
    below the baseline's lowest, is rejected. So a speed reason never
    removes a lane from the guard.
  - With 2 runs per arm, a fallen count is rejected.
  - A lane the baseline ran in one class and no admitted candidate job ran,
    in any class or left out for speed, is absent from the candidate and
    rejected; a lane that ran only in speed-left-out candidate jobs is not
    absent.
  - A lane only the candidate ran gives no guard regression.
  - A lane whose candidate jobs ran it with no reported count is listed in
    `test_count_not_judged`, and nothing raises.
- **Every other existing `compare_arms` test**, of job, task, crate and
  critical-path figures only, is kept against the per-class `compare_arms`
  with an uncalibrated classification, its expectations moved into the one
  class's fields. Lane expectations are only ever the guard's.
- **Post-merge**: before- and after-merge `main.yml` fixture records whose
  figures fall in two classes, one with fewer than 5 on one side. The other
  class is judged alone, that one is reported too thin, and each side's runs
  per class are printed. Before-merge records built from pre-probe copies
  are left out as speed not reported and never pooled.
- **Shell-form jobs**: over probe-bearing records, `job:CI passed` is left
  out as speed not reported in every run, so it gives too few runs.
- **Critical paths**: a macOS path whose jobs lie in two classes is left out
  as `PATH_SPANS_SPEED_CLASSES`; one with a path job speed not reported is
  left out with that reason; one whose jobs all lie in `slow` appears only
  in the slow class's spreads.
- **Document**: it carries each class with runs per arm, each arm's lowest,
  median and highest of the figure under test, the verdict and the
  regressions, the calibration's path and sha256, and `schema_version` 2.
  A per-class document serialises `pooled_across_speed_classes: false`.
  `test_it_round_trips` (`test_comparison.py:1458-1461`) runs over a
  per-class and a pooled document, and a document whose marker disagrees
  with its judgement is refused.
- **Report**: the uncalibrated line in an uncalibrated stratum; the
  recalibration line naming its jobs and figures and pointing to
  `measure:calibrate-speed`; the unclassified line with its figure and
  spans; the too-thin class's top-up line in its Phase 6 wording.
- **Baseline inventory**: `set_figures` over runs with mixed speed readings
  gives the same figures as before. Its existing tests pass unchanged.
- **The pooled mode** (`test_comparison_pooled.py`, new, written first, as
  the safety net for the move in Change 0):
  - Today's `compare_arms` tests run against `compare_arms_pooled` with
    their expectations unchanged. Where a test's expected judgement is the
    same in both modes, one test is parametrised over both entry points,
    through an adapter that reads the figures from either judgement shape;
    only behaviour the modes deliberately differ on has separate tests. So
    the old rule's verdicts, regressions, figures not judged, spreads and
    left-out lists are reproduced, including
    `test_a_failed_task_in_too_few_runs_is_listed_but_judges_nothing`
    and the lane 5-run minimum as they are today.
  - The "equal arms, uneven draw" fixture, pooled, is rejected with the
    release-guard regression that the per-class rule does not name.
  - A job whose speed is not reported, unclassified or beyond the class
    spans is compared, not left out, when pooled.
  - Every pooled document has a `PooledJudgement` and serialises
    `pooled_across_speed_classes: true`.
- **The flag** (`test_measure.py`):
  - With `--pooled-stratum`, the report opens with the pooled warning, its
    verdict line is `Verdict: <verdict> (pooled across speed classes)`, and
    the JSON carries `pooled_across_speed_classes: true`.
  - The pooled golden texts below match today's `records-ubuntu.txt`,
    `records-macos.txt` and `copies-ubuntu.txt` line for line, apart from
    the added opening line and the amended verdict line.
  - Without the flag, the same records give a per-class document whose
    `pooled_across_speed_classes` is false, so pooling is never silent.
  - The flag has help, covered by the each-argument-has-help test.

#### 5. Golden and version bumps

Comparison document version rule (PP-1020 decision 4): a shape change bumps
`schema_version`. An autouse fixture in `test_measure.py` points
`RUNNER_SPEED_CALIBRATION_FILE` at an absent path for every compare-ci
test, goldens included, and a test that wants a calibration points it at a
fixture. Only `test_committed_calibration.py` reads the committed file. Regenerate and review:

- `tests/unit/tasks/fixtures/ci-timing/comparison-example.json` and its test
  (`test_comparison.py:1397-1464`);
- `test_measure.py:4712-4840`, for the JSON key order and
  `schema_version == 2`;
- `compare-ci-golden/records-ubuntu.json` and `.txt`, and
  `records-macos.json` and `.txt`. These are built from doubles with
  reported speed and an absent calibration file, so they show the
  uncalibrated line and one `every runner (uncalibrated)` class judged.
- `compare-ci-golden/records-ubuntu-calibrated.{json,txt}` (new), from the
  same doubles with the fixture calibration
  `fixtures/ci-timing/runner-speed-calibration.toml` (new), whose `fast`
  class holds the doubles' 1.0 s, so they show `fast` judged.
- `compare-ci-golden/copies-ubuntu.json` and `.txt`. These are built from
  pre-probe fixture copies with the fixture calibration, so every job is
  left out as speed not reported and the verdict is too few runs. That is
  the deliberate pin for "copies saved before the probe".
- `test_comparing_ci_runs_is_documented` (`test_measure.py:1443-1463`), and
  its phrases in `tasks/README.md`, for the new verdict order and per-class
  wording, for `--pooled-stratum` and the exception it serves, and for
  `pooled_across_speed_classes`.
- `compare-ci-golden/pooled-records-ubuntu.{json,txt}`,
  `pooled-records-macos.{json,txt}` and `pooled-copies-ubuntu.{json,txt}`
  (new). Each text is today's golden text with the opening line added and
  the verdict line amended.

The baseline inventory and index digests are unchanged, because
`set_figures`' figures are. The record version is unchanged in this phase:
no record reason is added here (decision 13).

#### 6. README, the ledger and the epic

**Files**: `tasks/README.md`, `meta/measurements/PP-1014-experiment-ledger.md`,
`tests/unit/tasks/test_experiment_ledger.py`,
`meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
**Changes**:

- In "#### CI timing", the "Comparing runs." paragraph and "The decision
  rule." paragraph cover:
  - placement and the left-out reasons, and that the shell-form jobs never
    run the probe, so their figures are always left out;
  - per-class judging, with thin classes and the runs needed;
  - the whole-stratum guards, keeping today's caveat that a failed task
    rejects even in a run `--qualifying-only` left out;
  - the new verdict order;
  - the uncalibrated line and the recalibration line;
  - document version 2, replacing the documented `schema_version` 1, and
    the list of the document's fields with version 2's: the judgement,
    per speed class or pooled, with its calibration source, classes,
    test-count guard and `recalibration_needed`, and
    `pooled_across_speed_classes`;
  - `[--pooled-stratum]` in the "Comparing runs." usage block;
  - in the paragraphs after "Comparing runs.": figures reported per class
    per arm, lanes judged only by the guard, the new goldens, and that a
    pre-probe experiment or run set is judged with `measure:compare-ci`
    from a workspace at its base;
  - that macOS strata are one class by design, so the uncalibrated line is
    expected there, while on ubuntu it means the committed entry is
    missing;
  - `--pooled-stratum`: what it does, that it is never the default, that
    its output says the comparison was pooled, and that it exists only for
    the exception the epic records for PP-1017, whose ledger entry says the
    comparison was pooled.
- The "Runner speed calibration" subsection gains "when a comparison
  reports it" as a reason to recalibrate.
- The ledger's "Iteration" template gains a "Speed classes" field: each
  class's runs per arm, judged or too thin, and the calibration's sha256;
  or "pooled across speed classes" when `--pooled-stratum` was used. Its
  post-merge field records each side's runs per class. The template test
  pins both.
- Check PP-1014's "Stratification" and "Decision rule" bullets against the
  shipped rule. Amend them only where they differ, and sync PP-1014 if
  amended.

### Success Criteria:

#### Automated Verification:

- [x] Comparison tests pass: `mise run test:unit:tasks --filter "comparison or compare_ci or speed_classes"`
- [x] Measure task tests pass: `mise run test:unit:tasks --filter test_measure`
- [x] Ledger template test passes: `mise run test:unit:tasks --filter experiment_ledger`
- [x] Baseline inventory tests pass unchanged: `mise run test:unit:tasks --filter baseline_inventory`
- [x] Read-only CI checks pass: `mise run check`
- [x] Full suite passes: `mise run`

#### Manual Verification:

- [x] `measure:compare-ci --os ubuntu` over the calibration experiment's two
      arms prints each class with runs per arm and a verdict. A/A arms
      should be within noise or too few runs, never rejected.
- [x] Over E1's runs, every job is left out as speed not reported, and the
      verdict is too few runs, not rejected, with the "no class judged"
      line.
- [x] Over two probe-bearing `main` runs sets, the report prints each side's
      runs per class.
- [x] As a check of the mode, not a judgement of E1,
      `measure:compare-ci --pooled-stratum --os ubuntu` over E1's runs
      reproduces E1's recorded verdict (rejected), and prints the pooled
      warning and the pooled verdict line.

#### Implementation notes:

- Built in nine commits, each green: the stratum and left-out reasons
  moved to modules of their own; the gatherers made public in
  `figure_gathering.py`; today's rule moved unchanged into
  `compare_arms_pooled`; the calibration file's path and digest; placement
  (`speed_classes.py`); the per-class comparison with document version 2,
  its report and goldens; `--pooled-stratum`; and the docs (D48 to D59).
- `test_comparison.py` runs every test whose judgement both rules share
  over both entry points, through a `Judged` adapter, so no separate
  `test_comparison_pooled.py` was written; tests where the rules differ
  are pinned once each (`TestPooledAndPerClassRulesDiffer`). Today's lane
  tests that assert lane spreads stay pooled-only, each with a per-class
  sibling asserting the guard. A job whose log was not read reports no
  runner speed either, so per class it is left out for its speed rather
  than for its task values.
- The pooled goldens' texts were made from the version 1 goldens with the
  pooled warning added and the verdict line amended, and the pooled
  report reproduces them byte for byte.
- PP-1014's "Stratification" and "Decision rule" bullets already agree
  with the shipped rule, so the epic is unchanged.
- Manual checks, run on 2026-12-24 (UTC) offline from saved copies:
  - `speed-calibration-ubuntu-2` (51554964779 against 51554964640,
    `task:… /test:integration:release-guard`): every repetition is placed
    (fast 9 baseline and 6 candidate, slow 1 and 4), so none falls
    outside every class. The fast class is **rejected**, on
    `deps:install:python` (median 1.27 s to 1.445 s) and
    `test:integration:hooks` (21.27 s to 22.55 s); slow is too thin.
    Pooled, the same arms are rejected on 8 task figures, the release
    guard's among them (870.705 s to 949.49 s). So within a class the
    5% task rule still rejects this A/A pair on two small, noisy tasks;
    the check's expectation (never rejected) does not hold, and is left
    unticked for the user's decision. The decision rule was not changed.
  - After the user's decision to add a 2 s floor (D76), the same
    comparison, run offline on 2026-12-24, is **within noise**: fast 9
    baseline and 6 candidate runs, within noise; slow 1 and 4, too thin;
    so the check is ticked. Pooled, it is still rejected, as the pooled
    rule keeps no floor.
  - `speed-calibration-ubuntu-1` ran the probe before its re-pinned
    checksum, so all 20 repetitions are left out as speed not reported
    (checksum differs), and the verdict is too few runs.
  - E1 (`e1-release-guard-ubuntu`, from the `pp-1043` workspace's saved
    copies, read-only): every repetition is left out as speed not
    reported, "no class judged: 10 baseline and 10 candidate jobs left
    out as speed not reported", too few runs. With `--pooled-stratum`
    it is rejected as recorded (release guard 885.12 s to 1095.715 s),
    with the pooled warning and verdict line.
  - `main` runs 51498542558/4 against 51522550007/2 (`job:Run unit tests
    (ubuntu-latest)`): each side's runs per class are printed (baseline
    slow 1, candidate fast 1). `Run E2E tests (ubuntu-latest)` runs on
    `ubuntu-24.04` and the arm smoke job on `ubuntu-24.04-arm`, so both
    are left out as runner label not calibrated; `CI passed` as speed
    not reported. Fetching the two copies took 64 API requests, as both
    runs were still awaiting approval and were read with per-job logs.

---

## Phase 7: Top Up a Thin Class

### Overview

`ci-experiment:push` counts each arm's settled repetitions per speed class
of each experiment stratum. It waits on pending ones, tops up the class
nearest its target, and stops at a cap of three times the target per arm. An
A/A experiment keeps today's landed count (decision 31).

**This phase starts only after PP-1062 merges** (its Phase 2 gives
`RepetitionOutcome` per repetition and the settled count), and after Phase
6. It must merge to `main` before any experiment relies on it.

PP-1062's remaining phases change the same files: `generator.py` and the
generated-workflow sweep in `test_generator.py` (its decision 13), and
`push.py`, `test_push.py` and `push_world.py` (its shortage stop and
request-limit tests). The PP-1062 tests this phase moves, and how, are
listed under Tests.

### Changes Required:

#### 1. Strata and class counts in the harness

**Files**: `tasks/ci_experiment/speed_class_counts.py` (new),
`tasks/shared/ci_timing/stratum.py`, `tasks/ci_experiment/design.py`
**Changes**:

- `Stratum.of_runner_os(label)` follows decision 25, and
  `experiment_strata(oses)` maps the experiment's OS labels through it.
- `ClassCounts`: for each stratum, class and arm, the repetition numbers
  landed in that class. It is built from PP-1062's settled outcomes, with
  each repetition's job placed through `classification_for(...).place(job)`.
  Settled repetitions left out for speed land in no class, and neither do
  those PP-1062 counts as not landed.
- `target_met(stratum)`: some class holds the target in every arm.
- `shortfall(arm, class) = max(0, target - landed)`.
- `class_to_top_up(stratum)`: the smallest summed shortfall, with the faster
  class on a tie.
- `wanted_push(arm)`: the largest shortfall in each unmet stratum's class to
  top up.
- `room_under_cap(arm)` follows decision 28, where `landed` is the count of
  distinct repetition numbers PP-1062 counts as landed, whatever their
  class.
- The arm's actual push is `min(wanted, room)`.
- Each repetition's job is first admitted through
  `Stratum.reason_to_leave_out`, then placed (decision 25).
- The target policy is chosen once per push (decision 31):
  `SpeedClassTarget` over `ClassCounts`, or `LandedCountTarget`, today's
  landed count per arm, for an A/A experiment.

#### 2. The port

**Files**: `tasks/ci_experiment/push.py`, `tasks/ci_experiment/commands.py`
(`_live_ports`), `tasks/ci_experiment/speed_records.py` (new adapter)
**Changes**:

- `ExperimentPorts.repetition_speeds` follows decision 24. The adapter
  matches repetition jobs by `repetition_job_name(branch, os, n)`.
- `speed_records.py`, `speed_class_counts.py` and the `ci_timing` modules
  they import stay outside the gate's closure.
- `ExperimentPorts` also gains `speed_classification`, which yields each
  stratum's `RunnerSpeedClassification`. `_live_ports` builds it from the
  committed file; `push_world.py` supplies a fixture calibration by
  default, so no `ci_experiment` test reads the committed file.

#### 3. The push

**Files**: `tasks/ci_experiment/push.py`, `tasks/ci_experiment/commands.py`
**Changes**:

- `_awaited_before_pushing` replaces `_awaited_before_macos_pushes`
  (decision 26).
- `_next_attempt` sizes the attempt by the arm's actual push, from
  `ClassCounts`, instead of `lacking_toward`.
- `NothingToPush` is returned when every stratum's target is met. Its line
  says the target is met in a speed class of every stratum, and to raise
  `--repetitions` to add more.
- `ClassesTooThin` follows decision 23, and `report_of` prints it.
- `RepetitionsCannotBePlacedError` and `RepetitionsNotLandingError` follow
  decision 32, and are registered refusals.
- `alternating_arm` follows decision 28.
- The progress lines print the class counts per arm and the calibration's
  sha256, and so do the `NothingToPush` and `ClassesTooThin` reports.
- Every push opens with its target line, for example `target: 5 landed
  repetitions per arm in one speed class of each stratum, at most 15 per
  arm`, so a slug begun before Phase 7 shows the changed meaning on its
  next push.
- The too-thin line of `measure:compare-ci`'s report takes its Phase 7
  wording.
- The `--repetitions` help becomes "Landed repetitions each arm should
  reach in one speed class of each stratum; pushes at most three times
  this per arm". The task's docstring says every push waits for pending
  repetitions, so to run it in the background.
- `ci-experiment:runs` keeps its landed-repetitions summary; class counts
  are push's.

#### 4. Tests (red first)

**Files**: `tests/unit/tasks/ci_experiment/test_speed_class_counts.py` (new),
`test_push.py`, `test_commands.py`, with `push_world.py` extended so
`FakeGitHub` serves repetition-job records with probe figures, through a
fake `RepetitionSpeeds`:

- **Strata**: `Stratum.of_runner_os` maps `ubuntu-latest`, `macos-latest`
  and `macos-15-intel` as decision 25 says, every OS the generator supports
  maps to a stratum, and a 4-CPU macOS job lands in no class.
- **Choosing the class**:
  - With a target of 5 and E1's landed draw, the push tops up the slow
    class: 1 baseline repetition and no candidate repetition.
  - With equal shortfalls in the fast and slow classes, it tops up the fast
    class.
  - With one class holding 5 in every arm, it pushes nothing.
- **Across strata**: an arm short by 2 on ubuntu and by 1 on 3-CPU macOS
  pushes 2.
- **The cap**:
  - An arm 2 below its cap, whose shortfall in the class topped up is 3,
    pushes 2.
  - An arm with 16 landed against a target of 5 has no room and pushes
    nothing; nothing negative reaches `_next_attempt`.
  - Every arm's actual push 0 with the target unmet returns
    `ClassesTooThin`, reporting the cap and each class's counts per arm,
    with a line that differs from "nothing to push".
  - With two strata, an arm capped on ubuntu while the other arm still has
    room and a macOS shortfall pushes that arm, not `ClassesTooThin`.
  - With `--arm baseline`, the baseline at its cap, the target unmet and
    the candidate with room and a shortfall, push reports that the
    candidate can push, not `ClassesTooThin`. With both arms short and at
    their caps, `--arm baseline` gives `ClassesTooThin`, whose command
    raises the cap.
  - A repetition that ran on ubuntu and 3-CPU macOS takes one place under
    the cap.
- **Alternation** (decision 28): a larger candidate push picks the
  candidate; equal pushes pick the baseline; an arm at its cap is not
  picked while the other has a positive push.
  `test_re_running_after_a_rejection_alternates_from_the_arm_behind`
  (`test_push.py:1262`) is rewritten to the shortfall rule, a deliberate
  change of behaviour.
- **Landing in a class**:
  - A repetition PP-1062 counts as not landed lands in no class and takes no
    room under the cap.
  - A settled repetition whose speed is not reported, or that is
    unclassified or beyond the class spans, lands in no class and takes
    room.
- **Stopping** (decision 32):
  - An arm with 5 settled repetitions on ubuntu, all
    `RUNNER_SPEED_CHECKSUM_DIFFERS`, against a target of 5, is refused with
    `RepetitionsCannotBePlacedError` naming that reason and its remedy, and
    pushes nothing. The remedy line is pinned for every reason,
    parametrised. With three `BEYOND_CLASS_SPANS` and two
    `NO_RUNNER_SPEED_LINE` repetitions, the refusal names the commonest and
    gives the recalibrate remedy.
  - 4 settled unplaced against a target of 5, and 5 settled with one
    placed, push.
  - Three attempts in a row that land nothing are refused with
    `RepetitionsNotLandingError`; two do not, and neither do three that a
    landing attempt interrupts.
- **A/A experiments** (decision 31): an A/A experiment whose runners the
  calibration cannot place tops up by landed count and stops at
  `--repetitions`, printing the A/A line, and `ClassCounts` is never
  built for it.
- **Admission**: a 4-CPU macOS repetition is left out by the stratum's
  admission and lands in no class, even with an uncalibrated
  classification.
- **Target line**: every push prints its target line first.
- **Signatures**: a malformed default signatures file refuses the push with
  its named refusal.
- **Waiting**: an arm with 2 pending and 13 settled repetitions waits for the
  pending ones, printing the waiting line. If both settle, it counts 15
  against a cap of 15 and pushes nothing. If one is cancelled, it counts
  14, and, with its class 1 short, pushes exactly 1 repetition of that
  arm.
- **Ubuntu waits**: an ubuntu-only experiment now waits for unsettled
  attempts before pushing. This is a deliberate change to the tests that pin
  today's no-wait ubuntu push.
- **API cost**: the request record counts every request the speed records
  make, pinned by a request-count test. Across two consecutive push steps, a
  saved copy of a settled run is never fetched again. A step that reaches
  the request limit during its speed reads pushes nothing.
- **PP-1062's tests**: its shortage-stop test's two baseline attempts are
  re-derived under the shortfall rule; its `test_reaching_the_request_limit_exactly_*`
  and polling request counts gain the speed reads' requests, each
  re-pinned with the reason in the commit.
- **Exit codes** (`test_commands.py`): `ClassesTooThin` exits 0 beside
  `NothingToPush`, and the two new refusals exit 1.
- **Gate closure**: `speed_records`, `speed_class_counts` and their
  `ci_timing` imports are outside `gate_closure(running_harness())`.
- **Help**: the new `--repetitions` help and the docstring are pinned.
- **Calibration digest**: one progress-line test asserts the calibration's
  sha256.

#### 5. README and the epic

**Files**: `tasks/README.md`, PP-1014
**Changes**:

- The README's `ci-experiment:push` section covers: the target per class,
  the class topped up, the cap, the "cap reached" outcome and what to do
  next, the two stopping refusals, calibration experiments, every push
  waiting, and the extra API cost.
- The "macOS alternation" paragraph is rewritten for alternation by actual
  push, and for every push waiting, not only macOS.
- The `--repetitions` paragraph describes a per-class target with a cap of
  three times the target, and that every A/A experiment keeps the landed
  count.
- The "Exit codes." paragraph lists `RepetitionsCannotBePlacedError` and
  `RepetitionsNotLandingError` among the refusals that exit 1, and says
  "cap reached" exits 0 like "nothing to push".
- Check PP-1014's bullets again, and sync if amended.

### Success Criteria:

#### Automated Verification:

- [x] Harness tests pass: `mise run test:unit:tasks --filter ci_experiment`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full suite passes: `mise run`

#### Manual Verification:

- [x] After merge, `ci-experiment:push --dry-run` on the calibration slug
      prints the A/A line and would push nothing, since its target is
      met.
- [x] A live push for a new experiment's thin class pushes the expected arm
      and count, and a re-run once those land reports "nothing to push" or
      the next top-up.
      (Run on 2026-12-25 (UTC) as `top-up-check-ubuntu-1`, described in
      the implementation notes below: after the first 3 repetitions per
      arm the slow class was topped up by 1 baseline and 1 candidate
      repetition, then by 1 candidate repetition twice, and the last
      re-run reported the target met.)
- [x] The request counts printed stay within the hourly limit for a two-run
      top-up.
      (The two-run top-up's pushes made about 16 and 18 requests, and
      each dry run about 17 to 30; the hourly totals the dry runs printed
      rose from 58 to at most 298, E1's polling included, against the
      limit of 1,000.)

#### Implementation notes:

- Built in six commits, each green: `Stratum.of_runner_os`; the class
  counts (`speed_class_counts.py`); the speed records adapter
  (`speed_records.py`); the push's top-up with its target policies, final
  states and refusals (`top_up.py`, `push.py`, `commands.py`); the
  comparison's too-thin wording; and the README (D60 to D75). The policies
  and the final states live in a new `top_up.py`, and `experiment_strata`
  beside the class counts rather than in `design.py` (D67, D74).
- `push_world.py` serves each repetition job's record through
  `FakeRepetitionSpeeds`, on a fast runner of the fixture calibration
  unless a test says otherwise, reserving 4 requests on a run's first
  read; the real adapter's caching and reservation are pinned in
  `test_speed_records.py` over a `FixtureRun` copy.
- Existing tests changed deliberately: the alternation test is rewritten
  to the larger-push rule with a calibrated macOS stratum (one slow
  baseline repetition makes the baseline go first); the landed-count test
  of PP-1062's landing states is now an A/A experiment, the policy that
  keeps landed-or-pending counting; the second command's pre-check test
  became a dry run, since a real second push now waits for the first's
  runs; two tests let their runs complete, as a push behind them now
  waits; and the macOS alternation's final report and the shortage
  test's line filter follow the new report and target line. PP-1062's
  request-limit and polling tests needed no change: none of them reads a
  run with a landed repetition.
- Manual checks, run on 2026-12-24 (UTC) from this workspace before
  merge:
  - `ci-experiment:push --slug speed-calibration-ubuntu-2 --dry-run`
    printed the target line and the A/A line, then "every arm named
    meets the target of 5 repetitions landed or pending (baseline 10
    landed, candidate 10 landed)", pushing nothing.
  - With E1's four ubuntu copies copied (read only) from the `pp-1043`
    workspace into this workspace's `.accelerator-measure/ci/`, so that
    the speed reads made no request, `--dry-run` on
    `e1-release-guard-ubuntu` refused with
    `RepetitionsCannotBePlacedError`: none of the 10 landed baseline
    repetitions can be placed, most because the log has no runner speed
    line. E1 predates the probe, and the remedy then said "fix the
    probe", pointing at the probe rather than at the slug's age; it now
    names the slug's age first (finish from a workspace at the slug's
    base, or start a new slug), as `RunnerSpeedNotProbedError` does on a
    real push, and keeps "fix the probe" for `PROBE_DID_NOT_MEASURE`. The
    copies were removed afterwards.
  - The live top-up and its request counts were not run: no push was
    allowed in this session. They wait for the first experiment after
    merge.
- The live top-up ran after PR #336 merged, on 2026-12-25 (UTC), as
  `top-up-check-ubuntu-1`: `check-build-system` on `ubuntu-latest`,
  `--repetitions 3` (cap 9 per arm), base `e24de304` (the merge of PR
  #336) and candidate `6238d33f`, an empty child of the base. The
  candidate is a distinct commit, so the experiment is not A/A and the
  push counts speed classes; its tree equals the base's, so the arms
  differ only in their runners. `check-build-system` probes its runner
  and withdraws mise's job token, and its repetitions take about 40 s. A
  target of 3 is the smallest that makes a top-up likely; the target line
  printed compare-ci's too-thin warning, as expected below 5, since no
  comparison is judged from this slug.
  - The push was held from 22:37 to 01:30 UTC by the budget's
    real-macOS-job rule: `main`'s run 51679214501 was re-run six times
    while its `Create prerelease` job waited for a macOS runner. When
    the gate admitted pushes, `e1-release-guard-macos-2` already had a
    run in flight, so each arm was pushed with `--arm` into the second
    run slot instead of as a pair.
  - Every push opened with the target line `target: 3 landed
    repetitions per arm in one speed class of each stratum, at most 9
    per arm`, and printed the ubuntu class counts with the calibration's
    sha256 `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`.
  - Pushes, with the class counts (fast, slow) each read first:

    | push | class counts read | pushed | run |
    | --- | --- | --- | --- |
    | 1, `--arm baseline` | baseline 0, 0; candidate 0, 0 | baseline reps 1–3 | 51702322717 |
    | 2, `--arm candidate` | baseline 1, 2; candidate 0, 0 | candidate reps 1–3 | 51703059117 |
    | 3, `--arm baseline` | baseline 1, 2; candidate 1, 2 | baseline rep 4 | 51703731114 |
    | 4, `--arm candidate` | baseline 1, 3; candidate 1, 2 | candidate rep 4 | 51704593356 |
    | 5 | baseline 1, 3; candidate 2, 2 | candidate rep 5 | 51705413437 |
    | 6 | baseline 1, 3; candidate 3, 2 | candidate rep 6 | 51706407896 |
    | 7 | baseline 1, 3; candidate 3, 3 | nothing: target met | none |

  - Top-up arithmetic: after the first 3 per arm the shortfalls were fast
    2 + 2 = 4 and slow 1 + 1 = 2, so the slow class was topped up by 1
    per arm; the dry run's plan, `baseline/2 reps 4-4` and
    `candidate/2 reps 4-4`, was pushed arm by arm. Candidate reps 4 and
    5 landed fast, leaving the slow class short by 1 candidate run and
    the fast class by 2 baseline runs and fewer candidate runs, so each
    re-run pushed exactly 1 candidate repetition and no baseline one.
    Candidate rep 6 landed slow, and the last re-run printed "the target
    of 3 landed repetitions per arm is met in a speed class of every
    stratum" with "to add more, raise --repetitions", and exited 0.
  - Landed repetitions per class: fast baseline 1 (rep 2), candidate 3
    (reps 2, 4, 5); slow baseline 3 (reps 1, 3, 4), candidate 3 (reps 1,
    3, 6). Every repetition succeeded on a 4-CPU runner. Single-core
    figures were 0.0513 to 0.076 s fast and 0.091 to 0.1049 s slow, all
    within the class spans, so none was left out. Probe steps took 7 to
    16 s, within the 20 s ubuntu budget.
  - Requests, from the shared request record less E1's polls every
    30 s: about 12 and 13 for the first two pushes, 16 and 18 for the
    two-run top-up, 25 and 21 for the single-candidate top-ups (each
    including the speed reads of a newly landed run) and 11 for the
    final re-run; each dry run cost about 17 to 30. The hourly totals
    the dry runs printed were 58, 101, 146, 199 and 298, the last with
    E1's own push and polling included, against the limit of 1,000.
- The first bare `mise run` failed only on `test:unit:cli`'s coverage
  floor (every test passed) after Rust coverage data went stale; after
  `cargo llvm-cov clean --workspace` the next bare `mise run`, with the
  2 s floor (D76) in, exited 0.

---

## Testing Strategy

### Unit Tests:

- **The probe**: the median and extremes of its repeats, the warm-up
  discard, the checksum pinned to the workload, rounds that reach the
  workers, independence from cwd and network, the deadline, and the safety
  wrapper.
- **The record**: the contract line readings (timestamp only, mise prefix,
  wrong checksum, absent, not measured, three parts, unknown part, two
  lines), the probe-free execution time and critical path (skipped and
  untimestamped steps included), no probe task figure but the CPU-count
  one kept, and older copies reading as not reported.
- **The workflows**: the generator refusal mutations (timeout included),
  pre-probe slugs, every generated workflow, and the `main.yml` and
  synthetic experiment invariants.
- **The calibration**: the gap rule, guard bands, separation (probe order
  included), the three outcomes, too few warm yet and too cold, ties, class
  names, cold, unusable and did-not-run repetitions, ordering and the 40
  limit, exact arithmetic, the A/A and experiment checks, `--write`, and
  the file's round trip, checksum and refusals.
- **The comparison**: placement rules, precedence and exact edges,
  E1-derived verdicts, thin and empty classes, figures present when every
  job is left out, the whole-stratum guards (today's lane tests retargeted,
  speed-left-out runs, fewer than 5 runs, absence), critical-path classes,
  post-merge class splits, the reports' lines, and the document.
- **The pooled mode**: today's rule reproduced behind `--pooled-stratum`, the
  warning in the report, verdict and document, and no silent pooling
  without the flag.
- **The top-up**: class choice, ties, strata, the cap and its floor,
  alternation, `ClassesTooThin`, the stopping refusals, calibration
  experiments, landing rules, waiting, API cost across steps, exit codes
  and the gate closure.

### Integration Tests:

- `mise run measure:compare-ci` and `measure:calibrate-speed` over fixture
  copies offline (`test_measure.py`).
- `test:integration:measure` keeps passing on both OSes; the probe step in
  `check-measure-harness` exercises the probe on real runners.

### Manual Testing Steps:

1. `mise run host:runner-speed` locally, twice, offline.
2. After Phase 3 merges, read a `main` run with `measure:ci-run`, and check
   probe lines, step times (at most 20 s on ubuntu and on macOS) and
   qualification.
3. Phase 5's calibration and macOS check, as written there.
4. After Phase 6, compare the calibration arms and E1's arms.
5. After Phase 7, a dry-run, then a live top-up.

## Performance Considerations

- The probe's budget is at most 20 s per ubuntu job (D44) and per macOS job (D83),
  checked live in Phases 3 and 5. The all-core pool startup is outside the
  timed repeats, but inside the step's time. Its deadline (60 s) and step
  timeout (2 minutes) bound a hang.
- `calibrate-speed` and the top-up read records built from copies. Copies
  are saved once and reused, and the top-up's requests count against the
  harness's hourly limit.

## Migration Notes

- Saved `record.json` files at version 1 are not upgraded. Rebuild them from
  their copies (`measure:ci-run --offline`). Their jobs read as speed not
  reported.
- Comparisons of runs from before Phase 3's merge leave every job out as
  speed not reported once Phase 6 merges. PP-1017 alone is compared with
  `--pooled-stratum`, and its ledger entry says so.
- Items that add or move a `main.yml` job running `host:cpu-counts` inherit
  the probe invariant once Phase 3 merges. Among them are PP-1017, PP-1024,
  PP-1028 and PP-1030. The invariant pins no job count, so a correctly
  probed new job passes.
- A slug begun before Phase 3 is finished from a workspace at its base, or
  restarted under a new slug (decision 30), and is judged there too, by the
  rule it was planned under. `--pooled-stratum` is for PP-1017 alone.
- A slug in flight when Phase 7 merges changes meaning on its next push:
  `--repetitions` becomes a per-class target with a cap of three times it,
  and every push waits. Its first push says so in its target line.
- Changing the probe workload re-pins `PINNED_CHECKSUM`, after which every
  calibration entry is `CALIBRATED_ON_ANOTHER_PROBE` until recalibrated.

## Golden and Version Bump Summary

| Format | Phase | Version rule | Bump | Files |
|---|---|---|---|---|
| CI run record | 2 | shape change bumps, no upgrade (decision 2) | 1 → 2 | `fixtures/ci-timing/record-example.json`, `example_record()`, `layout-v1/48501144593/attempt-1/record.json`, `layout-v1/50686327383/attempt-1/record.json`, `layout-v1/7/attempt-2/record.json`, `test_record.py` refusal test |
| Run copy layout | 2 | layout change bumps | none (stays 1) | none |
| Comparison document | 6 | shape change bumps (PP-1020 decision 4) | 1 → 2 | `fixtures/ci-timing/comparison-example.json`, `test_measure.py:4712-4840`, `compare-ci-golden/records-ubuntu.{json,txt}`, `compare-ci-golden/records-macos.{json,txt}`, `compare-ci-golden/copies-ubuntu.{json,txt}`, new `compare-ci-golden/records-ubuntu-calibrated.{json,txt}`, new `compare-ci-golden/pooled-*.{json,txt}`, new `fixtures/ci-timing/runner-speed-calibration.toml`, README phrases |
| Baseline inventory / index | 2, 6 | digest per released format (README "format-digests.toml") | none expected | `format-digests.toml` unchanged; re-pin the current index digest only if the index probe moves |
| Calibration file | 4 | shape change bumps `format_version`; one version read, never upgraded (decision 19) | starts at 1 | `tasks/shared/ci_timing/runner_speed_calibration.toml` (written in Phase 5) |
| Ledger templates | 4, 6 | template fields pinned by test | two new kinds (4); Iteration gains "Speed classes" (6) | `meta/measurements/PP-1014-experiment-ledger.md`, `test_experiment_ledger.py` |
| Reference figures | 2 | n/a | unchanged | `reference_figures.toml` |

## References

- Work item: `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Research: `meta/research/codebase/2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class.md`
- Blocker's plan (read-only): `workspaces/harness-landed/meta/plans/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md`
- E1 evidence (read-only): `workspaces/pp-1043/meta/measurements/PP-1014-experiment-ledger.md:75-120`
- Patterns:
  - `tasks/host.py:22-37`, `tasks/shared/ci_timing/cpu_count.py`
  - `tasks/ci_experiment/generator.py:75-81, 166-174`
  - `tests/unit/tasks/cpu_count_report_rules.py`
  - `tasks/shared/ci_timing/accuracy.py:601-625`
  - `tasks/shared/ci_timing/comparison.py:411-837`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: The probe's contract, workload and task live in three modules, by role

- **Decided in**: plan (planning decision 8)
- **Status**: active
- **Alternatives**:
  - one module holding the contract and the workload
  - the workload in `tasks/host.py`
- **Why**: the CI timing reader may import only `tasks/shared`, and
  `host:runner-speed` must run on the build group alone, so the reader
  needs the contract without the workload, and the task the workload
  without anything beyond the stdlib and psutil.
- **Cost**: the pinned checksum sits apart from the workload it pins, held
  together only by a test.
- **Enforced at**:
  - `tasks/shared/ci_log_contract.py` — `class ProbePart(StrEnum):`
  - `tasks/shared/runner_speed_probe.py` — `def workload_checksum(`
  - `tasks/host.py` — `from tasks.shared.runner_speed_probe import (`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_shipped_workload_has_the_pinned_checksum`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_workload_imports_only_the_stdlib_psutil_and_the_contract`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_task_imports_names_from_the_workload_never_the_module`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_probe_needs_only_what_mise_installs`

### D2: Three parts are named, and the workload ships the all-core part alone

- **Decided in**: plan (planning decision 9)
- **Status**: superseded by D38
- **Alternatives**: name only the part that ships, adding the others when
  they are built
- **Why**: growing the workload then changes the checksum and the workload,
  not the line's grammar or the record's shape.
- **Cost**: two part names exist with no workload behind them.
- **Enforced at**:
  - `tasks/shared/runner_speed_probe.py` — `SHIPPED_WORKLOAD: Final = (ProbePart.ALL_CORE,)`
  - `tasks/shared/ci_log_contract.py` — `class ProbePart(StrEnum):`
- **Pinned by**: `tests/unit/tasks/test_host_runner_speed.py::test_the_contract_line_accepts_only_probe_parts`

### D3: The all-core part runs one unit per logical CPU in a spawned pool, and its figure is the median repeat

- **Decided in**: plan (planning decision 10)
- **Status**: active
- **Alternatives**:
  - a `ProcessPoolExecutor`, which cannot be terminated
  - the mean of the repeats, which need not be one of them
  - no warm-up repeat, so worker start-up lands in a timed repeat
- **Why**: a terminable pool lets a deadline kill every worker; the median
  low is always a repeat that happened; the warm-up absorbs the spawn and
  import cost.
- **Cost**: each run spawns as many processes as the runner has logical
  CPUs.
- **Enforced at**:
  - `tasks/shared/runner_speed_probe.py` — `return multiprocessing.get_context("spawn").Pool(`
  - `tasks/shared/runner_speed_probe.py` — `figure=statistics.median_low(timings),`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_part_takes_the_median_repeat_as_its_figure`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_warm_up_repeat_is_timed_and_discarded`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_probe_prints_one_contract_line_from_its_spawned_workers`

### D4: The contract line names each part with its figure, lowest and highest, then the checksum

- **Decided in**: plan (planning decision 11)
- **Status**: active
- **Alternatives**: one line per part
- **Why**: one line is read once, and its checksum covers every part.
- **Cost**: a reader must split the parts group itself.
- **Enforced at**:
  - `tasks/shared/ci_log_contract.py` — `RUNNER_SPEED_LINE: Final = re.compile(`
  - `tasks/shared/runner_speed_probe.py` — `def probe_line(measurement: ProbeMeasurement) -> str:`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_probe_prints_one_contract_line_from_its_spawned_workers`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_contract_line_accepts_only_probe_parts`

### D5: The probe never fails its step, and one 60 s deadline bounds the whole measurement

- **Decided in**: plan (planning decisions 5 and 29)
- **Status**: active
- **Alternatives**:
  - let a workload error fail the job
  - a timeout per repeat
- **Why**: the step runs unconditionally in jobs on `main`, so a probe
  fault must cost a reading, never a job; one budget keeps the step inside
  its timeout however many repeats are slow.
- **Cost**: a broken probe is visible only as `not measured` lines.
- **Enforced at**:
  - `tasks/host.py` — `except Exception as error:  # noqa: BLE001`
  - `tasks/shared/runner_speed_probe.py` — `PROBE_DEADLINE_SECONDS: Final = 60`
  - `tasks/shared/runner_speed_probe.py` — `pool.terminate()`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_worker_that_never_returns_times_the_probe_out`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_deadline_bounds_the_whole_measurement_not_each_repeat`
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_timed_out_probe_leaves_no_worker_running`
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_repeat_that_fails_is_reported_as_not_measured`
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_worker_digest_that_disagrees_is_reported_as_not_measured`

### D6: The contract also holds the pattern of one part's group

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: capture each part's figures in `RUNNER_SPEED_LINE`
  itself, which a repeated group cannot do
- **Why**: a reader must take each part's figure, lowest and highest from
  the line's parts group, and the same group grammar then builds both
  patterns.
- **Cost**: one more contract name.
- **Enforced at**: `tasks/shared/ci_log_contract.py` — `RUNNER_SPEED_PART: Final = re.compile(_part_group(captured=True))`
- **Pinned by**: `tests/unit/tasks/test_host_runner_speed.py::test_the_probe_prints_one_contract_line_from_its_spawned_workers`

### D7: Spawned workers are given the import root through the pool's initializer

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - put the import root on the parent's `sys.path` or in `PYTHONPATH`
  - run the stdlib's `hashlib.pbkdf2_hmac` as the unit, which needs no
    project import
- **Why**: invoke puts `tasks/` on `sys.path`, not the directory above it,
  so a spawned worker cannot import the module whose unit it runs; run
  under `mise run`, every worker died and the probe timed out. The
  initializer changes only the workers. PBKDF2 would time OpenSSL's SHA-256,
  which SHA extensions accelerate unevenly across CPUs, rather than the
  interpreter work the unit is meant to time.
- **Cost**: each worker appends the import root to its own `sys.path`, and
  would read any `.pth` file placed there.
- **Enforced at**: `tasks/shared/runner_speed_probe.py` — `initializer=site.addsitedir, initargs=(_IMPORT_ROOT,)`
- **Pinned by**: `tests/unit/tasks/test_host_runner_speed.py::test_workers_spawned_by_the_task_runner_can_load_the_workload`

### D8: A unit is 1,800,000 rounds of SHA-256

- **Decided in**: implementation
- **Status**: superseded by D43
- **Alternatives**: 1,000,000 rounds (0.29 s a repeat here) or 2,000,000
  (0.55 s)
- **Why**: a repeat takes 0.51 to 0.55 s on the 16-CPU development machine
  it was tuned on, the size the plan asks for, and the whole task about
  4.5 s.
- **Cost**: a runner twice as slow per core spends about 8 s of its 10 s
  ubuntu budget; the live check after the probe reaches `main.yml`
  confirms it.
- **Enforced at**: `tasks/shared/runner_speed_probe.py` — `UNIT_ROUNDS: Final = 1_800_000`
- **Pinned by**: `tests/unit/tasks/test_host_runner_speed.py::test_the_shipped_workload_has_the_pinned_checksum`

### D9: The task computes its own unit digest once, after the first repeat returns

- **Decided in**: implementation
- **Status**: superseded by D42
- **Alternatives**:
  - compute it before the pool starts
  - take the first worker's digest as the reference
- **Why**: computed first, a hung probe would spend a unit's time before
  its deadline could act; taken from a worker, it would check the workers
  only against each other.
- **Cost**: that one in-process unit is outside the deadline, and adds a
  unit's time to the step.
- **Enforced at**: `tasks/shared/runner_speed_probe.py` — `self._agreed_digest = unit_digest(self._rounds)`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_worker_digest_that_disagrees_is_reported_as_not_measured`
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_timed_out_probe_leaves_no_worker_running`

### D10: An unknown logical CPU count is not measured

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: fall back to one worker
- **Why**: a pool sized by a guess would time a different workload from the
  one every other runner timed, under the same checksum.
- **Cost**: such a runner gives no reading.
- **Enforced at**: `tasks/shared/runner_speed_probe.py` — `raise ProbeFailedError("the logical CPU count is unknown")`
- **Pinned by**: `tests/unit/tasks/test_host_runner_speed.py::test_an_unknown_cpu_count_is_reported_as_not_measured`

### D11: The CI run record is at version 2, and no older version is upgraded

- **Decided in**: plan (planning decisions 2 and 13)
- **Status**: active
- **Alternatives**:
  - upgrade a version 1 record in `parse_record`
  - keep version 1, the new reading being additive
- **Why**: the record is never an input; every reader rebuilds it from the
  saved copy, so a copy saved before the probe rebuilds at version 2 with
  every job's speed not reported, and an upgrade path would be code nothing
  reads.
- **Cost**: a saved `record.json` of version 1 is unreadable, and must be
  rebuilt from its copy.
- **Enforced at**: `tasks/shared/ci_timing/record.py` — `schema_version: Literal[2] = CI_RUN_RECORD_VERSION`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_record.py::test_any_other_schema_version_is_unreadable_naming_the_file`
  - `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestLayoutVersion1::test_a_preserved_copy_reads_back_to_its_record`

### D12: A job's runner speed holds each part's figures, and its checksum is checked on reading, never stored

- **Decided in**: plan (planning decisions 11 and 13)
- **Status**: active
- **Alternatives**:
  - store the checksum in the record and judge it when a comparison reads
    the job
  - read only the all-core figure
- **Why**: a checksum other than the pinned one means another workload,
  whose figures no calibration can place, so it is a reason the speed is
  not reported; storing every part keeps the record's shape when the
  workload grows.
- **Cost**: a record cannot say which probe a not-reported speed came from.
- **Enforced at**:
  - `tasks/shared/ci_timing/record.py` — `class RunnerSpeed(RecordModel):`
  - `tasks/shared/ci_timing/runner_speed_line.py` — `if reported["checksum"] != ci_log_contract.PINNED_CHECKSUM:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_runner_speed_line.py::test_a_three_part_line_reports_each_part_in_workload_order`
  - `tests/unit/tasks/shared/ci_timing/test_runner_speed_line.py::test_a_line_whose_checksum_differs_from_the_pinned_one_is_not_reported`
  - `tests/unit/tasks/shared/ci_timing/test_runner_speed_line.py::test_a_probe_that_did_not_measure_gives_no_runner_speed_line`

### D13: The probe step, found by its command, is out of execution time and the critical path

- **Decided in**: plan (planning decisions 3 and 12)
- **Status**: active
- **Alternatives**:
  - find the step by its name
  - leave execution time as the API span and subtract the probe only in
    comparisons
- **Why**: the step's name is the workflow's to choose and the command is
  the contract; subtracting it where the time is read keeps every reader,
  and the choice of critical chain, free of the probe.
- **Cost**: execution time no longer equals the API span of a probed job.
- **Enforced at**:
  - `tasks/shared/ci_timing/probe_step.py` — `if runs_the_probe(mapped_step.command)`
  - `tasks/shared/ci_timing/reading.py` — `probe_step_seconds(ran_as, workflow_job),`
  - `tasks/shared/ci_timing/job_graph.py` — `- self.probe_seconds`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_probe_step.py::test_a_step_is_the_probe_by_its_command_not_its_name`
  - `tests/unit/tasks/shared/ci_timing/test_probe_step.py::test_a_skipped_probe_step_counts_nothing`
  - `tests/unit/tasks/shared/ci_timing/test_reading.py::TestAJobThatProbedItsRunner::test_the_probe_step_is_out_of_the_jobs_execution`
  - `tests/unit/tasks/shared/ci_timing/test_job_graph.py::TestTheProbeStep::test_the_chain_is_chosen_by_its_probe_free_time`

### D14: Only the probe's own transcript is kept out of the task figures

- **Decided in**: plan (planning decision 12)
- **Status**: active
- **Alternatives**: drop every transcript in the probe step
- **Why**: the probe is not work a change under test can speed up, while
  the CPU report's task figure is recorded today and stays.
- **Cost**: none beyond the one name.
- **Enforced at**: `tasks/shared/ci_timing/task_records.py` — `if task == RUNNER_SPEED_TASK:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_reading.py::TestAJobThatProbedItsRunner::test_the_probe_yields_no_task_figure_and_the_cpu_report_still_does`

### D15: Exactly the jobs reporting their CPU count through mise probe, and the invariant pins it by rule

- **Decided in**: plan (planning decision 1)
- **Status**: active
- **Alternatives**:
  - probe in the shell-form jobs too
  - pin the list or count of probed jobs
- **Why**: the probe is a `mise run` task, so it can run only where mise is
  installed, and experiments copy the job under test from `main.yml`, so a
  rule over every held workflow covers both; a rule, not a count, lets an
  item adding a probed job pass.
- **Cost**: the three shell-form jobs never have a speed reading.
- **Enforced at**:
  - `tests/unit/tasks/runner_speed_probe_rules.py` — `def jobs_held_to_the_runner_speed_probe(workflow: Mapping) -> list[str]:`
  - `tests/unit/tasks/runner_speed_probe_rules.py` — `def jobs_without_a_runner_speed_probe(workflow: Mapping) -> list[str]:`
- **Pinned by**:
  - `tests/unit/tasks/test_runner_speed_probe_workflow.py::test_every_job_reporting_cpu_counts_with_mise_probes_straight_after`
  - `tests/unit/tasks/test_runner_speed_probe_workflow.py::test_the_jobs_probing_are_exactly_those_reporting_cpu_counts_with_mise`

### D16: The probe has one form: only `name`, `run` and `timeout-minutes: 2`, straight after the CPU-count step

- **Decided in**: plan (planning decisions 5 and 29)
- **Status**: active
- **Alternatives**:
  - `continue-on-error: true` on the probe step
  - no step timeout, relying on the task's own deadline
  - check `if:` and `continue-on-error` one key at a time
- **Why**: one form keeps the generator and the invariant to one rule; the
  step timeout bounds a hang the task cannot catch. Requiring exactly the
  three keys refuses every other key, so no condition, `continue-on-error`
  or other setting can slip past.
- **Cost**: a probe step given any further key, an `env:` say, is refused.
- **Enforced at**:
  - `tasks/ci_experiment/generator.py` — `_PROBE_STEP_KEYS = frozenset({"name", "run", TIMEOUT_KEY})`
  - `tasks/ci_experiment/generator.py` — `raise RunnerSpeedNotProbedError(job_id)`
  - `tests/unit/tasks/runner_speed_probe_rules.py` — `PROBE_STEP_KEYS = frozenset({"name", "run", "timeout-minutes"})`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_not_probing_its_runner_after_its_cpu_counts_is_refused`
  - `tests/unit/tasks/ci_experiment/test_generator.py::test_every_generated_workflow_probes_its_runner_after_its_cpu_counts`
  - `tests/unit/tasks/test_runner_speed_probe_workflow.py::test_the_probe_rule_rejects_known_bad_shapes`

### D17: The CPU-count refusal is decided before the probe's

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one refusal naming both steps
- **Why**: the probe is placed relative to the CPU-count step, so a job
  without that step cannot be told where its probe belongs; each refusal
  then names the one step to fix.
- **Cost**: a probe placed between `jdx/mise-action` and the CPU-count step
  is refused as a missing CPU-count report, not as a misplaced probe; the
  "probe before the CPU-count step" refusal test places it before the
  tools are installed instead.
- **Enforced at**: `tasks/ci_experiment/generator.py` — `def _measured_setups(job: Job) -> Iterator[tuple[Step, Step | None]]:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_not_probing_its_runner_after_its_cpu_counts_is_refused`

### D18: Push adds the advice for a slug begun before the probe when either arm has pushed

- **Decided in**: implementation (refining planning decision 30)
- **Status**: active
- **Alternatives**:
  - the generator takes the slug's history and words the refusal itself
  - judge by the arm being topped up alone
- **Why**: only push knows the slug's history, and the generator stays a
  pure function of the pipeline and the design; a slug whose baseline
  alone was pushed is already begun, so its candidate's first push gets
  the advice too.
- **Cost**: the advice is a second construction of the refusal, through
  `begun_before_the_probe`.
- **Enforced at**:
  - `tasks/ci_experiment/push.py` — `raise refusal.begun_before_the_probe(request.slug) from refusal`
  - `tasks/ci_experiment/generator.py` — `def begun_before_the_probe(self, slug: str) -> Self:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_topping_up_a_slug_begun_before_the_probe_says_how_to_finish_it`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_first_push_of_arms_that_do_not_probe_is_refused`

### D19: A repetition is warm only when its rust-cache reading is reported and every restore fully matched

- **Decided in**: plan (planning decision 14)
- **Status**: active
- **Alternatives**: count a repetition whose cache reading is not reported
  as warm
- **Why**: the record cannot vouch for a cache it did not read, and a cold
  repetition's release-guard time says nothing about the runner's speed.
- **Cost**: a repetition whose log lost its rust-cache lines is never
  grouped.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `def _coldness(cache: Reading[RustCache]) -> Coldness | None:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestCalibrationRepetitions::test_a_repetition_is_warm_only_when_every_restore_fully_matched`

### D20: The first 40 repetitions that ran are considered, by repetition number then baseline first

- **Decided in**: plan (planning decision 15)
- **Status**: active
- **Alternatives**:
  - consider every repetition that ran
  - leave unusable repetitions out of the 40
- **Why**: a fixed, ordered window makes "too cold" decidable and the
  calibration reproducible from the same runs; an unusable repetition
  still spent a place, so it cannot be traded for a later warm one.
- **Cost**: repetitions beyond the 40 are wasted, and listed as ignored.
- **Enforced at**:
  - `tasks/shared/ci_timing/speed_calibration.py` — `MAXIMUM_CALIBRATION_REPETITIONS: Final = 40`
  - `tasks/shared/ci_timing/speed_calibration.py` — `key=lambda each: (each.repetition, _arm_order(each.arm)),`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestCalibrationRepetitions::test_the_41st_and_later_are_ignored_and_listed`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestCalibrationRepetitions::test_an_unusable_repetition_keeps_its_place_among_the_40`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestCalibrationRepetitions::test_a_repetition_that_did_not_run_takes_no_place`

### D21: Speed groups split where the release-guard time rises more than 10%

- **Decided in**: plan (planning decisions 15 and 17)
- **Status**: active
- **Alternatives**: cluster on the probe figures themselves
- **Why**: the release-guard time is the figure E1 showed splitting, so
  grouping on it and asking a probe part to reproduce the split tests the
  probe against what it must predict.
- **Cost**: a calibration needs a release-guard task in the job under
  test.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `if gap <= previous * SPEED_GROUP_GAP:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestSpeedGroups::test_a_gap_of_exactly_ten_percent_stays_one_group`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestSpeedGroups::test_a_gap_one_step_above_ten_percent_splits`

### D22: A part separates when it orders the groups as the release guard does and every gap exceeds twice its guard band

- **Decided in**: plan (planning decision 17)
- **Status**: active
- **Alternatives**:
  - any positive gap
  - judge the gaps in release-guard order, so a reordering shows only as
    an overlap
- **Why**: twice the guard band leaves room for a repeat's own spread on
  either side of a class span; judging gaps in the part's own order lets a
  report say the order differs, which an overlap would hide.
- **Cost**: a part with a zero guard band separates on any positive gap.
- **Enforced at**:
  - `tasks/shared/ci_timing/speed_calibration.py` — `def separates(self) -> bool:`
  - `tasks/shared/ci_timing/speed_calibration.py` — `key=lambda each: (_ranking(each), -list(ProbePart).index(each.part)),`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestOutcomes::test_a_gap_of_exactly_twice_the_guard_band_fails`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestOutcomes::test_three_groups_ordered_differently_by_their_figures_fail`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestTheClassifyingPart::test_on_an_equal_multiple_all_core_classifies`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestTheClassifyingPart::test_two_parts_with_zero_bands_that_separate_pick_all_core`

### D23: Too few warm yet asks for the larger arm's landed count plus half the warm still needed

- **Decided in**: plan (planning decision 16)
- **Status**: active
- **Alternatives**: ask for the warm still needed per arm on top of the
  target given
- **Why**: the push target is a total per arm as the harness counts
  landed repetitions, so it always exceeds what has landed and the
  printed push always pushes.
- **Cost**: cold repetitions among the new ones can need a second round.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `else max(toward_the_target_per_arm.values(), default=0)`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestTooFewWarm::test_too_few_warm_yet_asks_for_half_the_warm_needed_more_per_arm`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestTooFewWarm::test_the_target_exceeds_what_counts_toward_it_when_some_did_not_run`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestTooFewWarm::test_fewer_places_left_than_warm_needed_is_too_cold_at_once`

### D24: Classes are named fastest first

- **Decided in**: plan (planning decision 18)
- **Status**: active
- **Alternatives**: number the classes
- **Why**: `fast` and `slow` read as what they are in a report and a
  ledger, and a middle is numbered only when there is more than one.
- **Cost**: a recalibration that finds another class renames the middle
  ones.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `def class_names(count: int) -> tuple[str, ...]:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestOutcomes::test_three_groups_that_separate_are_fast_middle_and_slow`
  - `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestOutcomes::test_four_classes_number_their_middles`

### D25: The calibration file holds decimal strings at one format version, and a write replaces only its stratum's table

- **Decided in**: plan (planning decision 19)
- **Status**: active
- **Alternatives**:
  - TOML floats
  - an upgrade path for older format versions
- **Why**: decimal strings make the exact comparisons reproduce from the
  file; the file is regenerated by a calibration, so it never needs
  upgrading.
- **Cost**: a shape change means recalibrating every stratum in it.
- **Enforced at**:
  - `tasks/shared/ci_timing/calibration_file.py` — `CALIBRATION_FORMAT_VERSION: Final = 1`
  - `tasks/shared/ci_timing/calibration_file.py` — `strata[position] = _entry_table(entry)`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestWritingAndLoading::test_writing_then_loading_round_trips_exact_decimals`
  - `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestWritingAndLoading::test_writing_one_stratum_keeps_anothers_table`
  - `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestRefusals::test_a_malformed_file_is_refused_naming_it`

### D26: Only holds, and one group observed outside macOS, yield an entry

- **Decided in**: plan (planning decision 16)
- **Status**: active
- **Alternatives**: write every outcome, marking the failed ones
- **Why**: `write_calibration_entry` accepts only a `CalibrationEntry`,
  so nothing a comparison could misapply can be written; macOS strata stay
  one class.
- **Cost**: a failed calibration lives only in the ledger.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `case OneGroupObserved() if stratum.os not in _MACOS:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestEntryOf::test_one_group_observed_on_macos_yields_nothing`
  - `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestEntryOf::test_fails_yields_nothing`
  - `tests/unit/tasks/test_calibrate_speed_task.py::test_with_write_a_result_without_an_entry_writes_nothing`

### D27: The calibration's runs are resolved by the harness's own read side

- **Decided in**: plan (planning decision 15)
- **Status**: active
- **Alternatives**:
  - name every run with `--run`
  - have the task read jj and `gh` itself
- **Why**: the slug's attempts, trailers and run standings already have
  one reader in the harness; the A/A check and the landed counts then
  agree with what `ci-experiment:push` counts.
- **Cost**: `tasks/measure.py` gains an import edge into the harness.
- **Enforced at**:
  - `tasks/ci_experiment/calibration_runs.py` — `if attempt.record.baseline != attempt.record.candidate:`
  - `tasks/ci_experiment/vcs.py` — `return self.local_history(slug, arm)`
  - `tasks/ci_experiment/commands.py` — `harness = live_harness()`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_calibration_runs.py::test_every_settled_run_of_the_slug_is_read_with_its_arm`
  - `tests/unit/tasks/ci_experiment/test_calibration_runs.py::test_attempts_of_different_commits_are_no_aa_experiment`
  - `tests/unit/tasks/ci_experiment/test_calibration_runs.py::test_offline_the_attempts_are_read_without_fetching`
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_the_local_history_reads_only_what_was_fetched_before`

### D28: `calibrate` takes no stratum, and `entry_of` takes the experiment's slug

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - `calibrate(repetitions, stratum, landed_per_arm)` as planned, with the
    stratum unused
  - carry the slug inside the result
- **Why**: no rule of the calibration depends on the stratum once its
  repetitions are chosen, and only the written entry needs the slug.
- **Cost**: `entry_of`'s signature differs from the plan's.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `def entry_of(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestEntryOf::test_holds_yields_its_entry`

### D29: `CalibrationOutcome` and `Span` live with the file's model

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: define them in `speed_calibration.py`, as planned
- **Why**: `speed_calibration.py` builds a `CalibrationEntry`, so it
  imports the file's module; defining the outcome and the span there too
  would make the import circular.
- **Cost**: a reader looks for the outcomes in the file's module.
- **Enforced at**: `tasks/shared/ci_timing/calibration_file.py` — `class CalibrationOutcome(StrEnum):`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestWritingAndLoading::test_replacing_an_entry_returns_what_it_replaced`

### D30: `tasks/measure.py` imports the harness's refusal base beside `calibration_runs`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - one edge, with `calibration_runs` re-exporting the refusal base
  - convert every harness refusal inside `calibration_runs`
- **Why**: the jj and `gh` reads behind `calibration_runs` raise the
  harness's own refusals, and catching their base is the one honest way to
  exit 1 on each; a re-export would hide the edge it pretends to remove.
- **Cost**: two import edges into the harness instead of one.
- **Enforced at**: `tasks/measure.py` — `from tasks.ci_experiment.refusals import ExperimentRefusedError`
- **Pinned by**: `tests/unit/tasks/test_calibrate_speed_task.py::test_measure_reaches_the_harness_only_through_its_calibration_runs`

### D31: Offline, a run's arm comes only from its repetition jobs' names

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse an offline `--run` whose repetitions name
  another slug
- **Why**: offline there are no run standings to map a run to an arm, and
  every repetition job names its arm; the runs read are listed without
  one.
- **Cost**: offline, a `--run` of another experiment is not refused; its
  repetitions are calibrated as given.
- **Enforced at**: `tasks/ci_experiment/calibration_runs.py` — `runs=tuple(CalibrationRun(run_id, None) for run_id in run_ids),`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_calibration_runs.py::test_offline_the_runs_named_are_read_with_no_counts_toward_the_target`

### D32: A calibration's per-arm count is what the harness counts toward the target

- **Decided in**: the merge of main after PP-1062
- **Status**: active
- **Alternatives**:
  - count only the landed repetitions, `RepetitionTally.landed`
  - keep the names `CalibrationRuns.landed` and `landed_per_arm` for the
    total of landed and pending
- **Why**: PP-1062 split the harness's count into landed and pending, and
  `ci-experiment:push` measures `--repetitions` against both. The total a
  too-few-warm-yet result prints must exceed that count, or the push it
  prints pushes nothing while repetitions are pending.
  After the merge `CalibrationRuns.landed` and `landed_per_arm` were
  renamed `CalibrationRuns.toward_the_target` and
  `toward_the_target_per_arm`, the harness's own name for the count
  (`RepetitionTally.toward_the_target`), since PP-1062 made "landed" mean
  only repetitions whose jobs succeeded.
- **Cost**: a calibration's target can count repetitions still pending
  that later fail to land; the next calibration then asks again.
- **Enforced at**: `tasks/ci_experiment/calibration_runs.py` — `toward_the_target[arm] = history.tally.toward_the_target`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_calibration_runs.py::test_the_arms_counts_toward_the_target_are_the_harnesss_own`

### D33: A probe that did not measure is not reported with its own reason and the probe's why

- **Decided in**: the response to the first review of PR #332
- **Status**: active; supersedes coordinator decision 5's reading of the
  `not measured` line as `NO_RUNNER_SPEED_LINE`
- **Alternatives**:
  - keep one reason, `NO_RUNNER_SPEED_LINE`, for a log with no line and a
    probe that printed `not measured (<why>)`
  - add an optional detail to every `NotReported`
  - give the case a standing of its own beside `reported` and
    `not reported`
- **Why**: the `not measured` line is the probe's only way to say why it
  failed, and reading it as no line made a probe that ran and timed out
  look like a job saved before the probe existed. The record moves to
  version 2 in this PR, so a new reason costs no further version. The
  reading stays `not reported`, under the new reason
  `PROBE_DID_NOT_MEASURE`, and carries the probe's `why`; only the runner
  speed field admits it, so no other reading changes shape.
- **Cost**: the runner speed field is a smart union rather than the
  discriminated `Reading`, and `NotReportedReason` gains a third probe
  reason.
- **Enforced at**: `tasks/shared/ci_timing/runner_speed_line.py` — `return ProbeDidNotMeasure(why=not_measured["why"])`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_runner_speed_line.py::test_a_probe_that_did_not_measure_is_not_reported_saying_why`

### D34: A stratum with no repetition to consider is refused, not too few warm yet

- **Decided in**: the response to the first review of PR #332
- **Status**: active
- **Alternatives**:
  - return too few warm yet, with its push command, as before
  - add a sixth calibration result for an empty stratum
- **Why**: when no repetition of the experiment is in the stratum, or every
  one is left out, further pushes are filtered the same way, so the push
  command too few warm yet prints could never help. Repetitions that did
  not run still leave too few warm yet, since a push can replace them. The
  refusal is raised where the repetitions are collected, which knows the
  stratum, so `calibrate` still takes none.
- **Cost**: none beyond one more named refusal.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `_require_a_repetition_to_consider(repetitions, stratum)`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestAStratumWithNoRepetitionToConsider`

### D35: The live harness wiring has a module of its own, and offline builds only the local history

- **Decided in**: the response to the first review of PR #332
- **Status**: active; amends D27's placement of `live_harness()`
- **Alternatives**:
  - keep `LiveHarness` and `live_harness()` in `calibration_runs.py`
  - keep building the live calibration ports offline and take their
    repository
- **Why**: `commands.py` wires push and runs through `live_harness()`, so
  its home in the calibration module made the harness's own commands
  depend on calibration. Offline, building the live ports constructed a
  `RunTracker` and an API request record that were never used, and forced
  `AttemptBranches` to carry `local_history`; `local_attempt_history()`
  builds only the repository behind the narrow `LocalAttemptHistory` port.
- **Cost**: one more module in `tasks/ci_experiment/`.
- **Enforced at**:
  - `tasks/ci_experiment/live_harness.py` — `def live_harness() -> LiveHarness:`
  - `tasks/ci_experiment/calibration_runs.py` — `def local_attempt_history() -> LocalAttemptHistory:`
- **Pinned by**: `tests/unit/tasks/test_calibrate_speed_task.py::test_offline_no_networked_port_is_built`

### D36: A cold repetition names why it is cold, and a cache reading with no restore is cold

- **Decided in**: the response to the first review of PR #332
- **Status**: active; amends D19
- **Alternatives**:
  - keep a bare `warm` flag, and count a reported cache with no restore as
    warm because every one of no restores fully matched
- **Why**: a too-cold or too-few-warm-yet result sent the operator to each
  run's record to learn why repetitions were cold. A usable repetition now
  holds `cold_because`: rust-cache not reported, no restore read, or a
  restore that did not fully match. A reading with saves but no parsed
  restore shows nothing was restored, so it is cold rather than warm by an
  empty `all()`.
- **Cost**: none; `warm` remains a property for every reader of it.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `def _coldness(cache: Reading[RustCache]) -> Coldness | None:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestCalibrationRepetitions::test_a_cache_reading_with_no_restore_is_cold`

### D37: The ubuntu calibration's arms sit on the merge of PR #332, not on `main@origin`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - push both arms from `main@origin`, then the `[skip ci]` version bump
    after the merge
- **Why**: the merge of PR #332 (`1258340c`) is the commit `main`'s run
  51356904161 measured and restored its Rust cache entries on; the version
  bump after it changed `cli/Cargo.lock` and ran no CI, so no `main` run
  has vouched for its caches. The harness admits any base on `main@origin`.
- **Cost**: none; the bump changes no probe, task or test.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `#### speed-calibration-ubuntu-1:`
- **Pinned by**: none; a live experiment's base is recorded in its ledger
  entry

### D38: The workload ships the all-core, single-core and memory parts

- **Decided in**: plan (the first-experiment fails path), approved by the
  user after `speed-calibration-ubuntu-1` failed
- **Status**: active
- **Supersedes**: D2
- **Alternatives**:
  - keep the all-core part alone and re-tune it
  - follow the second-experiment failure path at once
- **Why**: the all-core figures ordered the release-guard groups without
  interleaving, but their gap was 0.17 guard bands; a part that times one
  core alone, or memory rather than computation, may separate the groups
  where the all-core part did not.
- **Cost**: the checksum changes, so no all-core-only reading places
  against a calibration of this probe, and every part adds time to the
  step.
- **Enforced at**:
  - `tasks/shared/runner_speed_probe.py` — `SHIPPED_WORKLOAD: Final = (`
  - `tasks/shared/ci_log_contract.py` — `PINNED_CHECKSUM: Final = "cd057ad050d3ab64"`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_shipped_workload_runs_every_probe_part_in_order`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_shipped_workload_has_the_pinned_checksum`

### D39: A part's unit is a value that names its own size

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: pass a round count for the SHA-256 unit and a pass
  count for the memory unit through every layer
- **Why**: the parts run units of two kinds; with each unit a frozen value
  that runs itself, the pool runs whatever unit it is handed, tests size
  every unit down through one argument, and a unit can key the digests the
  task computes. Each part's profile, its unit and whether it runs on every
  CPU or on one, is decided in one place, which fails for a part it does
  not know rather than run another part's unit.
- **Cost**: a unit must be picklable and hashable, which the frozen
  dataclasses are.
- **Enforced at**:
  - `tasks/shared/runner_speed_probe.py` — `class ProbeUnits:`
  - `tasks/shared/runner_speed_probe.py` — `def profile_of(self, part: ProbePart) -> PartProfile:`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_each_part_runs_its_own_unit_on_every_cpu_or_on_one`
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_part_the_probe_does_not_know_has_no_profile`
  - `tests/unit/tasks/test_host_runner_speed.py::test_workers_spawned_by_the_task_runner_can_load_the_workload`

### D40: The single-core and memory parts each run one unit in one lone worker

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - run them in the task's own process
  - run the memory part in every worker at once
  - run them in any one worker of the all-core pool
- **Why**: in a worker, the probe's one deadline can still kill a part
  that hangs; in one worker, the memory part times one core moving memory,
  not how the runner's neighbours share its memory bandwidth. A pool of its
  own keeps that worker the same for every repeat, so what it sets up on its
  first repeat serves the rest.
- **Cost**: the memory part does not read a runner's whole memory
  bandwidth, and the task spawns one worker more than the runner has CPUs.
- **Enforced at**:
  - `tasks/shared/runner_speed_probe.py` — `return PartProfile(self.memory, Spread.ONE_CPU)`
  - `tasks/shared/runner_speed_probe.py` — `return self._lone_worker.map_async(_run, [profile.unit])`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_task_runs_each_part_as_its_profile_says`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_pool_runs_a_unit_once_a_cpu_or_once`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_pool_runs_every_one_cpu_unit_in_the_same_worker`

### D41: The memory part rotates a 64 MiB buffer into another, and digests one byte a page

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a buffer of random bytes, built by a seeded generator
  - a digest of the whole buffer
  - a byte translation, which times the interpreter's loop over bytes
- **Why**: two buffers of 64 MiB outgrow a runner's last-level cache, and
  a rotation is a memory move, so the time is set by memory. The buffer
  repeats one 64 KiB block from SHAKE-256, so building it is a copy; one
  byte a page tells the passes and the size apart, where hashing the whole
  buffer would time SHA-256 inside the memory part. The rotation is three
  bytes longer than a page, so each pass brings different bytes onto the
  sampled offsets; a rotation of whole pages would sample the same bytes
  after every pass.
- **Cost**: two digests of the same passes and size cannot differ in a
  byte the sample skips, which only a faulty memory move would produce.
- **Enforced at**:
  - `tasks/shared/runner_speed_probe.py` — `class MemorySweep:`
  - `tasks/shared/runner_speed_probe.py` — `pages = self._source[first_byte % _PAGE_BYTES :: _PAGE_BYTES]`
  - `tasks/shared/runner_speed_probe.py` — `MEMORY_BUFFER_MEBIBYTES: Final = 64`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_memory_sweep_always_gives_the_same_digest`
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_memory_sweep_digest_differs_with_its_size`

### D42: The task computes each distinct unit once, after its first repeat returns

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D9
- **Alternatives**: compute a digest for each part, as D9 did for the one
  part
- **Why**: parts that run the same unit would otherwise each spend that
  unit's time in the step; D9's reason for computing after the first
  repeat still holds.
- **Cost**: none beyond D9's. As shipped, the three parts run three
  distinct units (D43), so each is computed once.
- **Enforced at**: `tasks/shared/runner_speed_probe.py` — `class _ParentDigests:`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_task_computes_each_distinct_unit_once_to_check_the_workers`
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_worker_digest_that_disagrees_is_reported_as_not_measured`

### D43: An all-core unit is 1,800,000 rounds, a single-core unit 300,000, and a memory unit 24 passes

- **Decided in**: review of PR #334, sizing each compute part's unit on its
  own
- **Status**: active
- **Supersedes**: D8
- **Alternatives**:
  - one 1,000,000-round unit for both compute parts, which shrinks the
    all-core gap while a stalled repeat, which does not shrink with the
    unit, still sets the guard band
  - a longer single-core unit, for which the 20 s budget leaves no room
    beside a 1,800,000-round all-core unit
  - 32 memory passes
- **Why**: the all-core unit keeps the size the first experiment read, so
  its stalls stay as small against its gap as they were, and its figures
  stay comparable with that experiment's. The single-core unit is the
  longest a round size allows within 20 s on the slowest runner observed,
  baseline rep 7 of `speed-calibration-ubuntu-1`: an all-core figure of
  1.4125 s, so 0.785 µs a round, and a 14 s step. That step's start-up,
  six all-core repeats and the task's own digest stay as they were. On top
  come seven single-core units, its six repeats and the task's digest, at
  most 7 × 300,000 × 0.785 µs = 1.65 s if one core alone is no faster than
  the all-core figure implies; and seven memory sweeps, at most
  7 × 0.6 s = 4.2 s at 5 GB/s of memory traffic, with about 0.1 s to build
  the buffers in the task and the lone worker. That is about 19.95 s. The
  experiment's start-up, its step less its unit runs, ranged from about
  3 s to about 7 s, and that runner's was about 4 s. Here a repeat takes
  0.57 to 0.90 s, 0.06 s and 0.024 s, and the task 5.6 to 7.4 s.
- **Cost**: the estimate's margin is about 0.05 s, and steps are reported
  in whole seconds, so a 14 s step may have been up to 14.5 s; the
  single-core and memory bounds are generous, and the second experiment
  checks them. A single-core repeat, about 0.24 s on the slowest runner,
  is shorter than the stalls that set the first experiment's guard band,
  so one stall can set that part's guard band. The all-core and
  single-core parts no longer share a unit, so the task computes three
  digests.
- **Enforced at**:
  - `tasks/shared/runner_speed_probe.py` — `ALL_CORE_ROUNDS: Final = 1_800_000`
  - `tasks/shared/runner_speed_probe.py` — `SINGLE_CORE_ROUNDS: Final = 300_000`
  - `tasks/shared/runner_speed_probe.py` — `MEMORY_PASSES: Final = 24`
- **Pinned by**: `tests/unit/tasks/test_host_runner_speed.py::test_the_shipped_workload_has_the_pinned_checksum`

### D44: The probe step's ubuntu budget is 20 s, and its step timeout stays 2 minutes

- **Decided in**: the user, after `speed-calibration-ubuntu-1`
- **Status**: active
- **Alternatives**:
  - keep 10 s, which the all-core part alone exceeded on 9 of 20 steps
  - raise `timeout-minutes` with it
- **Why**: three parts cannot fit 10 s on the slow runners without units
  too short to time; 20 s is still under 3% of the fastest release-guard
  repetition. The 2-minute timeout is the backstop for a hang, tied to the
  60 s deadline, not to the budget.
- **Cost**: each measured ubuntu job may spend up to 20 s on the probe.
- **Enforced at**:
  - `tasks/README.md` — `five. The parts are sized to take at most 20 s on every ubuntu runner,`
  - `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md` — `- It is cheap, whichever parts it runs: at most 20 s on every ubuntu`
- **Pinned by**: `tests/unit/tasks/test_measure.py::TestMeasureNamespaceDocs::test_runner_speed_probe_is_documented`

### D45: The separation rule stays more than twice the guard band

- **Decided in**: the user, after `speed-calibration-ubuntu-1`
- **Status**: active
- **Alternatives**: loosen it, under which the first experiment's all-core
  part, ordering the groups with a positive gap, would have held
- **Why**: a class span is its observed span widened by the guard band on
  each side, so a gap of twice the guard band is the least that keeps two
  class spans from meeting; a looser rule would place a job whose repeats
  spread as the guard band's did in either class.
- **Cost**: the second experiment must find a part whose gap exceeds
  twice its guard band, or the item closes on the failure path.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` — `def separates(self) -> bool:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestOutcomes::test_a_gap_of_exactly_twice_the_guard_band_fails`

### D46: A process builds its memory buffers once, and a timed sweep only moves memory

- **Decided in**: review of PR #334
- **Status**: active
- **Alternatives**:
  - build the buffers in every sweep, as at first, which put three 64 MiB
    allocations and their first-touch page faults in every timed repeat
  - time the passes inside the worker, and return that time with the
    digest
- **Why**: a fault's cost depends on the kernel and the hypervisor, not on
  how fast a core moves memory, and it could widen the memory part's guard
  band. Each process builds its buffers on its first sweep of a size,
  writing every page, and keeps them; the lone worker makes that first
  sweep the discarded warm-up. A later sweep starts from where the last
  one left the buffers, and samples its pages from where it began, so its
  digest is a fresh build's. A rotation copies through a view of each
  buffer, because assigning a view into a `bytearray` slice copies the
  view into a new `bytearray` first.
- **Cost**: each process that sweeps holds two buffers until it exits.
  Here a repeat fell from 0.058 s to 0.024 s, so the memory part's figures
  are not comparable with this PR's earlier local ones.
- **Enforced at**:
  - `tasks/shared/runner_speed_probe.py` — `class _SweepBuffers:`
  - `tasks/shared/runner_speed_probe.py` — `def _sweep_buffers(mebibytes: int) -> _SweepBuffers:`
  - `tasks/shared/runner_speed_probe.py` — `into_view[: len(source) - by] = source_view[by:]`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_repeated_memory_sweep_allocates_no_buffer`
  - `tests/unit/tasks/test_host_runner_speed.py::test_a_sweep_gives_the_digest_of_a_fresh_worker_after_other_sweeps`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_shipped_workload_has_the_pinned_checksum`

### D47: The checksum covers each part's name and spread with its digest

- **Decided in**: review of PR #334
- **Status**: active
- **Alternatives**: cover only the unit digests, and record that a part's
  name and spread are left out
- **Why**: two parts can run the same unit, so with digests alone the
  checksum would not change if they swapped places or a part moved between
  every CPU and one; the spread is the part's, not the runner's CPU count,
  so the checksum is still the same on every runner.
- **Cost**: none; the name and spread are a few bytes a part.
- **Enforced at**: `tasks/shared/runner_speed_probe.py` — `return f"{part} on {profile.spread}: ".encode() + digest`
- **Pinned by**:
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_checksum_tells_apart_parts_that_run_the_same_unit`
  - `tests/unit/tasks/test_host_runner_speed.py::test_the_shipped_workload_has_the_pinned_checksum`

### D48: The stratum, the left-out reasons, figure gathering, placement and the pooled rule each have a module, and depend one way

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `Stratum`, `LeftOutReason` and the gatherers in
  `comparison.py`, beside the per-class rule
- **Why**: placement reads the calibration file, which names its stratum,
  so with `Stratum` in `comparison.py` the file would import the
  comparison that reads it. With the modules split, `comparison` and
  `comparison_pooled` build on `figure_gathering` and `speed_classes`,
  and nothing they build on imports a comparison.
- **Cost**: the importers of `Stratum`, `LeftOutReason` and `SetLeftOut`
  name the new modules.
- **Enforced at**:
  - `tasks/shared/ci_timing/stratum.py` — `class Stratum(RecordModel):`
  - `tasks/shared/ci_timing/left_out.py` — `class LeftOutReason(StrEnum):`
  - `tasks/shared/ci_timing/figure_gathering.py` — `def gather_figures(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_imports.py::test_what_a_comparison_builds_on_never_imports_a_comparison`

### D49: A loaded calibration file names its shown path and the sha256 of its bytes

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: have the comparison task hash the file itself and pass
  the digest beside the loaded file
- **Why**: the document must name the calibration it applied, and the
  bytes the loader parsed are the ones to digest; the path is shown as the
  failure signatures' path is, relative to the repository when inside it.
- **Cost**: `CalibrationFile` gains two fields; an absent file has no
  digest, so a stratum is never classified from it.
- **Enforced at**:
  - `tasks/shared/ci_timing/calibration_file.py` — `sha256=hashlib.sha256(content).hexdigest(),`
  - `tasks/shared/ci_timing/shown_path.py` — `def shown_path(path: Path) -> str:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestWritingAndLoading::test_a_loaded_file_names_its_path_and_digest`

### D50: A job left out as speed not reported keeps the record's reason and what the probe said

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep only the record's reason, as the plan's
  `SpeedNotReported(not_reported)` reads
- **Why**: D33 gave a probe that did not measure its own reading with the
  probe's why; dropping the why at placement would leave a comparison's
  left-out line unable to say why a probe failed.
- **Cost**: one optional field, empty for every other reason.
- **Enforced at**: `tasks/shared/ci_timing/speed_classes.py` — `    probe_said: str | None = None`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_speed_classes.py::TestPlacement::test_a_probe_that_did_not_measure_keeps_what_it_said`

### D51: Placement compares the classifying figure with each closed class span in exact arithmetic, first rule that holds deciding

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compare floats; place a figure between spans in the
  nearer class
- **Why**: the spans are decimal strings and a record's figure a float
  printed to 4 places, so `exactly()` on both keeps a figure on a span's
  edge placed; a figure between spans is no evidence for either class.
- **Cost**: a job between spans or beyond them is not judged at all.
- **Enforced at**:
  - `tasks/shared/ci_timing/speed_classes.py` — `if span.lowest <= figure <= span.highest:`
  - `tasks/shared/ci_timing/speed_classes.py` — `if self.entry.probe_checksum != PINNED_CHECKSUM:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_speed_classes.py::TestPlacement::test_a_figure_exactly_on_a_class_spans_edge_is_placed`
  - `tests/unit/tasks/shared/ci_timing/test_speed_classes.py::TestPlacement::test_another_probe_is_named_before_another_runner_label`

### D52: Each speed class is judged on its own, and the overall verdict rejects first, then needs a judged class

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep today's order, deciding too few runs before a
  failed task or a fallen test count can reject
- **Why**: a class is judged only on the jobs placed in it, so an uneven
  runner draw cannot decide it; a failed candidate task or a fallen test
  count is a regression whatever the classes, so it rejects even when no
  class has 5 runs an arm.
- **Cost**: an experiment needs 5 runs an arm in some class, not in the
  stratum, before it is judged.
- **Enforced at**:
  - `tasks/shared/ci_timing/comparison.py` — `def overall_verdict(`
  - `tasks/shared/ci_timing/comparison.py` — `def _judge_class(`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheOverallVerdict::test_the_class_verdicts_and_guards_map_to_one_verdict`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestJudgingWithinSpeedClasses::test_equal_arms_on_an_uneven_draw_are_within_noise`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestPooledAndPerClassRulesDiffer::test_a_failed_task_rejects_even_when_no_class_is_judged`

### D53: The test-count guard reads every admitted job of the stratum, and judges a lane once the baseline has a count

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge lanes within each class, with the 5-run minimum
- **Why**: a test count does not depend on runner speed, so a run left out
  for its speed still says whether a test went missing; and since
  rejection comes before too few runs, waiting for 5 runs would only hide
  a fallen count.
- **Cost**: lanes leave the per-class figures and are reported only by the
  guard.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` — `def _test_count_guard(before: ArmFigures, after: ArmFigures) -> Judgement:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheTestCountGuard::test_a_job_speed_not_reported_still_counts_toward_the_guard`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestPooledAndPerClassRulesDiffer::test_the_test_count_guard_judges_a_lane_with_fewer_than_5_runs`

### D54: A critical path with no placed job of the stratum is judged only when the stratum has one class

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - leave such a path out under a reason of its own
  - judge it in every class
- **Why**: decision 21 places a path by its jobs, and a path whose jobs all
  lie outside the stratum, or were left out by its admission, has none to
  place it by. With one class there is only one place for it; with
  several, it is left out as spanning the classes, since nothing puts it
  in any one of them. Critical paths are judged only in macOS strata,
  which are one class today.
- **Cost**: a calibrated macOS stratum would leave out such paths.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` — `if not own and len(self.of_the_stratum.speed_classes) == 1:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPathsInSpeedClasses::test_a_path_through_two_classes_is_left_out`

### D55: The comparison document is at version 2, its judgement a tagged union, and its pooled marker a stored field tied to it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep version 1's flat fields beside an optional list
  of classes
- **Why**: per-class and pooled judgements hold different figures, so a
  tagged union admits no mixed shape; `RecordModel` forbids extra keys, so
  a computed marker would not validate back, and a validator ties the
  stored marker to the judgement both ways.
- **Cost**: every reader of a version 1 document reads the judgement's
  fields instead.
- **Enforced at**:
  - `tasks/shared/ci_timing/comparison.py` — `class PerSpeedClassJudgement(RecordModel):`
  - `tasks/shared/ci_timing/comparison.py` — `def _marked_as_pooled_exactly_when_pooled(self) -> Self:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_a_marker_disagreeing_with_its_judgement_is_refused`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_matches_the_committed_example`

### D56: A too-thin class still shows its spreads, and the left-out list runs admission, speed, then values

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - list a too-thin class's runs per arm only
  - interleave speed left-outs with each run's value left-outs
- **Why**: a thin class's figures are what an operator reads to decide
  whether to top it up; and grouping the left-out list by stage keeps the
  jobs left out for speed together, as the "no class judged" line counts
  them.
- **Cost**: a report of many thin classes is longer.
- **Enforced at**:
  - `tasks/shared/ci_timing/comparison.py` — `spreads=tuple(figure_spread(f, before, after) for f in figures),`
  - `tasks/shared/ci_timing/comparison.py` — `*placement.left_out,`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py::TestRecordLevelGolden::test_the_comparison_report_is_unchanged`

### D57: `measure:compare-ci` reads the committed calibration file through a module constant

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a `--calibration` option
- **Why**: a comparison judged by any calibration but the committed one
  would not be the shipped rule; tests point the constant at an absent
  path or a fixture instead.
- **Cost**: comparing under another calibration needs the file edited.
- **Enforced at**: `tasks/measure.py` — `load_calibration_file(RUNNER_SPEED_CALIBRATION_FILE),`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py::TestTaskLevelGolden::test_the_report_is_unchanged`

### D58: `--pooled-stratum` runs the moved pre-speed-class rule unchanged, reads no calibration, and marks its report, verdict and document

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a pooled fallback when no class is judged
- **Why**: PP-1017 is the one improvement the epic lets be judged by the
  pooled rule; making the mode explicit, and saying in every output that
  the verdict may have been decided by the runner draw, keeps pooling from
  ever being silent.
- **Cost**: two rules to keep, until PP-1017 is judged.
- **Enforced at**:
  - `tasks/measure.py` — `        if pooled_stratum:`
  - `tasks/shared/ci_timing/comparison_report.py` — `yield f"Verdict: {comparison.verdict} (pooled across speed classes)"`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py::TestPooledRecordLevelGolden::test_the_pooled_report_is_unchanged`
  - `tests/unit/tasks/test_measure.py::TestCompareCiTask::test_without_the_flag_nothing_is_pooled`

### D59: An Iteration entry records its speed classes, or that it was pooled, after its decision

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fold the classes into the Decision field's text
- **Why**: which classes were judged, and against which calibration, is
  what makes a decision reproducible; a field of its own lets the
  template test pin it, and PP-1017's entry says it was pooled there.
- **Cost**: entries recorded before speed classes lack the field.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `- **Speed classes**: <each speed class's runs per arm, judged or too thin,`
- **Pinned by**: `tests/unit/tasks/test_experiment_ledger.py::test_an_iteration_records_its_speed_classes_or_that_it_was_pooled`

### D60: An experiment's OS label names its stratum by prefix, and a label naming no known OS is refused

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read the stratum from each repetition job's record
- **Why**: the harness must know an experiment's strata before any of its
  repetitions has run, to say which class each still lacks; `ubuntu-*`,
  `macos-*-intel` and every other `macos-*` label are the runners the
  generator can be given.
- **Cost**: a new runner family needs a rule before an experiment can run
  on it.
- **Enforced at**: `tasks/shared/ci_timing/stratum.py` — `def of_runner_os(cls, label: str) -> Self:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_stratum.py::test_every_os_a_main_job_runs_on_names_a_stratum`

### D61: A stratum tops up the class with the smallest summed shortfall, the faster on a tie, and an arm pushes its largest shortfall up to its room under a cap of three times the target

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - top up the class nearest the target in either arm alone
  - no cap, so a top-up runs until a class fills
- **Why**: the class needing the fewest repetitions in all is the
  cheapest to judge; the cap bounds what an unlucky runner draw can cost,
  and room counts each landed repetition number once, whatever its class
  or OS.
- **Cost**: an experiment whose runners keep landing in another class
  stops at the cap without a judged class.
- **Enforced at**:
  - `tasks/ci_experiment/speed_class_counts.py` — `def class_to_top_up(self, target: int) -> str:`
  - `tasks/ci_experiment/speed_class_counts.py` — `def room_under_cap(self, arm: Arm) -> int:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_e1s_draw_tops_up_the_slow_class_by_one_baseline_repetition`
  - `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_an_arm_two_below_its_cap_pushes_two_of_a_shortfall_of_three`

### D62: A repetition's job is admitted by its stratum before it is placed, and is left out by the record's reason when its speed is not reported

- **Decided in**: plan
- **Status**: active
- **Alternatives**: place every job, whatever its CPU count
- **Why**: the comparison admits a job the same way, so a class count is
  what the comparison will judge; naming the record's reason lets the
  stopping refusal tell a probe that differs from one that printed
  nothing.
- **Cost**: none beyond a reason type spanning three enumerations.
- **Enforced at**: `tasks/ci_experiment/speed_class_counts.py` — `admission = stratum.reason_to_leave_out(job)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_a_macos_job_off_the_strata_cpu_count_lands_in_no_class`

### D63: An arm is unplaceable when at least the target of its landed repetitions in a stratum ran there and none was placed

- **Decided in**: implementation
- **Status**: superseded by D79
- **Alternatives**: count every settled repetition, landed or not
- **Why**: only a landed repetition's jobs ran to be placed; one that did
  not land says nothing about whether the runners can be placed.
- **Cost**: an arm whose repetitions keep failing to land is stopped by
  the not-landing refusal instead.
- **Enforced at**: `tasks/ci_experiment/speed_class_counts.py` — `if self.placed_count(arm) or len(reasons) < target:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_fewer_than_target_unplaced_or_one_placed_is_not_unplaceable`

### D64: The target that raises the cap gives the arm wanting the most pushes room for its shortfall at that target

- **Decided in**: implementation
- **Status**: superseded by D80
- **Alternatives**: raise the target by one, as "nothing to push" does
- **Why**: raising `--repetitions` raises the shortfall with the cap, so
  the target `T'` must satisfy `3T' - landed >= shortfall + (T' - T)`;
  one more would often leave the arm still capped.
- **Cost**: the class to top up may change at the new target, so the
  command can over-ask.
- **Enforced at**: `tasks/ci_experiment/speed_class_counts.py` — `math.ceil((needed - self.target) / (TOP_UP_CAP_MULTIPLE - 1)),`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_raising_the_cap_gives_the_arm_short_the_most_room_for_its_shortfall`

### D65: The top-up reads a settled run's repetition jobs from its saved copy, fetching only a run with none, through a transport that reserves every request

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - fetch a fresh copy at every push step
  - count the speed reads apart from the harness's hourly limit
- **Why**: a settled run's copy never changes, so a later push step or
  push reads it with no request; the harness's one hourly limit then
  covers everything a push asks of GitHub, and a read that reaches it
  stops before its next request.
- **Cost**: a copy saved under the default root is trusted as settled;
  removing it costs one fetch again.
- **Enforced at**:
  - `tasks/ci_experiment/speed_records.py` — `offline=bool(saved),`
  - `tasks/ci_experiment/speed_records.py` — `self._record.reserve()`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_speed_records.py::test_a_saved_copy_of_a_settled_run_is_never_fetched_again`
  - `tests/unit/tasks/ci_experiment/test_speed_records.py::test_every_request_is_reserved_against_the_harness_record`

### D66: A failed speed read is transient when GitHub did not answer, and needs a change otherwise

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: let the CI timing tool's refusals end the push uncaught
- **Why**: the push's exit codes already sort refusals into "wait" and
  "change something"; a 5xx or a timeout clears by waiting, a copy that
  cannot be read does not.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/speed_records.py` — `raise SpeedRecordsUnreachableError(run_id, str(error)) from error`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_speed_records.py::test_a_github_read_that_fails_is_a_transient_refusal`

### D67: The target policy is chosen once per push step, landed count for an A/A experiment and speed classes otherwise, in a module of its own

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - top up every experiment by speed class
  - keep the policies in `push.py`, as the plan placed them
- **Why**: an A/A experiment measures the runners, so topping it up by
  the calibration it may be checking would presume its answer; the
  policies and the final states they return sit in `top_up.py` so that
  `push.py` and `commands.py` share them without a cycle.
- **Cost**: two policies behind one interface.
- **Enforced at**:
  - `tasks/ci_experiment/push.py` — `    if settings.measures_one_commit_against_itself:`
  - `tasks/ci_experiment/top_up.py` — `class SpeedClassTarget:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_an_aa_experiment_tops_up_by_landed_count_and_reads_no_speed`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_e1s_draw_tops_up_the_slow_class_by_one_baseline_repetition`

### D68: Every push step waits for its unsettled attempts before working out a push, whatever the OS

- **Decided in**: plan
- **Status**: active
- **Alternatives**: wait only for macOS, as before
- **Why**: a pending repetition cannot be placed in a class until its run
  completes, so a push that did not wait could push for a class its
  pending repetitions would fill.
- **Cost**: an ubuntu push behind a run in flight now waits for it; a
  dry run still does not, and sizes its push as though the pending
  repetitions land in no class.
- **Enforced at**: `tasks/ci_experiment/push.py` — `def _awaited_before_pushing(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_push_waits_for_pending_repetitions_then_counts_them_at_the_cap`

### D69: Alternation picks the arm with the larger actual push, the baseline on a tie

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the arm with fewer repetitions landed or pending
- **Why**: an arm with no room, or no shortfall in its class, has nothing
  to push however few it has landed; under the landed-count policy the
  larger push is the arm behind, as before.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/schedule.py` — `return max(pushing, key=lambda arm: (pushes[arm], -order.index(arm)))`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_re_running_after_a_rejection_alternates_by_the_larger_push`

### D70: With nothing for the named arms to push, push reports the target met, the other arm that can push, or the cap reached, and exits 0

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse at the cap, exiting 1
- **Why**: the cap is a final state of the experiment, not a fault to
  retry, and an `--arm` naming only an arm with nothing to push should
  say what the other arm could do rather than call the experiment stuck.
- **Cost**: a caller must read the report, not the exit code, to tell
  the three apart.
- **Enforced at**: `tasks/ci_experiment/top_up.py` — `return AnotherArmCanPush(self.named, other, self.actual_push(other))`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_every_arm_short_and_capped_is_classes_too_thin`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_named_arm_at_its_cap_names_the_other_arm_that_can_push`

### D71: An arm's attempts that land nothing are counted in a row per arm over one invocation, under either target policy

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - count attempts of both arms together
  - stop only a speed-class top-up
- **Why**: alternation can push one arm several times running, and an
  arm whose repetitions keep being skipped or missing would otherwise
  spend the day's runs; the stop protects an A/A experiment as much.
- **Cost**: an A/A experiment can now stop where it did not before.
- **Enforced at**: `tasks/ci_experiment/push.py` — `counts[arm] = 0 if attempt.tally.landed else counts.get(arm, 0) + 1`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_three_attempts_of_an_arm_in_a_row_that_land_nothing_stop_the_push`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_attempts_that_land_nothing_do_not_stop_a_push_a_landing_interrupts`

### D72: Only a completed run with a landed repetition has its repetition jobs read

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read every listed run
- **Why**: a repetition that did not land lands in no class, and a run
  in flight has no copy to save, so reading either costs requests for
  nothing.
- **Cost**: a dry run behind a run in flight does not count that run's
  landed repetitions.
- **Enforced at**: `tasks/ci_experiment/push.py` — `or run.state is AttemptRunState.IN_FLIGHT`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_repetition_not_landed_takes_no_place_and_its_run_is_not_read`

### D73: The target line opens each invocation once, not each push step

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: print it at every push step
- **Why**: an alternating push takes many steps, and one line saying what
  the target means is enough for a slug begun under the older meaning.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/push.py` — `_announce_the_target(request, settings, ports)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_every_push_opens_with_its_target_line`

### D74: An experiment's strata are mapped beside the class counts, not in `design.py`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `experiment_strata` in `design.py`, as the plan placed it
- **Why**: `design.py` is imported across the harness; keeping the one
  function that needs `ci_timing` beside its only user leaves the rest
  of the harness free of it.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/speed_class_counts.py` — `def experiment_strata(oses: Iterable[str]) -> dict[Stratum, tuple[str, ...]]:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_experiment_strata_map_each_os_label_to_its_stratum`

### D75: The live ports load the committed calibration and the default signatures for every task that builds them

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: build the speed ports for `ci-experiment:push` alone
- **Why**: one composition root keeps the ports in step; both files are
  committed and small.
- **Cost**: a malformed signatures or calibration file also refuses
  `ci-experiment:runs` and `ci-experiment:quota`.
- **Enforced at**: `tasks/ci_experiment/commands.py` — `speed_classification = live_speed_classification()`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_speed_records.py::test_an_unreadable_calibration_file_refuses_by_name`

### D76: A job or task time regresses per class only when it also rose by more than 2 s

- **Decided in**: implementation (the user's decision)
- **Status**: active
- **Alternatives**:
  - keep the 5% task rule and the baseline-maximum job rule alone
  - raise the task ratio above 5%
- **Why**: the A/A experiment `speed-calibration-ubuntu-2` was rejected
  within its fast class on `deps:install:python` (+0.18 s) and
  `test:integration:hooks` (+1.28 s), both over 5% of a short, noisy
  task; an absolute floor keeps such rises from rejecting, while a rise
  that costs real time still does. A task's median must rise by more
  than 5% and more than 2 s; a job's must pass the baseline maximum by
  more than 2 s. Crate counts and the critical path keep their rules,
  and `--pooled-stratum` keeps the rule from before speed classes, with
  no floor, so its goldens are unchanged.
- **Cost**: a real regression of under 2 s in a short task or job goes
  unflagged per class; the document's regression kinds do not name the
  floor.
- **Enforced at**:
  - `tasks/shared/ci_timing/comparison.py` — `REGRESSION_FLOOR_SECONDS = Fraction(2)`
  - `tasks/shared/ci_timing/comparison.py` — `baseline.maximum + floor_seconds,`
  - `tasks/shared/ci_timing/comparison_pooled.py` — `figures, before, after, floor_seconds=NO_REGRESSION_FLOOR`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestPooledAndPerClassRulesDiffer::test_per_class_a_task_6_percent_but_1_28_s_slower_is_no_regression`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestPooledAndPerClassRulesDiffer::test_per_class_a_task_6_percent_and_2_5_s_slower_is_a_regression`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestPooledAndPerClassRulesDiffer::test_pooled_a_task_6_percent_but_1_28_s_slower_is_still_a_regression`

### D77: A critical path is judged only when every job on it is placed in a class of its own stratum, and its other strata's jobs agree across the arms

- **Decided in**: review of PR #336 (the coordinator's decision)
- **Status**: active
- **Alternatives**:
  - place only the stratum's own jobs on the path, as before (decision 21
    as first written), judging a `macos` path across ubuntu's two classes
  - record the pooling and warn on a critical-path comparison
  - judge each class's paths only among runs whose other strata's classes
    match, leaving the rest out
- **Why**: a `macos` critical path runs through ubuntu jobs, and ubuntu is
  now calibrated into two classes, so placing only the `macos` jobs let
  the ubuntu runner draw decide a critical-path figure with nothing saying
  so. Each path job is now placed by its own stratum's classification. A
  path through an unplaced job, a job that reports no OS, or two classes of
  one stratum is left out for that run; a class whose paths' jobs of
  another stratum fall in more than one of its classes across the arms is
  left out whole, under a reason of its own, so a critical path is never
  judged silently across speed classes. Another stratum with no entry is
  its one uncalibrated class. A left-out path job of another stratum never
  sets `recalibration_needed`, which speaks for the stratum compared.
- **Cost**: a `macos` critical path is judged only once the ubuntu path
  jobs of both arms drew one class; until then a mixed draw leaves the
  class's paths out, and records from before the probe give none.
- **Enforced at**:
  - `tasks/shared/ci_timing/comparison.py` — `def _paths_judged_in(`
  - `tasks/shared/ci_timing/comparison.py` — `return self.classification(stratum).place(job)`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPathsThroughAnotherStratum::test_paths_whose_ubuntu_jobs_differ_in_class_between_arms_are_left_out`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPathsThroughAnotherStratum::test_a_path_through_an_unplaced_job_of_another_stratum_is_left_out`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPathsThroughAnotherStratum::test_a_path_whose_other_strata_jobs_share_one_class_is_judged`

### D78: An uncalibrated stratum is judged as one class with the 2 s floor, and the document and report say it was uncalibrated

- **Decided in**: review of PR #336 (the coordinator's decision)
- **Status**: active
- **Alternatives**:
  - make the floor a property of the classification, so an uncalibrated
    stratum is judged with no floor, as `--pooled-stratum` is
  - mark an uncalibrated stratum as pooled across speed classes
- **Why**: D76 did not say whether its floor reaches a stratum with no
  calibration, which judges every runner as one class whatever its speed.
  The floor keeps a short task's noise from rejecting, and that noise does
  not depend on whether the stratum's runner speeds were calibrated, so
  the floor applies there too. What an uncalibrated judgement lacks is
  said instead: the document's `stratum_uncalibrated`, validated against a
  per-class judgement with no calibration, and the report's class and
  verdict lines both say `uncalibrated: judged as one class of unmeasured
  speed`. `pooled_across_speed_classes` stays false, since the rule judged
  is the per-class one, not the pooled rule from before speed classes.
- **Cost**: a `macos` rise of up to 2 s in a task or past a job's baseline
  maximum is within noise where before speed classes it was rejected, on
  runners whose speed is not classified; a reader must check
  `stratum_uncalibrated` beside `pooled_across_speed_classes`.
- **Enforced at**:
  - `tasks/shared/ci_timing/comparison.py` — `stratum_uncalibrated=placement.of_the_stratum.calibration is None,`
  - `tasks/shared/ci_timing/comparison_report.py` — `JUDGED_UNCALIBRATED = "uncalibrated: judged as one class of unmeasured speed"`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_an_uncalibrated_marker_disagreeing_with_the_judgement_is_refused`
  - `tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_an_uncalibrated_strata_class_and_verdict_say_how_it_was_judged`

### D79: An arm is unplaceable when the target of its landed repetitions in a stratum have not been placed since its last placed one, a repetition with no job on the stratum's OS among them

- **Decided in**: review of PR #336
- **Status**: active
- **Alternatives**:
  - keep D63, refusing only while nothing was ever placed
  - refuse at the target of unplaced repetitions in all, placed or not
- **Why**: under D63 a probe that broke after one repetition was placed
  never refused, and a landed repetition with no job on the stratum's OS
  was neither placed nor unplaced yet took room under the cap, so in both
  cases the top-up pushed to three times the target, macOS minutes
  included, for a fault the refusal exists to catch. Counting from the
  last placed repetition catches a probe that breaks mid-experiment, and
  a repetition with no job of the OS is unplaced under a reason of its
  own. Repetition numbers rise with each push, so the repetitions after
  the last placed one are the ones landed since.
- **Cost**: an arm whose runners drift out of the spans for the target's
  worth of repetitions in a row is refused even if they would return.
- **Enforced at**: `tasks/ci_experiment/speed_class_counts.py` — `reasons = self.unplaced_since_the_last_placed(arm)`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_target_many_unplaced_since_the_last_placed_is_unplaceable`
  - `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_target_many_repetitions_with_no_job_on_the_os_are_unplaceable`

### D80: The target that raises the cap is the largest any short arm needs for room for its shortfall at that target

- **Decided in**: review of PR #336
- **Status**: active
- **Alternatives**: keep D64, working the target out for the arm wanting
  the most pushes
- **Why**: the target an arm needs depends on its landed repetitions as
  well as its shortfall: raising the target by one raises the arm's
  shortfall by one and its cap by three, so it needs a target of at least
  its landed count plus its push, less the target, over two. An arm with
  the smaller shortfall but more landed, as after a re-run at a lower
  `--repetitions`, can need the larger target, so the command D64 printed
  could still leave it without room. Each arm with a push is worked out,
  the largest kept, and never less than the target plus one.
- **Cost**: none beyond D64's.
- **Enforced at**: `tasks/ci_experiment/speed_class_counts.py` — `def _target_with_room_for(self, arm: Arm) -> int:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_speed_class_counts.py::test_raising_the_cap_gives_every_short_arm_room_by_the_target_it_needs`

### D81: A per-class target below compare-ci's minimum is warned of, not refused

- **Decided in**: review of PR #336
- **Status**: active
- **Alternatives**:
  - refuse a per-class target below `MINIMUM_RUNS_PER_ARM`
  - leave the two numbers to agree only through `DEFAULT_REPETITIONS`
- **Why**: with `--repetitions 3` push reported the target met while
  compare-ci called every class too thin and pointed back at push. The
  warning reads compare-ci's `MINIMUM_RUNS_PER_ARM`, so the two cannot
  drift apart, and it is printed both where the target is announced and
  where it is reported met. A refusal would also stop the small targets
  a dry run or a deliberately short experiment uses, which still push
  and land as asked; an A/A target is a landed count compare-ci never
  judges per class, so it gives no warning.
- **Cost**: a push below the minimum still spends runs that cannot be
  judged per class.
- **Enforced at**: `tasks/ci_experiment/top_up.py` — `def too_thin_to_judge(target: int) -> tuple[str, ...]:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_per_class_target_below_what_compare_ci_judges_warns`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_thin_per_class_target_met_says_compare_ci_will_call_it_too_thin`

### D82: A job on another runner label is left out as not calibrated for it, asking for no recalibration

- **Decided in**: decided by the user, 25 December 2026, after validation
  found the work item asking for a recalibration on a label change
- **Status**: active
- **Alternatives**: leave such a job out as uncalibrated and report its
  stratum as needing recalibration, as the work item first said
- **Why**: a job on another label says nothing about the calibrated
  runners, so recalibrating the stratum from it would not help; the
  remedy is to run the experiment on the calibrated label, through a new
  slug with `--os <the calibrated label>`. A figure beyond the outermost
  class span, or a calibration on another probe, still asks for
  recalibration. The work item's criterion and Requirement 3 were
  amended to the built behaviour.
- **Cost**: a stratum whose runners move to a new label shows only
  left-out jobs, not a recalibration request, until the contributor
  recalibrates on the new label.
- **Enforced at**: `tasks/shared/ci_timing/speed_classes.py` — `def sets_recalibration_needed(self) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_speed_classes.py::test_a_job_on_another_runner_label_is_not_calibrated_for`
  - `tests/unit/tasks/shared/ci_timing/test_speed_classes.py::test_only_another_probe_or_a_figure_beyond_needs_a_recalibration`
  - `tests/unit/tasks/shared/ci_timing/test_comparison.py::test_a_job_on_another_label_asks_for_no_recalibration`

### D83: The probe step's macOS budget is 20 s, the same as ubuntu's

- **Decided in**: the user, 25 December 2026, after the macOS probe check
  read from `e1-release-guard-macos-2` found one step over 15 s
- **Status**: active
- **Alternatives**:
  - keep 15 s and record the macOS check as failed, with a follow-up item
    to shrink the workload on macOS
  - raise `timeout-minutes` with it
- **Why**: the 15 s figure was set for the one-part probe, before the
  single-core and memory parts were added; the three-part probe's five
  3-CPU `macos-latest` steps in E1 took 11, 15, 13, 16 and 11 s. 20 s is
  the ubuntu budget (D44), and the 2-minute timeout stays the backstop for
  a hang, tied to the 60 s deadline.
- **Cost**: each measured macOS job may spend up to 20 s on the probe, a
  larger share of the epic's macOS job time than 15 s.
- **Enforced at**:
  - `tasks/README.md` — `slow runners included, and at most 20 s on a 3-CPU macOS runner. It prints`
  - `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md` — `runner, slow runners included, and at most 20 s on every macOS runner`
  - `meta/work/PP-1068-size-the-runner-speed-probe-s-workload-for-intel-macos.md` — `(20 s, PP-1063 D83) on a typical runner, well inside the 60 s deadline`
- **Pinned by**: `tests/unit/tasks/test_measure.py::TestMeasureNamespaceDocs::test_runner_speed_probe_is_documented`
