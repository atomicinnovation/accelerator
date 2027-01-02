---
type: "work-item"
id: "PP-1113"
external_id: "PP-1113"
aliases: ["draft-dtadw4"]
title: "Replace the controllable real waits in the design-automation unit suites with injected time"
date: "2026-12-29T23:12:46+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
blocked_by: ["work-item:PP-1107"]
relates_to: ["work-item:PP-1107", "work-item:PP-1080"]
tags: ["build-system", "design-automation", "tests", "performance"]
last_updated: "2027-01-02T12:59:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1113: Replace the controllable real waits in the design-automation unit suites with injected time

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

PP-1107 split the slow design-automation unit suites and shortened only
`browser-warm-up`'s three controllable waits; 21 more cases it
classified as controllable, and `daemon.test.js`'s pause after every
forking case, still sleep in real time, because the daemons they
exercise run in child processes and the daemon and supervisor hard-code
several of their durations (the 21 count the SIGKILL-grace part of
the declared-test case as one). Two more cases and two more case parts
are re-examined once those durations become injectable. This task lets the daemon and its
supervisor take those durations from injected configuration (today's
values as defaults), gives the supervisor's in-process timing a
replaceable clock, and converts the controllable cases to injected time,
while a small named set of real-timing tests keeps proving the real
behaviour. The same clock also stands still while a supervised case's
daemon starts, so that a slow start-up no longer fails a case that tests
something else.

**Progress on 2 January 2027.** Phases 1 to 4 of the plan merged with #422 and
phases 5 and 6 with #427, both on 1 January. Phases 7 to 9 merged with #438 on
2 January. Every acceptance criterion holds.

The case lists and floors below were brought up to `main` at `afa9e0ff`
on 1 January 2027. The counts in this summary and in the context are those
of 29 December 2026.

## Context

**Where it sits.** `test:unit:design-automation` runs the
`skills/design/inventory-design/scripts/playwright/lib/*.test.js` suites
under `node --test`. PP-1107 (not yet merged at the time of writing)
raised the lane's `--test-concurrency` to its suite count, split
`daemon-lifetime`, `browser-warm-up` and `supervised-daemon` into suite
files of their own (17 → 21 suites; 231 cases), and converted three
`browser-warm-up` cases. Its research
(`meta/research/codebase/2026-12-29-PP-1107-design-automation-unit-suite-real-waits.md`)
and plan classification classified every slow case real-timing,
margin-bound or controllable, and left these controllable cases on real
time (its decision D2): 13 in the `daemon-lifetime` group, 4 in the
`supervised-daemon` group, `daemon.test.js`'s fixed pauses and sleeps,
and the 5 s kill grace inside `daemon-test-declaration`'s nested run.
This item plans against PP-1107's post-split layout: the case names
below are stable; line numbers are not used.

**Why they are still real.** A test-side fake clock (`node:test`'s mock
timers) cannot reach a forked daemon, and mocking timers globally inside
a `{ concurrency: true }` describe would freeze its siblings' real waits.
The daemon (`lib/daemon.js`) already reads its idle budget, wall-clock
budget and browser-acquisition budget from the environment, but
hard-codes its 3000 ms forced exit after shutdown and its 2000 ms
wall-clock grace. The supervisor (`supervised-daemon.js`) takes
`deadlineMs` and `startUpMs` as options but hard-codes its 5000 ms
SIGKILL grace and its 25 ms start-up poll interval, and arms every
timer on the real clock.

**Why now.** PP-1107 reached its lane-time goal without these cases
(its decision D2), so the motive is the suites' own honesty and speed:
a case that sleeps through a duration it does not assert on pays for
it in every local run and in the window in which its forked daemons
contend with the rest of the unit job, and a hard-coded duration means
the case cannot say which wait it is about. PP-1107's research
estimates per-case cuts from a few hundred milliseconds to about 5 s
(the SIGKILL-grace parts); no lane wall-time target is set, because
the slow-first-launch suite, which stays real, sets the lane's wall
time.

On 1 January 2027 a macOS job also failed 19 of 292 cases in four
supervised suites. Nothing hung: daemons took 5.8 to 6.9 s to start, and a
start-up is charged to a case's 6 s deadline. Requirement 7 cures that.

