---
type: "work-item"
id: "PP-1043"
external_id: "PP-1043"
aliases: ["draft-ydjsy4"]
title: "Run the release-guard timing experiment (E1)"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "spike"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1015", "work-item:PP-1062"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1039", "work-item:PP-1017", "work-item:PP-1016", "work-item:PP-1028", "work-item:PP-1015", "work-item:PP-1045", "work-item:PP-1063", "work-item:PP-1080"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "release-guard", "experiments"]
last_updated: "2026-12-27T04:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1043: Run the release-guard timing experiment (E1)

**Kind**: Spike
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`test:integration:release-guard` sets the length of both
`test-integration` jobs (ubuntu and macOS), and so the critical path of
every pull request, but pytest captures its cargo output, so no log
shows where its time goes. The spike's question
is where that time goes. It finds which units rebuild, whether
`target/release-guard` restores warm, how much of the time is LTO and how
the lane's whole time adds up, and estimates what each of PP-1022's
options would save, so that PP-1022 can choose its design from evidence.

It has two deliverables, in order. First, PP-1015's post-merge live
verification (Phase 9), which PP-1015's plan hands to this item: it
proves the CI experiment harness before any experiment relies on it, and
its A/A run is the ledger's first iteration. Second, E1: of the three
experiments the research groups as its "E1 group", only the release-guard
timing experiment, which this item calls E1, run through the harness.

**Re-scoped on 2026-12-25.** PR #335 ("Drop thin LTO from release
builds", merged on 2026-12-24 as `1bc0f728`) changed the release profile
to `strip = true` alone, so every E1 run before it measured a build
`main` no longer ships. Those runs are kept below as history: they no
longer size PP-1022's options, but what they showed about the method,
above all that ubuntu's runners run at two speeds and that an unequal
draw of them reads as a regression, still holds. E1 is now aimed at the
build after PR #335 and at what release-guard costs in runner time,
macOS above all, as macOS runner allowance and run duration are the
pipeline's bottleneck. It runs as two new experiments,
`e1-release-guard-ubuntu-2` and `e1-release-guard-macos-3`, on bases
after PR #335, judged under PP-1063's per-class rule.

**Superseded premises (2026-12-27).** The paragraphs above are kept as
written when the spike was framed. E1 disproved their premise: after
PR #335 there is no LTO, and the integration job is far off the pull
request's critical path on both OSes. The macOS experiment was judged
as `e1-release-guard-macos-6`, a re-run of `-3` (see Acceptance
Criteria). The answer is under Findings, "After PR #335".

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list reference: the research's E1 group, which gates [3]
(PP-1022); `[n]` is an entry in the research's ranked list. See the epic for the
targets, decision rule, guardrails and budget this item works within.

What the research found:

- release-guard runs, in its own `CARGO_TARGET_DIR=cli/target/release-guard`,
  two `cargo build --release` passes (thin LTO, strip, debug assertions on)
  of the five loopback-seamed binaries (the launcher and sub-binaries
  with a loopback test seam, as `tasks/shared/dev_builds.py` marks them),
  one without features and one with
  `test-loopback`, then a `cargo check --release --keep-going` with debug
  assertions off, then the byte scan and the release launcher's stamp
  checks (`tests/integration/release_guard/test_release_guard.py`).
- It takes about 1100 s on ubuntu (885–1242), 1448–1965 s on 3-CPU macOS
  and 589–676 s on 5-CPU macOS. The last other integration task ends at
  378–546 s, 915–985 s and 236–314 s respectively.
- It took 1124 s with a fresh cache, within the range seen with a stale
  one. The research concluded that the release LTO builds themselves, not
  a cold cache, make it slow, but could not see inside the lane to confirm
  it.
