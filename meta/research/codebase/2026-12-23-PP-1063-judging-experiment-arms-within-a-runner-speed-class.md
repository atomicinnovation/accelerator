---
type: "codebase-research"
id: "2026-12-23-PP-1063-judging-experiment-arms-within-a-runner-speed-class"
title: "What judging experiment arms within a measured runner speed class needs, end to end"
date: "2026-12-23T02:15:05+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1063"
parent: "work-item:PP-1063"
relates_to: ["codebase-research:2026-12-20-PP-1015-ci-experiment-harness-and-ledger", "codebase-research:2026-12-20-PP-1020-ci-timing-tool", "codebase-research:2026-12-20-PP-1045-ci-cpu-count-and-test-identities", "codebase-research:2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease", "codebase-research:2026-12-22-PP-1052-count-a-topped-up-attempt-once"]
topic: "What judging experiment arms within a measured runner speed class needs, end to end"
tags: ["research", "codebase", "build-system", "ci", "measurement", "experiments", "ci-timing", "ci-experiment"]
revision: "c235a714eee1493bf89126489b4e0483138fd493"
repository: "accelerator"
last_updated: "2026-12-23T02:15:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What judging experiment arms within a measured runner speed class needs, end to end

**Date**: 2026-12-23T02:15:05+00:00
**Author**: Toby Clemson
**Git Commit**: c235a714eee1493bf89126489b4e0483138fd493 (parent 69513435)
**Branch**: jj workspace `runner-speed`
**Repository**: accelerator

## Research Question

What does PP-1063 (judge experiment arms within a measured runner speed
class) need, end to end? In particular:

- where a probe step goes in the generated experiment workflow and in
  `main.yml`'s measured jobs (the generator under `tasks/ci_experiment/`
  and the workflow checks);
- how the CI timing tool reads and records per-job lines such as the
  CPU-count line, and how a probe figure would be recorded and kept out
  of job and critical-path figures (`tasks/shared/ci_timing/`);
- how strata and the decision rule work today in `measure:compare-ci`;
- how top-up counting works, and where PP-1062's per-repetition outcomes
  plug in;
- what a calibration file and a `measure:calibrate-speed` task would
  touch;
- what E1's saved runs offer for calibration and for fixtures.

All paths below are relative to the `runner-speed` workspace unless
stated otherwise. PP-1062 is read from `workspaces/harness-landed` (HL)
and E1 from `workspaces/pp-1043`, both read-only.

## Summary

- **The probe step can follow PP-1045's CPU-count pattern exactly.** The
  generator does not insert steps. It copies the job's own steps from
  `main.yml` and refuses a job that lacks the CPU-count step straight
  after `jdx/mise-action`. So adding `mise run host:runner-speed` after
  the CPU-count step in each `main.yml` job carries it into every
  experiment automatically. Two things then need extending:
  - the generator's adjacency rule, from a pair of steps to a triple, with
    a new `ChangeRequiredError` subclass;
  - the test-only workflow rules in `tests/unit/tasks/cpu_count_report_rules.py`.
- **The record reader is ready to take a new reading; the record model is
  not.**
  - A probe line would be read like the CPU-count line: a contract in
    `tasks/shared/ci_log_contract.py`, a reader beside `cpu_count.py`, and
    a new field threaded through `reading.py`'s `_LogReadings`.
  - Records are strict pydantic models at `schema_version: Literal[1]`,
    with no upgrade path, and nothing in production reads a saved record
    back. "Old records stay readable" in practice means "old *copies*
    rebuild with speed not reported". Literal reading of an old
    `record.json` needs a first-ever upgrade in `parse_record`.
- **Nothing today takes a step out of a job's execution time or a
  critical path.** Both use the job's own API `started_at`→`completed_at`,
  not steps. Taking the probe out means subtracting its step's duration,
  which the record has per step (and `ApiJob.steps` has for the graph). The
  probe's mise output would also become a task figure today, because
  every mise-prefixed transcript in any step does.
- **`compare-ci` must change in substance, not only in shape.**
  - Today, too-few-runs is decided *before* a failed task can reject
    (`comparison.py:818-824`); PP-1063 reverses that.
  - The lane test-count guard is just a `LaneFigure` judged inside
    `_judge`, so it is skipped under 5 values; PP-1063 wants it over the
    whole stratum whatever the classes.
  - Job admission (`_Gathering._admitted`) is where class placement
    belongs, beside `Stratum.reason_to_leave_out`.
- **Top-up has no link to the timing tool today.**
  - `ci-experiment:push` reads only GitHub run and job status, and nothing
    in `tasks/ci_experiment/` imports `tasks/shared/ci_timing`.
  - Ubuntu-only pushes never wait for runs to finish; they count pending
    and in-flight attempts as landed.
  - PP-1062 (HL; only Phase 1 implemented) introduces `RepetitionOutcome`
    per repetition number, the seam for a per-class count. But a class
    needs each settled repetition's probe figure, which only a CI timing
    record holds. Push therefore needs a new port that builds records for
    settled runs, and must wait for completion on ubuntu too.
