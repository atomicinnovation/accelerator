---
type: "work-item"
id: "PP-1149"
external_id: "PP-1149"
aliases: ["draft-jjnbzy"]
title: "Time the unit tests of the build tools in a CI job of their own"
date: "2027-01-01T16:56:21+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "spike"
priority: "high"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1040", "work-item:PP-1144", "work-item:PP-1129"]
tags: ["ci", "performance", "build-system", "unit-tests"]
last_updated: "2027-01-02T11:06:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1149: Time the unit tests of the build tools in a CI job of their own

**Kind**: Spike
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

The CI job "Run unit tests" runs seven lanes at once on one runner, and the
lane `test:unit:tasks` ends last. Measure how long the work takes when that
lane has a job of its own beside a job with the other six, and what the second
macOS runner costs, so that the user can decide whether to split the job.

## Context

- The lanes are `test:unit:tasks`, `test:unit:cli` and `test:unit:visualiser`
  (the two Rust lanes), `test:unit:frontend`, `test:unit:frontend-licenses`,
  `test:unit:design-automation` and `test:unit:vcs`. The last three are short.
- On hosted macOS with 3 processors the job takes 1,008 s at the median. On
  hosted Ubuntu with 4 processors it takes 629 to 686 s.
- One job of each system on 1 January 2027, in seconds from the job's start:

  | Part | macOS (job 164620776772) | Ubuntu (job 164620776981) |
  | --- | --- | --- |
  | `test:unit:tasks` | 95 to 1,023 | 73 to 680 |
  | `test:unit:cli` | 102 to 843 | 77 to 490 |
  | `test:unit:visualiser` | 156 to 342 | not read |
  | `test:unit:frontend`, which waits for the Rust lanes | 843 to 943 | 490 to 577 |

- The lanes share the processors, so `test:unit:tasks` and the other lanes
  should each get faster apart. How much faster is not known; only a measurement
  shows it.
- The forecast to test: with two jobs, the longer of the two macOS jobs takes
  about 11 to 13 minutes.
- "CI passed" is the check that a pull request needs for its merge. It reports
  when every required job has ended.
- A second job needs one more macOS runner in every run. The organisation gets
  at most 5 at the same time. Jobs often wait 10 minutes for one, and some get
  none. So the split can make a run slower although each job is shorter.
- Today a pull request runs one macOS job, the unit tests. The integration and
  E2E jobs left pull requests only for a time (PP-1133), and the last stage of
  PP-1129 brings them back. Since 29 December the integration job took 10.1
  minutes at the median and 11.9 at the 90th percentile, in 97 jobs, and the E2E
  job 6.3 minutes.
- PP-1014 says that splitting a CI job, without a change to which lanes run on
  which system, is not a gate change.

## Requirements

Research questions:

1. How long does each of the two jobs take on each system, against today's
   single job?
2. Do the two jobs together run the same tests as today's job?
3. How much macOS machine time do the unit tests use with one job and with two,
   and how long do the jobs wait for a runner?
4. How much sooner or later would "CI passed" report on a pull request and on
   `main`? This is an estimate from the trial's job times and the history of
   real runs. A measurement of the full pipeline is out of scope.
5. What do questions 3 and 4 give for a split on Ubuntu only?

Questions 3 and 4 are answered for two cases of a pull request:

| Case | macOS jobs with one unit job | With two |
| --- | --- | --- |
| Today | 1: unit | 2 |
| After PP-1129's last stage | 3: unit, integration and E2E | 4 |

The trial:

- The three jobs are today's job, a job with `test:unit:tasks` alone, and a job
  with the other six lanes. All come from one commit of `main` and differ only
  in the lanes that they start. They have the same set-up and restore the same
  caches, and no job saves a cache.
- It runs through the repository's CI experiment harness, on `ci-experiment/`
  branches only. No change to `main.yml` reaches a pull request or `main`.
- Three repetitions of each job on each system. The result of a system is
  unclear when the ranges of today's job and of the longer of the two jobs
  overlap. Then each of the three jobs gets five repetitions on that system, if
  the time allows.
- The harness's own limits hold: one macOS job at a time, or two when no real
  run was active for 30 minutes, and no new repetition while a real run has a
  macOS job queued or running. A repetition that has started is not cancelled.
- Time-box: three hours from the first push. What there is then is reported.
  Real runs held the runners for those hours, so the trial moved to a quiet
  time, with its end at 09:00 UTC on 2 January.
- The results go into a section `Results` of this item.

Rules fixed before the trial:

- The longer job of a system is the one with the higher median.
- Fewer than three repetitions of a job at one processor count make every
  verdict that needs it "inconclusive". This also closes the item.
