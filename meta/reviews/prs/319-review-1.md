---
type: "pr-review"
id: "319-review-1"
title: "[PP-1020] Build a CI timing tool that records and compares GitHub Actions runs"
date: "2026-12-21T01:09:26+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:319"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "security", "test-coverage", "code-quality", "architecture", "standards", "documentation"]
review_number: 1
pr_number: 319
tags: []
last_updated: "2026-12-21T01:09:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #319 - [PP-1020] Build a CI timing tool that records and compares GitHub Actions runs

**Verdict:** COMMENT

A carefully built, well-decomposed tool: the network boundary is narrow and counted, the decision rule's boundaries (strict below-baseline-minimum acceptance, exactly 5% not a regression, any rise from zero is, exactly 5 runs judged, exact Fraction medians) are correct and pinned by tests on both sides, credentials never leave `gh`, and the accuracy tolerances are inclusive in exact arithmetic. The risk sits where runs and jobs are *admitted* to a figure: several paths turn a missing or incomplete value into a convincing number (a lane count of 0, a truncated critical path, a vacuous "full match") or drop it without a left-out entry, and `--qualifying-only` lets a candidate with a failed task be accepted. None blocks merging, but several can flip a verdict and deserve fixing before the tool judges real CI changes.

### Cross-Cutting Themes

- **Missing values become plausible figures** (flagged by: correctness, code-quality, documentation) — a lane whose job was left out counts 0 (`comparison.py:336`), an unreadable job log looks like a job that ran no lanes (`reading.py:103`), an incomplete run still yields a critical path (`comparison.py:309`), `every-restore-full-match` is vacuously true (`accuracy.py:255`), and unreported job/task/lane values vanish with no left-out entry. The tool's own principle ("a value that applies but cannot be read is recorded as not reported, never dropped") is upheld when the record is built but not consistently when it is consumed.
- **The failed-task rule has a hole under `--qualifying-only`** (flagged by: correctness) — a red candidate run is left out before failed tasks are collected, so "a candidate with any failed task is never accepted" does not hold in that mode. This is a recorded decision (D57) but it contradicts the epic's rule as stated.
- **The persisted copy contract is implicit** (flagged by: architecture, security) — layout v1 is the sum of path templates and paging constants in two modules, never checked against what `copy.json` recorded, with no golden copy; and path components from `head_sha`/`workflow_commit` are not validated. Preserved copies become the only source once logs expire in Feb–Mar 2027.

### Tradeoff Analysis

- **Strictness vs. operator friction**: making every unreported value a left-out entry (and rejecting on failures in non-qualifying runs) will produce more `too few runs` / `rejected` verdicts and more reruns. Recommended anyway: a false accept is far costlier to the epic than a rerun, and the left-out list already names what to rerun.

### Strengths

- ✅ `ApiTransport` is a one-method Protocol, `CountingTransport` decorates it, `wiring.py` is the single composition root and `test_imports.py` enforces it; every refusal is a typed `CiTimingRefusedError` and `API requests: <n>` is printed on every path.
- ✅ Decision-rule arithmetic is exact (`Fraction(str(value))`, exact even-count median) and every comparison boundary is tested on both sides; a failed task outside the stratum still rejects.
- ✅ `gh api` runs with list argv and no shell; run ids/attempts are parsed to ints before reaching paths; job-log zips are read in memory (no zip-slip); merge-commit SHAs from logs are hex-validated.
- ✅ Fetching is resumable and idempotent with `copy.json` written last; an unreadable run degrades to `UNREADABLE` rather than aborting the accuracy check.
- ✅ Runner-report parsers are tested against captured real output, including out-of-order libtest binaries, multi-line Vitest titles, mid-log BOMs and flaky-then-failing nextest.
- ✅ The network tasks are fenced out of `check`, `default` and every workflow, keyed on invoke targets so aliases are caught.

### General Findings

- 🔵 **Correctness**: `job_graph._main_path` reports `wall_to_gate_seconds` as a measured 0 when none of the prerelease's needs has a finish time (`default=walls.start`), instead of not reported.
- 🔵 **Code Quality**: comparison.py and accuracy.py handle `NotReported` inconsistently — agree one rule (surface with a reason, or exclude with a recorded reason).
- 🔵 **Architecture**: `ci_timing` depends on `build_measurement.timeline`/`record_model` for its log kernel and persisted-model base; consider moving them to a neutral `tasks/shared/` module so a local-build change cannot silently alter `copy.json`/`record.json`.
- 🔵 **Documentation**: the `tasks/measure.py` module docstring does not mention the three CI timing tasks.
- 🔵 **Test Coverage**: the carried-over `CI passed` gate on a pull-request re-run (`job_graph._pull_request_path`) has no test.