- **E1 offers fixtures and a rehearsal, not a calibration.**
  - E1's 20 ubuntu repetitions are all warm (every Rust cache restore was
    a full match), all `ubuntu-latest`, all 4 CPUs.
  - The 10% gap rule splits them exactly as the findings did: one gap
    over 10% (914.68→1078.19 s, 17.9%), giving fast 9 (6 baseline, 3
    candidate) and slow 11 (4 baseline, 7 candidate).
  - They carry no probe, and two of E1's four ubuntu runs have no saved
    `record.json`, although their copies (logs) are saved.

## Detailed Findings

### 1. The probe step: the task, the generator and the workflow checks

**The CPU-count task to mirror**
- `tasks/host.py:22-37` defines `@task(name="cpu-counts")`. It prints
  `physical cores (psutil)`, then `LOGICAL_CPUS` (`logical CPUs (psutil)`),
  then `usable CPUs`, then Node's available parallelism. The logical line
  is printed before Node runs (pinned at `tests/unit/tasks/test_host_cpu_counts.py:57-64`).
- It is registered at `mise.toml:947-949` as `run = "invoke host.cpu-counts"`,
  deliberately with **no `depends`**. It runs on the `build` dependency
  group that mise's `postinstall` hook installs (`mise.toml:55-56`), which
  is pinned by `test_host_cpu_counts.py:67-68, 79-83`.
- `host:runner-speed` should keep that property; depending on
  `deps:install:python` would add a `uv sync` to every job.
- `tasks/__init__.py:69` adds the `host` collection, so a new `@task` in
  `host.py` is picked up without further registration.
- Nothing pins "runs from any directory". The task relies on mise running
  from the config root. Requirement 1's "from any directory and without
  the network" needs its own test.

**The generator** (`tasks/ci_experiment/generator.py`)
- `REPORT_CPU_COUNTS = "mise run host:cpu-counts"` (`:21`).
- `CpuCountsNotReportedError(ChangeRequiredError)` (`:75-81`).
- `_require_testable` runs its checks in this order (`:139-157`):
  publishing, unknown job, can-repeat-alone, OS, **CPU count**
  (`:155-156`), timeout.
- `_reports_cpu_counts_once_its_tools_are_installed` (`:166-174`) requires
  an adjacent pair: a `jdx/mise-action` step, then a step whose
  `run.strip()` is the command, with no `if:` and no `continue-on-error`.
  The probe rule is the same check, extended to the next step.
- Steps are copied from `main.yml` in order (`test_every_other_step_is_mains_in_order`,
  `tests/unit/tasks/ci_experiment/test_generator.py:273`). The only rewrites
  are restore-only cache steps (`cache_actions.py:74-93`, applied at
  `generator.py:289-336`), which keep each step's index. So the probe keeps
  its `main.yml` position.
- Repetitions are one job with an `os × rep` matrix (`repeat_over`
  `:234-245`), named `<slug> / <arm> / ${{ matrix.os }} / rep ${{ matrix.rep }}`
  (`:248-265`).
- The added gate job (`gate_job.py:34-87`) reports CPU counts in the shell
  form and runs no `mise run` task. Requirement 1 names only repetition
  jobs, so the gate needs no probe. A probe there would face the gate's
  trust-boundary constraints (PP-1015 decision 7, D76).
- A new refusal class must be listed in `_refusals()` at
  `tests/unit/tasks/ci_experiment/test_commands.py:170-252`. If it is not,
  `test_every_refusal_class_is_exercised_by_the_exit_code_test` (`:255`)
  fails.
- Refusal tests to model on: `test_generator.py:402-456`. These are step
  mutators on `document["jobs"]["check-cli"]["steps"]`, parametrised and
  asserting the error class and message.

**The workflow invariants** (test-only, `tests/unit/tasks/cpu_count_report_rules.py`)
- Constants `REPORT_STEP_NAME`, `HOST_TASK`, `HOST_TASK_FORM` and
  `SHELL_FORM` are at `:16-20`.
- `reports_before_any_other_task` (`:39-45`) requires the CPU report
  before any step running another `mise run` task. `runs_another_task`
  (`:35-36`) uses `tests/unit/tasks/mise_task_graph.py:11, 58-59`.
  Because the probe is itself a `mise run` task, it **must** come after
  the CPU report, which is what Requirement 1 says anyway.
- `has_the_right_form` / `follows_mise_directly` (`:56-71`) pin the
  "straight after mise" rule.
- `workflows_held_to_the_cpu_count_report` (`:96-102`) checks `main.yml`
  plus every workflow that `run_by_experiment_pushes`
  (`tasks/ci_experiment/branches.py:112-132`) says a `ci-experiment/**`
  push runs. No workflow other than `main.yml` matches today.
- `tests/unit/tasks/test_cpu_count_report_workflow.py` holds:
  - mutation tables on a deep copy of `main.yml` (`:97-192`);
  - a synthetic experiment workflow (`:207-227`);
  - the trigger-shape tables (`tests/unit/tasks/ci_experiment_trigger_shapes.py`).
- `test_generator.py:459-501` applies the same rules to every generated
  workflow, across job × OS × arm × cache policy. A probe rule module can
  follow the same `Rule`/`Finding` house style.

**`main.yml` jobs running `mise run host:cpu-counts`**

Each runs it straight after "Install dependencies" (jdx/mise-action).

