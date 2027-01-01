---
type: "plan-validation"
id: "2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible-validation"
title: "Validation Report: Make Slow Chromium Cold Starts Visible Implementation Plan"
date: "2026-12-31T18:00:37+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible"
tags: ["design-automation", "playwright", "daemon", "ci", "flakes"]
last_updated: "2026-12-31T20:37:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Make Slow Chromium Cold Starts Visible

All three phases are implemented. Phases 1 and 2 merged in #409; an earlier
version of this report, which their commits hold, has the detail. This one adds
Phase 3.

### Implementation Status

✓ Phase 1: Put the launch log in the failure evidence - Fully implemented
✓ Phase 2: Show the browser's processes in the failure evidence - Fully
implemented; the unit lane has since passed on Linux in #409
✓ Phase 3: Warn when the median cold start is far above normal - Fully
implemented

### Automated Verification Results

On macOS, at `9a306eee` (`861fdc10` before the branch was moved to a newer `main`):

✓ `mise run test:integration:design-automation`: 40 cases. It read 33 cold
starts, with a median of 176 ms, and raised no warning
✓ `mise run test:unit:tasks`: 15518 cases, with the guard that a job whose task
annotates prints the annotations
✓ The bare `mise run` exits 0
✓ Before the lane called the new code, seven of its 13 new cases failed: those
that expect a warning, and the one that reads the threshold in the README. The
other six are guards
✓ Without the check for a filter, or with the threshold itself counted as slow,
one of the guards fails
✓ Over the commits of all three phases, `run.js` and the non-test modules
directly in `lib/` are unchanged, and only `supervised-daemon.js` turns the
launch log on

### Code Review Findings

#### Matches Plan:

- The median, its threshold and its message are as planned, and the warning is
  raised before the lane's result is decided
- An annotation that cannot be written goes to stderr and changes no result;
  the dev build's retry shares that code

#### Deviations from Plan:

- Phase 3 has none. Two cases were added for `annotate_or_report` itself
- The deviations of Phases 1 and 2 are in the plan's Decision Log, D2 to D11

#### Potential Issues:

- One launch that hangs moves no median, so this does not report it. Phases 1
  and 2 explain such a failure
- A slowdown that stays below 10 s is not reported

### Manual Testing Required:

- [x] The pull request's Ubuntu `Run integration tests` job passes, with no
      cold-start warning unless its log shows a median above 10 s
- [x] The macOS job does too. A pull request has none, so it first runs on
      `main` after the merge. Run 53045320918 on `main`: 40 cases, no warning

### Recommendations:

- If the warning appears, compare the breakdown of the cold starts in the job's
  log with an earlier job before changing any bound
