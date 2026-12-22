---
type: "plan"
id: "2026-12-20-PP-1020-build-the-ci-timing-tool"
title: "Build the CI Timing Tool Implementation Plan"
date: "2026-12-20T17:42:20+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1020"
parent: "work-item:PP-1020"
derived_from: ["codebase-research:2026-12-20-PP-1020-ci-timing-tool", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
relates_to: ["work-item:PP-1045", "work-item:PP-1046", "work-item:PP-1027", "work-item:PP-1043", "work-item:PP-1029", "work-item:PP-1015"]
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
revision: "8e916f26d26577390f90fbb01c3e467ae67644dc"
repository: "accelerator"
last_updated: "2026-12-21T01:43:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Build the CI Timing Tool Implementation Plan

## Overview

Build three operator-run tasks in the `measure` namespace:

- `measure:ci-run` reads one GitHub Actions run attempt, saves the raw API
  responses and logs as a saved copy, and builds a versioned `CiRunRecord`
  from that copy.
- `measure:compare-ci` rebuilds the records of a baseline set and a
  candidate set of saved copies, compares them within one OS and CPU-count
  stratum, and applies the epic's decision rule to a named figure under
  test.
- `measure:check-ci-accuracy` reproduces every figure in the PP-1014
  research's "Reference runs" appendix from the tool's records, or names the
  allowed reason it is left out.

None of them is reachable from `check`, `default` or any workflow.

This item's pull request is stacked on PP-1045's. Fixtures that need
PP-1045's output (the CPU-count line on every job, Vitest `--reporter=verbose`,
Playwright `--reporter=list`, and the `libtest pass: <feature-set>` marker)
are captured from PP-1045's pull-request CI run log; they do not wait for
PP-1045 to merge.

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
  rule, so it is not reused. `Spread`/`spread` (`across_runs.py:12-21`)
  and `median` (`tasks/shared/measurement.py:45-53`) work in floats, which
  the decision rule's exact 5% boundary cannot use, so they are not reused
  either.
- `MeasuredBuild` v1 is frozen. A new record schema is built on
  `RecordModel` (`record_model.py:7-8`, strict, frozen, `extra="forbid"`),
  copying `record.py`'s text, parse and atomic-write patterns, and
  `build_measurement/errors.py`'s single refusal base.
- `GhRunner` (`tasks/shared/github_actions_cache.py:23-47`) runs `gh` as
  text with no request counting, mapping `CalledProcessError`,
  `TimeoutExpired` and `OSError` to one domain error under a named timeout
  constant. `StubGh` keys answers on two argv words and cannot serve
  per-endpoint fixtures.
- `build_measurement/test_durations.py:23-34` parses nextest `PASS` and
  `LEAK` lines and marks its production `TestId` with `__test__ = False`.
- `measure:*` tasks are fenced from `check` and `default` by
  `tests/unit/tasks/test_mise.py:243-301`, keyed on the `run` string and
  walking the transitive `depends` closure. No test keeps tasks out of
  workflows; `test:integration:measure` legitimately runs
  `invoke measure.smoke-check` in `check-measure-harness`.
- `tests/unit/tasks/shared/build_measurement/test_imports.py:10-58` enforces
  that only `wiring` imports adapters. `TestMeasureNamespaceDocs`
  (`tests/unit/tasks/test_measure.py:1334`) guards the README's measure
  section.
- `main.yml` runs on `pull_request` and `push`. On a pull-request run,
  GitHub runs the workflow file of the merge commit, not of the run's
  `head_sha`. Push-only jobs (`check-measure-harness`, `smoke-runtime`,
  `prerelease`, `approve-release`, `release`, `deploy-docs`, and others)
  are listed as skipped, and a skipped matrix job is listed once,
  unexpanded. `prerelease` and `release` declare the `accelerator-release`
  concurrency group, and `deploy-docs` declares `github-pages`. `release`
  waits on `approve-release`'s environment approval, which can take days.
  `smoke-runtime` has a `macos-15-intel` leg outside the 3-or-5-CPU
  `macos-latest` pool.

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

All three tasks share one vocabulary. A run reference is `<run-id>` or
`<run-id>/<attempt>` (`RunReference`). `--copies <root>` names the copies
root. `--offline` forbids any request. `--repository` defaults to
`atomicinnovation/accelerator`. Every invocation ends by writing
`API requests: <n>` to stderr, on success and on failure alike, so stdout
carries only the report.

- The default copies root `.accelerator-measure/ci` is where fetched files
  are saved.
- A `--copies` root other than the default is read-only. The tool reads
  complete copies from it and refuses an incomplete one with
  `IncompleteRunCopyError`. It never writes there.

The three tasks:

- `mise run measure:ci-run -- <run-ref> [--offline] [--copies <root>]
  [--record <path>] [--signatures <path>] [--repository <r>]`
  - Saves the run attempt's raw responses under
    `.accelerator-measure/ci/<run-id>/attempt-<n>/` and builds the record.
  - Writes the record to `--record`. By default that is
    `.accelerator-measure/ci/<run-id>/attempt-<n>/record.json`, whichever
    root the copy was read from (`default_record_path`).
  - Prints the attempt, the record path, and each job's name and
    conclusion.
  - Given an attempt, a second invocation rebuilds an identical record with
    `API requests: 0`, and so does any invocation with `--offline`. Given
    no attempt, it spends one request learning the latest attempt.
- `mise run measure:compare-ci -- --baseline <run-ref> … --candidate
  <run-ref> … --os macos [--cpus 3] --figure <figure> [--qualifying-only]
  [--offline] [--copies <root>] [--signatures <path>] [--repository <r>]
  [--json]`
  - `--baseline` and `--candidate` are repeated once per run.
  - `--cpus` is required with `--os macos` and refused with any other OS.
  - Rebuilds each record from its copy, fetching missing copies unless
    `--offline`.
  - Prints each job's, task's and lane's median, minimum and maximum per
    arm, every left-out job or critical path with its run and reason, every
    regression or not-judged figure, and a closing `Verdict: <verdict>`
    line.
  - `--json` prints the versioned comparison document as JSON instead.
  - Every verdict exits 0; refusals exit 1.
- `mise run measure:check-ci-accuracy [-- [--offline] [--copies <root>]
  [--repository <r>]]`
  - Reads every reference run attempt.
  - Prints one line per figure led by `ok`, `MISS`, `UNMAPPED`,
    `UNALLOWED` or `UNREADABLE`, then a tally, then the failing entries
    again with expected and actual values.
  - Exits 1 on any failure.
- `mise run` exits 0.

Verify by the phase success criteria below, ending with a passing live
accuracy check.

### Key Discoveries

- The run-attempt log zip makes logs one request per attempt. A run attempt
  costs four requests (attempt, jobs page, logs zip, workflow file) when
  every job ran in it. A re-run attempt with carried-over jobs adds the
  every-attempt jobs listing (one page per 100 jobs) and one logs zip per
  earlier attempt that ran one of them. One more request when a
  pull-request run's merge commit is no longer served, plus the holder
  lookup for a job that ran in a concurrency group.
- A re-run attempt lists a job carried over from an earlier attempt as a
  new job: a new `id`, the re-run's `run_attempt`, and the original
  `runner_name` and `started_at`, which precedes its own `created_at`. Its
  log is only in the zip of the attempt that ran it (run 49856472226/2:
  16 jobs ran, 14 carried over, the attempt-2 zip holds 2 logs).
  `runs/{id}/jobs?filter=all` lists every attempt's jobs.
- Logs carry no step column, so a line's step comes from the jobs API's
  step times and the log's step-opening lines (decision 13). Only the
  failing step's lines and a task's step need it; every other value,
  rust-cache restores and saves included, is found by content.
- A workspace crate's `Compiling` line ends with a path inside the
  checkout's `cli/` directory; a registry crate prints no path and a git
  crate prints a URL. The path is a self-contained discriminator
  (research §5).
- Run 48501144593's prerelease job 149014168829 was created 08:39:22 and
  started 10:10:49; the previous `accelerator-release` holder, job
  149009682350, completed 10:05:46. Lock wait 86.4 min, runner queue
  5.05 min, sum 91.45 min.
- `test:unit:visualiser` runs `cargo test --lib` twice with the same test
  names, `dev-frontend` first and default features second
  (`tasks/test/unit.py:26-38`); `test:integration:fixture-size` prints only
  under `[build:cli:fixture-size]`; the design-automation lanes print TAP.

## What We're NOT Doing

- Classifying full-suite against skipping runs (PP-1018), the release
  estimate (PP-1046), or medians over many runs beyond what
  `measure:compare-ci` reports (the loop items).
- Choosing which runs to read, comparing measured savings with
  predictions, or recording ledgers (PP-1015, PP-1027).
- Sharing a transport or request record with PP-1015's harness. Its
  requests and this tool's are counted apart; both call the quantity
  "API requests".
- Changing any workflow, reporter or `host:cpu-counts` (PP-1045).
- Committing raw logs or fetched data. Copies live under the gitignored
  `.accelerator-measure/`; PP-1029 commits preserved copies.
- Reading Cargo manifests at the run's commit: the `Compiling` path
  discriminates workspace crates on its own (decision 6).
- Rate-limit back-off or a request budget flag: a cold accuracy check
  makes at most 500 requests plus, for each run read provisionally, its
  per-job log requests and holder lookups (D82, Performance
  Considerations).

## Decisions This Plan Makes

1. **New package `tasks/shared/ci_timing/`**, pure except for one adapter
   module, guarded by its own `test_imports.py` mirroring
   `build_measurement`'s, which also limits its `build_measurement` imports
   to `timeline` and `record_model`. The CPU-count and
   libtest-pass line patterns are imported from PP-1045's
   `tasks/shared/ci_log_contract.py` (`LOGICAL_CPUS_LINE`,
   `LIBTEST_PASS_LINE`), never restated. Refusals subclass
   `CiTimingRefusedError` in `ci_timing/errors.py`, and each task maps that
   base to `Exit(code=1)`. Tasks live in `tasks/measure.py` beside the
   existing measure tasks; argument parsing such as
   `FigureUnderTest.parse` and `RunReference.parse` lives in `ci_timing`.
2. **All network access is `gh api` with one HTTP request per
   invocation.** No `--paginate`: list endpoints are read page by page
   with `per_page=100&page=<n>` until a page is short. Job logs come from
   the run-attempt logs zip with `--allow-escape-sequences`. The transport
   port is `ApiTransport.get(endpoint, accept: MediaType) -> bytes`; its
   live adapter `GhApiTransport` runs `gh api` in bytes mode. A request
   GitHub answers 404 raises `ResourceNotFoundError`, a subclass of
   `ApiRequestError` that the adapter derives from gh's pinned
   `(HTTP 404)` stderr; every other failure is a plain `ApiRequestError`.
   The wiring seam returns a bare `ApiTransport`, and each task wraps it
   in `CountingTransport` (exposing `request_count`) itself. So tests that
   inject a fake still exercise the real counting, and the task writes the
   count to stderr in a `finally`, so a failed read still reports what it
   spent.
3. **Test fake: `RecordedTransport`**, in-process, keyed on the port's
   `(endpoint, accept)`, answering from bytes or fixture files, recording
   every request it receives and raising, naming the endpoint, on an
   unrecorded one. The `gh` argv is private to `gh_api.py` and tested only
   there.
4. **One read path, and the copy is the only input.** A live read fetches
   every missing file into the copy, then builds the record from the copy,
   exactly as an offline rebuild does. `measure:compare-ci` and
   `measure:check-ci-accuracy` rebuild records from copies too, so
   `record.json` is an output for people and for later items, never an
   input. Because of that, record fields added by later phases never strand
   a copy saved by an earlier phase. The record, the `--json` comparison
   document and the copy layout each keep version 1 until the item is
   done; no item commits a record or copy before then, and any change to
   their shape after that bumps the version.
