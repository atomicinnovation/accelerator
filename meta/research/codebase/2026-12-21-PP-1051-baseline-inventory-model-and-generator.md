---
type: "codebase-research"
id: "2026-12-21-PP-1051-baseline-inventory-model-and-generator"
title: "What the CI timing tool offers a baseline inventory model and offline generator"
date: "2026-12-21T10:17:15+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1051"
parent: "work-item:PP-1051"
relates_to: ["codebase-research:2026-12-20-PP-1020-ci-timing-tool", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
topic: "What the CI timing tool offers a baseline inventory model and offline generator"
tags: ["research", "codebase", "build-system", "ci", "ci-timing", "measure", "baseline-inventory"]
revision: "bcea7ce496efb02281c9f67e1f5a1db52a207ec5"
repository: "accelerator"
last_updated: "2026-12-21T10:17:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What the CI timing tool offers a baseline inventory model and offline generator

**Date**: 2026-12-21 10:17 UTC
**Author**: Toby Clemson
**Git Commit**: bcea7ce496efb02281c9f67e1f5a1db52a207ec5
**Branch**: none (jj workspace `pp-1051`)
**Repository**: accelerator

## Research Question

For PP-1051 (build the baseline inventory model and generator), this
research looks at the following parts of the CI timing tool under
`tasks/shared/ci_timing/`, and at how the work will be tested:

- the record model and the code that reads it;
- how a set of saved copies is read offline, and what each copy holds;
- how `measure:` tasks are registered, fenced off from CI and documented;
- how versioned JSON documents and their golden tests work;
- how test identities and lane names are represented, and which
  characters they can contain;
- how step commands and mise tasks are recorded;
- which fixtures could seed a multi-run inventory fixture.

The consumers are PP-1027 and PP-1049, the epic is PP-1014, and the
PP-1020 plan's Decision Log supplies the history.

All paths below are relative to the repository root, and
`ci_timing/` means `tasks/shared/ci_timing/`.

## Summary

The tool already provides most of the parts the inventory needs: a
strict, versioned record model built with pydantic, a pure offline reader
that turns a saved copy into a record, exact median and spread helpers,
and a pattern for fencing tasks out of `check`, `default` and the
workflows.

It does not provide five things the inventory needs:

1. **No single-set figures.** `compare_arms` needs two arms and a figure
   under test, and judges them. Single-set spreads mean exposing
   `_gather`, `_FiguresSeen` and `exact_spread`.
2. **Walls and waits are not compared.** compare-ci does not read wall
   times, runner queue or release-lock wait. Those values are only on the
   record (`CriticalPath`, `QueueSplit`), and today only `accuracy.py`
   reads them.
3. **The workflow model ignores `if:` and `runs-on:`.** The reasons and
   OSes of jobs that did not run must be read from the YAML in a new
   piece of code.
4. **Nothing parses `mise run` out of a step's command.** Tasks are linked
   to steps only by the step name in the log, so the generator needs a new
   step-to-task attribution rule.
5. **No copy digests, regeneration mode or version-to-digest table.**
   These are all new patterns.

The fixtures hold only one real `main` copy, one real pull-request copy,
one synthetic re-run, and no 5-CPU macOS or `runtime-pin-guard` copy. A
multi-run inventory fixture will have to be built mostly from the test
doubles or from new synthetic copies.

## Detailed Findings

### The record model (`ci_timing/record.py`)

Every model subclasses `RecordModel`
(`tasks/shared/build_measurement/record_model.py:7-8`), which is frozen,
strict and has `extra="forbid"`.

**`CiRunRecord` (`record.py:306-326`)**

- `schema_version: Literal[1] = 1`.
- Identity and source: `repository`, `run_id: int`, `attempt: int`,
  `workflow_path`, `workflow_commit`, `workflow_commit_source`.
- Run facts: `head_sha`, `event: RunEvent`, `created_at`,
  `attempt_started_at`, `conclusion: Reading[JobConclusion]`.
- Derived: `critical_path: RunCriticalPath`,
  `qualification: Qualification`, `signatures`,
  `jobs: tuple[JobRecord, ...]`.
- The property `provisional` is true when the run was awaiting approval.

**`JobRecord` (`record.py:230-252`)**

- `job_id`, `name` (the API name).
- `os: Reading[OperatingSystem]`, one of `ubuntu`, `macos` or
  `macos-intel`. It is derived from the runner labels at
  `reading.py:50-60`, not from `runs-on`.
- `runner_labels`, `cpu_count: Reading[int]`.
- `queue_seconds`, `queue_split: Reading[QueueSplit] | None`,
  `execution_seconds`.
- `conclusion`, `steps`, `tasks: Reading[tuple[TaskRecord]]`,
  `lanes: Reading[tuple[LaneRecord]]`, `rust_cache: Reading[RustCache]`,
  `failure`.
- Properties `ran` and `completed`.

**`StepRecord` (`record.py:152-155`)**

- `name` (the API step name), `command: Reading[str]`,
  `execution_seconds`.
- The command is the **whole stripped `run:` text**, multi-line included,
  or `str(uses)` (`workflow.py:53-59`).
- API steps are matched to workflow steps by display name: the step's
  `name:` if it has one, otherwise `Run <first line>` (`workflow.py:49-51`,
  `map_steps` at `:167-183`).
- Some steps get a not-reported command instead:
  - `Set up job`, `Complete job` and `Post …` get
    `NotReported(GITHUB_SUPPLIED_STEP)`.
  - A step that matches no workflow step gets `NO_WORKFLOW_STEP`.
  - A skipped step gets `STEP_DID_NOT_RUN` (`reading.py:71-82`).

**`TaskRecord` (`record.py:164-170`)**

- `name` (the mise task, exactly as mise prints it), `step` (the API step
  it ran in), `finished_in_seconds: Reading[float]`, `outcome`,
  `third_party_crates: int`, `cargo_builds`.
- It is built **from the log only**: lines with mise's coloured `[task]`
  prefix (`task_records.py:43-60`).
- Tasks that mise ran as dependencies, such as `deps:install:python`, are
  therefore in a job's `tasks` even though no step's command names them.

**Lane types (`record.py:173-182`)**

- `ExecutedTest(pass_label: str | None, name: str)`.
- `LaneRecord(leaf: str, identities: Reading[tuple[ExecutedTest, ...]], count: Reading[int], runner_reported_run: Reading[int])`.
- The OS is **not** on the lane; it is on the enclosing job.

**Other record types**

- `RustCache(restores, saved)` (`record.py:191-199`), parsed in
  `rust_cache.py:67-89`.
- `QueueSplit(holder_job_id, lock_wait_seconds, runner_queue_seconds)`
  (`record.py:185-188`).
- `CriticalPath(jobs, execution_seconds, runner_queue_seconds, lock_wait_seconds)`
  sits inside one of three path kinds (`record.py:255-283`):
  - `PullRequestCriticalPath(path, wall_to_ci_passed_seconds)`;
  - `MainCriticalPath(path, wall_to_gate_seconds, wall_to_prerelease_seconds)`;
  - `WorkflowCriticalPath(path)`.
- `Qualification(qualifying, reasons: tuple[NonQualifyingReason(kind, job)])`
  (`record.py:286-303`).

**Not reported (`record.py:21-72`)**

```python
type Reading[T] = Annotated[Reported[T] | NotReported, Field(discriminator="standing")]
```

- `NotReported.reason` is a `NotReportedReason` `StrEnum` whose values
  are human-readable sentences, which the index can print as they are.
- `None` is used only where a value does not apply.

**Serialisation (`record.py:329-347`)**

- `record_text` is `model_dump_json(indent=2) + "\n"`.
- `parse_record(text, *, source)` raises `UnreadableCiRecordError`, for
  example on `schema_version: 2`.
- `write_record` writes through `atomic_write_text`.

### Saved copies and offline reading

**Copy layout** (`run_copy.py:47-145`, documented in `tasks/README.md`
"CI timing")

```text
<root>/<run-id>/attempt-<n>/
  copy.json                      manifest: layout_version 1, repository, run_id,
                                 attempt, workflow_commit, workflow_commit_source,
                                 taken_awaiting_approval, files[path, endpoint, accept]
  attempt.json                   the run attempt
  jobs/page-<k>.json             this attempt's jobs
  jobs-all/page-<k>.json         only when a job was carried over
  logs/attempt-<a>.zip           or logs/job-<id>.txt when awaiting approval
  workflow/<commit>.yml          the workflow file at the run's workflow commit
  concurrency/job-<id>/...       holder lookups for concurrency-group jobs
  record.json                    written record (default root only)
```

**Which workflow file a copy holds** (`workflow_commit.py:17-45`)

- For a push run, the workflow commit is `head_sha`.
- For a pull-request run, it is the **merge commit** found in the
  checkout log. It falls back to `head_sha` when the merge commit is not
  in the logs, or when GitHub no longer serves it
  (`MERGE_COMMIT_NO_LONGER_SERVED`, `run_copy.py:315-336`).
- So `main.yml` at the baseline commit is in the baseline `main` run's
  copy.
- A pull-request copy's `main.yml` is at a merge commit, which may differ
  from the baseline commit.

**Opening a copy offline**

- `RunCopy.open(address, source)` (`run_copy.py:538-562`) makes no
  network calls.
- It checks the manifest against the layout it derives from the saved
  files. On a mismatch it raises `UnreadableRunCopyError` or
  `IncompleteRunCopyError`; with no copy at all it raises
  `NoSavedCopyError`.
- `RunAttempt` (`api_resources.py:39-86`) provides `event`, `head_sha`
  (40 hex characters), `created_at`, `run_started_at`, and whether the
  attempt was awaiting approval.

**Building a record from a copy**

- `read_run(copy, signatures) -> CiRunRecord` (`reading.py:236-275`) is
  pure.
- `record_for(repository, reference, transport, source, *, offline, signatures)`
  (`read_path.py:30-44`) fetches only when `source.writable and not offline`.
- A `CopySource(root, writable=False)` is never fetched into.
- An explicit `RunAddress` or `<id>/<attempt>` avoids even the single GET
  that resolves the attempt (`run_reference.py:57-78`).

**Copy digests:** none exist. The only digest anywhere is the SHA-256 of
the signatures file (`failures.py:164-169`). PP-1027 treats a copy
refetched after an approval resolved as a different copy, so a digest of
the copy as saved, over its files, is new code.

**Counting requests**

- `CountingTransport` (`transport.py:15-22`) counts each `get`.
- `counted_refusals()` (`tasks/measure.py:3920-3929`) prints
  `API requests: <n>` to stderr in a `finally`, and maps
  `CiTimingRefusedError` to `Exit(code=1)`.
- `_copy_source` (`measure.py:3944-3948`) treats any non-default
  `--copies` root as read-only.

**Named errors**

- All named errors subclass `CiTimingRefusedError` (`ci_timing/errors.py`).
- Messages name the path and end with a remedy after `; `.
- New invariant errors, such as a count mismatch, identities not
  reported, duplicate references, references that do not sum to the
  counts, or an ancestry contradiction, belong here.

**Awaiting approval (D81)**

- A copy taken while awaiting approval is marked
  `taken_awaiting_approval`.
- The waiting jobs' conclusions are `NotReported(AWAITING_APPROVAL)`
  (`reading.py:147-152`), and those jobs have `ran == False`.
- An **online** read of such a copy refetches it. The generator must
  never read online, or it may silently replace a copy.

### Lanes and test identities (`ci_timing/lanes.py`, `ci_timing/runner_reports.py`)

**Lanes**

- A lane's leaf is the bare mise task name, such as `test:unit:cli`.
- Only leaves in `LANE_RUNNERS` (`lanes.py:45-75`) are parsed with a
  runner of their own. Any other `test:*`-looking leaf defaults to pytest.
- `lanes_of` (`lanes.py:217`) emits the lanes in sorted leaf order.

**Identity format by runner**

| Runner | Leaves | Identity | Count source |
|---|---|---|---|
| pytest `-v` (`:48-92`) | default | raw node ID, e.g. `tests/x.py::test_y[param]` | `passed + failed` from the summary |
| nextest (`:95-114`) | `test:unit:cli` | `"<binary-id> <test::path>"` | `N tests run` |
| libtest (`:117-198`) | `test:integration:visualiser` | `"<source path> <test>"` | passed + failed |
| libtest with pass labels | `test:unit:visualiser` | `pass_label` ∈ `VISUALISER_PASSES = ("dev-frontend","embed-dist")` (`lanes.py:30`) plus `"<source> <test>"` | as libtest |
| TAP (`:205-271`) | design-automation unit and integration | `" > ".join(subtests + [name])` | `# pass` + `# fail` |
| Playwright list (`:274-313`) | e2e visualiser and `:docker` | `"[project] › file › titles"` (U+203A); line and column numbers dropped | passed + failed + flaky |
| Vitest verbose (`:316-369`) | `test:unit:frontend` | `"<file> > <titles>"` | passed + failed |
| SingleCheck (`lanes.py:192-198`) | `test:integration:fixture-size`, `test:integration:measure` | `ExecutedTest(None, leaf)`, count 1 | — |

**Characters an identity can contain**

- The log is split on `\n`, with a trailing `\r` removed
  (`job_log.py:31-37`). So identities can hold spaces, tabs, quotes,
  backslashes, `/`, `>`, `›`, `[`, `]` and an interior `\r`.
- Only Vitest identities can hold `\n`. A multi-line title is joined
  across raw lines, and its continuation lines keep their indentation
  (`runner_reports.py:325-335`).
- Leading and trailing whitespace is stripped everywhere except in TAP
  names.
- The pass label is a separate field, and it is `None` in every lane
  except `test:unit:visualiser`. A reference's text form therefore has to
  encode `(leaf, os, pass_label | None, name)` so that the result is
  unambiguous.

**Retries**

- Repeated identities collapse to the first occurrence through an
  insertion-ordered dict (`runner_reports.py:29-35`).
- This covers nextest `TRY n` lines, Playwright `(retry #n)` and pytest
  reruns.

**Count versus identities** (`_identified`, `lanes.py:112-145`)

| Case | Identities | Count | Runner's count |
|---|---|---|---|
| Summary present and agrees | `Reported` | `Reported` | `Reported` |
| Summary disagrees | `NotReported` (`PER_TEST_LINES_NOT_RECOGNISED` / `REPORTER_NAMES_NO_PASSING_TESTS`) | `Reported` | `Reported` |
| No summary, and a task failed | — | `LANE_DID_NOT_FINISH` | `LANE_DID_NOT_FINISH` |
| No summary, no failure | — | `len(identities)` | `NO_RUNNER_SUMMARY` |

- The disagreement case is exactly PP-1051's "identities not reported"
  refusal.
- When a whole job's lanes are not reported, the reason is
  `JOB_DID_NOT_RUN`, `NO_JOB_LOG`, `AWAITING_APPROVAL` or a carried-over
  reason (`reading.py:122-191`).
- A leaf that is absent from the log yields no lane at all.

### Workflow model and job graph (`ci_timing/workflow.py`, `ci_timing/job_graph.py`)

**Workflow model**

- `Workflow.parse` (`workflow.py:191-203`) builds `WorkflowJob`s in file
  order.
- Each `WorkflowJob` holds `key`, `listed_names`, `instance_names` (with
  the matrix rendered), `steps`, `needs` and `concurrency_group`.
- **`if:`, `runs-on:`, `environment`, `with:` and `env` are never read.**
  The jobs that never ran can be listed by comparing the file against the
  API names (`job_named`, `:205-212`), but their `if:` reason, and the OS
  of one that never ran, have to be read from the raw YAML.
- `required_checks_gate()` finds `CI passed`, and `required_jobs` expands
  its `needs` (`qualification.py:19-35`).

**Critical path**

- The critical path is the longest chain by execution time, with ties
  broken by workflow order (`job_graph.py:149-189`).
- Its target depends on the run (`:264-280`):
  - `CI passed` for a `pull_request` run;
  - the `prerelease` key for a push run;
  - otherwise the last job to complete. A `runtime-pin-guard.yml` run is
    this case and gets a `WorkflowCriticalPath`.
- Wall times start from `created_at` on attempt 1 and from
  `run_started_at` on later attempts (`:196-205`).
- A job awaiting approval contributes nothing and is not on the path.

**Release-lock wait** (`concurrency_wait.py`)

- For any job-level concurrency group, `queue_split` (`:216-237`) splits
  the queue time into lock wait and runner queue.
- In `main.yml`, two jobs declare `accelerator-release`
  (`.github/workflows/main.yml:1001-1004, 1184-1187`).

**Qualification** (`qualification.py`)

- A run fails to qualify for any of these reasons:
  - `RED_RESULT`;
  - `AWAITING_APPROVAL`;
  - `REQUIRED_JOB_DID_NOT_COMPLETE`;
  - `MACOS_JOB_OFF_THREE_CPUS` or `MACOS_CPU_COUNT_NOT_REPORTED`, which
    apply to every macOS job that ran, required or not;
  - `NO_REQUIRED_CHECKS_GATE`.
- `check-measure-harness` is push-only and `continue-on-error`, and it is
  not in `ci-passed.needs` (`main.yml:737-757, 824-836`). Its failure
  does not affect qualification, but its macOS leg's CPU count does.
- A `runtime-pin-guard.yml` run never qualifies because it has no gate.
  The generator must read it without requiring qualification.

### Comparison code (`ci_timing/comparison.py`, `ci_timing/exact_arithmetic.py`, `ci_timing/figures.py`)

**`Stratum(os, cpus: int | None)`** (`comparison.py:86-133`)

- Only `macos` takes `cpus`. Ubuntu and `macos-intel` are never split by
  CPU count.
- `holds(job)` filters by OS.
- `reason_to_leave_out` returns `DID_NOT_COMPLETE`,
  `OFF_THE_STRATUMS_CPU_COUNT` or `CPU_COUNT_NOT_REPORTED`.
- The text names are `ubuntu` and `macos on 3 CPUs`.

**Exact arithmetic**

- `exactly(v) = Fraction(str(v))`.
- `median` takes the mean of the two middle values when the count is even
  (`exact_arithmetic.py:9-14`), and has no guard against an empty input.
- `exact_spread(values) -> ExactSpread(median, minimum, maximum, values)`
  (`comparison.py:213-214`) is public and works on one list.
- `.shown()` converts the values to floats.

**`compare_arms`** (`comparison.py:723-782`)

- Signature: `compare_arms(baseline, candidate, stratum, figure_under_test, *, qualifying_only)`.
- What it does, in order:
  - refuses a critical-path figure outside macOS;
  - refuses a run that is repeated anywhere (`RepeatedRunError`);
  - refuses a mix of critical-path kinds in macOS;
  - names figures across **both** arms (`_FiguresSeen.across`), so the
    `#step` suffix depends on the whole run set;
  - gathers each arm with `_gather`, which computes the critical path
    only in macOS;
  - judges the result, with a minimum of 5 runs per arm.
- Not-reported values are never added to a spread. Each becomes a
  `LeftOut` entry with its reason (`:363-377, :449-461, :491-509`).

**Usable for one set as it stands**

- `exact_spread`, `median`, `Stratum` and the figure types.
- The private `_Comparing`, `_gather`, `_FiguresSeen.across`,
  `_refuse_repeated_runs` and `_refuse_mixed_critical_paths`, all of
  which accept one run list.

**Tied to two arms**

- `ArmComparison`, `FigureSpread(baseline, candidate)`, `LeftOut.arm`
  (an enum with two values), `_figure_spread`, `_judge`, `_verdict`,
  `_check_present` and `_failing_tasks`.

**Not read by the comparison**

- `wall_to_ci_passed_seconds`, `wall_to_gate_seconds`,
  `wall_to_prerelease_seconds`, and the path's `runner_queue_seconds` and
  `lock_wait_seconds`.
- `accuracy.py:124-191` reads them, and is the precedent for reading them
  directly from records.

**Figure spellings** (`figures.py`)

`job:<job>`, `task:<job>/<task>[#step]`, `crates:…`,
`lane:<leaf>` and `critical-path`.

**Experiment jobs** (`experiment_jobs.py`)

Experiment job names are recognised and the gates are dropped from
comparisons. Qualification ignores them.

**Output**

- `comparison_text` is JSON with `schema_version` 1.
- `arm_comparison_report` (`comparison_report.py`) is plain text.

### Registering, fencing and documenting a `measure:` task

**`mise.toml:449-520`**

- Each task is declared as `[tasks."measure:<x>"]` with
  `depends = ["deps:install:python"]` and `run = "invoke measure.<x>"`.
- Each entry has a comment saying it is deliberately not in `check`,
  `default` or any workflow, which links to the README's measure
  namespace section.

**`tasks/measure.py:3917-4169`**

- The tasks use `@task(name=..., positional=..., iterable=..., help=...)`.
- The body starts with `del context` and runs inside
  `with counted_refusals() as transport:`.

**Fences**

- `tests/unit/tasks/test_mise.py:243-304`:
  - It finds tasks by `"invoke measure."` in their `run` string.
  - The non-vacuity test at `:281` lists every measure task, so a new
    task must be added there.
  - `:296` asserts that `check` and `default` do not reach any of them.
- `tests/unit/tasks/test_workflows.py:896-998`:
  - `CI_TIMING_TASK_BODIES` must gain the new task's body.
  - `test_no_workflow_reaches_a_ci_timing_task` (`:933`) checks every
    workflow.

**Documentation**

- The README section is `tasks/README.md` `#### CI timing` (`:958-1207`),
  under `### The measure namespace` (`:699-729`).
- `TestMeasureNamespaceDocs` (`tests/unit/tasks/test_measure.py:1348-1447`)
  asserts that phrases are present in that slice. The plan's convention
  is to add those assertions before editing the README.

**Test lane**

- The `ci_timing` tests and the `test_measure.py` task tests run in
  `test:unit:tasks` (`mise.toml:322`, `tasks/test/unit.py:80-90`).
- That lane is reached by `test:unit` → `test` → `default`, so a
  regeneration test placed there satisfies the "default `mise run` lane"
  criterion.
- The inner loop is `mise run test:unit:tasks --filter ci_timing`.

### Versioned JSON and golden tests today

**Record example**

- `record-example.json` (`tests/unit/tasks/fixtures/ci-timing/`) is
  compared in `test_record.py:204-214`:
  - it round-trips;
  - `record_text(example_record()) == EXAMPLE.read_text()`;
  - `schema_version` 2 is refused.

**Comparison example**

- `comparison-example.json` is compared in `test_comparison.py:1454-1464`.
- The `--json` key order is checked in `test_measure.py:4666-4794`.

**Copy layout goldens**

- `layout-v1/` (`test_run_copy.py:972-1020`) asserts `LAYOUT_VERSION == 1`.
- For each preserved copy, `record_text(read_run(copy)) == record.json`
  beside it.
- Replaying the manifest through `RecordedTransport` reproduces every
  file byte for byte.

**What does not exist yet**

- Expected files are never regenerated: there is no flag or environment
  variable to rewrite them.
- A version change is guarded only by pairing a golden file with a
  literal version assertion. There is **no table from version to
  digest**.
- The build-measurement goldens document the commands that produced them
  instead (`tests/unit/tasks/shared/build_measurement/test_captured_run.py:1-17`).

**How the task tests run**

- They call the invoke function in-process.
- They monkeypatch `measure_module.REPO_ROOT` and
  `ci_timing_wiring.live_transport` (`test_measure.py:4350-4361`).
- They assert `capsys...err == "API requests: 0\n"` and
  `transport.requests == []`.
- Parsing is tested through invoke's `Parser` (`:4655-4663`).
- **No test launches a subprocess CLI yet.** PP-1051's criterion of
  passing a reference's text form on a subprocess's command line is new.

### History checks

- `tasks/` has no git `merge-base --is-ancestor`.
- There are precedents for history checks:
  - jj revsets in `tasks/ci_experiment/vcs.py:174-180`
    (`descends_from`, behind a `Revisions` Protocol);
  - the `GitHistory` and `JjHistory` adapters in
    `tasks/shared/build_measurement/history.py`. They take an injectable
    `HistoryCommandRunner`, and their tests run against real repositories
    (`tests/unit/tasks/shared/build_measurement/repositories.py`).
- PP-1051's ancestry check (whether the commit is present, and whether
  it is an ancestor) needs a small adapter of this kind. It must be
  read-only.

