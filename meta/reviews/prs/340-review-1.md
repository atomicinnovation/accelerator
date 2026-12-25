---
type: "pr-review"
id: "340-review-1"
title: "[PP-1046] Estimate the release time from prerelease runs, step by step"
date: "2026-12-24T17:56:21+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:340"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "architecture", "code-quality", "test-coverage", "usability", "documentation", "standards"]
review_number: 1
pr_number: 340
tags: []
last_updated: "2026-12-24T17:56:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #340 - [PP-1046] Estimate the release time from prerelease runs, step by step

**Verdict:** COMMENT

The estimate's core holds up. Every source that cannot be timed gives `None` rather than zero, any untimed step anywhere on the path marks the estimate incomplete (so the "at least" total stays a true lower bound), medians are exact Fractions taken only over green prerelease jobs, and the join is tested by identity with record names deliberately unlike definition names. No finding blocks merging. The findings that matter most are a few narrow ways the report can look more trustworthy or more complete than it is: cited allowances print without their "no release has run" caveat, a citation can verify against a failed job, a condition skip pairs today's `if:` with skips recorded under older workflows, and the INCOMPLETE headline mixes counts from two step sets. The rest are test gaps in the longest-branch walk, doc gaps, and duplication.

### Cross-Cutting Themes

- **The INCOMPLETE headline counts two different step sets** (flagged by: correctness, usability, documentation, test-coverage). `timed`/`counted` come from the counted chain, `missing` from every path step. Once the path branches, the headline can read "over 3 of 3 steps; 1 step has no time". No report test covers an untimed step off the counted chain.
- **Borrowed figures read like measurements** (flagged by: usability, correctness). The report drops the citation's `why`, so the three release-only steps (half the total) read as re-read release measurements. The `release:prepare` allowance also cites the slower of the two runs (5051 s) where the identical post-stable step takes the median (4321 s).
- **Three readers of "which tasks does this step run"** (flagged by: architecture, code-quality). `step_identity._tasks_run` (newlines and `&&` only, keeps flags), `baseline_inventory`'s shlex reader, and the fence's `tasks_named_by_step` each split commands differently.

### Tradeoff Analysis

- **Conservative completeness vs readable headline**: D13 (incomplete anywhere means incomplete) is right, and the fix belongs in the wording, not the rule. Count `missing` over the counted chain and add off-chain gaps as their own clause.

### Strengths

- ✅ A closed union of step sources, each with `seconds: Fraction | None`, makes "incomplete" structural. An unmatched step can never quietly count as zero.
- ✅ `incomplete_steps` covers the whole path, not just the counted chain, so an untimed branch that might be the longer one still blocks "complete".
- ✅ `skipped_by` needs no recorded time, at least one recorded skip, and the same condition on every prerelease match. Only green jobs feed the pool, so a failed job's trailing skips cannot pass as condition skips.
- ✅ `_sum_of_task_medians` falls back to `NoRecordedTime` if any part is missing, rather than summing a subset.
- ✅ The citation check needs the stored measurement to equal the re-read one exactly before applying 5% of the measurement. A test (95.2 against 100) tells the two possible tolerance bases apart.
- ✅ The total test pins every counted term. The missing-allowance stanza round-trips through the loader for every identity kind.
- ✅ The pure core takes parsed inputs; `measure.py` does all the I/O. The 5% tolerance, the record lookup and the read-by-reference helper are extracted rather than copied.
- ✅ The strict, versioned allowances loader has refusals that name the file, the allowance position, the step key and the exact fault.
- ✅ The PR description's arithmetic checks out: 5051 + 4321 + 683 + 655 = 10710 s, and the minute conversions match `_duration`.

### General Findings

