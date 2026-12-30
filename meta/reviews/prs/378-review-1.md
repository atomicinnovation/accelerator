---
type: "pr-review"
id: "378-review-1"
title: "[PP-1084] First phase: prove what system DNS tests can do on the macOS runner"
date: "2026-12-30T03:44:18+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:378"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "portability", "code-quality", "safety"]
review_number: 1
pr_number: 378
tags: ["cli", "dns", "macos", "testing"]
last_updated: "2026-12-30T03:44:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #378 - [PP-1084] First phase: prove what system DNS tests can do on the macOS runner

**Verdict:** COMMENT

The helpers are small and clear, their processes are cleaned up on every path a test can fail by, and nothing breaks Linux or skips silently in CI. One finding matters for this phase: a `dns-sd` that never reached the daemon is reported as silence, so a test whose result decides whether Phase 3 starts can pass without evidence. The other two are about failure messages, which matter here because a failure on the runner is itself a result. The `macos-latest` unit test job had not finished when this review was written.

### Cross-Cutting Themes

- **A failure on the runner should explain itself** (flagged by: correctness, code-quality, test-coverage). A stalled lookup, a refused daemon and a failed registration are currently hard to tell apart from the results the tests are looking for, or from each other.

### Strengths

- ✅ `RunningTool` kills and reaps its `dns-sd` on drop, and `RegisteredHost` owns each registration before it waits, so a failing or panicking test leaves nothing behind. No Cargo profile sets `panic = "abort"`, and the nextest limit covers a test that hangs.
- ✅ `stop` kills the child before it reads the pipes, so reading cannot block on a tool that never exits.
- ✅ There is no silent skip in CI: the sandbox helper panics when `CI` is set, the task runner passes `CI` through to the tests, and a test exercises both branches.
- ✅ Linux is unaffected: the module and the test file are gated to macOS and add no dependency.
- ✅ An answer line that cannot be read panics with the line in it, and the sandbox test first makes the same lookup without the sandbox.

## Inline Comments

### `cli/http-test-support/src/system_dns.rs:87-92` — A `dns-sd` that never asked the daemon is reported as silence
**Severity**: major | **Confidence**: high | **Lens**: Test Coverage

`heard_in("")` is silence from both families, and the assertion here only covers a `dns-sd` that ends by itself. One that is still starting, or stuck connecting to the daemon, when `wait` runs out is killed with no output and also counts as silence.

I checked this on a Mac: `dns-sd` suspended straight after it starts, then killed, leaves empty output, exactly like a genuinely silent lookup.

**Impact**: on a stalled runner, `a_local_name_nobody_registered_is_met_with_silence` passes without the question being asked. So can the last lookup in `a_dropped_host_is_no_longer_registered`. The first is one of the results that decides whether Phase 3 starts, and it has no control of its own.

**Suggestion**: give the silence a control. For example, while the silent lookup waits, look up a `.invalid` name for the same time and require `NoSuchRecord`, which shows that this machine could start `dns-sd` and get an answer within the wait.

Requiring the `...STARTING...` banner does not work as the code stands: into a pipe, `dns-sd` does not flush it until an answer arrives, so a silent lookup never shows it. The unit test `a_banner_alone_is_silence_from_both_families` therefore models output that a killed silent lookup does not produce; empty output is the real case.

---

### `cli/http-test-support/src/system_dns.rs:134-146` — A failed registration spins, then reports only a timeout
**Severity**: minor | **Confidence**: high | **Lens**: Correctness, Code Quality

`await_answers` reduces each lookup to a yes or no, which loses two things.

- **Refusals (Correctness)**: `system_lookup` returns at once on `Refused`, so `wait` paces nothing. With the daemon denied, a refused lookup takes under 30 ms here, so the loop starts `dns-sd` back to back for the full 10 s.
- **The cause (Code Quality)**: the panic says only "was not answered within 10s". It drops the last `SystemLookup`, and nothing reads the output of the registering `dns-sd -P`, which does print why it failed (for example `DNSServiceCreateConnection returned -65563`).

**Impact**: a refused daemon, a failed registration and an answer for one address of two all look the same. This phase exists to learn what the runner does, so its failure message should say which one happened.

**Suggestion**: panic at once on `Refused(code)`, and put the last lookup and the registrations' output in the timeout message.

---

### `cli/http-test-support/tests/system_dns.rs:175-179` — Bare assertions hide the sandboxed run's output
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

These three assertions carry no message, unlike `assert_one_test_passed` just above.

**Impact**: if one fails on the runner, the log shows only the expression, such as `!ci_run.status.success()`. The child's captured output, which explains the failure, is lost.

**Suggestion**: include the run's output in each message, for example by binding each run's stderr once and passing it to the assertions.

## Per-Lens Results

### Correctness

**Summary**: The lookup, parsing and clean-up logic is sound. No defect was found that skips silently in CI or breaks Linux.

**Comments**:

- 🔵 `system_dns.rs:137` — a refused lookup is retried without pause and reported as unanswered (minor, high confidence). Merged into the second inline comment. Confirmed by timing a refused lookup.

### Test Coverage

**Summary**: The tests match what the phase sets out to prove, and most have a positive control. The exception is silence.

**Comments**:

- 🟡 `system_dns.rs:87` — a `dns-sd` that never got going is reported as silence (reported as minor, high confidence). Raised to major, because the phase's go or no-go decision rests on that answer. The lens also proposed requiring the banner line; a check showed that `dns-sd` does not flush it into a pipe, so the comment proposes a control lookup only.

### Portability

**Summary**: The code is cleanly gated and nothing breaks Linux.

**Dropped findings**:

- No CI job lints the macOS-only code. This is true, because clippy runs only on Ubuntu, but the plan lists a macOS lint step under what it will not do and relies on `mise run` on a Mac before merge.
- The control lookup needs the stock hosts file entry for `broadcasthost`. The plan chose that name so that the test needs no network, macOS ships the entry, and the assertion prints the lookup if it is missing.

### Code Quality

**Summary**: The helpers are well named and proportionate, and each child process has one clear owner.

**Comments**:

- 🔵 `system_dns.rs:137` — a failed registration is reported only as a timeout (minor, high confidence). Merged into the second inline comment.
- 🔵 `tests/system_dns.rs:175` — bare assertions hide the sandboxed run's output (minor, high confidence).

### Safety

**Summary**: Child processes are cleaned up when a test passes, fails or panics, and the nextest limit covers timeouts. No findings.

---
*Review generated by /accelerator:review-pr*
