---
type: "plan-review"
id: "2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute-review-1"
title: "Plan Review: Retry a Dev Build Whose Build Script Cannot Execute Implementation Plan"
date: "2026-12-26T14:15:00+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "correctness", "safety", "standards", "test-coverage"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-26T14:50:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Retry a Dev Build Whose Build Script Cannot Execute Implementation Plan

**Verdict:** REVISE

The plan is narrow and its core is sound. The retry needs a three-part signature, runs at most once, makes the second result final and never touches cargo's outputs, and the release path stays as it is. Its weak points are at the seams. The two new modules import each other. The page-cache flush, which is what makes the retry work, is hidden inside evidence recording, and the recorder cannot report the flush's outcome. The retry reaches CI jobs that would not upload its evidence. And the tests would reach a real purge and the job's real annotations file. Six major findings, none critical.

### Cross-Cutting Themes

- **Module seams around `run_dev_build`** (flagged by: architecture, code-quality, standards): the signature module also holds the orchestration, which creates an import cycle with the evidence module and puts the build entry point in a module named after the failure.
- **The flush is hidden inside the evidence and its outcome cannot get out** (flagged by: architecture, code-quality, correctness): `record() -> Path` cannot carry the outcome that the Phase 4 annotation needs.
- **The retry reaches more than the integration job** (flagged by: architecture, safety): `build:server:dev` also runs in `test-e2e` and `test-visual-regression`, which upload no evidence.
- **The tests reach real side effects** (flagged by: test-coverage, correctness): task-level unit tests would run the real `sudo -n purge` on macOS, and the integration tests would write retry annotations into the job's real annotations file.

### Tradeoff Analysis

- **Evidence everywhere vs a smaller change**: making every job that runs a dev build upload evidence adds two more workflow steps, but it keeps the retry honest wherever it fires. Recommended: add the uploads and pin the set by a workflow test.

### Findings

#### Critical

None.

#### Major

- 🟡 **Architecture / Code Quality / Standards**: Circular import between the signature module and the evidence module
  **Location**: Phase 3, Changes Required §1–§2
  `build_script_evidence.py` imports `UnexecutableBuildScript`, and `run_dev_build` beside it imports `BuildScriptEvidence`.
- 🟡 **Architecture / Code Quality / Correctness**: The remedy (page-cache flush) is hidden inside evidence recording, and `record()` cannot report its outcome
  **Location**: Phase 3 §1, Phase 4 §1
  The annotation must name the flush outcome, but `record` returns only a `Path`.
- 🟡 **Architecture / Safety**: The retry reaches E2E and visual-regression jobs, where its evidence would be lost
  **Location**: Overview / Phase 3 §3
  Only `test-integration` uploads. On a runner, annotations also never reach the step log.
- 🟡 **Test Coverage / Correctness**: Build-task unit tests would run the real page-cache purge and real tools
  **Location**: Phase 3 §4 / Phase 4 §2
  Tasks cannot take a double, so they fall back to the real flush, and `sudo -n` does not stop a purge when credentials are cached.
- 🟡 **Correctness**: Integration tests would raise real retry annotations on every macOS CI run
  **Location**: Phase 4 §3
  `tests/integration/tasks` does not redirect `RUNNER_TEMP`.
- 🟡 **Code Quality**: `record()` does capture, classification and rendering at once, behind a catch-all
  **Location**: Phase 3 §1
  "Never raises" invites a broad `except`, and the tests would have to parse text.

#### Minor