### Additional Findings

- 🔵 `tasks/shared/ci_timing/comparison.py:599` — Duplicate run references (`<id>` and `<id>/<attempt>`, or the same run in both arms) count as separate runs toward the 5-run minimum (correctness)
- 🔵 `tasks/shared/ci_timing/comparison.py:102` — `--cpus 0` refusal is untested (test-coverage)
- 🔵 `tasks/shared/ci_timing/concurrency_wait.py:188` — An incomplete jobs lookup (some run's jobs pages missing) is not pinned (test-coverage)
- 🔵 `tasks/shared/ci_timing/concurrency_wait.py:150` — The 1000-run cap and `updated_at == created_at` boundaries are untested (test-coverage)
- 🔵 `tasks/shared/ci_timing/api_resources.py:60` — `head_sha` / `CopyManifest.workflow_commit` used as path components without hex validation (security)
- 🔵 `tasks/shared/ci_timing/reading.py:209` — `queue_split = None` means both "no concurrency group" and "job did not run"; accuracy then says "no concurrency group" (code-quality)
- 🔵 `tasks/shared/ci_timing/run_copy.py:221` — Three copies of the read-pages-until-short loop, two with out-parameters; per-page constant defined twice (code-quality)
- 🔵 `tasks/shared/ci_timing/accuracy.py:657` — Exact median and `Fraction(str(...))` duplicated between accuracy.py and comparison.py (code-quality)
- 🔵 `tasks/shared/ci_timing/concurrency_wait.py:202` — `holder_lookup_requests` is used only by tests (code-quality)
- 🔵 `tasks/shared/ci_timing/comparison.py:298` — `critical_path_seconds` and `_admitted` append to `left_out` as a side effect (code-quality)
- 🔵 `tasks/shared/ci_timing/accuracy.py:488` — `job`/`step`/`task`/`compiling`/`counting` in reference figures are coerced or unchecked, so a TOML typo surfaces as a MISS (code-quality)
- 🔵 `tasks/shared/ci_timing/run_copy.py:212` — "Pure except gh_api.py" holds for the network only; run_copy.py mixes filesystem I/O into copy derivation (architecture)
- 🔵 `tasks/shared/ci_timing/read_path.py:21` — The no-network rule is repeated as two flags in two modules instead of enforced by the transport (architecture)
- 🔵 `tasks/shared/ci_timing/run_copy.py:484` — The newer-layout refusal with its remedy runs only on the fetch path, not for read-only preserved copies (architecture)
- 🔵 `tasks/README.md:1093` — Lane-count rule described more narrowly than `_lane_count` implements it (documentation)
- 🔵 `tasks/measure.py:3966` — `--record` help says "beside the copy", wrong when `--copies` names another root (documentation)
- 🔵 `tasks/README.md:1099` — The `--json` field list omits `qualifying_only` (documentation)
- 🔵 `tasks/README.md:990` — Prose lines 968, 969, 990 and 1027 exceed 80 columns (standards)
- 🔵 `tasks/README.md:1134` — Work-item IDs (PP-1029, PP-1014) introduced into tasks/README.md (standards)
- 🔵 `mise.toml:502` — `measure:check-ci-accuracy` description names PP-1014 (standards)
- 🔵 `tests/unit/tasks/shared/ci_timing/test_cpu_count.py:1` — Test docstrings (also test_lanes.py:6) reference PP-1045 (standards)

---
*Review generated by /review-pr*

## Inline Comments

### `tasks/shared/ci_timing/comparison.py:598` — --qualifying-only drops failing candidate runs before the failed-task check
**Severity**: major | **Confidence**: high | **Lens**: correctness

🟡 **Correctness**

`failing = _failing_tasks(candidate_runs)` reads only the runs `compared_runs` kept. With `qualifying_only=True`, a candidate run with a red result is removed at line 275 as `RUN_DOES_NOT_QUALIFY` — and a run with a failed mise task is almost always red. Its failed tasks never reach `failing_candidate_tasks`, so with 5 remaining green, faster runs the verdict is **accepted**.

**Impact**: The epic's rule is that a candidate with any failed task is never accepted. Under `--qualifying-only` the failed-task rule becomes effectively a no-op, since qualification already removes every run that could trigger it. D57 records this as deliberate, but it contradicts the rule as the epic states it.

**Suggestion**: Collect failed tasks from every supplied candidate record (`_failing_tasks` over all candidate records, not just the compared ones), and add a test: `qualifying_only=True`, 5 faster qualifying runs plus a sixth non-qualifying run with a FAILED task → `REJECTED`.

---

### `tasks/shared/ci_timing/comparison.py:336-367` — A lane whose job was left out counts 0; unreported values vanish with no left-out entry
**Severity**: major | **Confidence**: high | **Lens**: correctness, code-quality

🟡 **Correctness**

`_lane_count` sums over `run.admitted_jobs` only and returns 0 when no admitted job ran the lane and none had a failed task. If the lane's job was left out by the stratum (did not complete, or in a `macos` stratum ran at another CPU count / none reported) while another job of the OS was admitted, the run records lane count **0** rather than no value. The existing SKIPPED-job test passes only because that run has no admitted job at all.

Impact: one cancelled or off-CPU lane job in a candidate run gives `LOWEST_COUNT_FELL`/`ABSENT_FROM_THE_CANDIDATE` and a false **rejected**; in the baseline it pulls the minimum to 0 and hides a real drop in the candidate. Suggestion: give no value for the run when a job of the stratum's OS was left out (mirroring the failed-task rule), with a two-macOS-job test where the lane's job ran at the wrong CPU count.

🟡 **Code Quality**

Separately, `_add_job_figures` skips a job whose `execution_seconds` or a task whose `finished_in_seconds` is not `Reported`, and `_lane_count` returns `None` for an unreported count or a failed sibling task — all without a `LeftOut` entry, unlike every other exclusion. An arm can shrink below 5 or shift its median with no reason in the report. Record a `LeftOut` (e.g. `FIGURE_NOT_REPORTED`) for each skipped value.

---

### `tasks/shared/ci_timing/comparison.py:309-322` — Critical path is admitted from runs whose path jobs did not complete
**Severity**: major | **Confidence**: medium | **Lens**: correctness

🟡 **Correctness**

`critical_path_seconds` checks only the CPU count of macOS jobs on the path; it skips jobs that did not run and never checks `job.completed`. `job_graph.critical_path_record` reports a path for the gate/prerelease regardless of conclusions, so a run where a path job was cancelled midway, or where a failure outside any mise task (checkout, setup, runner loss) skipped downstream jobs, yields a truncated, shorter critical path. Job figures, by contrast, are left out with `DID_NOT_COMPLETE`.

**Impact**: With `--figure critical-path` and no `--qualifying-only`, broken candidate runs pull the candidate median down; if no mise task failed, nothing rejects them, so the tool can report **accepted** for a candidate that is no faster.

**Suggestion**: Leave the run's critical path out (naming the job) when any job on the path did not complete, or admit only runs whose path target concluded success.

---

### `tasks/shared/ci_timing/reading.py:103-113` — An unreadable log records tasks and lanes as empty, indistinguishable from a job that ran none
**Severity**: major | **Confidence**: medium | **Lens**: code-quality

🟡 **Code Quality**

`_LogReadings.unreadable` reports `cpu_count`, `rust_cache` and `failure` as `NotReported` but leaves `tasks` and `lanes` at their default `()`; on `JobRecord` these are plain tuples, not `Reading`s. A completed job whose log could not be read therefore looks like a job that ran no tasks and no lanes. In an ubuntu stratum `Stratum.reason_to_leave_out` (completion + CPU count only) still admits it, and `_lane_count` sums 0 for it.

**Impact**: A missing log can surface as a lane count of 0 and from there a `LOWEST_COUNT_FELL`/`ABSENT_FROM_THE_CANDIDATE` regression — a convincing but wrong figure rather than a visible gap.

**Suggestion**: Make the log-derived collections `Reading[...]` (or add one `log: Reading[...]` marker on `JobRecord`) and leave such a job out with an explicit reason in comparison.

---

### `tasks/shared/ci_timing/accuracy.py:255-261` — every-restore-full-match skips unreported caches and is true when it has no data
**Severity**: major | **Confidence**: high | **Lens**: code-quality

🟡 **Code Quality**

`_every_restore_full_match` filters out jobs whose `rust_cache` is `NotReported` and returns `all(...)` over the rest, so it is `True` when no job reported its cache or no restore was found. Every sibling measure turns a `NotReported` input into `Unmeasured`; this is the only one typed `-> Value` rather than `Value | Unmeasured`.

**Impact**: The accuracy check can report `ok` for a full-match figure that was never observed — the silently-wrong figure the check exists to catch.

**Suggestion**: Return `Unmeasured` when any job's cache is not reported or no restore exists, and type it `Value | Unmeasured`.

---

### `tasks/shared/ci_timing/run_copy.py:45-64` — Layout v1 is defined implicitly and never checked against what a copy recorded
**Severity**: major | **Confidence**: high | **Lens**: architecture

🟡 **Architecture**

`layout_version: 1` is the contract PP-1029 preserves copies under, but the layout is the sum of path templates in `_jobs_file`, `_logs_file`, `_job_logs_file`, `_workflow_file`, `HolderWindow.runs_page`/`jobs_page`, and the constants `JOBS_PER_PAGE`, `PER_PAGE`, `HOLDER_LOOKBACK`. `RunCopy.open`/`missing_files` re-derive the expected files from current code and compare paths only (line 502); the `endpoint`/`accept` the manifest recorded are never checked. No checked-in copy with a `copy.json` is read back — every test copy is produced by the current `fetch_run_copy`.

**Impact**: Changing a page size, the lookback or a template without bumping `LAYOUT_VERSION` passes every test, because fetch and read change together; preserved copies would then be misread silently (a short page taken as the last, a holder query with a different window). After logs expire in Feb–Mar 2027 the preserved copies are the only source.

**Suggestion**: Check in a small golden v1 copy including `copy.json` that `RunCopy.open` must read, and refuse in `RunCopy.open` when the derived (path, endpoint, accept) set differs from `manifest.files`.

---

### `tasks/README.md:1128-1130` — Re-run request claim is wrong for copies read provisionally
**Severity**: major | **Confidence**: high | **Lens**: documentation

🟡 **Documentation**

The README says a re-run "reads the saved copies for none" and line 995 says "a complete copy costs no request". In `run_copy._fetch_readable_attempt` the early return happens only when `saved.completed`; a provisional (awaiting-approval) copy is never completed, so every online read re-fetches `attempts/{n}` and every jobs page. The PR's own follow-up live read made 20 requests, not 0.

**Impact**: Six reference prereleases are provisional until mid-January; an operator budgeting requests will expect a warm re-run to be free.

**Suggestion**: e.g. "a re-run reads complete copies without a request, but re-fetches each provisional run's attempt and jobs listing unless `--offline`"; and "a complete copy of a completed run costs no request" at line 995.

---

### `tasks/shared/ci_timing/concurrency_wait.py:56` — Attacker-chosen head_branch is interpolated into the runs query without URL-encoding
**Severity**: minor | **Confidence**: medium | **Lens**: security

🔵 **Security**

`HolderWindow.runs_page` interpolates `self.branch` (the run's `head_branch`) and `self.event` straight into the query string. For fork pull requests the author chooses `head_branch`; ref names may contain `&`, `=`, `+`, `%`, `#`, so a branch like `x&created=2000-01-01..2000-01-02` injects or truncates parameters. `gh api` also expands a literal `{branch}`/`{owner}` placeholder in the endpoint.

**Impact**: A crafted branch can change which runs the holder lookup sees, skewing or suppressing the lock-wait/runner-queue split. Bounded to corrupted measurements (read-only GET, same host).

**Suggestion**: Build the query with `urllib.parse.urlencode({...})` or `quote(branch, safe="")`.

---

### `tasks/shared/ci_timing/comparison.py:599-605` — Minimum-runs rule only tested with a short candidate; failing-task precedence under too few runs not pinned
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

Every `TestTooFewRuns` and not-judged case shortens the candidate arm. Mutating `min(len(before.of(...)), len(after.of(...)))` to `len(after.of(...))` here, or the same in `_judge`, passes every test. No test asserts the verdict for a candidate with a failed task *and* too few runs (the code returns `TOO_FEW_RUNS`, failing task listed); moving `_verdict` ahead of the run-count check would also pass.

**Impact**: A baseline left with 4 runs after a left-out run — the usual way to reach 4 — could be judged as if it held 5 without a test failing.

**Suggestion**: Add (1) a 4-run baseline after a left-out run → `TOO_FEW_RUNS`; (2) a `NotJudged` with `baseline_values=4, candidate_values=5`; (3) a 4-run candidate with a failed task → `TOO_FEW_RUNS` with `failing_candidate_tasks` populated.

---

### `tasks/shared/ci_timing/accuracy.py:690-694` — Accuracy COUNT combination never sees a non-matching value or a miss
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

`test_a_count_of_runs_giving_a_value` gives both runs the counted signature and expects 2, so dropping the `value == measured.output.counting` filter, or replacing `count == expected` with `True`, still passes. Likewise `test_the_jobs_before_ci_passed_are_those_that_ran` uses only the macOS selector, where the ubuntu gate is excluded anyway, so deleting `job.name != REQUIRED_CHECKS_GATE` passes.

**Impact**: The accuracy check is what makes the tool's figures trustworthy, and its live run is outside CI, so these gaps are not closed elsewhere.

**Suggestion**: Give one run a different signature (or none) and add a mismatching count asserting `MISS`; add a `jobs-before-ci-passed.count` case whose records include the gate.

---

## Per-Lens Results

### Correctness

**Summary**: The decision rule's boundaries are correct (strict acceptance below the baseline minimum, exactly 5% not a regression, rise from zero is, exactly 5 runs judged, exact even-count median); accuracy tolerances are inclusive in exact arithmetic; request counting counts every `gh` call including failed ones. Three admission issues can flip a verdict.

**Comments**: `comparison.py:336-346` lane counts 0 when its job was left out (major, high); `comparison.py:309-322` critical path admitted from incomplete runs (major, medium); `comparison.py:598` `--qualifying-only` drops failing candidate runs before the failed-task check (major, medium); `comparison.py:599-600` duplicate run references counted twice (minor, medium).

**General Findings**: `job_graph._main_path` reports wall-to-gate 0 when no need finished (suggestion).

### Security

**Summary**: Credentials stay inside `gh`; list-form argv, no shell; ids parsed to ints before paths; zips read in memory. Two small hardening gaps.

**Comments**: `concurrency_wait.py:56` unencoded `head_branch` in the runs query (minor, medium); `api_resources.py:60` `head_sha`/`workflow_commit` not hex-validated before use as path components (suggestion, medium).

### Test Coverage

**Summary**: Decision-rule boundaries are pinned on both sides; parsers, request counting and tolerances are strongly tested. Narrow gaps remain.

**Comments**: `comparison.py:599-605` baseline-side minimum and failing-under-too-few untested (minor); `comparison.py:102-103` `--cpus 0` untested (minor); `concurrency_wait.py:188-199` incomplete jobs lookup unpinned (minor); `concurrency_wait.py:150-162` cap and window-start boundaries (minor); `accuracy.py:690-694` COUNT combination and gate exclusion (minor).

**General Findings**: carried-over PR gate untested (suggestion).

### Code Quality

**Summary**: Well decomposed with typed refusals and an explicit `Reading` vocabulary; the risk is where that vocabulary is consumed.

**Comments**: `comparison.py:336-367` unreported values dropped without left-out (major); `reading.py:103-113` unreadable log gives empty tasks/lanes (major, medium); `accuracy.py:255-261` vacuous full match (major); `reading.py:209-221` ambiguous `queue_split None` (minor); `run_copy.py:221-239` triplicated pagination (minor); `accuracy.py:657-662` duplicated median/exact (minor); `concurrency_wait.py:202-209` test-only function (minor); `comparison.py:298-322` side-effecting queries (suggestion); `accuracy.py:488-497` unchecked output fields (minor).

**General Findings**: inconsistent `NotReported` handling between comparison and accuracy (minor).

### Architecture

**Summary**: The network boundary is well designed and guarded; the persisted copy contract is the weakest point.

**Comments**: `run_copy.py:45-64` implicit, unchecked layout v1 (major); `run_copy.py:212-218` filesystem I/O mixed into derivation (minor); `read_path.py:21-27` no-network rule spread over two flags (minor); `run_copy.py:484-496` newer-layout refusal only on fetch path (minor).

**General Findings**: `ci_timing` depends on `build_measurement` for its log kernel and model base (suggestion).

### Standards

**Summary**: Task registration, package layout and comment discipline follow conventions closely; small deviations.

**Comments**: `tasks/README.md:990` lines over 80 columns (968, 969, 990, 1027) (minor); `tasks/README.md:1134` work-item IDs in README (minor); `mise.toml:502` description names PP-1014 (minor); `test_cpu_count.py:1` / `test_lanes.py:6` docstrings name PP-1045 (minor).

### Documentation

**Summary**: The README and help text match the code on the decision rule, strata, figures, tolerances and roots; one factual error and some narrowness.

**Comments**: `tasks/README.md:1128-1130` provisional re-reads cost requests (major); `tasks/README.md:1093-1094` lane rule narrower than code (minor); `tasks/measure.py:3964-3967` `--record` help wrong with `--copies` (minor); `tasks/README.md:1099-1102` `--json` field list omits `qualifying_only` (suggestion).

**General Findings**: `tasks/measure.py` module docstring omits the CI timing tasks (minor).

---
*Review generated by /accelerator:review-pr*
