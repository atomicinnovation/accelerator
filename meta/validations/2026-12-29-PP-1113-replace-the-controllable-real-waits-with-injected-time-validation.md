---
type: "plan-validation"
id: "2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time-validation"
title: "Validation Report: Replace the Controllable Real Waits in the Design-Automation Unit Suites with Injected Time Implementation Plan"
date: "2027-01-02T11:33:11+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time"
tags: ["build-system", "design-automation", "tests", "test-timing"]
last_updated: "2027-01-02T11:33:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Replace the Controllable Real Waits with Injected Time

Every phase is done and every check of the plan passes. One acceptance criterion
of the work item does not hold as it is written, so the item stays open (see
"Still Open").

### Implementation Status

✓ Phases 1 to 6 - merged in #422 and #427; not validated again here
✓ Phase 7: The declared daemon test - Fully implemented
✓ Phase 8: `daemon.test.js` - Fully implemented
✓ Phase 9: Measure after and prove stability - Fully implemented

### Automated Verification Results

✓ `mise run test:unit:design-automation` passes 20 times in a row: 350 cases in
29 suites each time, none skipped
✓ `mise run fix` and `mise run check` exit 0 and leave no change
✓ Bare `mise run` exits 0 and leaves no change
✓ The unit jobs pass twice on Ubuntu and twice on macOS, at the head of #438
✓ Every Decision Log anchor is on exactly one line of its file

### Breakages Tried

| Breakage | Result |
| --- | --- |
| The supervisor never sends its SIGKILL | The declared-test case fails and leaves no daemon |
| The nested test's own timeout comes before its deadline | The declared-test case fails |
| The teardown of `daemon.test.js` does not await the daemon | 11 of 13 cases fail; the daemon of the others was already leaving |
| A daemon of `daemon.test.js` ignores SIGTERM | The case fails within 8 s and leaves no daemon |
| Playwright's launch timeout is the whole budget and one second | The launch-timeout case fails |
| Every daemon starts 6.2 s late | `daemon` and `browser-warm-up` pass; with their earlier limits they fail |

### Code Review Findings

#### Matches Plan:

- The only change to `suite.js` is the SIGKILL grace that the work item allows.
- No production file changes. No caller outside the unit suites passes a grace
  or a clock, and the launcher's allowlist gains no variable.
- No suite uses `mock.timers`.

#### Deviations from Plan:

- The mutation of the hung command needed a second change, because node's own
  timeout has had the cold-start bound on top of it since #379.
- A nested run keeps the 30 s and 90 s it had, and its case's timeout grows by
  5 s. The plan would have taken that time from the nested run.
- `daemon.test.js` gives a daemon 10 s to start (D24), and the warm-up's
  following test leaves the start-up out of its deadline (D25). Both were
  follow-ups of Phases 5 and 6.
- The lane takes 21.8 s, not the expected 18 s. #418 gave the second case of
  `daemon-test-declaration` a third nested test. That case takes 21.3 s and sets
  the lane's time.

#### Potential Issues:

- Two cases of the named real-timing set still have a 7 s deadline that covers
  a start-up. PP-1113 keeps them wholly in real time, so a start-up of over 6 s
  would still fail them.
- "those of its own daemon, each with its state and CPU time" needs 1 s of
  processor time within 12 s, and failed once in 30 runs under heavy load
  before this change. It is unchanged.

### Still Open

- PP-1113 wants the margin `WL-start-up` unchanged in the converted cases. D16
  raised it from 6 s to 10 s. PP-1113 allows that for the named real-timing set
  only.

### Recommendations:

- Decide whether PP-1113 allows the longer start-up limit for the converted cases
  too. If it does, the criterion holds and the item can close.
