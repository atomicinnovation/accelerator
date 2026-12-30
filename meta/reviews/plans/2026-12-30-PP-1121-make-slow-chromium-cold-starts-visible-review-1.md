---
type: "plan-review"
id: "2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible-review-1"
title: "Plan Review: Make Slow Chromium Cold Starts Visible Implementation Plan"
date: "2026-12-30T07:39:38+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible"
target: "plan:2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality", "portability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T07:42:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Make Slow Chromium Cold Starts Visible Implementation Plan

**Verdict:** COMMENT

The logic is sound, every work-item criterion maps to a planned change, and the
three phases can merge separately. One major finding: two new tests could fail
on a busy runner because they ran a real `ps` under the production limit. The
rest are small gaps in error paths, tests and the reading guide. The plan is
acceptable but could be improved; see the findings below.

Lenses were chosen for the plan's size: the two asked for, code quality as a
core lens, and portability because `ps` differs between macOS and Linux.
Architecture and the others were skipped: nothing the plugin ships changes.

### Cross-Cutting Themes

- **The runtime test could hide its own diagnosis** (flagged by: correctness,
  code-quality) — taking the browser's pid before awaiting the failure throws
  a `TypeError` in the very case the test guards.
- **The state guide** (flagged by: correctness, portability) — the BSD manual
  has an `I` state, for a sleep longer than about 20 s, that the README text
  did not mention.

### Findings

#### Critical

None.

#### Major

- 🟡 **Test Coverage**: Two cases depend on a real `ps` finishing within 500 ms
  on a contended runner
  **Location**: Phase 2, Section 3: Supervisor tests (red)
  A `ps` slower than that is correctly reported as unreadable, and both tests
  then fail although the behaviour is right.

#### Minor

- 🔵 **Code Quality**: `browser processes: none` also covers a daemon that has
  gone
  **Location**: Phase 2, Section 4: The supervisor (green)
- 🔵 **Correctness, Code Quality**: Taking the pid before awaiting the failure
  can hide the supervisor's diagnosis
  **Location**: Phase 2, Section 3: Supervisor tests (red)
- 🔵 **Code Quality**: A failed annotation write replaces the lane's own result
  **Location**: Phase 3, Section 2: The median and its annotation (green)
- 🔵 **Correctness**: The unit case floor of 271 appears to be two below the
  real total
  **Location**: Phase 2, Section 5: The lane's floors
- 🔵 **Test Coverage**: The abandoned cold start case can pass without a cold
  start
  **Location**: Phase 2, Section 3: Supervisor tests (red)
- 🔵 **Test Coverage**: Nothing tests that an inherited `DEBUG` cannot replace
  the setting
  **Location**: Phase 1, Section 4: The supervisor (green)
- 🔵 **Test Coverage**: The silence of a passing test is checked by eye, not by
  a test
  **Location**: Phase 1, Success Criteria
- 🔵 **Test Coverage**: No case fixes the median of an even number of cold
  starts
  **Location**: Phase 3, Section 1: Unit tests (red)
- 🔵 **Portability**: `ps` inherits the developer's locale, which can change the
  CPU time format on macOS
  **Location**: Phase 2, Section 1: The process table
- 🔵 **Portability, Correctness**: The state guide omits macOS's `I` state and
  states of several characters
  **Location**: Phase 2, Section 6: Documentation
- 🔵 **Portability**: The healthy CPU time baseline is given for macOS only
  **Location**: Phase 2, Section 6: Documentation

#### Suggestions

- 🔵 **Code Quality**: The wait for the launch line is a loop with an empty body
  **Location**: Phase 1, Section 3: Runtime test (red)
- 🔵 **Correctness**: A median of 10 000.5 ms is reported as "10000ms, above
  10000ms"
  **Location**: Phase 3, Section 2: The median and its annotation (green)

### Strengths

- ✅ The failure is classified before the processes are read, a reading that
  fails becomes evidence, and the closure guard stops readings after a
  supervision has ended.
- ✅ One `ps` command serves both systems, and CPU time is printed as `ps` gives
  it, with no false precision.
- ✅ The process table becomes one small module that can be tested alone, and
  its reader is injected like the supervisor's other options.
- ✅ The runtime test ends its wait on an event, so a Playwright update that
  changes the log fails cheaply.
- ✅ Phase 3's cases cover the exact threshold, a filtered run, a failing lane
  and a single outlier.

### Recommended Changes

1. **Give the two real `ps` cases a generous limit** (addresses: the major
   finding)
2. **Report a daemon that has gone as such** (addresses: the ambiguous `none`)
3. **Read the table before the kill, and use the pid after the log assertions**
   (addresses: the hidden diagnosis)
4. **Catch a failed annotation write** (addresses: the lane's result)
5. **Add the missing assertions** (addresses: the inherited `DEBUG`, the silent
   pass, the abandoned cold start and the even count)
6. **Take the case floors from a run** (addresses: the stale floor)
7. **Complete the reading guide** (addresses: the state and baseline findings)

All were made after this pass, with two exceptions. No `LC_ALL` is set: `ps`
on macOS printed `0:00.00` under `de_DE.UTF-8`. The guide does not mention `I`:
macOS showed `S` for a process that had slept for 24 s, and for every other
sleeping process on the machine.

## Per-Lens Results

### Correctness

**Summary**: The logic is sound. The closure guard, the regular expressions and
the 500 ms limit hold up against the code. Two minor findings and two
suggestions, listed above.

### Test Coverage

**Summary**: Nearly every criterion maps to a named test at the right level.
One major finding and four minor ones, listed above.

### Code Quality

**Summary**: Small and proportionate, with clear module boundaries. Three minor
findings and one suggestion, listed above.

### Portability

**Summary**: The `ps` columns, stand-ins and process-tree walk work on both
systems. Three minor findings, listed above.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30T07:42:08+00:00

**Verdict:** COMMENT

All four lenses ran again, in two pairs.

### Previously Identified Issues

- 🟡 **Test Coverage**: Two cases depend on a real `ps` finishing within 500 ms — Resolved
- 🔵 **Code Quality**: `none` also covers a daemon that has gone — Resolved
- 🔵 **Correctness, Code Quality**: Taking the pid can hide the diagnosis — Resolved
- 🔵 **Code Quality**: A failed annotation write replaces the lane's result — Resolved
- 🔵 **Correctness**: The unit case floor — Resolved
- 🔵 **Test Coverage**: The abandoned cold start, the inherited `DEBUG`, the silent pass and the even count — Resolved
- 🔵 **Portability**: The healthy CPU time baseline — Resolved
- 🔵 **Portability**: The locale and the `I` state — Declined, with the observations that show why
- 🔵 **Code Quality, Correctness**: The empty loop and the rounded median — Resolved

### New Issues Introduced

- 🔵 **Code Quality**: Moving the `try` block into `annotate_or_report` breaks
  an existing retry test, which patches `annotate` where it is no longer called.
- 🔵 **Test Coverage**: The inherited `DEBUG` case does not say to wait for the
  launch line, which can arrive after the command's answer.

### Assessment

No critical or major finding remains. Both new findings were fixed in the plan
after this pass, and it is ready to implement.
