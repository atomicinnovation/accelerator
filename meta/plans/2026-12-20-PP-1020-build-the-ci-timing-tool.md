---
type: "plan"
id: "2026-12-20-PP-1020-build-the-ci-timing-tool"
title: "Build the CI Timing Tool Implementation Plan"
date: "2026-12-20T17:42:20+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1020"
parent: "work-item:PP-1020"
derived_from: ["codebase-research:2026-12-20-PP-1020-ci-timing-tool", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
relates_to: ["work-item:PP-1045", "work-item:PP-1046", "work-item:PP-1027", "work-item:PP-1043", "work-item:PP-1029", "work-item:PP-1015"]
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
revision: "8e916f26d26577390f90fbb01c3e467ae67644dc"
repository: "accelerator"
last_updated: "2026-12-20T17:42:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Build the CI Timing Tool Implementation Plan

## Overview

Build three operator-run tasks in the `measure` namespace:

- `measure:ci-run` reads one GitHub Actions run, saves the raw API
  responses and logs in a directory per run, and builds a versioned
  `CiRunRecord` from that saved copy.
- `measure:compare-ci` compares a baseline set of records with a candidate
  set within one OS and CPU-count stratum, and applies the epic's decision
  rule to a named figure under test.
- `measure:check-ci-accuracy` reproduces every figure in the PP-1014
  research's "Reference runs" appendix from the tool's records, or names the
  allowed reason it is left out.

None of them is reachable from `check`, `default` or any workflow.

## Current State Analysis

Nothing in the repository reads Actions runs, jobs or logs. The research
(`meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`) found:

- `tasks/shared/build_measurement/timeline.py` has pure parsers for mise's
  `[task]` prefix, `Finished in`, exit status, `ERROR task failed` and cargo
  units. They operate on `StampedLine(at: float, text)`. `read_stamped`
  (`:198-207`) cannot read a GitHub ISO stamp, but everything downstream of
  `StampedLine` can (`attributed_lines` `:217`, `transcripts` `:286`,
  `tasks_mise_reported_failing` `:295`).
- `comparison.py` is welded to `MeasuredBuild` and uses a different noise
  rule, so it is not reused. `Spread`/`spread`
  (`across_runs.py:12-21`) and `median` (`tasks/shared/measurement.py:45-53`)
  are.
- `MeasuredBuild` v1 is frozen. A new record schema is built on
  `RecordModel` (`record_model.py:7-8`, strict, frozen, `extra="forbid"`),
  copying `record.py`'s text, parse and atomic-write patterns.
- `GhRunner` (`tasks/shared/github_actions_cache.py:23-47`) runs `gh` as
  text with no request counting. `StubGh` keys answers on two argv words
  and cannot serve per-endpoint fixtures.
- `measure:*` tasks are fenced from `check` and `default` by
  `tests/unit/tasks/test_mise.py:243-301`, keyed on the `run` string. No
  test keeps tasks out of workflows; `test:integration:measure` legitimately
  runs `invoke measure.smoke-check` in `check-measure-harness`.
- `tests/unit/tasks/shared/build_measurement/test_imports.py:10-58` enforces
  that only `wiring` imports adapters.

Verified while planning, against the live API with the user's `gh` login:

- `gh api repos/{r}/actions/jobs/{id}/logs` refuses output with escape
  sequences unless given `--allow-escape-sequences`; with it, it returns
  the job log as one API request plus a blob redirect.
- `gh api --allow-escape-sequences repos/{r}/actions/runs/{id}/attempts/{n}/logs`
  returns a zip of every job's log for that attempt in **one API request**.
  The zip holds `<n>_<job name>.txt` and `<job name>/system.txt` per job,
  and **no per-step files**. Each line is `<ISO stamp> <text>`, the first
  line led by a UTF-8 BOM.
- `gh run view --log --job` makes at least three API requests (job, run,
  workflow) plus a cached log download that `GH_DEBUG=api` does not show,
  so its request cost cannot be counted at a transport.

## Desired End State

- `mise run measure:ci-run -- <run-id> [--attempt N] [--offline]` saves the
  run's raw responses under `.accelerator-measure/ci/<run-id>/attempt-<N>/`,
  builds `record.json` beside them, prints a short summary and ends with
  `API requests: <n>`. A second invocation, or one with `--offline`,
  rebuilds an identical record with `API requests: 0`. `--copy <dir>`
  reads a copy saved elsewhere, such as PP-1029's.
- `mise run measure:compare-ci -- --baseline <record>… --candidate <record>…
  --os macos --cpus 3 --figure <figure> [--qualifying-only]` prints each
  job's, task's and lane's median, minimum and maximum per arm, every
  left-out job or critical path with its run and reason, every regression
  or not-judged figure, and the verdict.
- `mise run measure:check-ci-accuracy [-- --copies <dir>]` reads every
  reference run, reports each mapped figure against its expected value, and
  exits 1 naming any figure that misses, is unmapped, or is left out
  without an allowance.
- `mise run` exits 0.

Verify by the phase success criteria below, ending with a passing live
accuracy check.

### Key Discoveries

- The run-attempt log zip makes logs one request per run. A run costs four
  requests (attempt, jobs page, workflow file, logs zip) plus, for a job in
  a concurrency group, the lookup of the previous holder.
- Logs carry no step column, so a line's step comes from the jobs API's
  step `started_at` times: a line belongs to the last step whose
  `started_at` is at or before the line's stamp truncated to the second.
  Every figure except the failing step's lines and the rust-cache restore
  and save is found by content, not by step.
- A workspace crate's `Compiling` line ends with a path inside the
  checkout's `cli/` directory; a registry crate prints no path and a git
  crate prints a URL. The path is a self-contained discriminator
  (research §5).
- Run 48501144593's prerelease job 149014168829 was created 08:39:22 and
  started 10:10:49; the previous `accelerator-release` holder, job
  149009682350, completed 10:05:46. Lock wait 86.4 min, runner queue
  5.05 min, sum 91.45 min.
- `test:unit:visualiser` runs `cargo test --lib` twice with the same test
  names; `test:integration:fixture-size` prints only under
  `[build:cli:fixture-size]`; the design-automation lanes print TAP.

## What We're NOT Doing

- Classifying full-suite against skipping runs (PP-1018), the release
  estimate (PP-1046), or medians over many runs beyond what
  `measure:compare-ci` reports (the loop items).
- Choosing which runs to read, comparing measured savings with
  predictions, or recording ledgers (PP-1015, PP-1027).
- Changing any workflow, reporter or `host:cpu-counts` (PP-1045).
- Committing raw logs or fetched data. Copies live under the gitignored
  `.accelerator-measure/`; PP-1029 commits preserved copies.
- Reading Cargo manifests at the run's commit: the `Compiling` path
  discriminates workspace crates on its own (decision 6).
- Rate-limit back-off or a request budget flag: a full accuracy check is
  about 130 requests.

## Decisions This Plan Makes

1. **New package `tasks/shared/ci_timing/`**, pure except for one adapter
   module, guarded by its own `test_imports.py` mirroring
   `build_measurement`'s. Tasks live in `tasks/measure.py` beside the
   existing measure tasks.
2. **All network access is `gh api` with one HTTP request per
   invocation.** No `--paginate`: list endpoints are read page by page
   with `per_page=100&page=<n>` until a page is short. Job logs come from
   the run-attempt logs zip with `--allow-escape-sequences`. The transport
   port is `ApiTransport.get(endpoint, accept) -> bytes`; its live adapter
   runs `gh api` in bytes mode. `CountingTransport` wraps any transport and
   counts each `get` it forwards.
3. **Test fake: `RecordedTransport`**, in-process, keyed on the full argv
   the live adapter would run, answering from bytes or fixture files,
   recording every argv it receives and raising, naming the argv, on an
   unrecorded request. The live adapter and the fake share one
   `gh_api_argv(endpoint, accept)` function so the keys cannot drift.
4. **One read path.** A live read fetches every missing file into the
   copy directory, then builds the record from the copy, exactly as an
   offline rebuild does. Identity between live and offline records follows
   from that, and is still tested.
5. **Saved-copy layout** (the PP-1029 contract), all raw and unmodified:

   ```
   <copies>/<run-id>/attempt-<n>/
     run.json                GET runs/{id}, when no attempt is given
     attempt.json            GET runs/{id}/attempts/{n}
     jobs/page-<k>.json      GET runs/{id}/attempts/{n}/jobs?per_page=100&page=<k>
     workflow.yml            GET contents/{path}?ref={head_sha}, raw accept
     logs.zip                GET runs/{id}/attempts/{n}/logs
     concurrency/runs-page-<k>.json
     concurrency/run-<id>-jobs-page-<k>.json
     record.json             the built record, never read back as input
   ```

   A copy is complete when `attempt.json`, a final short jobs page,
   `workflow.yml` and `logs.zip` exist, plus the concurrency files when a
   job of the run holds a concurrency group. `--offline` on an incomplete
   copy exits 1 naming the missing files. A read-only copy (`--copy`)
   gets its record written to `--record`, defaulting to
   `.accelerator-measure/ci/<run-id>/attempt-<n>/record.json`.
6. **Third-party crates** are the distinct `(name, version)` pairs of
   `Compiling <name> v<version>` lines attributed to a task in a job whose
   line carries no path, or a path or URL outside `<checkout>/cli/`. The
   checkout path is read from the line, so no manifest is fetched.
7. **Release lock.** For a job whose workflow job declares a concurrency
   group, the previous holder is the job, among the same workflow's runs
   whose jobs declare that group by name, with the latest `completed_at`
   in `(created_at, started_at]`. Lock wait is the holder's
   `completed_at` less `created_at`; runner queue is the rest. No holder
   means a lock wait of zero. Candidate runs come from
   `actions/workflows/{workflow_id}/runs?created=<created_at - 30h>..<started_at>`,
   filtered to those whose `run_started_at` precedes the job's
   `started_at` and whose `updated_at` follows its `created_at`.
8. **Critical paths are judged only in a macOS stratum**, with the
   stratum's CPU count as the critical path's macOS CPU count. A
   comparison whose arms mix pull-request and `main` critical paths exits
   1.
9. **Required jobs** are the `needs` of a job named `CI passed` in the
   run's workflow file. A workflow without one has no required jobs, and
   its runs do not qualify, with the reason "no required-checks gate". A
   job *completed* when its status is `completed` and its conclusion is
   `success` or `failure`.
10. **Test identity** is `(pass, name)`, where `pass` is empty except in
    `test:unit:visualiser`, whose pass comes from the marker PP-1045
    prints, and, for runs before PP-1045, from the ordinal of the
    `Running unittests` line that opens it. A retried test's attempts
    collapse to its identity.
11. **Signatures and reference figures are TOML data files** beside the
    code: `tasks/shared/ci_timing/failure_signatures.toml` and
    `tasks/shared/ci_timing/reference_figures.toml`. A signature's `task`
    is a list matched any-of.
12. **Accuracy coverage is mechanical for tables.** A unit test reads the
    appendix's tables from
    `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md` and
    asserts every data cell is covered by a mapped or allowed figure. Each
    entry also quotes its appendix text, which the test asserts appears in
    the appendix.

## Implementation Approach

Ports and adapters, as in `build_measurement`: a transport port, a pure
copy reader and record builder, a pure comparison and a pure accuracy
evaluator, wired in `ci_timing/wiring.py`. Strict TDD: every change below
starts with the failing test named first in its phase.

Phases 1–6 deliver what PP-1043 and PP-1027 need: reading a run into a
complete record (bar failure attribution) and comparing arms under the
decision rule. Phases 7 and 8 complete failure attribution and the
accuracy check; the item is done only when phase 8's live check passes.
Each phase merges on its own with `mise run` green.

Test layout: `tests/unit/tasks/shared/ci_timing/test_<module>.py`, doubles
in `tests/unit/tasks/shared/ci_timing/doubles.py`, task-level tests as
classes in `tests/unit/tasks/test_measure.py`, fixtures under
`tests/unit/tasks/fixtures/ci-timing/`. Fixture logs are built from real
log excerpts captured with `gh api --allow-escape-sequences`, trimmed to
the lines a test needs, with their capture command in the test module's
docstring (the `test_captured_run.py` convention), gzipped when over
64 KiB.

The phase-local test command is
`mise run test:unit:tasks -- --filter ci_timing` (plus `--filter
"<TaskClass>"` for task tests); the module directory name is part of each
test's pytest keywords. Every phase also runs
`mise run build-system:check` and, before merging, `mise run`.

---

## Phase 1: Transport, saved copies and the fences

### Overview

Fetch a run attempt into a saved copy through a counted transport, and
fence the new tasks out of `check`, `default` and every workflow.
`measure:ci-run` exists, saves the copy, and prints the job list and the
request count.

### Changes Required

#### 1. Tests first

- `test_transport.py`
  - `gh_api_argv("repos/o/r/actions/runs/1/attempts/1", JSON)` is
    `["api", "--allow-escape-sequences", "-H", "Accept: application/vnd.github+json", "repos/o/r/actions/runs/1/attempts/1"]`.
  - `CountingTransport` reports as many requests as the wrapped
    `RecordedTransport` received, for 0, 1 and several gets.
  - The live `GhApiTransport` turns a non-zero `gh` exit into
    `ApiRequestError` naming the endpoint and stderr (run through an
    injected `subprocess.run` double, as `github_actions_cache` tests do).
- `test_run_copy.py`
  - `fetch_run_copy` against a `RecordedTransport` writes `attempt.json`,
    every jobs page up to the first short page, `workflow.yml` from the
    attempt's `path` and `head_sha`, and `logs.zip`, byte for byte.
  - A two-page jobs listing requests `page=1` then `page=2` and stops on
    the short page; it never passes `--paginate`.
  - A complete copy is not fetched again: 0 requests.
  - A partial copy fetches only its missing files.
  - `RunCopy.open(dir)` on a copy missing `logs.zip` raises
    `IncompleteRunCopyError` naming `logs.zip`.
  - The attempt defaults to the run's latest `run_attempt` (one request to
    `runs/{id}`, saved as `run.json`).
