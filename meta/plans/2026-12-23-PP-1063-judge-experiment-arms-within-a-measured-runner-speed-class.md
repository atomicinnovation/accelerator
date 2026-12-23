---
type: "plan"
id: "2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"
title: "Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan"
date: "2026-12-23T02:27:33+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1063"
parent: "work-item:PP-1063"
derived_from: ["codebase-research:2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class"]
relates_to: ["work-item:PP-1043", "work-item:PP-1015", "work-item:PP-1020", "work-item:PP-1045", "work-item:PP-1050", "work-item:PP-1014", "plan:2026-12-20-PP-1045-ci-cpu-count-and-test-identities", "plan:2026-12-20-PP-1020-build-the-ci-timing-tool", "plan:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"]
tags: ["build-system", "ci", "measurement", "experiments"]
revision: "14d935d9c31978583808014e667fd818363bd2df"
repository: "accelerator"
last_updated: "2026-12-23T02:27:33+00:00"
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
  experiment's saved records, reports the outcome, and writes the stratum's
  entry in `tasks/shared/ci_timing/runner_speed_calibration.toml`. The ubuntu
  entry is committed, with its ledger entry.
- `measure:compare-ci`:
  - places each job in a speed class and judges each class on its own;
  - reports thin classes with the runs each arm needs;
  - applies the failed-task and lane test-count guards over the whole
    stratum;
  - writes comparison document version 2.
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
  pinned checksum live in a stdlib-only module, `tasks/shared/runner_speed.py`,
  which both `tasks/host.py` and the reader import.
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
  uncalibrated.
- No speed classes in the baseline inventory, `measure:check-coverage` or
  `measure:check-ci-accuracy`.