- 🔵 **Correctness**: The post-stable `prerelease:prepare` runs in the same job and `target/` straight after `release:prepare`'s four-target cross-compile, but takes the median of the prerelease job's first compile. 72.0 of the 180.7 min rests on the second compile costing as much as the first. Nobody has measured this (no release has run), and neither the plan nor the report states the assumption.
- 🔵 **Code Quality / Architecture**: `step_identity._tasks_run`, `baseline_inventory`'s shlex reader and `mise_task_graph.tasks_named_by_step` disagree on separators (`;`, `|`, `||`, line continuations) and flags. A step like `mise run --quiet x` is read one way by the estimate and another by the fence.
- 🔵 **Architecture**: `resolved_allowance` indexes `cited_runs[citation.run]`, relying on `measure.py` having worked out the cited set itself. Another caller (PP-1036's loop) would get a `KeyError` rather than `CitedRunUnavailable`. Expose `runs_cited_by(allowances)` beside `load_release_step_allowances`.

### Additional Findings

- 🔵 `tasks/README.md:1748` — "the longer branch" is chosen on timed steps only, so an incomplete estimate's counted/not-counted split can change once the gaps are filled; the README says "branch", the report says "chain" (documentation)
- 🔵 `tasks/README.md:1754` — "a `run` of only `mise run` lines" undersells the `&&` and ` ::: ` splitting, which a hand-written `tasks = [...]` allowance has to match (documentation)
- 🔵 `tasks/README.md:1767` — the Allowances paragraph omits `format_version = 1`, the quoted decimal strings, the citation's `why`, and the `[allowance.acceptance]` table shape (documentation)
- 🔵 `tasks/README.md:1739` — the synopsis gives `--run <run-id>/<attempt>`, where the section and its siblings use `<run-id>[/<attempt>]` (standards)
- 🔵 `tasks/shared/ci_timing/release_estimate_report.py:152` — the paste-in stanza offers only the citation form, not an acceptance (usability)
- 🔵 `tasks/measure.py:4464` — an incomplete estimate exits 0 like a complete one, so an automated caller checking `$?` cannot refuse an "at least" figure; consider an opt-in `--require-complete` (usability)
- 🔵 `tests/unit/tasks/shared/ci_timing/test_release_estimate.py:493` — no test pins whether a non-qualifying green run's times enter the medians (D12 behaviour unpinned) (test-coverage)
- 🔵 `tasks/shared/ci_timing/release_estimate.py:194` — `allowed_steps` holds every release-only identity, including those with no allowance; `release_only_identities` would say so (code-quality)
- 🔵 `tasks/shared/ci_timing/release_estimate.py:103` — the "`None` means incomplete" contract across `StepSource` rests on matching property names; a small `Protocol` would state it (code-quality)
- 🔵 `tasks/shared/ci_timing/release_estimate_report.py:94` — `_cited` splits between an early return and a fall-through `outcome`, with two wordings (code-quality)
- 🔵 `tasks/shared/ci_timing/release_path.py:34` — `_job_keyed(workflow, APPROVE_RELEASE_JOB_KEY)` is called only for its raise, and its result is discarded (code-quality)
- 🔵 `tasks/shared/ci_timing/workflow.py:309` — `read_workflow_file` runs `yaml.safe_load` and then `Workflow.parse` parses the same text again (code-quality)
- 🔵 `tasks/shared/ci_timing/accuracy.py:104` — `_job` moved its by-name lookup to `record_lookup` but kept the by-id one, whose message still says "jobs named 123" (code-quality, architecture)
- 🔵 `tasks/measure.py:4431` — the help text hard-codes the workflow and allowances defaults, which `DEFAULT_RELEASE_WORKFLOW` and `RELEASE_STEP_ALLOWANCES_FILE` already hold (code-quality)
- 🔵 `tasks/shared/ci_timing/release_step_allowances.py:10` — `decimal_text` is imported from `calibration_file`; it belongs beside `exactly` in `exact_arithmetic` (code-quality)
- 🔵 `tasks/measure.py:4353` — `UnreadableRun` and baseline_coverage's `UnreadRun` name one idea, behind two near-identical read helpers (standards)
- 🔵 `tasks/measure.py:4469` — `NoRunsNamedError` comes from `baseline_coverage/errors.py`, while the command's other refusals live in `ci_timing/errors.py` (standards)
- 🔵 `tasks/shared/ci_timing/prerelease_step_times.py:27` — `_STEP_DID_NOT_RUN` repeats the constant in `baseline_inventory.py` (architecture)

## Inline Comments

### `tasks/shared/ci_timing/release_estimate_report.py:88-107` — Cited allowances print without their "no release has run" caveat
**Severity**: major | **Confidence**: high | **Lens**: usability, correctness

🟡 **Usability / Correctness**

`_cited` prints the run, job, step and seconds, but never `citation.why`. The accepted branch prints its `why`. In the committed file, the `why` is the only place that says no release has run and that the prerelease step stands in. In the report, `Prepare stable release: 84.2 min (5051 s); allowance, cited: 51522550007/2 "Create prerelease" / "Prepare prerelease", 5051 s; re-read 5051 s, holds` reads like a verified release measurement. Nothing in the printed report says that half of the 180.7 min is borrowed.

**Impact**: The report is what PP-1036's ledger and the epic will quote. Read without the TOML, it shows a stand-in as if it were evidence.

**Suggestion**: Append the citation's `why` to every cited line (`...; holds: No release has run on the current pipeline; ...`). Pin it in the report test.

---

### `tasks/shared/ci_timing/release_step_allowances.py:299-305` — Citation check accepts a step from a job that did not succeed
**Severity**: minor | **Confidence**: high | **Lens**: correctness

🔵 **Correctness**

`check_citation` finds the job by name and reads the step's `execution_seconds`, but never checks `job.green`. The prerelease medians deliberately skip non-green jobs, because their step times are partial (D17). A citation pointing at a step of a failed or cancelled job (say, a compile killed part-way) still returns `EvidenceHolds` if the allowance matches the cut-short time. The step then counts as timed and the estimate reads complete and shorter.

**Suggestion**: After `job_named_in`, return `EvidenceDoesNotHold(f"the cited job {citation.job!r} did not succeed")` when `not job.green`. Add a test beside the existing not-reported case.

---

### `tasks/shared/ci_timing/prerelease_step_times.py:104-110` — Condition skip pairs the checked-out `if:` with skips recorded under each run's own workflow
**Severity**: minor | **Confidence**: medium | **Lens**: architecture, correctness

🔵 **Architecture**

`skipped_by` compares the checked-out prerelease step's `if:` with the release step's `if:`, then trusts skips recorded in the runs. Each run's skips were produced by that run's own workflow at its `head_sha`, and its `if:` may differ. Suppose a step's condition is changed so that it now runs on `main`, but the runs read predate the change. The step still counts as 0 s, "skipped by its condition" quotes the new condition, and the estimate reads complete.

Counting condition skips as zero is settled. This comment is only about where the condition is read from.

**Suggestion**: The run copy already parses each run's own workflow. Count a step as `SkippedByCondition` only when the skips were recorded under the same `if:`; otherwise give `NoRecordedTime`.

---

### `tasks/shared/ci_timing/release_estimate_report.py:207-215` — INCOMPLETE headline mixes counted-chain and whole-path step counts
**Severity**: minor | **Confidence**: high | **Lens**: correctness, usability, documentation, test-coverage

🔵 **Correctness / Usability / Documentation / Test Coverage**

`timed` and `counted` come from `estimate.counted_steps` (counted chain only), but `missing` is `len(estimate.incomplete_steps)` (every path step). Suppose the only untimed step is in an off-chain job. The headline then reads `INCOMPLETE: at least X over 3 of 3 steps; ...; 1 step has no time`, which contradicts itself. The excluded probe is also counted among the timed steps. Today's single-job path hides this, and the only INCOMPLETE report tests use a single job. The branching case is asserted only at the domain level.

**Suggestion**: Count `missing` over the same set as `counted`, and name off-chain gaps in their own clause (e.g. `; 1 more off the counted chain, which may change it`). Add a report test with an untimed step outside `counted_chain`, pinning the exact opening line.

---

### `tasks/shared/ci_timing/release_step_allowances.toml:5` — `release:prepare` allowance cites the slower run, while the identical step takes the median
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**

The `release:prepare` allowance is 5051 s, the "Prepare prerelease" time in 51522550007/2. The other run read took 3590 s. In the same release job, "Prepare post-stable prerelease" runs the same work and takes the median of the same two times, 4321 s. So two steps doing the same compile are estimated by different rules: one by the slower run, one by the median. That puts about 730 s (12 min) more into the total than the estimate's own median rule would, and `release:finalise` (683 s against a 655 s median) leans the same way. The 5% check cannot catch this, because it compares the allowance only with the one run it cites.

**Suggestion**: Either cite the run nearest the median, or say in `why` why the slower run was chosen. A longer-term option is an evidence form of "the median of prerelease step X over the runs read", so the stand-ins move with the medians.

---

### `tests/unit/tasks/shared/ci_timing/test_release_path.py:53-64` — Longest-branch tests cannot tell cumulative chain totals from per-job totals
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

The only branching fixture is a symmetric diamond (stage → left|right → release), with every branch one job deep. Two mutations of `counted_chain` survive every test:
- dropping `longest.total +` from `_Chain(longest.total + totals[key], ...)`;
- comparing the needed job's own total instead of `chain.total`.

`total_seconds` is summed separately from the counted steps, so it would not expose either.

**Suggestion**: Add unequal-depth branches where one long job loses to a two-job sum. For example, `a(25)` against `b(15) → c(15)`, both feeding `release`, expecting `("b", "c", "release")`.

---

### `tasks/shared/ci_timing/release_estimate.py:34-35` — A release under 10 minutes reads as "not met"
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**

`ReleaseAim.holds` is `shortest <= seconds <= longest`, and the test pins 599 s as not met. If the epic's 10–15 minute aim is a ceiling on release time, a 9-minute release would be reported as missing the aim exactly when it beats it. PP-1026, PP-1023, PP-1042 and PP-1019 are judged in part on this figure.

**Suggestion**: If the aim is a ceiling, judge `seconds <= self.longest` and keep `shortest` only for display. If a two-sided band is intended, say what a faster-than-aim release means in the report (e.g. `below the aim`), not `not met`.

---

### `tasks/shared/ci_timing/release_step_allowances.py:92-142` — Strict-TOML `_Table` reader copied from calibration_file.py
**Severity**: minor | **Confidence**: high | **Lens**: code-quality

🔵 **Code Quality**

`_Table` repeats `calibration_file._Table` almost line for line: `refused`, `refuse_unknown`, `value`, `text`, `seconds` and `tables`. `_document` and the `format_version` gate repeat the calibration loader too. Only the error class, the message prefix and the decimal rule differ. The PR extracts other shared pieces from `accuracy.py` but leaves this copy, so a fix to strict-file reading now has to be made twice.

**Suggestion**: Extract one strict-table reader (e.g. `ci_timing/strict_toml.py`) that takes the refusal error type and the file description, with the positive-decimal rule as a parameter or a separate method.

---

### `tasks/shared/ci_timing/release_estimate.py:39-44` — `approve-release`'s post-approval steps are neither counted nor named as left out
**Severity**: suggestion | **Confidence**: high | **Lens**: correctness

🔵 **Correctness**

`ReleasePath.of` drops `approve-release`. In `main.yml` its two steps (the CPU-count echo and "Approval gate (no-op...)") run *after* approval, on their own runner, and `release` waits for them. `LEFT_OUT_OF_THE_ESTIMATE` names job setup, post steps, the queue and the lock wait, but not this job. That cost also includes a whole extra runner's setup and teardown on the critical path.

The gap is seconds today, but the report claims to run "from approval" while a job on the path goes unmentioned, and any step added to the gate later would go uncounted.

**Suggestion**: Add "the approve-release job's steps after approval" to `LEFT_OUT_OF_THE_ESTIMATE`, or put its steps on the path so they need sources.

---

### `tasks/measure.py:4427` — `--run` help says `<run-id>/<attempt>`, but the parser and refusal accept `<run-id>[/<attempt>]`
**Severity**: minor | **Confidence**: high | **Lens**: standards, usability

🔵 **Standards / Usability**

The help and the README synopsis say `as <run-id>/<attempt>`. `NoRunsNamedError` says `--run <run-id>[/<attempt>]`, `RunReference.parse` accepts a bare id, and every sibling CI-timing task documents `<run-id>, or <run-id>/<attempt>`. So one option is described in three ways.

**Suggestion**: Use the sibling wording here and in the README synopsis. If this command really needs an explicit attempt, enforce that and change the refusal to match.

---

## Per-Lens Results

### Correctness

**Summary**: The core logic holds: exact medians over green prerelease jobs, `None` propagation for untimed sources, whole-path incompleteness, memoised longest chain with a workflow-order tie-break. Confirmed gaps: a citation can verify against a non-green job, the aim is two-sided, the INCOMPLETE headline mixes counts, and approve-release's post-approval steps are unnamed. Modelling risk: the post-stable compile is timed as a first compile.

**Comments**: citation job greenness (minor), two-sided aim (minor), headline counts (merged), approve-release left out (suggestion); the reviewer added the slower-run allowance finding (minor) on verification.

**General Findings**: post-stable `prerelease:prepare` timed without the first compile's output (minor, inferred).

### Architecture

**Summary**: There is a clean pure core and an I/O shell, a closed union of sources, and shared pieces are extracted. Concerns: a third parser for a step's tasks; the skip-by-condition test reads the checked-out `if:` against skips recorded under older workflows; the core assumes the shell filled `cited_runs`; `_job` is only half moved to `record_lookup`.

**General Findings**: `_STEP_DID_NOT_RUN` is defined twice (suggestion).

### Code Quality

**Summary**: The code is small, well named and written test-first. The main problem is that `_Table` is copied from `calibration_file.py`. Smaller ones: help text hard-codes defaults, the `seconds` contract is implicit, `allowed_steps` is misnamed, `_cited` has split control flow, a lookup is called only for its raise, the YAML is parsed twice, and `decimal_text` is imported from an unrelated module.

**General Findings**: two `mise run` parsers (minor); measure.py size (dropped, it was there before this PR).

### Test Coverage

**Summary**: Coverage is strong. Arithmetic, join, skip conjuncts, tolerance base and stanza round-trip are pinned. Gaps: the longest-branch walk (symmetric diamond only), the off-chain INCOMPLETE headline, and the D12 qualification behaviour.

### Usability

**Summary**: The command fits the `measure:*` family, and its refusals can be acted on. Risks: cited allowances show without their caveat, the headline counts are inconsistent, incomplete exits 0, the stanza offers only the citation form, and `--run` syntax disagrees between help and refusal.

### Documentation

**Summary**: The README matches the code on the walk, tie-break, pooling, sum, skip, probe, citation check, exit codes and API-request line, and the PR arithmetic checks out. Gaps: "longer branch" is by timed steps only, the task-step separators, the allowance-file format details, the headline set wording, and the "saved Main runs" wording (dropped as covered by "read the way `measure:ci-run` reads it").

### Standards

**Summary**: The change follows the `mise.toml`, invoke, loader, error and README conventions. Deviations: the `--run` notation, `NoRunsNamedError` living in `baseline_coverage`, and the `UnreadableRun` / `UnreadRun` pair.

### Dropped on verification

- Usability (major): "headline says complete while non-qualifying runs feed the medians". This is settled by plan D12 and the coordinator: runs are not filtered, and each is reported with its qualification.
- Test coverage: "a skip mixed with an otherwise-unreported execution counts as zero". This cannot happen. `reading._step_record` gives a step execution only `Reported` or `STEP_DID_NOT_RUN`.
- Test coverage: "no test ties committed allowances to `main.yml`'s release-only steps". This is settled by plan D14 (no guardrail; the drift shows when the estimate runs).
- Code quality: "workflow path resolved two ways". The difference is intended: a given path is resolved against the working directory, the default against the repo root.
- Code quality: "measure.py keeps growing". This was there before the PR and is out of scope.
- Documentation: "'saved Main runs' undersells network fetch". The README already says each run is read the way `measure:ci-run` reads it, and `mise.toml` states the network need.

---
*Review generated by /accelerator:review-pr*