- `test_imports.py`: only `ci_timing.wiring` imports
  `ci_timing.gh_api` (the adapter).
- `tests/unit/tasks/test_mise.py`: add `measure:ci-run` to the vacuity
  set (later phases add `measure:compare-ci` and
  `measure:check-ci-accuracy`).
- `tests/unit/tasks/test_workflows.py`: new
  `test_no_workflow_runs_a_ci_timing_task`, parametrised over every
  `.github/workflows/*.yml`, failing if any step's `run` text names a task
  in `CI_TIMING_TASKS` (`measure:ci-run`, `measure:compare-ci`,
  `measure:check-ci-accuracy`) or its `invoke measure.` form; plus a
  vacuity test that every name in `CI_TIMING_TASKS` is a task in
  `mise.toml` (each phase adds its name when it adds the task).
- `TestCiRunTask` in `test_measure.py`: against a `RecordedTransport`
  injected through `ci_timing.wiring`, the task saves the copy under
  `REPO_ROOT/.accelerator-measure/ci/<run>/attempt-<n>/`, prints each job
  name and conclusion, and ends with `API requests: 4` when given
  `--attempt` and `API requests: 5` without it; a second
  invocation prints `API requests: 0`; `--offline` with no copy exits 1
  naming the missing files and makes no request.