- No pooled mode for `measure:compare-ci` once Phase 6 merges (see "For the
  user").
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

## Decision Log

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
   prints `runner speed: not measured (<why>)` and exits 0. That line does
   not match the contract, so the reader records speed not reported with
   the reason `NO_RUNNER_SPEED_LINE` ("the job's log has no runner speed
   line"). The step stays unconditional, with no `continue-on-error`,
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
8. **Where the workload lives (planner).** It lives in
   `tasks/shared/runner_speed.py`, with stdlib only: the parts, the repeat
   count, the pinned checksum, the measuring and the line. `tasks/host.py`
   prints the line. `ci_log_contract.py` holds the label, the line pattern,
   the probe task name and the probe command. The reader compares the
   checksum with `runner_speed.PINNED_CHECKSUM`. The generator mirrors the
   command as `PROBE_RUNNER_SPEED`, as it mirrors `REPORT_CPU_COUNTS`, and a
   test pins that the two agree.
9. **The three parts are named from the start (planner).**
   `ProbePart(StrEnum)` has `ALL_CORE = "all-core"`,
   `SINGLE_CORE = "single-core"` and `MEMORY = "memory"`, and
   `SHIPPED_WORKLOAD = (ProbePart.ALL_CORE,)`. Growing the workload to three
   parts then changes the checksum and the workload, but not the record's
   shape, so it needs no second version bump.
10. **The all-core part's work is per CPU (planner).** Each of the
    `psutil.cpu_count()` worker processes runs the same fixed unit (iterated
    SHA-256 from a fixed seed). A repeat's time is the wall time for all of
    them. The checksum covers one unit's digest per part, and every worker's
    digest must agree with it. So the checksum is the same on every runner,
    whatever its CPU count. A disagreement is a workload error (decision 5).
    One warm-up repeat is discarded; then `REPEATS = 5`. The unit size is
    tuned in Phase 1, so that a repeat takes about 0.5 s on this machine,
    and Phase 3 confirms it against the 10 s ubuntu budget.
11. **Contract line format (planner).** One line:

    `runner speed: all-core 1.2345 s (lowest 1.2001 s, highest 1.3002 s); checksum 9f86d081884c7d65`

    Further parts repeat the `<part> <figure> s (lowest …, highest …)`
    group, separated by `; `, in workload order, before the checksum.
    Figures are printed to 4 decimal places, and the record stores them as
    floats that round-trip through `str`, which `exactly()` relies on.
12. **The probe's task figure is excluded by task name (planner).**
    `task_records` drops transcripts named `host:runner-speed`. Execution
    time and the critical path subtract the step whose command is
    `mise run host:runner-speed`. The step stays in `JobRecord.steps`.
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
    `NotReportedReason` gains:
    - `NO_RUNNER_SPEED_LINE` ("the job's log has no runner speed line");
    - `RUNNER_SPEED_CHECKSUM_DIFFERS` ("the runner speed line's checksum
      differs from the probe's pinned checksum");
    - `CLASSIFYING_PART_NOT_PROBED` ("the job's probe ran no classifying
      part"), which Phase 6 adds.
14. **Warmth (planner).** A repetition is warm when its `rust_cache` is
    `Reported` and every restore has `full_match`. A `NotReported` cache
    reading is cold, because the record cannot vouch for it.
15. **Calibration input order and limits (planner).** `calibrate-speed`
    reads the repetition jobs of the stratum from the runs given. It orders
    them by repetition number, then baseline before candidate, and takes the
    first 40. A repetition with no probe line, or no release-guard figure,
    is unusable: it is listed, and takes no part, and counts toward the 40.
    The grouping figure is the `test:integration:release-guard` task's
    `Finished in` time, a named constant `SPEED_GROUPING_TASK`. All usable
    repetitions must share one runner label set, or the task refuses.
16. **Zero guard band (planner).** With a guard band of 0, a part separates
    two groups when their figures do not interleave and the gap is positive.
    Its multiple then counts as unbounded, and ties between unbounded
    multiples go to the all-core part.
17. **Class names (planner).** Classes are ordered fastest first (lowest
    classifying figure).
    - One class is `only`, and two are `fast` and `slow`.
    - Three or more are `fast`, `middle 1`, …, `slow`.
    - An uncalibrated stratum's single class is `every runner`.

    The names are written to the calibration file and printed as they are.
18. **Calibration file format (planner).** The file is
    `tasks/shared/ci_timing/runner_speed_calibration.toml`, with
    `format_version = 1` and one `[[stratum]]` table per calibrated
    stratum. Each table holds:
    - `os`, and `cpus` for macOS only;
    - `runner_label`, `outcome`, `classifying_part` and `why_this_part`;
    - `guard_band_seconds`, `grouping_task`, `experiment` and `runs`;
    - `[[stratum.class]]` tables, each with `name`,
      `observed_lowest_seconds`, `observed_highest_seconds`,
      `lowest_seconds` and `highest_seconds` (the class span).

    Seconds are decimal strings. The loader follows `load_reference_figures`
    (`accuracy.py:601-625`): named refusals, unknown keys refused, duplicate
    strata refused. `tomlkit` writes the file, replacing only the stratum's
    own table. The comparison document names the file's path and sha256, as
    it names the failure signatures (`failures.py:138-170`).
19. **Placement (planner).** Placement is a method of the stratum's
    calibration, and returns `Placed(speed_class)` or `LeftOutForSpeed`. For
    a job in a calibrated stratum, the first rule that holds decides:
    1. Speed not reported → `SPEED_NOT_REPORTED`, with the record's reason.
    2. Classifying part absent → `SPEED_NOT_REPORTED`
       (`CLASSIFYING_PART_NOT_PROBED`).
    3. `runner_labels != (runner_label,)` → `UNCALIBRATED`.
    4. Figure within a class span (closed interval) → placed.
    5. Figure between two adjacent class spans → `UNCLASSIFIED`.
    6. Otherwise → `UNCALIBRATED`.

    `UNCALIBRATED` sets `recalibration_needed` on the comparison. In an
    uncalibrated stratum, a reported speed is placed in `every runner`, and
    an unreported one is `SPEED_NOT_REPORTED`. `LeftOutReason` gains
    `SPEED_NOT_REPORTED`, `UNCLASSIFIED` and `UNCALIBRATED`, and also
    `PATH_SPANS_SPEED_CLASSES`.
20. **Critical paths by class (planner).** A run's critical path is judged in
    a class when every path job of the stratum is placed in that same class.
    A path job left out for speed leaves the path out with that reason, and
    path jobs in two classes leave it out as `PATH_SPANS_SPEED_CLASSES`.
    Critical paths are judged only in macOS strata (D60), which this item
    leaves as one class.
21. **Class verdicts (planner).** `ClassVerdict` has the members
    `TOO_THIN = "too thin"`, `REJECTED`, `ACCEPTED` and `WITHIN_NOISE`. A
    class's runs per arm are the values of the figure under test placed in
    it. A class with no runs in either arm is not listed. Within a judged
    class, any other figure with fewer than 5 values in either arm is listed
    as not judged, as today.
22. **Top-up outcome when capped (planner).** When every short arm is at its
    cap, push pushes nothing and returns `ClassesTooThin`. That outcome
    prints "too few runs" with each stratum's class counts per arm, and
    exits 0 like "nothing to push", because it is a final state, not a
    refusal to retry.
23. **Top-up reads records through a port (planner).** `ExperimentPorts`
    gains `repetition_speeds: RepetitionSpeeds`, which yields, per settled
    run, each repetition job's `(os label, repetition number) →
    JobRecord`. Its production adapter calls `record_for`, saving copies
    under the default root, through a transport that counts every request
    against the harness's `ApiRequestRecord`. So the hourly limit covers
    it. A run is read once per push step.
24. **Experiment strata (planner).** An experiment's strata come from its
    OS labels:
    - `ubuntu-*` → `Stratum(ubuntu)`;
    - `macos-*` other than intel → `Stratum(macos, cpus=3)`, PP-1050's
      qualifying count;
    - `macos-*-intel` → `Stratum(macos-intel)`.

    A macOS job on another CPU count lands in no class.
25. **Ubuntu waits too (planner).** Once Phase 7 merges, every push step
    waits for unsettled attempts before working out a push, as macOS pushes
    do today. `_awaited_before_macos_pushes` becomes `_awaited_before_pushing`.
    This is a behaviour change for ubuntu-only experiments, and is
    documented.
26. **Alternation picks by shortfall (planner).** `alternating_arm` picks the
    arm with the larger wanted push, with baseline on a tie, instead of the
    one with fewer landed repetitions.

## Phase 1: The Runner-Speed Probe Task

### Overview

Add `mise run host:runner-speed`. It runs the shipped workload with no input
from the repository, cache or network, prints the contract line, and never
exits non-zero because of the workload.

### Changes Required:

#### 1. The workload

**File**: `tasks/shared/runner_speed.py` (new, stdlib only)
**Changes**:

- `ProbePart`, with three members (decision 9).
- `SHIPPED_WORKLOAD`, `REPEATS = 5` and `WARM_UP_REPEATS = 1`.
- `UNIT_ROUNDS`, the iterated SHA-256 count per unit, tuned once
  (decision 10).
- `PartMeasurement(part, figure, lowest, highest)`. The figure is the median
  of the repeats, taken with `statistics.median_low`, so that it is always
  one of the repeats.
- `measure_part(part, *, repeats, timed_repeat) -> PartMeasurement`, with
  `timed_repeat` injected for tests.
- `workload_checksum(workload) -> str`: the SHA-256 of each part's unit
  digest, in order, as 16 hex digits.
- `PINNED_CHECKSUM: Final`, beside the workload.
- `ProbeFailedError(Exception)`, raised when a worker's digest disagrees.
- `probe_line(measurements, checksum) -> str` (decision 11).
- The all-core part uses a `ProcessPoolExecutor` sized by `psutil`'s
  logical count. The pool is created before timing, and the warm-up repeat
  is discarded.

#### 2. The contract

**File**: `tasks/shared/ci_log_contract.py`
**Changes**: Add:

- `RUNNER_SPEED = "runner speed"`;
- `RUNNER_SPEED_LINE`, a compiled pattern capturing the part groups and the
  checksum;
- `RUNNER_SPEED_TASK = "host:runner-speed"`;
- `RUNNER_SPEED_COMMAND = f"mise run {RUNNER_SPEED_TASK}"`.

#### 3. The task

**Files**: `tasks/host.py`, `mise.toml`
**Changes**:

- Add `@task(name="runner-speed") def runner_speed(context)`. It measures
  each part of `SHIPPED_WORKLOAD` and prints `probe_line`. On any `Exception`
  from measuring, it prints `runner speed: not measured (<why>)` and
  returns.
- Add `[tasks."host:runner-speed"]` with `run = "invoke host.runner-speed"`
  and no `depends`.

#### 4. Tests (red first)

**File**: `tests/unit/tasks/test_host_runner_speed.py` (new)

- A part whose timed repeats take 3, 1 and 2 units has the figure 2, the
  lowest 1 and the highest 3.
- The task's output matches `RUNNER_SPEED_LINE`, carries `PINNED_CHECKSUM`,
  and has each part's figure between its lowest and highest. It runs with a
  reduced `UNIT_ROUNDS` patched in, and the checksum test below covers the
  real unit.
- `workload_checksum(SHIPPED_WORKLOAD) == PINNED_CHECKSUM`, computed from one
  real unit per part, in-process.
- Run from `tmp_path`, with `socket.socket` patched to raise, the line
  carries `PINNED_CHECKSUM`.
- A workload that raises, or whose workers' digests disagree, makes the task
  return normally, printing `runner speed: not measured (...)` and no line
  matching the contract.
- `deps:install:python` is not in `host:runner-speed`'s task closure, and
  the module imports only the stdlib and psutil. The test models on
  `test_host_cpu_counts.py:67-83`.
- `tests/unit/tasks/test_mise.py`: the new task is registered without
  `depends`, as `host:cpu-counts` is.

#### 5. README

**File**: `tasks/README.md`
**Changes**: A "Runner speed probe" subsection beside the CPU-count
contract. It gives the command, the line format, what the checksum means and
when it changes (only with the workload), that the probe never fails its
step, and that it runs locally the same way.

### Success Criteria:

#### Automated Verification:

- [ ] New tests pass: `mise run test:unit:tasks --filter runner_speed`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full suite passes: `mise run`

#### Manual Verification:

- [ ] `mise run host:runner-speed` prints one contract line with the pinned
      checksum, in under 10 s on this machine.
- [ ] Run twice from a subdirectory and with networking off, it prints the
      same checksum, with figures within a few percent of each other.
- [ ] `UNIT_ROUNDS` is tuned so that a repeat takes about 0.5 s here, and the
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

**Files**: `tasks/shared/ci_timing/runner_speed.py` (new reader),
`tasks/shared/ci_timing/record.py`, `tasks/shared/ci_timing/reading.py`
**Changes**:

- The reader is `runner_speed(lines) -> Reading[RunnerSpeed]`. It mirrors
  `cpu_count.py`: it strips ANSI and searches. The first matching line is
  `Reported`, unless its checksum differs from `PINNED_CHECKSUM`, which is
  `NotReported(RUNNER_SPEED_CHECKSUM_DIFFERS)`. No matching line is
  `NotReported(NO_RUNNER_SPEED_LINE)`.
- `ProbePartFigure`, `RunnerSpeed` and the new reasons (decision 13).
- `JobRecord.runner_speed`.
- `CiRunRecord.schema_version: Literal[2] = CI_RUN_RECORD_VERSION`, with the
  named constant.
- In `reading.py`, `_LogReadings` gains `runner_speed`. `unreadable()`
  propagates its reason, and `_readings_of` and `job_record` fill it.

#### 2. Probe step out of execution time and the critical path

**Files**: `tasks/shared/ci_timing/reading.py`,
`tasks/shared/ci_timing/job_graph.py`
**Changes**:

- `_probe_step_seconds(steps)` sums the execution of steps whose mapped
  command is `RUNNER_SPEED_COMMAND`. It counts 0 for a step that did not
  run.
- `job_record`'s `execution` becomes the API span less that sum.
- `JobGraph.from_workflow` maps each job's steps through its workflow job,
  and `_GraphJob` gains `probe_seconds`. `execution_seconds` subtracts it,
  so the chain selection and `_path_of` both read the probe-free time.

#### 3. No task figure for the probe

**File**: `tasks/shared/ci_timing/task_records.py`
**Changes**: `_step_task_records` skips the transcript named
`RUNNER_SPEED_TASK`.

#### 4. Tests (red first)

- **Contract lines** (`tests/unit/tasks/shared/ci_timing/test_runner_speed.py`,
  new):
  - A fixture line after GitHub's timestamp alone, and one after a timestamp
    and a coloured `[host:runner-speed]` prefix, are each `Reported` with
    every part's figure, lowest and highest.
  - A line whose checksum differs is `NotReported(RUNNER_SPEED_CHECKSUM_DIFFERS)`.
  - The `not measured` line and a log without the line are both
    `NotReported(NO_RUNNER_SPEED_LINE)`.
- **The probe step** (`test_reading.py`):
  - A fixture job with a 12 s probe step has an execution time 12 s less
    than its API start to completion.
  - No `TaskRecord` names `host:runner-speed`.
  - A job without a probe step keeps today's execution time.
- **The critical path** (`test_job_graph.py`): a fixture run whose path job
  has a 12 s probe step has a path 12 s shorter than the same run with the
  probe step's command renamed.
- **Probe safety** (`test_qualification.py`): a `main` fixture run whose
  jobs print `not measured` qualifies, and its jobs' speed reads as not
  reported.
- **Older copies** (`test_run_copy.py`): the `layout-v1` copies, saved before
  the probe, rebuild with every job's `runner_speed` as
  `NotReported(NO_RUNNER_SPEED_LINE)`, and the record's `schema_version`
  is 2.
- **Version** (`test_record.py`): `parse_record` refuses versions 1 and 3,
  naming the file. This replaces the "version 2 is refused" test.
- **The double** (`doubles.py`): `job_record` gains `runner_speed`,
  defaulting to a reported all-core figure of `1.0` s, so that comparison
  tests place their jobs. `NO_RUNNER_SPEED_LINE` is available as a named
  double.

#### 5. Golden and version bumps

The CI run record's version rule (decision 2): a shape change bumps the
version, with no upgrade. Regenerate and review:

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

- "The record" lists the runner speed reading.
- State that execution time and the critical path exclude the probe step,
  and that the probe yields no task figure.
- Set out the CI record's version rule.
- Bump the documented `schema_version` to 2.

### Success Criteria:

#### Automated Verification:

- [ ] CI timing tests pass: `mise run test:unit:tasks --filter ci_timing`
- [ ] Baseline inventory digest tests pass unchanged: `mise run test:unit:tasks --filter format_digest`
- [ ] Offline accuracy check passes: `mise run measure:check-ci-accuracy -- --offline`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full suite passes: `mise run`

#### Manual Verification:

- [ ] `mise run measure:ci-run -- <a recent main run> --offline` writes a
      version 2 record, with every job's speed not reported and execution
      times equal to the version 1 record's.
- [ ] Whoever holds the baseline copies reruns `measure:baseline-inventory
      --check` and confirms the committed inventory still regenerates.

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
build-docs), add:

```yaml
      - name: Probe the runner's speed
        run: mise run host:runner-speed
```

#### 2. The generator's refusal

**File**: `tasks/ci_experiment/generator.py`
**Changes**:

- Add `PROBE_RUNNER_SPEED = "mise run host:runner-speed"`.
- Add `RunnerSpeedNotProbedError(ChangeRequiredError)`, whose message is: the
  job does not run the probe, unconditionally, straight after its CPU-count
  step, so its repetitions could not be placed in a runner speed class.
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
  `mise run host:cpu-counts` step whose next step is not the probe,
  unconditional and without `continue-on-error`.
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
  - the probe placed before the CPU-count step.
- **Generated workflows** (`test_generator.py:459-501`): every generated
  workflow, across job × OS × arm × cache policy, has no finding under the
  new rules, and its repetition job runs the probe straight after the
  CPU-count step.
- **Constants agree**: `PROBE_RUNNER_SPEED == ci_log_contract.RUNNER_SPEED_COMMAND`.
- **Refusal registry** (`test_commands.py:170-252`): `_refusals()` lists
  `RunnerSpeedNotProbedError`, so the exit-code test covers it.
- **The invariant** (`test_runner_speed_probe_workflow.py`): mutation tables
  on a deep copy of `main.yml` (probe removed, moved after another task,
  conditional, `continue-on-error`) each produce a finding naming the job.
  So does the synthetic `ci-experiment/**` workflow whose repetition job
  lacks the probe, or runs it after another `mise run` task. The real
  `main.yml` has no finding, and exactly 18 jobs are held to the rule.
- **A/A design** (`test_push.py`): a first push with `--candidate` equal to
  `--base` is accepted, and generates both arms from the same commit. This
  pins decision 4 before Phase 5 relies on it.

#### 5. README

**File**: `tasks/README.md`
**Changes**:

- The experiment section says the generator requires the probe, and names
  the refusal.
- The CPU-count subsection names the probe as the step after it.
- The 13 experiment-supported jobs are unchanged.

### Success Criteria:

#### Automated Verification:

- [ ] Generator and invariant tests pass: `mise run test:unit:tasks --filter "generator or runner_speed_probe or cpu_count_report"`
- [ ] Harness command tests pass: `mise run test:unit:tasks --filter test_commands`
- [ ] Read-only CI checks pass: `mise run check`
- [ ] Full suite passes: `mise run`

#### Manual Verification:

- [ ] After merge, a `main` run's 18 measured jobs each log one probe line
      with the pinned checksum.
- [ ] Every ubuntu probe step takes at most 10 s, and every macOS one at
      most 15 s, read from `measure:ci-run`'s per-step times.
- [ ] `measure:ci-run` on that run records each job's runner speed as
      reported, and the probe step is absent from its execution time.
- [ ] The run qualifies under PP-1050 (`Qualification.qualifying`).
- [ ] `mise run ci-experiment:push -- --dry-run ...` for one supported job
      shows the probe step in the generated repetition job.

---

## Phase 4: Compute a Calibration

### Overview

Add `measure:calibrate-speed`, the calibration domain, the calibration file's
model, loader and writer, and the ledger's calibration template. Everything
here works from saved records, and nothing is live.

### Changes Required:

#### 1. The calibration domain

**File**: `tasks/shared/ci_timing/speed_calibration.py` (new)
**Changes**:

- `SPEED_GROUPING_TASK = "test:integration:release-guard"`,
  `MAXIMUM_CALIBRATION_REPETITIONS = 40`, `MINIMUM_WARM_REPETITIONS = 20`
  and `SPEED_GROUP_GAP = Fraction(1, 10)`.
- `CalibrationRepetition(run, job, repetition, arm, warm, grouping_seconds,
  runner_labels, speed)`, built from a `JobRecord` by
  `calibration_repetitions(records, stratum)` (decisions 14 and 15).
- `speed_groups(warm) -> tuple[SpeedGroup, ...]`: sorted by grouping
  figure, split wherever `next - previous > previous * SPEED_GROUP_GAP`.
- `guard_band(part, warm) -> Fraction`: the widest
  `highest_seconds - lowest_seconds` over the warm repetitions.
- `PartSeparation(part, guard_band, adjacent_gaps)`, where each gap is
  `Separated(gap, multiple)` or `Interleaved(overlap)`. `separates` holds
  when every adjacent gap is `Separated` with `gap > 2 * guard_band`
  (decision 16).
- The outcome is `CalibrationOutcome(StrEnum)`: `HOLDS = "holds"`,
  `ONE_GROUP_OBSERVED = "one group observed"`, `FAILS = "fails"` and
  `TOO_COLD = "too cold"`. The last is reported, but is not an outcome of the
  calibration.
- `calibrate(repetitions, stratum) -> Calibration`, which carries:
  - the outcome;
  - the groups;
  - every part's `PartSeparation`;
  - the classifying part and why: the largest narrowest-gap multiple, or
    all-core on a tie or on one group;
  - the classes, each with its observed span and class span (decision 17);
  - the cold count and the unusable repetitions;
  - `writes_entry`, true for `HOLDS`, and for `ONE_GROUP_OBSERVED` outside
    macOS.

#### 2. The calibration file

**File**: `tasks/shared/ci_timing/runner_speed_calibration.py` (new)
**Changes**:

- `RUNNER_SPEED_CALIBRATION_FILE = Path(__file__).with_name("runner_speed_calibration.toml")`.
- The models are `StratumCalibration` and `SpeedClass(name, observed:
  Span, class_span: Span)`, with `Span(lowest, highest)` as `Fraction`.
- `load_calibration(path) -> SpeedCalibration`: the file may be absent,
  which reads as no strata calibrated. Every other refusal is named, as in
  decision 18.
- `write_stratum_entry(path, calibration)` uses `tomlkit`, replacing only
  that stratum's table. The file is not committed in this phase.

#### 3. The task

**Files**: `tasks/measure.py`, `mise.toml`
**Changes**:

- Add `@task(name="calibrate-speed")` with the arguments `--experiment`,
  `--run` (iterable `<run-id>[/<attempt>]`), `--os`, `--cpus`, `--offline`,
  `--copies`, `--signatures` and `--repository`, each with help.
- Records come from `record_for`, as in `compare_ci`.
- It prints the report: each repetition's run, repetition, arm, probe
  figures with lowest and highest, grouping figure, warm or cold, and group;
  then each part's guard band and adjacent gaps (shortfall or overlap on
  "fails"); then the outcome, the classifying part and why, and the classes.
- It writes the entry when `writes_entry`, and says so.
- Every outcome exits 0, and a refusal exits 1.
- Add `[tasks."measure:calibrate-speed"]` with
  `depends = ["deps:install:python"]`. Keep it out of `check` and `default`,
  add it to the measure-reaching list in `test_mise.py:281-301`, and add it
  to the each-argument-has-help test.

#### 4. The ledger template

**Files**: `meta/measurements/PP-1014-experiment-ledger.md`,
`tests/unit/tasks/test_experiment_ledger.py`
**Changes**:

- Add the template kind "Runner speed calibration", with the fields:
  stratum and runner label, experiment slug and base commit, run IDs per
  arm, a per-repetition table, guard band per part, outcome, classifying
  part and why, and status.
- On "fails", the outcome field also holds which parts were tried and how
  far each fell short.
- Add the section `## Runner speed calibrations`.
- The test pins the template's fields, as decision 21 of PP-1015 pinned the
  others.

#### 5. Tests (red first)

**File**: `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py`
(new), using fixture records from `doubles.py` with release-guard task
records and probe figures:

- Release-guard figures that include 800, 820, 900, 1,000 and 1,100 s split
  those five into {800, 820, 900} and {1,000, 1,100}.
- Two groups whose all-core figures lie more than twice the guard band apart
  hold, with each class span widened by the guard band.
- A gap of exactly twice the guard band fails, and so does a smaller gap or
  interleaved figures.
- When two parts both separate, the one with the larger multiple classifies;
  on an equal multiple, all-core classifies.
- Three groups of which only one adjacent pair separates fail.
- One group is "one group observed", with one class named `only`, and
  writes an entry on ubuntu but not on macOS.
- "Fails" writes no entry.
- A cold repetition takes no part in any group or guard band.
- Warm all-core spreads of 0.2, 0.5 and 0.3, and a cold one of 2.0, give a
  guard band of 0.5. A group observed from 4.0 to 4.4 then has the class
  span 3.5 to 4.9.
- 40 repetitions of which 19 are warm are too cold, with a cold count of 21,
  and write nothing. 20 warm among the first 40 give an outcome, and
  repetitions past the 40th are ignored and listed.
- A repetition without a probe line, or without a release-guard figure, is
  unusable and listed.
- Mixed runner labels are refused.
- `rust_cache` not reported is cold.
- A zero guard band follows decision 16.

The file's tests:

- writing then loading round-trips exact decimals;
- writing one stratum keeps another's table;
- an absent file is no calibration;
- unknown keys, duplicate strata, a missing field and a malformed decimal
  are each refused, naming the file.

In `test_measure.py`, the task reads fixture copies offline, prints the
report, writes the entry into a monkeypatched path for "holds", and leaves
the path untouched for "fails" and "too cold".

#### 6. README

**File**: `tasks/README.md`
**Changes**: A "Runner speed calibration" subsection. It covers the A/A
experiment, warm and cold, the 10% gap rule, guard bands and separation, the
outcomes, the file's format, and when to recalibrate:
- when a comparison reports it;
- when the runner label changes;
- when GitHub announces a change to the runner image.

Recalibrating is a deliberate commit, with its ledger entry.

### Success Criteria:

#### Automated Verification:

- [ ] Calibration tests pass: `mise run test:unit:tasks --filter "speed_calibration or runner_speed_calibration or calibrate_speed"`
- [ ] Ledger template test passes: `mise run test:unit:tasks --filter experiment_ledger`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full suite passes: `mise run`

#### Manual Verification:

- [ ] `mise run measure:calibrate-speed -- --help` lists every argument with
      help.
- [ ] Run against E1's four ubuntu runs offline (from a copy of
      `workspaces/pp-1043/.accelerator-measure/ci` passed as `--copies`), it
      lists all 20 repetitions as unusable, with no probe line, and writes
      nothing.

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

   `mise run measure:calibrate-speed -- --experiment speed-calibration-ubuntu-1 --os ubuntu --run <each run id>`

   - If fewer than 20 repetitions are warm and fewer than 40 have landed,
     raise `--repetitions` toward 20 per arm (40 in all) and calibrate again.
   - **Too cold** (fewer than 20 warm of 40): append a ledger entry with the
     experiment ID and cold count before anything is re-run. Run again under
     a new slug once `main`'s Rust cache entries are back. After two
     too-cold attempts, the item waits on PP-1017 or on the user raising the
     Actions cache budget, and the ledger says which.
   - A push PP-1062 refuses for a failed repetition is restarted under a new
     slug, and does not count as one of the two experiments.
3. **Outcome**:
   - **Holds or one group observed**: commit the written
     `runner_speed_calibration.toml` entry with the ledger entry. Check that
     every probe line carried the pinned checksum, and that every probe step
     took at most 10 s on runners of every group observed. Phases 6 and 7
     proceed.
   - **Fails (first experiment)**: add the single-core and memory parts to
     `SHIPPED_WORKLOAD`, re-pin `PINNED_CHECKSUM`, and re-tune so that the
     whole probe stays within 10 s on slow runners. Each change starts from
     a failing test in `test_host_runner_speed.py`. Merge to `main`, then run
     the second experiment, `speed-calibration-ubuntu-2`, from step 1.
   - **Fails (second experiment)**: follow the failure path:
     1. The ledger entry says which parts were tried, and how far each
        overlapped or fell short of twice its guard band.
     2. Create the follow-up work item under PP-1014, citing the entry.
     3. Add it to `blocked_by` of every item in PP-1063's `blocks`, and to
        PP-1014's child list.
     4. Make sure `tasks/README.md` documents the probe and its figures
        only: remove the classes, recalibration and per-class report text,
        which Phase 4 described as forthcoming.
     5. Close PP-1063 done. Phases 6 and 7 are not built.
4. **macOS live check**:

   `mise run ci-experiment:push -- --slug speed-probe-macos --arm baseline --base <same commit> --candidate <same commit> --job test-unit --os macos-latest --repetitions 3`

   The check passes when at least 3 repetitions land on 3-CPU runners, each
   with the pinned checksum and a probe step of at most 15 s. Record it in
   the ledger. If the runners or the gate do not admit it, record the check
   as pending, create the follow-up item under PP-1014, and carry on with
   ubuntu's evidence.

### Success Criteria:

#### Automated Verification:

- [ ] On "holds" or "one group observed", the committed file loads:
      `mise run test:unit:tasks --filter runner_speed_calibration`
- [ ] The ledger template test passes with the new entry:
      `mise run test:unit:tasks --filter experiment_ledger`
- [ ] Full suite passes: `mise run`

#### Manual Verification:

- [ ] The ledger entry carries, for every repetition: its run ID, its probe
      figures with their lowest and highest, its release-guard figure,
      whether it was warm, and its group. It also carries each part's guard
      band, the outcome, and (on "holds") the classifying part and why.
- [ ] The calibration file's label, outcome, classifying part, spans, guard
      band, experiment and run IDs agree with the ledger entry.
- [ ] On "holds", every adjacent gap of classifying figures exceeds twice
      the guard band. On "one group observed", the file has one class.
- [ ] The macOS check is recorded as passed, or as pending with its
      follow-up item.

---

## Phase 6: Judge the Arms Within Speed Classes

### Overview

`measure:compare-ci` places every admitted job of the stratum in a speed
class, and judges each class on its own. It applies the failed-task and lane
test-count guards over the whole stratum, reorders the verdicts, and writes
comparison document version 2. This phase merges only after Phase 5 holds or
observes one group.

### Changes Required:

#### 1. Placement

**File**: `tasks/shared/ci_timing/speed_classes.py` (new)
**Changes**:

- `Placed(speed_class)` and `LeftOutForSpeed(reason, not_reported)`.
- `StratumCalibration.place(job)`, as in decision 19.
- `UncalibratedStratum.place(job)` places every reported speed in
  `every runner`.
- `calibration_for(stratum, calibration_file)` returns the stratum's
  calibration, or an `UncalibratedStratum`.

#### 2. The comparison

**File**: `tasks/shared/ci_timing/comparison.py`
**Changes**:

- `LeftOutReason` gains the reasons in decision 19.
- `compare_arms` gains `calibration: StratumCalibration | UncalibratedStratum`.
  Admission through `Stratum` is unchanged.
- A new `_ClassedRun` holds each admitted job's placement. Jobs left out for
  speed are listed with their reason, and the record's `not_reported`.
- `_gather` is called per class over the jobs placed in that class. Lanes
  are not gathered per class.
- `_critical_path_class(run)` follows decision 20.
- `_test_count_guard(baseline_runs, candidate_runs, seen)` gathers lane
  counts with today's `lane_count`, over every admitted job whatever its
  placement, and returns regressions by decision 6.
- `_failing_tasks` is unchanged, since it already reads every candidate
  job.
- The verdict order becomes:
  1. **rejected**: a failing task, a test-count regression, or a regression
     in any judged class;
  2. **too few runs**: no class judged;
  3. **accepted**: every judged class's candidate median of the figure
     under test is below its baseline minimum;
  4. **within noise**.
- The document is version 2:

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
      sha256: str | None
      runner_label: str | None
      classifying_part: ProbePart | None

  class ArmComparison(RecordModel):
      schema_version: Literal[2] = COMPARISON_DOCUMENT_VERSION
      stratum: Stratum
      calibration: CalibrationSource
      figure_under_test: str
      qualifying_only: bool
      baseline_runs: tuple[str, ...]
      candidate_runs: tuple[str, ...]
      speed_classes: tuple[SpeedClassComparison, ...]
      test_count_regressions: tuple[Regression, ...]
      left_out: tuple[LeftOut, ...]
      failing_candidate_tasks: tuple[FailingTask, ...]
      recalibration_needed: bool
      verdict: Verdict
  ```

  The figure under test's spread in each class gives each arm's lowest,
  median and highest judged timing.
- `set_figures` is unchanged.

#### 3. The report and the task

**Files**: `tasks/shared/ci_timing/comparison_report.py`, `tasks/measure.py`
**Changes**:

- The report prints, per class:
  - its runs per arm;
  - its spreads;
  - its verdict;
  - its regressions, or what it needs when too thin.

  Then come the test-count guard, the left-out list, the failing tasks, a
  "the stratum needs recalibrating" line when set, and the overall verdict.
- `compare_ci` loads `RUNNER_SPEED_CALIBRATION_FILE`, a module constant that
  tests monkeypatch, and passes the stratum's calibration. Its help names
  the per-class judging.

#### 4. Tests (red first)

**File**: `tests/unit/tasks/shared/ci_timing/test_comparison.py`, with
fixtures from E1's figures (decision 17's `fast` and `slow`):

- **Placement**: given classes `fast` and `slow` and a guard band, each of
  these holds on either side of a class:
  - a figure within the observed span, or beyond it by no more than the
    guard band, is placed;
  - a figure between the two class spans is unclassified;
  - a figure past the outermost class span is uncalibrated, and the
    comparison reports recalibration needed;
  - a job on the label `ubuntu-24.04` is uncalibrated;
  - a job without a probe line is left out as speed not reported.

  In an uncalibrated stratum, every reported figure is placed and nothing is
  unclassified or uncalibrated.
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
- **Rejected** names the class and the figure for each of: a task more than
  5% up in one judged class, a crate count more than 5% up, and a job
  median above the baseline maximum.
- **Every judged class accepting** is accepted; one accepting and one within
  noise is within noise.
- **Failed tasks**: a candidate run with a failed task, in a too-thin class
  or left out for speed (each of the three reasons), with no class judged,
  is rejected. This flips
  `test_a_failed_task_in_too_few_runs_is_listed_but_judges_nothing` into
  `test_a_failed_task_rejects_even_when_no_class_is_judged`, a deliberate
  change of behaviour.
- **Test-count guard** (decision 6):
  - A fast-class candidate run whose lane count is below the stratum's
    baseline lowest, which lies in the slow class, is rejected.
  - One below the fast-class baseline's lowest but not the stratum's is not
    rejected by the guard.
  - A candidate run left out as unclassified, uncalibrated or speed not
    reported, whose lane count is below the baseline's lowest, is rejected.
    So a speed reason never removes a lane from the guard.
  - With 2 runs per arm, a fallen count is rejected.
- **Post-merge**: before- and after-merge `main.yml` fixture records whose
  figures fall in two classes, one with fewer than 5 on one side. The other
  class is judged alone, that one is reported too thin, and each side's runs
  per class are printed. Before-merge records built from pre-probe copies
  are left out as speed not reported and never pooled.
- **Critical paths**: a macOS path whose jobs lie in two classes is left out
  as `PATH_SPANS_SPEED_CLASSES`.
- **Document**: it carries each class with runs per arm, each arm's lowest,
  median and highest of the figure under test, the verdict and the
  regressions, and `schema_version` is 2.
- **Baseline inventory**: `set_figures` over runs with mixed speed readings
  gives the same figures as before. Its existing tests pass unchanged.

#### 5. Golden and version bumps

Comparison document version rule (PP-1020 decision 4): a shape change bumps
`schema_version`. Regenerate and review:

- `tests/unit/tasks/fixtures/ci-timing/comparison-example.json` and its test
  (`test_comparison.py:1397-1464`);
- `test_measure.py:4712-4840`, for the JSON key order and
  `schema_version == 2`;
- `compare-ci-golden/records-ubuntu.json` and `.txt`, and
  `records-macos.json` and `.txt`. These are built from doubles with
  reported speed, so they show one `every runner` class judged.
- `compare-ci-golden/copies-ubuntu.json` and `.txt`. These are built from
  pre-probe fixture copies, so every job is left out as speed not reported
  and the verdict is too few runs. That is the deliberate pin for "copies
  saved before the probe".
- `test_comparing_ci_runs_is_documented` (`test_measure.py:1443-1463`), and
  its phrases in `tasks/README.md`, for the new verdict order and per-class
  wording.

The baseline inventory and index digests are unchanged, because
`set_figures` is untouched. The record version is unchanged in this phase.

#### 6. README and the epic

**Files**: `tasks/README.md`,
`meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
**Changes**:

- The README's "Comparing CI runs" covers:
  - placement and the left-out reasons;
  - per-class judging, with thin classes and the runs needed;
  - the whole-stratum guards;
  - the new verdict order;
  - the recalibration line;
  - document version 2.
- Check PP-1014's "Stratification" and "Decision rule" bullets against the
  shipped rule. Amend them only where they differ, and sync PP-1014 if
  amended.

### Success Criteria:

#### Automated Verification:

- [ ] Comparison tests pass: `mise run test:unit:tasks --filter "comparison or compare_ci or speed_classes"`
- [ ] Measure task tests pass: `mise run test:unit:tasks --filter test_measure`
- [ ] Baseline inventory tests pass unchanged: `mise run test:unit:tasks --filter baseline_inventory`
- [ ] Read-only CI checks pass: `mise run check`
- [ ] Full suite passes: `mise run`

#### Manual Verification:

- [ ] `measure:compare-ci --os ubuntu` over the calibration experiment's two
      arms prints each class with runs per arm and a verdict. A/A arms
      should be within noise or too few runs, never rejected.
- [ ] Over E1's runs, every job is left out as speed not reported, and the
      verdict is too few runs, not rejected.
- [ ] Over two probe-bearing `main` runs sets, the report prints each side's
      runs per class.

---

## Phase 7: Top Up a Thin Class

### Overview

`ci-experiment:push` counts each arm's settled repetitions per speed class
of each experiment stratum. It waits on pending ones, tops up the class
nearest its target, and stops at a cap of three times the target per arm.

**This phase starts only after PP-1062 merges** (its Phase 2 gives
`RepetitionOutcome` per repetition and the settled count), and after Phase
6. It must merge to `main` before any experiment relies on it.

### Changes Required:

#### 1. Strata and class counts in the harness

**Files**: `tasks/ci_experiment/speed_class_counts.py` (new),
`tasks/ci_experiment/design.py`
**Changes**:

- `experiment_strata(oses)` follows decision 24.
- `ClassCounts`: for each stratum, class and arm, the repetition numbers
  landed in that class. It is built from PP-1062's settled outcomes, with
  each repetition's job placed through `calibration_for(...).place(job)`.
  Settled repetitions left out for speed land in no class, and neither do
  those PP-1062 counts as not landed.
- `target_met(stratum)`: some class holds the target in every arm.
- `shortfall(arm, class) = max(0, target - landed)`.
- `class_to_top_up(stratum)`: the smallest summed shortfall, with the faster
  class on a tie.
- `wanted_push(arm)`: the largest shortfall in each unmet stratum's class to
  top up.
- `room_under_cap(arm) = 3 * target - landed`, where `landed` is the count
  of distinct repetition numbers PP-1062 counts as landed, whatever their
  class.
- The push is `min(wanted, room)`.

#### 2. The port

**Files**: `tasks/ci_experiment/push.py`, `tasks/ci_experiment/harness.py`
(ports wiring), `tasks/ci_experiment/speed_records.py` (new adapter)
**Changes**:

- `ExperimentPorts.repetition_speeds` follows decision 23. The adapter
  builds records with `record_for`, through a transport counting requests
  against `ApiRequestRecord`. It matches repetition jobs by
  `repetition_job_name(branch, os, n)`.

#### 3. The push

**File**: `tasks/ci_experiment/push.py`
**Changes**:

- `_awaited_before_pushing` replaces `_awaited_before_macos_pushes`
  (decision 25).
- `_next_attempt` sizes the attempt by the arm's push, from `ClassCounts`,
  instead of `lacking_toward`.
- `NothingToPush` is returned when every stratum's target is met.
- `ClassesTooThin` is returned when an unmet stratum's every short arm is at
  its cap (decision 22). `report_of` prints it.
- `alternating_arm` follows decision 26.
- The progress lines print the class counts per arm.

#### 4. Tests (red first)

**Files**: `tests/unit/tasks/ci_experiment/test_speed_class_counts.py` (new),
`test_push.py`, with `push_world.py` extended so `FakeGitHub` serves
repetition-job records with probe figures, through a fake
`RepetitionSpeeds`:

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
  - Every short arm at its cap with the target unmet pushes nothing, and
    reports too few runs with each class's counts per arm.
  - A repetition that ran on ubuntu and 3-CPU macOS takes one place under
    the cap.
- **Landing in a class**:
  - A repetition PP-1062 counts as not landed lands in no class and takes no
    room under the cap.
  - A settled repetition whose speed is not reported, or that is
    unclassified, or uncalibrated, lands in no class and takes room.
- **Waiting**: an arm with 2 pending and 13 settled repetitions waits for the
  pending ones. If both settle, it counts 15 against a cap of 15 and pushes
  nothing. If one is cancelled, it counts 14 and may push 1.
- **Ubuntu waits**: an ubuntu-only experiment now waits for unsettled
  attempts before pushing. This is a deliberate change to the tests that pin
  today's no-wait ubuntu push.
- **API cost**: the request record counts every request the speed records
  make, pinned by a request-count test, and a run already read is not
  fetched again in the same step.

#### 5. README and the epic

**Files**: `tasks/README.md`, PP-1014
**Changes**:

- The README's `ci-experiment:push` section covers: the target per class,
  the class topped up, the cap, the "too few runs" outcome, ubuntu waiting,
  and the extra API cost.
- Check PP-1014's bullets again, and sync if amended.

### Success Criteria:

#### Automated Verification:

- [ ] Harness tests pass: `mise run test:unit:tasks --filter ci_experiment`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full suite passes: `mise run`

#### Manual Verification:

- [ ] After merge, `ci-experiment:push --dry-run` on the calibration slug
      prints class counts per arm, and would push nothing, since its target
      is met.
- [ ] A live push for a new experiment's thin class pushes the expected arm
      and count, and a re-run once those land reports "nothing to push" or
      the next top-up.
- [ ] The request counts printed stay within the hourly limit for a two-run
      top-up.

---

## Testing Strategy

### Unit Tests:

- **The probe**: the median and extremes of its repeats, the checksum
  pinned to the workload, independence from cwd and network, and the safety
  wrapper.
- **The record**: the contract line readings (timestamp only, mise prefix,
  wrong checksum, absent, not measured), the probe-free execution time and
  critical path, no probe task figure, and older copies reading as not
  reported.
- **The workflows**: the generator refusal mutations, every generated
  workflow, and the `main.yml` and synthetic experiment invariants.
- **The calibration**: the gap rule, guard bands, separation, all four
  outcomes, ties, cold and unusable repetitions, the 40 limit, and the
  file's round trip and refusals.
- **The comparison**: placement boundaries, E1-derived verdicts, the
  whole-stratum guards (including speed-left-out runs and fewer than 5
  runs), post-merge class splits, and the document.
- **The top-up**: class choice, ties, strata, the cap, landing rules,
  waiting, and API cost.

### Integration Tests:

- `mise run measure:compare-ci` and `measure:calibrate-speed` over fixture
  copies offline (`test_measure.py`).
- `test:integration:measure` keeps passing on both OSes; the probe step in
  `check-measure-harness` exercises the probe on real runners.

### Manual Testing Steps:

1. `mise run host:runner-speed` locally, twice, offline.
2. After Phase 3 merges, read a `main` run with `measure:ci-run`, and check
   probe lines, step times (at most 10 s on ubuntu, 15 s on macOS) and
   qualification.
3. Phase 5's calibration and macOS check, as written there.
4. After Phase 6, compare the calibration arms and E1's arms.
5. After Phase 7, a dry-run, then a live top-up.

## Performance Considerations

- The probe's budget is at most 10 s per ubuntu job and 15 s per macOS job,
  checked live in Phases 3 and 5. The all-core pool startup is outside the
  timed repeats, but inside the step's time.
- `calibrate-speed` and the top-up read records built from copies. Copies
  are saved once and reused, and the top-up's requests count against the
  harness's hourly limit.

## Migration Notes

- Saved `record.json` files at version 1 are not upgraded. Rebuild them from
  their copies (`measure:ci-run --offline`). Their jobs read as speed not
  reported.
- Comparisons of runs from before Phase 3's merge leave every job out as
  speed not reported once Phase 6 merges.
- Items that add or move a `main.yml` job running `host:cpu-counts` inherit
  the probe invariant once Phase 3 merges. Among them are PP-1017, PP-1024,
  PP-1028 and PP-1030.

## Golden and Version Bump Summary

| Format | Phase | Version rule | Bump | Files |
|---|---|---|---|---|
| CI run record | 2 | shape change bumps, no upgrade (decision 2) | 1 → 2 | `fixtures/ci-timing/record-example.json`, `example_record()`, `layout-v1/48501144593/attempt-1/record.json`, `layout-v1/50686327383/attempt-1/record.json`, `layout-v1/7/attempt-2/record.json`, `test_record.py` refusal test |
| Run copy layout | 2 | layout change bumps | none (stays 1) | none |
| Comparison document | 6 | shape change bumps (PP-1020 decision 4) | 1 → 2 | `fixtures/ci-timing/comparison-example.json`, `test_measure.py:4712-4840`, `compare-ci-golden/records-ubuntu.{json,txt}`, `compare-ci-golden/records-macos.{json,txt}`, `compare-ci-golden/copies-ubuntu.{json,txt}`, README phrases |
| Baseline inventory / index | 2, 6 | digest per released format (README "format-digests.toml") | none expected | `format-digests.toml` unchanged; re-pin the current index digest only if the index probe moves |
| Calibration file | 4 | new format | starts at 1 | `tasks/shared/ci_timing/runner_speed_calibration.toml` (written in Phase 5) |
| Ledger templates | 4 | template fields pinned by test | new kind | `meta/measurements/PP-1014-experiment-ledger.md`, `test_experiment_ledger.py` |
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