**What must not move.** PP-1080 fixed the daemon tests timing out in
their cold starts on slow macOS runners; its cold-start tests are why
the contention allowance (`CONTENTION_ALLOWANCE_MS = 5000`,
`lib/__fixtures__/test-timing.js`) sits inside the bounds and deadlines
that guard them. PP-1107's user decision holds here:
`supervised-daemon`'s `DEADLINE_MS` and `daemon-lifetime`'s idle budgets
are margins and are not shortened.

**Terms** (as PP-1107 defines them): *case* (a leaf `test(...)`),
*phase* (start-up, cold start, command, reply, in
`request-phase-diagnosis.js`'s order), *fake delay*, *deadline* or
*budget*, *bound*, *contention allowance*, *margin* (a deadline, bound or
named timing constant that includes the allowance), *real-timing*,
*margin-bound* and *controllable* cases. This item adds:

- *Injected duration*: a duration the daemon or supervisor reads from
  its configuration (an environment variable for the forked daemon, an
  option for the in-process supervisor), defaulting to today's value.
- *Replaceable clock*: the timer and time source the supervisor's
  in-process logic uses, passed per supervision, defaulting to the real
  one, so a case can advance it without touching any other case.
- *Backstop*: the daemon's wall-clock timer, armed once a command's page
  is ready, that answers and stops the daemon after the wall-clock
  budget plus the wall-clock grace.
- *Margin codes* (`WL-start-up`, `WL-idle`, `WL-seen`, `SD-deadline`,
  `SD-bound`, `BW-following`, `BW-warm-up`): the margins PP-1107's plan
  names in its "Classification" section, used here with the same
  meaning.
- *Injected time*: a converted case's wait set by an injected duration,
  a shortened fake delay or deadline, an advanced replaceable clock, or
  a poll on an observable event instead of a fixed sleep.

## Requirements

1. **Durations from injected configuration, production unchanged.**
   The daemon reads its forced-exit grace (today 3000 ms) and its
   wall-clock grace (today 2000 ms) from the environment, in the same
   validated way it reads its browser-acquisition budget (`budgetFrom`),
   each capped at its default: an injected grace can only shorten it.
   `superviseDaemons` takes its SIGKILL grace (today 5000 ms) as an
   option, capped at its default like the daemon's graces and refusing a
   value that is not a positive integer, as
   `daemonTestsAgainst` refuses a bad timeout. With nothing injected, every duration is today's value; no
   production caller (`run.js`, the warm-up entry point,
   `daemon-test-declaration.js`, the integration lane, the Rust
   launcher) passes a
   new value. This change lands first, test-first, before any case is
   converted.
2. **A replaceable clock for in-process logic.** The supervisor's timers
   (its deadline, start-up budget, start-up poll and kill grace) come
   from a clock passed per supervision, defaulting to the real timers.
   The deadline is measured on the monotonic reading of the same clock.
   The time of day it stamps diagnoses with stays real, because
   diagnoses subtract it from the forked daemon's real stamps. No global
   timer mock is used. Cases wholly decided in process ("a body that
   overruns with no daemon wait pending…", "a daemon that never starts
   up is named in start-up at the deadline") advance it instead of
   waiting.
3. **Convert the controllable cases, test-first.** Each case below moves
   to injected time. Before its conversion is accepted, the production
   behaviour it pins is broken (the change undone or the condition
   inverted) and the converted case is seen to fail; that run is
   recorded. A converted case keeps every margin that guards an earlier
   phase, and keeps at least as many `assert` calls as before. A case
   whose only shortenable wait turns out to be a margin (such as a
   browser-acquisition budget that is the only guard on an earlier
   phase) is re-classified margin-bound with its reason recorded,
   instead of converted.
   - `daemon-lifetime.test.js` ("the daemon's lifetime"): "a signal stop
     records the request it interrupted"; "an answered command is the
     daemon's last activity"; "a cold start that outlasts the idle budget
     is answered"; "a command that outlasts the idle budget is answered";
     "idle time counts from the last response"; "a late request is served
     and restarts the idle period"; "an overlapping request does not end
     the idle period early, and both ending lets the daemon go idle".
   - `daemon-browser-acquisition.test.js`: "a fast cold start's budget,
     once its time has passed, neither closes the browser nor touches a
     later warm command"; "an abandoned launch that arrives late neither
     replaces nor closes the next command's browser, nor touches its record"; "a load
     of playwright-core that outlasts its budget is answered as timed out
     in launch, and its attempt never launches Chromium"; "a cold command
     that ignores its timeout is stopped by a backstop started once its
     page is ready".
   - `supervised-daemon-phases.test.js`: "a daemon that never starts up
     is named in start-up at the deadline"; "a daemon that does not start
     within its start-up budget fails start-up at once".
   - `supervised-daemon.test.js`: "a body that overruns with no daemon
     wait pending is stopped at the deadline, and can start no daemon
     after it".
   - `daemon.test.js`: the fixed pause after every forking case
     (`withTmpDir`); "Playwright's launch timeout is the acquisition
     budget left at the launch, plus one second".
   - `daemon-test-declaration.test.js`: the SIGKILL-grace part of "runs
     under node --test, failing before its timeout named by phase,
     reporting cold starts and leaving no daemon" (the hung command's
     deadline stays real).

   Five cases of the first list are no longer in it:
   - PP-1107 converted `daemon.test.js`'s "daemon-stop writes
     server-stopped.json and removes state files" and "idle timer shuts
     down daemon and writes server-stopped.json".
   - Three are margin-bound, because their browser-acquisition budget
     alone guards an earlier phase: "a page setup that wedges is answered
     by the acquisition budget, and the wall clock, started once the page
     is ready, never fires" (`daemon-lifetime`); "a wedged page setup is
     answered as timed out in page setup, its browser closed, and the next
     command launches afresh" (`daemon-browser-acquisition`); and "a
     command whose browser acquisition timed out reports no cold start"
     (`supervised-daemon`).
4. **Re-classify the cases whose classification rested on a duration
   this item makes injectable**, and convert those that come out
   controllable, under Requirement 3's rules: `supervised-daemon.test.js`'s
   "a daemon wedged in its shutdown neither delays the deadline nor
   survives it", "a daemon wedged in its shutdown takes its browser's
   processes with it when it is killed" and "takes its browser's
   processes with it" (their SIGKILL grace; `DEADLINE_MS` keeps its value,
   and both may pass on the replaceable clock); and, whole,
   `daemon-browser-acquisition.test.js`'s "a daemon stopped during a
   slow launch closes the browser when it arrives, and exits" and "a
   daemon stopped while playwright-core loads launches no Chromium once
   the load ends" (PP-1107 called both margin-bound only because the
   forced exit was hard-coded). The last two stay real: their fake delay
   is the window in which SIGTERM must reach the daemon, and a starved
   runner has held a daemon back for more than 5 s. A case that stays real
   records why.