5. **Saved-copy layout** (the PP-1029 contract), all raw and unmodified:

   ```
   <copies>/<run-id>/attempt-<n>/
     attempt.json            GET runs/{id}/attempts/{n}
     jobs/page-<k>.json      GET runs/{id}/attempts/{n}/jobs?per_page=100&page=<k>
     jobs-all/page-<k>.json  GET runs/{id}/jobs?filter=all&per_page=100&page=<k>,
                             only when the attempt has a carried-over job
     logs/attempt-<m>.zip    GET runs/{id}/attempts/{m}/logs, one per attempt
                             that ran a job of this attempt
     logs/job-<job-id>.txt   GET actions/jobs/{id}/logs, one per job that ran,
                             in place of the zips while awaiting approval
     workflow/<commit>.yml   GET contents/{path}?ref={commit}, raw
     concurrency/job-<job-id>/runs-page-<k>.json
     concurrency/job-<job-id>/run-<id>-jobs-page-<k>.json
     copy.json               the manifest, written last
   ```

   **Carried-over jobs.** A job that ran with `started_at` before its
   `created_at` was carried over from an earlier attempt. Its origin is the
   job in the every-attempt listing, in an earlier attempt, that ran there
   itself (not carried over) and has the same name, `runner_name` and
   `started_at`; its log is read from the origin attempt's zip. A
   carried-over job matching no origin, or more than one, has its log
   recorded as not reported, with the reason
   (`NotReportedReason.NO_CARRIED_OVER_ORIGIN` or
   `AMBIGUOUS_CARRIED_OVER_ORIGIN`): never dropped, never guessed.

   Every file is written atomically with `atomic_write_bytes`, a new
   bytes counterpart to `tasks/shared/files.py`'s text writers, so a file
   that exists is whole and byte for byte what GitHub sent.

   **The manifest.** `copy.json` holds `layout_version: 1`, the
   repository, run, attempt, the workflow commit and its source, and each
   file's path, endpoint and accept header (so a holder lookup's window is
   read from its recorded endpoint). Its fields are fixed from phase 1. It
   is a strict `RecordModel`: an unknown field, or a `layout_version`
   other than 1, raises `UnreadableRunCopyError` on read. A fetch into the
   default root treats a `copy.json` that does not parse as absent and
   rewrites it last, but refuses one with a higher `layout_version` with
   `UnreadableRunCopyError`, so an older checkout never downgrades a newer
   copy.

   **Completeness** has one rule, `missing_files(copy)`: the files the
   manifest lists, plus every file the current derivations require given
   the responses already saved (the jobs pages, the logs zips, the
   workflow file, and each holder lookup's endpoints). A copy is complete
   when nothing is missing.
   - A fetch requests only what `missing_files` names, iterates to a fixed
     point, and rewrites `copy.json`, so an interrupted fetch resumes.
   - Reading a copy with anything missing raises `IncompleteRunCopyError`
     naming the files and the remedy: re-run without `--offline` for the
     default root, or re-preserve the copy for another `--copies` root. A
     copy saved before a phase added a derivation is therefore never read
     as if the data were absent.
   - Once the item is done, a new derivation that needs a file a layout-1
     manifest does not list reports its values as not reported for that
     copy rather than refusing it, unless it bumps `layout_version`; the
     README states this as part of PP-1029's contract, since preserved
     copies cannot be refetched.

   **Roots.** A run absent from a non-default `--copies` root is refused
   with `NoSavedCopyError` naming the root; it is never fetched into
   another root, so one invocation reads from one root.

   **Refusals.** `fetch_run_copy` refuses an attempt whose `status` is not
   `completed` with `RunNotCompletedError`, saving nothing, with one
   exception (D81, the user's decision of 2026-12-20): an attempt whose
   `status` is `waiting` and whose only unfinished jobs are `waiting` on an
   environment approval is read. Each job awaiting approval is recorded as
   not reported (`NotReportedReason.AWAITING_APPROVAL`), as is the run's
   conclusion; GitHub serves no logs zip until a run completes, so each job
   that ran has its log saved as `logs/job-<id>.txt` from
   `GET actions/jobs/{id}/logs`. `copy.json` marks the copy
   `taken_awaiting_approval`, and an online read of a marked copy fetches
   the attempt again: once the run completes it replaces the copy whole,
   while it still awaits only the same approvals it keeps it.

   **The attempt** comes from the run reference when it names one.
   Otherwise, online, it is the run's `run_attempt` from one
   `GET runs/{id}` (not saved); offline, or from a read-only `--copies`
   root, it is the highest `attempt-<n>` holding a `copy.json`, with no
   request.
6. **Third-party crates** are the distinct `(name, version)` pairs of
   `Compiling <name> v<version>` lines attributed to a task in a job whose
   line carries no path, or a path or URL outside `<checkout>/cli/`. The
   checkout path is read from the line, so no manifest is fetched.
7. **Concurrency wait.** A job *ran* when its `runner_name` is neither
   `null` nor empty.

   **When a lookup is made.** Only for a job that ran whose workflow job
   declares a concurrency group.

   **Candidate runs.** These are the same workflow's runs with the job's
   run's `event` and `head_branch`, from
   `actions/workflows/{workflow_id}/runs?event=<e>&branch=<b>&created=<created_at - 30 days>..<started_at>`.
   - The bounds are formatted `%Y-%m-%dT%H:%M:%SZ`.
   - The lookback is 30 days, GitHub's re-run limit, so a re-run of an old
     run is still seen.
   - Runs are kept only when their `updated_at` follows the job's
     `created_at`.
   - Their jobs are read with `filter=all`, so earlier attempts are seen.
   - A runs page whose `total_count` exceeds 1,000, GitHub's cap on a
     filtered listing, raises `HolderWindowTruncatedError` rather than
     reading a truncated window.
   - Candidate jobs are read leniently: a job whose `status` is not
     `completed`, or whose conclusion or `completed_at` is null, is not a
     holder and raises nothing.

   **The holder** is the candidate job that:
   - ran, with `started_at` before `completed_at`
   - is declared in the group by name, judged against the inspected run's
     workflow file (so job names and groups are taken as stable across the
     lookback)
   - has the latest `completed_at` in `(created_at, started_at]`

   **The split.** Lock wait is the holder's `completed_at` less
   `created_at`; runner queue is the rest. No holder means a lock wait of
   zero.

   **Where the rule lives.** `concurrency_wait.py` holds it as a staged
   pure function: `holder_lookup_requests(job, saved)` gives the endpoints
   still needed, given the responses already saved, and gives none when
   the lookup is complete. `missing_files` and the fetch both iterate it.
8. **Operating systems.** A job's OS comes from its labels: `ubuntu-*` is
   `ubuntu`, a `macos-*` label ending `-intel` is `macos-intel`, any other
   `macos-*` is `macos`. The 3-or-5-CPU stratum and qualification's CPU
   rule apply to `macos` jobs that ran. **Critical paths are judged only in
   a `macos` stratum**, admitted when every `macos` job on the path that
   ran did so at the stratum's CPU count; `ubuntu` and `macos-intel` jobs
   are not filtered. `--figure critical-path` with another `--os` is
   refused. A comparison whose arms mix pull-request and `main` critical
   paths is refused.
9. **Required jobs** are the `needs` of a job named `CI passed` in the
   run's workflow file. A workflow without one has no required jobs, and
   its runs do not qualify, with the reason "no required-checks gate". A
   job *completed* when its status is `completed` and its conclusion is
   `success` or `failure`. `JobConclusion` and `RunEvent` are StrEnums.
   - `JobConclusion` holds GitHub's documented conclusions: `success`,
     `failure`, `cancelled`, `skipped`, `neutral`, `timed_out`,
     `action_required`, `stale` and `startup_failure`.
   - `RunEvent` holds the events GitHub documents for workflow runs.
   - A value outside either set raises `UnknownApiValueError` naming the
     field and the value.
10. **Test identity** is `ExecutedTest(pass_label, name)`, where
    `pass_label` is `None` except in `test:unit:visualiser`. There it is
    the feature set from PP-1045's marker, matched by
    `ci_log_contract.LIBTEST_PASS_LINE`. `VISUALISER_PASSES` names the two labels in pass order, copied from
    PP-1045's printing site on the stacked branch. A test asserts that the
    marker lines in PP-1045's captured log yield exactly those labels, in
    order.

    For runs before PP-1045, passes are split on libtest's stdout
    `test result:` line, which ends each pass in the same stream as its
    test lines. The ordinals are then mapped to `VISUALISER_PASSES`, so an
    identity is the same before and after PP-1045.

    A `cargo test` test's binary is likewise the Nth `Running` line for
    the Nth `test result:` block, never the nearest `Running` line on the
    other stream. A retried test's attempts collapse to its identity.
11. **Signatures and reference figures are TOML data files** beside the
    code: `tasks/shared/ci_timing/failure_signatures.toml` and
    `tasks/shared/ci_timing/reference_figures.toml`. A signature's `task`
    is a list matched any-of. A record names the signatures file and its
    SHA-256 it was built with.
12. **Accuracy coverage is figure-level and mechanical.** A unit test
    tokenises every number and backticked cache-key fragment in the
    appendix section of
    `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`, in
    table cells and bullets alike. It asserts that each token is claimed by
    exactly one entry, through a `cell` (`table`, `row`, `column`) or a
    `bullet` quote plus an `index` within it, or is in an explicit
    `NOT_FIGURES` set (dates, retention periods, years, and run and job IDs
    that name a row or a reference run). Each entry's output names one of a
    closed set of `OutputSelector`s in `accuracy.py`, each resolving a
    record to a value in a stated unit, and every reference run names its
    attempt.
13. **Step attribution walks the log in order.** Lines are assigned only
    to steps that ran; skipped steps receive none.
    - **Advancing.** The walk advances, repeatedly if needed, to the next
      step that ran. It does so when a line is a step-opening line
      (`STEP_OPENING`, the runner's `##[group]Run ` header and the
      post-step opening line, both pinned from captured logs) whose
      truncated stamp is at or after that step's `started_at`. A
      `##[group]Run ` header advances only when its text names that
      step's `run` first line or `uses`, so a composite action's inner
      headers do not advance the walk; a post-step opening line always
      does. It also
      advances when a line's truncated stamp is after the current step's
      `completed_at`.
    - **The shared second.** The second one step completes in and the next
      starts in is split at the opening line. A failing step keeps its
      last lines, and the next step keeps its first.
    - **What depends on steps.** Only failure attribution and a task's
      `step` use step attribution; rust-cache restores and saves are read
      by content.
14. **Names.** A record value that may be absent is a
    `Reading[T] = Reported[T] | NotReported`, discriminated by `standing`;
    "figure" is reserved for the quantity a comparison or the accuracy
    check names. A not-reported reason is a `NotReportedReason` StrEnum.
    `None` is kept for a value that does not apply (a job outside any
    concurrency group has no `queue_split`; a job that did not fail has no
    `failure`), never for one that applies but could not be read.
    A concurrency-group job's queue split is a `QueueSplit` with
    `lock_wait_seconds` and `runner_queue_seconds`.

## Implementation Approach

Ports and adapters, as in `build_measurement`: a transport port, a pure
copy reader and record builder, a pure comparison and a pure accuracy
evaluator, wired in `ci_timing/wiring.py`. `read_run(copy)` only composes
per-concern builders (`job_record`, `lanes_of`, `JobGraph.critical_path`,
`queue_split`, `rust_cache_of`, `qualify`, `attribute_failure`), each
taking its own narrow inputs and tested on its own; `test_reading.py`
checks the composition. Strict TDD: every change below starts with the
failing test named first in its phase.

Phases 1–6 deliver what PP-1043 and PP-1027 need: reading a run into a
complete record (bar failure attribution) and comparing arms under the
decision rule. Phases 7 and 8 complete failure attribution and the
accuracy check; the item is done only when phase 8's live check passes.
Each phase merges on its own with `mise run` green; because comparison
reads copies (decision 4), a phase that adds record fields leaves every
saved copy readable.

Test layout: `tests/unit/tasks/shared/ci_timing/test_<module>.py`, doubles
in `tests/unit/tasks/shared/ci_timing/doubles.py`, task-level tests as
classes in `tests/unit/tasks/test_measure.py`, fixtures under
`tests/unit/tasks/fixtures/ci-timing/`. Fixture logs are text excerpts
captured with `gh api --allow-escape-sequences`, trimmed to the lines a
test needs, with their capture command in the test module's docstring
(the `test_captured_run.py` convention), gzipped when over 64 KiB. Fixture
copies commit their JSON responses, `workflow.yml` and per-job log
excerpts as text; a `doubles.py` helper assembles `logs/attempt-<m>.zip`
and `copy.json` in `tmp_path`.

The phase-local test command is
`mise run test:unit:tasks -- --filter ci_timing` (plus `--filter
"<TaskClass>"` for task tests); the module directory name is part of each
test's pytest keywords. Every phase also runs
`mise run build-system:check` and, before merging, `mise run`. Each phase
that touches `tasks/README.md` first adds the `TestMeasureNamespaceDocs`
assertions for what it documents.

---

## Phase 1: Transport, saved copies and the fences

### Overview

Fetch a run attempt into a saved copy through a counted transport, and
fence the new tasks out of `check`, `default` and every workflow.
`measure:ci-run` exists, saves the copy, and prints the job list and the
request count.

### Changes Required

#### 1. Tests first

- `test_gh_api.py`
  - `GhApiTransport` runs
    `["gh", "api", "--allow-escape-sequences", "-H", "Accept: application/vnd.github+json", "repos/o/r/actions/runs/1/attempts/1"]`
    in bytes mode with `GH_TIMEOUT_SECONDS`, through an injected
    `subprocess.run` double, as `github_actions_cache` tests do.
  - A non-zero exit, a timeout and an `OSError` each become
    `ApiRequestError` naming the endpoint (and stderr where there is one).
    A missing `gh` names `mise install`. An authentication failure names
    `gh auth status`. A failed logs request names `--copies` as the way to
    read a preserved copy.
  - gh's `(HTTP 404)` stderr, captured from the pinned `gh`, becomes
    `ResourceNotFoundError`; a 500 and a timeout do not.
- `test_transport.py`
  - `CountingTransport.request_count` equals the requests the wrapped
    `RecordedTransport` received, for 0, 1 and several gets, including
    when the wrapped transport raises.
- `tests/unit/tasks/shared/test_files.py`: `atomic_write_bytes` writes
  bytes unchanged and leaves no partial file when the write raises.
- `test_workflow_commit.py`: `workflow_commit(attempt, job_logs)` is a pure
  function.
  - For a `pull_request` attempt it gives the merge commit, read from the
    first job that ran with an `actions/checkout` step. The line pair is
    the command line ending `log -1 --format=…%H…` and a 40-hex line,
    optionally quoted, captured from the pinned checkout action on ubuntu
    and macOS, whatever the `git` path.
  - With no such line pair, as in a run cancelled before any checkout, it
    gives `head_sha` with source `head commit (no merge commit in logs)`.
  - For a `push` attempt it gives `head_sha`.
- `test_run_copy.py`
  - `fetch_run_copy` against a `RecordedTransport` writes `attempt.json`,
    every jobs page up to the first short page, one logs zip per attempt
    that ran a job, `workflow/<commit>.yml`, and `copy.json` last, byte
    for byte.
  - A re-run attempt with a carried-over job saves the every-attempt
    listing (`jobs-all/`) and its origin attempt's zip, and each job reads
    its own log. A carried-over job with no origin, or several, gives a
    not-reported log with its reason (`test_carried_over.py` holds the
    origin rule).
  - A two-page jobs listing requests `page=1` then `page=2` and stops on
    the short page.
  - An attempt whose `status` is `in_progress` raises
    `RunNotCompletedError` and leaves no files.
  - A complete copy is not fetched again: 0 requests. A copy missing
    `copy.json` and `logs/attempt-1.zip` fetches only the zip and then
    writes the manifest. A transport that raises mid-file leaves no
    partial file.
  - The workflow is fetched at `workflow_commit`'s commit, and `copy.json`
    records it with source `merge commit`.
    - When that request raises `ResourceNotFoundError`, it is fetched at
      `head_sha`, with source `head commit (merge commit no longer
      served)`.
    - Any other `ApiRequestError` propagates.
    - A resumed fetch reads the source back from the saved file's name
      after the fallback was taken.
  - `RunCopy.open(dir)` on a copy that `missing_files` finds incomplete
    raises `IncompleteRunCopyError` naming the files and the remedy for
    its root. Without `copy.json`
    it names `copy.json`. A fetch over a `copy.json` that does not parse
    rewrites it; a fetch over one with `layout_version: 2` refuses with
    `UnreadableRunCopyError` and writes nothing. With `layout_version: 2`
    or an unknown manifest
    field, it raises `UnreadableRunCopyError`.
  - A copy under a `--copies` root other than the default is never
    written to, and an incomplete one is refused.
  - A job with `runner_name` `null` and one with `""` both count as not
    having run.
  - `RunCopy.job_log(job)` finds each job's entry in the zip of its
    `run_attempt` by its sanitised name. The fixture zip is built in the
    test and holds two matrix jobs whose names differ only in their
    parenthesised values, `<job>/system.txt` entries, a name containing
    `/`, and no entry for a skipped job. Each job gets exactly its own
    text, `system.txt` is never taken for a log, and the skipped job's log
    is absent rather than an error. The ordinal prefix breaks ties only.
  - `RunReference.parse` reads `49655686661` and `49655686661/4`, and
    refuses anything else with `InvalidRunReferenceError`.
  - `resolve_attempt(reference, …) -> RunAddress`:
    - an attempt in the reference is used as given
    - online without one, one `GET runs/{id}` gives `run_attempt`
    - offline or from a read-only root without one, the highest
      `attempt-<n>` with a `copy.json`, making no request,
      or `NoSavedCopyError` naming the run
- `test_imports.py`: only `ci_timing.wiring` imports `ci_timing.gh_api`;
  `ci_timing` imports from `build_measurement` only `timeline` and
  `record_model`; and it imports nothing from `tasks`
  outside `tasks.shared`.
- `tests/unit/tasks/test_mise.py`: add `measure:ci-run` to the vacuity
  set (later phases add `measure:compare-ci` and
  `measure:check-ci-accuracy`).
- `tests/unit/tasks/test_workflows.py`: new
  `test_no_workflow_reaches_a_ci_timing_task`, parametrised over every
  `.github/workflows/*.yml`. For each job it takes
  `mise_task_graph.tasks_reached_by(job)`, the transitive `depends`
  closure of its steps' `mise run` targets, and fails if any task there
  has an `invoke_body` among `CI_TIMING_TASK_BODIES` (`measure.ci_run`
  and, as later phases add them, `measure.compare_ci` and
  `measure.check_ci_accuracy`, imported in the test module), or a step's
  `run` text names `invoke measure.<name>` for one. Keying on the invoke
  target, as `test_mise.py` keys on the `run` string, catches a renamed or
  alias task. It adds a self-test that the check fails on a synthetic
  workflow reaching an alias of `measure:ci-run` through a dependent task,
  and a vacuity test that every body in `CI_TIMING_TASK_BODIES` is the
  `invoke_body` of a task in `mise.toml`.
- `TestCiRunTask` in `test_measure.py`, against a `RecordedTransport`
  injected through `ci_timing.wiring`:
  - The task saves the copy under
    `REPO_ROOT/.accelerator-measure/ci/<run>/attempt-<n>/`. It prints the
    attempt and each job's name and conclusion to stdout. It writes
    `API requests: 4` to stderr for `<run>/1`, and `API requests: 5` for a
    bare `<run>`.
  - A second invocation with `<run>/1` reports `API requests: 0`.
  - `--offline` with no copy exits 1 naming the run, making no request.
  - A transport failing on the third request exits 1 and still reports
    `API requests: 3`.
- `TestMeasureNamespaceDocs`: the README's measure section names
  `measure:ci-run`, `.accelerator-measure/ci/`, `--offline`, `--copies`,
  `copy.json` and the `gh` authentication the tool needs.

#### 2. Production code

**`tasks/shared/ci_timing/transport.py`**: `MediaType` (`JSON =
"application/vnd.github+json"`, `RAW = "application/vnd.github.raw"`),
the `ApiTransport` Protocol, and `CountingTransport` with
`request_count`.

**`tasks/shared/ci_timing/errors.py`**: `CiTimingRefusedError` and its
subclasses `ApiRequestError` (with `ResourceNotFoundError`),
`RunNotCompletedError`, `IncompleteRunCopyError`,
`UnreadableRunCopyError`, `NoSavedCopyError`,
`InvalidRunReferenceError` and `UnknownApiValueError` (later phases add theirs).

**`tasks/shared/files.py`**: `atomic_write_bytes(path, content: bytes)`.

**`tasks/shared/ci_timing/workflow_commit.py`**: `workflow_commit(attempt,
job_logs) -> WorkflowCommit(sha, source)`.

**`tasks/shared/ci_timing/gh_api.py`** (adapter):

```python
GH_TIMEOUT_SECONDS = 120


class GhApiTransport:
    def get(self, endpoint: str, accept: MediaType) -> bytes: ...
```

**`tasks/shared/ci_timing/run_reference.py`**: `RunReference(run_id,
attempt: int | None)` with `parse`, `RunAddress(repository, run_id,
attempt)`, and `resolve_attempt`.

**`tasks/shared/ci_timing/run_copy.py`**: `CopyManifest`,
`missing_files`, `fetch_run_copy(address, transport, directory)`, and
`RunCopy` (`open`, `attempt`, `jobs`, `workflow_text`, `job_log`), writing
with `atomic_write_bytes`.

**`tasks/shared/ci_timing/read_path.py`**: `CopySource(root, writable)`
and `record_for(repository, reference, transport, source, offline,
signatures) -> CiRunRecord`, the one read path (`resolve_attempt`, `fetch_run_copy` when
online and writable, `RunCopy.open`, `read_run`) that all three tasks
call, tested in `test_read_path.py` for the default root, a read-only
root, `--offline`, and a non-default repository appearing in every
requested endpoint and in `copy.json`. `tasks/measure.py` adds a `counted_refusals`
context manager that wraps the transport in `CountingTransport`, maps
`CiTimingRefusedError` to `Exit(code=1)` and writes the request count in
its `finally`; the three tasks share it.

**`tasks/shared/ci_timing/wiring.py`**: `live_transport()` returning a bare
`GhApiTransport()`, overridable in tests by `monkeypatch`.

**`tasks/shared/ci_timing/locations.py`**:
`CI_COPIES_ROOT = Path(MEASURE_SCRATCH_DIRNAME) / "ci"`.

**`tasks/measure.py`**: `@task(name="ci-run", positional=["run"])` taking
a run reference, with `offline`, `copies`, `record` and `repository`
(default `atomicinnovation/accelerator`) parameters, each with `help=`.
The task wraps the wired transport in `CountingTransport`, maps
`CiTimingRefusedError` to `Exit(code=1)`, and writes the request count to
stderr in a `finally`.

**`mise.toml`**: `[tasks."measure:ci-run"]` with a `description`
("Read a GitHub Actions run into a saved copy and a CI timing record
(network, gh auth)"), `depends = ["deps:install:python"]` and
`run = "invoke measure.ci-run"`, under a comment block in the style of
`:433-436` noting it is kept out of `check`, `default` and the workflows.

**`tasks/README.md`**: a "CI timing" subsection under "The measure
namespace" (`:676`) describing `measure:ci-run`, the copy layout and
manifest as PP-1029's contract (including that the concurrency queries
are part of it), request counting, and the `gh` authentication it needs.
It also notes that a `gh` pin bump must keep `--allow-escape-sequences`
and gh's `(HTTP 404)` stderr, re-capturing the 404 fixture.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter "ci_timing or CiRunTask or ci_timing_task or MeasureNamespaceDocs"`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] `mise exec -- gh --version` is the pinned `gh`, and
      `mise exec -- gh api --allow-escape-sequences
      repos/atomicinnovation/accelerator/actions/runs/49881498629/attempts/1/logs > /dev/null`
      succeeds.
- [x] `mise run measure:ci-run -- 49881498629` creates
      `.accelerator-measure/ci/49881498629/attempt-1/` with its manifest,
      lists 24 jobs and reports `API requests: 5`, or 6 when `copy.json`
      names the head-commit fallback.
- [x] Re-running it as `49881498629/1` reports `API requests: 0`; with
      `--offline` and the network off, likewise.
- [x] `mise run measure:ci-run -- 49856472226/2` saves one zip per attempt
      that ran one of its jobs, and every job that ran has a log.
- [x] `unzip -l` of the saved `logs/attempt-1.zip` matches
      `gh api --allow-escape-sequences
      repos/atomicinnovation/accelerator/actions/runs/49881498629/attempts/1/logs`
      byte for byte (`cmp`).

#### Implementation notes

- The pinned `gh` 2.89.0 has no `--allow-escape-sequences`, so the adapter
  and the first manual check run `gh api` without it (D2). The checks ran
  that way: the attempt-1 zip of 49881498629 is byte-identical (`cmp`)
  between the saved copy, `mise exec -- gh api …/logs` and `gh` 2.102.0.
- `measure:ci-run -- 49881498629` listed 24 jobs with `API requests: 5`
  (merge commit still served); `49881498629/1` and `--offline` (with
  `GH_TOKEN=bogus`, so any request would fail) reported `API requests: 0`.
- `--record` and `--signatures` arrive in phases 2 and 7, with what they
  write and read; `record_for` likewise (D7). `UnknownApiValueError` arrives
  in phase 2 with `JobConclusion` and `RunEvent`, the first code that
  raises it. `CopySource` lives in `copy_source.py`, and `RunCopy.open`
  takes the address and the source, so it can name the remedy for its
  root. The `measure:ci-run` description names the saved copy, not a
  record, until phase 2 builds one.
- **Re-runs, found while implementing and settled with the coordinator.**
  The plan assumed a carried-over job keeps its earlier `run_attempt`. It
  does not: GitHub lists it as a new job with the re-run's `run_attempt`,
  and its log is only in the earlier attempt's zip. Decision 5, Key
  Discoveries, the Phase 4 carried-over rule and Performance
  Considerations now follow the live shape (D10, D11). `measure:ci-run --
  49856472226/2` saved `jobs-all/page-1.json` and the attempt-1 and
  attempt-2 zips for 6 requests, and all 16 jobs that ran (14 carried
  over) have a log. Phase 2 moves `NotReportedReason` from
  `carried_over.py` into the record and maps `MissingJobLog` to
  `NotReported`.

---

## Phase 2: The record, per job and per task

### Overview

Build and write `CiRunRecord` v1 with every per-job and per-task value,
not-reported values with reasons, and offline-identical rebuilds.

### Changes Required

#### 1. Tests first

- `test_job_log.py`
  - `read_job_log` turns `﻿2026-12-16T19:13:00.5228489Z text` into a
    `StampedLine` whose `at` is seconds since the job's `started_at`,
    stripping the BOM, for lines with 7-digit fractions and none.
  - Step attribution per decision 13:
    - A fixture has a failing step, three skipped steps and two `Post`
      steps all sharing one second. The failing step keeps its `##[error]`
      and `! [rejected]` lines, and skipped steps receive none.
    - A second fixture has step N completing in the second step N+1 starts
      in, with N's last line, N+1's `##[group]Run` header, its first
      mise-prefixed `$` line and its `Cache Key:` line all in that second.
      The header and the lines after it go to N+1; N keeps its last line.
    - A step with no lines that ends in the same second is passed over.
    - A third fixture, captured from a prerelease job around its
      `actions/attest-build-provenance` step (a composite action whose
      inner steps print their own `##[group]Run` headers), has an inner
      header in the second the attest step completes and the next step
      starts. The inner header stays with the attest step: an opening
      line advances the walk only when its text matches the next step's
      `run` first line or `uses` from the workflow mapping.
- `test_cpu_count.py`
  - `logical CPUs (psutil): 3` after a stamp and a coloured
    `[host:cpu-counts]` prefix gives `Reported(3)`, and so does the shell
    form PP-1045 prints in jobs without the toolchain.
  - A log without the line gives
    `NotReported(NotReportedReason.NO_CPU_COUNT_LINE)`.
  - The line is matched with `ci_log_contract.LOGICAL_CPUS_LINE`, so a
    change to PP-1045's contract changes the reader with it.
- `test_third_party_crates.py`
  - `Compiling serde v1.0.219` counts; a git crate
    `(https://github.com/…#abc)` counts.
  - Workspace crates do not count, on ubuntu
    (`/home/runner/work/accelerator/accelerator/cli/corpus-cli`) and on
    macOS (`/Users/runner/work/accelerator/accelerator/cli/corpus-cli`).
  - A path crate inside the checkout but outside `cli/` counts, and so
    does a `cli-extra/` sibling.
  - The same crate and version compiled twice in a task counts once; in
    two tasks of a job, once per task.
  - A trimmed real excerpt of run 49881498629's ubuntu unit job gives 385
    and 243.
- `test_task_records.py`, from interleaved prefixed lines of two tasks:
  - each task's `Finished in`, read from `transcripts`' `TaskTranscript`
    (seconds and `ms`)
  - its outcome: `succeeded`, `failed` from `exited with status`, or
    `skipped` from `sources up-to-date, skipping`
  - its distinct third-party crate count
  - a task with no `Finished in` line records the duration as not
    reported
  - a task run in two steps of one job gives one `TaskRecord` per step
- `test_workflow.py`, one case per rule:
  - a plain job; a keyed job without `name`
  - a multi-key matrix (`<name> (<values joined by ", ">)`)
  - a `name` interpolating `${{ matrix.<k> }}`, rendered
  - an `include`-only matrix
  - a skipped matrix job listed unexpanded under its bare name (captured
    from run 49881498629's jobs for `smoke-runtime` and
    `check-measure-harness`)
  - a step mapped by `name`, by the first line of a multi-line `run`, and
    by `uses`
  - `Set up job`, `Complete job` and `Post <name>` mapped to
    GitHub-supplied steps with their command not reported
  - `on:` read as YAML `True`
  - an API job that maps to no workflow job raises `UnmappedJobError`
    naming it
- `test_record.py`: `CiRunRecord` round-trips through
  `record_text`/`parse_record`; a document with `schema_version: 2` raises
  `UnreadableCiRecordError` naming the file; key order matches a committed
  example document `tests/unit/tasks/fixtures/ci-timing/record-example.json`.
- `test_reading.py`, building a record from a fixture copy under
  `fixtures/ci-timing/copies/pull-request/`:
  - each job's name, OS (`macos`, `macos-intel` or `ubuntu`), runner
    labels, CPU count, queue time (`started_at - created_at`), execution
    time (`completed_at - started_at`) and conclusion
  - each step's name, execution time and command
  - the workflow commit and its `WorkflowCommitSource`, as `copy.json`
    records them
  - a job with a `timed_out` conclusion is read; an unknown conclusion
    raises `UnknownApiValueError`
  - a skipped job (no `runner_name`) records CPU count, queue and
    execution as not reported with `NotReportedReason.JOB_DID_NOT_RUN`
  - the CPU count of a job without the line is not reported with its
    reason (the run 49881498629 shape)
- `TestCiRunTask`
  - The record is written beside the copy.
  - An offline rebuild after deleting `record.json`, through a
    `RecordedTransport` with no recordings, gives byte-identical text, and
    the transport receives nothing.
  - `--copies <dir> --record <path>` reads a read-only copy and writes the
    record to `<path>`.
  - `--copies <dir>` without `--record` writes the record to
    `default_record_path`, under `.accelerator-measure/ci/`, and nothing
    into `<dir>`.
  - The summary names the record path.

#### 2. Production code

**`tasks/shared/ci_timing/record.py`**:

```python
class Reported[T](RecordModel):
    standing: Literal["reported"] = "reported"
    value: T


class NotReported(RecordModel):
    standing: Literal["not reported"] = "not reported"
    reason: NotReportedReason


type Reading[T] = Annotated[
    Reported[T] | NotReported, Field(discriminator="standing")
]


class StepRecord(RecordModel):
    name: str
    command: Reading[str]
    execution_seconds: Reading[float]


class TaskRecord(RecordModel):
    name: str
    step: str
    finished_in_seconds: Reading[float]
    outcome: TaskOutcome
    third_party_crates: int


class JobRecord(RecordModel):
    job_id: int
    name: str
    os: Reading[OperatingSystem]
    runner_labels: tuple[str, ...]
    cpu_count: Reading[int]
    queue_seconds: Reading[float]
    execution_seconds: Reading[float]
    conclusion: JobConclusion
    steps: tuple[StepRecord, ...]
    tasks: tuple[TaskRecord, ...]


class CiRunRecord(RecordModel):
    schema_version: Literal[1] = 1
    repository: str
    run_id: int
    attempt: int
    workflow_path: str
    workflow_commit: str
    workflow_commit_source: WorkflowCommitSource
    head_sha: str
    event: RunEvent
    created_at: datetime
    attempt_started_at: datetime
    conclusion: JobConclusion
    jobs: tuple[JobRecord, ...]
```

Later phases add `lanes`, `rust_cache`, `queue_split`, `failure`,
`critical_path`, `qualification` and `signatures` fields to the models in
the phase that tests them; each addition updates the example document.

Text, parse and atomic-write functions follow
`build_measurement/record.py:27-112`.

**`job_log.py`** (with `STEP_OPENING`), **`cpu_count.py`**,
**`third_party_crates.py`**, **`task_records.py`**: the parsers above,
reusing `ANSI_CSI`, `attributed_lines`, `transcripts` and `TaskOutcome`
from `timeline.py`. **`locations.py`** gains
`default_record_path(address)`.

**`workflow.py`**: parses `workflow.yml` with `yaml.safe_load` and maps
API job names to workflow jobs and API steps to workflow steps by the
rules its tests name.

**`reading.py`**: `read_run(copy: RunCopy) -> CiRunRecord`, composing
`job_record(api_job, job_lines, workflow_job)`.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter "ci_timing or CiRunTask"`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] For run 49881498629 the record's `test:unit:cli` and
      `test:unit:visualiser` third-party counts in `Run unit tests
      (ubuntu-latest)` are 385 and 243, and in `(macos-latest)` 393 and
      240.
- [x] Its `Run unit tests` and `Run integration tests` jobs carry CPU
      counts; every other job that ran has its CPU count not reported,
      with the reason.
- [x] A run of PP-1045's pull request carries a CPU count for every job
      that ran.
- [x] Job and step execution times agree with
      `gh api repos/atomicinnovation/accelerator/actions/runs/<id>/jobs`
      for three jobs chosen by hand.

#### Implementation notes

- **CPU counts in run 49881498629.** Only its `Run integration tests` jobs
  carry the line (ubuntu 4, macOS 3): at its merge commit `test-unit` had no
  `host:cpu-counts` step, so both `Run unit tests` jobs, like every other job
  that ran, record the count as not reported with "the job's log has no
  logical CPUs line". The second manual check is ticked on that reading.
- **PP-1045's pull-request run** does not exist yet (no PP-1045 pull
  request is open), so the third manual check is left unticked until it
  does; the reader takes both of PP-1045's forms (`test_cpu_count.py`).
- The record's crate counts for 49881498629 match every figure in the
  appendix's third-party table (385/243, 393/240, 260/166/42, 268/163/42,
  163, 166, 118, 78, 125); `Check cli`, `Run integration tests
  (ubuntu-latest)` and `Run E2E tests (macos-latest)` agree with
  `gh api …/runs/49881498629/jobs` job by job and step by step. Deleting
  `record.json` and rebuilding with `--offline` (and `GH_TOKEN=bogus`) gave
  byte-identical text with `API requests: 0`.
- **Fixtures.** Every rejected-push prerelease job of the appendix has one
  skipped step, not three, in the second its post steps share, so the
  failing-step fixture is job 137252798247 as it is. In every captured
  prerelease log the composite attest step's inner `##[group]Run` header
  falls in the step's first second, not its last; the "header in the second
  the next step starts" case reuses that excerpt with the attest and refresh
  steps' API times moved to that second. Log lines with no stamp (a
  multi-line `with:` value) continue the line before them (D19).
- `ApiJob` gains `labels`, `completed_at` and `steps` (`ApiStep`), and
  `RunAttempt` gains `conclusion`, `created_at` and `run_started_at`.
  `RunCopy.job_run` gives the job as it ran (itself, or its carried-over
  origin) with its log; `job_log` is built on it, and `job_record` takes
  that `JobRun` (or why there is none) in place of the job's lines (D18).
  `MissingJobLog` is gone:
  `log_source` gives `NotReported` with `NotReportedReason`, both now in
  `record.py`. `run_copy_for` is now private to `read_path.py` behind
  `record_for` (D12). `Workflow` also reads `on:` (YAML `True`) as
  `triggers`. `test_imports.py` lets `ci_timing` import the `tasks.shared`
  package itself, as `cpu_count.py` does to read the contract at call time.

---

## Phase 3: Lanes and test identities

### Overview

Record, for every `test:*` leaf a job ran, its test identities and count,
and the count its runner's summary reports as run.

### Changes Required

#### 1. Tests first

`test_runner_reports.py` has one fixture log per runner. Each fixture
holds a passing test, a skipped test and, where the runner retries, a
retried test:

- **pytest `-v`**:
  - `path::test[param] PASSED [ 12%]` and the xdist form
    `[gw0] [ 12%] PASSED path::test` are identities
  - `SKIPPED` lines are not identities
  - the summary `== 6448 passed, 3 skipped in … ==` gives 6448
- **nextest**:
  - `PASS [ 0.017s] (2413/8847) <binary> <test>` and `LEAK [ … ]` lines
    are identities
  - `TRY 2 PASS` after `TRY 1 FAIL` is one identity
  - `SKIP` lines are not identities
  - the summary `Summary [ 87.256s] 8847 tests run: 8847 passed, 2 skipped`
    gives 8847
- **`cargo test`**:
  - `test a::b ... ok` is an identity, its binary taken from the
    preceding `Running tests/x.rs (…)` line
  - `... ignored` is not an identity
  - the `test result: ok. 372 passed; 0 failed; 1 ignored;` lines sum
  - a fixture whose stderr `Running` line arrives after its first stdout
    test line names every test under its correct binary (decision 10)
- **TAP (`node --test`)**:
  - identities are the top-level `ok N - name` lines, and nested
    `# Subtest:` names joined with ` > `
  - entries whose diagnostic block says `type: 'suite'` are excluded, and
    so are `# SKIP` directives
  - the fixture is captured from a design-automation lane that uses
    `describe`, and its identities equal `# pass` plus `# fail`
- **Playwright `list`** and **Vitest `verbose`**:
  - fixtures are captured from PP-1045's pull-request CI log of
    `test:e2e:visualiser` and `test:unit:frontend`
  - identities are file and title path
  - a Playwright retry or `flaky` test is one identity
  - skipped tests are excluded
- **Failures**: every runner's failing per-test line is an identity too
  (pytest `FAILED`, nextest `FAIL [`, libtest `... FAILED`, TAP `not ok`,
  Playwright's and Vitest's failure lines), collapsed with its retries.
  The pytest, nextest, libtest and TAP fixtures each also have a summary
  that includes a failed test: the run count includes it (`1 failed, 6447
  passed` gives 6448), the failed test is among the identities, and
  `count == runner_reported_run`.
- **Pre-PP-1045 logs and format drift**:
  - a pre-PP-1045 `dot` or default-reporter log gives the count from the
    summary and the identities as not reported, with
    `NotReportedReason.REPORTER_NAMES_NO_PASSING_TESTS`
  - any lane whose summary and per-test lines disagree, in either
    direction, records identities as not reported, with
    `NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED`

`test_lanes.py`:

- `LANE_RUNNERS` maps every `test:*` leaf a `main.yml` step reaches to a
  runner format or to `SingleCheck(log_prefix)`, whose prefix defaults
  to the leaf. A test walks the mise task graph from
  each workflow step's `mise run` (as `tests/unit/tasks/mise_task_graph.py`
  does) and fails naming any leaf missing from the mapping.
