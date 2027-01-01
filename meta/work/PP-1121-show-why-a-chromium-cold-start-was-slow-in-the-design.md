---
type: "work-item"
id: "PP-1121"
external_id: "PP-1121"
aliases: ["draft-2ahkmx"]
title: "Make slow Chromium cold starts visible in the design-automation integration lane"
date: "2026-12-30T07:03:43+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
parent: "work-item:PP-1024"
blocked_by: ["work-item:PP-1107", "work-item:PP-1114"]
relates_to: ["work-item:PP-1080"]
tags: ["build-system", "ci", "flakes", "design-automation", "macos"]
last_updated: "2027-01-01T09:42:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1121: Make slow Chromium cold starts visible in the design-automation integration lane

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

When a daemon test in `test:integration:design-automation` fails during its
Chromium cold start, its evidence should include Playwright's own browser
launch log, which shows how far the launch got, and the state and CPU time of
the browser's processes, which tell a slow launch from a stuck one. When a
run's cold starts are far slower than usual, the CI job should carry a warning annotation that
fails nothing. PP-1114 made the lane tolerate slow cold starts; this item keeps
them visible.

## Context

**Terms.** *Daemon test*, *cold start* and *cold-start bound* are PP-1114's.
A daemon test runs under the supervisor in
`skills/design/inventory-design/scripts/playwright/supervised-daemon.js`,
which starts the daemon and, when a wait on it fails, prints the phase waited
on, `server-stopped.json` and the daemon's stderr. A cold start is one
daemon's playwright-core load, Chromium launch and first page setup. Every
one that finishes prints `# cold start <n>ms (…)` in the lane's TAP output.
The cold-start bound, 32 s, is the most cold start a test may spend before it
fails. The *warm-up* is the one Chromium launch the lane makes, under the same
supervisor, before its two suites start.

The supervisor sits among the plugin's scripts but only tests and the warm-up
use it. The *shipped daemon* is what a real crawl runs: `run.js` and the
modules in `lib/` that it loads.

**Slow or stuck.** Two of the macOS failures behind PP-1114 were launches
still running after about 26 s. Nothing showed whether Chromium had started,
complained or done nothing, because the daemon's stderr holds nothing about
the launch.

It happened again on `main` on 2026-12-31, after PP-1114, and the failed job
held back a prerelease:

| Run | Job | Test | Error |
|---|---|---|---|
| 53002326841 (`main`) | 164111336952 (macOS) | `a refused origin is still blocked with the auth-header route installed` (`daemon-runtime.test.js`) | `cold start outlasted its bound of 32000ms while waiting on cold-start: request … (navigate) began launching Chromium 29871ms ago and has not finished` |

The job's other cold starts took 1.0 to 4.1 s, and the ones just before and
after it 2.2 and 3.0 s. So this looks more like one stuck launch than a slow
runner, but its log holds no stderr and cannot settle it.

**Slow but passing.** Since PP-1114, a test tolerates up to 32 s of cold
start. The usual one takes 3 s. A Chromium or Playwright update that made
every cold start take 25 s would leave the lane green and minutes slower, and
nobody would be told.

**Decision.** On 2026-12-30 the user decided on two changes, in one item:

1. When a daemon test fails while a cold start runs, its evidence includes
   Playwright's own browser launch log, so that a slow launch can be told from
   a stuck one.
2. The CI run gets an annotation, which fails nothing, when a run's median
   cold start is far above normal (about 10 s; the usual is 3 s).

The log meets the first aim only in part: it separates a Chromium that never
started, exited or complained from one that is running, but not a slow one
from a stuck one. See "What it cannot show" below. So on 2026-12-30 the
coordinator decided that the evidence also shows how much CPU time the browser
has used. A probe then found that CPU time needs the process state beside it;
see "The browser's processes" below.

## Requirements

1. When a wait on a supervised daemon fails while its cold start is running,
   the failure's evidence includes Playwright's browser launch log: the
   `pw:browser` lines, each with the time it was written. This covers the
   warm-up too. A failure after the cold start may also carry the log; nothing
   filters it out.