- The split is recommended only if the median of the longer macOS job is at
  least 120 s below that of today's job, and "CI passed" on a pull request is
  still estimated to report at least 120 s sooner after the wait for one more
  macOS runner is counted. The rule is applied to each case apart. The case after
  PP-1129's last stage decides, because today's case is only for a time.
- A split on Ubuntu only is judged by the same 120 s on "CI passed". It needs no
  more macOS runners.

Out of scope: a plan or a change for the split, a faster test, fewer tests, and
the frontend tests not waiting for the Rust lanes, which PP-1040 has.

## Acceptance Criteria

- [x] Given the trial has ended, when this item is read, then it gives for each
  of the three jobs on each system the run ids, the number of repetitions, and
  the median and range of the job's time. Any repetition that is missing is
  named with its reason.
- [x] Given two times that are compared, then both come from runners of the same
  system with the same number of processors, read from each job's log.
- [x] Given the test lists of the logs, when today's job is compared with the
  other two together on each system, then this item names every test that only
  one side ran, or says that there is none.
- [x] Given the trial's jobs, then this item gives their base commit and says
  for each repetition whether it restored the caches.
- [x] Given the macOS jobs, then this item gives the median time of today's job
  against the sum of the medians of the two jobs, and the wait of each job for a
  runner. It labels those waits as waits under the trial's limits and gives the
  waits of recent real runs apart. It gives the macOS jobs and the macOS machine
  time of a pull request in both cases, against the limit of 5 runners.
- [x] Given the forecast of 660 to 780 s, then this item says whether the median
  of the longer macOS job is inside it, below it, above it, or inconclusive.
- [x] Given the figures, then this item estimates in seconds how much sooner or
  later "CI passed" reports on `main` and on a pull request in both cases, for a
  split on both systems and on Ubuntu only. It shows the calculation, and
  recommends by the rules above to split or not, or says that the trial is
  inconclusive.
- [x] Given the trial has ended, then `main.yml` on `main` is unchanged by it,
  and no pull request changes it for this item.

## Open Questions

- None.

## Dependencies

- Blocked by: none. The harness (PP-1015) is done.
- Waits for PP-1129 before the split is looked at again.
- Blocks: none. The user decided about the split, see Decision. PP-1040 cuts
  the work of the other lanes, and its baseline is the unsplit job.
- Needs hosted macOS runners and a place in the daily experiment limit of
  PP-1014. If real runs need the runners, repetitions will be missing.

## Assumptions

- Three repetitions show an effect of some minutes. The epic's decision rule
  asks for five in one speed class, so three repetitions inform a decision but
  do not accept a change under that rule.

- The result holds for the measured commit, which contains PP-1144's faster
  tests, and for today's supply of hosted runners. A Mac that PP-1129
  adds may change that supply; the recommendation must then be read again.

## Results

**Recommendation: do not split the job now**, neither on both systems nor on
Ubuntu only. Each job gets shorter. But with the integration and E2E jobs back
on pull requests and real waits counted, the estimated gain on "CI passed" is at
most 98 s. That is below the 120 s fixed before the trial, and it turns into a
loss when two pull requests run at once. In today's case it is about 50 s at the
median and 111 to 125 s at the mean. Read it again if PP-1129 adds macOS machines.

Times of each job in seconds, from commit `002ccfc3`, on 1 and 2 January 2027.
Every job counted here ran on 3 processors on macOS and 4 on Ubuntu:

| System | Job | Median | Range | Runs |
| --- | --- | --- | --- | --- |
| macOS | Today's | 968 | 889 to 1,053 | 53205297703, 53214681992, 53221822701 |
| macOS | `test:unit:tasks` alone | 619 | 580 to 646 | 53207445436, 53212532971, 53219147812 |
| macOS | Other six lanes | 792 | 714 to 833 | 53209996434, 53217835357, 53224055658 |
| Ubuntu | Today's | 672 | 617 to 685 | 53209548733, three jobs |
| Ubuntu | `test:unit:tasks` alone | 384 | 302 to 414 | 53205530874, three jobs |
| Ubuntu | Other six lanes | 486 | 436 to 491 | 53213031861, three jobs |

- **Repetitions.** Three of each job count. None is missing, and the ranges do
  not overlap, so no fourth was needed. One more macOS repetition of the six
  lanes, run 53216048332, got 5 processors, took 311 s and does not count.
- **Forecast: wrong, by 12 s.** The longer macOS job takes 792 s, above the 660
  to 780 s. It is the job with the six lanes, not `test:unit:tasks`.
- **Shorter jobs.** The longer job is 176 s below today's on macOS and 186 s on
  Ubuntu.
- **Same tests: yes.** Both sides ran the same names: 28,643 on macOS and 28,614
  on Ubuntu. Each repetition of a job ran the same list.