- `test:unit:visualiser`, where the same names run in two passes:
  - the two passes give twice as many identities, distinguished by pass
  - with PP-1045's marker, the pass is the marker's feature set; the
    marker lines captured from PP-1045's pull-request run yield exactly
    `VISUALISER_PASSES`, in order
  - without the marker, passes split on `test result:` and take
    `dev-frontend` then the default set's label, so a test's identity
    matches across the PP-1045 boundary
- `test:integration:fixture-size` is one identity named
  `test:integration:fixture-size`, found through its
  `SingleCheck(log_prefix="build:cli:fixture-size")`, and recorded only
  when that prefix has a `Finished in` line.
- Every other `SingleCheck` leaf is one identity named by its leaf when
  its prefix has a `Finished in` line.
- A lane's record holds `identities`, `count` and `runner_reported_run`
  (a `Reading[int]`), with `count == len(identities)` when the identities
  are reported.

#### 2. Production code

**`runner_reports.py`**: one parser per `RunnerFormat` (`PYTEST_VERBOSE`,
`NEXTEST`, `LIBTEST`, `TAP`, `PLAYWRIGHT_LIST`, `VITEST_VERBOSE`). Each is
`(lines) -> RunnerReport(identities, runner_reported_run)`. `ci_timing`
owns its runner-output patterns, since CI lines carry stamps and mise
prefixes that the local parsers in `tasks/test/filters.py` and
`test_durations.py` do not.

**`lanes.py`**: `ExecutedTest(pass_label, name)`, `LaneRecord(leaf,
identities, count, runner_reported_run)`, `VISUALISER_PASSES`, `SingleCheck`, `LANE_RUNNERS`, and
`lanes_of(job_lines)`.

`JobRecord` gains `lanes: tuple[LaneRecord, ...]`.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] For a run of PP-1045's pull request, every lane's `count` equals its
      `runner_reported_run`
      (`jq '.jobs[].lanes[] | select(.count != .runner_reported_run.value)'`
      on its record prints nothing).
- [x] For run 49881498629, `test:unit:cli` on ubuntu counts 8847 and
      `test:unit:visualiser`'s identities split into two passes, labelled
      as PP-1045's run labels them.

#### Implementation notes

- **PP-1045's pull-request run** still does not exist (no PP-1045 pull
  request is open), so the first manual check is left unticked, and the
  Playwright `list` and Vitest `verbose` fixtures could not come from its
  log. They were captured locally instead: lane excerpts from
  `MISE_TASK_OUTPUT=prefix mise run` over the PP-1045 lanes (which also gave
  a real split-glyph Vitest line), and small `playwright test
  --reporter=list` and `vitest run --reporter=verbose` runs with the
  frontend's pinned versions for failures, retries and skips. Over that
  local capture every lane's count equals its runner's
  (`test:e2e:visualiser` 355, `test:unit:frontend` 2697,
  `test:unit:visualiser` 739 in two marked passes,
  `test:integration:visualiser` 146, `test:integration:dev` 26, both TAP
  lanes); with `count` a reading (D28) the check reads
  `select(.count.value != .runner_reported_run.value)`.
- **PP-1045's pull-request run, checked during phase 6.** Run 50676436259
  (PR #314, head `5198aa80`, attempt 2, which re-ran `Run unit tests
  (macos-latest)`) costs 7 requests. Every lane's count equals its runner's
  and every lane names as many tests as it counts: Vitest
  `test:unit:frontend` 2723 on both legs, Playwright `test:e2e:visualiser`
  355 on both, `test:e2e:visualiser:docker` 225, `test:unit:visualiser` 741
  (ubuntu, 372 `dev-frontend` + 369 `embed-dist`) and 739 (macOS, 371 +
  368), `test:integration:visualiser` 146, TAP 118 and 39, nextest 8847
  (ubuntu) and 8848 (macOS), pytest `test:unit:tasks` 6880. Every job that
  ran carries a CPU count (macOS 3, ubuntu 4), which ticks phase 2's open
  check too. The lane prefixes and runner lines keep their colour in CI;
  `attributed_lines` strips it, and the U+FFFD lines are read by their
  durations (D31). The first read named only 2721 of Vitest's 2723 tests:
  two titles hold a template literal's line breaks, so their duration ends
  a later line. The parser now joins such a title's lines (D63), pinned by
  `vitest-multi-line-title.txt` from that run's log.
- No design-automation suite uses `describe`, so the TAP fixture is
  `node --test --test-reporter=tap` over a small `describe` suite; the
  identities equal `# pass` plus `# fail` there.
- Run 49881498629's record: every lane's count equals its runner's; the
  `dot`-reporter Playwright lanes and the default-reporter Vitest lane give
  their counts with identities not reported (D29); `test:unit:cli` names
  8847 tests on ubuntu (8848 on macOS) and `test:unit:visualiser` 372 under
  `dev-frontend` and 369 under `embed-dist`. Reading it found a byte-order
  mark opening a line mid-log (D34) and a pytest line split by a test's own
  output (D35).
- The first `mise run` failed only on `test_rust_cache_workflow.py`'s
  cargo-call guard, which read `RunnerFormat.LIBTEST`'s value `"cargo test"`
  as a cargo call outside the helper; the value is now `"libtest"`.
- `LANE_RUNNERS` maps `test:unit:visualiser` to `LabelledLibtestPasses`, a
  third kind beside a runner format and `SingleCheck`, holding
  `VISUALISER_PASSES`. `ExecutedTest` and `LaneRecord` live in `record.py`
  (D36). `RunnerReport` holds the tests as names; `lanes.py` gives them
  their pass label. A lane whose runner printed no summary keeps the tests
  it named and records `runner_reported_run` as not reported with
  `NO_RUNNER_SUMMARY`.

---

## Phase 4: The job graph, critical paths and concurrency wait

### Overview

Derive critical paths and walls from the workflow file the run executed,
and split a concurrency-group job's queue into lock wait and runner queue.

### Changes Required

#### 1. Tests first

`test_job_graph.py` on hand-built graphs:

- a diamond `a → {b, c} → d` with known executions gives the longest
  path and its jobs; ties break by workflow order
- matrix jobs expand to every instance, and a needer waits on all
- a pull-request run: path to `CI passed`, its execution sum, and the
  wall from the attempt's start to `CI passed`'s `completed_at`
- a `main` run:
  - the path to `prerelease`, by execution time
  - the runner queue summed over the path's jobs
  - the lock wait summed over the path's jobs, reported apart from the
    runner queue, each job's share taken from its `QueueSplit`
  - the wall to gate completion (the latest `completed_at` of
    prerelease's needs, a carried-over need counting as complete at
    `run_started_at`)
  - the wall to the published prerelease: prerelease's `completed_at`
    when it succeeded, else not reported with
    `NotReportedReason.PRERELEASE_DID_NOT_SUCCEED`
- walls run from the run's `created_at` for attempt 1 and from the
  attempt's `run_started_at` for later attempts
- in a later attempt, a job carried over from an earlier attempt (it ran,
  and its `started_at` precedes its `created_at`; its `run_attempt` is the
  re-run's) is complete at `run_started_at` and adds no
  execution, queue or lock wait to the path; a fixture re-run whose
  carried-over job lies on attempt 1's longest path gives a path, and an
  execution sum no longer than the attempt's wall, over the re-run jobs
  only
- a re-run of only a failed prerelease, every need carried over, gives a
  gate wall of 0 from `run_started_at`, never a negative one; a re-run in
  which the path's target job was itself carried over reports the path
  and its walls as not reported with
  `NotReportedReason.TARGET_CARRIED_OVER`
- a run of a fixture workflow `experiment.yml` with no `CI passed` and no
  `prerelease`: the critical path ends at the job that completes last,
  derived from that file's `needs`

`test_concurrency_wait.py`:

- the run 48501144593 shape: job created 08:39:22, started 10:10:49;
  previous holder completed 10:05:46; another candidate completed
  07:00:00. Lock wait is 86.4 min and runner queue 5.05 min, summing to
  the 91.45-min queue.
- no holder in the window: lock wait 0, and all queue time is runner queue
- two candidates that both ran and completed inside the window: the later
  one is the holder
- holder `completed_at` exactly at `created_at` is excluded; exactly at
  `started_at` is included
- a skipped job and a job cancelled before it started, each completing
  inside the window, are not holders; nor is a job of the same workflow
  that does not declare the group
- a runs page with `total_count` 1,001 raises
  `HolderWindowTruncatedError`
- a holder in an earlier attempt of its run (seen through `filter=all`),
  a late-approved `release` job from a run created six days earlier, and
  a re-run of a run created 20 days earlier are found
- a candidate run still in progress, whose jobs are `queued` or `waiting`
  with null conclusions, contributes no holder and raises nothing
- `holder_lookup_requests(job, saved)` is staged:
  - with nothing saved, it gives the windowed runs endpoint whose
    `created` range runs from 30 days before the fixture job's
    `created_at` to its `started_at`, both written exactly as
    `%Y-%m-%dT%H:%M:%SZ` (no `+`, no fraction), with `event=push` and
    `branch=main`
  - after a full runs page, it gives the next page
  - after a short page, it gives each kept candidate run's
    `jobs?filter=all` page; a candidate updated before `created_at` is
    not fetched
  - once every page is saved, it gives nothing
- a skipped job declaring a group needs no lookup, so a pull-request copy
  has no `concurrency/` files
- `fetch_run_copy` for a run with a concurrency-group job that ran saves
  the pages under `concurrency/job-<job-id>/`, and a recorded transport
  counts each request
- `missing_files` names both a missing runs page and, when the runs page
  is present, one candidate's missing jobs page. So a copy saved before
  this phase, holding no `concurrency/` files, is refused offline rather
  than read as having no holder.

`test_reading.py`:
- the record of the pull-request fixture copy carries its critical path
- a `main` fixture copy carries its walls and the prerelease job's queue
  split
- an `experiment` fixture copy, whose `attempt.json` names
  `.github/workflows/experiment.yml`, is fetched at that path. Its record
  carries a `WorkflowCriticalPath` ending at the last job to complete, and
  the "no required-checks gate" reason.

#### 2. Production code

**`job_graph.py`**: `JobGraph.from_workflow(workflow, jobs)` with
`critical_path(to=…)` returning `CriticalPath(jobs, execution_seconds,
runner_queue_seconds, lock_wait_seconds)`, over the attempt's own jobs.
A job with no `QueueSplit` contributes its whole queue time as runner
queue. `critical_path_record(graph, attempt)` builds the record's kind,
each of which holds a `CriticalPath` and its kind's walls, so
`job_graph.py` stays free of walls.

**`concurrency_wait.py`**: `holder_lookup_requests`, `HOLDER_LOOKBACK =
timedelta(days=30)` (visible in each recorded `concurrency/` endpoint's
`created=` range), and
`queue_split(job, candidates) -> QueueSplit(holder_job_id,
lock_wait_seconds, runner_queue_seconds)` per decision 7.

**`run_copy.py`**: `missing_files` and the fetch iterate
`holder_lookup_requests` for each job that ran in a concurrency group.

`CiRunRecord` gains `critical_path: PullRequestCriticalPath |
MainCriticalPath | WorkflowCriticalPath` (discriminated by `kind`), and
`JobRecord` gains `queue_split: QueueSplit | None`.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] `mise run measure:ci-run -- 48501144593/1`, for the
      prerelease job:
      - the lock wait is within 5% of 86.4 min
      - the runner queue is within 5% of 5.05 min
      - their sum is within 5% of 91.5 min
      - the holder is job 149009682350
- [x] For three pull-request runs from the appendix, the wall to
      `CI passed` matches the appendix within 5%.
- [x] The `API requests` line for a fresh read of `48501144593/1`
      equals the number of files `copy.json` lists.

#### Implementation notes

- **Run 48501144593/1.** The prerelease job's split is lock wait 5184 s
  (86.4 min) and runner queue 303 s (5.05 min), summing to 91.45 min, with
  holder 149009682350. Its main path is `Run integration tests
  (macos-latest)` then `Create prerelease`; the gate wall is 35.25 min and
  the wall to the published prerelease 231.1 min, as the appendix gives. A
  fresh read made 28 requests and `copy.json` lists 28 files: 4 for the
  attempt, 1 windowed runs page and 23 candidate runs' jobs pages (most
  `main` runs were updated on 15 December when their approvals were
  cancelled).
- **Pull-request walls.** 49881498629 38.62 min, 49563456236 37.42 min and
  49756386066 20.98 min, against the appendix's 38.6, 37.4 and 21.0.
- **The "no required-checks gate" reason** is qualification's (decision 9,
  phase 5), so the `experiment` fixture's record carries its
  `WorkflowCriticalPath` here and phase 5 adds the reason.
- The first `mise run` failed only on the known vanishing-binary race in
  `test:integration:research`; the re-run exited 0.
- `RunAttempt` gains `head_branch` for the holder window. `Workflow` gives
  each job's `needs` and `concurrency_group`. `JobGraph.from_workflow` takes
  the queue splits by job id. Every kind holds its path as a reading, not
  reported when its target was carried over (D45); `NotReportedReason` gains
  `TARGET_DID_NOT_RUN` and `NO_JOB_RAN` (D47). `queue_split` is a reading
  (D43). The `main` fixture copy seeds its `concurrency/` files before the
  fetch, since their endpoints carry the window. The test zip archives are
  now stamped with a fixed time: two built in different seconds differed,
  failing a byte-for-byte test intermittently.
- **Mutation check, made in phase 5.** The tests for `TARGET_DID_NOT_RUN`
  and `NO_JOB_RAN` were written after their code, so each was seen red by
  breaking the code it covers, then restoring it. Dropping the `job.ran`
  guard in `_Walls.finished`, or naming another reason, fails
  `test_a_gate_that_never_ran_has_a_path_but_no_wall` on its wall
  assertion; letting `last_to_complete` take a job that did not run, or
  naming another reason, fails
  `test_another_workflow_in_which_no_job_ran_has_no_path` on its record
  assertion. Neither test needed strengthening.

---

## Phase 5: Rust cache and qualification

### Overview

Record every rust-cache restore and save, and whether the run qualifies
with every reason it does not.

### Changes Required

#### 1. Tests first