5. **Keep a named real-timing set.** These cases stay on the real clock
   with the real production durations, and no deadline, bound or margin
   they use is changed, with the exceptions named below:
   - `browser-warm-up-slow-first-launch.test.js`: "a warm-up pays the
     slow first launch itself and reports it, so the following test is
     answered in time"; "without a warm-up, the slow first launch fails
     the following test in its cold start".
   - `browser-warm-up.test.js`: "a warm-up whose launch never returns
     rejects in its cold start at its deadline, leaving no daemon". A clock
     may stand still while its daemon starts, and only then, as for the
     launch that never returns below.
   - `daemon-lifetime.test.js`: "a command that ignores its timeout still
     stops the daemon at its own backstop when another overlaps it".
   - `daemon-latest-request-record.test.js`: "the backstop's answer is the
     one recorded, and an operation that settles after it changes
     nothing".
   - `daemon-browser-acquisition.test.js`: "a launch that outlasts its
     budget is answered as timed out, its late browser closed, and the
     next command launches afresh".
   - `supervised-daemon-phases.test.js`: "a daemon stopped during a launch
     that never returns loses the connection before the deadline". A clock
     may stand still while its daemon starts, and only then. Everything the
     case asserts about timing is measured after that, in real time.
   - `daemon-test-declaration.test.js`: the hung-command part of "runs
     under node --test, failing before its timeout named by phase,
     reporting cold starts and leaving no daemon".
   The daemons that these cases fork without the supervisor have the same
   start-up limit as Requirement 7's, 10 s in place of 6 s. It covers the
   start-up alone: each case begins its own waits once its daemon has
   started.

   Together they prove, on a real clock, the cold-start path under the
   allowance, the daemon's own backstop, the acquisition budget, the
   forced exit against the supervisor's deadline, and the declared
   test's deadline beating `node --test`'s timeout. The plan lists the
   set, each case with the real-clock assertion that keeps it real.
6. **Measure before and after.** Record, on one machine with one
   command, each touched suite's time run alone and each converted
   case's TAP `duration_ms` from that suite run alone, three runs on
   each side (the median is compared), before the first change and
   after the last, with the commits measured. The pause in
   `daemon.test.js` is measured as that suite's run-alone time.