- `test-integration` lists `cli -> target/release-guard` as a rust-cache
  workspace, so that a warm run would only relink the seamed binaries
  (PP-747's design). rust-cache prunes workspace crates before saving, so
  how much of the release graph a restore brings back is unknown.
- [3]'s options are: (a) make the lane visible first; (b) a minimal canary
  crate under the same release profile and marker mechanism, plus
  per-package `cargo check --release`; (c) one release target dir shared
  with `fixture-size`, so one release graph is built, not two; (d) its own
  job, in parallel. Which one pays depends on what E1 finds.

Since the research, PP-1039 (the cargo cache fix, [1]) and PP-1045 (CPU
counts and named tests in every job) have merged, and so have this
spike's blockers, PP-1015 (the experiment harness and ledger, PR #316)
and PP-1020 (the CI timing tool, PR #319). PP-1015's Phase 9 live checks
have not run yet: the first attempt was held back by the in-run budget
(the harness gate's limits on concurrent jobs and on macOS use while real
CI runs), as real CI was busy (a macOS pause and real runs in progress),
which is the gate working as designed. Phase 9 restarts when CI is quiet.

**Since then (2026-12-27).** Phase 9 has run, PP-1015 is done, and
E1 has closed; the paragraph above and Dependencies below are kept as
written at the time.

After PR #335 the lane is far shorter. In pull-request runs since it
merged, release-guard takes about 273–362 s on ubuntu and 443–644 s on
macOS, and the `test-integration` job about 382–442 s on ubuntu and
543–791 s on macOS, while the pull request's critical path is macOS's
unit tests, at about 1303–1342 s. Release-guard may therefore no longer
set the critical path, but it is still most of the integration job and
a large share of the macOS runner time each pull request spends.
PP-1063 (merged in PR #336) now judges experiment arms within a measured
runner speed class: ubuntu has a calibration with two classes, fast and
slow, and macOS, uncalibrated, is one class.

## Requirements

### 1. PP-1015's live verification (Phase 9)

PP-1015's plan hands its live checks to this item's agent, to run after
PP-1015 merges and the confirming prerelease after PR #301 has completed
(the first prerelease after the repository-level release secrets were
deleted, which shows nothing still reads them; the epic tracks it), and
before E1. The steps are those of the plan's Phase 9:

1. the A/A run on `check-cli`, ubuntu, with one `main` commit as both arms
2. the runs' shape and the arms' overlap
3. job names and CPU-count reports
4. restore without save
5. a top-up of one arm
6. a changed step in the candidate
7. a direct push granting `actions: write`, refused by the gate
8. a direct push while a pull-request run has a macOS job queued or
   running, refused by the gate
9. the ledger's first iteration, with the run IDs and observations
10. opt-in saving, or its recorded deferral

Then the A/A comparison and decision from `measure:compare-ci`, which
shipped with PP-1020, are recorded in that iteration. For E1's first push,
step 9 is done once the iteration holds the A/A run IDs and steps 2–7's
observations; the comparison may follow, with the decision marked
pending until it does.

A step observed otherwise than the plan describes is recorded in the A/A
iteration with its run ID and observation, and reported to PP-1015, or to
a new item, for the fix. If the step gates E1, E1 does not push until a
repeat of the step passes. Fixing the harness is not this spike's work.

Which of these gate E1:

| Step | Gates E1? | Why |
|---|---|---|
| 1–7 and 9 | Yes | They show the harness measures and guards correctly. |
| A/A comparison and decision | Yes, for judging E1 | See "The A/A verdict" below. |
| 8 | No | It needs a real pull-request macOS job to coincide. `main.yml` runs macOS jobs on every pull request, so this item's own pull request, which carries its ledger entries and findings, qualifies. It is added to the A/A iteration when it runs; as PP-1015's plan requires, PP-1015 stays open until it does. |
| 10 | No | It runs only if the user has raised the Actions budget and the repository's caches leave at least 20 GB of headroom, which waits on PP-1017. If it has not been able to run by the time E1 ends, the ledger records that step 10 moves to whichever of PP-1017, PP-1016 and PP-1028 first opts in to saving, and each of those items is given a note saying so. |

Once step 8 is recorded and step 10 is done or its move recorded, this
item's agent moves PP-1015 to done.

**The A/A verdict.** The figure under test is `job:aa-check-cli /
ubuntu-latest` (the `<os>` in a figure is the runner label the job ran
on), compared with `--os ubuntu`. The two arms are identical, so the
expected verdict is **within noise**. **Too few runs** means the arms are
topped up until it is something else. With 5 values per arm, identical
arms can still give **accepted** or **rejected** by chance, on the job's
time as on any task's, so either verdict is recorded with its causes and
given the repeat below. A verdict other than within noise that the repeat
gives again means the harness is biased or noisier than the decision rule
allows. Then this item's
agent records it in the A/A iteration and raises a new item to fix the
harness. E1 still runs and records its figures, and its perturbation
comparison is still recorded in the ledger, but marked unjudged, and no
comparison of E1's arms is used in the findings. Once the fix merges, a
repeat A/A run within noise lets E1's arms be compared from the runs
already made. If no fix has merged by the time E1's findings are
recorded, the findings give each arm's figures and say that the arms
were not compared and why.

**The repeat.** A cause that may be chance is recorded with its run IDs,
both arms are topped up by 5 repetitions each, and the arms are compared
once more. `measure:compare-ci` rejects for a task failure in any
candidate run it is given, so a run holding a failed task is left out of
the repeat's run references and named in the record; the failure is read
as repeated only if the same task fails again in a top-up run. Any other
cause is repeated if the second comparison names it again.

### 2. E1's questions

E1 asks three sizing questions of the build `main` ships after PR #335,
for `test:integration:release-guard` in `test-integration`, on ubuntu
and on 3-CPU macOS, after restoring `main`'s cache entries, the same
restore a pull request's first push gets:

- **S1. Where the lane's time goes**: how much is the release builds and
  how much the byte scan and the stamp checks, and of the builds, how
  much is third-party crates (warm from the restore, or cold) against
  workspace crates and the five binaries. This sizes option (b), which
  keeps the guard's mechanism but builds far less. Q1–Q4 below are the
  method that answers it.
- **S2. What the lane costs a pull request in runner-minutes**, on each
  OS and on macOS above all: the lane's time and the integration job's,
  per pull-request run, as the measure of what options (b), (d), (e) and
  (f) would each save or move.
- **S3. Its effect on the integration job's duration**, and whether that
  job comes near the pull request's critical path (macOS's unit tests,
  about 1303–1342 s), so how much of any saving shortens the pull
  request rather than only freeing runner time.

For each of release-guard's three cargo invocations:

1. **Which units rebuild.** In each of the three cargo invocations, which
   units compile and which are fresh: third-party crates, workspace crates,
   build scripts and the five binaries. How many rebuild only because the
   second build adds `test-loopback`, and whether the release check reuses
   anything the builds produced.
2. **Whether `target/release-guard` restores warm.** Whether the rust-cache
   restore is a full match for `test-integration`'s key, whether it brings
   back the release dependency graph under `target/release-guard`, and so
   whether a warm run only relinks, as PP-747 intended.
3. **The binary phase's share.** What share of each build's time goes to
   the seamed binaries' final codegen and link (with thin LTO, in the
   runs before PR #335), against compiling the units beneath them, and so
   how much a smaller canary could save.
   Cargo compiles units in parallel, so the share is of the invocation's
   elapsed time, split where the last unit other than the five binaries
   finishes: the part after it is the binary phase. Stable `--timings`
   reports a binary unit as one span, so the binary phase stands for
   codegen, LTO and link together; if a finer split cannot be read
   without changing the build, the findings say so and give the binary
   phase alone.
4. **The lane's whole time.** How the three invocations, the byte scan and
   the stamp checks add up to the task's `Finished in` time, and an
   estimate of how much sharing the runner with the other integration
   tasks slows the lane. Neither arm runs the lane alone, so this is
   estimated, not measured: from the `--timings` reports' unit timeline
   and concurrency, comparing the lane's progress while the other
   integration tasks run with its progress after the last of them ends,
   read from the job log's timestamps.

### 3. How E1 runs through the harness

After PR #335, these replace the rules under "Before PR #335
(history)" below where they differ:

- **Slugs**: `e1-release-guard-ubuntu-2` on `ubuntu-latest` and
  `e1-release-guard-macos-3` on `macos-latest` (judged as its re-run
  `e1-release-guard-macos-6`), each on a base `main`
  commit after PR #335 whose own `main` run restored or saved the
  `test-integration` cache entry the experiment restores, checked with
  `tasks.shared.cache_pins`. The candidate is the thin-LTO experiments'
  diagnostics commit duplicated onto the base, unchanged.
- **Judging**: under PP-1063's per-class rule. ubuntu is calibrated, so
  its arms are judged within each speed class in which both hold at
  least 5 landed repetitions, and a thinner class is reported as too
  thin, never pooled; macOS is uncalibrated, so all its 3-CPU
  repetitions are one class. Each experiment needs at least 5 landed
  repetitions per arm in each class it judges, and at least one class
  judged.
- **Repetitions**: pushed through `ci-experiment:push` with
  `--repetitions`, re-run as it advises until it reports the target met,
  restore-only, never with `--save-caches`.

#### Before PR #335 (history)

- **Job under test**: `test-integration`, on `ubuntu-latest` and
  `macos-latest`, one slug per OS, pushed only through
  `ci-experiment:push`, restore-only, within the epic's budget, which the
  push and the in-run gate enforce.
- **Baseline arm**: the base `main` commit, unchanged, so that it measures
  release-guard exactly as pull requests run it today.
- **Candidate arm**: a commit on top of the base that only adds
  diagnostics and changes nothing the lane builds, tests or asserts:
  - cargo's per-unit output from each of release-guard's cargo invocations
    reaches the job log as the task's output, so `measure:ci-run` counts
    the crates the task compiled and the log shows which units were fresh
  - each invocation runs with `--timings`, and its report can be read
    after the run, either kept as a run artefact or with the needed
    figures written to the log: for each of the three invocations, every
    unit's start and wall time, from which question 3's binary phase is
    read
  - its diff from the base touches only how release-guard's cargo
    invocations are run and their output handled, plus, if needed, one
    step in `main.yml` that keeps the reports
  - the candidate's tree leaves `tasks/ci_experiment/`, `pyproject.toml`
    and `uv.lock` as the base has them, which the push requires
- **Figure under test**: `task:<slug> /
  <os>/test:integration:release-guard`, the task's `Finished in` time.
  The job's time, `job:<slug> / <os>`, is judged with it but is not the
  figure under test.
- **Repetitions**: enough landed repetitions (those whose job ran to
  completion) that, in each OS stratum,
  `measure:compare-ci` counts at least 5 values of the figure under test
  per arm among the compared runs (see Records); macOS repetitions on
  5-CPU runners do not count, so the macOS arms are topped up with
  `--repetitions` until 5 have landed on 3-CPU runners. Unless a pair
  fits the macOS budget, macOS runs alternate single-repetition
  attempts, so they may span more than one day.
- **Perturbation check**: `measure:compare-ci --figure
  'task:<slug> / <os>/test:integration:release-guard'`, per OS stratum
  (`--os ubuntu`, and `--os macos --cpus 3`), compares the two arms. The
  verdict is read through the causes the comparison names, because the
  decision rule judges every figure:
  - **Within noise** means the diagnostics cost nothing measurable.
  - A regression of the task's time may be chance, as the lane's time
    varies widely, and is given the repeat (Requirement 1). A regression
    of the job's time, or of the task's time that the repeat gives
    again, means the diagnostics cost time: the findings say so, and
    treat the candidate's per-unit times as upper bounds on the times
    the same units take in the baseline.
  - A regression of `crates:<slug> /
    <os>/test:integration:release-guard` is expected, since only the
    candidate's log shows release-guard's cargo output; it is recorded
    and is not a cost.
  - A regression of another integration task's time or crates may be
    chance, as a dozen tasks share the runner, or contention from the
    diagnostics. It is given the repeat, and a regression that the repeat
    gives again is stated as a cost of the diagnostics, through
    contention, alongside question 4's estimate.
  - A task failure in a candidate run is given the repeat before it is
    read as caused by the diagnostics. A failure of release-guard itself,
    if its output shows the diagnostics broke it, is instead the early
    stop the Time-box describes.
  - **Accepted** is unexpected for added diagnostics; the findings note
    it and use the candidate's figures as measured.
- **Strata**: macOS findings are judged on 3-CPU runners. Any 5-CPU
  repetitions are recorded separately, as bonus data, as the epic
  requires, under Findings' "macOS (5-CPU, bonus)".
- **Records**: every run is read with `measure:ci-run`, and each
  repetition's rust-cache key and hit state are taken from its record.
  Both arms of a slug are compared on one `main` entry, the one most of
  the slug's repetitions restored. `measure:compare-ci` compares whole
  runs, so a run holding any repetition that restored another entry is
  left out of the compared runs, and its repetitions are named in the
  findings and described; an arm left with fewer than 5 values is topped
  up.

### 4. Ledger entries

In `meta/measurements/PP-1014-experiment-ledger.md`, using its iteration
template:

- **The A/A iteration** (Phase 9 step 9), the ledger's first: the A/A run
  IDs per arm and steps 2–7's observations with their run IDs, then the
  comparison and decision from `measure:compare-ci`, and later step 8's
  observation and step 10's outcome or deferral.
- **One E1 iteration per post-#335 slug**, `e1-release-guard-ubuntu-2`
  and `e1-release-guard-macos-3` (and each of its re-runs, `-4` to
  `-6`), filled as for the thin-LTO slugs below, with the hypothesis
  that the two release builds, now without LTO, still set the lane's
  time, the predicted figures from the post-#335 pull-request runs, and
  the speed classes field as PP-1063 gives it.
- **One E1 iteration per OS slug** of the thin-LTO runs: the
  hypothesis (the two LTO release builds themselves, not a cold
  cache, set the lane's time), the predicted
  figures from the research, the falsifier (more than half of either
  build's elapsed time, on question 3's basis, going to third-party
  units, which a warm restore should have kept; workspace crates do not
  count, since rust-cache prunes them before saving),
  the base commit, the run IDs per arm and the perturbation comparison,
  marked unjudged if the A/A verdict did not stand.
  Diagnostic iterations fill these fields as follows: Decision is
  "diagnostic, not for merge", followed by the perturbation verdict and
  the reading of each cause it names, as the Perturbation check gives
  it, so an expected `crates:` rise is not read as a cost; Measured
  saving is "none (diagnostic)"; Pull request is "none" and Post-merge
  comparison "not merged". Each is
  complete once its findings are recorded.

### 5. Output for PP-1022

After PR #335, PP-1022's candidates are (b) a canary crate plus
per-package `cargo check --release`, (d) release-guard in its own
parallel job, (e) the full release-guard moved to `main` and a nightly
schedule, with a cheaper pull-request check or none, and (f) removal,
with each guarded property covered by another check. The post-#335
findings are enough for PP-1022 to choose among them without running
another experiment. For each OS they give the answers to S1–S3 with
their figures and run IDs: for (b), the time the builds take that a
canary would not; for (d), the integration job's time without the lane
and the contention the lane suffers, against one more job's set-up and
runner time; for (e) and (f), the runner-minutes each pull request
would stop spending, and whether the pull request's critical path
would shorten.

The thin-LTO findings answered the question as it was first put, for
options (a)–(d). For each OS they give:

- the answer to each question above, with its figures and run IDs
- for option (a), which makes the lane visible rather than faster, its
  cost: the perturbation check's measured overhead, and whether E1's
  diagnostics are fit to keep
- for options (b)–(d), the time each would remove from the lane,
  estimated from the timings, with the evidence and assumptions behind
  each estimate. Option
  (c) is estimated from release-guard's units against those
  `test:integration:fixture-size` compiles in the same runs, read from
  the log, where fixture-size's cargo output already appears, and option
  (d) from question 4's contention estimate; both are labelled estimates
- any finding that changes PP-1022's premise, such as a restore that is
  not warm, which would make cache work (PP-1017) part of the design

### Out of scope

- Changing release-guard, its cache or `main.yml` on `main`; that is
  PP-1022's work, as a gate change for the user's decision.
- The other experiments of the research's E1 group (the cache key bump
  and the prerelease `cargo zigbuild` timings).
- A saving experiment, or seeding a cache, for E1. Phase 9 step 10 is in
  scope, as Requirement 1 describes.
- Fixing a harness or tool defect that Phase 9 or the A/A run finds; it
  is reported to PP-1015 or to a new item.

### Time-box

Three working days of agent effort after both blockers merge and the
confirming prerelease has completed, not counting time spent waiting on
the budget, on runner queues, for step 8's macOS coincidence or for a
harness fix that a gating Phase 9 step needs. Phase 9
may take at most one of the three days. If the diagnostics cannot reach
the log without changing what the lane builds, the spike stops and
records in Findings the ways it found to get them out and what each
would change. If the time-box runs out first, Findings record what each
OS has so far and what is missing, and the user decides whether to
extend it. The same record and decision follow if E1 stays paused on
the Actions budget, or waits on a harness fix, for more than five
working days. The ubuntu findings may go to PP-1022 before macOS's, so the
macOS budget does not hold PP-1022's ubuntu evidence back.

## Acceptance Criteria

- [x] Given PP-1015 has merged and the confirming prerelease after PR #301
      has completed, when Phase 9 steps 1–7 and 9 run, then each one's
      observation is recorded, with run IDs, in the ledger's first
      iteration before E1's first push, and every step that gates E1 has
      been observed as the plan describes.
- [x] When the A/A arms are compared with `measure:compare-ci --figure
      'job:aa-check-cli / ubuntu-latest' --os ubuntu`, then the comparison
      and verdict are recorded in that iteration; and if the repeat gives
      accepted or rejected again, no comparison of E1's arms is used in
      the findings unless an A/A run after the harness fix is within
      noise.
- [x] Phase 9 step 8 is recorded in the A/A iteration when a pull-request
      macOS job first coincides with a direct push; step 10 is recorded
      as done or as moved to whichever of PP-1017, PP-1016 and PP-1028
      first opts in to saving; PP-1015 is then moved to done.
- [x] Given bases on `main` after PR #335, when E1 runs
      `e1-release-guard-ubuntu-2` and the macOS experiment (first pushed
      as `e1-release-guard-macos-3`, judged as its re-run
      `e1-release-guard-macos-6`) through `ci-experiment:push`,
      restore-only, then each is judged with `measure:compare-ci` under
      PP-1063's per-class rule (ubuntu within its calibrated speed
      classes, macOS as one uncalibrated class of 3-CPU runners), with
      at least 5 landed repetitions per arm in each class judged and at
      least one class judged per experiment, and any thinner class
      reported as too thin.
- [x] A ledger iteration is recorded for each of
      `e1-release-guard-ubuntu-2` and `e1-release-guard-macos-6`, every
      template field filled, the diagnostic fields as Requirement 4 gives
      them, and for each of `e1-release-guard-macos-3`, `-4` and `-5`,
      with the failure that ruled it out.
- [x] The post-#335 findings answer S1–S3 on each OS with figures and
      run IDs, enough for PP-1022 to choose among (b), (d), (e) and (f),
      and PP-1022 links to them.

**Amended 2026-12-27.** The two criteria above that name the macOS
experiment first named only `e1-release-guard-macos-3`.
`e1-release-guard-macos-3`, `-4` and `-5` were each ruled out by a
flake outside the candidate's code, with too few landed repetitions to
judge. On 2026-12-26 the user chose (option B) to fix the flakes and
re-run the same experiment, unchanged, as `e1-release-guard-macos-6`,
which is the judged run: 8 landed repetitions per arm in one
uncalibrated class of 3-CPU runners. The criteria now name it, and it
meets them.

The criteria below were met, or left open, for the thin-LTO runs, and
are kept as their history:

- [ ] Given a baseline arm at an unchanged `main` commit and a candidate
      arm that differs from it only by diagnostics, when E1 runs
      `test-integration` through `ci-experiment:push` on ubuntu and macOS,
      then in each OS stratum (macOS on 3-CPU runners) `measure:compare-ci`
      counts at least 5 values of the figure under test in each arm, all
      from repetitions that restored the slug's one compared `main`
      entry, any other repetition is named in the findings, and every
      push is restore-only.
- [ ] Given the candidate's runs, when they are read with
      `measure:ci-run`, then for every candidate repetition the record for
      `test:integration:release-guard` reports the third-party crates the
      task compiled, the log shows the units rebuilt and fresh in each of
      its three cargo invocations, and, for each invocation, every unit's
      start and wall time can be read from the `--timings` reports or the
      log, from which question 3's binary phase is read.
- [ ] The perturbation comparison for each OS stratum is recorded, marked
      unjudged if the A/A verdict did not stand, with each cause it names
      read as the Perturbation check describes, and any regression of the
      task's or the job's time stated with its effect on the findings.
- [ ] For each OS, the findings answer questions 1–4 with figures and run
      IDs, including the rust-cache hit state and key of every repetition,
      and state whether `target/release-guard` restored warm and, if not,
      what that changes in PP-1022's design.
- [ ] One E1 iteration per OS is recorded in the ledger with every
      template field filled, the diagnostic fields as Requirement 4 gives
      them.
- [ ] The findings give, on each OS, option (a)'s cost and, for each of
      options (b)–(d), the estimated time it would remove from the lane,
      with the evidence for each, and PP-1022 links to them.
- [ ] If the spike stops early, because the diagnostics cannot reach the
      log unchanged or the time-box runs out, Findings record why, what
      was found and what is missing, PP-1022 links to them, and the
      Phase 9 criteria still hold.

## Findings

Recorded here as E1 runs, and linked from the ledger and from PP-1022.

### After PR #335

**In short, for PP-1022.**

- **S1.** On both OSes the two release builds are 95–97% of the lane,
  third-party crates restore warm and the binary phase is small (4–8%
  of `build-default` on ubuntu, 2–4% on macOS); what remains is
  compiling the workspace crates rust-cache prunes, which favours
  option (b).
- **S2.** On ubuntu, without the lane the integration job is about 30%
  shorter: 342 → 239 s in the fast class and 427 → 297 s in the slow
  class (`e1-release-guard-ubuntu-without-lane`, both accepted). On
  3-CPU macOS release-guard takes a median 594.9 s, 85–86% of a 690.5 s
  job (`e1-release-guard-macos-6`); no macOS arm without the lane was
  run. Derived, not measured: removing the lane would save each macOS
  pull-request run at least the 54–84 s (median 69 s) by which it
  outlasts the other tasks, and up to about 266–269 s, if ubuntu's
  measured saving per second of lane (103/270.5 and 130/348.0 s) holds
  for the 525.9 s of macOS's lane that overlap the other tasks.
- **S3.** The integration job is far off the pull request's critical
  path on both OSes, so any of (b), (d), (e) or (f) frees runner time,
  macOS's above all, without shortening a pull request.

#### ubuntu (`e1-release-guard-ubuntu-2`)

**Complete: fast class rejected again after the repeat, slow class
within noise.** The diagnostics show no cost in the slow class. In the
fast class the repeat names release-guard's rise again (245.0 → 268.6
s, +9.6%), so by the rule it is stated as a cost of at most about 24 s,
and the candidate's per-unit times are upper bounds. The probe figures
point to slower candidate runners instead: the arms' single-core
figures match, per unit of them the rise vanishes, and the repeat again
names tasks that finish before release-guard starts.