| Job | Line | Runner | Next `mise run` task |
|---|---|---|---|
| test-unit | 57 | ubuntu-latest, macos-latest | `test:unit` |
| test-integration | 140 | ubuntu-latest, macos-latest | `test:integration` |
| test-e2e | 232 | ubuntu-24.04, macos-latest | `test:e2e` |
| test-visual-regression | 296 | ubuntu | `test:e2e:visualiser:docker` |
| check-build-system | 355 | ubuntu | `build-system:check` |
| check-visualiser-server | 401 | ubuntu | `server:check` |
| check-cli | 478 | ubuntu | `cli:check` |
| check-supply-chain | 543 | ubuntu | `deny:check` |
| check-architecture | 580 | ubuntu | `deps:install:nightly` |
| check-attribution | 678 | ubuntu | `notices:check` |
| check-visualiser-frontend | 731 | ubuntu | `frontend:check` |
| check-measure-harness | 780 | ubuntu, macos (job-level `continue-on-error`) | `test:integration:measure` |
| check-docs | 813 | ubuntu | `docs:check` |
| assemble-runtime | 874 | ubuntu | `vendor:check-trust-anchors` |
| smoke-runtime | 953 | macos-latest, macos-15-intel, ubuntu-latest, ubuntu-24.04-arm | `vendor:smoke-runtime` |
| prerelease | 1041 | macos-latest | `prerelease:prepare` |
| release | 1224 | macos-latest | `release:prepare` |
| build-docs | 1384 | ubuntu | `docs:build` |

- Three jobs have no mise and report CPU counts in the `getconf` shell
  form: `ci-passed` (`:839-841`), `approve-release` (`:1156-1158`) and
  `deploy-docs` (`:1410-1412`). See Open Questions.
- The probe would also run on `ubuntu-24.04-arm` and `macos-15-intel`
  (smoke-runtime). Those strata would stay uncalibrated, as one class.
- Experiment-supported jobs are the 13 from test-unit to check-docs
  (`test_generator.py:58-72`).
- The probe step must be unconditional, with no `if:` and no
  `continue-on-error`, as PP-1045 D4 chose for the CPU report. A failing
  probe then fails a judged job, which (by PP-1050) stops the `main` run
  from qualifying. This argues for a probe that cannot fail on a healthy
  runner.

### 2. The CI timing tool: reading, recording and excluding the probe

**How a contract line is read today**
- The contract is defined once in `tasks/shared/ci_log_contract.py:3-4`
  (`LOGICAL_CPUS`, `LOGICAL_CPUS_LINE`). A probe label and regex belong
  there too (PP-1020 D24).
- `read_job_log` (`ci_timing/job_log.py:11-46`) strips GitHub's timestamp
  into `StampedLine(at, text)` before any reader runs.
- `cpu_count` (`ci_timing/cpu_count.py:13-20`) strips ANSI and uses
  `.search`, so a mise `[task] ` prefix is tolerated without being
  parsed. The first match gives `Reported(int)`; no match gives
  `NotReported(NO_CPU_COUNT_LINE)`.
- A checksum mismatch needs a new `NotReportedReason`, alongside
  "no probe line" and a malformed line. Reasons live in the unique
  `StrEnum` at `record.py:20-57`.
- The probe reading is threaded through `reading.py`:
  - `_LogReadings` (`:107-123`) and its `unreadable()`;
  - `_readings_of` (`:126-148`);
  - `job_record` (`:159-216`).
  Jobs that did not run, carried-over jobs and missing logs already
  propagate a `NotReported`.
- `ci_timing` may import nothing outside `tasks/shared` (D99,
  `test_imports.py`). The pinned checksum must therefore live where both
  `tasks/host.py` and the reader can see it. `ci_log_contract.py` (in
  `tasks/shared`) is the natural home, beside the workload or imported by
  it.

**The record model and its version**
- `RecordModel` is `frozen, strict, extra="forbid"`
  (`tasks/shared/build_measurement/record_model.py:7-8`).
- `CiRunRecord.schema_version: Literal[1] = 1` (`record.py:311`) has no
  named constant.
- `JobRecord` (`record.py:230-256`) has `runner_labels`,
  `cpu_count: Reading[int]`, `execution_seconds`, `steps`, `tasks`,
  `rust_cache` and `failure`. `cpu_count` and `rust_cache` are required
  fields with no defaults.
- `parse_record` (`record.py:337-346`) has **no production caller**.
  `tasks/README.md:1056-1057` says every reader rebuilds the record from
  the copy. `test_record.py:215-221` pins that version 2 is refused.
- The README's convention for the build record (`tasks/README.md:920-924`)
  is that a breaking change bumps the version and adds an upgrade from the
  older raw JSON in `parse_record`. No such upgrade exists anywhere yet.
- What a version bump touches:
  - `tests/unit/tasks/fixtures/ci-timing/record-example.json` and
    `example_record()` (`test_record.py:48-212`);
  - the golden `layout-v1/*/record.json` files compared byte for byte
    with `read_run` (`test_run_copy.py:978-1003`);
  - the baseline inventory's format digests (`tasks/README.md:1295-1306`).
- No copy layout change is needed: the logs are already in every copy
  (PP-1020 decision 5).
- Downstream readers of `cpu_count` show where a probe field may need to
  be acknowledged:
  - `qualification.py:103-107`
  - `comparison.py:118-130, 440`
  - `accuracy.py:175-178, 347`
  - `baseline_inventory/figures.py:199-200, 266-286`
  - `baseline_inventory/job_listings.py:33, 73`
  - `baseline_inventory/index_document.py:522, 821`