7. **Take start-up off the supervised cases' deadline.** A supervised case
   whose subject is not start-up runs on a clock that stands still while
   one of its daemons starts and runs at its real pace otherwise, so its
   deadline measures only what it tests. This covers, in
   `supervised-daemon-browser-processes`, `supervised-daemon-cold-start`,
   `supervised-daemon-phases` and `supervised-daemon`, the cases the
   plan's start-up phase lists, margin-bound ones among them. No value
   changes: `DEADLINE_MS`, every bound and every allowance stay. A
   start-up that hangs is still stopped at a limit in real time, and is
   named as start-up. A case that tests start-up keeps its start-up on the
   deadline.

Out of scope:

- Changing any production default duration.
- Shortening `DEADLINE_MS`, the idle budgets, `CONTENTION_ALLOWANCE_MS`,
  `DIAGNOSIS_ALLOWANCE_MS`, or any other margin.
- The margin-bound cases PP-1107 classified (the idle-margin cases in
  `daemon-lifetime.test.js` and the `DEADLINE_MS`-bound cases in the
  supervised-daemon suites), except what Requirements 4 and 7 name.
- `test:integration:design-automation` and the real-Chromium tests.
- The lane's concurrency and suite layout (PP-1107's).
  `--test-concurrency=4` on macOS stays the fallback if a start-up still
  fails a case after Requirement 7.

## Acceptance Criteria

- [x] Given the daemon and supervisor with nothing injected, when the
      new tests that pin their defaults run, then the forced-exit grace is
      3000 ms, the wall-clock grace 2000 ms and the SIGKILL grace
      5000 ms, and each of those tests was seen to fail before its
      production change was made, the failing run recorded in the
      plan's verification notes.
- [x] Given an injected forced-exit or wall-clock grace that is not a
      positive integer, when the daemon starts, then it warns and uses
      the default; given one above its default (its ceiling), it warns
      and uses the default; as it does for
      `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS` (`budgetFrom`).
- [x] Given a SIGKILL grace option that is not a positive integer, when
      `superviseDaemons` is called, then it throws before forking any
      daemon; given one above 5000 ms, the supervisor uses 5000 ms.
- [x] Given the supervisor, when its tests run, then a supervision given
      no clock arms its timers on the real timers (a test pins it); no
      suite uses `mock.timers`; diagnoses still stamp `Date.now()`; and
      "a body that overruns with no daemon wait pending…" and "a daemon
      that never starts up is named in start-up at the deadline" run with
      `DEADLINE_MS` unchanged and finish, run alone, with a TAP
      `duration_ms` below 1000 ms.
- [x] Given the diff, when every caller of the daemon and of
      `superviseDaemons` outside the unit suites is read (the production
      callers `run.js`, `browser-warm-up.js`, `run-browser-warm-up.js`,
      `daemon-test-declaration.js`, the integration-lane callers
      `daemon-runtime.test.js` and `test-run.js`, and the Rust launcher in
      `cli/design-adapters/src/process.rs`), then none passes a new
      duration or a clock, and the launcher's `DAEMON_ENV_ALLOWLIST`
      gains no variable. Forwarding a caller's options unchanged through
      `daemon-test-declaration.js`'s existing config spread is not
      passing a new value.
- [x] Given each case Requirements 3 and 4 convert, when the production
      behaviour it pins is broken (the change undone or the condition
      inverted), then the case fails; the failing run is recorded per case
      in the plan's verification notes, naming the behaviour the case
      pins and the exact mutation applied. `daemon.test.js`'s pause after
      every forking case pins no production behaviour; its replacement
      asserts the forked daemon's pid is gone (`process.kill(pid, 0)`
      throws) before the directory is removed, and that assertion is seen
      to fail with the wait removed.
- [x] Given each converted case, when its diff is read, then every margin
      PP-1107's classification names (`WL-start-up`, `WL-idle`, `WL-seen`,
      `SD-deadline`, `SD-bound`, `BW-following`, `BW-warm-up`) and every
      browser-acquisition budget that is the only guard on an earlier
      phase is unchanged, apart from the start-up limit of a daemon forked
      without the supervisor, 6 s to 10 s (the user allowed this on
      2 January 2027), any bound still judged in real time includes
      `CONTENTION_ALLOWANCE_MS`, any bound judged on a clock the case
      advances is exact (pending one millisecond before it, settled at
      it), the case has no fewer `assert` calls than
      before (a changed assertion is listed beside its replacement), and
      the median of three TAP `duration_ms` readings after, from its suite
      run alone, is below the median of three before.
