---
type: "work-item"
id: "PP-1107"
external_id: "PP-1107"
aliases: ["draft-p04r4d"]
title: "Cut the real waits from the design-automation unit suites"
date: "2026-12-29T17:29:38+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1022", "work-item:PP-1080", "work-item:PP-1063", "work-item:PP-1065", "work-item:PP-1068"]
tags: ["build-system", "performance", "design-automation", "tests"]
last_updated: "2026-12-31T15:59:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1107: Cut the real waits from the design-automation unit suites

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`test:unit:design-automation` grew from 118 to 231 cases and from a
10.96 s to a 41.52 s median on fast Ubuntu runners (11.76 → 52.19 s on
macOS). Most of the rise is real sleeping: the fake browser's delays
and the daemon deadlines in five suites are built from a 5 s
contention allowance, and on Ubuntu the lane runs suites three at a time.
This task replaces real waits with controlled time where the behaviour
under test stays honest, and raises the lane's suite concurrency where
that is safe, to win back about 20–30 s of the lane.

## Context

PP-1022's post-merge comparison
(`pp1022-regression-analysis.md`, section 2) found the lane's growth is
explained by added tests, but not in proportion to their number:
36 new top-level tests (the source's unit: a top-level `test` or
`describe` with every case inside it) sleep in real time, 62 s summed on Ubuntu
(60.8 s on macOS). Its after side is tight (41.2–42.6 s), so this is
not runner noise. This item calls PP-1022's after-side runs the
**baseline**: fast-class Ubuntu median 41.52 s, slow-class 43.92 s,
macOS 52.19 s. (PP-1022's own "before side", 10.96 s, predates the
growth and is not this item's baseline.)

**Terms.**

- *Case*: a leaf `test(...)` inside a suite file; the unit every count
  and classification here uses (the lane executes 231 cases in 17
  suite files).
- *Phase*: the stage a daemon request is in, as
  `request-phase-diagnosis.js` names it: start-up, cold start (loading
  playwright-core, launching the browser, setting up the page),
  command, reply.
- *Fake delay*: how long the fake browser or a test fixture takes over
  a phase (for example `FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS`). A *hang* is
  a fake delay that never ends.
- *Deadline* (or *budget*): how long the code under test waits before
  giving up, such as `superviseDaemons`' `deadlineMs` or the daemon's
  idle budget. A test may inject its own value; the production default
  values are not changed by this item.
- *Bound*: a limit a case asserts on a measured time, such as "the
  rejection arrived within the deadline plus the allowance".
- *Contention allowance*: `CONTENTION_ALLOWANCE_MS = 5000` in
  `lib/__fixtures__/test-timing.js`, the slack a deadline or bound
  includes so CPU contention cannot fail a case.
- *Margin*: a deadline, bound or timing constant (named in code) that
  includes the allowance. A margin *guards* a phase when its allowance
  is there so the phase can complete under contention before a
  deadline fires.
- *Controlled time*: a wait whose length the case sets or skips — a
  fake clock (`node:test`'s mock timers) for in-process timers, or an
  injected fake delay or deadline for a forked daemon or the fake
  browser — rather than a fixed real sleep.
- *Real-timing case*: one whose assertion is about how long something
  takes on a real clock under real process scheduling (cold starts,
  deadlines measured across processes, abandoned launches arriving
  late).
- *Speed class*: PP-1063's split of Ubuntu runners into fast and slow
  by a measured single-core time, applied by `measure:compare-ci`.

Measured locally (16-core Mac, 2026-12-29, `main` at #366): the lane
takes 20.0 s wall. Five suites hold all of the time when run alone:
`daemon-lifetime` 20.1 s, `browser-warm-up` 19.3 s,
`supervised-daemon` 17.9 s, `daemon` 9.9 s,
`daemon-test-declaration` 8.7 s; the other twelve take under 0.3 s
each. The lane passes no `--test-concurrency`, so `node --test` runs
`os.availableParallelism() - 1` suite files at once: 3 on the 4-CPU
Ubuntu runner, which serialises the five slow suites into about two
rounds. Inside a file, cases in a `describe` marked
`{ concurrency: true }` already run together, but the file's
top-level `describe` blocks run one after another.

Slowest cases (local): the three `browser-warm-up` cases that wait
through `SLOW_FIRST_LAUNCH_MS` (1000 + 1000 + 5000 + 5000 = 12 s) at
about 14 s each; two `supervised-daemon` "wedged in its shutdown"
cases at 11 s; "a late request is served and restarts the idle period"
at 9.7 s; and nine "names its phase" cases at about 6 s each, each
waiting out a deadline for a phase made to hang.

History: PP-1080 (in progress) addressed cold-start timeouts of the
daemon tests on the 3-CPU macOS runner under contention, and added the
warm-up and the phase-naming deadlines these suites pin. Its fixes have
merged (#350, #351, #354); its post-merge observation is still open.
The allowance is what keeps those bounds from failing on a loaded
runner.

## Requirements

1. **Measure first.** Record, in the implementation plan's
   verification notes, the lane's wall time and each suite's time run
   alone, locally, with the commit measured and the command used; keep
   the TAP output of the lane run. The CI side is the baseline above.
2. **Classify every slow case**: every case in the five slow suites
   whose `duration_ms` in Requirement 1's TAP output is at least
   1000 ms, and every case, of any duration, that uses a shared timing
   constant the work changes. Each is *real-timing* (stays real; the
   entry names the assertion that measures time on a real clock, and a
   case with no such assertion is not real-timing; the entry also says
   what crosses a process boundary or depends on real scheduling,
   which covers an assertion on ordering under real scheduling as well
   as on a measured duration), *margin-bound*
   (its wait is incidental, but every way to shorten it would take an
   allowance from a guarding margin; the entry names that margin) or
   *controllable* (the wait's length is incidental and can be
   shortened), with a one-line reason. For a controllable case, list the margins that guard the
   phases before the one it hangs or delays. A case is controllable
   only if, with controlled time, it still fails when the behaviour it
   pins is broken.
3. **Raise the lane's suite concurrency first**, as its own revertible
   change: pass `--test-concurrency` of at least the number of suite
   files the lane discovers, so every suite starts at once and the
   lane's wall time is set by its slowest suite. If the repeated runs
   (Acceptance Criteria) fail at that setting, use the highest setting
   that passed and record why. The setting is chosen from the
   *concurrency runs*: 20 local runs, made before Requirement 4 starts on
   the commit that changes only the concurrency, and at least 2 CI
   `test-unit` jobs per OS on the pull request's head, which contains
   it, recorded in the verification notes. The
   *final-code runs* (Acceptance Criteria) may lower it afterwards, and
   then record why. The suite and case floors in
   `tasks/test/unit.py` (17 suites, 231 cases) and the zero-skip rule
   stay as they are.
4. **Then convert controllable cases to controlled time, slowest suite
   first**: the suite that sets the lane's wall time is the one with
   the longest time run alone (Requirement 1's method; the suites
   sleep, so their order is the same locally and in CI). Convert its
   controllable cases, longest first, until it no longer sets the wall
   time or has no controllable case left. Repeat with whichever suite
   then sets the wall time, until the suite that sets it has no
   controllable case left. The classification is extended before any
   conversion that changes a shared timing constant. A deadline for a phase made to hang may be shortened only so
   far as every margin guarding an earlier phase keeps its allowance.
   Under a concurrency below the suite count, the suites that set the
   wall time are all five slow suites. *Describe-level concurrency*
   (running a file's top-level `describe`
   blocks together) is allowed where the blocks share no state; it
   changes no wait, so its checks are the shared-state list and the
   repeated runs, not the per-case mutation check.
5. **Measure after**, with the same machine, command and method as
   Requirement 1, recording the saving from each lever (concurrency,
   describe-level concurrency per suite, then each round of Requirement
   4's loop) separately. The 16-core Mac already runs
   15 suites at once, so locally the figures show the conversions'
   effect; the concurrency lever's saving shows only in CI.

Out of scope:

- `test:integration:design-automation` (`daemon-runtime.test.js`,
  `test-run.js`) and the real-Chromium daemon tests.
- Changing the production default values of the daemon's or the
  warm-up's deadlines. Per-case injected deadlines are in scope.
- Lowering `CONTENTION_ALLOWANCE_MS`, or removing it from any margin
  that guards a phase.
- The other lanes PP-1022's comparison flags (`test:unit:tasks`,
  `frontend-licenses`, Playwright install).

## Acceptance Criteria

- [x] Given the classification of Requirement 2, when it is checked
      against Requirement 1's TAP output and the diff, then every case
      Requirement 2 selects (at least 1000 ms in the five slow suites,
      plus every user of a changed shared timing constant) is
      classified real-timing, margin-bound or controllable with its
      reason; each real-timing entry names its real-clock assertion;
      each margin-bound entry names its margin and shows the wait
      cannot be shortened without taking that margin's allowance; each
      controllable entry lists the margins guarding the phases before
      the one it hangs or delays, in `request-phase-diagnosis.js`'s
      phase order; and no real-timing or margin-bound case has a
      deadline or bound shortened, while one whose limit left less than
      the full contention allowance on top of what the case waits for
      is raised until it does.
- [x] Given a file whose top-level `describe` blocks were made to run
      together, when its verification notes are read, then they list
      the state its cases touch (temporary directories, pid logs,
      environment variables, module-level variables) and show none
      shared between blocks.
- [x] Given a converted case, when its diff is read, then every margin
      the classification lists as guarding an earlier phase still
      includes `CONTENTION_ALLOWANCE_MS`; and every changed shared
      timing constant is listed with every case that uses it, each of
      which is classified controllable.
- [x] Given a converted case, when the production behaviour it pins is
      broken (the change undone or the condition inverted), then the
      case fails; the failing run is recorded per converted case in
      the plan's verification notes.
- [x] Given the lane after the change, when it runs, then it executes
      at least 231 cases across at least 17 suites and skips none; and
      no converted case has fewer `assert` calls than before, any
      changed assertion being listed beside its replacement in the
      verification notes.
- [x] Given the lane's command line, when it is read, then it passes
      `--test-concurrency` of at least its discovered suite count, or
      the verification notes record the highest setting that passed
      and the failing runs that ruled out a higher one.
- [x] Given the commit that changes only `--test-concurrency`, when
      the verification notes are read, then they record the
      concurrency runs: 20 passing local runs against that commit,
      before the first conversion commit, and at least 2 passing CI
      `test-unit` jobs per OS on the pull request's head, which
      contains it.
      *Evidence:* the 20 local runs are in the plan's notes; the CI jobs
      are those listed under the next criterion, on the head at that time.
- [ ] Given the final code (concurrency and every conversion
      applied), when the lane runs 20 times in a row locally, and in at
      least 5 CI `test-unit` jobs on each of Ubuntu and macOS
      (pull-request pushes or the CI experiment harness, before merge),
      then `test:unit:design-automation` passes every time; a job that
      fails in another lane is recorded and replaced.
      *So far, before the remaining limits were raised on 2026-12-30:* 20
      local runs passed (plan notes). In CI run
      52717142161, on head `229469e1`, five jobs per OS passed, each with
      231 cases passing and none skipped. Ubuntu: 163153518189,
      163178334535, 163189288414, 163200415903, 163361933019. macOS:
      163253082784, 163279016531, 163306270312, 163321834034,
      163361851716. No job failed; ten more macOS jobs were cancelled
      because they got no runner. That head is from before the rebase onto
      pull request #394, which changed none of the lane's code or tests.
      The raised limits changed the tests afterwards, so the final code
      still needs its runs.
      *On the final code (2026-12-31):* the CI half is met, with five passing
      jobs per OS, each with 231 cases passing and none skipped. The first
      pair ran before the merge and the others after it. Ubuntu:
      163465334897, 163487094468, 163520450068, 163536994977, 163554597972.
      macOS: 163465335029, 163487094495, 163520450032, 163536995143,
      163554598388. The lane also passed in 163515752722, which failed in
      another lane and is not counted. The 20 local runs are still missing.
- [ ] Given at least 5 fast-class Ubuntu CI runs of the final code,
      collected before merge,
      when their `test:unit:design-automation` durations are compared
      with the baseline runs through `measure:compare-ci`, then the
      median is at most 21.5 s (20 s below 41.52 s); the slow-class
      Ubuntu and macOS medians are recorded against 43.92 s and
      52.19 s. If the median is above 21.5 s, the criterion is met
      only if the verification notes list every case of at least
      1000 ms, in a TAP output of the final code (same machine and
      command as Requirement 1), in the suite that sets the lane's wall
      time (or, if concurrency is below the suite count, in all five
      slow suites), each
      classified real-timing or margin-bound, with its TAP `duration_ms` beside
      the suite's run-alone time; a remaining case classified controllable fails the
      criterion.
      *So far, from the same ten jobs:* only 3 of the 5 Ubuntu jobs are
      fast-class, so 2 more are needed. The next ordinary runs of pull
      requests and `main` give them after the merge. Their median is 18.61 s. The
      slow-class median is 19.08 s (2 jobs, against 43.92 s) and the
      macOS median 20.89 s (5 jobs, against 52.19 s).
      *On the final code (2026-12-31):* 4 of the 5 fast Ubuntu jobs. By the
      single-core time that each job prints (0.071 to 0.072 s), these are
      163465334897 (18.61 s), 163487094468 (17.64 s), 163520450068 (17.48 s)
      and 163554597972 (19.30 s). The fifth Ubuntu job, 163536994977
      (0.092 s), is slow. One more fast job and the comparison through
      `measure:compare-ci` are still needed.
- [x] The verification notes record the local lane wall time and each
      suite's time before and after, and the lane's wall time after
      the concurrency change and after each round of Requirement 4's
      loop, from the
      same machine and command, each with its commit.
- [x] `mise run` exits 0.
- [ ] Post-merge, recorded later, as a check that supports rather than
      proves the change: the next 20 macOS and 20 Ubuntu `test-unit`
      jobs after merge show no `test:unit:design-automation` failure;
      the runs checked are listed on this item. A failure reopens the
      concurrency setting (Requirement 3).

## Open Questions

- None. The classification is a deliverable (Requirement 2), not an
  open decision.

## Decisions

- 2026-12-29: the user decided that `supervised-daemon.test.js`'s
  `DEADLINE_MS` and `daemon-lifetime.test.js`'s idle budgets count as
  margins, so they are not shortened.
- 2026-12-29: the coordinator decided to convert only
  `browser-warm-up.test.js`'s three controllable cases; the other
  controllable cases stay on real time, since splitting the slow files
  reaches the goal.
- 2026-12-29: the coordinator decided that about 70 daemons starting
  together is a risk to watch in CI, recorded as such rather than
  designed away.
- 2026-12-29: the user decided that "the floors stay as they are" means
  "are not weakened": `_EXPECTED_DESIGN_AUTOMATION_SUITES` rises with each
  split (17 → 21) and the case floor stays at 231.
- 2026-12-29: the user decided to add
  `test_the_unit_design_automation_suite_floor_counts_every_suite_in_the_tree`,
  so the suite floor equals the number of suite files in the tree.
- 2026-12-29: the user decided that the CI-evidence criteria (at least
  2 `test-unit` jobs per OS on the concurrency commit, and the start-up
  burst under the runners' slower cores) read as "at least 2
  `test-unit` jobs per OS on the pull request's head, which contains
  the flag": the pull request's own CI runs supply the evidence for the
  concurrency and the burst, and it does not merge if they show
  trouble.
- 2026-12-30: the user decided to raise the limits of the cases that
  left less than the full contention allowance, and to add no
  concurrency cap. The first criterion, which kept every real-timing
  and margin-bound limit unchanged, now forbids only shortening one. A
  cap of 4 suites on macOS is the fallback, if another start-up failure
  appears in the lane or a later change adds another suite that forks
  daemons.
- 2026-12-30: the user decided to raise the lane's remaining short limits
  too and to accept the start-up delay in pull request #375, with no cap on
  parallel files. Two of its five macOS jobs had median start-up overheads
  of 3.34 s (163279016531) and 3.73 s (163306270312), over the plan's rule
  of 2.5 s. That rule is now a warning. A real start-up failure is the
  reason to act, and the cap of 4 suites on macOS stays the fallback. The
  allowance stays 5000 ms. One of 7500 ms was tried and
  dropped: it made the passing lane 4.5 s slower and one case miss its fault.
- 2026-12-30: the user confirmed that the shared-state criterion also
  covers `describe` blocks that were moved to files of their own.

## Dependencies

- Blocked by: none.
- Blocks: none.
- Parent: PP-1014, the CI-speed epic whose measurement rules judge this
  item.
- Related:
  - PP-1022, whose post-merge comparison found this; its after-side
    runs are the baseline.
  - PP-1080, in progress, whose phase-naming deadlines and warm-up
    these suites pin. This item runs alongside it: if PP-1080 changes
    a deadline or bound in these suites before this item merges, the
    classification is re-checked against the new values.
  - PP-1063, whose speed-class calibration and `measure:compare-ci`
    judge the duration criterion. If PP-1065 or PP-1068 changes the
    calibration meanwhile (PP-1065 tidies the calibration's code;
    PP-1068 sizes its probe for Intel macOS), the baseline runs and the
    final-code duration runs are both judged by the calibration in
    force when the final-code runs are measured.
- External: GitHub-hosted Ubuntu and `macos-latest` runners and the
  Actions budget. Runner speed class is assigned at random, so more
  than 5 Ubuntu runs may be needed for 5 fast-class ones. The baseline
  run logs are the saved copies under
  `workspaces/pp1022-pr-runs/.accelerator-measure/ci/`; their run IDs
  are listed in the analysis, in case the copies are lost.

## Assumptions

- The CI saving comes from the lane's own duration; the unit job's
  critical path is `test:unit:tasks`, so the job itself may not end
  sooner. The benefit is a shorter lane, and so a shorter window in
  which its forked daemons overlap `frontend-licenses` and
  `build:frontend`. Sleeping cases cost little CPU, so a conversion
  helps only if it shortens the lane's wall time; hence Requirement 4
  works from the slowest suite.
- A later change to the unit job's CPU load, such as running
  `test:unit:tasks` with pytest-xdist (proposed in the same analysis),
  makes this item's contention evidence stale: whichever lands second
  repeats the CI runs of the repeated-runs criterion; if that change
  lands first, this item repeats them.
- Running the suites together is safe as far as shared state goes:
  each case makes its own `mkdtemp` directories, records its daemons'
  pids in its own log, and `killSurvivors` kills only pids from that
  log; no suite binds a fixed port or path. The remaining risk is CPU
  contention on the bounds, which the repeated runs test.
- Twenty local runs on a 16-core machine check for order dependence
  and flakes, not contention; the CI jobs are the contention evidence.
- Child-process waits (the forked daemon, the fake browser) cannot be
  driven by an in-process fake clock; for them, controlled time means
  injected fake delays or deadlines.
- Sibling optimisations of the same unit job may come from the same
  analysis (`test:unit:tasks`, `frontend-licenses`). If one lands in
  this item's measurement window, the verification notes say so.

## Technical Notes

- Suites: `skills/design/inventory-design/scripts/playwright/lib/*.test.js`;
  timing constants in `lib/__fixtures__/test-timing.js`; the fake
  browser under `lib/__fixtures__/playwright-that-evaluates-in-node`.
- Lane: `tasks/test/unit.py` (`design_automation`), which builds the
  `node --test --test-reporter=tap` command line.
- `node --test` runs each file in its own child process and, with no
  `--test-concurrency`, runs `os.availableParallelism() - 1` files at
  once (15 on the 16-core Mac, 3 on the 4-CPU Ubuntu runner, 2 on the
  3-CPU macOS runner).
- The fake browser's delays are already injected per case through
  environment variables (`FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS`,
  `FAKE_PLAYWRIGHT_IMPORT_MS`); the daemon deadlines are arguments to
  `superviseDaemons`.
- `browser-warm-up`, `supervised-daemon`, `daemon-lifetime` and
  `daemon-test-declaration` mark their timing `describe` blocks
  `{ concurrency: true }`; `supervised-daemon` has three such top-level
  blocks (about 6 s, 11 s and under 1 s), run one after another.

## Drafting Notes

- Kind is task: no user-visible behaviour changes, only test time.
  Priority medium: the lane is off the unit job's critical path.
- The 20 s target is the low end of the 20–30 s saving PP-1022's analysis estimates,
  against the fast-class Ubuntu median, as that class is calibrated.
- "Safe" concurrency is judged by repeated runs, not by reasoning
  alone, because these suites fork daemons whose bounds assume a share
  of the CPU.
- Parent is PP-1014 (CI speed), not PP-1024 (flakes) or PP-953 (done).
- Concurrency comes first because it is one flag, carries most of the
  estimated saving, and changes which suite sets the wall time.

## References

- Source: `/Users/tobyclemson/.local/share/accelerator/coordinator/skill-design/pp1022-regression-analysis.md`, section 2
- Related: PP-1022 (`meta/work/PP-1022-redesign-or-remove-release-guard.md`)
- Related: PP-1080 (`meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`)
- Related: PP-1063 (`meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`)
- Related: PP-1065 (`meta/work/PP-1065-tidy-the-runner-speed-calibration-s-structural-seams.md`), PP-1068 (`meta/work/PP-1068-size-the-runner-speed-probe-s-workload-for-intel-macos.md`)
- Parent: PP-1014 (`meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`)