`test_rust_cache.py`, from real "Cache cargo build" excerpts:

- `Cache Key:` followed by the key on the next line, and
  `Restored from cache key "v0-rust-…-0a1b5451" full match: true.`, give
  the key and a full match
- `full match: false` and `No cache found.` give no full match
- a job with two restores records both
- the post step's `Cache up-to-date.` means not saved; its save lines (as
  captured from a saving job) mean saved
- a job with no cache step records the cache as not reported with
  `NotReportedReason.NO_CACHE_STEP`

`test_qualification.py` uses fixture records, and each case lists exactly
these reasons, each naming its job:

- a 5-CPU `macos` job
- a `macos` job that ran with no reported CPU count and nothing else
  wrong
- a red result
- a required job that did not complete, in cancelled and skipped variants
- all four at once
- a failing job that is not required: only the red result
- a skipped `macos` job and a `macos-intel` job on 4 CPUs: no CPU reason
- green, complete, every `macos` job that ran on 3 CPUs: qualifying
- a workflow without `CI passed`: "no required-checks gate"

#### 2. Production code

**`rust_cache.py`**: `RustCacheRestore(key, full_match)` and `saved:
bool` per job, as `Reading[RustCache]`.

**`qualification.py`**: `Qualification(qualifying: bool, reasons:
tuple[NonQualifyingReason, ...])`.

`JobRecord` gains `rust_cache`; `CiRunRecord` gains `qualification`.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] Run 49686152022's record lists the 5-CPU macOS job among its
      reasons; run 49722960117's lists the red result.
- [x] Run 49881498629's unit jobs restore keys ending `0a1b5451` and
      `b9c20090` with a full match; 49756386066's end `575ec737` and
      `0ee202c6`.

#### Implementation notes

- **Qualification of the two runs.** 49686152022 (green) lists `Run
  integration tests (macos-latest)` on a runner without 3 CPUs, and its
  macOS unit and E2E jobs with no reported CPU count (made before PP-1045);
  49722960117 lists the red result and the same two CPU-count reasons. Both
  fetched for 5 requests each.
- **Cache keys.** The keys ending `0a1b5451` and `575ec737` are the unit
  jobs' (and most others'); `b9c20090` and `0ee202c6` are the integration
  jobs', as the appendix's prose has it. Every one restored with a full
  match and was not saved again.
- **Saving.** rust-cache prints no line when a save succeeds: its post step
  prints `... Saving cache ...` and the upload's progress, and GitHub's
  refusal prints `Failed to save: Unable to reserve cache …` (every saving
  job of 48501144593 but its macOS unit job, which saved the stale `main`
  entries on 10 December). A refused save is recorded as not saved (D49).
- **Fixtures.** `No cache found.` is captured from run 50196028545, PR
  #306's first run, whose new key prefix matched no entry. No job runs two
  rust-cache steps, so the two-restores case joins two captured excerpts.
  The pull-request fixture copy's unit and integration logs gain their real
  `Cache Key:`, `Restored from` and `Cache up-to-date.` lines.
- The first `mise run` failed only on the known vanishing-binary race in
  `test:integration:research`; the re-run exited 0.
- `RustCache`, `RustCacheRestore`, `Qualification` and `NonQualifyingReason`
  live in `record.py` with the other record models (D36); `rust_cache.py`
  and `qualification.py` hold the rules. `REQUIRED_CHECKS_GATE` moved from
  `job_graph.py` to `workflow.py`, which both it and qualification read.
  `JobRecord` gains `ran` and `completed`, read from the record itself
  (D54).

---

## Phase 6: Comparison and the decision rule

### Overview

`measure:compare-ci` compares arms within a stratum and applies the
decision rule. After this phase PP-1043 and PP-1027 can proceed, reading
copies, but they commit no record, comparison document or copy until
phase 8 merges and the version-1 shapes are final (decision 4).

### Changes Required

#### 1. Tests first

`test_comparison.py`, using a record builder in `doubles.py` that sets
only the figures a test names:

- **Stratum selection**:
  - a 5-CPU `macos` job, an incomplete job and a job with no reported CPU
    count are each left out, with run and reason
  - a critical path with a 5-CPU `macos` job on it is left out
  - a critical path whose ubuntu job ran on 4 CPUs and whose `macos` jobs
    ran on 3 CPUs is admitted in a `macos`/3 stratum
- **Spreads**: each job's, task's (job + task name, plus the step when the
  task ran in more than one step) and lane's median, minimum and maximum
  of execution time, third-party crate count and test count
- **accepted** with a job, a task and the critical path as the figure
  under test
- **within noise**, including a candidate median equal to the baseline's
  minimum
- **rejected**, each naming its cause:
  - a job median above the baseline maximum
  - a task timing rise of more than 5%
  - a crate-count rise from zero
  - a fallen lane count
  - a lane absent from the candidate
  - a critical path above the baseline maximum
- **not regressions**:
  - a task rise of exactly 5%, with values not exactly representable in
    binary (10.20 s to 10.71 s)
  - a job median or critical path equal to the baseline maximum
  - a candidate lowest lane count equal to the baseline's lowest
- **lane counts per run**: a lane is a leaf on one OS, so a run's count
  for it is the sum over that run's admitted jobs of that OS. A lane moved
  from one job to another in the candidate is not a fall, and a lane
  present in only one leg of a matrix is not absent from the others.
- **lane absence**: an admitted candidate run in which no admitted job of
  the lane's OS ran the lane contributes a count of 0, so absence is a
  fall. A lane is judged when both arms have at least 5 runs that admit a
  job of its OS, and that check precedes the fall.
- **lanes that did not finish**: in a job where mise reported a failing
  task, a lane with no runner summary, or no lines at all, did not finish
  (`NotReportedReason.LANE_DID_NOT_FINISH`); that run gives no value for
  the lane rather than a low one or a 0. A candidate run where one lane
  failed and a sibling lane was cut short is not rejected for the
  sibling.
- **failing candidate runs**: a candidate arm that contains any run in
  which a task failed is never accepted, so leaving a cut-short lane out
  cannot hide a failure. The verdict is rejected, naming the failing
  task and run; the test covers an arm of 5 runs whose only blemish is
  one failed task, with every figure otherwise improved.
- a task under test that would be accepted while another task rises by
  more than 5%: rejected, naming that task
- **too few runs**:
  - an arm of 4 counted runs, including one that shows a regression
  - an arm of 5 supplied runs, one of whose figure-under-test jobs ran on
    5 CPUs, so 4 are counted, with that run listed as left out
  - the same with `--qualifying-only` and one non-qualifying run
- a figure with fewer than 5 values in either arm is reported as not
  judged
- `--qualifying-only` lists every non-qualifying run as left out
- arms mixing pull-request and `main` critical paths raise
  `IncomparableCriticalPathsError`
- `FigureUnderTest.parse` splits on the first `:`, then on the first
  `#` (an optional step), then on the last `/`:
  `task:Run unit tests (ubuntu-latest)/test:unit:cli` and
  `task:<job>/<task>#<step>`. A bare task figure for a task that ran in
  more than one step raises `AmbiguousFigureError` listing the
  step-qualified forms. An unknown figure raises `UnknownFigureError`
  listing the figures present in the stratum. Figures are spelt the same
  way in the report, the JSON and these errors.
  `critical-path` with `--os ubuntu` raises `CriticalPathStratumError`.

`TestCompareCiTask`:

- parses repeated `--baseline`/`--candidate` run references, `--os`,
  `--cpus`, `--figure`, `--qualifying-only`, `--offline`, `--copies` and
  `--json`
- rebuilds each record from its copy, fetching missing copies through the
  recorded transport unless `--offline`
- prints the report ending with `Verdict: <verdict>`, or with `--json`
  the `ArmComparison` document, then `API requests: <n>`
- names each arm's resolved `<run-id>/<attempt>` references in the
  report and the JSON
- exits 0 on every verdict, and 1 on an unknown figure, mixed critical
  paths, a missing copy under `--offline`, `--os macos` without
  `--cpus`, and `--os ubuntu --cpus 3`
- `--json` output round-trips through `ArmComparison`, carries
  `schema_version: 1`, and matches the key order of a committed example
  `tests/unit/tasks/fixtures/ci-timing/comparison-example.json`

`TestMeasureNamespaceDocs`: the README names `measure:compare-ci`, the
run-reference form, the stratum and figure syntax, `--json`, and that
verdicts exit 0.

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

`ArmComparison` (a `RecordModel` with `schema_version: Literal[1] = 1`)
holds each arm's resolved run references, the per-figure spreads,
`left_out`, `regressions`, `not_judged` and `verdict`. Values enter the
decision rule as `Fraction(str(value))`. `comparison.py` owns
`exact_spread(values) -> ExactSpread` over fractions (its median does not
pass through `measurement.median`, which returns floats); both the
decision rule and the displayed spread come from it, converted to float
only when printed. So an exact 5% rise between the decimals a log printed
is not a regression, and the report never disagrees with the verdict.

**`comparison_report.py`** (in `ci_timing`): the printed report.

**`tasks/measure.py`**, **`mise.toml`**: `measure:compare-ci` with a
`description`; add it to the mise vacuity set and `CI_TIMING_TASK_BODIES`.
**`tasks/README.md`**: document it.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter "ci_timing or CompareCiTask or MeasureNamespaceDocs"`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] Read the 8 macOS-3-CPU pull-request runs from the appendix and the
      four 5-CPU integration jobs' runs: 49686152022 and 49756386066 at
      attempt 1, 49655686661 at attempt 4, and 49856472226 at attempt 2.
      Then run `measure:compare-ci` with the 3-CPU runs as both arms and
      `--os macos --cpus 3 --figure "job:Run integration tests
      (macos-latest)"`. It gives `Verdict: within noise`, and when the
      5-CPU runs are passed in, it lists their integration jobs as left
      out.
- [x] The report's macOS 3-CPU integration median matches the
      appendix's 30.7 min within 5%.

#### Implementation notes

- **The 3-CPU runs as both arms.** Read at their latest attempts (36
  requests cold), the integration job's median is 1839.5 s (30.66 min)
  against the appendix's 30.7, with minimum 1594 s and maximum 2166 s over
  8 runs; the critical path's median is 1843.5 s. With all 8 runs in both
  arms the verdict is `rejected`, not `within noise`: run 49722960117 is the
  red run, and its `test:unit:cli` (macOS unit job) and
  `deps:install:playwright` (ubuntu E2E job) failed, which the failing
  candidate runs rule never accepts (D57). The manual check predates that
  rule. With 49722960117 left out of both arms, the same comparison gives
  `Verdict: within noise` with no regression and nothing not judged, and
  with the four 5-CPU runs added (49686152022/1, 49756386066/1,
  49655686661/4, 49856472226/2) it lists each of their integration jobs as
  left out, "the job ran off the stratum's CPU count", in both arms, plus
  the critical paths of 49655686661/4 and 49856472226/2 (through the 5-CPU
  integration job) and of 49686152022/1 (through its macOS unit job with no
  reported CPU count). Every macOS unit and E2E job of the 3-CPU runs is
  left out as having no reported CPU count (they ran before PP-1045), and
  every skipped push-only macOS job as not completed.
- **Figures.** Beside the figures under test (`job:`, `task:`,
  `critical-path`), a task's third-party crates are `crates:<job>/<task>`
  and a lane's count is `lane:<leaf>`, so every spread, regression and
  not-judged entry names one figure (D61). Figures sort by spelling.
- **Stratum.** `Stratum.cpus` is `int | None`: only a `macos` stratum has a
  CPU count (D55). `Stratum.parse` refuses a missing `--os`, an unknown OS,
  `--os macos` without `--cpus`, `--cpus` with any other OS, and a CPU
  count that is not a positive integer, all as `InvalidStratumError`.
- **Lanes cut short.** `lanes_of` now records a lane with no runner summary
  in a job where mise reported a failing task as
  `LANE_DID_NOT_FINISH`, count and run count alike; the comparison also
  gives no value for a lane a failing job has no lines for (D56).
- The report module's entry point is `arm_comparison_report`, since
  `tasks/measure.py` already imports `build_measurement`'s
  `comparison_report`. `--signatures` is left to phase 7, with what it
  reads, as `measure:ci-run` left it. A missing `--figure` exits 1 naming
  the accepted forms.
- The first `mise run` failed only on `test:integration:evals`, whose
  `cli/target/debug/accelerator-work` vanished mid-run (the known
  vanishing-binary race, here in a fourth lane); the re-run exited 0.
- **Re-run after the PR #319 review (2026-12-21, offline, 0 requests).**
  The same 8 3-CPU runs as both arms are now refused, naming all 8
  attempts (D93), so the identical-arms `within noise` check cannot be
  made; the 7 green runs are too few to split into two 5-run arms. With
  the 8 3-CPU runs as the baseline and the four 5-CPU runs as the
  candidate, the integration job's baseline is unchanged: median 1839.5 s
  (30.66 min, within 5% of the appendix's 30.7), minimum 1594 s, maximum
  2166 s, 8 runs. Each 5-CPU integration job is listed as left out, "the
  job ran off the stratum's CPU count", now with each of the 14 lanes it
  ran too (D86), 56 lane entries in all, where before those lanes gave no
  value silently. 49722960117/1's critical path is now not reported, "a
  job on the path did not succeed" (D88), so the baseline path is 1835 s
  over 7 runs, not 1843.5 s over 8. Each `host:cpu-counts` and
  `deps:install:python` task without a `Finished in` line is listed as
  left out with that reason (D87). The verdict is `too few runs`, the
  candidate having no 3-CPU integration value. With the 7 green 3-CPU
  runs and the 5-CPU runs as the baseline and 49722960117/1 alone as the
  candidate, its failed tasks are listed and the verdict is `too few
  runs` (D58). The offline accuracy check stayed 140/140 `ok`, line for
  line, after every fix.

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
  (`tasks_mise_reported_failing`). Within a lane task, the failing test is
  named from its runner's failure signal:
  - nextest `FAIL [`
  - libtest `---- name stdout ----`
  - pytest `FAILED path::test`
  - TAP `not ok`
  - Playwright's numbered failure header
  - Vitest `FAIL file > name`
- a `Finalise prerelease` failure with
  `! [rejected] HEAD -> main (fetch first)` in the same second as the
  skipped and `Post` steps that follow matches `rejected-push`
- failures of `deny:check`, `test:integration:deny` and
  `docs:audit:check` each match `time-driven-policy-check` and name the
  task
- a failure no signature matches is `Unmatched` with its `##[error]`
  lines and the 10 lines of the failing step before the first of them
- a signature added only to a signatures file passed to the reader
  matches a fixture failure; when two match, the first in the file wins
- a signature matches only when every field it declares holds
- the record names the signatures file and its SHA-256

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
Unmatched)`. `JobRecord` gains `failure: FailureAttribution | None`;
`CiRunRecord` gains `signatures: SignaturesSource(path, sha256)`.
`measure:ci-run` and `measure:compare-ci` gain `--signatures <path>`,
defaulting to the committed file.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] Each of the 7 November prerelease failures (44266399827,
      44268972172, 44280774763, 44494655048, 45032281846, 45080367948,
      45086967982), read at the attempt that failed, records its failure
      at `Finalise prerelease` with `rejected-push`.

#### Implementation notes

- **The seven rejected pushes.** Each failed at attempt 1, and each record's
  `Create prerelease` job has the failure `Finalise prerelease`,
  `prerelease:finalise`, `rejected-push` (20 to 32 requests a run cold,
  mostly the release holder lookups; one transient `HTTP 502` resumed on
  re-run). An offline rebuild of 45032281846/1 writes the same bytes with
  `API requests: 0`. Run 49722960117 records its macOS unit job's failing
  test as the nextest test that failed every try, not the flaky one before
  it.
- **The pattern.** git pads the status column, so the plan's
  `! \[rejected\] HEAD -> main` never matches a real rejection; the
  committed pattern allows the padding (D67).
- **Fixtures.** The policy-check fixtures are real failures: `deny:check` in
  job 147951220206 (new advisories), `test:integration:deny` in job
  129161486043 and `docs:audit:check` in job 145695868257 (advisory ignores
  past their review-by date). The runner failure signals are read from the
  runner-report fixtures phase 3 captured, which each hold a failing test,
  plus run 49722960117's nextest output.
- **Shapes.** `JobRecord.failure` is `Reading[FailureAttribution] | None`
  and `FailureAttribution.test` is `Reading[str] | None` (D70);
  `record_for` and `read_run` take the loaded `Signatures`, which
  `measure:ci-run` and `measure:compare-ci` load from `--signatures` or the
  committed file, refusing an unreadable file with exit 1.

---

## Phase 8: The accuracy check

### Overview

Map every appendix figure to a tool output or an allowed reason, and
check the reference runs against it. The item is done when the live check
passes.

### Changes Required

#### 1. Tests first

`test_reference_figures.py`:

- the appendix section is located by its `## Appendix: Reference runs`
  heading, not by line numbers, and its tokens include `385`, `243`,
  `88.8` and the cache-key fragment `0a1b5451`, so the guard cannot pass
  on an empty or misplaced section
- every entry has a unique `id`, a run reference with its attempt, an
  `appendix` quote found verbatim in the appendix section, and either an `output` (a known `OutputSelector`)
  with `expected` and `tolerance`, or a `left_out` allowance
- the allowances are exactly `batched-column`,
  `not-batched-median`, `prerelease-race-window`,
  `release-upload-within-step` and `window-figure`
- every figure token of the appendix section, in table cells and bullets,
  is claimed by exactly one entry's `cell` or `bullet` plus `index`, or is
  in `NOT_FIGURES` (decision 12), and every entry's `cell` or `bullet`
  plus `index` resolves to a token; the multi-figure cells `385 / 243`,
  `260 / 166 / 42`, `163 and 166` and the 3-CPU job list are claimed
  figure by figure
- an entry whose selector is unknown fails at `load_reference_figures`

`test_accuracy.py`, with records built in `doubles.py`:

- outputs: a record value, a `median` or `sum` of record values, and a
  `range` (minimum and maximum), each converted to the appendix's unit by
  its selector
- tolerances, measured against the expected value in exact arithmetic
  (`Fraction(str(value))`, unit conversions included):
  - durations at 4.9%, 5.0% and 5.1% above and below expected (the first
    two pass)
  - a range whose minimum passes and maximum fails
  - counts, CPU counts, a cache key differing in one character, and a
    full match `false` against an expected `true` (exact)
- a missed figure, an unmapped figure, and a left-out figure with an
  unknown allowance each fail the check, named in the report
- figures of runs whose copies are absent and cannot be fetched are
  reported as unreadable and fail the check

`TestCheckCiAccuracyTask`:

- runs with a recorded transport and fixture copies
- prints one status-led line per figure, a closing tally, and the failing
  entries again with expected and actual values, then `API requests: <n>`
- exits 1 on any failure
- `--offline --copies <dir>` reads preserved copies with no request

`TestMeasureNamespaceDocs`: the README names `measure:check-ci-accuracy`,
its log-expiry deadline, and reading PP-1029's copies with `--copies`.

#### 2. Production code

**`tasks/shared/ci_timing/reference_figures.toml`**: one entry per
appendix figure. An entry names a run reference, then a selector, for
example:

```toml
[[figure]]
id = "pr-wall-49538319951"
run = "49538319951/1"
appendix = "| 49538319951 | 88.8 | yes |"
cell = { table = "pull-request-runs", row = "49538319951", column = "Wall to `CI passed` (min)", index = 0 }
output = { selector = "critical-path.wall-to-ci-passed.minutes" }
expected = 88.8
tolerance = "duration"

[[figure]]
id = "pr-batched-49538319951"
run = "49538319951/1"
appendix = "| 49538319951 | 88.8 | yes |"
cell = { table = "pull-request-runs", row = "49538319951", column = "Batched", index = 0 }
left_out = "batched-column"
```

The entries cover:

- the ten pull-request walls and their 48.5 median
- jobs before `CI passed` (15, 3 on macOS)
- the twelve macOS integration jobs' CPU counts, minutes and both medians
- the `test:integration:release-guard` ranges by OS and CPU count
- every crate count in the full-match table, and the four cache keys with
  full match
- the eight prereleases' gate, execution, `Prepare prerelease`,
  `Finalise prerelease` and total, and the four medians
- the 86.4-min lock wait and 5.05-min runner queue on 48501144593, with
  their sum against 91.5
- the cli cross-compile tasks' 92.2-min sum in job 153044823550
- the 7 rejected-push attributions

Left out, with allowances:

- the Batched column and the 37.1 not-batched median
- the race window's 29 runs and ~96 median
- the 8.6-min `gh release` upload
- the window figures

**`accuracy.py`**: `OutputSelector`, `ReferenceFigure`,
`load_reference_figures(path)`, `evaluate(figures, records) ->
AccuracyReport`, and `FigureStatus` (`ok`, `MISS`, `UNMAPPED`,
`UNALLOWED`, `UNREADABLE`).