### Fixtures available (`tests/unit/tasks/fixtures/ci-timing/`)

| Fixture | Run | Notes |
|---|---|---|
| `copies/main/` | 48501144593/1, push to `main` | real; has concurrency lookups and Approve release (cancelled) |
| `copies/pull-request/` | 49881498629/1, pull request | real; its macOS log has `logical CPUs (psutil): 3`, the only CPU line in any fixture |
| `copies/experiment/` | 50000000001/1, `workflow_dispatch` | synthetic |
| `layout-v1/48501144593/attempt-1` | the `main` run above, fetched layout | every CPU count is not reported |
| `layout-v1/7/attempt-2` | synthetic pull-request re-run | a carried-over job, approval pending; the only re-run fixture |
| `runner-reports/*.txt` | — | one log per runner, including visualiser |
| others | — | `failures/`, `step-attribution/`, `rust-cache/`, `cargo-builds/`, `third-party-crates/`, `checkout-*.log` |

**Missing:**

- a 5-CPU macOS job;
- a `runtime-pin-guard.yml` copy;
- several `main` runs;
- a pull-request-only lane.

**Factories** (`tests/unit/tasks/shared/ci_timing/doubles.py`)

- `FixtureRun` (`:281`), `saved_fixture_copy(name, root)` (`:361`),
  `attempt_document`, `api_job`, `awaiting_approval_job`,
  `carried_over_job`, `logs_archive`.