- [x] Given each case of Requirement 4, when the verification notes are
      read, then it is classified with its reason and is either converted
      or records why it stays real.
- [x] Given the named real-timing set, when the diff is read, then none of
      its cases injects a duration or a clock, except the clock that
      stands still for the start-up of "a daemon stopped during a launch
      that never returns loses the connection before the deadline" and of
      "a warm-up whose launch never returns rejects in its cold start at
      its deadline, leaving no daemon"; the
      shared fixtures they
      use (`forked-daemon.js`, `supervised-daemons.js`, `warm-up-runner.js`,
      `daemon-test-declaration/suite.js`) gain no default for a new
      duration or a clock, apart from the SIGKILL grace `suite.js` passes
      for the declared-test case's own conversion, which its hung-command
      deadline does not use; and no deadline, bound, `DEADLINE_MS`, idle
      budget or allowance they use has changed, apart from the start-up
      limit of a daemon forked without the supervisor, 6 s to 10 s.
- [x] Given the plan's verification notes, when they are read, then they
      list each case of the named real-timing set with the assertion that
      measures it on a real clock.
- [x] Given the lane after the change, when it runs, then it executes at
      least 291 cases across at least 25 suites, the floors in
      `tasks/test/unit.py` at `afa9e0ff`, and skips none; neither floor is
      lowered; and
      every case name is unchanged unless the rename is recorded in the
      plan's verification notes with its old and new name.
- [x] Given the final code, when `test:unit:design-automation` runs 20
      times in a row locally, then it passes every time; and at least 2
      CI `test-unit` jobs per OS (Ubuntu and macOS) on the pull request's
      head pass it.
- [x] Given every supervised daemon started later than `DEADLINE_MS`,
      when the cases of Requirement 7 run, then they pass; and given a
      daemon that never starts, when such a case runs, then it fails at
      the start-up limit, named as start-up, and leaves no daemon.
- [x] The verification notes record Requirement 6's before and after
      measurements.
- [x] `mise run` exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: PP-1107 (its splits move every file this item touches;
  implementation starts after it merges). This item's frontmatter
  reference to PP-1107 resolves on `main` only once PP-1107 merges; the
  implementation rebases onto that `main` first, then checks Requirements
  3–5's case lists against PP-1107's merged classification and
  verification notes: a case PP-1107 converted or re-classified before
  merging is removed or re-examined before Requirement 3 starts.
- Blocks: none.
- Related: PP-1107 (the classification and layout this builds on);
  PP-1080 (the cold-start fixes whose tests stay real). PP-1080 is still
  open: if it changes a daemon duration, deadline, bound or the
  supervisor's timing before this item merges, the case lists and the
  named real-timing set are re-checked against the new values. A
  failure in PP-1080's post-merge observation that lands while this
  item is in review is judged against the code before this item, so
  this item's timer changes cannot hide or cause it unnoticed.
- External: GitHub-hosted Ubuntu and `macos-latest` runners and the
  Actions budget, for the CI pass criterion.

## Assumptions

- "Durations" means those a case in scope waits on: the forced exit,
  the wall-clock grace and the SIGKILL grace are new injections; the
  idle, wall-clock, browser-acquisition, start-up and deadline budgets
  are already injectable and are reused. The supervisor's 25 ms
  start-up poll interval stays fixed: no case waits on it materially.
- The fake browser's delays are already injectable through environment
  variables; shortening them for a controllable case counts as injected
  time.
- The daemon's forced exit and wall-clock grace stay inside the daemon
  process; a forked daemon reads them from its environment at start, so
  each case injects its own without affecting another.
- New environment variables reach integration-lane daemons through
  `process.env`, as the existing budgets already do; production daemons
  started by the launcher never see them, because its allowlist clears
  the environment.
- Converted idle-bound cases still take at least their idle budget
  (5 s each), since the idle budgets are margins; their saving
  is partial.
- A browser-acquisition budget that is the only guard on load and
  launch, as in "a fast cold start's budget…", is treated as a margin:
  that case loses only its extra sleep.
- A change to the unit job's CPU load (such as `test:unit:tasks` under
  pytest-xdist) or to the lane's concurrency after PP-1107's post-merge
  observation, landing in this item's window, means the CI runs are
  repeated and the measurements annotated.