#### 2. Production code

**`tasks/shared/ci_timing/gh_api.py`** (adapter):

```python
JSON = "application/vnd.github+json"
RAW = "application/vnd.github.raw"


def gh_api_argv(endpoint: str, accept: str) -> list[str]:
    return [
        "api",
        "--allow-escape-sequences",
        "-H",
        f"Accept: {accept}",
        endpoint,
    ]


class GhApiTransport:
    def get(self, endpoint: str, accept: str) -> bytes: ...
```

`gh_api_argv` lives in a pure module (`ci_timing/requests.py`) so the
fake can import it; `gh_api.py` imports it and runs
`subprocess.run(["gh", *argv], capture_output=True, check=True,
timeout=120)` in bytes mode.

**`tasks/shared/ci_timing/transport.py`**: the `ApiTransport` Protocol,
`ApiRequestError`, and `CountingTransport` with a `requests` property.

**`tasks/shared/ci_timing/run_copy.py`**: `RunAddress(repository, run_id,
attempt)`, `fetch_run_copy(address, transport, directory)`, and
`RunCopy` (open, `attempt`, `jobs`, `workflow_text`, `job_logs` reading
the zip by job). Paths in the layout of decision 5.

**`tasks/shared/ci_timing/wiring.py`**: `live_transport()` returning
`CountingTransport(GhApiTransport())`, overridable in tests by
`monkeypatch`.

