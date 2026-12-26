---
type: "pr-review"
id: "344-review-1"
title: "[draft-0j2f3y] Retry a macOS dev build once when a build script cannot execute"
date: "2026-12-26T15:44:28+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:344"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "correctness", "portability", "safety", "test-coverage"]
review_number: 1
pr_number: 344
tags: []
last_updated: "2026-12-26T15:44:28+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #344 - [draft-0j2f3y] Retry a macOS dev build once when a build script cannot execute

**Verdict:** COMMENT

A tight, well-layered change. The matcher only fires on the full three-part signature (custom build command failure, `(exit status: 126)` on a `build/<pkg>-<hash>/build-script-build` path, and the shell's doubled-path "cannot execute binary file" for that same path), so ordinary build failures cannot trigger the retry. A persistent fault still fails after exactly one retry, evidence collection cannot raise or decide the retry, and only `server_dev` and `cli_dev` can reach the wrapper. Six lenses (architecture, code quality, correctness, portability, safety, test coverage) found nothing blocking. The inline comments are minor: the error annotation can name the wrong script, a failed annotation write leaves no trace, and one ordering guarantee and one default are not pinned by host-independent unit tests.

### Cross-Cutting Themes

- **The retry's observability is its main output, but parts of it are unpinned** (flagged by: code-quality, test-coverage, correctness): the evidence is only useful if it is gathered before the second attempt, and the annotations are what the post-merge observation counts. The unit suite does not pin that the examination runs between the two attempts (only the macOS integration suite catches a reordering), a failed annotation write vanishes silently, and the error annotation names the first attempt's script rather than the one the second attempt reported.

### Strengths

- ✅ The matcher is a precise conjunction tied to one path. A script exiting 126 by itself, a shell message for another file, exit statuses 1/101/127, a signal, a compile error, glibc's "Exec format error" form, a non-build-script binary and the signature without the header are all rejected and tested, and `NEAR_MISSES` carries the same set into the retry tests.
- ✅ The retry cannot mask a genuine regression: at most two attempts, the second result is final (`UnexpectedExit(second)` whatever the cause), and a non-matching first failure raises `UnexpectedExit(first)`, exactly as plain `run_cargo` did. A parallel compile error alongside the signature still surfaces on the retry.
- ✅ The cache guard runs inside `run_cargo` before the retry decision, so a stale-cache `Exit` on the first attempt ends the build before any retry, and nothing is deleted twice.
- ✅ Evidence collection is read-only and cannot stop the build: a missing, non-executable, failing or overrunning tool and a vanished file or directory become data, any other exception is caught by the caller, and the cost (four tools with a 10 s timeout over the script and its original) is paid only on the retry path.
- ✅ Scope is enforced by tests, not just documented: the call-graph test allows only `server_dev` and `cli_dev` to reach the wrapper, and `test_release_builds_never_retry` pins a single cargo call for `server_release`.
- ✅ Leaving `pty` out of the wrapper is correct: it would merge stderr into stdout and the signature could never match.
- ✅ Clean layering: the matcher and the evidence module are leaf modules; only the retry module combines them with `run_cargo` and the annotations, and it never calls cargo itself.
- ✅ Real cargo over a zero-filled probe build script on macOS pins the fixture's fidelity and the D13 finding (cargo copies the hashed original over `build-script-build` before each run).

### General Findings

- 🔵 **Portability**: The retry is wired in on every platform and differs only in whether the signature can appear. On glibc Linux the same refusal surfaces as "Exec format error (os error 8)", which the matcher deliberately rejects, so it fails with no retry and no evidence. One sentence in the README's "Debug builds for the test lanes" paragraph would make that a documented choice rather than an implicit one.
- 🔵 **Test Coverage**: A cache-guard stop on the *second* attempt is untested. It falls out of plain exception propagation, so the risk is low, but a `RecordingGuard` that faults only on its second `inspect` would complete the matrix and pin that no "still could not execute" annotation is raised in that case.

## Inline Comments

### `tasks/shared/build_script_retry.py:69-70` — The error annotation names the first attempt's build script
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

🔵 **Correctness**

When the second attempt fails on the signature, the error annotation is built from `script`, the build script the *first* attempt reported, and the second match is thrown away (`is not None`). The bytes of a different build script can be the ones refused on the retry (cargo compiles build scripts in parallel, and the first failure stops the run before others execute), and the annotation would then name the wrong package and path.

**Impact**: The error annotation is the signal the post-merge observation counts and the pointer a reader follows into the log. Naming the wrong build script sends them to evidence for a file that ran fine on the retry.

**Suggestion**: Bind the second match and annotate with it, e.g. `if (persisted := UnexecutableBuildScript.reported_in(second.stderr)) is not None: _annotate(Severity.ERROR, PERSISTED_ANNOTATION_TITLE, persisted)`, with a test whose second failure names another package.

---

### `tasks/shared/build_script_retry.py:97-108` — A failed annotation write leaves no trace in the log
**Severity**: minor | **Confidence**: medium | **Lens**: Code Quality

🔵 **Code Quality**

`_annotate` wraps `annotate(...)` in `contextlib.suppress(OSError)`, so if the annotations file cannot be written, both the warning and the "still could not execute" error disappear with no output at all.

**Impact**: The annotations are what the post-merge observation (20 qualifying macOS jobs with no unrecovered signature) relies on. A runner with a bad `RUNNER_TEMP` would look exactly like "no unrecovered signature".

**Suggestion**: Keep the suppression so the retry is never blocked, but print one line to stderr when the write fails, e.g. `could not write the annotation "{title}": {error}`.

---

### `tests/unit/tasks/shared/test_build_script_retry.py:88-108` — No unit test pins that the build script is examined before the retry
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

The evidence is only worth printing if it is gathered *before* the second cargo run, which copies the hashed original over `build-script-build` again. `RecordingExamination` records which paths it examined, not when relative to `context.calls`, so moving `_announce_the_retry(...)` after `second = attempt()` would keep every unit test green. Only the integration suite catches it, and that suite is skipped everywhere except darwin.

**Impact**: A reordering would ship unnoticed from the Linux lanes, and the evidence would describe the rebuilt script rather than the one that failed.

**Suggestion**: Have `RecordingExamination` record `len(context.calls)` when it is called (give it the context), and assert it equals 1.

---

### `tests/unit/tasks/shared/test_build_script_retry.py:223-230` — The default-examination test depends on the host filesystem and real tools
**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage

🔵 **Test Coverage**

`test_the_examination_defaults_to_examining_the_build_script` runs the real `examine_build_script` against the fixed runner path `/Users/runner/work/accelerator/accelerator/cli/target/debug/build/accelerator-visualiser-810b309f653ba0ba/build-script-build`, asserts it is `unreadable`, and launches the real `xxd`/`file`/`otool`/`shasum`, each with a 10 s timeout.

**Impact**: The unit lanes run on a macOS runner whose checkout is that exact directory, so the assertion holds only while no cached `cli/target` contains that hashed build directory; a slow or hanging tool also slows the test for reasons unrelated to the wiring it checks.

**Suggestion**: Monkeypatch `build_script_retry.examine_build_script` with a recording sentinel and assert it was called with the reported path, or replay a signature whose script path is under `tmp_path`.

---

### `tasks/shared/build_script_retry.py:38-47` — Hand-copied subset of run_cargo's options
**Severity**: suggestion | **Confidence**: medium | **Lens**: Code Quality

🔵 **Code Quality**

The wrapper re-declares `environment`, `cwd`, `hide` and `guard` from `run_cargo` and forwards each through `attempt`. Neither production caller passes any of them, and `cwd` is used only by `test_the_options_reach_run_cargo`.

**Impact**: Two signatures to keep in step, with nothing to flag drift; a reader may assume they are equivalent when `pty`, `inherited` and `warn` are deliberately left out.

**Suggestion**: Cut the copy to what callers actually use (drop `cwd` unless a caller needs it).

---

### `tasks/shared/build_script_evidence.py:35-36` — `ToolOutput.tool` holds a command line, not a tool name
**Severity**: suggestion | **Confidence**: medium | **Lens**: Code Quality

🔵 **Code Quality**

`ToolOutput.tool` is filled with the joined command (`"xxd -l 64"`), while `_run` unpacks each `TOOLS` entry into `name, *arguments`. "Tool" therefore means the argv tuple, the executable name and the displayed command.

**Suggestion**: Rename the field to `command`, or introduce a small `Tool(name, arguments)` value with a `shown` property so `TOOLS` is a tuple of `Tool`s.

---

## Per-Lens Results

### Architecture

**Summary**: The retry is limited to `build:server:dev` and `build:cli:dev`; the call-graph test pins the callers to exactly `server_dev` and `cli_dev`. The layers depend one way (matcher and evidence are leaf modules; the retry combines them with `run_cargo`; `build.py` only wires it in), and the `run_cargo` invariant holds. No major or critical issues.

**Strengths**: single-purpose modules with one-way dependencies; the retry goes through `run_cargo` so the guard inspects both attempts; scope enforced by tests; fail-safe matcher (if cargo's wording changes, it stops retrying rather than retrying wrongly); bounded retry; the annotations-file workflow dependency is documented and enforced.

**Comments**: none.

**General Findings**:
- 🔵 suggestion — The scope guard cannot see calls through dicts or other indirection. *Dropped from the posted review*: the limit is pre-existing, shared with the `reaches_run_cargo` checks, and the lens itself recommended no change.

### Code Quality

**Summary**: Small, well-split production code named in the domain's terms. Findings are minor maintenance points.

**Strengths**: `reported_in` reads as a domain question returning a value object or None; `FileStatus | Unreadable` and `ToolOutcome` make "never raises" structural; the injected `Examination` seam; flat guard-clause control flow; `RecordingGuard` moved rather than copied; the call-graph test keeps scope from drifting.

**Comments**:
- `tasks/shared/build_script_retry.py:38-47` (minor, medium) — Hand-copied subset of run_cargo's options. Posted as suggestion.
- `tasks/shared/build_script_retry.py:97-108` (minor, medium) — A failed annotation write leaves no trace in the log. Posted.
- `tasks/shared/build_script_evidence.py:36-39` (suggestion, medium) — `ToolOutput.tool` holds a command line, not a tool name. Posted (anchored at 35-36).

**General Findings**: none.

### Correctness

**Summary**: No correctness defects reported by the lens. The matcher needs all three parts together; a persistent fault still fails after one retry; evidence collection cannot stop the build; the retry is limited to the two dev builds.

**Strengths**: path-tied matcher (hyphenated package names parse via backtracking); bounded retry with the second result final; non-matching failures behave exactly as before; guard verdict on the first attempt wins; omitting `pty` is correct; evidence cannot change the outcome; examining does not alter what the retry runs.

**Comments**: none from the lens. The orchestrator added `tasks/shared/build_script_retry.py:69-70` (minor, high) — the error annotation names the first attempt's build script rather than the one the second attempt reported. Posted.

**General Findings**: none.

### Portability

**Summary**: Holds up on Linux and macOS. Evidence degrades cleanly when tools are missing; `st_birthtime` read through `getattr`; macOS-only integration tests skip correctly; on glibc Linux the matcher is effectively dormant because the failure surfaces as "Exec format error (os error 8)".

**Strengths**: tools resolved with `shutil.which` and launched by absolute path; birth time "unknown" on Linux; darwin-only skip; glibc's Exec format error form rejected.

**Comments**:
- `tasks/shared/build_script_evidence.py:19-24` (suggestion, medium) — Evidence tool set is macOS-shaped; compute the header bytes and SHA-256 in Python. *Dropped*: the path is effectively unreachable off macOS (as the lens itself established), where every tool is present, so the change buys nothing for this PR.
- `tests/integration/tasks/test_unexecutable_build_script.py:31-34` (suggestion, low) — Skip reason overstates exclusivity. *Dropped*: low confidence, the skip is correct, and on Ubuntu runners (dash as `/bin/sh`) the fallback does not print the signature anyway.

**General Findings**:
- 🔵 suggestion — Platform reach of the retry is implicit; add a README sentence that the Linux refusal surfaces as Exec format error and is not retried. Posted in the summary.

### Safety

**Summary**: Narrowly scoped and fails safe. No verified safety defects.

**Strengths**: one retry, second result final, error annotation on persistence, warning annotation keeps recovered flakes visible on green runs; precise matcher; guard FAIL_AND_DELETE on the first attempt stops before any retry, DELETE_AND_WARN applies only to release-path jobs; evidence read-only and cheap; scope enforced by tests and workflows; nothing destructive.

**Comments**: none.

**General Findings**: none.

### Test Coverage

**Summary**: Strong coverage matched to the risk; each requested property is pinned by tests that would fail under the obvious mutations. One real gap: only the macOS-only integration test checks that evidence is gathered before the second attempt.

**Strengths**: single-condition negative cases reused through `NEAR_MISSES`; `RecordingContext.replaying` makes "second result is final" structural; release-never-retries pinned behaviourally and statically; "evidence never decides" pinned for a raising examination and a refused annotation write; "evidence never raises" checked against real failure modes; real-cargo integration tests.

**Comments**:
- `tests/unit/tasks/shared/test_build_script_retry.py:88-108` (minor, high) — No unit test pins that the build script is examined before the retry. Posted.
- `tests/unit/tasks/shared/test_build_script_retry.py:223-230` (minor, medium) — Default-examination test depends on the host filesystem and real tools. Posted.

**General Findings**:
- 🔵 suggestion — A cache-guard stop on the retry attempt is untested. Posted in the summary.

### Dropped by the orchestrator

- PR description says evidence tools are "resolved once"; `_run` calls `shutil.which` per file per tool. Dropped: the wording plausibly means each launch resolves once and runs by absolute path, so it is not clearly wrong.

---
*Review generated by /accelerator:review-pr*