**`tasks/measure.py`**, **`mise.toml`**: `measure:check-ci-accuracy`,
with a `description`, reading each reference run attempt through the same
read path as `measure:ci-run` and printing the report. Add it to the
vacuity sets. **`tasks/README.md`**: document the check.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks -- --filter "ci_timing or CheckCiAccuracyTask or MeasureNamespaceDocs"`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] `mise run measure:check-ci-accuracy` exits 0 against the live
      reference runs, and a cold check's `API requests` line is at most
      500 plus, for each run read provisionally, its per-job log requests
      and holder lookups (D82). The cold check made 599 requests and judged
      139 of 140 figures `ok`, the last `UNREADABLE` on an HTTP 502 (see
      Implementation notes); the follow-up live read made 20 and judged
      140 `ok`. The bound is 500 + 144 + 130 = 774, and 599 is within it.
- [x] Re-run with `--offline`: exits 0 with `API requests: 0`.
- [x] Every work-item acceptance criterion is ticked against the record,
      comparison and accuracy outputs above.

#### Implementation notes

- **The live check before D81.** A cold live check (default copies root
  emptied first) made 320 requests and judged 140 figures: 104 `ok`, no
  `MISS`, `UNMAPPED` or `UNALLOWED`, and 36 `UNREADABLE`: the figures of
  six prereleases, 49681181761, 48971018390, 48438126905, 48289911300,
  47709790479 and 47553420469, each `waiting` on its `Approve release`
  job's environment approval and so refused (`RunNotCompletedError`,
  decision 5). The user decided on 2026-12-20 to read such runs (D81).
- **The live check after D81.** A cold live check made 599 requests and
  judged 139 of 140 figures `ok`; the one left, `race-rejected-pushes`,
  was `UNREADABLE` because GitHub answered run 41650796281's every-attempt
  listing with HTTP 502. A live re-run fetched only what that copy lacked
  and refreshed the six provisional copies, making 20 requests: 140 `ok`,
  exit 0. The offline re-run made no request: 140 `ok`, exit 0. The six
  prereleases' rows are within 5%, and the cross-compile of job
  153044823550 measures 92.15 min.
- **The request bound (D82).** Recounted offline from the saved copies,
  one saved file to a request: the cold check saved 598 files and made
  one failed request, the 502, so 599. The 21 completed run attempts
  account for 307 of them (306 saved, of which 218 are holder lookups,
  plus the 502). The six provisional copies account for 292: 18 for their
  attempts, jobs pages and workflow files, 144 job logs (24 jobs ran in
  each) and 130 holder lookups. The bound is therefore 500 + 144 + 130 =
  774, and 599 is within it; the requests it leaves to the 500, 307 + 18
  = 325, are within that too. The follow-up's 20 are the 8 holder lookups
  of 44266399827 the 502 cut short and, for each provisional copy, its
  attempt and jobs page again (12). The six runs complete when GitHub
  fails their pending approvals, 30 days after each began waiting:
  between 4 and 15 January 2027. A cold check after that reads each with
  one logs zip instead of its job logs: the 314 files the completed
  copies now hold, 6 × 4 for the six, and their 130 holder lookups, about
  468 requests, under 500.
- **Measured against the appendix.** Pull-request walls 20.98 to 88.83 min
  (median 48.46); 15 jobs before `CI passed`, 3 on macOS, in each of the
  ten; macOS integration medians 30.66 min on 3 CPUs and 12.05 on 5;
  release-guard ubuntu 885.12 to 1243.73 s, macOS 3-CPU 1452.24 to
  1972.12 s, 5-CPU 592.01 to 678.81 s; all 30 crate counts and the four
  cache keys exactly, every restore a full match; 48501144593's and
  48501100598's prerelease rows within 5%; 91.45 min of lock wait and
  runner queue; the seven rejected pushes.
- **The cross-compile.** No mise task times it, so task records gain the
  cargo builds each task ran, timed by cargo's `Finished` line, with the
  workspace crates each compiled (D77). In job 153044823550, read from its
  job log, the four builds compiling the `accelerator` crate sum to 92.15
  min; in 48501100598's, 71.07 min.
- **Shapes.** A claim names a passage or a cell's row and column, and the
  appendix is scanned in paragraphs as well as bullets and cells (D73). The
  report lines are `<status> <id>: expected <e>, measured <m>`, a left-out
  figure's `left out (<allowance>)`, an unreadable one's refusal; a range is
  shown `<min> to <max>`. The check exits 1 with no message, so `API
  requests` stays the last line.

---

## Testing Strategy

### Unit Tests

- Pure parsers on trimmed real log excerpts, one fixture per runner
  format and per signature.
- Record building from fixture copies in the saved-copy layout, so the
  offline reader is the unit under test.
- Request counting asserted at `RecordedTransport`; offline paths proven
  with a transport that has no recordings.
- Decision-rule boundaries: exactly 5% on decimal values, a median equal
  to the baseline minimum or maximum, a rise from zero, 4 against 5
  counted runs.
- Fences: `check`, `default` and every workflow, through the task graph.

### Integration Tests

- None in CI: the tool reads the network and is fenced from CI. The live
  checks are the manual criteria of phases 1–8, ending with the accuracy
  check.

### Manual Testing Steps

1. `mise run measure:ci-run -- 49881498629`, then again with `--offline`
   and the network off; diff the two `record.json`s.
2. `mise run measure:ci-run -- 48501144593/1`; read the prerelease
   job's queue split.
3. `mise run measure:compare-ci` over the appendix's macOS integration
   runs.
4. `mise run measure:check-ci-accuracy`.

## Performance Considerations

- A run attempt costs 2 + (attempts that ran its jobs) + 1 workflow
  file requests, plus the every-attempt jobs listing when a job was
  carried over, one more for a bare reference and one more for the
  head-commit fallback, plus, per holder lookup, about 30
  days of `main` push runs (a few pages) and the `filter=all` jobs pages
  of each kept candidate run. The accuracy check reads about 35 run attempts, 15 of
  them `main` runs with one to three lookups each: roughly 175 requests
  for the attempts and up to about 250 for the lookups, so under 500,
  inside the 1,000 an hour budget. A cold check is run once; re-runs read
  the copies for free.
- A run read provisionally (D81) costs a request per job that ran instead
  of one logs zip, and an online re-read fetches its attempt and jobs
  page again. So the bound on a cold check is 500 for what a completed
  run would cost plus, for each run read provisionally, its per-job log
  requests and holder lookups (D82).
- The logs zip for a pull-request run is about 1.2 MB; logs are read job
  by job from the zip without extracting it.

## Migration Notes

- None. The CI record is a new schema; `MeasuredBuild` v1 is untouched.
- PP-1029 should adopt the saved-copy layout and manifest of decision 5.

## References

- Work item: `meta/work/PP-1020-build-the-ci-timing-tool.md`
- Codebase research: `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- Reference runs appendix:
  `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md:1015-1124`
- PP-1045: `meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`
- Parsers: `tasks/shared/build_measurement/timeline.py`,
  `tasks/shared/build_measurement/test_durations.py`
- Record patterns: `tasks/shared/build_measurement/record.py`,
  `record_model.py`, `errors.py`
- `gh` adapter precedent: `tasks/shared/github_actions_cache.py:23-47`
- Fences: `tests/unit/tasks/test_mise.py:243-301`,
  `tests/unit/tasks/test_workflows.py:719-741`,
  `tests/unit/tasks/mise_task_graph.py`
- Task template: `tasks/measure.py:3775-3811`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Count every request at one transport wrapper

- **Decided in**: plan
- **Status**: active
- **Alternatives**: count inside the `gh` adapter; parse `GH_DEBUG=api`
- **Why**: tests that inject a fake transport still exercise the real
  counting, and a request that fails is counted too.
- **Cost**: a request `gh` makes internally (the logs blob redirect) is not
  counted.
- **Enforced at**:
  - `tasks/shared/ci_timing/transport.py` — `class CountingTransport:`
  - `tasks/measure.py` — `transport = CountingTransport(ci_timing_wiring.live_transport())`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_transport.py::test_a_request_that_fails_is_still_counted`,
  `tests/unit/tasks/test_measure.py::TestCiRunTask::test_a_failed_request_exits_one_still_reporting_the_count`

### D2: Call `gh api` without `--allow-escape-sequences`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - pass `--allow-escape-sequences`, as the plan chose
  - bump the `gh` pin to a version that has the flag
- **Why**: the pinned `gh` 2.89.0 has no such flag (`unknown flag`), so the
  plan's argv fails under mise. The flag only matters for a text response
  holding escape sequences, and no request the tool makes returns one: the
  logs zip is written to a pipe unchanged by 2.89.0 and by 2.102.0 alike
  (`cmp` byte-identical).
- **Cost**: a later `gh` that also refuses binary output with escapes would
  need the flag; the README names this check for a pin bump.
- **Enforced at**: `tasks/shared/ci_timing/gh_api.py` —
  `["gh", "api", "-H", f"Accept: {accept}", endpoint],`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_gh_api.py::test_a_get_runs_gh_api_in_bytes_mode_with_the_accept_header`

### D3: Save raw responses as a copy, with its manifest written last

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep only a derived record; write the manifest first
- **Why**: the copy is the only input to every record (decision 4), and a
  manifest that exists vouches for every file it lists.
- **Cost**: a copy is about the size of its logs zips.
- **Enforced at**:
  - `tasks/shared/ci_timing/run_copy.py` — `class CopyManifest(RecordModel):`
  - `tasks/shared/ci_timing/run_copy.py` — `while (settled := derivation.settled_in(directory)) is None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestFetchRunCopy::test_the_manifest_is_written_only_once_every_file_is_saved`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestFetchRunCopy::test_an_interrupted_copy_fetches_only_what_is_missing`

### D4: Fetch a logs zip only for an attempt a job ran in

- **Decided in**: implementation
- **Status**: superseded by D10
- **Alternatives**: one zip per distinct `run_attempt` among all the
  attempt's jobs, as the plan chose
- **Why**: a skipped job has no log in any zip, so an attempt whose only jobs
  were skipped would cost a request for nothing.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/run_copy.py` —
  `for ran_in in sorted({source.attempt for source in sources})`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestFetchRunCopy::test_one_logs_archive_is_saved_per_attempt_a_job_ran_in`

### D5: Find a job's log by its name with `/` written as `_`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: match on the ordinal prefix; sanitise every character
  Windows forbids in file names
- **Why**: GitHub writes `/` in a job name as `_` in the zip (seen in
  `python/cpython` run 50654395090's zip); no other substitution was
  observed. Only top-level `<ordinal>_<name>.txt` entries are job logs:
  `<name>/...` entries are `system.txt` or per-step files. Jobs sharing a
  sanitised name take entries in ordinal order, matched to job-id order.
- **Cost**: a job name holding another character GitHub rewrites would find
  no log.
- **Enforced at**: `tasks/shared/ci_timing/log_archive.py` —
  `def sanitised_job_name(name: str) -> str:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestJobLog::test_each_job_finds_its_own_log_by_its_sanitised_name`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestJobLog::test_jobs_sharing_a_name_take_their_logs_in_ordinal_order`