**`tasks/shared/ci_timing/locations.py`**:
`CI_COPIES_ROOT = Path(MEASURE_SCRATCH_DIRNAME) / "ci"`.

**`tasks/measure.py`**: `@task(name="ci-run", positional=["run_id"])`
with `attempt`, `offline`, `copy`, `record` and `repository` (default
`atomicinnovation/accelerator`) parameters, each with `help=`, mapping
`IncompleteRunCopyError` and `ApiRequestError` to `Exit(code=1)`.

**`mise.toml`**: `[tasks."measure:ci-run"]` with
`depends = ["deps:install:python"]`, `run = "invoke measure.ci-run"`,
under a comment block in the style of `:438-441` noting it is kept out of
`check`, `default` and the workflows.

**`tasks/README.md`**: a "CI timing" subsection under "The measure
namespace" (`:676`) describing `measure:ci-run`, the copy layout, request
counting and the `gh` auth it needs.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter "ci_timing or CiRunTask or ci_timing_task or measure"`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] `mise run measure:ci-run -- 49881498629` creates
      `.accelerator-measure/ci/49881498629/attempt-1/` with the five
      inputs, lists 24 jobs and prints `API requests: 5` (run, attempt,
      jobs page, workflow, logs).
- [ ] Re-running it prints `API requests: 0`; with `--offline` and the
      network off, likewise.
- [ ] `unzip -l .accelerator-measure/ci/49881498629/attempt-1/logs.zip`
      matches `gh api --allow-escape-sequences
      repos/atomicinnovation/accelerator/actions/runs/49881498629/attempts/1/logs`
      byte for byte (`cmp`).

---

## Phase 2: The record, per job and per task

### Overview

Build and write `CiRunRecord` v1 with every per-job and per-task figure,
not-reported figures with reasons, and offline-identical rebuilds.

### Changes Required

#### 1. Tests first

- `test_job_log.py`
  - `read_job_log` turns `﻿2026-12-16T19:13:00.5228489Z text` into a
    `StampedLine` whose `at` is seconds since the job's `started_at`,
    stripping the BOM, for lines with 7-digit fractions and none.
  - A line belongs to the step whose `started_at` is the latest at or
    before its stamp truncated to the second.
- `test_cpu_count.py`
  - `logical CPUs (psutil): 3` after a stamp and a coloured
    `[host:cpu-counts]` prefix gives `Reported(3)`.
  - A log without the line gives `NotReported("the job's log has no
    logical CPUs (psutil) line")`.
- `test_third_party_crates.py`
  - `Compiling serde v1.0.219` counts; `Compiling accelerator-corpus
    v0.1.0 (/home/runner/work/accelerator/accelerator/cli/corpus-cli)`
    does not; a git crate `(https://github.com/…#abc)` counts.
  - The same crate and version compiled twice in a task counts once; in
    two tasks of a job, once per task.
- `test_task_figures.py`: from interleaved prefixed lines of two tasks,
  each task's `Finished in` (seconds and `ms`), outcome (`succeeded`,
  `failed` from `exited with status`, `skipped` from `sources up-to-date,
  skipping`) and distinct third-party crate count; a task with no
  `Finished in` line records the duration as not reported.
- `test_record.py`
  - `CiRunRecord` round-trips through `record_text`/`parse_record`; a
    document with `schema_version: 2` raises `UnreadableCiRecordError`
    naming the file; key order matches a committed example document
    `tests/unit/tasks/fixtures/ci-timing/record-example.json`.
- `test_reading.py` (record building from a fixture copy under
  `fixtures/ci-timing/copies/pull-request/`):
  - each job's name, OS (`macos`/`ubuntu` from its labels), runner labels,
    CPU count, queue time (`started_at - created_at`), execution time
    (`completed_at - started_at`) and conclusion
  - each step's name, execution time, and the `run` text or `uses` action
    of the workflow step it maps to; `Set up job`, `Complete job` and
    `Post <name>` map to GitHub-supplied steps with the command recorded
    as not reported
  - a skipped job (empty `runner_name`) records CPU count, queue and
    execution as not reported with the reason "the job did not run"
  - the CPU count of a job without the line is not reported with its
    reason (the run 49881498629 shape)
- `TestCiRunTask`: the record is written beside the copy; an offline
  rebuild after deleting `record.json` gives byte-identical text and
  `API requests: 0`; `--copy <dir> --record <path>` reads a read-only copy
  and writes the record to `<path>`.

#### 2. Production code

**`tasks/shared/ci_timing/record.py`**:

```python
class NotReported(RecordModel):
    reason: str


class Reported[T](RecordModel):
    value: T


type Figure[T] = Reported[T] | NotReported


class StepRecord(RecordModel):
    name: str
    command: Figure[str]
    execution_seconds: Figure[float]


class TaskRecord(RecordModel):
    name: str
    finished_in_seconds: Figure[float]
    outcome: TaskOutcome
    third_party_crates: int


class JobRecord(RecordModel):
    job_id: int
    name: str
    os: Figure[OperatingSystem]
    runner_labels: tuple[str, ...]
    cpu_count: Figure[int]
    queue_seconds: Figure[float]
    execution_seconds: Figure[float]
    conclusion: str
    steps: tuple[StepRecord, ...]
    tasks: tuple[TaskRecord, ...]


class CiRunRecord(RecordModel):
    schema_version: Literal[1] = 1
    repository: str
    run_id: int
    attempt: int
    workflow_path: str
    head_sha: str
    event: str
    created_at: datetime
    conclusion: str | None
    jobs: tuple[JobRecord, ...]
```

