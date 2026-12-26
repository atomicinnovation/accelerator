---
type: "plan-review"
id: "2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute-review-2"
title: "Plan Review: Retry a Dev Build Whose Build Script Cannot Execute Implementation Plan"
date: "2026-12-26T15:05:32+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute"
relates_to: ["plan-review:2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "correctness", "safety", "test-coverage"]
review_number: 2
review_pass: 1
tags: []
last_updated: "2026-12-26T15:05:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Retry a Dev Build Whose Build Script Cannot Execute Implementation Plan

**Verdict:** COMMENT

This review covers the plan as trimmed by the user (D12: no page-cache flush, no uploads, no harness change). The shape is sound. A pure signature value object sits under an observation-only evidence module and a thin retry that reuses `run_cargo`'s `warn=True` path. The retry is bounded at one attempt and leaves release builds untouched. Review 1's seam findings (the import cycle, the hidden flush, uploads that would be lost, real purges and annotations reached by tests) are gone with the trim. Two major findings remain, both about the promise that evidence never decides the retry, plus several minor gaps. The plan is acceptable but could be improved; all the findings below have been folded into the plan.

### Cross-Cutting Themes

- **"Evidence never decides the retry" was argued, not enforced** (flagged by: test-coverage, correctness, code-quality, safety): the directory listing, rendering without a stat, and an examination that raises unexpectedly could each replace cargo's result with a traceback.
- **The wrapper copied `run_cargo`'s options by hand** (flagged by: architecture, code-quality, correctness): it dropped `inherited`, and passing `pty` through would silently disable detection.
- **The cache guard's precedence over the retry was unstated** (flagged by: architecture, safety, test-coverage).

### Findings

#### Major

- 🟡 **Test Coverage / Code Quality / Safety**: D8's "examine never raises" is pinned only by a list of named cases, and no test covers the retry when the examination raises
  **Location**: Phase 2 §1, §3
  The directory scan and an examination that raises were unpinned.
- 🟡 **Correctness**: Stubs placed first on PATH cannot model a tool that is missing or cannot be launched
  **Location**: Phase 2 §3
  The PATH search skips unlaunchable entries and falls through to the real tool.

#### Minor

- 🔵 **Correctness**: `rendered()` with no stat was unspecified. **Location**: Phase 2 §1.
- 🔵 **Correctness**: `pty=True` makes the signature undetectable. **Location**: Phase 2 §2.
- 🔵 **Architecture / Code Quality**: The options are hand-copied and `inherited` is dropped. **Location**: Phase 2 §2.
- 🔵 **Architecture**: Dev builds newly reach `annotate` and fall under the annotations workflow rule. **Location**: Phase 2 §2.
- 🔵 **Architecture / Safety / Test Coverage**: A guard verdict on the first attempt versus the retry. **Location**: Phase 2 §2–3.
- 🔵 **Safety**: A second hit on the signature leaves no annotation of its own. **Location**: Phase 2 §2, D9.
- 🔵 **Code Quality**: `FileEvidence` allows impossible states. **Location**: Phase 2 §1.
- 🔵 **Test Coverage**: The header check is untested. **Location**: Phase 1 §2.
- 🔵 **Test Coverage**: The fifo timeout stub could hang. **Location**: Phase 2 §3.
- 🔵 **Test Coverage**: The source scan sees direct references only. **Location**: Phase 2 §3.
- 🔵 **Test Coverage**: How the baseline red is produced was unclear. **Location**: Phase 2 §4.
- 🔵 **Test Coverage**: The render test's branches were unspecified. **Location**: Phase 2 §3.

#### Suggestions

- 🔵 **Architecture**: Make the evidence take a path, not the signature type.
- 🔵 **Code Quality**: Use a plain default rather than `examination or examine`; rename the `unit` regex group to `package`.
- 🔵 **Code Quality**: The evidence model may be heavier than a print-only design needs (kept: it keeps `rendered()` pure and testable over values).
- 🔵 **Test Coverage**: Keep real cargo's stderr as a unit fixture; share the near-miss fixtures in one support module.
- 🔵 **Test Coverage**: Fail rather than skip on darwin when cargo is missing (covered by the existing `require` helper).

### Strengths

- ✅ Recognition, observation and effects are split into three modules that depend one way, with domain names that read as intent.
- ✅ The retry is bounded at one attempt; a second result is final; nothing under `cli/target` is touched.
- ✅ The three-part signature excludes a self-inflicted exit 126, Exec format errors and other binaries by construction.
- ✅ Release builds are pinned both by behaviour and structurally.
- ✅ The integration tests are deterministic (a rerun-if-env-changed nonce, restore by rename), and isolated through their own target directory and `RUNNER_TEMP`.
- ✅ Every phase is red first and has a stop-and-revise point if real cargo contradicts the plan's premise.

### Recommended Changes (all applied to the plan)

1. **Enforce "evidence never decides the retry"** (addresses: the D8 major, rendering without a stat): a failed directory listing is recorded; `Unreadable` replaces the paired optionals; one `except Exception` around the examination prints "evidence unavailable"; new tests for a vanished build directory and an examination that raises.
2. **Resolve tools with `shutil.which` and launch by absolute path; replace PATH with the stub directory in tests** (addresses: the PATH-stub major): a zero-byte executable gives FAILED, a non-executable stub UNAVAILABLE.
3. **Trim the options to `environment`, `cwd`, `hide` and `guard`, giving the reasons** (addresses: pty, hand-copied options).
4. **State the guard's precedence and pin it** with `test_a_cache_guard_stop_on_the_first_attempt_is_not_retried`.
5. **Add `PERSISTED_ANNOTATION_TITLE`** for the signature on both attempts.
6. **Note the annotations workflow rule** that the dev builds now fall under.
7. **Test details**: a header-only near miss; a saved real-cargo fixture; a shared fixtures module; a timeout stub that `exec`s; a call-graph scan; a baseline written against a pass-through function; rendering over constructed values.
8. **Evidence takes a path** (`examine_build_script(path)`); the regex group is renamed `package`; a plain default for `examination`.

## Per-Lens Results

### Architecture

**Summary**: Functional core and imperative shell, split cleanly. The retry wraps `run_cargo` without changing it, so the single chokepoint and the release path stay as they are. The remaining gaps are small couplings.

**Findings**: minor (high): dev builds reach `annotate`, so the annotations workflow rule applies; minor (medium): hand-copied options, with `inherited` dropped; minor (medium): guard verdict precedence unstated; suggestion (low): the evidence should take a path.

### Code Quality

**Summary**: Strong naming and a one-way dependency direction. The small concerns are hand-copied options, impossible states, an argued never-raises, and a matcher guard that may be dead.

**Findings**: minor (high): options mirrored by hand; minor (medium): never-raises argued, sibling scan uncaught; minor (medium): `FileEvidence` impossible states; suggestion: model heavier than needed; suggestion: header check may be dead and the group name mismatches; suggestion (low): `examination or examine`.

### Correctness

**Summary**: The control flow is sound and termination is structural. The gaps are the never-raises claim, a test that assumes the wrong PATH-lookup behaviour, and `pty`.

**Findings**: major (medium): PATH-prepended stubs cannot model a missing or unlaunchable tool; minor (medium): never-raises misses the directory scan and rendering with no stat; minor (high): `pty=True` hides the signature.

### Safety

**Summary**: Low risk and fail-safe. The gaps are an exception from the examination replacing cargo's result, and a persisted occurrence that leaves no distinct annotation.

**Findings**: minor (medium): examination exception replaces cargo's result; minor (medium): no annotation for a second hit; suggestion: cache-guard deletes can fire on either attempt, so make that explicit.

### Test Coverage

**Summary**: Strong and risk-matched. The gaps are D8's contract, an untested guard clause, a possible hang, a scan that sees direct references only, and the baseline red.

**Findings**: major (medium): D8 pinned only by named cases; minor (high): header check untested; minor (medium): fifo stub could hang; minor (medium): direct-reference scan; minor (medium): the baseline would be an ImportError; minor (low): render branches; suggestions: a real-cargo fixture, shared fixtures, a guard-stop test, the darwin skip guarded only by a manual check.

---
*Review generated by /accelerator:review-plan*