- Record builders: `job_record(..., cpus=…)`, `lane_record`,
  `task_record`, `pull_request_path`, `main_path`,
  `run_record(run_id, *jobs, attempt, critical_path, qualifying)`.
- The comparison tests already build 5-CPU jobs this way
  (`test_comparison.py:226`).
- PP-1051's generator reads **copies**, not records (D12), so a fixture
  set needs synthetic copies. One way is to write `FixtureRun` API
  documents and logs, built from the runner-report logs, into a read-only
  root.

## Code References

- `tasks/shared/ci_timing/record.py:21-72` - `Reading`, `Reported`, `NotReported`, `NotReportedReason`
- `tasks/shared/ci_timing/record.py:152-182` - `StepRecord`, `TaskRecord`, `ExecutedTest`, `LaneRecord`
- `tasks/shared/ci_timing/record.py:230-347` - `JobRecord`, critical-path kinds, `Qualification`, `CiRunRecord`, serialisation
- `tasks/shared/ci_timing/reading.py:236-275` - `read_run`, the pure copy-to-record function
- `tasks/shared/ci_timing/read_path.py:30-44` - `record_for`, the offline/online read path
- `tasks/shared/ci_timing/run_copy.py:47-145, 538-609` - layout, manifest, `RunCopy.open`
- `tasks/shared/ci_timing/workflow_commit.py:17-45` - the workflow commit for push and pull-request runs
- `tasks/shared/ci_timing/workflow.py:33-59, 139-235` - step mapping and full-command recording; job model without `if:` or `runs-on:`
- `tasks/shared/ci_timing/task_records.py:43-60` - mise tasks taken from log prefixes
- `tasks/shared/ci_timing/lanes.py:30, 45-75, 112-155, 192-217` - pass labels, runners, count rules, single checks
- `tasks/shared/ci_timing/runner_reports.py:29-369` - identity grammar for each runner
- `tasks/shared/ci_timing/job_graph.py:149-280` - critical path, targets, walls
- `tasks/shared/ci_timing/concurrency_wait.py:216-237` - lock-wait split
- `tasks/shared/ci_timing/qualification.py:16-96` - qualification reasons
- `tasks/shared/ci_timing/comparison.py:86-133, 213-214, 291-563, 723-782` - `Stratum`, `exact_spread`, gathering, `compare_arms`
- `tasks/shared/ci_timing/exact_arithmetic.py:5-14` - `exactly`, `median`
- `tasks/shared/ci_timing/errors.py` - the `CiTimingRefusedError` family
- `tasks/measure.py:3917-4169` - `counted_refusals`, `_copy_source`, `ci-run`, `compare-ci`, `check-ci-accuracy`
- `mise.toml:449-520` - `measure:*` registrations
- `tests/unit/tasks/test_mise.py:243-304` - fence against `check` and `default`
- `tests/unit/tasks/test_workflows.py:896-998` - `CI_TIMING_TASK_BODIES` fence against workflows
- `tests/unit/tasks/test_measure.py:1348-1447, 4350-4361, 4655-4794` - docs test, offline harness, parser tests, JSON key order
- `tests/unit/tasks/shared/ci_timing/test_record.py:204-214`, `test_comparison.py:1454-1464`, `test_run_copy.py:972-1020` - golden tests
- `tests/unit/tasks/shared/ci_timing/doubles.py:55-361+` - transports, fixture runs, record builders
- `tasks/shared/build_measurement/history.py` and `tasks/ci_experiment/vcs.py:174-180` - history-check precedents