**Execution time and critical path**
- Job execution is `ran_as.started_at → completed_at` from the API
  (`reading.py:187-189`). It is not first step to last; it includes
  "Set up job" and "Complete job".
- The critical path's `_GraphJob.execution_seconds`
  (`job_graph.py:51-55`) is the same API span. `_path_of`
  (`job_graph.py:186-195`) sums execution, runner queue and lock wait.
  The `wall_to_*` figures (`:198-218`) are attempt wall clocks, from which
  a step cannot be subtracted.
- Steps are matched by name: `WorkflowJob.map_steps`
  (`ci_timing/workflow.py:209-225`) maps an API step name to the workflow
  step's `display_name`, and records `StepRecord.command` as the `run`
  text. The probe step can therefore be identified by its command, as the
  generator does, rather than by its name.
- To take the probe out, subtract the duration of the step whose command
  is the probe:
  - from `execution_seconds` in `job_record`;
  - from `_GraphJob.execution_seconds`, since `ApiJob.steps` is available
    at `api_resources.py:128`.
- The AC phrase "12 s less than its elapsed time from first step to last"
  does not match today's definition (job start to job completion). The
  plan should fix the definition the test uses.

**Task figures**
- `task_records` (`ci_timing/task_records.py:43-60`) makes a `TaskRecord`
  for every coloured `[task]` transcript in every step.
- `comparison.add_job_figures` (`comparison.py:464-474`) turns every
  `TaskRecord` into a `TaskFigure` and a `CratesFigure`.
- So `host:cpu-counts` already yields a task figure today. The fixture
  `copies/pull-request/logs/attempt-1/16_Run integration tests (macos-latest).txt:12-15`
  shows `[host:cpu-counts]` and `[deps:install:python]` transcripts.
- A probe would do the same unless it is excluded, either by step command
  in `task_records` (`LoggedStep` has only `opened_by`, `job_log.py:49-56`)
  or in `add_job_figures`.

**Warmth and labels**
- `rust_cache.py:16-89` records each restore as
  `RustCacheRestore(key, restored_from, full_match)`. Warm means every
  restore has `full_match` true. The record does not tie a restore to a
  step.
- `NotReported(NO_CACHE_STEP)` arises when no cache step ran.
  Requirement 3 treats warm as "every restore its job makes matches". A job
  with no restore at all is vacuously warm under that reading; the
  calibration jobs (release-guard) do restore, so this is moot for ubuntu
  calibration.
- `JobRecord.runner_labels` comes from the API `labels`
  (`reading.py:203`). The "uncalibrated by label" check reads it. In E1
  every repetition's labels are exactly `["ubuntu-latest"]`.

### 3. `measure:compare-ci`: strata and the decision rule today

**`Stratum`** (`tasks/shared/ci_timing/comparison.py:86-133`)
- `Stratum(os, cpus: int | None)`. `parse` requires `--cpus` for macOS and
  refuses it elsewhere (`:90-116`).
- `cpu_count_reason_to_leave_out` (`:118-125`) gives
  `OFF_THE_STRATUMS_CPU_COUNT` or `CPU_COUNT_NOT_REPORTED`.
- `reason_to_leave_out` (`:127-130`) adds `DID_NOT_COMPLETE`.
- `LeftOutReason` (`:62-69`) is where `SPEED_NOT_REPORTED`, `UNCLASSIFIED`
  and `UNCALIBRATED` would join.
- `Stratum` and `LeftOutReason` are also used by the baseline inventory
  (`baseline_inventory/figures.py:16-24, 52-56, 173`) and
  `index_document.py:38-41, 690` through `set_figures` (`:733-754`).
  Changes ripple there.

**Admission and figures**
- `_Gathering._admitted` (`:411-423`) skips gate jobs and off-OS jobs, and
  lists jobs with a reason. This is where class placement fits.
- `_gather` (`:522-540`) gathers figures for one set of runs. A per-class
  comparison could gather each class as its own `_ArmFigures`, or key
  figures by class.
- Lane samples (`:282-293, 480-516`) include one per experiment
  repetition. A lane value is left out if any stratum job that ran the lane
  was left out (`seen.lane_jobs`, built from admitted and left-out jobs
  alike, `:327-330`). Once speed placement adds reasons, this rule leaves
  a lane out when *any* such job is unplaced. That needs care if the
  test-count guard is to read the whole stratum.
- Critical paths are judged only in macOS strata (`:425-448`, D60).

**Judging**
- `_regression` (`:620-657`):
  - a job or critical path regresses when the candidate median is above
    the baseline maximum;
  - a task or crate count regresses when the candidate median is above
    the baseline median × `Fraction(105,100)`, using exact `Fraction`
    arithmetic, so exactly 5% is not a regression;
  - a lane regresses when the candidate minimum is below the baseline
    minimum, or the lane is absent from the candidate.
- `_judge` (`:666-688`) marks any figure with fewer than 5 values in either
  arm as `NotJudged`. The **lane test-count guard is just one of these
  figures**, so it is skipped when thin.
- `_failing_tasks` (`:691-700`) reads the raw candidate records: every
  non-gate job of any OS, admitted or not.