- **Caches.** All 19 jobs restored the mise cache and a full match of the cargo
  cache.
- **macOS machine time.** 1,411 s for the two jobs against 968 s, so 443 s or
  46% more. The set-up that is paid twice is 86 s of it. The rest is lost
  because each job alone leaves processors idle. On Ubuntu it is 870 s against
  672 s, with 61 s of set-up.
- **Waits for a macOS runner.** In the trial, under its own limits, six jobs
  waited 2 or 3 s, three 303 or 304 s, and one 602 s. At most two trial jobs ran
  at once, so the limit of 5 does not explain the long waits. In 20 recent pull
  request runs the median was 6 s, 7 waited 300 s or more, and the longest 853
  s. In recent `main` runs, 7 of 40 macOS jobs waited 300 s or more.

macOS demand of one pull request:

| Case | Jobs, one unit job | Jobs, two | Machine time, one | Two |
| --- | --- | --- | --- | --- |
| Today | 1 of 5 | 2 of 5 | 968 s | 1,411 s |
| After PP-1129's last stage | 3 of 5 | 4 of 5 | 1,952 s | 2,395 s |

How much sooner "CI passed" reports with a split on both systems, in seconds. A
minus means later:

| Case | No waits | Waits of pull requests, median | Mean | Waits of the trial, median | Mean |
| --- | --- | --- | --- | --- | --- |
| Pull request today | 176 | 51 | 111 | 48 | 125 |
| Pull request after PP-1129's last stage | 176 | 0 | 82 | -115 | 98 |
| The same, two pull requests at once | -34 | -168 | -137 | -176 | -133 |
| `main` | 176 | -113 | 72 | -115 | 93 |

- **Calculation.** "CI passed" reports when the last job ends. Each macOS job
  takes the median time of the trial, 606 s for integration, 378 s for E2E, and
  on `main` about 88 s and 80 s for two short jobs. It starts when one of 5
  runners is free, plus a wait drawn from the real waits, 40,000 times. A second
  job draws a second wait, so a long wait becomes more likely. That takes most
  of the gain.
- **Limits of the estimate.** The real waits hold some of the queue for the 5
  runners, so the figures for two pull requests at once count part of it twice.
  The column without waits has no such error, and it too shows a loss there.
  With a split, `main` alone asks for 6 runners of 5.
- **Ubuntu only: 0 s.** The macOS unit job ended last in 19 of the 20 pull
  request runs. An Ubuntu job that is 186 s shorter therefore does not move "CI
  passed", today or later. It also needs no more macOS runners.

What a real split would have to change in the guards:

- `test_mac_vm_workflow.py` wants the job for the macOS VM to have the steps of
  `test-unit`. The VM job must be split too, or the rule must compare it with
  both jobs.
- `test_rust_cache_workflow.py` takes `test-unit` as the job that runs cargo. So
  `test-unit` should keep the six lanes, and `test:unit:tasks` should get the
  new job, with no cargo cache.
- `tasks_run_by_step` in `mise_task_graph.py` reads only the first task of
  `mise run a ::: b`. The six lanes need a task of their own in `mise.toml`, or
  the reader must see every task. Otherwise the guards miss the Rust lanes.
- `ci-passed` and `prerelease` must both need the new job.

A gap on `main`, whatever the decision: the same reader takes an option for a
task. The harness writes `mise run --continue-on-error`, so
`test_no_workflow_reaches_a_ci_timing_task` fails in every experiment that runs
`test:unit:tasks`. The first three repetitions, run 53201949644, failed on it
and do not count; their tests took 232, 310 and 333 s. All three jobs of the trial
then carried the same correction of one line.

## Decision

On 2 January 2027 the user decided not to split the unit job now. Look at it again
when the maintainer's laptop runs macOS jobs (PP-1129), because that changes the
wait for a macOS runner.

The gap on `main` named above is closed: #436, merged on 2 January, makes the
reader skip options and read every task of a step.

## Technical Notes

- The harness repeats one job per experiment, so the trial used three
  experiments per system from the same base, one for each job.
- In the real pipeline a job with `test:unit:tasks` alone might need no cargo
  cache. In the trial it restores one, so that all set-ups are equal. Its time
  is therefore an upper limit.

## Drafting Notes

- A job's time is from its start to its end, without the wait for a runner, as
  PP-1014 defines it. The wait is reported beside it.
- "The same tests" means the names of the tests that ran, not only their number.
- The criteria ask for a recorded answer, not for a gain, so a result against
  the split also closes this item.

## References

- Related: PP-1014, PP-1040, PP-1144, PP-1031, PP-1058, PP-1129,
  PP-1133, PP-1015.