**Runs.** Base `eb91890a` (the merge of PR #341, the commit before the
`[skip ci]` bump to 1.24.0-pre.141), candidate `2546a4a6`, the
thin-LTO diagnostics commit (`138f6f90`, later `a6d485e6`) duplicated
onto the base unchanged: it touches only `tasks/test/integration.py`
(`-s`) and the release-guard test's cargo invocations (`--timings
--verbose`, stderr streamed, the reports' figures printed), none of
which depends on the release profile, so it applies cleanly and
measures the same things under `strip = true` alone. Job
`test-integration` on `ubuntu-latest`, restore-only, `--repetitions
10`, pushed from 14:17 UTC on 2026-12-25 to 13:13 UTC on 2026-12-26,
then the repeat with `--repetitions 15` at 14:07 and 14:45 UTC on
2026-12-26:

- baseline: runs 51798493221 (attempt 1, reps 1–10), 51849294360
  (attempt 3, reps 15–18), 51869748986 (attempt 4, reps 19–20),
  51872390660 (attempt 5, rep 21), 51951449280 (attempt 6, rep 22) and
  51952797404 (attempt 7, rep 23); the repeat: 51958793032 (attempt 8,
  reps 24–28) and 51963239081 (attempt 9, reps 29–31)
- candidate: runs 51798492921 (attempt 1, reps 1–10), 51849294380
  (attempt 3, reps 17–22) and 51869748630 (attempt 4, rep 23); the
  repeat: 51958792800 (attempt 5, reps 24–28) and 51963238524 (attempt
  6, rep 29)
- attempt 2 (baseline 51814576938, candidate 51814577268) was refused
  by the in-run gate while `main`'s run for PR #343 (51802913712) had
  macOS jobs queued; no repetition ran, and neither run counts

From attempt 4 the harness planned single-repetition attempts of the
arm a class lacked, until `ci-experiment:push` reported the target met
in the fast class. Attempt 6's push failed three times to reach
`origin` (exit 75), as SSH on port 22 timed out from the user's
network, and went through over SSH on port 443. The repeat's first
push timed out the same way and went through over port 443. Its first
attempt landed 2 fast repetitions in the baseline and 4 in the
candidate, so the harness planned a second (baseline reps 29–31,
candidate rep 29), after which the fast class held 15 per arm.

**Cache.** `tasks.shared.cache_pins test-integration` at the base gives
`c261ba7c…`, the prefix of `main`'s one saved ubuntu entry
`v0-rust-c261ba7c…-test-integration-Linux-x64-b1c81373-6f165db2`
(saved on 2026-12-24 at 15:11 UTC). The base's own `main` run
(51780245475) restored that entry with a full match and, as rust-cache
does on an exact hit, saved nothing. All 50 repetitions restored the
same entry with a full match, 4 CPUs each, and succeeded. One is left
out: baseline rep 25 (run 51958793032), whose single-core figure,
0.1101 s, lies past the slow class's 0.1087 s, for which
`measure:compare-ci` asks for recalibration.

**Speed classes** (PP-1063's ubuntu calibration, sha256 `f2f1c4db…`,
single-core part): fast baseline 15, candidate 15; slow baseline 11,
candidate 8. Both classes are judged.

| Class | Arm | Lane, median (min–max) | Job, median (min–max) |
|---|---|---|---|
| fast | baseline (15) | 245.0 s (225.2–282.7) | 326.0 s (303–374) |
| fast | candidate (15) | 268.6 s (218.2–302.8) | 347.0 s (300–381) |
| slow | baseline (11) | 341.9 s (323.5–369.1) | 420.0 s (404–444) |
| slow | candidate (8) | 335.0 s (303.9–360.1) | 410.5 s (382–436) |

**Perturbation check** (`measure:compare-ci --os ubuntu`, the task
figure and the job figure give the same per-class verdicts):

- **slow: within noise.** No regression; the candidate's lane is 7 s
  and its job 10 s below the baseline's.
- **fast: rejected, and rejected again by the repeat.** Over the first
  10 runs per arm it named 16 task times more than 5% above the
  baseline's, release-guard's among them (236.5 → 266.8 s, +13%), and
  `build:cli:dev` (+13%), `build:server:dev` (+14%) and
  `build:cli:fixture-size` (+8%), which finish before release-guard's
  first cargo invocation and which the candidate does not touch. Given
  the repeat (Requirement 1, 5 more fast repetitions per arm), the
  comparison over 15 per arm names 10: release-guard (245.0 → 268.6 s,
  +9.6%), `build:server:dev` (44.7 → 48.8 s, +9%),
  `build:cli:fixture-size` (35.9 → 38.3 s, +7%),
  `test:integration:conformance` (+22%), `research` (+16%),
  `eval-fixtures` (+16%), `skill-invocation` (+13%),
  `design-automation` (+11%), `deny` (+9%) and `tasks` (+8%);
  `build:cli:dev` drops out (96.6 → 100.9 s, +4.5%). The job's time
  (326.0 → 347.0 s) is not named, as its median stays below the
  baseline's maximum (374 s). The repeat's own 5 fast repetitions had
  release-guard medians of 258.4 s (baseline) and 282.4 s
  (candidate).
- **What the repeat means.** By the rule, release-guard's rise given
  again is a cost of the diagnostics: at most about 24 s (10%) of the
  lane in the fast class, none in the slow class, and the integration
  tasks named again would be a cost through contention. That reading
  cannot hold for `build:server:dev` and `build:cli:fixture-size`,
  which finish before the diagnostics run and are named again, so the
  probe figures were checked:
  - **Single-core** (the classifying part): the arms sit at the same
    place in the fast span (0.0474–0.083 s). Over the first 10 per arm
    the medians are 0.0701 s (baseline, 0.0513–0.0774) and 0.0699 s
    (candidate, 0.0543–0.0766), both 64% up the span; over 15, 0.0694
    s (0.0513–0.0774) and 0.0700 s (0.0543–0.0766), means 0.0654 and
    0.0676 s. The repeat's own 5 differ: baseline median 0.0598 s,
    candidate 0.0701 s. Per unit of single-core figure the rise
    vanishes: over 15 per arm, the job's median is 5187 and 5172 s per
    probe-second, release-guard's 3937 and 3848, `build:server:dev`'s
    683 and 686, `build:cli:dev`'s 1524 and 1457; only
    `build:cli:fixture-size` stays up (520 → 563, +8%). Over the first
    10 the rises shrank but stayed (job +8%, release-guard +9%).
  - **All-core**: the candidate's fast runners are 7% slower (median
    0.733 → 0.785 s over 15, and over the first 10), and all-core
    tracks the job better than single-core does (correlation over the
    30 fast runs 0.57 with the job and 0.46 with release-guard, against
    0.34 and 0.24 for single-core). Per unit of all-core figure the
    rises halve: release-guard +6%, job +5%, `build:server:dev` +10%,
    `build:cli:fixture-size` +4%, `build:cli:dev` −2%.
  - So the fast class's spread hides a runner-speed difference the
    single-core classifier does not separate, in the multi-core speed
    that the cargo builds use. The 24 s is an upper bound on the
    diagnostics' cost, and most likely mostly runner speed; the slow
    class, where the arms' runners match, shows none.
- `crates:` for release-guard is 0 in both arms of both classes: no
  third-party crate compiled, so not even the expected rise appeared.

**Diagnostics** (the first 17 candidate repetitions; per-unit times are
upper bounds on the baseline's, which the slow class's verdict
supports):

- **S1, where the time goes.** The lane takes 285.3 s at the median
  (234.6–360.1; fast 266.8, slow 335.1). `build-default` is 219.7 s
  (188.8–311.3; fast 205.9, slow 269.1), `build-test-loopback` 43.4 s
  (24.0–55.0), `check-guarded` 10.7 s (5.4–15.0), pytest's start-up
  4.8 s and the byte scan and stamp checks after the check 0.6 s
  (0.1–1.3). The two builds are 95% of the lane (93–97%); the scan is
  under 1%.
- **Warm or cold third-party crates.** Warm: no third-party crate
  compiled in any invocation of any repetition; cargo reports them all
  `Fresh`. `build-default` builds 506 units, 474 fresh and 32 dirty:
  the 25 workspace library crates the five binaries reach (one more
  than before PR #335), the `accelerator` build script (compiled and
  run) and the five binaries. `build-test-loopback` rebuilds 8, only
  for `test-loopback`; `check-guarded` re-checks 32 and reuses nothing
  the builds made. The same in all 17 repetitions.
- **The binary phase is now small.** Split where the last unit other
  than the five binaries finishes, the binary phase is 14.5 s of
  `build-default` (9.8–21.3, 4–8%) and 3.1 s of
  `build-test-loopback` (1.0–5.8). Each binary now takes 9–35 s,
  against 233–511 s with thin LTO. What remains is compiling the
  workspace crates rust-cache prunes before saving: 203.3 s of
  `build-default` (176.0–295.1; fast 191.7, slow 253.3), led in the
  first 10 repetitions by `research-adapters` on the longest chain,
  then `work-adapters`, the `accelerator` library, `vcs-adapters` and
  `linear-client`. Option
  (b)'s canary would avoid most of these, as it would build only the
  crates carrying the marker mechanism.
- **S3, the job.** Release-guard is not the integration job's last
  task on ubuntu: `test:integration:skill-invocation` ends a median
  13.5 s after it (from 13.3 s before it to 21.4 s after), so the
  job's end is set by the two together. The job, 303–444 s, is far
  off the pull request's critical path (macOS's unit tests, about
  1303–1342 s), so no saving on ubuntu shortens a pull request.
- **S2, runner cost.** On ubuntu, release-guard takes 245.0 s (fast)
  and 341.9 s (slow) of the job's 326.0 s and 420.0 s (baseline
  medians), 75–81%; the runner time a pull request would save without
  it is the job-time difference that
  `e1-release-guard-ubuntu-without-lane` measures, below: 103 s
  (fast) and 130 s (slow), as the other tasks share the runner with
  the lane.

#### ubuntu without the lane (`e1-release-guard-ubuntu-without-lane`)

**Complete: both classes accepted.** Without release-guard the
integration job takes 103 s less on ubuntu in the fast class (job
medians 342 → 239 s, −30%) and 130 s less in the slow class (427 →
297 s, −30%), so release-guard costs each pull-request run about
2 runner-minutes on ubuntu, well under its own 270–348 s (this
experiment's baseline medians), because the job's other tasks run
alongside it.

**Design.** Base `eb91890a`, the same as `e1-release-guard-ubuntu-2`, so
both arms restore the same `main` entry. Candidate `35cba6fe` ("Leave
release-guard out of test-integration (PP-1043 E1 without-lane
candidate)"), the base with the body of the `release_guard` invoke task
removed, so `test:integration` still lists the lane but it runs nothing
(about 1 s). The release path and the prerelease are untouched.
Removing the lane from `mise.toml`'s `test:integration` roll-up instead
would change `mise.toml`, which the mise cache key hashes, so the
candidate would restore a cold toolchain and its job time would not
compare; the candidate's rust-cache key matched the base's.

**Runs.** Job `test-integration` on `ubuntu-latest`, restore-only,
`--repetitions 5`, pushed at 13:23 and 13:45 UTC on 2026-12-26, then
topped up for the slow class at 15:00 (`--repetitions 10`), 15:27
(`--repetitions 13`) and 17:44 UTC (`--arm candidate --repetitions
17`):

- baseline: runs 51953929800 (attempt 1, reps 1–5), 51956412530
  (attempt 2, reps 6–7), 51964984038 (attempt 3, reps 8–12) and
  51968102467 (attempt 4, reps 13–16)
- candidate: runs 51953929812 (attempt 1, reps 1–5), 51956413199
  (attempt 2, reps 6–7), 51964984190 (attempt 3, reps 8–12),
  51968102841 (attempt 4, reps 13–16) and 51984519499 (attempt 5,
  reps 17–21)

The harness plans a top-up from the class nearest its target, so the
target was raised past the fast class's count to push 4–5 repetitions
per attempt until the slow class held 5 per arm. After attempt 4 the
slow class held 5 baseline and 4 candidate runs; the candidate-only
attempt 5 waited from 15:44 to 17:43 UTC while `main`'s runs had macOS
jobs queued or running (the dry runs reported the gate breached), and
was the day's 24th experiment run.

All 37 repetitions restored
`v0-rust-c261ba7c…-test-integration-Linux-x64-b1c81373-6f165db2` with a
full match, on 4 CPUs, and succeeded; none is left out.

**Speed classes**: fast baseline 11, candidate 14, judged; slow
baseline 5, candidate 7, judged.

| Class | Arm | Job, median (min–max) | Release-guard, median |
|---|---|---|---|
| fast | baseline (11) | 342.0 s (322–377) | 270.5 s (243.9–297.9) |
| fast | without the lane (14) | 239.0 s (216–263) | 1.1 s |
| slow | baseline (5) | 427.0 s (396–435) | 348.0 s (323.0–369.8) |
| slow | without the lane (7) | 297.0 s (277–315) | 1.5 s |

**Verdict** (`measure:compare-ci --os ubuntu --figure
'job:e1-release-guard-ubuntu-without-lane / ubuntu-latest'`): both
classes **accepted**, no regression. The first 5 fast runs per arm
gave 342 → 225 s (−117 s); with 11 and 14 the fast saving is 103 s.
The overall verdict prints "rejected" only through
the test-count guard: release-guard's lane runs 16 tests in the
baseline and none in the candidate, which is the change under test.

**What the lane costs.**

- **S2, runner cost.** The job's duration is the runner time a pull
  request spends on it. Without the lane the job is 103 s shorter in
  the fast class and 130 s shorter in the slow class: about 2
  runner-minutes per pull-request run on ubuntu, 30% of the job.
  Options (e) and (f) would save that on ubuntu; option (d) would
  move it into a job of its own, which would pay that job's own
  set-up and run the lane free of the other tasks' contention, likely
  in less than its present 270–348 s.
- **Contention.** Release-guard's builds slow every other integration
  task: without it, `build:cli:dev` falls from 102.6 to 51.1 s,
  `test:integration:skill-invocation` from 172.6 to 116.2 s,
  `test:integration:tasks` from 230.7 to 168.1 s and
  `test:integration:conformance` from 142.8 to 94.8 s (fast-class
  medians), by a quarter to a half, and by similar shares in the slow
  class (`build:cli:dev` 125.6 → 77.3 s, `test:integration:tasks`
  277.1 → 187.0 s). So the lane's 270–348 s on the runner cost the job
  only 103–130 s, and option (b)'s smaller build would return part of
  the same saving.
- **S3.** Without the lane the job is about 239–297 s, against the pull
  request's critical path of about 1303–1342 s (macOS's unit tests), so
  the ubuntu saving frees runner time but does not shorten a pull
  request.

#### macOS, 3-CPU (`e1-release-guard-macos-6`)

**Complete for the figures: 8 landed repetitions per arm, judged
rejected on runner speed, not on the candidate.** Release-guard takes
a median 594.9 s of a 690.5 s `test-integration` job on 3-CPU macOS,
85–86% of it, and sets the job's end. No arm without the lane was run
on macOS, so what removing it would save there is estimated, not
measured.

**Runs.** Base `5f328b7c` (the merge of PR #345, after PR #344), so
the base carries both flake fixes, PP-1073's and PP-1074's; PP-1073's
held, but PP-1074's did not fully fix the daemon flake (see "How it
stopped"); candidate `45edb72c`, E1's diagnostics commit `374235c1` duplicated
onto the base unchanged. Job `test-integration` on `macos-latest`,
restore-only, `--timeout-minutes 60 --repetitions 10`, paired
single-repetition attempts from 00:09 UTC on 2026-12-27, after the
day's 24-run limit held it back from 21:32 UTC on 2026-12-26:

- baseline: 52029466788 (rep 1), 52032947494 (rep 3), 52034956496
  (rep 4), 52036464617 (rep 5), 52038980003 (rep 6), 52041477598
  (rep 7), 52045077862 (rep 9) and 52047322399 (rep 10); 52048879165
  (rep 11) failed
- candidate: 52029466891 (rep 1), 52031118281 (rep 2), 52032946807
  (rep 3), 52034956585 (rep 4), 52036466584 (rep 5), 52038980149
  (rep 6), 52045077787 (rep 9) and 52047322089 (rep 10)
- not landed, cancelled by GitHub after 15 minutes with no hosted macOS
  runner acquired: 52031118137 and 52043298172 (baseline 2 and 8),
  52041477180, 52043297136 and 52048879299 (candidate 7, 8 and 11, the
  last cancelled while baseline 11 failed)

Every landed repetition had 3 CPUs and restored `main`'s
`…-test-integration-Darwin-arm64-e4753c4d-6f165db2` with a full match.

**How it stopped.** Baseline rep 11 failed
`test:integration:design-automation`: "links names the current page
and resolves same-origin paths" (`daemon-runtime.test.js:149`) and
"navigate then snapshot returns the page as an ARIA snapshot"
(`test-run.js:158`) each timed out at 30 s. It is the base's own code,
the same daemon and the same two test files as `-3`'s (`test-run.js`)
and `-5`'s (`daemon-runtime.test.js`) `socket hang up`: the daemon
flake recurs after PR #345, now as a timeout, so PP-1074's fix did not
fully fix it (follow-up `draft-adaz61`, promoted to PP-1080 on
2026-12-27). The
experiment stopped there; the 8 landed repetitions per arm before it
meet the 5 the rule needs.

**Verdict** (`measure:compare-ci --os macos --cpus 3`, one
uncalibrated class, baseline 8 and candidate 8): **rejected** on both
the release-guard task figure and the job figure, through 10 task
times more than 5% above the baseline's: `build:cli:dev` (179.4 →
202.2 s), `build:cli:fixture-size` (+8%) and eight integration tasks
(+8 to +29%), none of which the candidate changes. Release-guard
itself is not named (594.9 → 604.5 s, +1.6%), nor is the job (690.5 →
704.0 s, +2.0%). The rejection is runner speed: the candidate's
single-core probe median is 20% slower (0.1215 → 0.1452 s), and per
unit of it release-guard and the job fall (4572 → 4439 and 5266 → 5116
s per probe-second, medians). No `crates:` rise: no third-party crate
compiled in either arm. So the diagnostics show no measurable cost on
the lane or the job.

**Diagnostics** (the 8 candidate repetitions; per-unit times are upper
bounds on the baseline's):

- **S1, where the time goes.** The two release builds are 97% of the
  lane (96–98%): `build-default` median 561.6 s (489.0–697.2),
  `build-test-loopback` 28.5 s (22.0–34.7), `check-guarded` 8.7 s
  (6.8–11.0), pytest's start-up about 7–14 s and the checks after the
  last build 0.3–4.3 s.
- **Warm or cold third-party crates.** Warm: `build-default` 486 fresh
  and 32 dirty units, `build-test-loopback` 8 dirty, `check-guarded`
  32 dirty, in every repetition; no third-party unit compiled in any
  invocation, so the falsifier did not occur.
- **The binary phase stays small.** Split where the last unit other
  than the five binaries finishes, it is 11.4–26.1 s of
  `build-default` (median 13.1 s, 2–4%) and 1.4–2.9 s of
  `build-test-loopback`. The rest is workspace crates:
  `research-adapters` (287–392 s) and `work-adapters` (286–369 s) end
  the longest chains, with the `accelerator` library (247–314 s) and
  `vcs-adapters` (134–231 s). Option (b)'s canary would avoid most of
  them, as on ubuntu.
- **S3, the job.** Release-guard sets the end of the job on macOS: it
  finishes 54–84 s (median 69 s) after the last other integration task
  (`test:integration:tasks`, `conformance` or `research`), and the job
  runs a median 92 s past the lane's own time. The job, 472–788 s, is
  far off the pull request's critical path (macOS's unit tests, about
  1303–1342 s), so no saving here shortens a pull request.
- **S2, runner cost.** Over the 8 baseline repetitions release-guard
  takes a median 594.9 s (397.2–671.5), about 9.9 minutes, of a
  `test-integration` job of median 690.5 s (472–788), about 11.5
  minutes; per repetition 83–89% of the job, median 85.1% (86.2% as a
  ratio of the medians). Over all 16 landed repetitions: 602.3 s,
  690.5 s and 86.0%. That confirms `-3` to `-5`'s provisional 616.9 s
  of a 706 s job (87%), about 22 s and 2 points lower, within the
  runner spread.

**What removing the lane would save on macOS** (estimates; no macOS
arm without the lane was run): at least the median 69 s by which
release-guard outlasts the other integration tasks, plus the
contention its builds put on them, which on ubuntu made the measured
saving 103–130 s against no overrun (another task ended a median
13.5 s after the lane). Scaling ubuntu's saving per second of lane
(38.1% fast, 37.4% slow) to the 525.9 s of macOS's lane before its
69 s tail gives an upper end of about 266–269 s, a derived figure.
Options (e) and (f) would
save that macOS runner time on every pull-request run; option (d)
would move the lane into a macOS job of its own, paying that job's
set-up and a second macOS runner against the macOS budget; option (b)
would keep the guard and drop most of the 561.6 s `build-default`.

#### macOS, 3-CPU, ruled out (`e1-release-guard-macos-3`, `-4`, `-5`)

**Ruled out by flakes: 3 baseline and 2 candidate repetitions landed
across three slugs, against the 5 per arm the comparison needs.** Each
slug was ruled out by a single failure outside the candidate's code:
the design-automation daemon's `socket hang up` (`-3`, `-5`) and the
macOS dev build's "cannot execute binary file" (`-4`). PRs #344 and
#345 (PP-1073, PP-1074) addressed them, after which
`e1-release-guard-macos-6` re-ran the experiment. The build-script
race has not recurred; the daemon flake came back in `-6` as 30 s
timeouts. macOS 3-CPU runners
are not calibrated, so every comparison is of one class of unmeasured
speed.

**Runs.** Base `728947bf` (the merge of PR #343), candidate `374235c1`,
E1's diagnostics commit on the base: `--timings --verbose` on
release-guard's own cargo builds, which use their own target directory
(`_RELEASE_GUARD_TARGET_DIR`), and `-s` on its pytest call. Job
`test-integration` on `macos-latest`, restore-only, paired
single-repetition attempts with `--repetitions 10`. Every repetition
had 3 CPUs and restored `main`'s
`…-test-integration-Darwin-arm64-e4753c4d-6f165db2` with a full match.

| Slug | Arm | Run | Outcome | Probe all-core / single-core | Release-guard | Job |
|---|---|---|---|---|---|---|
| macos-3 | baseline | 51865709125 | landed | 0.8617 / 0.1340 | 574.52 s | 665 s |
| macos-3 | candidate | 51865709809 | landed | 0.9162 / 0.1507 | 709.57 s | 828 s |
| macos-3 | baseline | 51867993845 | landed | 0.8256 / 0.1185 | 638.58 s | 744 s |
| macos-3 | candidate | 51867993066 | failed: design-automation, "navigate then snapshot returns the page as an ARIA snapshot", `socket hang up` | 0.8746 / 0.1651 | – | 434 s |
| macos-4 | baseline | 51871102766 | landed | 0.7410 / 0.1303 | 616.91 s | 706 s |
| macos-4 | candidate | 51871102351 | failed: `build:server:dev`, `accelerator-visualiser` build script "cannot execute binary file" in `cli/target/debug` | 0.7234 / 0.1170 | – | 258 s |
| macos-5 | baseline | 51947104194 | failed: design-automation, "a header declared without a location warns and strips", `socket hang up` | 0.6136 / 0.0971 | – | 337 s |
| macos-5 | candidate | 51947104080 | landed | 0.7725 / 0.0961 | 514.63 s | 597 s |

**Verdicts.** `measure:compare-ci --os macos --cpus 3` over
`e1-release-guard-macos-5`'s runs gives "too few runs (uncalibrated)"
on both `task:e1-release-guard-macos-5 /
macos-latest/test:integration:release-guard` and `job:…`; the harness
keys figures by slug, so the three slugs' landed runs cannot be pooled
into one comparison. Read informally, the landed release-guard times
are baseline 574.5–638.6 s (median 616.9) and candidate 514.6 and
709.6 s, so the diagnostics show no consistent cost, but the rule has
not judged it.

**Diagnostics** (the 2 landed candidate repetitions, 51865709809 and
51947104080; per-unit times are upper bounds on the baseline's):

- **S1, where the time goes.** The lane takes 709.6 and 514.6 s:
  `build-default` 665.2 and 477.5 s, `build-test-loopback` 28.5 and
  23.1 s, `check-guarded` 7.7 and 8.4 s, pytest's start-up about 8–9 s
  and the byte scan and stamp checks after the check 0.6–0.7 s. The two
  builds are 97–98% of the lane.
- **Warm or cold third-party crates.** Warm: no third-party crate
  compiled; `build-default` 486 fresh and 32 dirty (the 25 workspace
  library crates the binaries reach, the `accelerator` build script and
  the five binaries); `build-test-loopback` 510 fresh and 8 dirty, all
  for `test-loopback`; `check-guarded` 486 fresh and 32 dirty, reusing
  nothing the builds made. The falsifier did not occur.
- **The binary phase is small, as on ubuntu.** Split where the last unit
  other than the five binaries finishes, the binary phase is 14.0 and
  11.8 s of `build-default` (2–3%) and 2.5 and 2.3 s of
  `build-test-loopback`; each binary takes 2–19 s, against 233–861 s
  with thin LTO. What remains is compiling the workspace crates: 651.2
  and 465.7 s of `build-default`, led by `research-adapters` (371 and
  283 s, ending at 649 and 466 s, on the longest chain),
  `work-adapters` (353 and 269 s), the `accelerator` library (307 and
  258 s) and `vcs-adapters` (207 and 136 s).
- **S3, the job.** On macOS release-guard is still the integration
  job's last task: the last other one, `test:integration:conformance`,
  ends 68 and 53 s before it. The job, 597–828 s in the landed
  repetitions, is far off the pull request's critical path (macOS's
  unit tests, about 1303–1342 s), so removing or shrinking the lane
  would free runner time without shortening the pull request.
- **S2, runner cost.** On 3-CPU macOS, release-guard is 574.5–638.6 s
  (median 616.9 s, about 10.3 minutes) of runner time per pull-request
  run, over the three landed baseline repetitions, within a job of
  665–744 s (median 706 s, about 11.8 minutes, 12–13 billed minutes):
  about 87% of the job. These experiments' own macOS jobs used about
  76 minutes of execution (80 billed minutes) across the eight
  repetitions.

**Follow-ups.** Two flakes each failed a repetition outside the code
under test. PRs #344 and #345 addressed them: PP-1073's fix held, but
PP-1074's did not fully fix the daemon flake, which recurred in
`e1-release-guard-macos-6` as 30 s timeouts:

- The design-automation daemon (`test:integration:design-automation`)
  on macOS: `socket hang up` (`ECONNRESET`) in "navigate then snapshot
  returns the page as an ARIA snapshot" (`test-run.js:158`; candidate,
  51867993066) and in "a header declared without a location warns and
  strips" (`daemon-runtime.test.js:601`; baseline, 51947104194), so
  the base has it too; both files are under
  `skills/design/inventory-design/scripts/playwright/`. PP-1074
  addressed it. After PP-1074, "links names the current page and
  resolves same-origin paths" (`daemon-runtime.test.js:149`) and
  "navigate then snapshot" timed out at 30 s (baseline, 52048879165);
  that recurrence is followed up in `draft-adaz61` (promoted to PP-1080
  on 2026-12-27)
  (`meta/work/PP-1080-stop-the-design-automation-daemon-tests-timing-out-on-macos.md`).
- The macOS dev build: `build:server:dev` failing to run
  `accelerator-visualiser`'s build script ("cannot execute binary
  file") under `cli/target/debug` (51871102351), most likely a race
  between concurrent dev builds, as in PP-1047. The baseline has not
  been seen to fail this way. PP-1073 addressed it, and it has not
  recurred.

### Thin LTO, before PR #335 (history)

These runs measured release builds with `lto = "thin"`, which PR #335
removed, so their times no longer size PP-1022's options. What still
holds is method: ubuntu's runners fell into two speed modes, and the
arms' unequal draw of them made a false slowdown the decision rule
could not tell from a real one. PP-1063 built its speed classes on that
finding, and the post-#335 experiments are judged within them.

The macOS repetitions were taken up again on 2026-12-24 and 2026-12-25
as `e1-release-guard-macos-2`, on base `6b5ce800` (the merge of
PR #333, before PR #335): baseline 4 and candidate 3 repetitions landed
before PR #335 made them moot, too few to compare, so no perturbation
comparison was made. Five of its 3-CPU repetitions served PP-1063's
macOS probe check, recorded in the ledger under "Runner speed probe
checks".

#### ubuntu

**Runs.** Slug `e1-release-guard-ubuntu`, base `7b7fb0f6` (the merge of
PR #322), candidate `138f6f90` ("Make release-guard's cargo invocations
visible in the job log"), job `test-integration` on `ubuntu-latest`, 4
logical CPUs in every repetition, restore-only:

- baseline: run 50932548156 (attempt 1, reps 1–5), run 50955231981
  (attempt 2, reps 6–10, the repeat's top-up)
- candidate: run 50932548267 (attempt 1, reps 1–5), run 50955231667
  (attempt 2, reps 6–10)

All 20 repetitions succeeded and restored the same `main` entry,
`v0-rust-9c762c5e…-test-integration-Linux-x64-b1c81373-6c8ce6eb`, with a
full match, so no run is left out and each arm has 10 values of every
figure.

**Perturbation check.** `measure:compare-ci --os ubuntu --figure
'task:e1-release-guard-ubuntu / ubuntu-latest/test:integration:release-guard'`
over runs 50932548156 and 50932548267 gave **rejected**: the figure under
test rose from a median of 899.96 s to 1078.19 s, and 15 other task
figures rose by more than 5%, with no failing task and nothing not
judged. Given the repeat (5 more repetitions per arm), the comparison
over all four runs gave **rejected** again, naming the same 16 task
figures and nothing else:

| Figure | Baseline median (min–max) | Candidate median (min–max) |
|---|---|---|
| `test:integration:release-guard` | 885.12 s (766.34–1113.18) | 1095.72 s (825.44–1149.29) |
| job `test-integration` (not named) | 959 s (825–1167) | 1153 s (898–1211) |
| `build:cli:fixture-size` | 185.64 s | 221.66 s |
| `build:cli:dev` | 119.58 s | 146.76 s |
| `build:server:dev` | 50.12 s | 57.59 s |
| `test:integration:skill-invocation` | 213.77 s | 259.59 s |
| `test:integration:conformance` | 170.95 s | 217.03 s |

The rest are `deps:install:cargo-sources`, and the `deny`,
`design-automation`, `dev`, `entrypoint`, `eval-fixtures`, `hooks`,
`research`, `tasks` and `visualiser` integration tasks, each 8–27% up.
`crates:…/test:integration:release-guard` did not rise: the candidate's
log shows the task compiling no third-party crate, so its count is 0 in
both arms. The job's time was not named as a regression.

Read as the Perturbation check requires, the release-guard regression
and the other tasks' regressions came back in the repeat, so they are
stated as costs of the diagnostics, and the candidate's per-unit times
below are upper bounds on the baseline's. What the runs also show,
which the decision rule does not see: ubuntu's runners fell into two
speed modes, and every task moved with the mode, including
`build:server:dev`, which builds a different workspace and finishes
within the first 160 s of the lane. Release-guard took 766–915 s in the fast mode and
1078–1149 s in the slow one, with nothing between. The baseline drew 6
fast repetitions and 4 slow, the candidate 3 fast and 7 slow; within
each mode the arms' medians agree (fast: baseline 835.5 s, candidate
832.2 s; slow: baseline 1096.2 s, candidate 1106.9 s). The regression is
therefore most likely the arms' different draw of runners, not the
diagnostics, but the rule cannot separate the two, and the job log
names no CPU model with which to stratify by runner.

**Q1, which units rebuild** (every candidate repetition alike):

- `build-default` (no features): 505 units, 474 fresh, 31 dirty. The
  31 are the 24 workspace library crates the five binaries reach, the
  `accelerator` build script (compile and run) and the five binaries.
  No third-party crate compiles; cargo reports all 360 third-party
  crates `Fresh`.
- `build-test-loopback`: 505 units, 497 fresh, 8 dirty, all only
  because the build adds `test-loopback`: the `accelerator` library,
  its build script (compile and run) and the five binaries. The other
  23 workspace crates are reused from the first build.
- `check-guarded` (`cargo check --release --keep-going`, debug
  assertions off): 505 units, 474 fresh, 31 dirty. It reuses nothing
  the builds produced: it re-checks the 24 workspace crates, the build
  script and the five binaries, whose check stops at the
  `compile_error!`. Its third-party metadata comes fresh from the
  restored cache. It takes 3.8–6.0 s.

**Q2, whether `target/release-guard` restores warm.** Yes, for what
rust-cache keeps. Every repetition's restore was a full match for
`test-integration`'s key, and the release graph's third-party half
(360 crates, under debug assertions on and off) came back fresh. The
workspace crates did not, as rust-cache prunes them before saving, so a
warm run does not only relink, as PP-747 intended: it recompiles the 24
workspace crates (the first 106–161 s of `build-default`) before the
five binaries' LTO builds.

**Q3, the LTO share.** Split where the last unit other than the five
binaries finishes:

| Invocation | Elapsed, median (min–max) | Before the split | Binary phase | Binary share |
|---|---|---|---|---|
| `build-default` | 684.0 s (506.9–726.7) | 142.1 s (106.3–161.0) | 540.0 s (400.5–565.7) | 78–80% |
| `build-test-loopback` | 398.0 s (310.7–418.7) | 16.4 s (12.4–17.5) | 381.6 s (298.3–401.9) | 96% |

Stable `--timings` reports each binary as one span, so the binary phase
stands for the binaries' codegen, thin LTO and link together; the runs
give no finer split without changing the build. Each of the four
binaries that start together takes 343–511 s in `build-default` and
233–330 s in `build-test-loopback`; the fifth (`accelerator-jira`, or
in some `build-test-loopback` runs `accelerator-research`) waits for a
free job slot (4 jobs on 4 CPUs) and adds 70–100 s at the end.

**Q4, the lane's whole time.** Pytest's start-up before the first build
takes 3.5–6.1 s, the two builds and the check follow with gaps under
2 s, and the byte scan and the stamp checks after the check take
0.4–0.8 s. `build-default` + `build-test-loopback` + check account for
over 99% of the task's `Finished in` time (median 684.0 + 398.0 + 5.5 s
of 1095.7 s). The last other integration task
(`test:integration:skill-invocation` in every repetition) ends 274–438 s
after the lane starts, inside `build-default`; `build-test-loopback`
always runs alone. Estimate of the contention's cost: the four parallel
binaries take a median of 473 s in `build-default`, while sharing the
runner for part of it, against 305 s for the same binaries in
`build-test-loopback`, alone; scaling the lane's progress while
contended to its progress alone gives a loss of 170–280 s (median
246 s) per repetition, about 22% of the lane.

**Falsifier.** No third-party unit compiled in either build, so none of
either build's elapsed time went to third-party units: the hypothesis
(the two LTO release builds themselves, not a cold cache, set the
lane's time) stands on ubuntu.

#### macOS (3-CPU)

**Incomplete: 1 baseline and 2 candidate repetitions have landed, not
the 5 per arm the comparison needs.** Slug `e1-release-guard-macos`, the
same base and candidate as ubuntu, alternating single-repetition
attempts on `macos-latest`. Every repetition that ran had 3 CPUs and
restored `main`'s entry
`v0-rust-9c762c5e…-test-integration-Darwin-arm64-e4753c4d-6c8ce6eb`
with a full match (still `main`'s newest entry for the job after `main`
moved to `ab1bde24` on 22 December).

| Arm | Attempt (run) | Outcome | Lane | Job |
|---|---|---|---|---|
| baseline | 1 (50941781142) | landed | 1554.61 s | 1654 s |
| candidate | 1 (51019499274) | refused by the gate: real macOS jobs running | – | – |
| candidate | 2 (51106342399) | landed | 1706.27 s | 1821 s |
| baseline | 2 (51114887796) | refused by the gate: real macOS jobs running | – | – |
| baseline | 3–7 (51145425368, 51153087570, 51160330197, 51167260402, 51204712292) | not run: no hosted macOS runner took the job in 15 minutes | – | – |
| candidate | 3–5 (51149569193, 51156675625, 51163841190) | not run, as above | – | – |
| candidate | 6 (51170868779) | landed | 1272.31 s | 1358 s |

From 19:10 UTC on 22 December, eight of the nine repetitions pushed were
cancelled by GitHub with "The job was not acquired by Runner of type
hosted even after multiple attempts", under a notice that macOS arm64
runners face capacity constraints. `ci-experiment:push` counts each of
those as a landed repetition (see "Changes to PP-1022's premise, and any
early stop"), so it reports 6 baseline and 5 candidate repetitions where
1 and 2 ran. No perturbation comparison is possible yet.

What the two candidate repetitions show (the per-unit times are upper
bounds, as on ubuntu):

- **Q1.** As on ubuntu, with 368 third-party crates: `build-default` 486
  fresh and 31 dirty (24 workspace crates, the `accelerator` build
  script compiled and run, the five binaries), no third-party crate
  compiled; `build-test-loopback` 509 fresh and 8 dirty, all because of
  `test-loopback`; `check-guarded` 486 fresh and 31 dirty, reusing
  nothing the builds made, in 5.8–11.4 s.
- **Q2.** Warm for third-party crates (full match, all fresh); the 24
  workspace crates recompile, taking the first 245–254 s of
  `build-default`.
- **Q3.** `build-default` 890.7 and 1106.2 s, of which the binary phase
  is 636.8 and 861.3 s (71% and 78%); `build-test-loopback` 370.5 and
  582.4 s, binary phase 358.5 and 562.7 s (97%). With 3 job slots, three
  binaries build together and the other two follow.
- **Q4.** Pytest's start-up 9.5–10.8 s, the check 5.6–11.0 s, the byte
  scan and stamp checks 0.2–0.3 s; the two builds are 98–99% of the
  lane. The last other integration task (`test:integration:research`)
  ends 546–591 s after the lane starts, while `build-default`'s
  binaries are building; `build-test-loopback` runs alone. The three
  parallel binaries take a median of 532 and 660 s in `build-default`
  against 214 and 328 s in `build-test-loopback`, so contention costs
  far more than on ubuntu: the Q4 estimate is about 510 s per
  repetition, about a third of the lane, from two repetitions only.
- **Falsifier.** Not met: no third-party unit compiled.

The research's 1448–1965 s for the lane on 3-CPU macOS brackets the
baseline's 1554.61 s and one candidate's 1706.27 s; the other
candidate's 1272.31 s is below it.

#### macOS (5-CPU, bonus)

No repetition ran on a 5-CPU runner.

#### PP-1022's options (a)–(d)

All four are estimates from the timings, labelled as such. ubuntu's
rest on 10 repetitions per arm; macOS's on 2 candidate repetitions, and
are provisional until its arms are complete.

**ubuntu.**

- **(a) Make the lane visible.** Measured cost, as the decision rule
  reads it: release-guard +210.6 s at the median (+24%), and every other
  task 8–27% up, all given again in the repeat; the job's +194 s was not
  named. The within-mode comparison above puts the diagnostics' own cost
  near zero (−3 s and +11 s), so the rule's cost is most likely the
  runner draw. The diagnostics changed no unit cargo built and broke no
  test. Fit to keep: streaming cargo's stderr (the `Compiling`/`Fresh`
  lines) and the `--timings` summary lines are; the full per-unit,
  concurrency and CPU dumps add about 520 KB of log per repetition and
  are only worth keeping while the lane is being redesigned. Keeping
  any of them on `main` would need its own comparison, on runners of
  one speed mode, before the rule could call it free.
- **(b) A minimal canary crate plus per-package `cargo check --release`.**
  It replaces the two builds of the five seamed binaries, which are over
  99% of the lane: 684.0 s + 398.0 s at the candidate's median, about
  875 s at the baseline's lane median. Assuming the canary reuses the
  restored third-party graph (as the five binaries do) and builds only
  the crates carrying the marker mechanism, its two builds and the
  per-package checks (the guarded check takes 3.8–6.0 s today) should
  come to tens of seconds, so (b) would remove about 800–1050 s from the
  lane. The job would then end with its last other task, which ends
  274–438 s after the lane starts, so `test-integration` would shorten
  by roughly 500–700 s. What (b) gives up is checking the shipped
  binaries themselves, which is PP-1022's call.
- **(c) One release target dir shared with `fixture-size`.** About 0 s
  as things stand. `fixture-size` builds the two `vcs-adapters` fixture
  binaries in `cli/target/release` without debug assertions, while
  release-guard builds with `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true`,
  which changes every unit's hash, third-party ones included, so a
  shared directory would hold two graphs, not one. Even with the flags
  aligned, the only units the two share are the `kernel`, `vcs` and
  `vcs-adapters` libraries (`fixture-size` compiles only those three;
  the rest of its time is its own binaries' LTO), which take 49–76 s of
  unit time in `build-default`, off its longest chain, and none of the
  binary phase, so the saving would be at most tens of seconds.
- **(d) Its own job, in parallel.** It removes the contention estimated
  in Q4, 170–280 s (median 246 s) of the lane, and adds a job's set-up,
  about 40–45 s (checkout, mise, the cache restore and zsh). With the
  baseline's lane median of 885 s, the release-guard job would take
  about 680–760 s, and `test-integration` without it would end when its
  last other task does, so the pull request's critical path would
  shorten by roughly 200–280 s, at the price of one more ubuntu job per
  run.

**macOS (3-CPU), provisional.**

- **(a)** Cost not measured: the arms have too few repetitions to
  compare. The diagnostics changed no unit and broke no test here
  either.
- **(b)** The two builds are 98–99% of the lane (1261–1689 s in the two
  candidate repetitions), so (b) would remove most of the lane, about
  1200–1650 s, on the same assumptions as ubuntu; `test-integration`
  would then end with its last other task, 546–591 s after the lane
  starts.
- **(c)** About 0 s, for the same reasons as ubuntu: `fixture-size`
  compiles only `kernel`, `vcs` and `vcs-adapters` and builds under
  other debug-assertion settings.
- **(d)** Removes the contention, estimated at about 510 s of the lane,
  for one more macOS job per run, which counts against the macOS
  budget that already limits real CI. Of the four, (d) gains most on
  macOS relative to the lane, but (b) still removes more.

#### Changes to PP-1022's premise, and any early stop

- The restore is warm for third-party crates on ubuntu, as PP-1022
  assumes, so cache work (PP-1017) need not be part of its design. A
  warm run is not only a relink, though: the 24 workspace crates
  rust-cache prunes are recompiled every time (106–161 s of
  `build-default`), and the binary phase, which no cache can remove for
  a changed workspace, is 78–96% of each build. Only (b), which stops
  building the five binaries, removes most of the lane.
- Option (c)'s premise, that release-guard and `fixture-size` build one
  release graph twice, does not hold: they build different binaries
  under different debug-assertion settings.
- The ubuntu runner pool runs at two speeds about 25% apart. Any
  PP-1022 comparison of 5–10 repetitions per arm can be decided by
  which arm draws more slow runners, as E1's perturbation check was.
- The same holds on 3-CPU macOS so far: warm for third-party crates,
  the workspace crates recompiled, the binary phase 71–97% of each
  build.
- The diagnostics reached the log without changing what the lane
  builds, so there is no early stop for that reason. macOS is paused,
  not finished: its arms hold 1 and 2 landed repetitions. Two things
  hold it up. GitHub's hosted macOS arm64 runners did not take eight of
  the last nine repetitions pushed. And `ci-experiment:push` counts a
  repetition as landed once its attempt's gate passed, whatever became
  of the repetition job (`RunTracker` classifies a completed run whose
  gate succeeded as `GATE_PASSED`, and `standing_of` reads that as
  `LANDED`), so its target of 5 per arm was met with none of the
  cancelled repetitions having run. That is a harness defect, for
  PP-1015 or a new item; until it is fixed, completing macOS means
  raising `--repetitions` by hand past the harness's own count. ubuntu's
  findings go to PP-1022 now, as the Time-box allows.

## Open Questions

- None.

## Dependencies

**Since then (2026-12-27).** Every blocker below has merged, Phase 9
has run and PP-1015 is done; the list is kept as written at the time.

- Blocked by: PP-1020 (the CI timing tool, PR #319) and PP-1015 (the
  experiment harness and ledger, PR #316), both merged. Phase 9 also
  waits on CI being quiet enough for the in-run budget to admit it, and
  on the confirming prerelease after PR #301, which the `prerelease` job
  of any `main` push produces. Prereleases have published since PR #301
  merged (v1.24.0-pre.135 on 21 December); before step 1 the agent
  confirms in the epic that one followed the secrets' deletion, and
  records it there if the epic still shows it outstanding.
- Blocks: PP-1022, and PP-1015's move to done, which waits on Phase 9
  steps 8 and 10 here.
- Builds on: PP-1045 (merged), whose CPU-count report Phase 9 step 3
  checks and the `--cpus 3` stratum relies on.
- Preconditions outside the tracker:
  - the user's decision to raise the organisation's Actions budget, needed
    before about 22 December, when the epic expects it to run out and the
    cache to become read-only. If that happens, E1 pauses, as the epic's
    stopping rules require, because `main`'s entries could then no longer
    follow the base commit. Repetitions that landed before the pause keep
    counting if later ones restore the same `main` entry; otherwise the
    Records rule above applies
  - the GitHub token the epic names, with which the agent pushes
    experiment branches and reads runs
- Related: PP-1016 and PP-1028, either of which may inherit Phase 9
  step 10; PP-1039 (the cargo cache fix, merged), whose keys decide what a
  restore brings back; PP-1017 (cache tidy-up), which Phase 9 step 10
  waits on, and which a cold restore would make part of PP-1022's design.

## Assumptions

- A pull request's first push restores `main`'s entries, as an experiment
  does, so E1's restore is the case most pull requests see. Until PP-1017
  stops pull requests saving, a later push of the same pull request may
  restore its own entry instead; E1 does not measure that case.
- Making cargo's output visible and adding `--timings` does not change
  which units cargo builds. The perturbation check tests their effect on
  time.
- `measure:compare-ci` groups experiment repetitions, as `tasks/README.md`
  describes: every `<slug> / <arm> / <os> / rep <n>` job is one value, in
  its arm, of the figures of `<slug> / <os>`, whichever run it landed in,
  so 5 repetitions in one run are 5 values and a top-up's repetitions add
  to its arm, and landed repetitions count toward the rule's 5 per arm.
  Gate jobs give no figure. A run given as one arm that holds the other
  arm's repetitions is refused, and two slugs or two OSes are never
  pooled. The A/A comparison is the first live use of this grouping.

## Technical Notes

- The candidate's diagnostics belong in the release-guard test's cargo
  invocations, for example by streaming cargo's stderr to the task's
  output rather than capturing it, and in `main.yml` only if a step is
  needed to keep the `--timings` reports. The harness's guard decides
  whether an artefact upload is admitted; if not, the figures are written
  to the log.
- Stable cargo's `--timings` writes an HTML report under
  `target/release-guard/cargo-timings/`; each invocation overwrites
  `cargo-timing.html` but also keeps a timestamped copy.
- `test-integration` holds `actions: write` on `main` so that the cargo
  cache guard can delete a stale entry. The harness's generator strips it
  (`narrow_permissions` gives the job under test `contents: read` and the
  workflow `permissions: {}`), and the push guard would refuse a workflow
  that kept it. Off `main` the cargo cache guard only warns, never
  deletes, and the experiment's caches are restore-only, so E1 loses
  nothing by running without it.
- Expected cost per OS slug: 10 `test-integration` repetitions. On 3-CPU
  macOS at about 30 minutes each that is about 5 macOS job-hours, so the
  macOS runs span at least two UTC days under the 4-hour daily limit.
  Each repeat adds 10 more, about 5 macOS job-hours and at least one more
  UTC day; with a dozen tasks judged at a 5% rise, at least one repeat
  per slug is likely, so plan on about 20 repetitions per slug.

## Drafting Notes

- The baseline arm is `main` unchanged and the candidate adds only
  diagnostics, so the baseline measures exactly what pull requests pay
  and the perturbation check shows whether the diagnostics cost anything.
  Adding diagnostics to both arms would leave no unperturbed reference.
- One slug per OS, so ubuntu's paired runs are not held back by the macOS
  alternation.
- Read "the A/A decision gates E1" as gating E1's recorded comparisons,
  not its runs, since E1's per-unit figures do not depend on the decision
  rule.
- The findings live on this item, linked from the ledger entries and from
  PP-1022, since the ledger's template has no field for per-unit findings.
- Set the time-box at three working days of agent effort; the epic gave
  none.
- Added PP-1039 and PP-1017 as related, for the reasons under
  Dependencies.
- PR #316 proposed a handover line on this item recording the A/A duty;
  Requirement 1 carries that duty in full instead.
- Phase 9 stays in this item, not a separate one, because PP-1015's plan
  hands it to the agent running E1 and E1 cannot start without it; it
  has its own exit, PP-1015's move to done, and at most a day of the
  time-box.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (E1 under "Measurement and experiment approach", [3] in the ranked
  list, and release-guard in the integration job and the cache analysis)
- Harness plan: `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
  (Phase 9)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Related: PP-1015, PP-1020, PP-1022, PP-1039, PP-1017, PP-747
- `tests/integration/release_guard/test_release_guard.py`,
  `.github/workflows/main.yml` (`test-integration`)