- `compare_arms` (`:778-837`):
  1. Refusals come first (`:788-816`).
  2. Then `counted = min(...)` of the figure under test. Below 5 gives
     **`TOO_FEW_RUNS` with nothing judged, even when a candidate task
     failed** (`:817-821`), as pinned by
     `test_a_failed_task_in_too_few_runs_is_listed_but_judges_nothing`
     (`tests/unit/tasks/shared/ci_timing/test_comparison.py:1105`).
  3. Otherwise `_verdict` (`:717-730`) gives rejected (regressions or
     failing tasks), then accepted (candidate median below baseline
     minimum), then within noise.

**What PP-1063 changes here**
- The verdict order becomes rejected → too few runs → accepted → within
  noise. The failed-task and test-count guards read every run of the
  stratum, whatever its class or placement.
- The test above, and its README description, must flip.
- The test-count guard needs a stratum-wide lowest baseline count per
  lane, judged against every candidate run. Today it is a 5-value-gated
  figure.

**The document**
- `ArmComparison` (`:187-199`) carries `schema_version: Literal[1] = 1`
  and is written by `comparison_text` (`:202-203`).
- The text report is `comparison_report.py:101-119`.
- What pins it:
  - `tests/unit/tasks/fixtures/ci-timing/comparison-example.json`
    (`test_comparison.py:1397-1464`);
  - `test_measure.py:4712-4840` (JSON key order, `schema_version == 1`);
  - the goldens in `tests/unit/tasks/fixtures/ci-timing/compare-ci-golden/`
    (`test_compare_ci_golden.py:57-289`);
  - `test_comparing_ci_runs_is_documented` (`test_measure.py:1443-1463`),
    which requires literal phrases in `tasks/README.md:1184-1188`.

**The task**
- `measure.compare_ci` is at `tasks/measure.py:4085-4173`.
- Arguments: `--baseline`/`--candidate` run refs, `--os`, `--cpus`,
  `--figure`, `--qualifying-only`, `--offline`, `--copies`,
  `--signatures`, `--repository` and `--json`.
- Records come from `record_for` (`ci_timing/read_path.py:30-44`). It
  rebuilds from saved copies under `.accelerator-measure/ci`
  (`locations.py:8`), fetching what is missing unless `--offline`.
- There is **no before/after-merge mode**. A post-merge comparison is the
  same command, with `main.yml` run refs as the two arms.
- PP-1050's rule enters only through `--qualifying-only` reading
  `record.qualification` (`qualification.py:85-150`).
- The "fewer than 8 probe-bearing runs" handling in Requirement 6 is a
  ledger practice. No code implements it.

### 4. Top-up counting today and the PP-1062 seam

**Today** (`tasks/ci_experiment/`)
- `--repetitions` is a per-arm target of *landed* repetitions
  (`push.py:59, 68`; `commands.py:268-290`).
- `standing_of` (`history.py:198-209`) gives each **attempt** one standing:
  - PENDING when no run is listed and the push was under 5 minutes ago;
  - LANDING when the run is in flight;
  - LANDED when the gate passed;
  - NOT_LANDED otherwise.
  `counts` (`:92-94`) includes PENDING and LANDING.
- `landed_repetitions` (`:129-135`) sums all of an attempt's repetitions;
  `lacking_toward` is at `:189-190`.
- `RunTracker._classified` (`runs.py:212-267`) reads only the gate job
  and never the repetition jobs.
- Numbering: `next_first_repetition` (`history.py:161-166`) never reuses a
  number. `RepetitionRange` is contiguous (`run_plan.py:32-43`).
- There is **no cap**. The only bounds are the budget gate, the API
  hourly limit and `attempts_remain` (`push.py:286, 394`).
- **Waiting only happens for macOS.** `_awaited_before_macos_pushes`
  (`push.py:341-350`) leads to `_settle` (`:421-466`) and
  `RunWaiter.wait_until_complete` (`schedule.py:140-158`). Ubuntu-only
  pushes wait only until the run is listed (`push.py:399-418`).
- Outcomes are reported by `report_of` (`commands.py:191-254`): pushed,
  nothing to push and would push. Progress lines are at
  `push.py:377-381, 434-439`.
- Strata are not a harness concept. The harness knows runner labels
  (`ExperimentSettings.oses`, `design.py:43-44`); strata (OS plus macOS
  CPU count) exist only in `ci_timing`.

**PP-1062** (HL plan `meta/plans/2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran.md`)
- Phase 1 is implemented in HL: `repetition_job.py`, `RunJob`/`RunJobs`
  in `runs.py`, `RepetitionStanding.FAILED`, `RepetitionOutcome`,
  `AttemptRepetitions`, `FailedRepetitionError` and the push refusal.
- Phase 2 is the per-repetition count: standings LANDED, PENDING,
  CANCELLED, SKIPPED, MISSING and ATTEMPT_NOT_LANDED; `counts` and
  `settled`; and `ArmHistory.landed_repetitions`/`settled_repetitions` as
  sums over outcomes. It also adds `settled_besides_awaited`, the
  cancellation streak and `RunnerShortageError`. Phase 3 adds report
  detail. Phases 2 and 3 are not yet implemented, and HL's Phase 1
  success criteria beyond red/green are unticked.
- Multi-OS rule: repetition *n* lands only when every OS's job for *n*
  succeeded; any failure gives FAILED.