## Architecture Insights

- **The copy is the only input (D12).** `record.json` is never read back.
  The generator should rebuild every record with `read_run` (or
  `record_for` from a read-only `CopySource`) and never read online.
- **`ci_timing/` is pure** apart from one adapter module.
  `test_imports.py` restricts its imports. Git access for the ancestry
  check must come through an injected port, as `build_measurement`
  history does.
- **Versioned documents follow one recipe:**
  - a strict frozen pydantic model with `schema_version: Literal[N]`;
  - `*_text` built from `model_dump_json(indent=2) + "\n"`;
  - an atomic write;
  - a parse that raises a named "unreadable" error;
  - a committed example compared exactly.

  The inventory and the recorded choices can copy it. The
  version-to-digest table is an addition to it.
- **Exact arithmetic first, floats only for display.** For byte-stable
  output, render the spreads from `Fraction`s (or `shown()` floats)
  through one deterministic formatter.
- **The comparison is per pipeline.** Mixed critical-path kinds are
  refused, so single-set figures must be computed per pipeline and per
  stratum.

## Historical Context

- `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`, Decision
  Log:
  - D9: every CI timing task is added to `CI_TIMING_TASK_BODIES`.
  - D12: the copy is the only input.
  - D25–D33: the identity rule.
  - D28 and D29: identities are not reported when they disagree with the
    runner's summary.
  - D44–D46 and D88: critical path.
  - D55 and D60: strata.
  - D59 and D95: median and exact arithmetic.
  - D81: awaiting approval.
  - D86: lanes in left-out jobs.
  - D93: a run given twice is refused.
  - D94: layout goldens.
  - D99: import rules.
