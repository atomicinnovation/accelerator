---
type: "pr-description"
id: "319"
title: "[PP-1020] Build a CI timing tool that records and compares GitHub Actions runs"
date: "2026-12-21T01:03:01+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1020"
parent: "work-item:PP-1020"
relates_to: ["work-item:PP-1014", "work-item:PP-1045", "work-item:PP-1046", "work-item:PP-1029", "work-item:PP-1027"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/319"
pr_number: 319
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
revision: "311b308895b15bb3612618025fd7a7bae8abd899"
repository: "accelerator"
last_updated: "2026-12-21T02:09:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1020] Build a CI timing tool that records and compares GitHub Actions runs

## Summary

Adds the CI timing tool that the PP-1014 CI-speed epic depends on. It
reads a GitHub Actions run through the API into a saved copy, builds a
record from that copy showing where the run's time went, and compares a
baseline set of runs with a candidate set under the epic's decision rule.
Every CI change after this one can be judged on measured figures instead
of figures taken by hand. A third task checks the tool against every
figure in the research's reference-runs appendix: 140 of 140 match.

## Changes

The tool lives in `tasks/shared/ci_timing/`. `tasks/measure.py` exposes it
as three operator-run mise tasks.

- **Counted transport.** Every request is one `gh api` call made through
  `CountingTransport`. Every task ends by printing
  `API requests: <n>` to stderr, whether it succeeds or refuses, so
  stdout carries only the report. All modules are pure except
  `gh_api.py`, and `test_imports.py` enforces that.
- **Saved copies and offline rebuild.** `measure:ci-run` saves GitHub's
  raw responses byte for byte under
  `.accelerator-measure/ci/<run-id>/attempt-<n>/`: the attempt, the job
  pages, the log zips (or per-job logs), the workflow file at the commit
  that actually ran, and the concurrency holder lookups. `copy.json` is
  the manifest, written last, with fixed fields at `layout_version: 1`
  (PP-1029 preserves copies under it).
  - An interrupted fetch resumes by requesting only what is missing.
  - A complete copy of a completed run costs no requests. Online, a
    provisional copy has its attempt and jobs listing fetched again.
  - `--offline` rebuilds the same record bytes with no requests.
  - A `--copies` root other than the default is read-only.
  - Layout 1 is pinned by two golden copies under
    `tests/unit/tasks/fixtures/ci-timing/layout-v1/`. Each must read back
    to the record beside it, and re-fetching it must make the same
    requests and save the same files. A copy whose manifest records
    other requests than this checkout would make is refused.
  - A `head_sha` or workflow commit that is not a 40-hex SHA is refused
    before it becomes a path.
- **The per-run record.** The record is versioned JSON built from the
  copy alone. It covers:
  - **Per job:** OS and runner labels, CPU count, queue and execution
    times, conclusion.
  - **Per step:** execution time and the command it ran.
  - **Per mise task:** its `Finished in` time and outcome, the distinct
    third-party crates it compiled, and each cargo build it ran.

  A value that applies but cannot be read is recorded as `not reported`
  with a reason, never dropped. That includes the tasks and lanes of a
  job whose log could not be read. Carried-over jobs in re-run attempts find
  their logs in the zip of the attempt that ran them. A pull-request run
  reads the workflow file of its merge commit, falling back to the head
  commit's.
- **Test identities across six runner formats.** Each lane records the
  tests it ran, the count, and the count its runner reported. Parsers
  cover pytest `-v` (including xdist), nextest, libtest, `node --test`
  TAP, Playwright `list` and Vitest `verbose`. They handle these quirks:
  - libtest binaries printed out of order
  - flaky-then-failing nextest output
  - Vitest titles that span several lines
  - a mid-log byte-order mark
  - colour codes in CI output

  The `dot`-reporter Playwright lanes and the default-reporter Vitest lane
  give counts only, with identities recorded as not reported.
- **Critical paths and the lock-wait/runner-queue split.** The tool builds
  the job graph from the workflow's `needs` and records each run's
  critical path with its execution time, runner queue and lock wait. Walls
  depend on the run type:
  - **Pull-request runs:** the wall to `CI passed`.
  - **`main` runs:** the wall to the gate and the wall to the published
    prerelease.

  A path is reported only when its last job ran and every job on it
  succeeded, so a run cut short gives no path.

  For a job that waited on a concurrency group, the holder lookups find
  the job holding the lock. The tool then splits the job's queue time
  into lock wait and runner queue, naming the holder. The branch and
  event are percent-encoded into the lookup's query.
- **Rust cache and qualification.** Each job records the `rust-cache`
  keys it restored, whether each was a full match, and whether it saved.
  Each run records whether it qualifies and lists every reason it does
  not:
  - the result is not green
  - a required job did not complete or is missing from the run
  - a macOS job ran without 3 CPUs, or with no reported CPU count
  - there is no required-checks gate
  - an approval is still pending
- **`measure:compare-ci` and the decision rule.** Compares baseline runs
  with candidate runs within one stratum (`--os ubuntu|macos|macos-intel`,
  plus `--cpus` for `macos`) on one figure under test (`job:`, `task:` or
  `critical-path`). Each arm reports the median, minimum and maximum,
  computed exactly from the decimals in the logs. The rule:
  - An arm with fewer than 5 counted runs gives **too few runs**, and
    nothing is judged.
  - A job or the critical path regresses when the candidate median is
    above the baseline maximum.
  - A task's time or crates regress when the candidate median is more
    than 5% above the baseline median. Exactly 5% is not a regression;
    any rise from zero is.
  - A lane regresses when its count falls. A run that left out a job
    running the lane gives no count for it, rather than 0.
  - **A candidate with any failed task is never accepted.** That holds
    for every candidate run supplied, including one `--qualifying-only`
    left out. The arm is rejected and the task and run are named.
  - Otherwise the verdict is **accepted** when the candidate median is
    below the baseline minimum, and **within noise** when it is not.

  Every left-out run, job, critical path or value is listed with its
  reason. A value the record does not report is listed with the
  record's own reason. A run attempt given more than once is refused.

  For PP-1015's experiment runs, each repetition of the job under test
  (`<slug> / <arm> / <os> / rep <n>`) is one value of the figures of
  `<slug> / <os>`, in its arm, whichever run it landed in:
  `job:<slug> / <os>`, `task:<slug> / <os>/<task>[#<step>]`,
  `crates:<slug> / <os>/<task>[#<step>]` and `lane:<slug> / <os>/<leaf>`
  (counted per repetition). Five repetitions in one run are five values,
  and a top-up attempt adds to its arm. Gate jobs give no figure. A run
  given as one arm that holds a repetition of the other is refused,
  naming the run and the job. Two slugs or two OS labels are never
  pooled; they give separate figures rather than a refusal. A test
  generates real experiment workflows with PP-1015's own generator and
  checks these name patterns parse every job it names, so the mirrored
  patterns cannot drift from the harness.
  `--json` prints the versioned comparison document instead.
- **Failure attribution with signatures.** A failed job's record names:
  - the failing step
  - the first failing mise task in it
  - for a lane, the first failing test
  - the cause: the first matching signature in
    `failure_signatures.toml`, or `unmatched` with its `##[error]` lines
    and the 10 lines before them

  The record also stores the signatures file's SHA-256.
- **`measure:check-ci-accuracy`.** `reference_figures.toml` maps every
  figure in the PP-1014 reference-runs appendix to a selector, an
  expected value and a tolerance, or to an allowed reason for leaving it
  out. A unit test tokenises the appendix and requires each figure to
  have exactly one entry. The check reads every reference run and prints
  one line per figure (`ok`, `MISS`, `UNMAPPED`, `UNALLOWED` or
  `UNREADABLE`) plus a tally. It exits 1 if any figure fails.
- **Runs awaiting approval are read provisionally (D81).** The tool reads
  a run whose only unfinished jobs are waiting on an environment approval
  (a prerelease's `Approve release` job). It fetches per-job logs, marks
  the copy and the record as provisional, and replaces the copy once the
  run completes. Every other unfinished run is refused.
- **Small support changes:** `atomic_write_bytes` in
  `tasks/shared/files.py`, and the CI-timing documentation in
  `tasks/README.md`.

## Context

- Work item: `meta/work/PP-1020-build-the-ci-timing-tool.md` (child of the
  PP-1014 CI-speed epic, which calls it E0). It builds on PP-1045, now on
  `main`, which makes every job report its CPU count and every lane name
  each test it runs. PP-1046 builds the release estimate on top of it.
- Research: `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- Plan: `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`. The
  Decision Log runs from D1 to D96.
- Plan review:
  `meta/reviews/plans/2026-12-20-PP-1020-build-the-ci-timing-tool-review-1.md`
- Validation:
  `meta/validations/2026-12-20-PP-1020-build-the-ci-timing-tool-validation.md`

**User decisions made during implementation:**

- **Option A (D81).** Read a run waiting only on an environment approval,
  provisionally, rather than refusing it until GitHub fails the approval
  after 30 days. Six reference prereleases are in this state.
- **The exact request bound (D82).** A cold accuracy check may make at
  most 500 requests plus, for each run read provisionally, its per-job
  log requests and holder lookups. This replaces a blanket figure that
  would hide a regression in what completed runs cost.

**Fences:** `measure:ci-run`, `measure:compare-ci` and
`measure:check-ci-accuracy` need network access and a `gh` login, so they
are kept out of `check`, `default` and every workflow. `test_mise.py`
enforces the first two. A guard in `test_workflows.py` covers the
workflows, keyed on the invoke target so it also catches an alias.

## Testing

- [x] Bare `mise run` exits 0 on the branch rebased onto current `main`
  (7600 tasks tests passed).
- [x] Live accuracy check: **140/140** figures `ok`. The cold check made
  **599** requests, within D82's exact bound of 500 + 144 job logs + 130
  holder lookups = **774**. It judged 139 figures `ok`; the last was
  `UNREADABLE` because of a GitHub HTTP 502. A follow-up live read made
  20 requests and judged 140 `ok`.
- [x] Offline accuracy check (`--offline`, with `GH_TOKEN=bogus`):
  **140/140**, `API requests: 0`.
- [x] Live checks:
  - **Run 49881498629** (pull request):
    - Read for 5 requests; the re-read and `--offline` cost 0.
    - The attempt-1 zip is byte-identical to `gh api`'s.
    - Every lane's count equals its runner's, with `test:unit:cli` at
      8847 on ubuntu.
    - `test:unit:visualiser` splits into its two passes.
    - Rust-cache keys `0a1b5451` and `b9c20090` restore with a full
      match.
  - **Run 50676436259** (PP-1045's pull request, attempt 2): 7 requests.
    - Every lane's count equals its runner's, and every lane names as
      many tests as it counts. This covers Vitest 2723, Playwright 355,
      nextest 8847/8848 and pytest 6880.
    - Every job reports its CPU count.
    - This run surfaced the multi-line Vitest title fix.
  - **Run 48501144593/1** (`main`, prerelease):
    - Lock wait 86.4 min and runner queue 5.05 min, with holder
      149009682350, matching the appendix.
    - A fresh read made 28 requests, equal to the 28 files listed in
      `copy.json`.
  - Also checked: runs 49686152022 and 49722960117 (qualification
    reasons) and the seven November prereleases (failure attribution).
- [x] Mutation checks:
  - Disabling both too-few-runs guards turns the strengthened arm-of-4
    test red.
  - Ignoring either end of a range in `accuracy.py` turns the matching
    parametrised case red.
  - Counting a job awaiting approval as unfinished fails 8
    `TestAwaitingApproval` tests.
  - Never keeping a still-awaiting copy, and never refetching a saved
    copy, each fail their pinning tests.
  - The Phase 4 pair `TARGET_DID_NOT_RUN` / `NO_JOB_RAN` was checked the
    same way.

  Every mutation was restored, and the suites were green afterwards.
- [x] After the review fixes: bare `mise run` exits 0 (7663 tasks tests
  passed), and the offline accuracy check is **140/140** `ok`, line for
  line as before, with `API requests: 0`. The Phase 6 comparison checks
  were re-run offline; their changes are recorded in the plan.
- [x] After the experiment-run follow-ups (D98 to D100): bare `mise run`
  exits 0 on the branch rebased onto `main` with PP-1015's harness (8855
  tasks tests passed), and the offline accuracy check is **140/140** `ok`
  with `API requests: 0`.
  Mutation checks: dropping either arm's check turns its direction red,
  and altering the harness's repetition or gate name template turns the
  drift test red.
- [ ] **Follow-up cold check after 15 January 2027.** The six provisional
  prereleases complete between about 4 and 15 January 2027, when GitHub
  fails their pending approvals. After that, re-run a cold
  `mise run measure:check-ci-accuracy`. It should replace the provisional
  copies and cost about 468 requests, under 500.

## Notes for Reviewers

- **Where to start.** Begin with `tasks/README.md` ("CI timing"), then
  `record.py` for the shape of the record, `run_copy.py` for fetching and
  resuming, and `comparison.py` for the decision rule.
  `reference_figures.toml` and the large fixtures are mostly data.
- **Validation fix (D83).** Validation found that a required job missing
  from the run entirely gave no reason, so the run could qualify. Required
  jobs now come from the gate's `needs`, and a missing job is named as not
  completing. Re-reading every saved copy gave the same qualification as
  before.
- **Log expiry.** The appendix's runs' logs expire from mid-February to
  mid-March 2027. PP-1029 preserves the reference copies; after that,
  check against them with `--offline --copies <root>`.
- **Review response (`meta/reviews/prs/319-review-1.md`).** Each fix
  started from a failing test and was mutation-checked; the decisions
  are D84 to D96. The offline accuracy check stayed 140/140 `ok`, line
  for line, after every fix. Two changes alter what a comparison
  reports. The same runs can no longer be both arms (D93). The lanes of
  a left-out job are now listed as left out (D86), along with each
  value the record does not report (D87). The plan's Phase 6 notes
  record the re-run checks.
- **Pinned `gh`.** The adapter relies on two behaviours of the pinned
  `gh`: `gh api` writes a zip to a pipe unchanged, and a 404 prints
  `(HTTP 404)` on stderr. A pin bump must keep both.