- **The seam**:
  - `ArmAttempt.repetitions: AttemptRepetitions` gives one
    `RepetitionOutcome(repetition, standing, job)` per number.
  - `_settle`'s per-awaited-run count is the second place.
  - A per-class count filters *settled* outcomes by the class of the
    repetition's job on each stratum.
- **What is missing for that**:
  - Outcomes carry a job name and conclusion only, with no job id. A
    `success` run reads no jobs at all (`jobs=None`).
  - The probe figure exists only in a CI timing record, so push needs a
    new `ExperimentPorts` port that yields per-repetition probe readings
    from `record_for`.
  - `ci_timing` uses its own `ApiTransport` and `CountingTransport`, not
    the harness's `CountedGh`/`ApiRequestRecord` (1,000 requests an hour).
    Bridging those, or deciding not to, is a design choice.
  - `experiment_jobs.repetition_figure`/`repetition_arm`
    (`ci_timing/experiment_jobs.py:13-28`) parse the repetition job name
    but discard *n*. A per-repetition lookup needs *n*, matching HL's
    `repetition_job_name(branch, os, n)`.
  - Ubuntu pushes must wait for completion before working out a per-class
    push, since a class is only known once the job has run. That is a
    behaviour change for ubuntu-only experiments.
- Push and history sit outside the gate's import closure, so they may
  import `tasks/shared`. Their changes must still merge to `main` before
  an experiment relies on them, because push refuses an attempt tree
  whose `tasks/ci_experiment/` differs from the base (PP-1015 decision 7).
- Tests:
  - `tests/unit/tasks/ci_experiment/test_push.py` with `push_world.py`
    (`World`, `FakeGitHub`, `RunScript`). HL extends it with
    `repetition_job(...)` and `start_run(..., repetition_jobs=...)`.
  - `test_history.py`.
  - The PP-1052 caveat that `FakeRepository` cannot reproduce bookmark
    bugs.

### 5. The calibration file and `measure:calibrate-speed`

- **File pattern**: `tasks/shared/ci_timing/reference_figures.toml`.
  - Path: `REFERENCE_FIGURES_FILE = Path(__file__).with_name(...)`
    (`accuracy.py:27`).
  - Loader: `load_reference_figures` (`accuracy.py:601-625`). It reads
    with `tomllib`, wraps `OSError`/`TOMLDecodeError` in a named refusal,
    refuses unknown top-level keys and fields (`_FigureEntry` with
    `refused(why)`, `:422-590`), and refuses duplicate ids.
  - `load_signatures` (`failures.py:138-170`) also records the file's
    sha256. That is a precedent if a comparison should name the
    calibration it used.
  - Tests swap the constant by monkeypatching
    `measure_module.REFERENCE_FIGURES_FILE` (`test_measure.py:5034, 5132`).
- **The calibration needs, per stratum**:
  - the runner label;
  - the outcome;
  - the classifying part and why;
  - each class's observed span and class span;
  - the guard band;
  - the experiment ID and run IDs.
- Two things about how it is written:
  - `calibrate-speed` *writes* this file. The repository has no TOML
    writer pattern today (both files are hand-written), so the plan needs
    one. `tomllib` only reads.
  - Exact figures: comparisons use `Fraction(str(v))`. Spans and guard
    bands should round-trip without float drift, so that "exactly twice
    the guard band" fails reproducibly.
- **The task**:
  - Add `@task(name="calibrate-speed")` to `tasks/measure.py`; it is
    collected automatically (`tasks/__init__.py:71`).
  - Add `[tasks."measure:calibrate-speed"]` with
    `depends = ["deps:install:python"]`, following `mise.toml:504-520`,
    and keep it out of `check` and `default`.
  - Add it to the measure-reaching list in `tests/unit/tasks/test_mise.py:281-301`.
  - Add the "each argument has help" test.
- **Inputs**: records come from `record_for` over the experiment's run
  IDs, which is the same path as `compare-ci` and rebuilds from copies.
  - Each run holds up to 5 repetition jobs, and calibration may need 20 to
    40 repetitions, so 4 to 8 runs per experiment.
  - A calibration experiment has one arm, or two arms on the same base.
    The plan should say which; nothing in the harness has a
    "single-arm" design today.
  - Release-guard is a `TaskRecord` (`test:integration:release-guard`) in
    the test-integration job; the probe is a job reading.
- **Placement** reads only the class span. Uncalibrated also fires when
  the job's `runner_labels` differ from the stratum's recorded label.

### 6. E1's saved runs

All under `workspaces/pp-1043/.accelerator-measure/ci/`, 6.5 MB,
gitignored (`.gitignore:84`). `runner-speed` has no
`.accelerator-measure` directory.

- **Runs**: 14 run directories, each `attempt-1/`, 12 with `record.json`.
  - Ubuntu baseline: 50932548156 (reps 1–5, **no record.json**) and
    50955231981 (reps 6–10).
  - Ubuntu candidate: 50932548267 (reps 1–5, **no record.json**) and
    50955231667 (reps 6–10).
  - macOS: 3 runs with one landed rep (3 CPUs), and 7 failed runs whose
    rep did not run (about 6.7 KB records).
- **Files**:
  - `record.json` is at `schema_version` 1, with per-job `runner_labels`,
    `cpu_count`, `execution_seconds`, `tasks` and `rust_cache`. About
    1.1 MB, mostly `lanes`; about 31 KB once `lanes` and `steps` are
    dropped.
  - `copy.json` is `layout_version` 1.
  - `jobs/page-1.json` holds labels and `runner_name`.
  - `logs/attempt-1.zip` holds per-step logs.
  - `workflow/<sha>.yml`.