Later phases add `lanes`, `rust_cache`, `failure`, `critical_path` and
`qualification` fields to the models in the phase that tests them; each
addition updates the example document. Schema version stays 1 until the
item merges, since no record is committed before then.

Text, parse and atomic-write functions follow
`build_measurement/record.py:27-112`.

**`job_log.py`**, **`cpu_count.py`**, **`third_party_crates.py`**,
**`task_figures.py`**: the parsers above, reusing `ANSI_CSI`,
`attributed_lines`, `transcripts` and `TaskOutcome` from `timeline.py`.
`task_figures.py` reads `Finished in` with `timeline`'s
`_FINISHED_IN`, made public as `FINISHED_IN`.

**`workflow.py`**: parses `workflow.yml` with `yaml.safe_load` (reading
`True` as the `on:` key), and maps API job names to workflow job keys:
a job without a matrix keeps its `name` (or key); a matrix job is
`<name> (<values joined by ", ">)` unless its `name` interpolates
`${{ matrix.<k> }}`, in which case it is rendered; `include`-only
matrices take each entry's values. Steps map by `name`, else
`Run <first line of run>` or `Run <uses>`.

**`reading.py`**: `read_run(copy: RunCopy) -> CiRunRecord`.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter "ci_timing or CiRunTask"`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] For run 49881498629 the record's `test:unit:cli` and
      `test:unit:visualiser` third-party counts in `Run unit tests
      (ubuntu-latest)` are 385 and 243, and in `(macos-latest)` 393 and
      240.
- [ ] Its `Run unit tests` and `Run integration tests` jobs carry CPU
      counts; every other job's CPU count is not reported with the reason.
- [ ] A post-PP-1045 `Main` run (find one with
      `gh run list -w Main -b main -L 5`) carries a CPU count for every
      job that ran.
- [ ] Job and step execution times agree with
      `gh api repos/atomicinnovation/accelerator/actions/runs/<id>/jobs`
      for three jobs chosen by hand.

---

## Phase 3: Lanes and test identities

### Overview

Record, for every `test:*` leaf a job ran, its test identities and count,
and the count its runner's summary reports as run.

### Changes Required

#### 1. Tests first

`test_test_reports.py`, one fixture log per runner, each with a passing,
a skipped and (where the runner retries) a retried test:

- **pytest `-v`**: `path::test[param] PASSED [ 12%]` and the xdist form
  `[gw0] [ 12%] PASSED path::test`; `SKIPPED` lines are not identities;
  summary `== 6448 passed, 3 skipped in … ==` gives 6448.
- **nextest**: `PASS [ 0.017s] (2413/8847) <binary> <test>`; `TRY 2 PASS`
  after `TRY 1 FAIL` is one identity; `SKIP` lines are not; summary
  `Summary [ 87.256s] 8847 tests run: 8847 passed, 2 skipped` gives 8847.
- **`cargo test`**: `test a::b ... ok` with the binary from the preceding
  `Running tests/x.rs (…)` line; `... ignored` is not an identity; the
  `test result: ok. 372 passed; 0 failed; 1 ignored;` lines sum.
- **TAP (`node --test`)**: top-level `ok N - name`, nested `# Subtest:`
  names joined with ` > `, `# SKIP` directives excluded; `# pass` plus
  `# fail` gives the run count.
- **Playwright** and **Vitest**: the reporters PP-1045 sets. Capture each
  fixture from a post-PP-1045 CI log of `test:e2e:visualiser` and
  `test:unit:frontend`; identities are file and title path, a Playwright
  retry or `flaky` test is one identity, and skipped tests are excluded.
  A pre-PP-1045 `dot` or default-reporter log gives the count from the
  summary and the identities as not reported, with the reason "the
  lane's reporter names no passing tests".

`test_lanes.py`:

- `LANE_RUNNERS` maps every `test:*` leaf a `main.yml` step reaches to a
  runner format or to `SingleCheck`; a test walks the mise task graph from
  each workflow step's `mise run` (as `tests/unit/tasks/mise_task_graph.py`
  does) and fails naming any leaf missing from the mapping.
- `test:unit:visualiser`: the same names in two passes give twice as many
  identities, distinguished by pass; with PP-1045's pass marker, the pass
  is the marker's label; without it, `1` and `2` in order of the
  `Running unittests` lines.
- `test:integration:fixture-size` is one identity named
  `test:integration:fixture-size`, found through
  `LOG_PREFIX_OF = {"test:integration:fixture-size": "build:cli:fixture-size"}`,
  and recorded only when that prefix has a `Finished in` line.
- Every other `SingleCheck` leaf is one identity named by its leaf when
  its prefix has a `Finished in` line.
- A lane's record holds `identities`, `count == len(identities)` and
  `runner_reported_run` (a `Figure[int]`).

#### 2. Production code

**`test_reports.py`**: one parser per `RunnerFormat`
(`PYTEST_VERBOSE`, `NEXTEST`, `LIBTEST`, `TAP`, `PLAYWRIGHT`, `VITEST`),
each `(lines) -> TestReport(identities, runner_reported_run)`, reusing
`tasks/test/filters.py:61-72, 183-212`'s summary patterns where they fit.