### D6: Treat `gh` exit 4 or `(HTTP 401)` as an authentication failure

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: match stderr text only
- **Why**: captured from the pinned `gh`: no login exits 4 with a
  `gh auth login` hint and no HTTP status; a bad token prints
  `(HTTP 401)` and exits 1.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/gh_api.py` —
  `if _BAD_CREDENTIALS in stderr or error.returncode == _NOT_LOGGED_IN_EXIT:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_gh_api.py::test_an_authentication_failure_names_gh_auth_status`

### D7: Phase 1's read path ends at the opened copy

- **Decided in**: implementation
- **Status**: superseded by D12
- **Alternatives**: `record_for(...) -> CiRunRecord` now, as the plan named it
- **Why**: `CiRunRecord` and `read_run` arrive in phase 2; until then the one
  read path is `run_copy_for`, which phase 2 extends into `record_for`.
  `--record` and `--signatures` arrive with what they write and read.
- **Cost**: none; phase 2 adds the record step after `RunCopy.open`.
- **Enforced at**: `tasks/shared/ci_timing/read_path.py` — `def _run_copy_for(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_read_path.py::test_the_default_root_fetches_the_copy_then_reads_it`

### D8: `--copies` naming the default root writes to it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: treat any `--copies` as read-only
- **Why**: the default root is where fetched files belong, however it is
  named; only another root is a preserved, read-only one.
- **Cost**: none known.
- **Enforced at**: `tasks/measure.py` —
  `if copies is None or Path(copies).resolve() == default.resolve():`
- **Pinned by**:
  `tests/unit/tasks/test_measure.py::TestCiRunTask::test_the_default_root_named_with_copies_is_still_written`

### D9: Fence the CI timing tasks from workflows by invoke target

- **Decided in**: plan
- **Status**: active
- **Alternatives**: key on the `measure:` task-name prefix
- **Why**: a renamed or alias task, or a step running `invoke` directly, is
  caught too.
- **Cost**: each new CI timing task must be added to the set.
- **Enforced at**: `tests/unit/tasks/test_workflows.py` —
  `CI_TIMING_TASK_BODIES = frozenset(`
- **Pinned by**:
  `tests/unit/tasks/test_workflows.py::test_the_ci_timing_fence_catches_an_alias_reached_through_a_dependent`

### D10: Read a carried-over job's log from the attempt that ran it

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D4
- **Alternatives**:
  - one zip per distinct `run_attempt` among the attempt's jobs, as the
    plan chose, which a re-run lists as its own attempt
  - fetch every earlier attempt's jobs pages and zip, walking back
  - record a carried-over job's log as not reported
- **Why**: a re-run lists a carried-over job as a new job with the re-run's
  `run_attempt` and the original `runner_name` and `started_at`, which
  precedes its `created_at`; its log is only in the zip of the attempt
  that ran it. One every-attempt listing (`jobs?filter=all`) names that
  attempt for every carried-over job at once.
- **Cost**: a re-run attempt with a carried-over job costs the listing's
  pages and a zip per origin attempt; the copy layout gains `jobs-all/`.
- **Enforced at**:
  - `tasks/shared/ci_timing/api_resources.py` — `and self.started_at < self.created_at`
  - `tasks/shared/ci_timing/carried_over.py` — `== (job.name, job.runner_name, job.started_at)`
  - `tasks/shared/ci_timing/run_copy.py` — `if any(job.carried_over for job in jobs):`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_carried_over.py::test_a_carried_over_job_reads_the_log_of_the_job_it_copies`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestCarriedOverJobs::test_every_job_that_ran_reads_its_own_log`

### D11: A carried-over job without exactly one origin is not reported

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: take the latest match; refuse the copy
- **Why**: a guessed log would attribute another job's timings and
  failures; refusing would lose the whole attempt for one job.
- **Cost**: that job's log-derived values are not reported.
- **Enforced at**: `tasks/shared/ci_timing/carried_over.py` —
  `return NotReported(reason=NotReportedReason.NO_CARRIED_OVER_ORIGIN)`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestCarriedOverJobs::test_a_carried_over_job_with_no_origin_is_not_reported`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestCarriedOverJobs::test_a_carried_over_job_with_several_origins_is_not_reported`

### D12: One read path builds the record from the opened copy

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D7
- **Alternatives**: keep the copy and the record as separate steps for each
  task to compose
- **Why**: every task reads a run the same way, and a record built only from
  the copy rebuilds byte for byte offline.
- **Cost**: every read parses the logs again; `record.json` is never read
  back.
- **Enforced at**: `tasks/shared/ci_timing/read_path.py` — `def record_for(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_read_path.py::test_offline_rebuilds_the_same_record_with_no_request`,
  `tests/unit/tasks/test_measure.py::TestCiRunTask::test_an_offline_rebuild_writes_the_same_record_with_no_request`

### D13: A value that applies but cannot be read is not reported, with why

- **Decided in**: plan
- **Status**: active
- **Alternatives**: `None`; leave the field out; refuse the run
- **Why**: a reader must tell a value that was absent from one that does not
  apply, and one unreadable job must not lose the attempt.
- **Cost**: every reader handles both standings.
- **Enforced at**:
  - `tasks/shared/ci_timing/record.py` — `class NotReported(RecordModel):`
  - `tasks/shared/ci_timing/record.py` — `type Reading[T] = Annotated[`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_a_skipped_job_records_nothing_it_would_have_measured`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestJobRecord::test_a_job_whose_log_is_missing_reports_no_cpu_count`

### D14: A crate is third-party unless its source is in a checkout's `cli/`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - read the checkout path from the log's `safe.directory` or
    `MISE_TRUSTED_CONFIG_PATHS` lines
  - read the Cargo manifests at the run's commit
- **Why**: the runner checks a repository out at `…/work/<repo>/<repo>`, on
  ubuntu and macOS alike, so the `Compiling` line's own path names its
  checkout; registry crates print no path and git crates a URL.
- **Cost**: a runner with another checkout layout would count workspace
  crates as third-party.
- **Enforced at**: `tasks/shared/ci_timing/third_party_crates.py` —
  `r"/work/(?P<repository>[^/]+)/(?P=repository)/cli/"`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_third_party_crates.py::test_the_unit_jobs_of_run_49881498629`,
  `tests/unit/tasks/shared/ci_timing/test_third_party_crates.py::test_a_path_crate_outside_the_cli_workspace_counts`

### D15: Attribute log lines to steps by walking the log in order

- **Decided in**: plan
- **Status**: active
- **Alternatives**: assign each line to the step whose time span holds its
  stamp
- **Why**: the jobs API times steps to the second, and one second often
  holds the end of one step and the start of the next; only the step's own
  opening line tells them apart, and a composite action's inner headers must
  not.
- **Cost**: a step whose opening line the workflow mapping cannot name
  (GitHub-supplied steps) is entered only by time.
- **Enforced at**:
  - `tasks/shared/ci_timing/job_log.py` — `def _step_opened_by(`
  - `tasks/shared/ci_timing/job_log.py` — `def is_opened_by(self, line: StampedLine) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_log.py::TestACompositeActionsInnerHeaders::test_an_inner_header_in_the_next_steps_first_second_does_not_open_it`,
  `tests/unit/tasks/shared/ci_timing/test_job_log.py::TestAFailingStepThenPostStepsSharingASecond::test_the_failing_step_keeps_its_error_lines`,
  `tests/unit/tasks/shared/ci_timing/test_job_log.py::test_a_step_with_no_lines_ending_in_the_same_second_is_passed_over`

### D16: Only a `[task]` prefix mise coloured marks a task's line

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - any `[…]` prefix, as `timeline.attributed_lines` takes it
  - only lines in steps whose command runs `mise run`
- **Why**: actions print uncoloured `[command]` lines (checkout's `git`
  calls) that the bare prefix rule reads as a task named `command`; mise
  colours every task prefix in CI.
- **Cost**: were CI to turn mise's colour off, no task would be recorded.
- **Enforced at**: `tasks/shared/ci_timing/task_records.py` —
  `_COLOURED_TASK_PREFIX = re.compile(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_task_records.py::test_a_bracketed_line_mise_did_not_colour_is_not_a_task`

### D17: A task succeeded unless mise reports it failing or skipped

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `timeline.own_figures`, where a task without a
  `Finished in` line failed
- **Why**: when mise runs a chain of tasks one at a time it prefixes only
  each task's command line, so a task that succeeded can print no prefixed
  `Finished in` (`deps:install:python` in the CPU-count step of run
  49881498629). Failure is read from `exited with status` or
  `ERROR task failed`.
- **Cost**: a task cut off by a cancelled job without a failure line reads
  succeeded; the job's conclusion still says cancelled.
- **Enforced at**: `tasks/shared/ci_timing/task_records.py` —
  `def _outcome(transcript: TaskTranscript, failed: bool) -> TaskOutcome:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_task_records.py::test_a_task_with_no_finished_in_line_succeeded_without_a_duration`,
  `tests/unit/tasks/shared/ci_timing/test_task_records.py::test_a_task_mise_reports_as_failed_failed`

### D18: A carried-over job is timed as the job it copies

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: its own `created_at`; not reported
- **Why**: a re-run lists a carried-over job with the re-run's `created_at`
  and its origin's `started_at`, so its own times give a negative queue.
- **Cost**: none known; the record keeps the carried-over job's own id.
- **Enforced at**:
  - `tasks/shared/ci_timing/run_copy.py` — `class JobRun:`
  - `tasks/shared/ci_timing/reading.py` — `case JobRun(ran_as=ran_as, log=log):`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestJobRecord::test_a_carried_over_job_is_timed_as_the_job_it_copies`

### D19: An unstamped log line continues the stamped line before it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: drop it; refuse the log
- **Why**: the runner prints the later lines of a multi-line `with:` value
  without a stamp (job 149014168829); they belong to the step printing them.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/job_log.py` —
  `lines.append(StampedLine(at=at, text=line))`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_log.py::TestReadJobLog::test_an_unstamped_line_continues_the_line_before_it`

### D20: A job's OS is read from its runner labels

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read it from the job log's runner image lines
- **Why**: the labels are in the jobs listing even for a job that did not
  run, and `-intel` separates the macOS pools.
- **Cost**: a label naming neither `ubuntu-` nor `macos-` gives no OS.
- **Enforced at**: `tasks/shared/ci_timing/reading.py` —
  `def _operating_system(labels: Sequence[str]) -> Reading[OperatingSystem]:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestJobRecord::test_the_os_comes_from_the_runner_labels`

### D21: An unknown conclusion or event refuses the run, naming it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: record the raw string; record it as not reported
- **Why**: qualification and comparison judge by conclusion and event; a
  value the tool does not know must be taught, not guessed.
- **Cost**: a new GitHub value stops every read until the enum learns it.
- **Enforced at**: `tasks/shared/ci_timing/record.py` —
  `def api_value[E: StrEnum](kind: type[E], field: str, value: object) -> E:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_record.py::test_an_unknown_api_value_names_the_field_and_the_value`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestJobRecord::test_an_unknown_conclusion_is_refused_naming_it`

### D22: The record is written under the default root, whichever root was read

- **Decided in**: plan
- **Status**: active
- **Alternatives**: write it beside the copy it was built from
- **Why**: a `--copies` root other than the default is read-only.
- **Cost**: a record of a preserved copy lands apart from the copy.
- **Enforced at**: `tasks/measure.py` —
  `REPO_ROOT / default_record_path(address)`
- **Pinned by**:
  `tests/unit/tasks/test_measure.py::TestCiRunTask::test_a_preserved_copy_writes_its_record_under_the_default_root`

### D23: Map API jobs to workflow jobs by the names GitHub renders

- **Decided in**: plan
- **Status**: active
- **Alternatives**: match on the bare name prefix before ` (`
- **Why**: a job's name is all the jobs listing gives; rendering each matrix
  combination (axes in order, `exclude` removed, `include` extending or
  adding) and keeping the bare name for an unexpanded skipped matrix job
  names every job exactly, and an unmapped one is refused.
- **Cost**: a matrix built from an expression cannot be expanded, so only
  its bare name maps.
- **Enforced at**:
  - `tasks/shared/ci_timing/workflow.py` — `def _combinations(matrix: object) -> list[Combination]:`
  - `tasks/shared/ci_timing/workflow.py` — `def job_named(self, api_name: str) -> WorkflowJob:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_workflow.py::test_an_api_job_name_maps_to_its_workflow_job`,
  `tests/unit/tasks/shared/ci_timing/test_workflow.py::test_an_api_job_matching_no_workflow_job_is_refused_naming_it`

### D24: Read the CPU count through PP-1045's contract at call time

- **Decided in**: plan
- **Status**: active
- **Alternatives**: restate the pattern; import the compiled pattern by name
- **Why**: a change to the contract line changes the reader with it.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/cpu_count.py` —
  `reported = ci_log_contract.LOGICAL_CPUS_LINE.search(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_cpu_count.py::test_the_line_is_matched_by_the_contract`

### D25: A test is named as its runner prints it, its attempts collapsed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: count attempts; name a test by a hash of its line
- **Why**: a retried test is one test however many times it ran, and the
  runner's own name is what a comparison and a failure attribution share.
- **Cost**: a test renamed between runs is a different test.
- **Enforced at**: `tasks/shared/ci_timing/runner_reports.py` —
  `def ran(self, test: str, *, passed: bool) -> None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestNextest::test_each_test_that_ran_is_named_once_by_binary_and_test`,
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestPlaywrightList::test_a_test_is_named_by_project_file_and_title_path_once`

### D26: A visualiser pass is its marker's feature set, or its place in order

- **Decided in**: plan
- **Status**: active
- **Alternatives**: split passes on markers only; label passes by ordinal only
- **Why**: before PP-1045 no marker names a pass, so the Nth `test result:`
  block takes the Nth of `VISUALISER_PASSES`; with markers, the marker
  names it. Either way a test's identity matches across the boundary.
- **Cost**: unmarked output with another number of blocks than passes names
  no test.
- **Enforced at**:
  - `tasks/shared/ci_timing/lanes.py` — `def _pass_labels(`
  - `tasks/shared/ci_timing/runner_reports.py` —
    `marked_pass = marker["feature_set"]`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_lanes.py::TestTheVisualiserPasses::test_a_test_has_the_same_identity_either_side_of_the_marker`,
  `tests/unit/tasks/shared/ci_timing/test_lanes.py::TestTheVisualiserPasses::test_the_marked_passes_are_the_visualiser_passes_in_order`

### D27: The Nth `Running` line names the Nth libtest block

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the nearest `Running` line before the block
- **Why**: cargo prints `Running` on stderr and libtest its tests on
  stdout; in run 49881498629 a `Running` line arrives inside the block
  before its own.
- **Cost**: a block with no `Running` line names none of its tests.
- **Enforced at**: `tasks/shared/ci_timing/runner_reports.py` —
  `binary=binaries[ordinal] if ordinal < len(binaries) else None,`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestLibtest::test_each_block_takes_the_binary_of_its_own_running_line`

### D28: A lane's count is a reading, taken from the summary when no test is named

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a plain integer count, as the plan chose, 0 when nothing
  could be counted
- **Why**: a lane whose reporter names no test still has the count its
  summary reports, and a lane with neither must not read as 0 tests
  (decision 14).
- **Cost**: a reader takes `count.value`; the manual `jq` check reads
  `.count.value`.
- **Enforced at**:
  - `tasks/shared/ci_timing/record.py` —
    `identities: Reading[tuple[ExecutedTest, ...]]`
  - `tasks/shared/ci_timing/lanes.py` — `count=Reported(value=run),`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_lanes.py::test_a_reporter_naming_no_passing_test_reports_only_the_count`,
  `tests/unit/tasks/shared/ci_timing/test_lanes.py::test_a_lane_without_a_runner_summary_reports_no_run_count`

### D29: Tests named and summary disagreeing leaves the tests not reported

- **Decided in**: plan
- **Status**: active
- **Alternatives**: report what was named; refuse the run
- **Why**: a lane whose named tests the summary does not vouch for would
  let a comparison count tests that never ran or miss ones that did.
  Whether any passing test was named tells a reporter that names none
  (pre-PP-1045 `dot` and default reporters) from lines not recognised.
- **Cost**: one unrecognised line hides every identity of its lane.
- **Enforced at**: `tasks/shared/ci_timing/lanes.py` —
  `if report.names_passing_tests`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_lanes.py::test_a_lane_whose_tests_and_summary_disagree_reports_only_the_count`

### D30: A runner's run count is the tests it passed or failed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: every test the summary names, skipped included
- **Why**: a skipped test is not an identity, so the count it is checked
  against must leave it out too; Playwright's flaky tests passed on a retry.
- **Cost**: an expected failure (`xfail`) is neither named nor counted.
- **Enforced at**:
  - `tasks/shared/ci_timing/runner_reports.py` —
    `if count["outcome"] in {"passed", "failed"}`
  - `tasks/shared/ci_timing/runner_reports.py` —
    `_PLAYWRIGHT_RAN = frozenset({"passed", "failed", "flaky"})`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestPytestVerbose::test_a_summary_with_a_failure_counts_it_as_run`,
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestPlaywrightList::test_passed_failed_and_flaky_tests_are_counted_as_run`

### D31: A Playwright or Vitest test ran when its line carries a duration

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read pass, failure and skip from the status glyph
- **Why**: mise can split a multi-byte glyph across output chunks into
  U+FFFD (PP-1045); a skipped test's line is the only one without a
  duration, in both reporters.
- **Cost**: a skipped test whose title ends in a duration-like word reads as
  run.
- **Enforced at**:
  - `tasks/shared/ci_timing/runner_reports.py` —
    `r"(?: \((?P<duration>[\d.]+(?:ms|s|m|h))\))?"`
  - `tasks/shared/ci_timing/runner_reports.py` —
    `r"(?P<titles>.+?)(?: (?P<duration>\d+(?:\.\d+)?m?s))?"`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestPlaywrightList::test_a_line_whose_status_glyph_was_split_still_names_its_test`,
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestVitestVerbose::test_a_line_whose_status_glyph_was_split_still_names_its_test`

### D32: A Playwright test is named by project, file and titles, not line

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep `file:line:col`; drop the project
- **Why**: an edit above a test moves its line without changing the test,
  and one test run in two projects is two tests.
- **Cost**: two tests with the same titles in one file share a name.
- **Enforced at**: `tasks/shared/ci_timing/runner_reports.py` —
  `(test["project"], test["file"], test["titles"])`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestPlaywrightList::test_a_test_is_named_by_project_file_and_title_path_once`

### D33: A single check is a lane once mise reports it finished or failed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: only when its prefix has a `Finished in` line, as the
  plan chose
- **Why**: a failing test is an identity too; a check mise reports failing
  ran.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/shared/ci_timing/lanes.py` —
    `) or task in tasks_mise_reported_failing(self.lines)`
  - `tasks/shared/ci_timing/lanes.py` —
    `"test:integration:fixture-size": SingleCheck(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_lanes.py::TestSingleChecks::test_a_check_mise_reports_failing_is_still_a_lane`,
  `tests/unit/tasks/shared/ci_timing/test_lanes.py::TestSingleChecks::test_the_fixture_size_floor_is_read_from_its_build_task`

### D34: Strip a byte-order mark opening any log line

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: only at the start of the log, as phase 2 did
- **Why**: GitHub opens each blob of a long job log with a BOM; run
  49881498629's unit jobs have one mid-log, which hid one nextest line.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/job_log.py` —
  `line = raw.removeprefix(_BYTE_ORDER_MARK).removesuffix("\r")`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_log.py::TestReadJobLog::test_a_byte_order_mark_opening_a_later_line_is_stripped`

### D35: A pytest outcome on a line of its own belongs to the last node ID

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: drop the test as not recognised
- **Why**: a test writing past pytest's capture splits its `-v` line
  (`test:integration:skill-invocation` in run 49881498629).
- **Cost**: output naming a node ID between the two lines would take the
  outcome.
- **Enforced at**: `tasks/shared/ci_timing/runner_reports.py` —
  `elif begun := _PYTEST_STARTED.fullmatch(text):`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestPytestVerbose::test_a_test_printing_past_capture_is_named_by_its_own_line`

### D36: The lane models live in the record module

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `ExecutedTest` and `LaneRecord` in `lanes.py`, as the
  plan named them
- **Why**: `JobRecord` holds lanes, and `lanes.py` builds them from
  `record.py`'s readings; the record module owns every record model.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/record.py` —
  `class LaneRecord(RecordModel):`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_record.py::test_the_text_matches_the_committed_example_key_for_key`

### D37: The holder is the latest group job to complete while the job waited

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the group job that started last before the job; the
  first to complete in the window
- **Why**: GitHub hands the group to the next queued job when the holder
  completes, so the last release before `started_at` is what the job waited
  for; one completing at `created_at` released the group before the job
  queued. A job that never ran held nothing.
- **Cost**: a holder cancelled while running, with another queued job
  between, would be read as the last release.
- **Enforced at**: `tasks/shared/ci_timing/concurrency_wait.py` —
  - `def could_hold_the_lock_for(self, job: WaitingJob) -> bool:`
  - `def released_while_waiting(self, completed_at: datetime) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::TestQueueSplit::test_the_previous_holder_splits_the_queue_into_lock_and_runner`,
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::TestQueueSplit::test_the_window_excludes_its_start_and_includes_its_end`,
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::TestQueueSplit::test_a_job_that_never_ran_is_not_a_holder`

### D38: Look for the holder among 30 days of runs updated after the wait began

- **Decided in**: plan
- **Status**: active
- **Alternatives**: only runs created before the job; every run of the
  repository
- **Why**: a holder can be a release approved days after its run was
  created, or a re-run of a run weeks old; GitHub re-runs only within 30
  days, and a run not updated after the wait began holds no job that
  completed during it. Every attempt's jobs are read (`filter=all`).
- **Cost**: one jobs request per kept run: 23 for run 48501144593, whose
  cancelled approvals updated most `main` runs days later.
- **Enforced at**: `tasks/shared/ci_timing/concurrency_wait.py` —
  - `HOLDER_LOOKBACK = timedelta(days=30)`
  - `if updated_at is not None and updated_at > window.job.created_at`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::TestHolderLookupRequests::test_with_nothing_saved_the_windowed_runs_page_is_requested`,
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::TestHolderLookupRequests::test_after_a_short_page_each_run_updated_after_the_wait_is_read`,
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::test_a_holder_in_any_run_updated_after_the_wait_began_is_found`

### D39: A holder window GitHub would truncate is refused

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read the first 1,000 runs; narrow the window and retry
- **Why**: a truncated listing could miss the holder and report a lock wait
  of zero as if measured.
- **Cost**: a job in a workflow with over 1,000 runs in 30 days cannot be
  read.
- **Enforced at**: `tasks/shared/ci_timing/concurrency_wait.py` —
  `if total_count > FILTERED_LISTING_CAP:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::TestHolderLookupRequests::test_a_window_github_would_truncate_is_refused`

### D40: Group membership is judged by name against the inspected run's workflow

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fetch each candidate run's workflow file
- **Why**: one workflow file per inspected run keeps the lookup to the runs
  and jobs listings; job names and groups are taken as stable across 30
  days.
- **Cost**: a job renamed into or out of the group within the lookback is
  misjudged.
- **Enforced at**:
  - `tasks/shared/ci_timing/workflow.py` —
    `def declares_group(self, api_name: str, group: str) -> bool:`
  - `tasks/shared/ci_timing/concurrency_wait.py` — `def group_members(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::TestQueueSplit::test_a_job_outside_the_group_is_not_a_holder`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestAMainRun::test_the_prerelease_waited_on_the_previous_release`

### D41: Saving a copy never refuses a job the workflow file does not name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: map every job with `Workflow.job_named` while fetching
- **Why**: the copy is raw data; reading the record still refuses an
  unmapped job (D23), and saving it lets that refusal be diagnosed offline.
- **Cost**: an unmapped job in a group saves no holder lookup; the record
  is refused anyway.
- **Enforced at**:
  - `tasks/shared/ci_timing/workflow.py` —
    `def group_of(self, api_name: str) -> str | None:`
  - `tasks/shared/ci_timing/run_copy.py` —
    `if workflow.group_of(job.name) is None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_workflow.py::test_a_job_no_workflow_job_names_is_in_no_group`

### D42: A carried-over group job waited as the job it copies

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: no lookup and no queue split for a carried-over job
- **Why**: its times are its origin's (D18), so its wait is the origin's;
  the lookup is saved under the origin's job id. Without an origin, the
  split is not reported, with the origin's reason.
- **Cost**: a re-run with a carried-over group job pays for its lookup.
- **Enforced at**:
  - `tasks/shared/ci_timing/run_copy.py` —
    `if window := _holder_window(address.repository, attempt, source.job):`
  - `tasks/shared/ci_timing/reading.py` —
    `WaitingJob(ran_as.job_id, ran_as.created_at, ran_as.started_at),`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::test_a_carried_over_group_job_waits_as_the_job_it_copies`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_a_carried_over_group_job_without_its_origin_reports_why`

### D43: A queue split is a reading, absent only where no group applies

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `QueueSplit | None`, as the plan named it
- **Why**: decision 14 keeps `None` for a value that does not apply (no
  group, or the job did not run); a carried-over group job with no origin
  has a wait that could not be read.
- **Cost**: a reader takes `queue_split.value`.
- **Enforced at**: `tasks/shared/ci_timing/record.py` —
  `queue_split: Reading[QueueSplit] | None`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_a_skipped_job_in_a_group_waited_on_nothing`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_a_carried_over_group_job_without_its_origin_reports_why`

### D44: The critical path is the longest by execution, ties by workflow order

- **Decided in**: plan
- **Status**: active
- **Alternatives**: longest by queue plus execution; ties by API order
- **Why**: execution is what a change to the jobs shortens; queue and lock
  wait are reported beside it. Workflow order is stable across runs.
- **Cost**: a path whose queue dominates is not the one named.
- **Enforced at**: `tasks/shared/ci_timing/job_graph.py` —
  `def _chain_to(self, graph_job: _GraphJob) -> _Chain:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::TestCriticalPath::test_the_longest_path_by_execution_reaches_the_target`,
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::TestCriticalPath::test_equal_paths_are_broken_by_workflow_order`,
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::TestCriticalPath::test_a_needer_waits_on_every_instance_of_a_matrix`

### D45: A carried-over job is done at the attempt's start and adds nothing

- **Decided in**: plan
- **Status**: active
- **Alternatives**: count the origin's execution on the re-run's path
- **Why**: the re-run did not wait for it, so its time would make a path
  longer than the attempt's wall. Walls run from `created_at` for attempt 1
  and from `run_started_at` after; a carried-over target leaves the path
  and walls not reported.
- **Cost**: a re-run's path says nothing about the jobs it reused.
- **Enforced at**: `tasks/shared/ci_timing/job_graph.py` —
  - `def ran_in_attempt(self) -> bool:`
  - `def finished(self, job: ApiJob) -> datetime | None:`
  - `def start(self) -> datetime:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::test_a_re_run_counts_only_the_jobs_it_ran_again`,
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::TestAMainRun::test_a_re_run_of_prerelease_alone_has_its_gate_done_at_once`,
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::TestAMainRun::test_a_carried_over_prerelease_has_no_path_of_its_own`,
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::TestAMainRun::test_a_first_attempts_walls_run_from_the_runs_creation`

### D46: A run's path kind follows its event and the jobs it lists

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: choose by the workflow file's jobs alone
- **Why**: a `main.yml` pull-request run lists a skipped prerelease, and a
  push run lists `CI passed` too. A pull-request run listing the job named
  `CI passed` takes its path to it; a push run listing the workflow job
  keyed `prerelease`, its path to that; any other run, its path to the job
  that ran in the attempt and completed last.
- **Cost**: renaming the gate or the prerelease key turns `main.yml` runs
  into workflow paths.
- **Enforced at**: `tasks/shared/ci_timing/job_graph.py` —
  - `if attempt.event == _PULL_REQUEST and (gate := graph.gate()) is not None:`
  - `PRERELEASE_JOB = "prerelease"`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::test_a_pull_request_run_reports_its_path_and_wall_to_ci_passed`,
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::test_another_workflows_path_ends_at_the_job_that_completes_last`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_another_workflows_path_ends_at_its_last_job`

### D47: A gate that did not run leaves its path but not its wall

- **Decided in**: implementation
- **Status**: superseded by D88
- **Alternatives**: report neither; take the skipped job's `completed_at`
- **Why**: a skipped job's `completed_at` is when GitHub skipped it, not when
  checks passed; the jobs that ran before it still form a path.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/job_graph.py` —
  `NotReported(reason=NotReportedReason.TARGET_DID_NOT_RUN),`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::test_a_gate_that_never_ran_has_a_path_but_no_wall`

### D48: A rust-cache restore records the key it sought and the key it restored

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the sought key and the full-match flag only, as the plan
  named `RustCacheRestore(key, full_match)`
- **Why**: a partial match restores another key (48501144593 sought
  `…-0a1b5451` and restored `…-50fa45d2`); which entry a job built on is what
  explains a stale or fresh cache. A key that matched nothing restored none.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/shared/ci_timing/record.py` — `restored_from: str | None`
  - `tasks/shared/ci_timing/rust_cache.py` —
    `def restored(self, restored_from: str | None, *, full_match: bool) -> None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_rust_cache.py::test_a_partial_match_names_the_key_it_restored_instead`,
  `tests/unit/tasks/shared/ci_timing/test_rust_cache.py::test_a_key_matching_no_cache_restores_nothing`

### D49: A save GitHub refused is not saved

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: saved whenever the post step began saving, as the plan's
  "its save lines mean saved" reads
- **Why**: rust-cache prints `... Saving cache ...` before uploading and
  nothing on success; GitHub refuses a key another job is creating with
  `Failed to save:`, and every saving job of 48501144593 but one was
  refused. A refusal counts only within the rust-cache post step, so
  mise-action's later post step cannot unsave it.
- **Cost**: a failure rust-cache reports without `Failed to save:` reads as
  saved.
- **Enforced at**:
  - `tasks/shared/ci_timing/rust_cache.py` —
    `_SAVE_REFUSED = re.compile(r"(?:##\[warning\])?Failed to save: ")`
  - `tasks/shared/ci_timing/rust_cache.py` —
    `def next_post_step_opened(self) -> None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_rust_cache.py::test_a_save_github_refused_is_not_saved`,
  `tests/unit/tasks/shared/ci_timing/test_rust_cache.py::test_a_later_steps_failed_save_does_not_unsave_the_cache`,
  `tests/unit/tasks/shared/ci_timing/test_rust_cache.py::test_a_cache_the_post_step_sent_is_saved`

### D50: Read rust-cache restores and saves by content, not by step

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read them from the lines attributed to the cache step and
  its post step
- **Why**: the restore and save lines are rust-cache's own and unambiguous;
  each restore result pairs with the `Cache Key:` printed before it, so a
  job with several cache steps records each. A job whose log shows neither
  has no cache step.
- **Cost**: another action printing rust-cache's exact lines would be read
  as one.
- **Enforced at**:
  - `tasks/shared/ci_timing/rust_cache.py` —
    `def rust_cache(lines: Iterable[StampedLine]) -> Reading[RustCache]:`
  - `tasks/shared/ci_timing/reading.py` — `        rust_cache(lines),`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_rust_cache.py::test_a_job_with_two_restores_records_both_in_order`,
  `tests/unit/tasks/shared/ci_timing/test_rust_cache.py::test_a_job_with_no_cache_step_does_not_report_a_cache`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_each_job_records_its_rust_cache_restore_and_save`

### D51: A run qualifies only green, complete and with macOS on 3 CPUs, listing every reason it fails

- **Decided in**: plan
- **Status**: active
- **Alternatives**: stop at the first reason; a qualifying flag alone
- **Why**: the epic's definition; a caller leaving a run out must be able to
  say every reason. A macOS job that ran with no CPU count is a reason of
  its own; one that did not run, and `macos-intel` jobs, have no CPU rule.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/shared/ci_timing/qualification.py` — `QUALIFYING_MACOS_CPUS = 3`
  - `tasks/shared/ci_timing/qualification.py` — `def _reasons(`
  - `tasks/shared/ci_timing/record.py` — `_COMPLETED_CONCLUSIONS = frozenset(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_every_reason_is_listed_at_once`,
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_a_green_complete_run_on_three_cpus_qualifies`,
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_macos_jobs_that_did_not_run_and_intel_jobs_have_no_cpu_rule`

### D52: Required jobs are the `needs` of the job named `CI passed`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read branch protection's required checks; treat every
  job as required
- **Why**: the gate is the one required check, and its `needs` are in the
  workflow file the run executed, so no extra request is made. A workflow
  without it, such as an experiment's, never qualifies, with the reason
  "no required-checks gate".
- **Cost**: renaming the gate turns every run non-qualifying.
- **Enforced at**:
  - `tasks/shared/ci_timing/workflow.py` —
    `def required_checks_gate(self) -> WorkflowJob | None:`
  - `tasks/shared/ci_timing/qualification.py` — `if required is None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::TestRequiredJobs::test_the_gates_needs_are_required_in_every_matrix_instance`,
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_a_workflow_without_a_required_checks_gate_does_not_qualify`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_another_workflows_path_ends_at_its_last_job`

### D53: The red result is the run's, naming no job

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one red-result reason per failing job
- **Why**: the run's conclusion is what is red, and a cancelled run has no
  failing job to name; each job's conclusion is already in its record.
- **Cost**: a reader finds the failing jobs from the jobs, not the reason.
- **Enforced at**: `tasks/shared/ci_timing/qualification.py` —
  `yield NonQualifyingReason(kind=NonQualifyingKind.RED_RESULT, job=None)`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_a_failing_job_that_is_not_required_gives_only_the_red_result`

### D54: Whether a job ran is read from its record's execution time

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `ran` field in the record
- **Why**: a job's execution is not reported as "the job did not run"
  exactly when it did not; a second field would say the same thing twice.
  A carried-over job without its origin ran, and reads so.
- **Cost**: the property depends on that reason staying the one a job that
  did not run records.
- **Enforced at**: `tasks/shared/ci_timing/record.py` — `def ran(self) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_a_skipped_required_job_did_not_complete`,
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_macos_jobs_that_did_not_run_and_intel_jobs_have_no_cpu_rule`

### D55: Only a macOS stratum has a CPU count

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `Stratum.cpus: int`, as the plan named it, with a
  placeholder for other OSes
- **Why**: `--cpus` is required with `--os macos` and refused with any
  other, and only `macos` jobs have a CPU rule (decision 8); `None` says the
  stratum has no CPU count rather than inventing one.
- **Cost**: a reader of the JSON handles `"cpus": null`.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  - `    cpus: int | None`
  - `if system is not OperatingSystem.MACOS and cpus is not None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratum::test_a_stratum_that_cannot_be_formed_is_refused`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count`

### D56: A run's lane count sums its admitted jobs, absence is 0, and a cut-short lane gives none

- **Decided in**: plan
- **Status**: superseded by D86
- **Alternatives**: count a lane per job; take a cut-short lane's partial
  count, or 0
- **Why**: a lane is a leaf on one OS, so moving it between jobs is no fall;
  a lane no admitted job ran is a fall to 0; a lane a failing task cut short
  (no summary, or no lines at all in a job where a task failed) did not
  finish, and its partial count would read as a fall. A run admitting no
  job of the OS gives no value, so a lane is judged only with 5 such runs
  an arm.
- **Cost**: a failing job hides every lane it did not finish for its run;
  the failing-run rule (D57) still rejects the arm.
- **Enforced at**:
  - `tasks/shared/ci_timing/comparison.py` —
    `def _lane_count(run: _ComparedRun, leaf: str) -> Fraction | None:`
  - `tasks/shared/ci_timing/comparison.py` —
    `elif any(task.outcome is TaskOutcome.FAILED for task in job.tasks):`
  - `tasks/shared/ci_timing/lanes.py` — `if run is None and a_task_failed:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_cut_short_by_a_failing_sibling_gives_no_value`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_is_judged_only_with_5_runs_admitting_a_job_of_its_os`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen`,
  `tests/unit/tasks/shared/ci_timing/test_lanes.py::test_a_lane_cut_short_by_a_failing_sibling_did_not_finish`

### D57: Any failed task in a compared candidate run rejects the arm

- **Decided in**: implementation
- **Status**: superseded by D84
- **Alternatives**:
  - only failures in the stratum's admitted jobs
  - only failures in jobs of the stratum's OS
- **Why**: the plan's rule names "any run in which a task failed", and a
  candidate is never accepted over a failure, whichever OS it was on; only a
  run `--qualifying-only` left out is not compared, so its failures do not
  count.
- **Cost**: a flake on the other OS rejects the arm; the report names the
  task and run, so the operator can rerun.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  - `def _failing_tasks(runs: Iterable[_ComparedRun]) -> tuple[FailingTask, ...]:`
  - `if judgement.regressions or failing:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject`

### D58: Too few runs judges nothing, before any rejection

- **Decided in**: plan
- **Status**: active
- **Alternatives**: reject a too-small arm that shows a regression or a
  failure
- **Why**: the epic's rule: fewer than 5 counted runs in either arm judges
  nothing, even a visible regression. A run counts when it gives an
  admitted value of the figure under test. The failing candidate tasks are
  still listed.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  - `MINIMUM_RUNS_PER_ARM = 5`
  - `if counted < MINIMUM_RUNS_PER_ARM:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted`

### D59: The decision rule runs on exact decimals; the document holds floats

- **Decided in**: plan
- **Status**: active
- **Alternatives**: floats throughout; decimal strings in the JSON
- **Why**: `10.20 × 1.05` is above `10.71` in binary, so a float rule would
  call an exact 5% rise a regression. Values enter as `Fraction(str(value))`,
  and each spread is converted to float only for the document and report,
  which therefore print the decimals the rule judged.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  - `    return Fraction(str(value))`
  - `TASK_REGRESSION_RATIO = Fraction(105, 100)`
  - `def shown(self) -> Spread:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression`,
  `tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_spread_is_printed_exactly_as_the_document_holds_it`

### D60: The critical path is judged in every macOS stratum by its execution, and one kind of path at a time

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - judge it only when it is the figure under test
  - judge the wall to `CI passed` instead
  - refuse only a pull-request and `main` mix, as the plan names it
- **Why**: regressions are judged for every figure in the stratum, and
  decision 8 refuses a mix of paths in any comparison; the path's execution
  is what D44 names the path by. Pull-request, `main` and workflow paths
  each run to a different job, so any mix is refused.
- **Cost**: a macOS comparison of a job across pull-request and `main` runs
  is refused; compare them in separate invocations.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  - `def _refuse_mixed_critical_paths(runs: Iterable[_ComparedRun]) -> None:`
  - `return _exact(path.value.execution_seconds)`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected`

### D61: Every compared quantity is a figure spelt `<kind>:<name>`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one figure per task carrying both its time and crates
- **Why**: one name per series lets a spread, a regression and a
  not-judged entry each name exactly what they judged, spelt the same way
  in the report, the JSON and the errors; `crates:` and `lane:` figures
  cannot be under test.
- **Cost**: a task appears as two figures.
- **Enforced at**:
  - `tasks/shared/ci_timing/figures.py` — `class CratesFigure:`
  - `tasks/shared/ci_timing/figures.py` — `class LaneFigure:`
  - `tasks/shared/ci_timing/figures.py` — `def parse(cls, text: str) -> Self:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_figure_is_parsed_and_spelt_the_same_way`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_figure_that_cannot_be_under_test_is_refused`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job`

### D62: A job of the stratum's OS is left out first for not completing, then for its CPU count

- **Decided in**: plan
- **Status**: active
- **Alternatives**: list only jobs that ran; give every reason at once
- **Why**: the epic lists every left-out job with its run and reason; a job
  that did not run has no CPU count, so not completing is its cause. Each
  job is listed once.
- **Cost**: a pull-request run lists its skipped push-only macOS jobs.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  `def reason_to_leave_out(self, job: JobRecord) -> LeftOutReason | None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed`

### D63: A Vitest title spanning lines ends at the line carrying its duration

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: drop the test as not recognised
- **Why**: a title holding a template literal's line breaks prints over
  several lines, the duration closing the last (run 50676436259's
  `scripts/parametrised-titles.test.ts`); dropping it left the lane's tests
  disagreeing with its summary (D29). A test line without a duration stays
  open until a line ends in one, and a new test line or the summary closes
  it as skipped.
- **Cost**: a skipped test followed by other output ending in a duration
  would be read as run.
- **Enforced at**: `tasks/shared/ci_timing/runner_reports.py` —
  `class _VitestTitleSpanningLines:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestVitestVerbose::test_a_title_spanning_several_lines_names_its_test`,
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestVitestVerbose::test_a_skipped_test_does_not_take_the_lines_after_it`

### D64: A failure is attributed to the first failing step, its first failing task and that lane's first failing test

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the last failing step; every task mise reported failing
- **Why**: the first step whose conclusion is `failure` is where the job
  broke, and the steps after it fail or skip because of it; mise reports the
  task that failed before the tasks it stops, so the first is the most
  specific. Within a lane the runner's own failure signal names the test.
- **Cost**: a task a sibling's failure cancels first would be named instead.
- **Enforced at**:
  - `tasks/shared/ci_timing/failures.py` — `failing = next((each for each in steps if each.step.failed), None)`
  - `tasks/shared/ci_timing/failures.py` — `task = next(iter(tasks_mise_reported_failing(prefixed)), None)`
  - `tasks/shared/ci_timing/lanes.py` — `def failing_test(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestTheFailingStep::test_is_the_first_step_whose_conclusion_is_failure`,
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestTheFailingTask::test_is_the_first_task_mise_reported_failing`,
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestTheFirstFailingTest::test_is_named_from_its_runners_failure_signal`

### D65: A signature matches when every field it declares holds, and the first in the file wins

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the most specific match; every match
- **Why**: a signature narrows by each field it names, and file order is the
  one precedence an editor of the file can see and change.
- **Cost**: a broad signature placed early hides a narrower one after it.
- **Enforced at**:
  - `tasks/shared/ci_timing/failures.py` — `def matches(self, failure: _Failure) -> bool:`
  - `tasks/shared/ci_timing/failures.py` — `def first_matching(self, failure: _Failure) -> Signature | None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestSignaturesPassedToTheReader::test_a_signature_matches_only_when_every_field_it_declares_holds`,
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestSignaturesPassedToTheReader::test_the_first_matching_signature_in_the_file_wins`

### D66: The signatures file is read strictly

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: ignore unknown fields; accept a bare string as `task`
- **Why**: a misspelt field would leave a signature matching more than its
  author meant, and a duplicated name makes two causes indistinguishable in a
  record; the file is the reader's input, so it is refused naming the entry
  and why, as an unreadable copy is.
- **Cost**: a later field needs the reader taught before a file can use it.
- **Enforced at**: `tasks/shared/ci_timing/failures.py` — `class _SignatureEntry:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_signatures.py::test_an_unreadable_file_is_refused_naming_it_and_why`

### D67: The rejected-push pattern allows git's padding before the ref

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the plan's `! \[rejected\] HEAD -> main \(fetch first\)`
- **Why**: git pads the status column, printing
  ` ! [rejected]            HEAD -> main (fetch first)` in job 137252798247,
  so the plan's single space never matched a real rejection.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/failure_signatures.toml` —
  `pattern = '! \[rejected\] +HEAD -> main \(fetch first\)'`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestARejectedPush::test_is_attributed_to_finalise_prerelease_as_rejected_push`

### D68: A pattern is searched line by line in the failing step's colourless text

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: search the joined text; search the whole log
- **Why**: a signature describes what the failing step printed, and colour
  codes split the words a pattern names; a line-by-line search keeps `^` and
  `$` meaning a line. A job with no failing step has only its whole log.
- **Cost**: a pattern cannot span lines.
- **Enforced at**:
  - `tasks/shared/ci_timing/failures.py` — `def _plain(lines: Sequence[StampedLine]) -> tuple[str, ...]:`
  - `tasks/shared/ci_timing/failures.py` — `NotReported(reason=NotReportedReason.NO_FAILING_STEP),`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestTheFailingStep::test_is_not_reported_when_no_step_failed`,
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestSignaturesPassedToTheReader::test_a_signature_only_in_the_passed_file_matches`

### D69: An unmatched failure keeps its error lines and the 10 lines before the first, or the step's last 10

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the whole step; keep only the error lines
- **Why**: the runner's `##[error]` lines say that the step failed and the
  lines before them usually say why, while the record stays small. A step
  that printed no `##[error]` line keeps its last 10, which is where it
  stopped.
- **Cost**: a cause printed earlier than 10 lines before the first error is
  not kept.
- **Enforced at**: `tasks/shared/ci_timing/failures.py` —
  `def _unmatched(lines: tuple[str, ...]) -> Unmatched:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestAnUnmatchedFailure::test_keeps_its_error_lines_and_the_ten_lines_before_the_first`,
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestAnUnmatchedFailure::test_without_an_error_line_keeps_the_steps_last_ten_lines`,
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestAnUnmatchedFailure::test_a_failing_pytest_lane_names_its_test_and_its_last_lines`

### D70: A failure is a reading, recorded only for a job concluded `failure`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `FailureAttribution | None`, as the plan named it;
  attribute `timed_out` and `cancelled` jobs too
- **Why**: decision 14 keeps `None` for a value that does not apply, a job
  that did not fail; a failed job whose log cannot be read has a failure
  that could not be read. A timed-out or cancelled job was stopped, not
  failed, and its conclusion already says so. Likewise a failing lane's
  test is not reported when its runner named none, and absent for a task
  that is no runner lane.
- **Cost**: a reader takes `failure.value`.
- **Enforced at**:
  - `tasks/shared/ci_timing/record.py` — `failure: Reading[FailureAttribution] | None`
  - `tasks/shared/ci_timing/reading.py` — `if conclusion is JobConclusion.FAILURE`
  - `tasks/shared/ci_timing/lanes.py` — `return NotReported(reason=NotReportedReason.NO_FAILING_TEST_NAMED)`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestJobRecord::test_a_failed_job_records_its_failure`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestJobRecord::test_a_failed_job_whose_log_is_missing_reports_why`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_a_job_that_did_not_fail_records_no_failure`,
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestTheFailingTask::test_a_lane_whose_runner_named_no_failing_test_says_so`

### D71: A nextest test failed when its last try failed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the first `FAIL [` line, as the plan's signal reads
- **Why**: nextest retries some tests and prints `TRY 1 FAIL` for a test
  that then passes; in run 49722960117 a flaky test's failed try precedes the
  test that failed every try.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/runner_reports.py` —
  `def _nextest_failing(lines: Iterable[str]) -> str | None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestTheFirstFailingTest::test_a_flaky_test_that_passed_a_retry_is_not_the_failing_test`

### D72: The record names its signatures file from the repository root, with the file's SHA-256

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the path as given; the absolute path
- **Why**: a record must say which signatures attributed its causes, and the
  committed file's path must not depend on the checkout it was read in, so a
  rebuild in another workspace writes the same record. A file outside the
  repository is named by its full path.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/shared/ci_timing/failures.py` — `def _shown_path(path: Path) -> str:`
  - `tasks/shared/ci_timing/record.py` — `    signatures: SignaturesSource`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_signatures.py::test_the_source_names_the_committed_file_from_the_repository_root`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_the_run_names_the_signatures_its_failures_were_matched_with`,
  `tests/unit/tasks/test_measure.py::TestCiRunTask::test_the_failures_are_matched_with_the_signatures_named`

### D73: The appendix is tokenised in paragraphs, bullets and cells, and a claim names a passage or a cell's row and column

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - tokenise table cells and bullets only, as decision 12 names them
  - name a cell by a table name as well as its row and column
- **Why**: the cache keys, the release-guard ranges and the prerelease race
  figures sit in paragraphs, so a bullet-only scan would pass with them
  unclaimed; every (row, column) pair is already unique across the
  appendix's tables, which have no names of their own. Headings are titles
  and are not scanned; `2h19m` is one token of 139 minutes, and a table
  cell's `yes` or `no` and the backticked `full match: true` are tokens. A
  claimed token must hold the entry's expected value.
- **Cost**: a passage quote must be unique to one paragraph or bullet; a new
  table whose rows repeat another's would need a table name added.
- **Enforced at**:
  - `tests/unit/tasks/shared/ci_timing/test_reference_figures.py` —
    `def appendix_blocks() -> list[Block]:`
  - `tasks/shared/ci_timing/accuracy.py` — `class CellClaim:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reference_figures.py::test_every_figure_token_is_claimed_exactly_once_or_is_no_figure`,
  `tests/unit/tasks/shared/ci_timing/test_reference_figures.py::test_every_claim_resolves_to_a_token_holding_the_expected_value`

### D74: A run or job ID is no figure but must name a run or job a figure reads; other non-figures are listed by place

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list every ID in `NOT_FIGURES`; list non-figures by
  their text alone
- **Why**: a number of ten or more digits is always an ID in the appendix,
  and holding each to a run or job an entry reads proves it names a
  reference run, as decision 12 asks. Small numbers repeat across figures
  and non-figures (`15` jobs and `15–16 December`, the `attempt 4` and the
  `0 / 4` crates), so a non-figure is named by its passage and index.
- **Cost**: re-wording a passage moves its indices.
- **Enforced at**: `tests/unit/tasks/shared/ci_timing/test_reference_figures.py` —
  `_IDENTIFIER_DIGITS = 10`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reference_figures.py::test_every_id_names_a_run_or_job_a_figure_reads`

### D75: A selector fixes its tolerance: durations within 5% in exact arithmetic, everything else exact

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let each entry choose its tolerance freely
- **Why**: a duration is read to the second and the appendix rounds to a
  tenth of a minute, while counts, CPU counts, cache keys, flags and
  signatures are exact; an entry naming the other tolerance is refused on
  loading, so no figure is judged loosely by mistake. Values enter as
  `Fraction(str(value))`, conversions to minutes included, so 5.0% passes
  and 5.1% does not.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/accuracy.py` —
  - `DURATION_TOLERANCE = Fraction(5, 100)`
  - `if tolerance is not output.selector.tolerance:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestTolerances::test_a_duration_is_within_5_percent_of_the_expected_value`,
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestTolerances::test_a_tolerance_is_judged_in_exact_arithmetic`,
  `tests/unit/tasks/shared/ci_timing/test_reference_figures.py::test_a_figure_that_cannot_be_read_is_refused_saying_why`

### D76: A figure combines its runs as a value, median, sum, range, each or count

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: value, median, sum and range only, as the plan lists
  outputs; one entry per run for the CPU and job counts
- **Why**: a CPU-count cell and the jobs-before-`CI passed` counts state
  one figure that every listed run must give (`each`), and the 7 rejected
  pushes count the runs whose prerelease job matched `rejected-push`
  (`count`). A range is one entry claiming its two tokens.
- **Cost**: two more combinations to read.
- **Enforced at**: `tasks/shared/ci_timing/accuracy.py` —
  `class Combination(StrEnum):`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestOutputs::test_each_run_must_give_the_figure`,
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestOutputs::test_a_count_of_runs_giving_a_value`,
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestOutputs::test_a_range_is_its_minimum_and_maximum`

### D77: A task's record keeps each cargo build it ran, with the workspace crates it compiled

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave the 92.2-min cross-compile out; time the builds by
  their stamps
- **Why**: the cli cross-compile runs inside `prerelease:prepare`, not as
  mise tasks, so no task time holds it; cargo prints each build's own time
  on its `Finished` line, and the builds that compiled the workspace's
  `accelerator` crate are the cli's, the four before them the visualiser
  server's (job 153044823550: 20m 40s, 22m 36s, 23m 42s and 25m 11s, 92.15
  min).
- **Cost**: every task record grows a list of builds and crate names.
- **Enforced at**:
  - `tasks/shared/ci_timing/record.py` — `class CargoBuild(RecordModel):`
  - `tasks/shared/ci_timing/cargo_builds.py` —
    `def cargo_builds(lines: Iterable[StampedLine]) -> tuple[CargoBuild, ...]:`
  - `tasks/shared/ci_timing/accuracy.py` —
    `def _cargo_builds(task: TaskRecord, output: Output) -> Value | Unmeasured:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_cargo_builds.py::test_the_cli_cross_compile_of_job_153044823550`,
  `tests/unit/tasks/shared/ci_timing/test_task_records.py::test_each_task_records_its_own_cargo_builds`

### D78: The jobs before `CI passed` are the jobs that ran in the attempt, the gate aside

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: record the gate's `needs` and count those
- **Why**: on a pull-request run every job but the push-only ones runs
  before the gate, and the push-only ones are skipped, so the jobs that ran
  are the gate's needs without a record change.
- **Cost**: on a push run the count would include the jobs after the gate;
  no reference figure counts one.
- **Enforced at**: `tasks/shared/ci_timing/accuracy.py` —
  `def _jobs_before_ci_passed(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestOutputs::test_the_jobs_before_ci_passed_are_those_that_ran`

### D79: The 91.5-minute wait is the prerelease job's lock wait and runner queue together

- **Decided in**: plan
- **Status**: active
- **Alternatives**: an entry each for 86.4 and 5.05 min
- **Why**: the appendix states only the 91.5-minute sum, so it is the one
  token to claim; 86.4 and 5.05 are the plan's split of it, already checked
  in phase 4, and claim nothing in the appendix.
- **Cost**: a split that moved minutes between lock wait and runner queue
  would still pass.
- **Enforced at**: `tasks/shared/ci_timing/accuracy.py` —
  `def _concurrency_wait(job: JobRecord, _: Output) -> Value | Unmeasured:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestOutputs::test_a_main_runs_walls_steps_and_concurrency_wait`

### D80: A run the check cannot read leaves its figures `UNREADABLE`; a value its record lacks is a `MISS` saying why

- **Decided in**: plan
- **Status**: active
- **Alternatives**: stop at the first run that cannot be read
- **Why**: one unreadable run must not hide the rest of the check, and the
  report names each refusal, such as a run still waiting on an approval; a
  record without the value is the tool's miss, not the run's.
- **Cost**: an authentication failure lists every figure as unreadable.
- **Enforced at**:
  - `tasks/measure.py` — `records[run] = UnreadableRun(str(error))`
  - `tasks/shared/ci_timing/accuracy.py` —
    `figure.figure_id, FigureStatus.MISS, expected, value.why`
- **Pinned by**:
  `tests/unit/tasks/test_measure.py::TestCheckCiAccuracyTask::test_a_run_that_cannot_be_read_leaves_its_figures_unreadable`,
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestFailingFigures::test_a_value_the_record_lacks_is_missed_saying_why`

### D81: A run waiting only on an environment approval is read, provisionally

- **Decided in**: implementation (the user's decision, 2026-12-20)
- **Status**: active; supersedes decision 5's refusal of every attempt not
  `completed`, for this one case only; refined for qualification by D1 of
  `meta/plans/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- **Alternatives**: keep refusing such runs until GitHub fails the pending
  approval after 30 days; exclude their figures from the accuracy check
- **Why**: six reference prereleases sit `waiting` on their `Approve
  release` job, so the check could not read figures their finished jobs
  already hold. Every other unfinished run, including one waiting on an
  approval while another job is queued or in progress, is still refused.
  GitHub serves the logs zip only for a completed run, so each finished
  job's log comes from its own request, and the copy is marked so that it
  is never taken as final.
- **Cost**: a copy taken awaiting approval costs a request per job that
  ran rather than one per attempt; each online read of it fetches the
  attempt and its jobs again; a `copy.json` holding
  `taken_awaiting_approval` is unreadable to a checkout from before it;
  and the record's conclusions become readings.
- **Enforced at**:
  - `tasks/shared/ci_timing/run_copy.py` —
    `def _fetch_readable_attempt(`
  - `tasks/shared/ci_timing/run_copy.py` —
    `taken_awaiting_approval: bool = False`
  - `tasks/shared/ci_timing/reading.py` — `def _conclusion(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestAwaitingApproval::test_a_run_waiting_only_on_an_approval_is_read`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestAwaitingApproval::test_an_approval_alongside_another_unfinished_job_is_refused`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestAwaitingApproval::test_a_marked_copy_is_refetched_once_the_run_completes`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestARunAwaitingApproval::test_the_job_awaiting_approval_reports_nothing_it_would_measure`

### D82: A cold accuracy check's request bound adds each provisional run's job logs and holder lookups to 500

- **Decided in**: implementation (the coordinator's decision, 2026-12-21)
- **Status**: active; refines the plan's "under 500 requests" for runs read
  under D81
- **Alternatives**: raise the bound to a blanket figure, such as 650; keep
  500 and leave the live criterion unticked until the six prereleases
  complete
- **Why**: D81 reads six reference prereleases while they await approval,
  and GitHub serves no logs zip for them, so each costs a request per job
  that ran; their release-lock holder lookups, which a refused run never
  made, count too. A blanket figure would hide a regression in what
  completed runs cost; the exact allowance follows from what the tool
  reads, and falls away as the runs complete.
- **Cost**: the bound is computed from the copies rather than read off a
  single number, and no test asserts it: it is checked by hand in Phase
  8's live criterion.
- **Enforced at**:
  - `tasks/shared/ci_timing/run_copy.py` — `def _job_logs_file(`
  - `tasks/shared/ci_timing/transport.py` — `class CountingTransport:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestAwaitingApproval::test_each_job_that_ran_has_its_own_log_saved`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestAwaitingApproval::test_a_marked_copy_still_awaiting_approval_is_kept`

### D83: A required job missing from the run did not complete

- **Decided in**: validation (the coordinator's decision, 2026-12-21)
- **Status**: active; refines D51 and D52
- **Alternatives**: judge only the jobs the listing holds, as before; a
  reason kind of its own for a missing job
- **Why**: a run must never qualify unless every required job is present
  and completed. Required jobs were read from the listing, so a `needs`
  job GitHub never listed was never required and the run could qualify.
  Each `needs` job is now required whether listed or not: by the names it
  is listed under, or, when none is listed, by each name its matrix
  renders to (its display name when it has no matrix). A missing job gives
  the existing "a required job did not complete" reason, so records and
  reports keep their shape. Re-reading every saved copy gave the same
  qualification as before, and the offline accuracy check stayed 140/140.
- **Cost**: a needs job whose matrix the workflow file cannot render, such
  as one built with `fromJSON`, is named by its unrendered display name.
- **Enforced at**:
  - `tasks/shared/ci_timing/qualification.py` — `def required_jobs(`
  - `tasks/shared/ci_timing/qualification.py` —
    `for missing in sorted(required - {job.name for job in jobs}):`
  - `tasks/shared/ci_timing/workflow.py` — `instance_names: frozenset[str]`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_a_required_job_missing_from_the_run_did_not_complete`,
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::test_a_run_missing_every_required_job_names_each_one`,
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::TestRequiredJobs::test_a_needed_job_absent_from_the_run_is_still_required`,
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::TestRequiredJobs::test_a_needed_matrix_job_absent_from_the_run_requires_each_instance`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_a_green_run_lacking_required_jobs_names_only_those_jobs`

### D84: Any failed task in any supplied candidate run rejects the arm

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; supersedes D57
- **Alternatives**: D57's rule, which counted only the candidate runs
  `--qualifying-only` kept
- **Why**: a candidate is never accepted over a failed task. A run with a
  failed task is almost always red, so `--qualifying-only` left out every
  run that could trigger the rule and made it a no-op. Failed tasks are now
  collected from every candidate run supplied, compared or not, and the
  verdict names each task and run.
- **Cost**: a red candidate run rejects the arm even when it is left out;
  rerun it, or drop it from the arm.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  - `failing = _failing_tasks(candidate)`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects`

### D85: A job's tasks and lanes are readings, not reported when its log was not read

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; refines D13
- **Alternatives**: one `log` reading on the job beside plain tuples; leave
  the job out of the comparison whole
- **Why**: an unreadable or absent log left `tasks` and `lanes` empty, so a
  job whose log could not be read looked like a job that ran no task and no
  lane, and summed a lane count of 0. `JobRecord.tasks` and
  `JobRecord.lanes` are now `Reading`s, not reported with the log's reason
  (no log in the archive, the job did not run, awaiting approval, no
  carried-over origin). The job's API figures, such as its execution time,
  are still read.
- **Cost**: a reader of the record unwraps `tasks` and `lanes`; the record's
  JSON nests them under `standing` and `value`.
- **Enforced at**:
  - `tasks/shared/ci_timing/record.py` —
    `tasks: Reading[tuple[TaskRecord, ...]]`
  - `tasks/shared/ci_timing/reading.py` — `def unreadable(cls, absent: NotReported) -> Self:`
  - `tasks/shared/ci_timing/accuracy.py` —
    `if isinstance(job.tasks, NotReported):`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reading.py::TestJobRecord::test_a_job_whose_log_is_missing_reports_nothing_its_log_holds`,
  `tests/unit/tasks/shared/ci_timing/test_reading.py::test_a_skipped_job_records_nothing_it_would_have_measured`,
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestOutputs::test_a_task_of_a_job_whose_log_was_not_read_misses_saying_why`

### D86: A lane gives no count for a run that left out a job running it

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; supersedes D56
- **Alternatives**: D56's rule, summing only the admitted jobs; give no
  count whenever any job of the stratum's OS was left out
- **Why**: a lane whose job was left out of a run (it did not complete, or
  ran off the stratum's CPU count) while another job of the OS was admitted
  summed to 0, a false fall in the candidate or a baseline minimum of 0
  that hid a real one. The jobs that run a lane are those of the stratum's
  OS that ran it in any compared run, admitted or not; a run that left any
  of them out gives no count, listed as left out with the job's reason.
  Leaving out every lane whenever any job of the OS was left out would drop
  every macOS lane of a pull-request run, whose push-only macOS jobs are
  always skipped. A run admitting jobs of the OS, none of which ran the
  lane, still counts 0; a lane cut short, or an admitted job whose log was
  not read, gives no count, each listed with the record's reason. A run
  admitting no job of the OS gives no count either, listed with the job's
  reason when a job that runs the lane was left out of it.
- **Cost**: a lane that only ever ran in left-out jobs has no figure at all;
  its jobs are listed as left out.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  - `def lane_count(`
  - `lane_jobs: Mapping[str, frozenset[str]]`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_whose_job_was_left_out_gives_no_value`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_cut_short_by_a_failing_sibling_gives_no_value`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_log_was_not_read_gives_no_task_or_lane_value`

### D87: A value the record does not report is listed as left out with the record's reason

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; refines D62
- **Alternatives**: drop such a value silently, as before; a left-out
  reason per record reason
- **Why**: a job time, task time, lane count or task list the record holds
  as not reported was skipped with no left-out entry, so an arm could fall
  below 5 runs or shift its median with no reason in the report. Each is
  now a left-out entry, `the run does not report the value`, naming the
  figure and job, with the record's own reason in `not_reported`. A path
  not reported carries its reason the same way.
- **Cost**: the comparison document's left-out entries gain a
  `not_reported` field, null for every other reason; reports list more
  entries.
- **Enforced at**:
  - `tasks/shared/ci_timing/comparison.py` —
    `VALUE_NOT_REPORTED = "the run does not report the value"`
  - `tasks/shared/ci_timing/comparison.py` —
    `not_reported: NotReportedReason | None = None`
  - `tasks/shared/ci_timing/comparison_report.py` —
    `why = "" if entry.not_reported is None else f", as {entry.not_reported}"`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out`,
  `tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_value_not_reported_says_why`

### D88: A critical path is reported only when its last job ran and every job on it succeeded

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; supersedes D47
- **Alternatives**:
  - D47's rule, reporting the jobs that ran before a gate that did not
  - leave the path out in the comparison when a path job did not complete
    (cancelled, timed out), admitting failed ones
- **Why**: a path through a job cancelled midway, or a run cut short by a
  failure outside any mise task (checkout, setup, a lost runner), is
  truncated and shorter; with no failed task nothing rejected it, so broken
  candidate runs pulled the median down and could be accepted. A job that
  concluded `failure` stopped early too, so success is required, not just
  completion; the gate runs `if: always()` and fails when a need did, so
  a gate that succeeded vouches for the jobs behind it. Carried-over jobs
  are not on the path and are not judged. The path is `not reported`,
  `the path's last job did not run` or `a job on the path did not
  succeed`, and the comparison lists the run's path as left out with that
  reason. The walls are unchanged: they are read off the gate's and the
  prerelease's own times.
- **Cost**: a red run, baseline or candidate, gives no critical path.
- **Enforced at**: `tasks/shared/ci_timing/job_graph.py` —
  - `def reported_path(self, to: ApiJob) -> Reading[CriticalPath]:`
  - `if any(job.job.conclusion != _SUCCESS for job in on_path):`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::test_a_gate_that_never_ran_has_neither_a_path_nor_a_wall`,
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::test_a_path_through_a_job_that_did_not_succeed_is_not_reported`

### D89: A main run's wall to the gate is not reported when no job the prerelease needs finished

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active
- **Alternatives**: the attempt's start, as before, giving a measured 0
- **Why**: with no finish time among the prerelease's needs there is no
  instant at which the gate was done; a 0 would read as a measured wall.
- **Cost**: none known; every reference run has a need that finished, and
  the offline accuracy check stayed 140/140.
- **Enforced at**: `tasks/shared/ci_timing/job_graph.py` —
  `NotReported(reason=NotReportedReason.NO_GATE_JOB_FINISHED),`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_job_graph.py::TestAMainRun::test_a_gate_none_of_whose_jobs_finished_has_no_wall`

### D90: "Every restore was a full match" is measured only over restores observed in every job that could have one

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; refines D80
- **Alternatives**: skip jobs whose cache is not reported and take `all`
  over the rest, as before
- **Why**: `all` over nothing is true, so a run whose caches were never read
  checked `ok` for a full match no one observed. The figure is unmeasured,
  a `MISS` saying why, when no restore was found, or when a job's cache is
  not reported for a reason other than having no cache to restore (it did
  not run, awaits an approval, or has no cache step). The other
  combinations need no such guard: a value, median, sum, range or each is
  taken over at least one run, each of which must give a value, and a
  count of 0 is a count.
- **Cost**: none known; the offline accuracy check stayed 140/140.
- **Enforced at**: `tasks/shared/ci_timing/accuracy.py` —
  - `return Unmeasured("no cache was restored in the run")`
  - `elif job.rust_cache.reason not in _NO_CACHE_TO_RESTORE:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestEveryRestoreFullMatch::test_a_run_restoring_no_cache_is_not_measured`,
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestEveryRestoreFullMatch::test_a_job_whose_cache_is_unknown_leaves_it_unmeasured`,
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::TestEveryRestoreFullMatch::test_a_job_with_no_cache_to_restore_does_not_count`

### D91: The holder lookup's branch and event are percent-encoded into its query

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; refines D38
- **Alternatives**: interpolate them raw, as before; `urlencode` the whole
  query, which would also encode the `created` window's `:`
- **Why**: a fork pull request's author chooses `head_branch`, and a ref
  name may hold `&`, `=`, `+`, `%`, `#` or `{owner}`, so a crafted branch
  could add, cut or override query parameters, or have `gh api` expand a
  placeholder, and change which runs the holder lookup sees. Each value is
  quoted with nothing left safe; the saved path is unchanged.
- **Cost**: none known; every saved copy's branch (`main` and `PP-…` names)
  encodes to itself, so recorded endpoints are unchanged.
- **Enforced at**: `tasks/shared/ci_timing/concurrency_wait.py` —
  `f"&branch={quote(self.branch, safe='')}"`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_concurrency_wait.py::TestHolderLookupRequests::test_the_branch_and_event_are_encoded_into_the_query`

### D92: A commit that names a saved file must be a 40-hex SHA

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active
- **Alternatives**: trust the API's `head_sha` and the manifest's
  `workflow_commit`, as before
- **Why**: both become a path component, `workflow/<commit>.yml`, so a value
  holding `/` or `..` would read or write outside the copy. An attempt whose
  `head_sha` is not 40 lowercase hex digits is refused as unreadable, and a
  manifest whose `workflow_commit` is not is an unreadable manifest. The
  merge commit read from the logs was already held to the same pattern,
  now shared.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/shared/ci_timing/api_resources.py` — `COMMIT_SHA_PATTERN = "[0-9a-f]{40}"`
  - `tasks/shared/ci_timing/run_copy.py` —
    `workflow_commit: Annotated[str, Field(pattern=f"^{COMMIT_SHA_PATTERN}$")]`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestFetchRunCopy::test_a_head_commit_that_is_not_a_sha_is_refused`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_a_manifest_of_another_shape_is_unreadable`

### D93: A run attempt given more than once is refused

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active
- **Alternatives**: count it once, silently
- **Why**: `<id>` and `<id>/<attempt>`, or the same run in both arms, each
  counted toward the 5-run minimum, so 3 runs could be judged as 5. A
  repetition is an operator's slip, so it is refused naming the run rather
  than quietly corrected. Two attempts of one run are two run attempts and
  both count.
- **Cost**: none known.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  `def _refuse_repeated_runs(records: Sequence[CiRunRecord]) -> None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs`

### D94: Layout 1 is pinned by golden copies and checked against each manifest

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; refines D3
- **Alternatives**: rely on fetch and read changing together, as before; a
  hand-written table of templates asserted in a test
- **Why**: layout 1 was the sum of path templates, page sizes and the
  holder lookback in two modules, never checked against what a copy
  recorded, and every test copy was made by the current fetch, so changing
  any of them without a new layout version passed every test and would
  misread preserved copies, the only source once logs expire. Two golden
  copies are checked in: the `main` fixture run (attempt listing, logs zip,
  workflow, holder lookups) and a synthetic re-run awaiting approval
  (every-attempt listing, per-job logs), together using every template.
  Each must read back to the record beside it, and fetching its run from
  responses keyed by the endpoints its manifest records must save the same
  files and manifest. `RunCopy.open` also refuses a copy whose manifest
  records other paths, endpoints or accept headers than this checkout
  derives, and refuses a newer layout with its remedy as a fetch does.
- **Cost**: a record schema change regenerates the golden records; a layout
  change needs a new version and a new golden copy.
- **Enforced at**:
  - `tasks/shared/ci_timing/run_copy.py` — `def _refuse_another_layout(`
  - `tasks/shared/ci_timing/run_copy.py` —
    `_refuse_a_newer_layout(directory)` in `_read_manifest`
  - `tests/unit/tasks/fixtures/ci-timing/layout-v1/`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestLayoutVersion1::test_a_preserved_copy_reads_back_to_its_record`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestLayoutVersion1::test_a_fetch_makes_the_requests_and_saves_the_files_it_recorded`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_a_manifest_recording_other_requests_is_unreadable`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_a_copy_of_a_newer_layout_names_the_remedy`

### D95: Exact decimals, the median and paging each live in one place

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; refines D59 and D38, whose rules are unchanged
- **Alternatives**: keep the copies, as before
- **Why**: the exact median and `Fraction(str(value))` were written in both
  the comparison and the accuracy check, and the read-pages-until-a-short-
  page loop three times with two page-size constants, so a fix to one
  could miss the others. `exact_arithmetic.py` holds `exactly` and
  `median`; `paging.py` holds `PER_PAGE` and `entries_up_to_a_short_page`,
  which the saved and fetched job listings and the holder lookup use. The
  holder lookup's request filter, used only by tests, moved into them.
  The layout 1 golden copies pin that the requests are unchanged.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/shared/ci_timing/exact_arithmetic.py` — `def exactly(value: object) -> Fraction:`
  - `tasks/shared/ci_timing/paging.py` — `def entries_up_to_a_short_page[T](`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExactSpread::test_an_even_number_of_values_takes_the_mean_of_the_middle_two`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestLayoutVersion1::test_a_fetch_makes_the_requests_and_saves_the_files_it_recorded`

### D96: A reference figure's output fields are typed, and a missing queue split says why

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active; refines D80
- **Alternatives**: coerce an output's `job` and read its other fields
  untyped, as before; give the record's `queue_split` a reading for a job
  that did not run
- **Why**: a TOML slip such as `task = 3` or `job = 1.5` surfaced as a
  `MISS` that looked like a measurement; it is now refused on loading,
  naming the field. A queue split absent for a job that did not run was
  reported as "in no concurrency group"; the record keeps `None` for both
  (D43, a value that does not apply), and the check now says which.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/shared/ci_timing/accuracy.py` — `def optional_text(`
  - `tasks/shared/ci_timing/accuracy.py` —
    `if job.queue_split is None and not job.ran:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_reference_figures.py::test_an_output_field_of_the_wrong_type_is_refused_naming_it`,
  `tests/unit/tasks/shared/ci_timing/test_accuracy.py::test_a_job_without_a_queue_split_says_why`

### D97: An experiment's repetitions are values of one figure per slug and OS

- **Decided in**: review (the coordinator's decision, 2026-12-21, found
  while refining PP-1043)
- **Status**: active
- **Alternatives**: leave figures keyed by the job's display name and have
  PP-1015's harness name its jobs to suit; have `measure:ci-run` fold a
  run's repetitions into one job record
- **Why**: PP-1015's harness names each repetition of the job under test
  `<slug> / <arm> / <os> / rep <n>` and each gate job
  `<slug> / <arm> / gate / attempt <n>`, one workflow run per attempt with
  a repetitions matrix. Keyed by display name, the arms shared no figure
  and every repetition was a figure of its own, so every experiment
  comparison gave too few runs or an unknown figure. A repetition is now one
  value of the figures of `<slug> / <os>` (`job:<slug> / <os>`,
  `task:<slug> / <os>/<task>[#<step>]`, `crates:…`, and
  `lane:<slug> / <os>/<leaf>` counted per repetition), so five repetitions
  in one run are five values and a top-up adds to its arm. Gate jobs give
  no figure, are never left out and fail no candidate. The patterns mirror
  PP-1015's slug pattern, arms and name templates, pinned against a name
  rendered from its template. The decision rule is unchanged, and
  pull-request and `main` runs, whose job names never take this shape, are
  compared as before.
- **Cost**: the name shape is mirrored, not shared; a change to the
  harness's job names must be made here too.
- **Enforced at**:
  - `tasks/shared/ci_timing/experiment_jobs.py` — `def repetition_figure(job: str) -> str | None:`
  - `tasks/shared/ci_timing/comparison.py` — `def _lane_samples(run: _ComparedRun) -> Iterator[_LaneSample]:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_experiment_jobs.py::TestRepetitionFigure::test_a_generated_repetition_is_a_value_of_its_slug_on_its_os`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns`

### D98: A run given as one arm that holds the other arm's repetitions is refused

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active
- **Alternatives**: count each repetition in the arm its name says,
  whichever arm its run was given as; leave the repetition out of its
  figure with a reason
- **Why**: an experiment repetition's job name says its arm. A repetition
  counted in the other arm would quietly mix the arms and could move a
  verdict, and a run given as the wrong arm is a mistake in the command,
  not a property of the run. `measure:compare-ci` refuses the comparison
  before reading any figure, naming the run, the arm it was given as and the
  job, in both directions. Pull-request and `main` runs, whose job names say
  no arm, are unaffected.
- **Cost**: a run holding repetitions of both arms can never be compared;
  the harness never produces one.
- **Enforced at**:
  - `tasks/shared/ci_timing/experiment_jobs.py` — `def repetition_arm(job: str) -> str | None:`
  - `tasks/shared/ci_timing/comparison.py` — `def _refuse_misplaced_repetitions(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it`,
  `tests/unit/tasks/shared/ci_timing/test_experiment_jobs.py::TestRepetitionArm`

### D99: The mirrored name patterns are pinned against the harness's own generator

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active
- **Alternatives**: import the harness's templates into
  `tasks/shared/ci_timing/`; keep pinning against hand-written names
- **Why**: D97 mirrors the harness's name templates rather than sharing
  them, so that `tasks/shared/ci_timing/` keeps importing nothing from
  outside `tasks/shared/`. With the harness now on the branch, a test
  generates real experiment workflows from `main.yml` with
  `experiment_workflow` for every supported job, each of its OSes and both
  arms, renders each repetition's name as GitHub would for several
  repetitions, and checks it parses to the expected slug, OS and arm; it also
  checks every generated gate job's name, for several attempts, is
  recognised as a gate. Altering the harness's repetition or gate name
  template fails it, so the mirror cannot drift unnoticed.
- **Cost**: the test depends on both packages and on `main.yml`, so a job
  added to `main.yml` widens it.
- **Enforced at**:
  - `tasks/shared/ci_timing/experiment_jobs.py` — `_REPETITION = re.compile(`
  - `tasks/shared/ci_timing/experiment_jobs.py` — `_GATE = re.compile(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_experiment_jobs.py::TestTheHarnessesJobNames`,
  `tests/unit/tasks/shared/ci_timing/test_imports.py::test_nothing_is_imported_from_tasks_outside_the_shared_package`

### D100: Runs mixing slugs or OS labels are compared as separate figures, not refused

- **Decided in**: review (the coordinator's decision, 2026-12-21)
- **Status**: active
- **Alternatives**: refuse a comparison whose experiment runs hold more
  than one slug or OS label
- **Why**: each slug and OS label already gives figures of its own and is
  never pooled with another, so mixing them cannot move a figure's values;
  the figure under test names the one that matters. Refusing would add a
  rule without protecting any figure. The README states it.
- **Cost**: a comparison given unrelated experiments reports their figures
  alongside; the reader must look at the figure under test.
- **Enforced at**:
  - `tasks/shared/ci_timing/experiment_jobs.py` — `def repetition_figure(job: str) -> str | None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure`,
  `tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure`