- **The ubuntu draw**: all 20 repetitions are warm, `ubuntu-latest`,
  4 logical CPUs and 2 physical cores.

  | Release-guard (s), sorted | Arm/rep |
  |---|---|
  | 766.34, 767.70, 822.33, 825.44, 832.16, 848.72, 870.28, 899.96, 914.68 | fast: B9, B10, B5, C1, C10, B6, B1, B3, C2 |
  | 1078.19, 1081.76, 1089.07, 1095.34, 1096.09, 1103.41, 1106.91, 1113.18, 1113.63, 1141.87, 1149.29 | slow: C3, B7, B4, C8, C7, B8, C5, B2, C9, C4, C6 |

  The only gap above 10% is 914.68→1078.19 (17.9%); the next largest are
  7.1% and 3.4%. This reproduces the work item's table and the AC
  fixture "baseline 6 fast/4 slow, candidate 3 fast/7 slow". With a target
  of 5, the slow class is short by 1 baseline run, and the fast class by
  2 candidate runs.
- **Hardware signal**: logs name no CPU model. `1_Set up job.txt` carries
  the Runner Image Provisioner's **Cloud** and **Region**.
  - All 3 AWS reps were fast.
  - northcentralus, centralus and westcentralus were always slow.
  - eastus appeared in both groups.
  - The image was the same for all (ubuntu-26.04, 20261214.36.1).
  These make a weak hint, not a classifier. They are worth recording in
  the calibration ledger as corroboration.
- **Ledger and findings**: `workspaces/pp-1043/meta/measurements/PP-1014-experiment-ledger.md:75-120`
  (`e1-release-guard-ubuntu`; rejected twice, pooled medians
  885.12→1095.72 s) and the "ubuntu" Findings at
  `workspaces/pp-1043/meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md:398-518`.
  Groups there were assigned by eye; the 10% rule agrees.
- **Fixture use**:
  - E1 cannot calibrate, because it has no probe. Its figures make good
    synthetic fixtures for the per-class verdict ACs (E1 draw → too few
    runs; equal-in-class → within noise) and the top-up AC.
  - Trimmed real records from 50955231981 and 50955231667, plus log lines
    (`[test:integration:release-guard] Finished in 767.70s`,
    `Restored from cache key "…" full match: true.`), could pin reading
    and warmth.
  - Any fixture must be copied into `tests/unit/tasks/fixtures/ci-timing/`,
    because `.accelerator-measure` is gitignored and absent here.
  - The `runner-speed` workspace's ledger has templates only. E1's entry
    lives on PP-1043's branch until it merges (the work item's ordering
    note).

## Code References

- `tasks/host.py:22-37` - the `host:cpu-counts` task, the model for `host:runner-speed`
- `mise.toml:55-56, 947-949` - the postinstall build group, and the dependency-free host task
- `tasks/shared/ci_log_contract.py:3-4` - the log contract home
- `tasks/ci_experiment/generator.py:21, 75-81, 139-174` - the CPU-count refusal rule
- `tasks/ci_experiment/generator.py:234-265` - the repetition matrix and job names
- `tests/unit/tasks/cpu_count_report_rules.py:16-102` - the workflow invariant rules
- `tests/unit/tasks/test_cpu_count_report_workflow.py:63-234` - invariant tests and mutation tables
- `tests/unit/tasks/ci_experiment/test_generator.py:402-501` - generator refusal tests and the every-workflow invariant test
- `tests/unit/tasks/ci_experiment/test_commands.py:170-256` - the refusal-class registry test
- `.github/workflows/main.yml` - the CPU-count steps at the lines in the table above
- `tasks/shared/ci_timing/cpu_count.py:13-20` - the reader to mirror
- `tasks/shared/ci_timing/reading.py:107-216` - `_LogReadings`, `_readings_of`, `job_record`, execution time
- `tasks/shared/ci_timing/record.py:20-72, 230-256, 311, 337-346` - reasons, readings, `JobRecord`, version, parse
- `tasks/shared/ci_timing/job_graph.py:51-55, 186-218` - critical-path execution and sums
- `tasks/shared/ci_timing/workflow.py:209-225` - step matching by name, and command recording
- `tasks/shared/ci_timing/task_records.py:43-60` - task figures from any mise transcript
- `tasks/shared/ci_timing/rust_cache.py:16-89` - restores and full matches (warmth)
- `tasks/shared/ci_timing/comparison.py:44-133` - constants, `LeftOutReason`, `Stratum`
- `tasks/shared/ci_timing/comparison.py:411-540` - admission, critical path, figures, lanes
- `tasks/shared/ci_timing/comparison.py:620-837` - regression, judge, failing tasks, verdict order
- `tasks/shared/ci_timing/comparison_report.py:101-119` - text report order
- `tasks/shared/ci_timing/experiment_jobs.py:13-28` - repetition job-name parsing (drops *n*)
- `tasks/shared/ci_timing/accuracy.py:27, 422-625` - the TOML data-file pattern
- `tasks/measure.py:4085-4173` - `measure:compare-ci`
- `tasks/ci_experiment/history.py:92-209` - attempt standings and landed counts
- `tasks/ci_experiment/push.py:59-68, 216-550` - target, push loop, macOS-only waiting, next attempt
- `tasks/ci_experiment/runs.py:212-267` - gate-only run classification
- `workspaces/harness-landed/tasks/ci_experiment/history.py:105-287` - PP-1062 Phase 1 outcome types
- `tests/unit/tasks/shared/ci_timing/doubles.py:436-609` - record builders (`job_record` has `runner_labels=()`)
- `tests/unit/tasks/shared/ci_timing/test_comparison.py:69-110, 1470-1514` - comparison helpers and experiment-run builders