**`lanes.py`**: `TestIdentity(pass_label, name)`, `LaneRecord(leaf,
identities, count, runner_reported_run)`, `LANE_RUNNERS`,
`LOG_PREFIX_OF`, and `lanes_of(job_lines)`.

`JobRecord` gains `lanes: tuple[LaneRecord, ...]`.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] For a post-PP-1045 `Main` run, every lane's `count` equals its
      `runner_reported_run`
      (`jq '.jobs[].lanes[] | select(.count != .runner_reported_run.value)'`
      on its record prints nothing).
- [ ] For run 49881498629, `test:unit:cli` on ubuntu counts 8847 and
      `test:unit:visualiser`'s identities split into two passes.

---

## Phase 4: The job graph and critical paths

### Overview

Derive critical paths and walls from the workflow file at the run's
commit, and split a concurrency-group job's queue into lock wait and
runner queue.

### Changes Required

#### 1. Tests first

`test_critical_path.py` on hand-built graphs:

- a diamond `a → {b, c} → d` with known executions gives the longest
  path and its jobs; ties break by workflow order
- matrix jobs expand to every instance, and a needer waits on all
- a pull-request run: path to `CI passed`, its execution sum, and the
  wall from the run's `created_at` to `CI passed`'s `completed_at`
- a `main` run: path to `prerelease` by execution; summed runner queue on
  the path; the release lock reported apart; walls to gate completion
  (the latest `completed_at` of prerelease's needs) and to the published
  prerelease (prerelease's `completed_at` when it succeeded, else not
  reported with "the prerelease job did not succeed")
- a run of a fixture workflow `experiment.yml` with no `CI passed` and no
  `prerelease`: the critical path ends at the job that completes last,
  derived from that file's `needs`

`test_release_lock.py`:

- with the run 48501144593 shape (job created 08:39:22, started
  10:10:49; previous holder completed 10:05:46; another candidate that
  completed 07:00:00), lock wait 86.4 min and runner queue 5.05 min,
  summing to the 91.45-min queue
- no holder in the window: lock wait 0, all queue is runner queue
- `fetch_run_copy` for a run with a concurrency-group job requests the
  windowed runs pages and the candidate runs' jobs pages, and saves them
  under `concurrency/`; a recorded transport counts each

`test_reading.py`: the record of the pull-request fixture copy carries
its critical path; a `main` fixture copy carries its walls and the
release-lock split.

#### 2. Production code

**`job_graph.py`**: `JobGraph.from_workflow(workflow, jobs)` with
`critical_path(to=…)` returning `CriticalPath(jobs, execution_seconds,
runner_queue_seconds, release_lock_seconds)`.

**`release_lock.py`**: `ReleaseLock` (`holder_job_id`, `lock_seconds`,
`runner_queue_seconds`) per decision 7.

**`run_copy.py`**: fetch the concurrency files for a job whose workflow
job declares `concurrency.group`.

`CiRunRecord` gains `critical_path: PullRequestCriticalPath |
MainCriticalPath | WorkflowCriticalPath` (discriminated by `kind`), and
`JobRecord` gains `release_lock: ReleaseLock | None`.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] `mise run measure:ci-run -- 48501144593`: the prerelease job's lock
      wait is within 5% of 86.4 min, its runner queue within 5% of 5.05
      min, their sum within 5% of 91.5 min, and the holder is job
      149009682350.
- [ ] For three pull-request runs from the appendix, the wall to
      `CI passed` matches the appendix within 5%.
- [ ] The `API requests` line for 48501144593 is under 15.

---

## Phase 5: Rust cache and qualification

### Overview

Record every rust-cache restore and save, and whether the run qualifies
with every reason it does not.

### Changes Required

#### 1. Tests first

`test_rust_cache.py` from real "Cache cargo build" excerpts:

- `Cache Key:` followed by the key on the next line, and
  `Restored from cache key "v0-rust-…-0a1b5451" full match: true.`, give
  the key and a full match
- `full match: false` and `No cache found.` give no full match
- the post step's `Cache up-to-date.` means not saved; its save lines (as
  captured from a saving job) mean saved

`test_qualification.py` on fixture records, each listing exactly these
reasons:

- a 5-CPU macOS job
- a macOS job with no reported CPU count and nothing else wrong
- a red result
- a required job that did not complete
- all four at once
- green, complete, every macOS job on 3 CPUs: qualifying
- a workflow without `CI passed`: "no required-checks gate"

#### 2. Production code

**`rust_cache.py`**: `RustCacheRestore(key, full_match)` and `saved:
bool` per job.

**`qualification.py`**: `Qualification(qualifying: bool, reasons:
tuple[NonQualifyingReason, ...])`, each reason naming its job.

`JobRecord` gains `rust_cache`; `CiRunRecord` gains `qualification`.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] Run 49686152022's record lists the 5-CPU macOS job among its
      reasons; run 49722960117's lists the red result.
- [ ] Run 49881498629's unit jobs restore keys ending `0a1b5451` and
      `b9c20090` with a full match; 49756386066's end `575ec737` and
      `0ee202c6`.

---

## Phase 6: Comparison and the decision rule

### Overview

`measure:compare-ci` compares arms within a stratum and applies the
decision rule. After this phase PP-1043 and PP-1027 can proceed.

### Changes Required

#### 1. Tests first

`test_comparison.py`, using a record builder in `doubles.py` that sets
only the figures a test names:

- stratum selection: a 5-CPU macOS job, an incomplete job and a job
  with no reported CPU count are each left out with run and reason; a
  critical path with a 5-CPU macOS job on it is left out