- 🔵 **Correctness**: Package and exit-126 path come from independent first matches and can disagree. **Location**: Phase 1 §1.
- 🔵 **Correctness**: The probe's `cargo:warning` is on stderr, not stdout. **Location**: Phase 4 §3.
- 🔵 **Correctness / Test Coverage**: The narrowed artefact rule stops refusing other artefact actions, and leaves an and/or mutation untested. **Location**: Phase 2.
- 🔵 **Correctness**: Report filenames can collide within one process. **Location**: Phase 3 §1.
- 🔵 **Safety**: A successful retry lets rust-cache save a target directory the same defect may have touched. **Location**: Phase 4 §1.
- 🔵 **Safety**: Containment of failures to write evidence or annotations is not specified. **Location**: Phase 3 §1, Phase 4 §1.
- 🔵 **Safety**: The always-run upload step can fail a job whose build recovered. **Location**: Phase 3 §3.
- 🔵 **Safety**: No trip-wire for recurring retries. **Location**: Phase 5, Decision Log.
- 🔵 **Test Coverage**: Second-failure tests do not pin the counts of reports and annotations, or the flush outcome. **Location**: Phase 4 §2.
- 🔵 **Test Coverage**: Timeouts and "never raises" are only partly tested; timeouts are not injectable. **Location**: Phase 3 §1, §4.
- 🔵 **Test Coverage**: The report test must tolerate each platform's tools. **Location**: Phase 3 §4.
- 🔵 **Test Coverage / Architecture**: A "null guard" cannot be `None`, and `run_dev_build` drops `run_cargo`'s options. **Location**: Phase 1 §3, Phase 3 §2.
- 🔵 **Code Quality**: `run_dev_build` names its caller, not its behaviour. **Location**: Phase 3 §2.
- 🔵 **Code Quality**: The evidence parameter is a concrete frozen dataclass, yet the tests plan a double. **Location**: Phase 3 §2.
- 🔵 **Code Quality / Architecture / Standards**: The predicates belong in a concern module, not `workflow.py`, and should match expressions after normalisation. **Location**: Phase 2 §1.
- 🔵 **Code Quality / Architecture**: The local evidence directory under `cli/target` contradicts D4's wording. **Location**: Phase 3 §1, D4.
- 🔵 **Standards**: The new route is not recorded where the cargo-call rule is stated. **Location**: Phase 4 §4.

#### Suggestions

- 🔵 **Safety / Code Quality**: Restrict the privileged purge to CI; name it for its mechanism.
- 🔵 **Architecture**: Note that the purge is system-wide, and record its duration.
- 🔵 **Test Coverage**: A source-scan test that only the two dev builds retry.
- 🔵 **Test Coverage / Standards**: A replaying `RecordingContext` that fails when exhausted, built on `successive`; use the `workflow_model` helpers.
- 🔵 **Standards**: Use `CLI_TARGET_DIR`; give `test_release_builds_do_not` a name that stands alone.
- 🔵 **Correctness**: Restore the injected script by rename, and check the restore in Phase 1.

### Strengths

- ✅ The retry is contained: a three-part signature, at most once, the second result is final, and cargo's outputs are never touched, so a real failure costs at most one extra build.
- ✅ The release path really is unchanged: release builds keep calling `run_cargo`, and the release jobs do not depend on the dev builds.
- ✅ `UnexecutableBuildScript.reported_in` is a pure, domain-named constructor, with a thorough table of near misses.
- ✅ Phase 1 checks the rerun-without-relink assumption against real cargo before anything relies on it.
- ✅ Phase 2 narrows the harness rule instead of removing it, and keeps `assemble-runtime` refused.
- ✅ Each phase is red first and mergeable alone, and Phase 3 changes no outcome before Phase 4 adds the retry.

### Recommended Changes

1. **Split into three one-way modules: pure signature, observational evidence, effectful retry** (addresses: circular import, naming, placement).
2. **Make the flush an explicit step of the retry's sequence, and return its outcome** (addresses: hidden remedy, record's return).
3. **Upload evidence in every job that runs a dev build, and print the retry to the step log** (addresses: retry reaches E2E and visual regression).
4. **Gate the purge on CI and give task-level tests an autouse recovery double; isolate the integration tests' annotations** (addresses: real purge, real annotations).
5. **Model snapshots as values, render them in a pure function, and catch only specific errors** (addresses: catch-all record, timeouts, platform tools).
6. Apply the minors and suggestions listed above.

## Per-Lens Results

### Architecture

**Summary**: Tightly scoped and mostly well structured. The weaknesses are a module cycle, a flush buried inside evidence recording that cannot report its outcome, and the retry reaching more jobs than the upload. Each can be fixed within the approach.

**Findings**: the circular dependency (major, high); the hidden flush and its outcome (major, high); the retry reaching more jobs than the upload (major, high); the predicates' placement in `workflow.py` (minor); the narrower interface than `run_cargo` (minor); the local evidence directory against D4 (minor); the purge being system-wide (suggestion).

### Code Quality

**Summary**: A well-modelled pure signature and an injectable flush, with weak points at the module seams: the cycle, the return type, and a `record` that does too much behind a catch-all.

**Findings**: the circular import (major, high); `record()` returning only a Path (major, high); `record()` doing capture, classification and rendering at once (major, medium); `run_dev_build` named for its caller (minor); the evidence parameter typed as a concrete dataclass (minor); the predicates' names and placement (minor); the local evidence directory against D4 (minor); `RunnerPageCacheFlush` running locally (suggestion).

### Correctness

**Summary**: The retry logic is sound and terminates. The gaps are side effects in the tests, the interfaces, and the signature parser's independent matches.