- `meta/work/PP-1027-record-the-ci-baseline-inventory.md`:
  - It uses the generator and adds no code.
  - Its regeneration check needs digests over copies as saved.
  - It requires at least 5 qualifying attempts per pipeline.
- `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`:
  - It is a draft written before the split.
  - It still keys checks by job, OS and task, while PP-1051's key is OS
    plus task or command. PP-1051 supersedes it.
  - It reads lane identities through `record.py`, so a reference must be
    buildable from an `ExecutedTest`.
- `meta/measurements/PP-1014-experiment-ledger.md:41-50`: the "Gate
  change" entry has free-text bullets, so text-form references will sit
  inside Markdown.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

1. **GitHub-supplied and unmatched steps.** `Set up job`, `Complete job`,
   `Post …` and `NO_WORKFLOW_STEP` steps have a not-reported command and
   no task. PP-1051 wants every step to be either command-keyed or
   attributed to a task. The plan must say how these steps are listed,
   for example as "not reported, never a key".
2. **Tasks mise ran as dependencies.** Tasks such as `deps:install:python`
   appear in job `tasks` without any step's `mise run` naming them. Under
   the key rule they become baseline checks attributed to no step. The
   plan should confirm that this is intended.
3. **`macos-intel` jobs fit no section.** The `smoke-runtime`
   `macos-15-intel` leg is in neither the ubuntu stratum nor the macOS
   3-CPU stratum. Likewise `ubuntu-24.04-arm` falls into the ubuntu
   stratum.
4. **Identity collisions in one lane.** Several jobs on one OS can run
   one leaf, as matrix legs or as `test-e2e` on `ubuntu-24.04`. Their
   identities must not collide or double-count when a lane's count is
   summed per OS.
5. **Reasons and OSes for jobs that never ran.** The workflow model reads
   neither `if:` nor `runs-on:`, so this needs new YAML reading. Matrix
   `runs-on` may give several OSes for one job.
6. **Single-set figures need a change to the comparison code.** This is
   allowed under PP-1051's Assumptions. It must leave the existing
   comparison output byte-equal, so capture a `measure:compare-ci` golden
   first. Figure naming (`#step`) depends on the run set given.
7. **Building fixture copies.** No fixture provides several `main` runs,
   a 5-CPU macOS job, a `runtime-pin-guard.yml` run or a
   pull-request-only lane. The plan must choose between synthesising
   copies through `FixtureRun`-style documents written to a read-only
   root, and a lighter seam that feeds records, which would bypass D12 in
   the tests.