- each job's, task's (job + task name) and lane's median, minimum and
  maximum of execution time, third-party crate count and test count
- **accepted** with a job, a task and the critical path as the figure
  under test
- **within noise**, including a candidate median equal to the
  baseline's minimum
- **rejected**: a job median above the baseline maximum; a task timing
  rise of more than 5%; a task rise of exactly 5% (not a regression); a
  crate-count rise from zero; a fallen lane count; a lane absent from the
  candidate; a critical path above the baseline maximum
- a task under test that would be accepted while another task rises by
  more than 5%: rejected, naming that task
- **too few runs**: an arm of 4 counted runs, including one that shows
  a regression
- a figure with fewer than 5 values in either arm is reported as not
  judged
- `--qualifying-only` lists every non-qualifying run as left out
- arms mixing pull-request and `main` critical paths raise
  `IncomparableCriticalPathsError`

`TestCompareCiTask`: parses repeated `--baseline`/`--candidate` record
paths (or run copy directories, whose `record.json` is read), `--os`,
`--cpus`, `--figure job:<name>|task:<job>/<task>|critical-path` and
`--qualifying-only`; prints the report; exits 1 on an unreadable record
or an unknown figure.

#### 2. Production code

**`comparison.py`** (in `ci_timing`):

```python
@unique
class Verdict(StrEnum):
    TOO_FEW_RUNS = "too few runs"
    REJECTED = "rejected"
    ACCEPTED = "accepted"
    WITHIN_NOISE = "within noise"


class Stratum(RecordModel):
    os: OperatingSystem
    cpus: int


MINIMUM_RUNS_PER_ARM = 5
TASK_REGRESSION_RATIO = Fraction(105, 100)


def compare_arms(
    baseline: Sequence[CiRunRecord],
    candidate: Sequence[CiRunRecord],
    stratum: Stratum,
    figure_under_test: FigureUnderTest,
    qualifying_only: bool,
) -> ArmComparison: ...
```

`ArmComparison` holds the per-figure spreads (`across_runs.Spread`),
`left_out`, `regressions`, `not_judged` and `verdict`. Task regressions
compare with `Fraction` so an exact 5% rise is not a regression.

**`comparison_report.py`** (in `ci_timing`): the printed report.

**`tasks/measure.py`**, **`mise.toml`**: `measure:compare-ci`; add it to
the mise vacuity set and `CI_TIMING_TASKS`. **`tasks/README.md`**:
document it.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter "ci_timing or CompareCiTask or measure"`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] Read the 8 macOS-3-CPU pull-request runs from the appendix and the
      4 5-CPU re-run attempts; `measure:compare-ci` with the 3-CPU runs as
      both arms, `--os macos --cpus 3 --figure "job:Run integration tests
      (macos-latest)"` gives "within noise" and lists the 5-CPU jobs as
      left out when they are passed in.
- [ ] The report's macOS 3-CPU integration median matches the
      appendix's 30.7 min within 5%.

---

## Phase 7: Failure attribution and signatures

### Overview

Attribute each failed job to its step, its most specific failing task or
test, and the first matching signature from the signatures file.

### Changes Required

#### 1. Tests first

`test_failures.py`:

- the failing step is the first step whose API conclusion is `failure`
- the most specific failing task is the first task mise reported failing
  (`tasks_mise_reported_failing`); within a lane task, the failing test
  is named from its runner's failure signal (nextest `FAIL [`, libtest
  `---- name stdout ----`, pytest `FAILED path::test`, TAP `not ok`,
  Playwright's numbered failure header, Vitest `FAIL file > name`)
- a `Finalise prerelease` failure with
  `! [rejected] HEAD -> main (fetch first)` matches `rejected-push`
- failures of `deny:check`, `test:integration:deny` and
  `docs:audit:check` each match `time-driven-policy-check` and name the
  task
- a failure no signature matches is `Unmatched` with its `##[error]`
  lines and the 10 lines of the failing step before the first of them
- a signature added only to a signatures file passed to the reader
  matches a fixture failure; when two match, the first in the file wins
- a signature matches only when every field it declares holds

`test_signatures.py`: the committed file parses, every entry declares at
least one of `step`, `task` and `pattern`, and every `pattern` compiles.

#### 2. Production code

**`tasks/shared/ci_timing/failure_signatures.toml`**:

```toml
[[signature]]
name = "rejected-push"
step = "Finalise prerelease"
pattern = '! \[rejected\] HEAD -> main \(fetch first\)'

[[signature]]
name = "time-driven-policy-check"
task = ["deny:check", "test:integration:deny", "docs:audit:check"]
```

**`failures.py`**: `Signature`, `load_signatures(path)`,
`FailureAttribution(step, task, test, cause: MatchedSignature |
Unmatched)`. `JobRecord` gains `failure: FailureAttribution | None`.
`measure:ci-run` gains `--signatures <path>`, defaulting to the
committed file.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] Each of the 7 November prerelease failures (44266399827,
      44268972172, 44280774763, 44494655048, 45032281846, 45080367948,
      45086967982) records its failure at `Finalise prerelease` with
      `rejected-push`.

---

## Phase 8: The accuracy check

### Overview

Map every appendix figure to a tool output or an allowed reason, and
check the reference runs against it. The item is done when the live check
passes.

### Changes Required

#### 1. Tests first

`test_reference_figures.py`:

- every entry has a unique `id`, an `appendix` quote found verbatim in
  the appendix section (`:1015-1124` of the PP-1014 research), and either
  an `output` with `expected` and `tolerance`, or a `left_out` allowance