2. Only daemons started by the supervisor write that log. The shipped daemon
   does not turn it on, because the log repeats what pages print to their
   console.
3. When a wait on a supervised daemon fails while its cold start is running,
   the evidence also lists the browser and its helper processes, each with its
   process id, state, CPU time so far and name, on macOS and on Linux. This
   covers the warm-up too. If there are none, or they cannot be read, the
   evidence says so. They are read once, after the failure has been decided.
   The reading is given up after 500 ms, within the 1 s that a daemon test
   keeps for its diagnosis, and never changes which failure is reported. A
   test that passes reads nothing.
4. When the lane runs without `--filter` and the median of its suites'
   finished cold starts (the mean of the middle two for an even count) is
   above 10 000 ms, it raises one warning annotation
   through `tasks/shared/workflow_annotations.py`. The warm-up does not count.
   The annotation gives the median, the number of cold starts and the
   threshold. It never changes whether the lane passes, and it is raised
   whether or not tests failed. Each CI job's lane judges its own median.
   Outside CI that module prints the annotation to stderr.
5. `tasks/README.md`'s design-automation runtime lane section says what the
   launch log shows, what it cannot show, how to read the browser's processes
   beside it, and when the annotation appears.

Out of scope:

- Changing the cold-start bound, any timeout, or what fails the lane.
- Finding or fixing the cause of slow launches.
- The shipped daemon, the launcher and `PROTOCOL.md`.
- Workflow changes. The `test-integration` job already prints the annotations
  file in its last step.

## Acceptance Criteria

- [x] Given the real playwright-core and a browser executable that starts but
      never answers, when the wait on the daemon fails after Playwright has
      launched it, then the failure names `cold-start` and its daemon stderr
      holds the `<launching>` line and the `<launched> pid=<n>` line, each
      starting with an ISO 8601 UTC time.
- [x] Given a launch that has begun and never finishes, when it outlasts the
      cold-start bound, then the failure that says so carries the launch log's
      `<launching>` line in its daemon stderr. A fake Playwright that writes
      the line may stand in for the real one here, and the same holds for the
      warm-up.
- [x] Given a cold start that never finishes, with a browser process that waits
      and a helper process that has used more than 1 s of CPU time, when the
      wait on the daemon fails, then the failure lists both by process id,
      each with a state, and shows at least 1 s of CPU time for the helper and
      less than 1 s for the browser. The test passes on macOS and on Linux. A
      fake Playwright may start the processes; a test against the real one
      finds the `<launched>` process id among the daemon's processes.
- [x] Given a cold start that fails before a browser process exists, or whose
      processes cannot be read, when the failure is reported, then it says
      which of the two it was, and its kind and phase are those it has
      without the reading.
- [x] Given a cold start that fails, when its supervision has ended, then the
      processes were read exactly once, with a limit of 500 ms. A reading that
      outlasts its limit is given up.
- [x] Given a cold start that finishes, a command that fails after its cold
      start, or a test body that ends while a cold start still runs, when the
      supervision has ended, then the processes were never read.
- [x] Given a daemon test that passes, when it ends, then no `pw:browser`
      line appears in the lane's output.
- [x] The setting that turns the log on names `pw:browser` alone and is made
      only in the supervisor. `run.js` and the non-test modules in `lib/` are
      unchanged by this item's diff.
- [x] Given an unfiltered run whose finished cold starts have a median above
      10 000 ms, when the lane ends, then exactly one warning, with the
      median, the count and the threshold, is in the annotations file that the
      `test-integration` job prints. If every test passed, the lane passes; if
      one failed, the lane fails with its usual message.
- [x] Given a median of 10 000 ms or less, a filtered run whose median is
      above it, a run with no finished cold start, or a slow warm-up before
      cold starts of the usual length, when the lane ends, then no annotation
      is raised.