## Architecture Insights

- **Contracts are defined once and read by content.** Log lines are
  matched by `.search` after timestamp and ANSI stripping, never by
  position. That is why "after GitHub's timestamp and any mise task
  prefix" comes for free.
- **Records are derived, never sources.** Every reader rebuilds from the
  saved copy, so a probe reading needs no layout change. Old copies read
  as not reported naturally, but schema-version tests and goldens move.
- **The `Reading[T]` pattern** (`Reported`/`NotReported(reason)`) is the
  house style for anything a job might not report. Probe figures, with
  lowest and highest, fit it as one reading per part, or one reading of
  the whole probe.
- **The generator refuses rather than invents.** Probe steps belong in
  `main.yml`, from which experiments inherit them. This also means the
  `main.yml` probe and the generator rule ship together.
- **Stratum is a domain object shared with the baseline inventory.** A
  speed class nested within it (stratum → class) keeps `Stratum`'s
  identity stable. Folding the class into `Stratum` would ripple through
  `set_figures` users.
- **Harness and timing tool are separate bounded contexts.** They have
  different transports and request accounting, the gate closure is kept
  free of `tasks/shared`, and job-name contracts are mirrored and pinned.
  Per-class top-up is the first place the harness consumes timing-tool
  records.

## Historical Context

- `meta/research/codebase/2026-12-20-PP-1045-ci-cpu-count-and-test-identities.md`
  and `meta/plans/2026-12-20-PP-1045-*`:
  - the CPU-count step's placement and unconditional form (D4);
  - the invariant's scope (D5);
  - the dependency-free host task (D3).
- `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md` (done):
  - any shape change after PP-1020 bumps the version (decision 4);
  - the `Reading[T]` rule (14);
  - strata (8, D55);
  - critical paths on macOS only (D60);
  - failed tasks in any candidate run (D84);
  - left-out listing (D87);
  - experiment repetitions as values (D97–D100);
  - the import fence (D99).
- `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`:
  - the generator refuses rather than inserting (D75);
  - the gate's CPU report (D76);
  - the trust boundary (decision 7);
  - landed counting (decision 16, D46);
  - ledger template fields pinned by a unit test (decision 21).
- `meta/research/codebase/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`:
  attempts are counted once by origin bookmark, and `FakeRepository`'s
  limits.
- `meta/plans/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`:
  qualifying `main` runs are judged on the prerelease's needs closure, so
  a failing probe in a judged job disqualifies a run.
- `meta/work/PP-1014-*.md`: "Stratification" and "Decision rule" are
  already amended for PP-1063, and PP-1017 is judged by the pooled rule.
- No ADR covers CI measurement. ADR-0050 keeps networked `measure:*` and
  `ci-experiment:*` out of `check` and `default`.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- `meta/research/codebase/2026-12-20-PP-1045-ci-cpu-count-and-test-identities.md`
- `meta/research/codebase/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- `meta/research/codebase/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`

## Open Questions

- **Which `main.yml` jobs are "measured"?** The work item says every job
  that runs the CPU-count step. `ci-passed`, `approve-release` and
  `deploy-docs` run it in the `getconf` shell form, without mise, so a
  `mise run host:runner-speed` probe cannot run there. The natural reading
  is "every job running `mise run host:cpu-counts`". The plan should state
  it, and the invariant should be shaped to match.
- **"Records saved before this item stay readable."** Nothing in
  production reads a saved `record.json`. The plan should choose between:
  - meaning copies (they rebuild at the new version with speed not
    reported, and need no code beyond the reader);
  - adding the repository's first `parse_record` upgrade from version 1.
  The AC "Given a record saved before this item, then it is read" leans
  towards the second.
- **The definition of execution time in the probe-exclusion AC.** It says
  "elapsed time from first step to last"; today's figure is the job's API
  start to completion. The plan should either keep today's span less the
  probe step, or redefine it; either way, the test states which.
- **Probe task figures and its dependency tasks.** Any mise transcript
  becomes a task figure, so the probe must be excluded explicitly. The
  same question arises for `host:cpu-counts`, which already produces one.
- **Waiting on ubuntu.** Per-class top-up needs settled repetitions with
  probe readings. Today's ubuntu-only push does not wait for completion,
  and PP-1062 Phase 2 (not yet implemented) defines the settled count.
  The plan should sequence this work after PP-1062 lands, and decide
  whether push's record reads count against the harness's hourly request
  record.
- **A calibration experiment's arms.** The harness designs baseline and
  candidate arms. A calibration experiment of 20 to 40 repetitions of
  release-guard plus the probe may be one arm, or two identical arms. The
  plan should say which, and how `calibrate-speed` names its runs.

None of these needs the user before planning; each is a choice the plan
can make and record.
