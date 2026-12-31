---
type: "plan-validation"
id: "2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible-validation"
title: "Validation Report: Make Slow Chromium Cold Starts Visible Implementation Plan"
date: "2026-12-31T18:00:37+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible"
tags: ["design-automation", "playwright", "daemon", "ci", "flakes"]
last_updated: "2026-12-31T18:00:37+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Make Slow Chromium Cold Starts Visible

This covers Phases 1 and 2. The result is `partial` because Phase 3 is not
started, and because the unit lane has not yet run whole on Linux.

### Implementation Status

✓ Phase 1: Put the launch log in the failure evidence - Fully implemented
✓ Phase 2: Show the browser's processes in the failure evidence - Fully
implemented; one criterion waits for the pull request's CI
✗ Phase 3: Warn when the median cold start is far above normal - Not started;
it follows as a pull request of its own

### Automated Verification Results

On macOS, at `936b0645`:

✓ `mise run test:unit:design-automation`: 287 cases in 25 suites
✓ `mise run test:integration:design-automation`: 40 cases, with no `pw:browser`
and no `browser processes` line in the output
✓ `mise run check` and the bare `mise run` exit 0
✓ `run.js` and the non-test modules directly in `lib/` are unchanged

On Linux:

✓ The two new suites of Phase 2, 18 cases, in a local x86-64 container
⚠️ The whole unit lane has not run there yet

Checked on a copy of the code, for this report:

✓ Reading the processes after the supervision has ended fails two cases,
reading them outside a cold start fails one, and keeping an inherited
`DEBUG_FILE` fails one
✓ A warm-up whose launch never returns prints the launch log and the browser's
processes too. No test holds the second; both come from the one supervisor

### Code Review Findings

#### Matches Plan:

- The supervisor alone sets `DEBUG=pw:browser`, after the inherited environment
- The failure is decided before the processes are read. The reading is given up
  after 500 ms, and one that fails becomes a line of the evidence
- Only the failing daemon's own stderr and descendants are shown

#### Deviations from Plan:

All are in the plan's Decision Log:

- An inherited `DEBUG_FILE` is dropped, since it would divert the log (D2)
- A long stderr is printed without its middle (D4)
- Each process also shows its elapsed time, its state in words and Chromium's
  process type. The type needs a second `ps` within the same 500 ms (D6, D7)
- Both systems' `ps` output is tested from recordings (D8)

#### Potential Issues:

- SIGKILL ends a slow `ps`, but not one stuck inside the kernel (D5)
- One reading can catch a slow browser asleep, so "all asleep" means most
  likely stuck, not certainly
- A hang still fails the lane as before; only its evidence is better

### Manual Testing Required:

None.

### Recommendations:

- Tick the Linux criterion when the pull request's Ubuntu unit job has passed
- At the next hang on `main`, read the evidence before changing any bound