- [x] A test fails if the line `describeColdStart` renders for a cold start
      and the pattern the lane reads it with stop matching.
- [x] `tasks/README.md`'s section on the lane says what no `<launching>`
      line, `<launching>` alone, and `<launched>` followed by silence each
      mean; that, after silence, a process that is running or ready to run
      means slow, processes that all sleep most likely mean stuck, and one in
      an uninterruptible wait settles neither; and that the annotation needs an
      unfiltered run. It states the threshold, and a test holds that to the
      code's.
- [x] `mise run` exits 0.

## Open Questions

None. The one question, whether the evidence should also show how much CPU time
the browser has used, was answered yes on 2026-12-30 (see Context).

## Dependencies

- Blocked by: PP-1107 (PR #375), then PP-1114 (PR #379), which is stacked on
  it. This item changes the supervisor, tests and README section as PP-1114
  leaves them. It can be built on PR #379's branch. The block ends when that
  pull request merges, not when PP-1114's post-merge check of 20 macOS jobs is
  done.
- Blocks: none.
- Related: PP-1024, the parent for recurring flakes; PP-1080, which added the
  supervisor and the phase diagnosis. PP-1114 sends a launch found to hang to
  a sibling item under PP-1024; this item's log is evidence for that.
- External: Playwright's `DEBUG` namespaces and the wording of its launch
  log, which a Playwright update can change. The first criterion's test
  fails if it does.
- External: GitHub's hosted runners. A new image, or a change to what runs
  beside the lane, such as PP-1022's release-guard work, can move the usual
  median.

## Assumptions

- One threshold serves the macOS and Ubuntu jobs. The evidence is from macOS;
  the one Ubuntu job read had a median of 1241 ms, so Ubuntu has more room.

## Technical Notes

### The launch log

Tried on 2026-12-30 with the pinned Playwright 1.64.1 and its Chromium, on
macOS:

| Way to get the log | Result |
|---|---|
| `DEBUG=pw:browser` in the daemon's environment | Playwright writes the log to the daemon's stderr, which the supervisor already keeps and prints on failure. No daemon change. |
| The `logger` launch option | Needs a daemon change, and Playwright marks it deprecated because its logs are incomplete. |
| Adding `pw:protocol` | Records protocol message bodies, which can carry the auth header the daemon adds to requests. Not used. |
| Chromium's own verbose logging | Needs an extra launch argument in the daemon and prints dozens of lines per launch. Not used. |

- **Size.** About 2.2 KB for a launch that never answers, nearly all of it
  the Chromium command line. A test that fails later in its run adds a few
  lines.
- **Privacy.** The log holds the browser's path and arguments, a temporary
  profile directory, the process id and whatever Chromium prints to its
  stderr. That includes pages' console messages. In this lane the pages are
  the suites' own fixtures. The daemon's token and the auth header are not
  Chromium arguments.
- **What it shows.** No `<launching>` line: Playwright had not got as far as
  starting Chromium. `<launching>` alone: the process was never created.
  `<launched>` with Chromium's own messages or a `<process did exit>` line:
  the launch went wrong, and how.
- **What it cannot show.** A healthy Chromium prints nothing while it starts.
  With a stand-in browser that slept for 3 s and then ran normally, and one
  that slept for ever, the log was the same until the slow one answered. So
  `<launched>` followed by silence means that Chromium started and had not
  answered, which is either slow or stuck.

### The browser's processes

Tried on 2026-12-30 with Playwright 1.59.1 and its headless Chromium, on macOS
and in an emulated x86-64 Linux container, listing the browser's process tree
with `ps`:

| Launch | CPU time so far | States |
|---|---|---|
| Healthy, once ready | about 0.2 s on macOS, 2 s on Linux | asleep |
| Stuck: a real Chromium that cannot hear Playwright | 0.15 to 0.27 s on macOS, 0.9 to 1.7 s on Linux; then no growth | all asleep once it settled |
| Stuck: a stand-in that never answers | 0 | asleep |
| Slow: a real Chromium starved of CPU | 0.01 to 0.28 s, growing slowly | one or more ready to run, in every reading |
| Busy: a stand-in and its helper that spin | about 2 s for each second passed | both running |

- **CPU time alone does not settle it.** A stuck Chromium has done its start-up
  work, so it shows as much CPU time as a healthy one. A starved launch shows
  no more. Only CPU time far above a healthy start is telling: the browser is
  working, or spinning.
- **The state does, but for one.** `R` means that the browser would go on if
  it could: slow. All asleep (`S`) means that it waits for something that has
  not come: most likely stuck. An uninterruptible wait (`D` on Linux, `U` on
  macOS) settles neither: it is often for a disk, but a browser stuck in the
  kernel looks the same.
- **One reading, not two.** In a stuck launch the CPU time did not grow. But the
  slowest starved launch gained only 0.06 s in 19 s, so a second reading a
  moment later could show no growth either, and waiting for it would delay the
  failure.
- **Limits.** It is one instant, so a slow browser may be caught asleep. Linux
  reports the state of a process's main thread only, and `ps` rounds CPU time
  down to whole seconds there; macOS gives hundredths. If the daemon has
  itself gone, its browser is no longer among its processes, and the evidence
  says that they could not be read.
- **Cost.** One `ps` took 20 to 260 ms on a machine with a load of 20 to 50 on
  16 cores.

### The threshold

The 32 macOS jobs that PP-1114 records (1053 finished cold starts), read
again for each job's median:

| | Milliseconds |
|---|---|
| Median of all cold starts | 2992 |
| Lowest job median | 1934 |
| Middle job median | 2855 |
| Highest job median | 4444 |

Job medians hold steady when single cold starts do not: the job with the
21 640 ms cold start had a median of 3336 ms, and the one with 16 264 ms had
3615 ms. 10 000 ms is more than twice the highest job median and a third of
the 32 s bound, so ordinary contention does not reach it, and a slowdown does
well before tests start to fail.

A failed test may print no cold start, so the median covers only the ones
that finished. A run in which most of them do not finish fails anyway.

### After the merge

- **No false warning (2026-12-31).** Run 53045320918 on `main`, the first with the
  warning: 40 of 40 cases on macOS and on Ubuntu, and no cold-start warning.
- **The evidence works.** Two later runs of `main` failed on macOS because a
  browser start hung. Each failure now shows how far the start got:

  | Run | Job | Hung starts | Browser launched after | Then |
  |---|---|---|---|---|
  | 53053643987 | 164281714301 | 1 | 61 ms | One process, asleep, 0.05 s of CPU time in 30 s |
  | 53057749249 | 164295005673 | 2 | 33 and 63 ms | One process each, asleep, 0.02 and 0.03 s in 30 s |

  So these browsers were stuck, not slow. PP-1114 has what is known of the cause.

## Drafting Notes

- "CI run" in the decision is read as the CI job: annotations belong to a
  job, and each runner's lane has its own median.
- "Far above normal (about 10 s)" is read as strictly above 10 000 ms.
- Filtered runs raise nothing, because the median of one or two cold starts
  says little about the runner. CI runs the lane unfiltered.
- "Never changes whether the lane passes" also covers an annotations file that
  cannot be written: the error goes to stderr, as for a build script's retry.
- "Never delay the failure" is read as: the failure is decided first, and the
  reading can hold back its report by at most 500 ms. Evidence printed with a
  failure cannot take no time at all.
- Kind is task and priority medium: nothing fails today for want of it.

## References

- Decisions: the coordinator's D14, option A, and its answer on CPU time (both
  2026-12-30), kept outside this repository
- Related: `meta/work/PP-1114-stop-mid-lane-chromium-cold-starts-failing-the-design.md`,
  whose Findings hold the 32 jobs
- Related: `meta/plans/2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline.md`
- Pull requests: https://github.com/atomicinnovation/accelerator/pull/375,
  https://github.com/atomicinnovation/accelerator/pull/379
