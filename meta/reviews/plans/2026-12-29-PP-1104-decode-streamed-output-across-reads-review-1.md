---
type: "plan-review"
id: "2026-12-29-PP-1104-decode-streamed-output-across-reads-review-1"
title: "Plan Review: Decode a Command's Streamed Output Across Invoke's Read Boundaries Implementation Plan"
date: "2026-12-29T17:30:28+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1104-decode-streamed-output-across-reads"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "compatibility", "portability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T17:55:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Decode a Command's Streamed Output Across Invoke's Read Boundaries Implementation Plan

**Verdict:** REVISE

The design is sound and small. It overrides the one per-stream seam
(`read_proc_output`) and registers the override once at the composition root.
The phases merge in dependency order, and stock-runner controls show when the
override can be removed. The weaknesses are all in the test design. The
boundary tests assume the kernel returns exactly 1000 bytes on the first read,
which was probed only on macOS. Real-pty runs under pytest's fd capture crash
in the forked child. And the two-stream test cannot catch a decoder shared
between streams.

### Cross-Cutting Themes

- **Read placement rests on OS chunking** (flagged by: portability,
  compatibility, test-coverage, architecture). The 999-byte padding relies on
  invoke's `read_chunk_size` and on how pipes and ptys deliver one write. CI
  runs both ubuntu and macOS.
- **Per-stream state is asserted but not proven** (flagged by:
  test-coverage, correctness). Stdout is written in full before stderr, so a
  shared decoder would almost always pass the two-stream test.
- **The namespace test can fail silently** (flagged by: test-coverage,
  correctness, architecture). `Program.run(exit=False)` swallows failures.
  The probe also sits at the root, while real tasks are nested.
- **Line 320 is a Playwright test, not nextest** (flagged by: standards,
  correctness, test-coverage).

### Tradeoff Analysis

- **Behaviour tests vs determinism**: Real subprocess tests show the
  behaviour users see, but their read placement is up to the OS. Tests that
  call `read_proc_output` with scripted readers are deterministic but sit at
  invoke's seam. The recommendation is to keep both: scripted readers prove
  state and boundaries, and subprocess runs that write the two halves of a
  character as separate writes with a pause cover every path, including the
  pty.

### Findings

#### Major

- 🟡 **Portability**: Read-boundary assumption probed only on macOS, yet CI also runs the suite on ubuntu
  **Location**: Phase 1 §1, tests 5 and 8
- 🟡 **Correctness**: Real-pty runs under pytest's fd capture likely crash in the forked child before exec
  **Location**: Phase 1 §1, tests 5, 7 and 8
  Confirmed by probe: invoke's pty child calls `ioctl` on
  `sys.stdout.fileno()`, which is pytest's capture file. Monkeypatching
  `sys.stdout` to `sys.__stdout__` fixes it.
- 🟡 **Test Coverage**: The per-stream decoder test would not catch a shared decoder
  **Location**: Phase 1 §1, test 4

#### Minor

- 🔵 **Test Coverage**: The test 7 red step can never be seen as sequenced
- 🔵 **Test Coverage / Correctness**: `Program.run(exit=False)` swallows failures, and the assertion is loose
- 🔵 **Test Coverage**: No test catches a hard-coded encoding
- 🔵 **Architecture**: Test inputs silently depend on invoke's `read_chunk_size`
- 🔵 **Architecture**: The namespace-wide guarantee is proven only for a root-level task
- 🔵 **Code Quality**: The per-chunk yield can emit empty strings
- 🔵 **Code Quality**: The override silently retires invoke's `decode` extension point
- 🔵 **Code Quality**: The parametrised cases have different shapes
- 🔵 **Code Quality**: The runner docstring describes the mechanism
- 🔵 **Standards / Correctness**: Line 320 is a Playwright test, not nextest
- 🔵 **Standards**: The cited Program pattern does not match the in-process approach
- 🔵 **Standards**: The new "every task's run goes through the runner" convention is left implicit
- 🔵 **Compatibility**: The override of invoke internals sits under an unbounded `invoke>=2.2.1`
- 🔵 **Compatibility**: The read boundary was probed by hand on one OS
- 🔵 **Portability**: These are the first real-pty tests in the suite, under xdist on two OSes
- 🔵 **Portability**: The namespace probe pins its encoding, so the CI locale path is never exercised

#### Suggestions

- 🔵 **Code Quality**: The helper module's name covers commands but it also holds context builders
- 🔵 **Code Quality**: The `runner_report` rationale is anchored to a past event
- 🔵 **Architecture**: Note that `Runner.decode` is no longer consulted
- 🔵 **Standards**: Add a module docstring, as its siblings have
- 🔵 **Compatibility**: Collection-level config has the lowest invoke precedence
- 🔵 **Portability**: The verification is coupled to the GitHub Actions log API
- 🔵 **Test Coverage**: Pin the one-byte split for Playwright too

### Strengths

- ✅ The plan picks the narrowest correct seam, and explains why `decode`
  cannot carry the fix.
- ✅ A single registration at the composition root leaves every task module
  untouched and makes the fix a one-line revert.
