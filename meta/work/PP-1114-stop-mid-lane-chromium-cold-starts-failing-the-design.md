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
last_updated: "2027-01-02T11:06:39+00:00"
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
test that launches a browser, other than the first in its runtime file to
do so; that first one is the one whose cold start would otherwise coincide
with the runner's first launch.

**Occurrences.** The first three rows are macOS integration failures in two
days, all on pull requests that changed only `meta/**` (and a Linear sync
state file), so the defect is pre-existing. The last two rows, added on
2026-12-31, are from 2026-12-30, before the fix merged:

| Run / attempt | Job | Test | Error |
|---|---|---|---|
| 52506185380 / 1 (PR #364) | 162440347855 | `wait_for: caller timeout shorter than wall clock returns natural timeout without kill` (`test-run.js`, timeout 15000) | `daemon deadline of 14000ms passed while waiting on cold-start: request … (navigate) launched Chromium 302ms ago and its page is not yet set up` |
| 52506185380 / 2 (PR #364) | 162451738286 | `a cross-origin navigate carries no bearer to the off-site origin` (`daemon-runtime.test.js`, timeout 30000) | `daemon deadline of 29000ms passed while waiting on cold-start: request … (navigate) began launching Chromium 25999ms ago and has not finished` |
| 52525692518 / 1 (PR #366) | 162506408743 | `a cross-origin navigate carries no bearer to the off-site origin` | the same, "began launching Chromium 26749ms ago and has not finished" |
| 52667541532 / 1 (`main`) | 162990617722 | `wait_for: caller timeout shorter than wall clock returns natural timeout without kill` | `daemon deadline of 14000ms passed while waiting on cold-start: request … (navigate) began launching Chromium 9949ms ago and has not finished` |
| 52702668098 / 1 (PR #380) | 163105877851 | `a same-origin subresource fired during a following command stays authenticated` (`daemon-runtime.test.js`) | `daemon deadline of 29000ms passed while waiting on cold-start: request … (navigate) began launching Chromium 25273ms ago and has not finished` |

The two added launches are shorter than the 26749 ms that sizes the bound
below, so the bound stands. The text that follows is about the first three.

In the first, the test had used about 13.7 s (14000 ms less the 302 ms since
launch) loading playwright-core and launching Chromium before page setup
began; in the other two, Chromium was still launching after about 26 s. In
every case `server-stopped.json` was `none` (the daemon had not stopped),
and the warm-up had completed (cold starts of 2858 to 3817 ms). Neither of
the two tests is the first browser test of its file. The same logs show the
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

- The warm-up itself, which PP-1080 owns. The first browser test of each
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

- [x] Given a completed warm-up and a mid-lane daemon test whose own cold
      start is delayed (with a fake or delayed browser) beyond the daemon
      deadline that test had before the fix (its timeout then, less 1 s)
      but within the cold-start bound, when it runs, then it passes with its
      assertions unchanged, with no `DaemonDeadlinePassed` in any phase and
      no `node --test` timeout. The new regression test that sets this up
      fails against the code before the fix, naming
      `cold-start`, and passes after it, with timing bounds that do not
      depend on CPU speed (lower bounds from times the daemon records
      itself, upper bounds leaving at least 5 s for contention).
- [x] Given a cold start that never finishes, when a daemon test runs, then
      it fails before the `node --test` timeout that covers the cold start
      (Requirement 1) with `DaemonDeadlinePassed`
      naming `cold-start` and carrying `server-stopped.json` and the
      daemon's stderr. The existing daemon tests pass with their assertions
      unchanged.
- [x] Every daemon test in both runtime files is subject to the cold-start
      bound, checked by a test that fails if any daemon test in either file
      is declared outside the mechanism that applies it.
- [x] The cold-start bound, whatever fix is chosen, exceeds by at least 5 s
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
- [x] `tasks/README.md`'s design-automation section states the cold-start
      bound, and it matches the value in the code.
- [x] `mise run` exits 0.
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
      *So far (2027-01-01):* the count starts again after run 53057749249, and
      stands at 1 of 20: 164302434456 (run 53060002326), 40 of 40. Before that,
      three runs of `main` failed on a hung browser start: 53002326841,
      53053643987 and 53057749249. See "Why a start hangs" below.
      *So far (2027-01-02):* 13 of 20. Run 53126185927 failed on a hung start
      in its first attempt, so the count starts again. It starts with the merge
      of PP-1143 (#418), which runs this lane last. Since then 13 macOS jobs on
      `main` ran the lane, and each passed 40 of 40: runs 53142740328,
      53150640227, 53160195466, 53164650989, 53167141745, 53174291687,
      53179743466, 53182801332, 53191115882, 53197026059, 53233789910,
      53248647335 and 53248652994. In three more runs the job got no runner:
      53157150779, 53189437963 and 53191101698. They do not count.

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

## Dependencies

- Blocked by: none.
- Blocks: none. On 2026-12-30 the coordinator decided that this item does
  not block PP-1022, which needs only prereleases and has no macOS CI
  experiment left to run.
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

### Findings

#### The cold starts that size the bound (2026-12-30)

**`COLD_START_BOUND_MS` is 32000.** It is the larger of 32000 and the
largest cold start in the evidence plus 5000, rounded up to a whole second.
The largest is the incomplete launch counted at 26749 ms: 26749 + 5000 =
31749, which rounds up to 32000. The largest cold start that finished,
21640 ms, would ask for 26640 ms.

**Selection rule**, written before any job log was opened. A job is eligible
if it is a macOS `Run integration tests` job of the `Main` workflow that:

- ran for a push to `main`, or for a pull request that touches neither the
  playwright harness, `tasks/test/integration.py` nor
  `tasks/test/design_automation.py`;
- belongs to a run created after the warm-up reached `main` (merge
  `1bac45d3`, 2026-12-28 00:56 UTC); and
- got a runner and concluded in success or failure.

Runs cancelled on their only attempt were skipped. A re-run that only
carries a passed job over counts once, under its earliest attempt. The 30
eligible jobs that started most recently, as of 2026-12-30 02:40 UTC, were
chosen, plus the first three in the Occurrences table; one of those was already
among the 30, so there are 32 jobs. None was dropped.

In all 32 the warm-up had completed, and release-guard's macOS builds ran
(13 tests passed) and finished before the design-automation lane began. The
hooks, tasks and conformance lanes ran alongside. The table and the
totals cover every printed `# cold start` line, including that of each
file's first browser test.

| Run / attempt | Job | Branch | Release-guard builds ran | Largest cold start (ms) | Of which launch (ms) |
|---|---|---|---|---|---|
| 52652917433 / 1 | 162942585530 | PP-1106-parse-task-modules-once | yes | 5772 | 609 |
| 52650085123 / 1 | 162932946630 | `main` | yes | 16264 | 11558 |
| 52652627445 / 1 | 162941580947 | pp-1109-orchestration-feedback | yes | 6170 | 1091 |
| 52635570749 / 1 | 162884940937 | PP-1002-topic-view | yes | 7749 | 1819 |
| 52637549539 / 1 | 162894348517 | pp-1104-decode-streamed-output | yes | 4638 | 698 |
| 52635573290 / 1 | 162884837890 | PP-994-generic-set-model-indexing-and-api | yes | 21640 | 16704 |
| 52635801834 / 1 | 162887462962 | PP-999-set-page-reference-design | yes | 7921 | 1989 |
| 52627161801 / 2 | 162877535111 | pp-1109-orchestration-feedback | yes | 5180 | 1064 |
| 52635780031 / 1 | 162888258411 | PP-1000-sources-rendering-in-the-visualiser | yes | 9451 | 3235 |
| 52635571644 / 1 | 162884369998 | PP-996-library-links-by-document-id | yes | 7242 | 1533 |
| 52634316351 / 1 | 162880177415 | `main` | yes | 4875 | 915 |
| 52629585723 / 1 | 162864516724 | PP-1106-parse-task-modules-once | yes | 4247 | 1242 |
| 52631415021 / 1 | 162870453462 | `main` | yes | 5548 | 915 |
| 52628450609 / 1 | 162860434293 | pp-1105-seed-request-limit-record | yes | 5946 | 1244 |
| 52624905378 / 1 | 162848434395 | pp-1095-baseline-references | yes | 7458 | 1515 |
| 52624891208 / 1 | 162848385997 | PP-995-research-sources-parser | yes | 3121 | 437 |
| 52617357164 / 1 | 162822723131 | `main` | yes | 4808 | 913 |
| 52616955738 / 1 | 162821623253 | pp-1105-seed-request-limit-record | yes | 9425 | 7162 |
| 52616139647 / 1 | 162819367656 | pp-1109-orchestration-feedback | yes | 6282 | 2070 |
| 52604937610 / 2 | 162795711894 | PP-1098-skill-script-gate | yes | 7421 | 1411 |
| 52607869967 / 1 | 162790298197 | pp-1104-decode-streamed-output | yes | 6710 | 804 |
| 52594299397 / 1 | 162743536399 | PP-1098-skill-script-gate | yes | 6932 | 1905 |
| 52584867065 / 1 | 162711008684 | `main` | yes | 5485 | 1146 |
| 52582370841 / 1 | 162702589112 | pp-1022-pull-request-comparison | yes | 7677 | 1129 |
| 52578315468 / 1 | 162688656208 | pp-1022-pull-request-comparison | yes | 5605 | 457 |
| 52575643413 / 1 | 162678979230 | pp-1102-orchestration-skills-v1 | yes | 4779 | 1017 |
| 52541146360 / 1 | 162559253983 | pp-1102-orchestration-skills-v1 | yes | 6420 | 775 |
| 52539274800 / 1 | 162552539761 | `main` | yes | 6753 | 1424 |
| 52533816980 / 1 | 162534087442 | pp-1022-prereleases-2-and-3 | yes | 8620 | 1668 |
| 52525692518 / 1 | 162506408743 | pp-1022-prereleases-2-and-3 | yes | 5206 | 679 |
| 52506185380 / 1 | 162440347855 | linear-sync-2026-12-29 | yes | 12458 | 11151 |
| 52506185380 / 2 | 162451738286 | linear-sync-2026-12-29 | yes | 7885 | 4944 |

The last three rows are the failed jobs. Their failed tests print no
`# cold start` line, so the table holds only the cold starts that finished
there; the launches of 26749 ms (job 162506408743) and 25999 ms (job
162451738286) are counted separately.

Over the 1053 cold starts that finished: median 2992 ms, 95th percentile
5605 ms, 99th percentile 8014 ms, largest 21640 ms. Five took over 10 s, in
three jobs, and all five spent 11 to 17 s in the launch.

**Slow or hung?** The evidence shows that a slow launch can finish, and does
not settle whether the two incomplete ones would have.

- Launches of 16704, 13956, 11806, 11558 and 11151 ms all finished, and
  their tests passed. Before this, the longest launch known to have
  finished was 11151 ms.
- In all four jobs with a finished launch over 6 s (162884837890,
  162932946630, 162821623253 and 162440347855), the two runtime files were
  each launching a browser at the same time, and both launches were slow;
  the two tests ended within about two seconds of each other. In job
  162440347855 the second of the pair is the failed `wait_for` test.
  `test-run.js`'s times are worked out from its tests' durations, since its
  output is printed at the end.
- The two incomplete launches do not fit that pattern. Both were in `a
  cross-origin navigate carries no bearer to the off-site origin`, and in
  both `test-run.js` had finished its browser tests, so the launch stalled
  alone. That test launched in 238 to 1325 ms in 29 of the other 30 jobs,
  and in 11151 ms in the other. The next launch took 803 ms in job
  162506408743 and 4944 ms in job 162451738286.
- So a hang remains possible for those two. If so, the lane will still
  fail, at the bound, naming `cold-start`.

**What the bound leaves.** "Began launching Chromium Nms ago" leaves out the
playwright-core load, which the bound does charge, so the two incomplete
cold starts had spent more than 25999 and 26749 ms. They had spent less than
their 29000 ms deadline, so 32000 is more than 3 s above both.

#### Why a start hangs (2027-01-01)

A read-only study of 44 macOS integration jobs of 30 and 31 December.

- **The whole hosted machine seems to stall once, about 294 to 318 s after the job
  starts.** 13 stalls were found, and 11 of them began in that time.
- **A job meets it only if this lane runs then.** 13 of the 26 jobs whose lane ran
  at about that time stalled, and none of the other 18. Two jobs had a first start
  of 4.6 and 4.9 s just after it, which is not counted as a stall.
- **Most stalls end and only slow the starts down.** When one lasts longer than the
  bound of 32 s, the test fails.
- **The cause is not known.** No stack of a hung browser exists yet. Node 26 is not
  the cause, since the stalls are older.
- The assumption below that the failures are slow starts and not hung ones is
  therefore doubtful. Nothing has been changed for it yet.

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