- The scope is 16 cases plus `daemon.test.js`'s pause (Requirement 3),
  three SIGKILL-grace cases (Requirement 4) and the start-up of the
  supervised cases Requirement 7 covers.
  The named real-timing set includes "without a warm-up, the slow first
  launch fails the following test in its cold start", which PP-1107
  classed margin-bound: it is a cold-start test and stays real either
  way.

## Technical Notes

- Daemon: `lib/daemon.js` (`WALL_CLOCK_GRACE_MS`, the forced
  `setTimeout(…, 3000)` in `shutdown`, `budgetFrom` for validated
  environment budgets).
- Supervisor: `supervised-daemon.js` (`SIGKILL_GRACE_MS`; the
  `#after`/`#every` timer seam the replaceable clock replaces;
  `Date.now()` in `describeWait` stays real).
- Fixtures after PP-1107: `lib/__fixtures__/forked-daemon.js`,
  `supervised-daemons.js`, `warm-up-runner.js`, `test-timing.js`.
- `daemon-test-declaration.js` spreads its config into
  `superviseDaemons`, so the SIGKILL grace option reaches the nested run
  through the fixture's config (`lib/__fixtures__/daemon-test-declaration/suite.js`).
- The SIGKILL grace is armed by `ForkedDaemon.stop` with a bare
  `setTimeout`, after `#settle` has cleared the supervisor's timers, so
  the option is threaded into `ForkedDaemon`, not only `#after`.
- Only the browser-acquisition budget goes through `budgetFrom`; the idle
  and wall-clock budgets are read with a bare `parseInt`. The new
  graces use `budgetFrom`, each with its own ceiling; the wall-clock
  grace deliberately sits outside `BUDGET_CEILING_MS`.
- Defaults are pinned in process (a resolver tested as `budgetFrom` is,
  or the source-text check `daemon.test.js` already uses for `IDLE_MS`),
  not by waiting out 3 s and 5 s for real.
- Inject per case, never through a shared fixture default:
  `supervisionAgainstTheFakeBrowser`, `withDaemon` and `suite.js` are
  shared with real-timing cases, such as "a daemon stopped during a
  launch that never returns loses the connection before the deadline",
  which relies on the 3000 ms forced exit.
- Requirement 4's two forced-exit cases see the late browser close
  (2000 ms launch) and the import end (1500 ms) only because the forced
  exit is 3000 ms. Both stay real.
- `t.mock.timers` patches the process's globals, so it would freeze
  concurrent siblings; the replaceable clock is passed per supervision.

## Drafting Notes

- Kind is task: no user-visible behaviour changes. Priority medium,
  matching PP-1107.
- No parent is set: PP-1107 sits under PP-1014 (CI speed), whose
  measurement rules (`measure:compare-ci`, PP-1063's speed classes) judge
  CI-duration targets; this item sets none, so only local measurement
  applies and it is not tied to those rules.
- The three seams (daemon graces, supervisor grace and clock,
  `daemon.test.js` polling) stay one item: they share one before/after
  measurement and one real-timing proof, and the plan gives each its
  own phase, so each can be reverted alone.
- Requirement 4 examines cases beyond the request's "about 19" because
  their classification depended on the durations this item makes injectable; leaving them unexamined would leave PP-1107's
  reasoning stale.
- `daemon-latest-request-record`'s backstop case stays wholly real,
  although PP-1107 called its fixed `sleep(lateBy + 1000)` controllable:
  the request's count excludes it and it belongs to the backstop proof.

- The body was brought in line with the re-checked plan on 1 January
  2027, with the coordinator's approval: Requirement 7 was added, the
  floors and case lists are today's, and a bound judged on an advanced
  clock is exact.
- Requirement 5 and its criterion gained two exceptions on 1 January 2027,
  with the coordinator's approval, after main run 53164650989 failed 13
  cases for a slow start-up: the warm-up case's clock, and the start-up
  limit of daemons forked without the supervisor.
- The criterion on the converted cases gained the second of these exceptions on
  2 January 2027, allowed by the user.

## References

- PP-1107: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
  (in the `opt-design-automation` workspace until merged)
- PP-1107 research (in the same workspace until merged): `meta/research/codebase/2026-12-29-PP-1107-design-automation-unit-suite-real-waits.md`
- PP-1107 plan (classification; in the same workspace until merged): `meta/plans/2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
- PP-1080: `meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`