**Findings**: integration tests raising real annotations (major, high); unit tests reaching the real purge (major, medium); `record()` unable to return the flush outcome (minor); independent first matches (minor); the probe's warning on stderr (minor); the narrowed artefact rule (minor); report filename collisions (minor); restoring a signed binary in place (suggestion).

### Safety

**Summary**: Well contained: a real failure can cost at most one extra build and never turns green. The main gap is visibility in other jobs that run `build:server:dev`.

**Findings**: the retry firing in E2E and visual regression without evidence (major, high); the cache save after a retry (minor); containment of failures to write evidence (minor); the upload step able to fail a recovered job (minor); no trip-wire (minor); restricting the purge to CI (suggestion). Note: the claim that `test-visual-regression` has no annotations step is wrong; it has one (`main.yml:362`).

### Standards

**Summary**: Mostly follows the repository's conventions: pinned action SHAs, the `annotations_file` pattern, the test layout. The deviations are about placement and naming.

**Findings**: the predicates in `workflow.py` (minor); expression normalisation (minor); `run_dev_build`'s module (minor); the README's cargo-call section (minor); `CLI_TARGET_DIR` (suggestion); reuse of test helpers (suggestion); a test name that does not stand alone (suggestion).

### Test Coverage

**Summary**: Red first everywhere, with a thorough near-miss table and a deterministic real-cargo test. The main gap is isolation from the real purge. Smaller gaps would let mutations survive.

**Findings**: build-task tests running the real purge (major, high); the per-leg rule's and/or mutation and other artefact actions (minor); counts on a second failure (minor); timeouts and "never raises" (minor); platform tools (minor); the null guard (minor); a source scan for the retry's callers (suggestion); `RecordingContext` replay that fails when exhausted (suggestion).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-26

**Verdict:** COMMENT

All six lenses re-ran against the revised plan in one combined pass.

### Previously Identified Issues

- 🟡 **Architecture / Code Quality / Standards**: Circular import between the signature module and the evidence module — Resolved (three one-way modules)
- 🟡 **Architecture / Code Quality / Correctness**: The flush hidden inside evidence recording; `record()` cannot report its outcome — Resolved (explicit step in `gather_evidence`, returned in `Evidence`)
- 🟡 **Architecture / Safety**: The retry reaches E2E and visual-regression jobs without evidence — Resolved (all three jobs upload; the retry prints to the step log)
- 🟡 **Test Coverage / Correctness**: Build-task unit tests would run the real purge — Resolved (purge gated on `GITHUB_ACTIONS`; autouse recovery double)
- 🟡 **Correctness**: Integration tests would raise real retry annotations — Resolved (module fixture, annotations in `tmp_path`)
- 🟡 **Code Quality**: `record()` does capture, classification and rendering behind a catch-all — Resolved (values, pure rendering, specific catches)
- 🔵 Minors and suggestions — Resolved, except three judged partially resolved: containment of failures to write evidence, timeout coverage, and the double for a concrete type.

### New Issues Introduced

- 🟡 **Correctness / Safety**: The evidence code catches a narrower set of errors than "never raises" needs, so an unexpected `OSError` (for example `ENOEXEC` from a tool under the same defect) could cancel the retry and hide cargo's result.
- 🔵 **Test Coverage**: `BuildScriptRecovery.for_environment`, which gates the purge on CI, is never tested.
- 🔵 **Correctness**: Phase 1 does not test the retry's real precondition, cargo rerunning a failed build script with an unchanged environment.
- 🔵 **Correctness**: `normalised()` collapses whitespace but does not canonicalise it.
- 🔵 **Code Quality**: The recovery double stands in for a concrete dataclass rather than a declared interface.
- 🔵 Suggestions: the flush in a module called "observation only"; the snapshot glob matching the dep-info file; `**run_cargo_options: Any` losing typing.

### Assessment

There is one major finding, below the threshold of three, so the verdict is COMMENT. Every new issue was then fixed in the plan:

- Snapshot and flush catch any `OSError` and decode with `errors="replace"`. `gather_evidence` also catches `OSError` at its edge. New tests cover a tool that cannot be launched, undecodable output, `sudo` failing to launch, and evidence that raises still giving exactly one retry.
- A test of the real `for_environment` covers the CI gate.
- Phase 1's restore test reruns with the same `PROBE_RUN`.
- The name check is containment after normalisation, and the spacing test covers extra whitespace only.
- A `Recovery` protocol types the parameter and the double.
- The flush moved to `tasks/shared/page_cache.py`.
- Snapshots select files by shared inode.
- The retrying call lists `run_cargo`'s typed keywords, without `warn`.

The plan is ready for implementation.
