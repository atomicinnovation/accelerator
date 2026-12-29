---
type: "work-item"
id: "PP-1114"
external_id: "PP-1114"
aliases: ["draft-37k0j4"]
title: "Stop mid-lane Chromium cold starts failing the design-automation integration tests on macOS"
date: "2026-12-29T23:19:07+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-1080", "work-item:PP-1022"]
tags: ["build-system", "ci", "flakes", "design-automation", "macos"]
last_updated: "2026-12-29T23:19:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1114: Stop mid-lane Chromium cold starts failing the design-automation integration tests on macOS

**Kind**: Bug
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

On `macos-latest`, `test:integration:design-automation` still fails now and
then because a daemon test's Chromium cold start outlasts that test's daemon
deadline. PP-1080's warm-up runs once per lane, before either runtime file
starts, and absorbs the runner's first Chromium launch; but every daemon test
starts its own daemon and pays its own cold start, and under the integration
job's contention a later test's cold start sometimes takes about 13 s to more
than 26 s. A single failure fails the macOS integration job, so this item
makes a slow but progressing mid-lane cold start stop failing the lane, while
a cold start that never finishes still fails it, naming its phase.

## Context

**Terms.** *Daemon test*, *daemon deadline* and the phases (`start-up`,
`cold-start`, `command`, `reply`) are PP-1080's. Every daemon test in the two
*runtime files*,
`skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js`
and `.../playwright/test-run.js`, runs under a supervisor whose *daemon
deadline* is the test's `node --test` timeout less a 1 s diagnosis
allowance, and which fails with `DaemonDeadlinePassed` naming the phase it
was waiting on. A *cold start* is a daemon's playwright-core load, Chromium
launch and first page setup, which every test's `# cold start` TAP line
breaks down. The *warm-up* is PP-1080's single Chromium launch per lane,
made before either runtime file starts. A *mid-lane* test is any daemon
test that is not the first daemon test of its runtime file; the first of
each file is the one whose cold start would otherwise coincide with the
runner's first launch.

**Occurrences.** Three macOS integration failures in two days, all on pull
requests that changed only `meta/**` (and a Linear sync state file), so the
defect is pre-existing:

| Run / attempt | Job | Test | Error |
|---|---|---|---|
| 52506185380 / 1 (PR #364) | 162440347855 | `wait_for: caller timeout shorter than wall clock returns natural timeout without kill` (`test-run.js`, timeout 15000) | `daemon deadline of 14000ms passed while waiting on cold-start: request … (navigate) launched Chromium 302ms ago and its page is not yet set up` |
| 52506185380 / 2 (PR #364) | 162451738286 | `a cross-origin navigate carries no bearer to the off-site origin` (`daemon-runtime.test.js`, timeout 30000) | `daemon deadline of 29000ms passed while waiting on cold-start: request … (navigate) began launching Chromium 25999ms ago and has not finished` |
| 52525692518 / 1 (PR #366) | 162506408743 | `a cross-origin navigate carries no bearer to the off-site origin` | the same, "began launching Chromium 26749ms ago and has not finished" |

In the first, the test had used about 13.7 s (14000 ms less the 302 ms since
launch) loading playwright-core and launching Chromium before page setup
began; in the other two, Chromium was still launching after about 26 s. In
every case `server-stopped.json` was `none` (the daemon had not stopped),
and the warm-up had completed (cold starts of 2858 to 3817 ms). Neither of
the two tests is the first daemon test of its file. The same logs show the
lane's other cold starts at about 1 to 8 s, with outliers: a launch of
11151 ms (cold start 12458 ms) in job 162440347855, and a launch of 4944 ms
(cold start 7885 ms) in job 162451738286 right after the failure. The other
integration lanes (hooks, tasks, conformance) run alongside on the same
runner. The audit that found these read only the jobs of re-run and failed
runs, so the failure rate per macOS integration job is not known.

**Watch list.** Until this item is fixed, both test names are on the merge
watch's flaky list: the coordinator agent that watches pull requests to
merge re-runs a macOS integration job that fails only on known flaky tests,
rather than treating it as a real failure. That list lives outside this
repository, in the coordinator's `merge-watch.sh`. It hides this defect from
the merge watch; it is not a fix.

## Requirements

Reproduction, as observed in CI: on `macos-latest`,
`test:integration:design-automation` runs alongside the other integration
lanes. A mid-lane daemon test's cold start (most often its Chromium launch)
takes longer than the test's daemon deadline, and the test fails with
`DaemonDeadlinePassed` naming `cold-start`. On demand, the symptom is
reproduced deterministically by delaying a mid-lane daemon test's browser
launch past its daemon deadline (as the first acceptance criterion's
regression test does); the CI experiment harness (`tasks/README.md`, "The
ci-experiment namespace") reproduces the real contention when needed.

Expected: a daemon test whose cold start is slow but finishes passes or fails
on its own assertions; a cold start that does not finish within a bounded
time fails, naming `cold-start`, before the `node --test` timeout.

Actual: a slow but progressing cold start fails the test, and with it the
macOS integration job.

Required:

1. A *cold-start bound* is stated: the longest a daemon test's cold-start
   phase alone (load, launch and page setup) may take before the test fails
   naming `cold-start`. A daemon test, mid-lane or first in its file, whose
   cold start finishes within that bound does not fail for its cold start. The bound sits inside
   the `node --test` timeout that covers the cold start after the fix: the
   test's own if the cold start stays in the test body, in which case every
   daemon test's timeout must exceed the bound plus the time its commands
   need; or a hook's, if the fix moves the cold start out of the test body.
   It is stated in the code and in `tasks/README.md`'s design-automation
   section.
2. PP-1080's diagnosability holds: a cold start that does not finish within
   the bound fails the test before the `node --test` timeout that covers
   the cold start (Requirement 1), naming
   `cold-start`, with `server-stopped.json` and the daemon's stderr.
3. The fix applies to every daemon test in both runtime files, not only the
   two that have failed.

Out of scope:

- The warm-up itself, which PP-1080 owns. The first daemon test of each
  runtime file is subject to the cold-start bound like every other, but no
  failure of it in CI has been seen since the warm-up landed.
- Unit-lane tests that wait on real time; draft-dtadw4 ("Replace the
  controllable real waits in the design-automation unit suites with injected
  time") covers them.
- Changing the CI workflow, runner sizes or job scheduling, or how
  `test:integration:design-automation` runs relative to the other
  integration lanes. Changes inside the lane (how the two runtime files and
  their daemons run, in `tasks/test/integration.py` and the playwright
  harness) are in scope.
- macOS runner starvation (jobs that never get a runner).

## Acceptance Criteria

- [ ] Given a completed warm-up and a mid-lane daemon test whose own cold
      start is delayed (with a fake or delayed browser) beyond the daemon
      deadline that test had before the fix (its timeout then, less 1 s)
      but within the cold-start bound, when it runs, then it passes with its
      assertions unchanged, with no `DaemonDeadlinePassed` in any phase and
      no `node --test` timeout. The new regression test that sets this up
      fails against the code before the fix, naming
      `cold-start`, and passes after it, with timing bounds that do not
      depend on CPU speed (lower bounds from times the daemon records
      itself, upper bounds leaving at least 5 s for contention).
- [ ] Given a cold start that never finishes, when a daemon test runs, then
      it fails before the `node --test` timeout that covers the cold start
      (Requirement 1) with `DaemonDeadlinePassed`
      naming `cold-start` and carrying `server-stopped.json` and the
      daemon's stderr. The existing daemon tests pass with their assertions
      unchanged.
- [ ] Every daemon test in both runtime files is subject to the cold-start
      bound, checked by a test that fails if any daemon test in either file
      is declared outside the mechanism that applies it.
- [ ] The cold-start bound, whatever fix is chosen, exceeds by at least 5 s
      the largest cold start in the evidence: every mid-lane `# cold start`
      line of at least 10 macOS `test-integration` jobs that run `main`'s
      code from before the fix with the other integration lanes alongside
      (`main`, CI experiments, or pull requests that touch neither the
      design-automation lane nor the playwright harness), and the two
      incomplete
      cold starts above, each counted, as a deliberate floor, at the launch
      time it had recorded (25999 ms and 26749 ms); the load before each
      launch is not known, so the bound is at least 31749 ms. The evidence,
      with the run ids and whether release-guard's macOS builds ran in each
      job, is recorded on this item.
- [ ] `tasks/README.md`'s design-automation section states the cold-start
      bound, and it matches the value in the code.
- [ ] `mise run` exits 0.
- [ ] Post-merge, recorded later, as a check that supports rather than
      proves the fix: the next 20 macOS `test-integration` jobs after merge
      show no failure of a daemon test in the design-automation lane,
      neither a `node --test` timeout nor `DaemonDeadlinePassed` in any
      phase. A failure whose cause has been handed to a sibling item that
      exists and is named in Dependencies is recorded with the runs
      checked, and its job does not count toward the 20.
      The runs checked are recorded on this item, with whether PP-1022
      changed release-guard's macOS builds in that window, and the
      coordinator agent is told that the two test names can leave the
      merge watch's flaky list.

## Open Questions

- Which fix: keep each test's cold start outside its daemon deadline (as
  the daemon already keeps it outside its first command's *operation
  budget*, the daemon's own time limit for running one command, which
  `test-run.js`'s "the Chromium cold start is not charged to the first
  operation budget" checks), share a warm browser across tests,
  reduce how many cold starts in the two runtime files overlap, or raise
  the budgets. Research and planning choose; the requirements and
  acceptance criteria hold whichever is chosen. If the choice changes test
  isolation (a shared browser), the item is re-scoped before planning
  continues.
- Does PP-1022's next macOS experiment now wait on this item (see
  Dependencies)? The project owner, who made the 2026-12-27 decision,
  confirms; until then Blocks stays "possibly".

## Dependencies

- Blocked by: none.
- Blocks: possibly PP-1022's next macOS CI experiment. On 2026-12-27 the
  project owner decided that experiment waits until PP-1080's flake is fixed on
  `main`; these mid-lane failures are the mode of that flake that still
  recurs. Whether the gate now passes to this item is for the project
  owner to confirm (Open Questions).
- Related:
  - PP-1080, which added the supervisor, the phase diagnosis and the
    warm-up. Its post-merge check classifies `cold-start` failures as first
    or mid-lane; the mid-lane mode is handed to this item, so PP-1080's
    check lists such failures and does not count them, and PP-1080 links
    this item once it has its key.
  - PP-1022, which may remove, move or shrink release-guard's macOS builds,
    part of the contention under which cold starts slow down; the evidence
    and the post-merge check record whether it did.
  - PP-1024, the parent for recurring flakes.
  - draft-dtadw4, injecting time into the unit suites' real waits, raised
    alongside this one; it does not cover this integration lane.
- External: GitHub-hosted `macos-latest` runners, for the evidence and the
  post-merge check; they are scarce and their image changes over time.
- External: the merge watch's flaky list in the coordinator's
  `merge-watch.sh`, outside this repository; the two test names leave it
  once the post-merge check passes.

## Assumptions

- The three failures share one cause: a slow but progressing cold start
  under the integration job's contention, not a hung Chromium. If a cold
  start is found to hang rather than progress, that cause goes to a sibling
  item under PP-1024.

## Technical Notes

- The daemon deadline is `timeout - DIAGNOSIS_ALLOWANCE_MS` (1000 ms), set
  in `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js`;
  the failing tests declare `{ timeout: 15000 }` (`test-run.js:246`) and
  `{ timeout: 30000 }` (`daemon-runtime.test.js:423`).
- The two runtime files run side by side under `node --test`, so their
  cold starts can overlap; `test-run.js`'s output appears in one burst at
  the end of the lane in the logs. TAP numbers (17 and 37 of 39) count
  across both files.
- Job logs expire under GitHub's retention; the excerpts above are kept
  here.

## Drafting Notes

- Kind is bug and priority high, matching PP-1080: each failure costs a
  macOS integration job and a re-run.
- Parent is PP-1024, as for PP-1080, since this is a recurring flake.
- Treated as distinct from PP-1080: PP-1080 fixed the first-test cold start
  and made failures diagnosable; these failures are mid-lane, after a
  completed warm-up, and are the mode PP-1080's post-merge check says the
  warm-up does not reach.
- The budget rule (at least 10 jobs, largest plus 5 s) is carried over from
  PP-1080 so the two items judge budgets the same way; it applies to the
  cold-start bound whatever fix is chosen, and the incomplete launches count
  as lower bounds, so the bound is at least 31749 ms. Keeping the post-merge
  check on this item, as PP-1080 does, is deliberate: the item is not done
  until the lane is seen to hold on CI.
- The post-merge check counts a failure in any phase, as PP-1080's does, so
  a fix that only moves the failure to another phase does not pass it.

## References

- Source: the coordinator's re-run audit of PRs #359 to #367 (2026-12-29),
  kept outside this repository; the Occurrences table holds every failure
  it found in this lane.
- Related: `meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
- Related: `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- Related: draft-dtadw4, in its own workspace until it is pushed and merged
- Related: `tasks/README.md`, the design-automation lane's section and "The
  ci-experiment namespace"
- Runs: https://github.com/atomicinnovation/accelerator/actions/runs/52506185380,
  https://github.com/atomicinnovation/accelerator/actions/runs/52525692518