- the allowances are exactly `batched-column`,
  `not-batched-median`, `prerelease-race-window`,
  `release-upload-within-step` and `window-figure`
- every data cell of every appendix table, other than run and job IDs
  that name a row, is covered by an entry's `appendix` quote and cell
  reference (`table`, `row`, `column`)

`test_accuracy.py` with records built in `doubles.py`:

- outputs: a record figure, a `median` or `sum` of record figures, and a
  `range` (minimum and maximum)
- tolerances: durations within 5%; counts, cache keys, CPU counts and
  yes/no figures exactly; a range within 5% at each end
- a missed figure, an unmapped figure, and a left-out figure with an
  unknown allowance each fail the check, named in the report
- figures of runs whose copies are absent and cannot be fetched are
  reported as unreadable and fail the check

`TestCheckCiAccuracyTask`: with a recorded transport and fixture
copies, prints one line per figure and a closing tally; exits 1 on any
failure; reads `--copies <dir>` offline.

#### 2. Production code

**`tasks/shared/ci_timing/reference_figures.toml`**: one entry per
appendix figure. Output paths name a run (and attempt), then a figure,
for example:

```toml
[[figure]]
id = "pr-wall-49538319951"
appendix = "| 49538319951 | 88.8 | yes |"
cell = { table = "pull-request-runs", row = "49538319951", column = "Wall to `CI passed` (min)" }
output = { run = 49538319951, figure = "critical_path.wall_to_ci_passed_minutes" }
expected = 88.8
tolerance = "duration"

[[figure]]
id = "pr-batched-49538319951"
appendix = "| 49538319951 | 88.8 | yes |"
cell = { table = "pull-request-runs", row = "49538319951", column = "Batched" }
left_out = "batched-column"
```

The entries cover: the ten pull-request walls and their 48.5 median; jobs
before `CI passed` (15, 3 on macOS); the twelve macOS integration jobs'
CPU counts, minutes and both medians; the
`test:integration:release-guard` ranges by OS and CPU count; every crate
count in the full-match table, and the four cache keys with full match;
the eight prereleases' gate, execution, `Prepare prerelease`,
`Finalise prerelease` and total, and the four medians; the 86.4-min lock
wait and 5.05-min runner queue on 48501144593, with their sum against
91.5; the cli cross-compile tasks' 92.2-min sum in job 153044823550; and
the 7 rejected-push attributions. Left out with allowances: the Batched
column, the 37.1 not-batched median, the race window's 29 runs and ~96
median, the 8.6-min `gh release` upload, and the window figures.

**`accuracy.py`**: `ReferenceFigure`, `load_reference_figures(path)`,
`evaluate(figures, records) -> AccuracyReport`.

**`tasks/measure.py`**, **`mise.toml`**: `measure:check-ci-accuracy`,
reading each reference run through the same read path as
`measure:ci-run` (fetching missing copies unless `--offline`), and
printing the report and `API requests: <n>`. Add it to the vacuity sets.
**`tasks/README.md`**: document the check, its log-expiry deadline and
reading PP-1029's copies with `--copies`.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter "ci_timing or CheckCiAccuracyTask or measure"`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] `mise run measure:check-ci-accuracy` exits 0 against the live
      reference runs, and its `API requests` line is under 200.
- [ ] Re-run with `--offline`: exits 0 with `API requests: 0`.
- [ ] Every work-item acceptance criterion is ticked against the record,
      comparison and accuracy outputs above.

---

## Testing Strategy

### Unit Tests

- Pure parsers on trimmed real log excerpts, one fixture per runner
  format and per signature.
- Record building from fixture copies in the saved-copy layout, so the
  offline reader is the unit under test.
- Request counting asserted at `RecordedTransport`.
- Decision-rule boundaries: exactly 5%, a median equal to the baseline
  minimum, a rise from zero, 4 against 5 runs.
- Fences: `check`, `default` and every workflow.

### Integration Tests

- None in CI: the tool reads the network and is fenced from CI. The live
  checks are the manual criteria of phases 1–8, ending with the accuracy
  check.

### Manual Testing Steps

1. `mise run measure:ci-run -- 49881498629`, then again with `--offline`
   and the network off; diff the two `record.json`s.
2. `mise run measure:ci-run -- 48501144593`; read the prerelease job's
   lock and runner queue.
3. `mise run measure:compare-ci` over the appendix's macOS integration
   runs.
4. `mise run measure:check-ci-accuracy`.

## Performance Considerations

- About 5 requests per run, plus the concurrency lookup for `main` runs:
  a full accuracy check is roughly 130 requests, well inside the 1,000 an
  hour budget.
- The logs zip for a pull-request run is about 1.2 MB; logs are read job
  by job from the zip without extracting it.

## Migration Notes

- None. The CI record is a new schema; `MeasuredBuild` v1 is untouched.
- PP-1029 should adopt the saved-copy layout of decision 5.

## References

- Work item: `meta/work/PP-1020-build-the-ci-timing-tool.md`
- Codebase research: `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- Reference runs appendix:
  `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md:1015-1124`
- Parsers: `tasks/shared/build_measurement/timeline.py`
- Record patterns: `tasks/shared/build_measurement/record.py`,
  `record_model.py`
- `gh` adapter precedent: `tasks/shared/github_actions_cache.py:23-47`
- Fences: `tests/unit/tasks/test_mise.py:243-301`,
  `tests/unit/tasks/test_workflows.py:719-741`
- Task template: `tasks/measure.py:3775-3811`
