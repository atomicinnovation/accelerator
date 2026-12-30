---
type: "plan-validation"
id: "2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites-validation"
title: "Validation Report: Cut the Real Waits from the Design-Automation Unit Suites Implementation Plan"
date: "2026-12-30T17:38:29+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites"
tags: ["build-system", "design-automation", "performance", "tests"]
last_updated: "2026-12-30T17:38:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Cut the Real Waits from the Design-Automation Unit Suites Implementation Plan

### Implementation Status

✓ Phase 1: Measure and classify, then start every suite file at once - Fully implemented; CI contention evidence passes (D21)
✓ Phase 2: Split `daemon-lifetime` - Fully implemented; CI contention evidence passes
✓ Phase 3: Split `browser-warm-up` - Fully implemented; CI contention evidence passes
✓ Phase 4: Split `supervised-daemon` - Fully implemented; CI contention evidence passes, but the burst is over the plan's rule in two macOS jobs
✓ Phase 5: Convert the slow-first-launch suite's controllable cases - Fully implemented; final-code CI runs open again since D25; the CI comparison has 3 of its 5 fast-class Ubuntu runs

The result stays partial for two criteria. The comparison needs at least 5
fast-class Ubuntu runs, and 3 of the 5 Ubuntu jobs drew a fast runner. The
final-code runs are open again, because the last limits were raised after
the ten CI jobs (D25).

### Automated Verification Results

✓ `mise run fix && mise run check` exit 0 on the stack rebased onto pull request #394
✓ `mise run` (bare default) exits 0 on the same stack
✓ Three `mise run test:unit:design-automation` runs pass on the stack rebased onto `main`, 231 cases each: 15.97, 15.30 and 16.41 s
✓ Five `mise run test:unit:design-automation` runs pass with the last limits raised (D25), 231 cases each: 16.99, 19.06, 19.73, 17.28 and 16.80 s on a busy machine
✓ CI run 52717142161, head `229469e1` (before the rebase): 5 `test-unit` jobs per OS pass, 231 lane cases each, none skipped
✓ `measure:compare-ci`: Ubuntu fast class 18.61 s (3 jobs), slow class 19.08 s (2 jobs); macOS 20.89 s (5 jobs)
✓ 20 consecutive `mise run test:unit:design-automation` runs pass, 231 cases each, median 15.00 s, loads before 7.42–15.88
✓ Lane at `--test-concurrency=21`: 231 cases, 231 passing, none skipped, 14.44 s at load 4.1
✓ Every mutation fails its converted case before and after shortening; each restored case passes
✓ Every active Decision Log anchor appears on exactly one line of its file
✓ Plan and work item frontmatter validate

### Code Review Findings

#### Matches Plan:

- The load case runs in `browser-warm-up.test.js` under "a runner that
  pays only its playwright-core load" on `onARunnerThatPaysOnlyItsLoad`
  (no first launch, the per-process load unchanged).
- The pair case runs under "a runner whose first launch only just
  outlasts a contended fast one", its first launch
  `SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS = CONTENTION_ALLOWANCE_MS +
  TIMER_GRANULARITY_MS`, no load, judged against that constant.
- The entry point case pins `FAKE_PLAYWRIGHT_IMPORT_MS: '0'` and its first
  launch is 1000 ms; its real load under the full lane is 2–3 ms, a
  mutation margin of at least 947 ms.
- The three runners are thin wrappers over one private `onARunner` in
  `warm-up-runner.js`, which also holds `followingTest`.
- `PER_PROCESS_LOAD_MS`, `FOLLOWING_TEST_DEADLINE_MS`,
  `SLOW_FIRST_LAUNCH_MS`, `WARM_UP_DEADLINE_MS` and the allowance are
  unchanged; `:76`, `:86` and `:156` keep their deadlines and bounds.
- The slow-first-launch suite holds only `:76` (margin-bound) and `:86`
  (real-timing), so the loop ends.

#### Deviations from Plan:

- `browser-warm-up.test.js` takes 11.51 s run alone, not the plan's
  ≈8 s: its top-level describes run one after another, so the two new
  describes add their time. It stays below the slow-first-launch suite
  (14.21 s), so the lane's wall time is unaffected.
- The pair case's token stays in `browser-warm-up.test.js` beside the
  fixture's own (D19), as D9 did for `daemon-lifetime`.
- The CI-evidence criteria read as jobs on the pull request's head (D21,
  the user's decision).

#### Potential Issues:

- The start-up burst had a median overhead of 3.34 s and 3.73 s in two of
  the five macOS jobs, over the plan's level of 2.5 s. The user made that
  level a warning and had the remaining short limits raised (D25).
- The two moved cases' full names (describe > case) change; their case
  names do not, so a `--test-name-pattern` on the case name selects them
  as before.
- The pair case now trusts that no contended fast launch reaches 5 s, the
  same allowance every bound in these suites trusts (D18).

### Manual Testing Required:

1. CI on the pull request's head:
  - [x] At least 2 `test-unit` jobs per OS pass (contention evidence)
  - [ ] At least 5 `test-unit` jobs per OS pass `test:unit:design-automation`
        with the limits of D25 (5 per OS passed before them)
  - [ ] At least 5 fast-class Ubuntu runs compared with the baseline
        through `measure:compare-ci`: median at most 21.5 s (3 so far)

### Recommendations:

- Read the next ordinary runs of pull requests and `main` for the two
  fast-class Ubuntu runs still needed, and for any start-up failure, which
  is the reason to cap the lane at 4 files at once on macOS (D25).