- ✅ Stock-runner controls are a deliberate signal for when the override can
  be removed.
- ✅ Real-subprocess tests across captured, streamed, stderr and pty paths,
  with replacement semantics pinned against a whole-buffer decode.
- ✅ Locale-independent tests and a pyrefly-checked override signature.

### Recommended Changes

1. **Write each half of a split character as its own write, with a pause**
   (addresses: OS chunking, the `read_chunk_size` coupling). The test command
   writes, flushes and pauses between pieces, so the split falls between
   reads whatever the read size or kernel.
2. **Add deterministic seam tests with scripted readers** (addresses: the
   per-stream decoder, empty yields, the test 7 red step). Interleave two
   streams on one runner, and pin that no empty string is yielded.
3. **Give pty runs a terminal-backed `sys.stdout`** (addresses: the pty crash
   under capture).
4. **Tighten the namespace test** (addresses: swallowed failures, the root
   probe, encoding). Assert exact equality, use a nested probe collection, and
   use the ambient encoding.
5. **Sequence the flush as its own red-green step** (addresses: the test 7
   red step).
6. **Add an encoding test** (addresses: a hard-coded encoding).
7. **Smaller fixes**: correct the Playwright reference, parametrise both
   formats, give the docstrings a lasting rationale, add a module docstring,
   rename the helper module, document the namespace convention, note the
   `decode` bypass and the precedence, and say which test guards an invoke
   upgrade.

## Per-Lens Results

### Architecture

**Summary**: The fix sits at the right seam and is registered at the
composition root. Minor findings: the `read_chunk_size` coupling, the probe
placed only at the root, and the `decode` bypass.

### Code Quality

**Summary**: Small and fitting. Minor findings: empty yields, the `decode`
bypass, mixed-shape parameters, a docstring that describes the mechanism, the
helper module's name, and a dated rationale.

### Test Coverage

**Summary**: Test-led and strong. One major: the two-stream test cannot catch
a shared decoder. Minor findings: the test 7 red step, the `Program`
assertions, the encoding mutation and pty chunking.

### Correctness

**Summary**: The runner logic and the byte arithmetic are correct. One major:
pty runs crash under pytest's fd capture (confirmed). Minor findings: the
two-stream claim and the Playwright reference.

### Standards

**Summary**: Follows the conventions. Minor findings: the Playwright label,
the `Program` pattern citation, the undocumented namespace convention, and the
missing module docstring.

### Compatibility

**Summary**: Low risk, since the extension point is documented. Minor
findings: the unbounded invoke constraint and the single-OS probing; a
suggestion on config precedence.

### Portability

**Summary**: The runner is portable. One major: the boundary assumption was
not probed on Linux. Minor findings: these are the first real-pty tests, and
the encoding is pinned.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29T17:55:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Portability**: The read-boundary assumption was probed only on macOS — Resolved: the two halves of a character are now separate writes with a pause, and a CI criterion requires both legs
- 🟡 **Correctness**: Real-pty runs crash under pytest's fd capture — Resolved: `a_terminal_stdout`, verified under pytest
- 🟡 **Test Coverage**: The per-stream decoder test would not catch a shared decoder — Resolved: an interleaved seam replay
- 🔵 The test 7 red step, `Program` swallowing failures, the encoding mutation, the root-only probe, empty yields, the `decode` bypass, case shapes, docstrings, the helper name, the Playwright reference, the `Program` citation, the convention, the module docstring, the invoke constraint, precedence and the pinned encoding — Resolved

### New Issues Introduced
- 🔵 **Portability / Test Coverage**: The split rests on a 0.3 s timing gap — addressed after the pass. A seam-replay stock control is now the control of record, and the subprocess controls only corroborate it, with a note on what a merge looks like
- 🔵 **Test Coverage**: The tail guard arrived before a test demanded it — addressed after the pass. The flush starts unguarded, and the no-empty-yield test drives both guards
- 🔵 **Test Coverage**: `Program` over `tasks.ns` skips the CLI's `from_module` copy — addressed after the pass with a second run parameter
- 🔵 **Portability**: A personal invoke config could make the probe a pty run — addressed after the pass with an explicit `pty=False`
- 🔵 **Architecture**: The convention was unguarded — addressed after the pass with an `ast` source-scan test
- 🔵 **Code Quality**: Two case tables and repeated seam setup — addressed after the pass with `RUN_PATHS` and `a_runner_replaying`
- 🔵 **Test Coverage**: Watchers are claimed but untested — addressed after the pass. No task uses watchers, and the plan now says the tests pin the other two places
- 🔵 **Correctness**: A split failure glyph in a saved log reads as a pass — recorded as out of scope, because it predates the plan
- 🔵 **Code Quality**: The notices file indirection loses its stated reason — not changed; the work item keeps the generators writing to files

### Assessment
No critical or major findings remain, and the minor findings from this pass
were addressed after it. The plan is ready for implementation. Its one
deviation from PP-1104's wording, the boundary input written as two writes
rather than one, is recorded in the plan and passed back.
