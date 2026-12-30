---
type: "work-item"
id: "PP-1022"
external_id: "PP-1022"
aliases: ["draft-6vrc83"]
title: "Redesign or remove release-guard"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1031"]
blocked_by: ["work-item:PP-1039", "work-item:PP-1043", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1049", "work-item:PP-1063", "work-item:PP-1083", "work-item:PP-1095"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "codebase-research:2026-12-25-PP-1022-release-guard-redesign-candidates", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1017", "work-item:PP-961", "work-item:PP-1058", "work-item:PP-1024", "work-item:PP-1030", "work-item:PP-1062", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1046", "work-item:PP-1064", "work-item:PP-1038", "work-item:PP-1065", "work-item:PP-1068", "work-item:PP-1034", "work-item:PP-1045", "work-item:PP-1036", "work-item:PP-1019", "work-item:PP-1050", "work-item:PP-1096"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "release-guard", "gate-change"]
last_updated: "2026-12-30T10:07:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1022: Redesign or remove release-guard

**Kind**: Story
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As the project owner paying for CI out of a limited macOS runner
allowance, I want release-guard to spend fewer macOS runner-minutes on
each pull-request run, without the integration job getting longer or
becoming the pull request's critical path, so that the allowance and run
time go to checks that find defects, while every release-safety property
release-guard checks is still checked on every path to a release.

`test:integration:release-guard` brings limited value for its cost: in
three months it was never the only failure in a run, so it caught no
defect another check missed. Since PR #335 dropped thin LTO (link-time
optimisation) from the release profile it no longer sets the pull
request's critical path, which now ends at the macOS unit tests (about
1303–1342 s). It still costs, on three post-#335 runs, about 443–644 s
of each macOS integration job and 273–362 s of each ubuntu one, beside
the other integration tasks. macOS runner time and run duration, not
the critical path, are now the bottleneck this item addresses. ubuntu
is in scope too: both OSes' integration jobs run the same
release-guard lane, so cutting ubuntu's runner cost is a goal in its
own right, though a smaller one, and the macOS check depends on
ubuntu's design; on the user's decision either OS may keep
release-guard unchanged.

This item chooses a design from the evidence of E1's re-run on bases
after #335 (PP-1043), proposes it for the user's decision, implements it
and proves it under the epic's decision rule. Which design is chosen
waits on that re-run; the item does not commit to one before then. Once
the design note is approved, the split rule of Requirement 1 sizes the
part this item keeps before implementation starts.

**Who decides.** "The user" is the project owner deciding PP-1014's
gate changes; "the agent" is whoever implements this item, and
recommends but does not decide.

**Gate change.** Under the epic, a design that removes, moves, skips
or weakens a check is a gate change; one that only splits jobs without
changing which leaves run on which OS, such as (d) alone, is not. The
user has approved a gate change here to be proposed and prepared once
E1's re-run has answered; merging it needs the user's approval of the
design as the pull request shows it. Whichever design is chosen, other than no
change on both OSes, this item records it in the ledger's "Gate change"
section (with `none` in the removal fields for a design, such as (d)
alone, that is not a gate change), so its
release-safety record is in one place, and shows it to the user, with
its evidence, for approval before it merges.

**Superseded premises (2026-12-28).** The Summary above and the Context
below are kept as written; these premises in them, and in the epic's and the
research's account of this item, no longer hold:

- **LTO.** "Two LTO release builds" and "the binaries' codegen, LTO and
  link were 78–96% of each build" describe the thin-LTO profile #335
  removed. E1's re-run after #335 found the two builds about 95% of the
  lane, the binaries' own phase only 4–8% of it, and the time going to
  recompiling the workspace crates the five seamed binaries depend on.
  The design targets that recompile, not LTO.
- **The saving.** The research's "8–11 min ubuntu, 8–16 min macOS" and
  E1's thin-LTO estimates (500–700 s for (b), 200–280 s for (d)) are not
  this item's saving. The prediction came from E1's re-run and the fresh
  baseline (ubuntu fast class 61.6–95.6 s; macOS 10.6 s to about
  258–262 s).
- **The options.** The user chose (b) on both OSes on 2026-12-26; (d),
  (b) plus (d), (e) and (f) were rejected in the design note, so nothing
  moves to `main` or nightly and release-guard is not removed. A
  reference elsewhere to this item moving the lane to a schedule, or
  removing it, is superseded by that choice.

Measured under PP-1063's rule:

- ubuntu, `release-guard-canary-ubuntu` (fast class, the one judged):
  `test-integration` 324 → 245 s, a 79 s saving; release-guard's lane
  240.9 → 30.5 s.
- macOS, `release-guard-canary-macos-3` (one class, 3 CPUs):
  `test-integration` 727 → 534 s, a 193 s saving; release-guard's lane
  633.1 → 83.7 s. Accepted on the user's decision of 2026-12-28 that the
  three task regressions in lanes the change does not touch are
  runner-speed noise.

## Context

Child of PP-1014, group "Stage 1: tuning what exists", the research's
ranked candidate [3]. The epic sets the targets, the decision rule, the
definition of a qualifying run and the guardrails this item is judged
by.

**What release-guard checks.** In its own
`CARGO_TARGET_DIR=cli/target/release-guard`, release-guard builds the
five loopback-seamed binaries (the launcher and the four sub-binaries
that carry a loopback test seam) twice with `cargo build --release`
(the release profile, strip, debug assertions on), once without
features and once with `test-loopback`; runs `cargo check --release
--keep-going` with debug assertions off; then byte-scans the builds for
the test-loopback marker (a byte string the seam compiles in) and
checks the release launcher's commit and build stamp. Between them
these prove four release-safety properties, here called the **guarded
properties**:

1. **Scan sees the marker.** The marker survives whatever the release
   profile applies (since #335, strip and cargo's default LTO), so the
   byte scan finds it in a release binary built with `test-loopback`. This is what keeps the prerelease's scan from
   being blind, as it was until #170.
2. **Clean build passes the scan.** A release binary built without
   `test-loopback` carries no marker.
3. **The seam cannot ship.** `compile_error!` fires when any of the five
   seamed crates is checked in release with `test-loopback` enabled and
   debug assertions off.
4. **Release stamping.** The release launcher carries its commit and
   build stamp. Release-guard is the only pull-request check of this
   release-only stamping. On the release path,
   `assert_staged_launchers_built_from`, run by `prerelease:prepare` and
   `release:prepare`, already checks the commit half in every staged
   launcher; nothing outside release-guard checks the build-stamp half.

**The real marker scan.** The prerelease runs
`_assert_no_test_loopback` over every shipped artefact. Release-guard is
a meta-guard, a check that the scan itself works: slimming release-guard
is low-risk only because that scan stays, whatever design is chosen.

**After #335.** PR #335 removed `lto = "thin"` from `cli/Cargo.toml`'s
release profile, which now sets only `strip = true`. Read on three
post-#335 pull-request runs (51776760739, 51667514177, 51657706435), all
with full-match warm restores:

- release-guard took 273–362 s on ubuntu and 443–644 s on macOS, down
  from about 841–885 s and 1398 s before.
- The integration job took 382–442 s on ubuntu and 543–791 s on macOS.
  On ubuntu release-guard ends 2–17 s before
  `test:integration:skill-invocation`, so it no longer ends the job; on
  macOS it ends the job by 51–82 s.
- The critical path is `Run unit tests (macos-latest)`, 1303–1342 s, in
  all three.

Three runs are not a baseline: Requirement 5 takes a fresh one of at
least 8 qualifying runs per OS. Release-guard runs beside the other
integration tasks, so its lane figure is an upper bound on the runner
time removing it saves; the integration job's duration is what the
runner is billed for.

**What E1 found, and why it is re-run.** E1 (PP-1043's Findings and the
ledger's `e1-release-guard-ubuntu` and `e1-release-guard-macos`
iterations, recorded on E1's own change and not yet on `main`; the
figures here are quoted from the 2026-12-25 codebase research, which
read them) measured thin-LTO builds: over 99% of the ubuntu lane was
the two builds, from a warm cache; each run recompiled the 24 workspace
crates rust-cache prunes (106–161 s ubuntu, 245–254 s macOS); the
binaries' codegen, LTO and link were 78–96% of each build; and macOS
showed a contention cost of about a third of the lane. Its saving
estimates, 500–700 s for (b) and 200–280 s for (d), describe a profile
`main` no longer ships, and its macOS re-run `e1-release-guard-macos-2`
still builds with thin LTO. Its re-run on bases after #335, under the
slugs `e1-release-guard-ubuntu-2` and `e1-release-guard-macos-3`, is
what this item's design waits on. This item needs each re-run to have
two arms: a **baseline arm**, release-guard as `main` runs it, and a
**without-lane arm**, `test-integration` with release-guard left out,
so that the job's duration with and without the lane can be compared.
An arm is **complete** when it has at least 5 landed repetitions, as
PP-1062 counts them. **E1's re-run result** means, for an OS, that
slug's iteration in the ledger and its findings on PP-1043, with both
arms complete.

**What the candidates need** (from the 2026-12-25 codebase research):

- **(b) needs shared seam code first.** The `compile_error!`, the
  marker `const` and its `black_box` keep-alive are copied into each of
  the five binaries' `main.rs`; nothing exports them. A canary that
  uses the seam "as a dependency, not a copy" needs a shared seam crate,
  with the five binaries moved onto it, and each still keeps its own
  `cfg` gate, since `compile_error!` and the feature are evaluated per
  crate.
- **The harness cannot judge a new job.** `ci-experiment:push` takes
  one `--job`, which must exist in both arms' `main.yml`, and
  `compare-ci` judges one `--figure`; a candidate-only job always gives
  "too few runs". So (d), (b) plus (d), or any design that splits
  release-guard into a job of its own cannot be judged without a
  harness change. A design that slims or removes release-guard inside
  `test-integration` can be judged today with `--job test-integration`.
- **Calibration is tied to release-guard.** PP-1063's speed calibration
  groups repetitions by their `test:integration:release-guard` figure
  (`SPEED_GROUPING_TASK`, the **calibration figure**). Placing a run in
  a class reads only the probe, so the committed ubuntu classes keep
  working; but any new calibration needs the figure in every repetition
  of the calibrated job, and the committed `speed-calibration-ubuntu-2`
  predates #335, when the figure was about three times longer.
- **(d) adds runner time unless contention outweighs it.** A job of its
  own repeats set-up (40–45 s on ubuntu in E1) and runs the lane beside
  nothing else, so it lowers runner cost only if the integration job
  sheds more time without the lane than the new job spends, and it adds
  one more macOS job against the free plan's 5 concurrent macOS jobs.
  The re-run's two arms show whether that can hold on each OS.

## Requirements

1. **Choose the design from E1's re-run, per OS.** Once E1's re-run
   result is recorded for both OSes, choose for each OS one of these
   candidate designs, or a named combination of them:
   - (b) a canary crate plus per-package `cargo check --release`
   - (d) release-guard in its own parallel job
   - (e) the full release-guard moved to `main` and a nightly schedule,
     with a cheaper pull-request check, such as (b), or none
   - (f) removal, with each guarded property covered by another check
     named in the design
   - no change on that OS, which the agent recommends when no
     candidate's predicted runner cost saving on that OS has a lower
     bound above 0 s per run; the user may also choose it on other
     grounds, with a dated reason

   "(b) plus (d)" means (b)'s checks run in their own parallel job.
   (d) and (b) plus (d) are judged by the same runner-cost rule as every
   other candidate: they are recommended only where the re-run's arms
   predict a runner cost saving.
   Options (a) and (c) are not candidates: E1 showed (a), making the
   lane visible, saves nothing and (c), sharing a release target dir
   with `fixture-size`, about 0 s. Keeping any of E1's diagnostics is
   out of scope here; it would be its own follow-up, judged apart from
   this change.

   The design note answers three questions per OS from E1's re-run
   result, with its figures and run IDs; where the re-run's figures do
   not settle one, the note derives the answer from the fresh baseline
   of Requirement 5 and marks it derived, for the user to approve:
   - **Where the time goes.** How release-guard's time splits between
     the workspace-crate recompile, the two builds' binary phase, the
     `cargo check`, and the scan and stamp tests, and whether third-party
     crates still restore warm with no third-party compile.
   - **Runner cost.** Release-guard's lane figure on each OS, and how
     much of it is runner time the integration job would not otherwise
     spend: the job's duration in the baseline arm against the
     without-lane arm.
   - **Effect on the integration job.** Whether the lane ends the
     integration job on that OS and by how much, and how far the job
     sits below the pull request's critical path.

   Two further decisions are the user's, on the agent's recommendation:
   - **A macOS check of its own.** Whether macOS needs its own
     pull-request release-profile check, or can rely on ubuntu's and
     macOS's `main` runs. This decides only the guarded properties'
     check on macOS; PP-1031 takes it as an input for its wider macOS
     subset.
   - **A job of its own.** If (d), or any design adding a job, is
     recommended, whether its extra concurrent macOS job per run is worth
     its predicted runner cost saving, given the free plan's 5
     concurrent macOS jobs.

   Both OSes' designs are chosen after E1's re-run result or on the
   fallback, never before, since the macOS check depends on ubuntu's
   design and the macOS figures may change ubuntu's design too. "Taking
   ubuntu first" is a choice of delivery order only: ubuntu then merges
   before macOS.

   **Prerequisites the design brings.** If the design uses (b), the
   shared seam crate, with the five binaries moved onto it, is always a
   sibling under the split rule, and merges before (b). If the design
   adds a job, the harness change of Dependencies blocks the experiment.

   **Fallback.** For each OS separately, the fallback applies when any
   of these happens:
   - PP-1043 closes, or records that OS's re-run as abandoned, with an
     arm incomplete.
   - **Stall clock:** no repetition lands under that OS's re-run slug
     for five working days. The clock starts when every blocker but
     PP-1043 is done, and each landing restarts it.
   - **Pause clock:** the re-run has no repetition queued, or waits on a
     harness fix, for more than five consecutive working days, counted
     from the first such day after every blocker but PP-1043 is done, as
     the harness's run records and PP-1043 show.

   The agent then recommends that OS's design from the landed
   repetitions of its re-run, with their run IDs, and the fresh baseline
   of Requirement 5, instead of a complete result. Thin-LTO figures from
   E1's earlier slugs are reported apart from these and never pooled
   with them. The user decides on that basis, and the user's dated
   decision then also names, in advance, the macOS judging figure and
   threshold of Requirement 5. A dated user decision to wait longer
   defers the fallback until the date it names.

   **Split rule.** If the chosen design combines parts that could merge
   separately, such as (b) on pull requests plus (e) on `main` and
   nightly, or the shared seam crate before (b), or if the user takes
   ubuntu first, the agent raises each further part (on the ubuntu-first
   path, macOS) as a sibling item under PP-1014, related to this one, as
   soon as the user approves the design note and before implementation
   starts. Each carries this item's Acceptance
   Criteria for its own part, and the blockers relevant to it; a
   consumer this item blocks whose work touches that part's OS or
   pipeline is also blocked by the sibling. This item's criteria then
   cover only the part it keeps, which the design note names, and "each
   OS" in them means each OS this item delivers a change on.
2. **Keep release safety.** Each guarded property is still checked, by a
   named check, on every path to a release: as a check required for
   merge on pull requests, or in a `main` job that the prerelease job
   depends on, so that a failing check stops the prerelease publishing.
   The paths to a release include at least `main.yml`'s prerelease and
   release jobs. A nightly run alone is not a path to a release. A
   property may leave pull requests only as part of the approved gate
   change, and is never dropped. Property 4's commit half may rely on
   `assert_staged_launchers_built_from` in the prerelease, which already
   checks it, once a test shows that check failing on a staged launcher
   missing only its commit; its build-stamp half needs a named check of
   its own. The
   prerelease's `_assert_no_test_loopback` scan over every shipped
   artefact stays unchanged in what it scans.
3. **Keep the canary faithful.** If a canary stands in for the shipped
   binaries, it carries the marker through the same seam code the five
   seamed binaries use, as a dependency, not a copy. A fidelity check,
   run in the same lane as the canary, fails when the canary's
   effective opt-level, LTO, strip or codegen units differ from the
   shipped seamed binaries' as the prerelease builds them (the
   **prerelease reference**), or when its debug-assertion setting or
   **marker mechanism** (the marker byte string, the `test-loopback`
   feature name and the `compile_error!` condition) differs from those
   of today's release-guard builds, which set
   `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true` (the **guard
   reference**). The guard reference's debug-assertion setting is the
   one value the fidelity check holds, since no other build carries it
   once the five binaries are no longer built; its marker mechanism is
   read from the shared seam code. Everything else is read, not copied:
   "effective" includes `Cargo.toml`'s release profile, the seamed
   crates' own per-package profile settings and
   `CARGO_PROFILE_RELEASE_*` overrides, read from where the prerelease
   sets them.
4. **Settle the design, then propose the gate change.** The order is:
   1. The **design note** is written and the user's decisions on it are
      recorded, dated, before the experiment of Requirement 5 is pushed.
      There is one design note, in the Notes of the first ledger
      iteration Requirement 5 records; any other OS's iteration points
      to it by slug. It is written as a list of items, as the ledger's
      Notes require, each decision and reason one item. The design note
      gives:
      - the chosen design per OS;
      - the answers to Requirement 1's three questions and the user's
        two decisions, or the fallback's figures and the user's
        decision;
      - the fresh baseline of Requirement 5, with its run IDs;
      - which guarded properties each candidate checks and how the
        others would be checked, property 4's build-stamp half under (b)
        and (f) in particular;
      - the predicted runner cost saving per OS, with its derivation;
      - for a design that moves a check to `main` or a nightly
        schedule, the macOS runner-seconds it adds there per day,
        against the pull-request saving per day at the fresh baseline's
        pull-request run rate, so that a move is not counted as a cut;
      - any predicted change to merge-to-prerelease time as a range in
        seconds (0–0 s for a design that leaves `main` untouched), read
        with PP-1046's figures;
      - how PP-1063's speed calibration keeps an equivalent of the
        calibration figure under the design, whether
        `speed-calibration-ubuntu-2` still classifies post-#335 runs,
        and whether any calibration change is in scope here or a sibling
        under the split rule;
      - each check left exactly as before, with the task, environment
        and target dir that show it unchanged;
      - why each other candidate was rejected.

      It also records, with a run ID, the restore state of
      release-guard's cache (full match or not, third-party units
      compiled) in a recent `main` or pull-request run, so the
      warm-restore premise is re-checked before any prediction is
      recorded.
   2. The gate change is recorded in the ledger's "Gate change" section
      using its template. Since the template allows no text outside its
      fields, its **Replaced by** field carries each guarded property's
      check, the pipelines and jobs it runs in, the paths to a release,
      and the design note's iteration slug; the other fields list the
      baseline references and checks it removes, replaces or moves, or
      `none`, as for (d) alone. If the chosen design is no change on
      both OSes, no gate change entry is made and the item closes on the
      design note and the user's dated decision, recorded in a ledger
      iteration of its own whose Notes hold the design note and the
      fresh baseline.
   3. The pull request description shows the same design, and the pull
      request is not merged until the user has approved it, by an
      approving review or a dated line in the design note.
5. **Prove the saving under the decision rule.** Run the change through
   the experiment harness and judge it with the PP-1063 decision rule,
   within speed class with the 2 s regression floor, on each OS whose
   pull-request jobs the design changes. The **jobs under test** are
   `test-integration` and every pull-request job the design adds or
   changes. Two figures are judged:
   - **Runner cost** (primary): on one OS, per pull-request run, the sum
     of the durations of the jobs under test on that OS. On the baseline
     side it is `test-integration`'s duration. For a design that changes
     only `test-integration`, it is that job's duration, the figure the
     harness judges with `--job test-integration`. Summed job seconds
     are the accepted proxy for billed macOS minutes; for a design that
     adds a job, the iteration also records per-run billed minutes, each
     job rounded up to the whole minute, on both sides.
   - **Job duration** (secondary): each job under test's median
     duration on that OS, `test-integration` and any job the design adds,
     which must not regress and must not become the pull request's
     critical path. The **critical path** here is the slowest required
     job, since the harness admits only jobs under test with no `needs`;
     a design whose jobs under test gain `needs` measures it as the
     longest `needs` chain, as the epic does.

   **Fresh baseline.** Before the prediction is recorded, at least 8
   qualifying full-suite pull-request runs per OS on bases after #335,
   read with `measure:ci-run` and placed in speed classes (macOS as one
   class unless a macOS calibration lands first), record per run
   release-guard's lane figure, `test-integration`'s duration and the
   critical path with its job.

   Before the experiment is pushed, record the iteration per OS in the
   ledger with:
   - **the saving figure**: within a class, the baseline side's median
     runner cost (the experiment's baseline arm, or the 8 qualifying
     runs before merge) less the candidate side's (the candidate arm,
     or the 8 after merge), in runner-seconds per run. The iteration
     also records which job under test is expected to be longest after
     the change.
   - **the prediction**: the saving, as a range per OS, derived in the
     design note from E1's re-run per-phase figures and the fresh
     baseline, and approved by the user. E1's thin-LTO estimates are not
     a prediction.
   - **the falsifier**: within any judged class, the saving, in the
     experiment or in the pull-request comparison, falling below the
     prediction's lower bound, the same bound in every class unless the
     design note derives one per class.

   A job the design adds or changes on `main` is judged instead by a
   named run and the **merge-to-prerelease comparison**: the elapsed
   time from a merge commit's push to its prerelease publishing,
   measured as PP-1046 measures it, over the 8 qualifying `main` runs
   after merge against the 8 before. It is a regression if the median
   after exceeds the median before by more than the design note's
   predicted change, at its upper bound, plus 2 s, unless a change
   outside this item explains it. An explanation counts only if the
   iteration names the outside pull request or commit and the step or
   job duration change it caused. A nightly job is judged by a named run
   only. The iteration records each run's pull-request critical path on
   both sides, and names any job outside the jobs under test that is
   longer than the candidate side's longest job under test.

   Each job the design adds restores, during the experiment, a warm
   cache entry that matches what it will restore after merge; the design
   note names it; if it has its own cache key with no `main` entry,
   its experiment needs a saving push, which waits on cache headroom
   (PP-1017 or another tidy-up). A new or renamed task is judged against
   the baseline task the design note maps it from.

   There are two post-merge comparisons: the **pull-request
   comparison**, of runner cost and job duration over the next 8
   qualifying full-suite pull-request runs against the 8 before merge,
   judged within class by the same rule as the experiment (a shortfall
   when the saving falls below the falsifier's bound; a regression when
   a job under test's median is more than 2 s above the before side's
   `test-integration` maximum, or a task or crate count rises as the
   decision rule defines), and, if the design puts a check on `main`,
   the merge-to-prerelease comparison. For each comparison separately, if no
   class is judged, the iteration records each side's runs per class and
   takes further qualifying runs; after ten working days from merge
   without a judged class, the counts and run IDs go to the user, whose
   dated decision closes or extends that comparison. If, after five
   working days in which hosted macOS runners take jobs (the
   **experiment clock**), a macOS arm of the experiment still lacks 5
   runs in every class, the per-class counts and run IDs go to the user,
   whose dated decision names the figure and threshold macOS is judged
   by (the **macOS judging figure**). A day counts when the harness's
   run records show a hosted macOS runner took one of its jobs; the
   clock starts when the experiment is pushed.
6. **Keep `default` mirroring CI.** If the design adds, moves or
   schedules a job, `mise run` (the bare default task) still runs every
   check CI runs, coordinated with PP-961.

## Acceptance Criteria

- [x] Before the prediction was recorded, the ledger iteration held a
      fresh baseline of at least 8 qualifying full-suite pull-request
      runs per OS on bases after #335, named by run ID, with each run's
      speed class, release-guard lane figure, `test-integration`
      duration and critical-path job and duration.
- [x] Before the experiment was pushed, the design note existed with
      every item Requirement 4 lists, including either the answers to
      Requirement 1's three questions with E1's re-run figures and run
      IDs per OS, or, on the fallback, the landed re-run figures and run
      IDs, the trigger that applied per OS with its evidence (PP-1043's
      closing or abandonment record, or the dates of the last landing
      and of the clock's start and expiry, from the harness's run
      records) and the user's dated decision; and the user's dated
      decisions
      on it, including the macOS check and, if a job is added, whether
      its extra concurrent macOS job is worth it, were recorded. If the
      split rule applied, the sibling items exist and are named in the
      design note. An OS whose design is no change has the user's dated
      decision recorded with the best candidate's predicted range on that
      OS, and no further criterion applies to that OS.
- [x] If the design adds a job, the harness change that lets the
      experiment judge it merged to `main` before the experiment was
      pushed. If the design uses (b), the shared seam crate's sibling
      merged first, and the seam crate is used by all five seamed
      binaries and the canary, with no seamed binary's `main.rs`
      defining its own marker `const`.
- [x] The gate change entry's **Replaced by** field names each guarded
      property's check with its pipelines and jobs, the paths to a
      release, and the design note's iteration slug. The pull request
      description shows the same design, and the user's approval is
      recorded, as an approving review or a dated line in the design
      note, before the merge commit.
      Met: the user approved PR #358 for merge on 2026-12-28, recorded
      as a dated line in the design note, the 2026-12-28 item after the
      "Final approval" item in `release-guard-canary-ubuntu`'s notes in
      `meta/measurements/PP-1014-experiment-ledger.md` (D32 of the
      plan).
- [x] For each check the gate change entry maps a guarded property to,
      other than one that checks the same property exactly as before, a
      test in a named lane shows it failing on a fixture that violates
      the property: (1) a `test-loopback` release build with the marker
      removed fails the scan-sees-the-marker check; (2) a build without
      `test-loopback` that carries the marker fails the clean-build
      check; (3) for each of the five seamed crates, a release check
      with `test-loopback` and debug assertions off in which
      `compile_error!` does not fire fails the seam check; (4) a release
      launcher missing only its commit stamp, and one missing only its
      build stamp, each fail the stamping check. A check is exempt only
      if the design note lists it as left exactly as before, citing the
      pull request diff that leaves its test, task definition and
      environment unchanged, or changes only which job runs them; for a
      check that changes job, the diff also shows the new job's
      features, `CARGO_PROFILE_RELEASE_*` variables and target dir match
      the old job's. If property 4's commit half relies on
      `assert_staged_launchers_built_from`, the design note cites the
      test that shows it failing on a staged launcher missing only its
      commit, or this item adds one.
- [x] If a canary stands in for the shipped binaries, tests show the
      fidelity check of Requirement 3 failing on each canary that
      differs in one attribute: opt-level, LTO, strip or codegen units
      from the prerelease reference; debug assertions, or one part of
      the marker mechanism, from the guard reference. It also fails, in
      three further separate tests:
      1. on a canary that carries the marker by a path other than the
         shared seam code;
      2. when only the prerelease's `CARGO_PROFILE_RELEASE_*` overrides
         change and the canary's build does not pick the change up;
      3. when only the seamed crates' own release settings change in a
         way the canary does not inherit.

      It passes on a canary that matches in every attribute, and when a
      shared workspace release profile, or the prerelease's overrides,
      change for both. A named
      post-change run shows the fidelity check running and passing in
      the same lane as the canary, on each OS the canary runs on.
      Met: every test case is in place and passes, and the merge's
      `main` run 52295065038 on `d66ee540` shows the fidelity check
      passing in `test:integration:release-guard` beside the canary, on
      ubuntu (job 161727773824) and macOS (job 161739139097), recorded
      in `release-guard-canary-ubuntu`'s notes in the ledger.
- [x] For each guarded property, in every path to a release the gate
      change entry lists, which include `main.yml`'s prerelease and
      release jobs, either a failing check stops the job: it reaches the
      check through `needs`, directly or transitively, with no `if:` on
      that chain that lets it run after a failure, or a test or named run
      shows it skipped when the check fails; or the check is required for
      merge on pull requests, shown by the required-checks list from the
      branch protection or ruleset, recorded in the ledger iteration with
      a date no later than the merge commit's.
      Met: recorded on 2026-12-28, before the merge, in the
      `release-guard-canary-ubuntu` iteration (`CI passed` the one
      required check; `prerelease` needs `test-integration`, `release`
      through `approve-release`, with no `always()` on the chain).
- [x] The prerelease's `_assert_no_test_loopback` step scans the same
      set as before: the last prerelease run before merge and the first
      after, both named by run ID in the ledger, show the scan over each
      asset attached to their prerelease, and the two asset lists match
      or each difference is explained by a change outside this item,
      named by its pull request or commit in the ledger.
      Met on stand-in evidence, which the user accepted on 2026-12-28
      (option A): `v1.24.0-pre.145` (run
      52238986961/2) and `v1.24.0-pre.146` (run 52295065038/3) attach
      the same 135 assets, so the asset lists match. Neither log can
      show the scan over each asset: the step prints nothing when it
      passes, and it covers the 48 staged CLI binaries
      (`_CLI_RELEASE_BINARIES` on four triples, which the change leaves
      alone, `accelerator-verify` among them but attached to neither),
      not every attached asset; the 4 visualiser servers are attached
      but have never been scanned by it. Standing in for the logs: the
      step's code path, unchanged, and a manual `gh release download`
      search of each release's 48 attached binaries, visualiser servers
      included, finding no marker in either. Recorded in
      `release-guard-canary-ubuntu`'s notes in the ledger. On the same
      decision, PP-1096 makes the scan name each asset it checks
      when it passes, and cover the attached visualiser servers.
- [x] Before the experiment was pushed, the ledger iteration per OS
      recorded the saving figure, the prediction and the falsifier of
      Requirement 5 and the design note, shown by a pushed commit
      holding all of them, timestamped before the experiment's first
      run.
- [x] Under the PP-1063 decision rule, the experiment's candidate is
      accepted on each OS whose pull-request jobs the design changes: in
      every judged speed class, the candidate's median runner cost is
      below the baseline `test-integration` job's minimum in that class;
      no regression (a job under test's candidate-side median more than
      2 s above the baseline `test-integration` job's maximum; a task's
      median more than 5% and more than 2 s up; a crate count's median
      more than 5% up); no task failing; and
      no lane's test count falling once the gate change entry's mappings
      are applied. Each job the design adds restored a full-match warm
      entry in every repetition, shown by its `measure:ci-run` record,
      or the iteration records the cold restore and the user's approved
      way to judge it. A macOS arm that reaches 5 runs per class is
      judged by this rule; only one that stays below them, once the
      experiment clock runs out, is judged by the macOS judging figure,
      the one the user named on the fallback if any, unless the user's
      experiment-clock decision replaces it. In each judged class the
      experiment's saving is recorded against the falsifier; if it falls
      below the lower bound, the iteration's Decision records the
      shortfall and the pull request waits on the user's dated decision.
      Met: ubuntu accepted in the fast class (324 → 245 s, 79 s); macOS
      accepted in its one class (727 → 534 s, 193 s) on the user's
      decision of 2026-12-28 that three task regressions in untouched
      lanes are runner-speed noise; both savings above the falsifiers'
      lower bounds.
- [x] The experiment iteration and the pull-request comparison record,
      with run IDs, the median pull-request critical path and its job
      per class on both sides. In every judged class, no job under test
      has a candidate-side median at or above that of the slowest
      required job outside the jobs under test; if one does, the
      iteration's Decision records it, and the pull request, or after
      merge the iteration, waits on the user's dated decision.
      Met on 2026-12-29: the experiment side is recorded (each run's
      critical path is its gate job then the repetition under test).
      The pull-request comparison, in `release-guard-canary-ubuntu`'s
      notes, records each run's critical path and its job on both
      sides. The median path ends at the macOS unit tests on both sides
      in ubuntu's fast class: 1272 s before, 1539 s after. In the slow
      class it is 785 s before, ending at the macOS integration tests,
      and 986.5 s over the 2 runs after, too thin to judge. In macOS's
      one class, which is every run, it is 1115.5 s before and 1503.5 s
      after, ending at the macOS unit tests on both sides. In the
      judged classes `test-integration`'s after median stays below the
      slowest required job outside it: ubuntu fast 260 s against
      `Run unit tests (ubuntu-latest)`'s 847 s, and macOS 608 s against
      `Run unit tests (macos-latest)`'s 1541 s.
- [x] For each OS this item delivers a change on, a named post-change
      run shows each check the design note assigns to that OS running
      and passing on that OS's runner, or the design note records the
      user's decision that the OS relies on another OS's or `main`'s
      runs.
      Met: the merge's `main` run 52295065038 on `d66ee540` ran
      `test:integration:release-guard`'s 13 tests, all passing, on
      ubuntu (job 161727773824) and macOS (job 161739139097); the
      release-path checks passed in prerelease 1, job 161770384775, on
      the macOS runner. The `release` job runs the same checks through
      `release:prepare` on the same runner, and has not run since the
      merge. No open item checks them in the first stable release's log
      yet; PP-1044 already reads that log for its cache fix.
- [x] `measure:check-coverage` (PP-1049) over named post-change
      pull-request and `main` runs reports no baseline reference or
      check lost that the gate change entry does not account for. If
      release-guard moves to `main` and nightly, a named `main` run and
      a named nightly run show it running and passing there.
      Met: over runs 52288254054/1 (PR #358's last run, whose tree is the
      merge's), 52295065038/3 (the merge's `main` run) and
      52339719958/1, the tool reports `Coverage: holds`, first on
      2026-12-29 once PP-1095 landed and again on 2026-12-30. No missing
      reference or check, no fallen lane count. Nothing moved to `main`
      or nightly. The earlier state, kept as recorded:

      Open, waiting on PP-1095: over runs 52288254054/1,
      52295065038/3 and 52339719958/1 the tool accounts for every
      reference the gate change entry replaces, PR #358's own 8 renames
      (4 per OS, in `test_release.py` and `test_build.py`) among them
      since the entry was amended on 2026-12-28 on the user's decision
      (option A), and reports 312 missing references, none in the
      release-guard lane or from PR #358, all dropped since the
      baseline commit `5682cc35`. Corrected on 2026-12-29 (UTC), from
      PP-1095's research: this note first said all 312 were removed or
      renamed by ordinary commits. In fact 16 CI-change commits dropped
      304 of them, 3 ordinary commits dropped 7, and 1, a
      `test:unit:frontend` name, is a misread in the CI log. The
      research is
      `meta/research/codebase/2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline.md`,
      which lands with PP-1095's change. On the
      user's decision of 2026-12-28 (option A), PP-1095 records
      them or moves the baseline forward, so the tool can report
      `holds`. No pull-request run on a post-merge base had run yet.
- [x] If the design changes what PP-1063's calibration reads, a named
      run shows `measure:calibrate-speed` grouping repetitions by the
      calibration figure the design note names, with its Runner speed
      calibration entry's Result `holds`, or the user's dated decision
      accepting the result it has. The design note names the
      calibration's classifying part.
      Met without a named run: the lane keeps its name, so
      `SPEED_GROUPING_TASK` still finds its figure; the design note names
      the probe as the classifying part, and the user accepted on
      2026-12-26 (the design note's decision 7) that no new calibration
      is attempted until the sibling `PP-1100` moves the grouping to
      a compile-heavy figure.
- [x] After merge, the next 8 qualifying full-suite pull-request runs
      are compared within speed class, in runner cost and in job
      duration, with the prediction and with the 8 qualifying full-suite
      runs before merge, by Requirement 5's pull-request comparison rule,
      and the result is
      recorded in the ledger's iteration, which stays open until a class
      is judged. If the design puts a check on `main`, the
      merge-to-prerelease comparison of Requirement 5 is recorded in the
      iteration, and any regression in it counts as a shortfall. Each
      comparison is judged, or closed or extended by the user's dated
      decision under Requirement 5. On a shortfall, by the falsifier or
      by a regression, a revert is proposed and the item stays open
      until the user's dated decision on it is recorded in the
      iteration.
      Met on 2026-12-30: both comparisons are recorded and judged, each
      with a shortfall whose revert the user declined. The
      merge-to-prerelease comparison is a regression. It is in
      `release-guard-canary-ubuntu`'s notes, with every run and reading.
      - 2026-12-30 (UTC): the user decided that it is judged by working
        time, without queue and lock waits, as PP-1046 counts time
        (option A), against the runs that are like for like.
      - The after side is `v1.24.0-pre.146` to `-pre.152` and
        `-pre.154`. `-pre.153` does not count, because its job failed.
        `-pre.154` came from attempt 3 and counts, since PP-1050 judges
        an attempt on its prerelease and the jobs that needs.
      - Against the 6 runs after PR #335, `-pre.140` to `-pre.145`, the
        median rose from 3383 s to 3538.5 s: 155.5 s, over the 42 s
        limit. This is the figure judged. Against all 8 runs before, two
        of them built with thin LTO, it fell from 3929 s by 390.5 s.
      - The "Create prerelease" job's median fell by 88 s, and the macOS
        unit job's rose by 154 s. Changes in medians do not add up, so
        neither is a part of the 155.5 s.
      - How much of the rise is unexplained is not quantified. About
        97 s is put down to the shortfall of 2026-12-29 below, whose
        revert was already declined. It comes from the pull-request
        comparison, was not measured again in these runs, and cannot be
        taken off the 154 s: PP-1106, its follow-up, merged in PR #374,
        so `-pre.152` and `-pre.154` already carry the fix. Over the 6
        after runs without it the macOS unit job rose by 277.5 s, to
        1612 s, and working time by 323.5 s, to 3706.5 s. The 2 with it
        took 1335 s and 1255 s in that job, against a median of 1334.5 s
        before. These samples are small, and no cause is claimed.
      - A revert was proposed. The user declined it on 2026-12-30,
        because it would lose a larger saving on every pull request, and
        decided that the item closes. The user chose this when told that
        about 57 s of the rise was not explained. The review of PR #386
        then showed that this figure does not hold. Told this the same
        day, and that the unexplained part has no reliable number and can
        be larger, the user kept the decision (option A).

      The first three post-merge prereleases,
      each judged against the 22 s falsifier on the separately timed
      release-path work, do not fire it: prerelease 1
      (`v1.24.0-pre.146`) read at most 15.6 s as defined, from
      block-buffered log lines (22.6 s measured as 5.6 was, a window
      that also holds work there before the change; see the ledger);
      prerelease 2 (`v1.24.0-pre.147`), the first with the success lines
      flushed and so timed exactly, took 5.6 s as defined (13.9 s
      measured as 5.6 was), and prerelease 3 (`v1.24.0-pre.148`) 4.6 s
      (12.9 s), every new release-path check passing in all three.

      The pull-request comparison is recorded on 2026-12-29 in
      `release-guard-canary-ubuntu`'s notes. On the user's decision 1
      below, its before side is the fresh baseline rather than the 8
      runs before merge this criterion names.
      - 2026-12-29 (UTC): the user decided that the before side is the
        12-run fresh baseline, with PR #358's own run 52288254054 left
        out (option B). The user signed off on the result: "the change
        clearly produces an improvement".
      - The after side is the 8 qualifying runs 52356925128/2,
        52357375576/4, 52378081926/4, 52395678104/2, 52405734124/2,
        52500706311/1, 52506185380/5 and 52533816980/1.
      - Ubuntu's fast class is judged: `test-integration` went from
        340 s to 260 s, an 80 s saving inside the predicted 61.6 s to
        95.6 s. Ubuntu's slow class is too thin, with 2 runs after.
      - macOS is judged as one class: 787 s to 608 s, a 179 s saving
        inside 10.6 s to about 258–262 s.
      - Neither falsifier fires, and no job under test regresses.
      - 2026-12-29 (UTC): the user decided that each regressed task is
        checked against its test counts (option C), from the
        regression analysis of that day. A rise explained by other pull
        requests' test growth is not a shortfall. Nor is one explained
        by contention or noise: `test:unit:frontend-licenses`,
        `deps:install:docs-playwright`, and macOS's
        `test:integration:hooks`, `test:integration:eval-fixtures` and
        `test:integration:design-automation`. The ledger records each
        task's cause.
      - 2026-12-29 (UTC): the user decided that one shortfall is
        recorded (option A): PR #358's slowdown of the existing
        rust-cache rule tests in `test:unit:tasks`, about +45 s on
        ubuntu and +67 s on macOS. The user declined its revert,
        because the net effect is a large saving, about 80 s per run in
        ubuntu's fast class and 179 s on macOS. Follow-up items for the
        unit-test optimisations are being raised.
      - 2026-12-29 (UTC): the user decided that four flagged macOS
        tasks the regression analysis does not cover are noise
        (option A): `test:e2e:visualiser`, `test:integration:visualiser`,
        `test:unit:frontend` and `build:frontend`. Each has the same
        test count on both sides, every after median lies inside the
        before range, and no pull request in #359 to #366 touched them.
      - 2026-12-29 (UTC): the user decided that #358's own 284 added
        tests, about 21 s on ubuntu and 30 s on macOS in
        `test:unit:tasks`, are covered by decision 2b too (option A):
        a shortfall caused by #358, with the revert declined because
        of the net saving. The shortfall is #358's two effects, the
        slower existing rust-cache rule tests and the new tests.
        PP-1106, "Parse each task module once in the rust-cache rule
        analysis", is the follow-up that speeds up both.
- [x] `mise run` exits 0. If the design adds, moves or schedules a job
      or a `mise run` task, the pull request description lists each such
      task with the task under `default` that runs it.
      Met: bare `mise run` exits 0 on 2026-12-28; the design adds,
      moves and schedules no job or task, as the pull request says.

## Open Questions

Each is settled in the design note, after E1's re-run result or on the
fallback, and before the experiment is pushed:

- Which design for each OS, including no change on an OS (the user's
  decision, on the agent's recommendation).
- Whether a job of its own is worth its extra concurrent macOS job per
  run (the user's decision).
- Whether macOS needs its own pull-request release-profile check (the
  user's decision).
- Whether property 4's build-stamp half warrants keeping a release
  launcher build under (b) or (f), or another check (the user's
  decision).
- Whether ubuntu merges first (the user's decision).
- Whether any calibration change is in scope here or a sibling, and
  whether the harness change goes into PP-1064 or a new item (the
  agent's proposal, in the design note, which the user approves).

## Dependencies

- Blocked by:
  - PP-1043 (E1), whose re-run on bases after #335,
    `e1-release-guard-ubuntu-2` and `e1-release-guard-macos-3`, the
    choice waits on. PP-1043 as recorded on `main` predates the re-run;
    before it closes it records the re-run's two arms per OS, its
    findings for the three questions of Requirement 1, and its run IDs.
    This item's own definitions of a complete arm and of the fallback
    clocks apply whatever PP-1043 records.
  - PP-1063 (judging within speed class), the decision rule every
    timing claim here is judged by. Any job the design adds carries
    PP-1063's runner speed probe and PP-1045's CPU-count step.
  - PP-1049 (the coverage check, done).
  - PP-1015 (the experiment harness and ledger, done).
  - PP-1083 (re-running a failure outside the measured lane), which
    its next macOS slug waits on.
  - PP-1095 (accounting for the baseline references ordinary
    commits removed or renamed), which the `measure:check-coverage`
    criterion waits on.
  - PP-1039 (the self-correcting cargo cache), PP-1020 (the CI timing
    tool) and PP-1027 (the baseline inventory), all done. Per PP-1039,
    any new per-package `cargo check` call goes through its helper, and
    any new rust-cache job joins its guarded job list.
- Conditionally blocked by:
  - A harness change, if the design adds a job: the harness judges one
    job under test and one figure, so it cannot judge (d), (b) plus (d)
    or any split into a new job. The change goes into PP-1064 if it is
    in flight, or a new item; whichever carries it blocks this item and
    merges to `main` before the experiment is pushed. Judging the
    runner cost as a sum over jobs is part of that change.
  - The shared seam crate's sibling, if the design uses (b).
  - A fresh ubuntu calibration, if `speed-calibration-ubuntu-2` no
    longer classifies post-#335 runs. This is checked while the fresh
    baseline is gathered, before the design note is written; if it
    fails, PP-1063 carries the calibration if still open, or a new item
    under PP-1014 raised at once, and that item blocks the design note.
    Until it lands the baseline is held as one ubuntu class, and it is
    re-classified before the prediction is recorded.
  - PP-1058, if the design moves release-guard into a workflow other
    than `main.yml` on pull requests or `main` pushes, since the
    coverage check reads only `main.yml` until then.
  - Cache headroom (PP-1017 or another tidy-up), if a job the design
    adds has its own cache key with no `main` entry.
- Ordering: if a sibling delivers the replacement calibration figure, it
  merges before or with the part that removes or moves the lane on the
  same OS.
- Blocks: PP-1021 (whether release-guard leaves `test-integration`),
  PP-1041 (which serial suites then become critical) and PP-1031 (the
  macOS guarded-property check decision). They need the merge, not the
  post-merge verdict.
- Downstream: PP-1063's speed calibration groups repetitions by their
  `test:integration:release-guard` figure, so a design that removes or
  moves the lane says, in the design note, how calibration keeps an
  equivalent figure.
- Builds on: PP-1062, so that the macOS repetition counts include only
  repetitions whose job ran; PP-1046, whose prerelease figures give
  merge-to-prerelease time.
- Related:
  - PP-1026 restructures the prerelease where `_assert_no_test_loopback`
    runs. This item relies on that scan still covering every shipped
    artefact; PP-1026 may restructure the step, and the scanned set
    stays the measure.
  - PP-1042 changes the version stamp that guarded property 4 checks; if
    it merges first, the stamping check follows the stamping it leaves.
  - PP-1017 owns the rust-cache plan; any release-guard cache entry the
    design adds, removes or renames is coordinated with it. If PP-1017
    drops release-guard's workspace entry first, the design note
    re-checks the warm-restore premise.
  - PP-1064 restructures the experiment harness; any harness change this
    item needs is coordinated with it.
  - PP-1038 runs the stage 1 loop, to which this item's iteration
    belongs.
  - PP-1036 runs the merge-to-release loop; a design that lengthens
    `main`'s path to the prerelease reports the change to it.
  - PP-1065 restructures the calibration code; any change to what
    calibration groups by is coordinated with it.
  - PP-1068 sizes the runner speed probe for Intel macOS runners, a step
    towards a macOS calibration. If a macOS calibration lands after the
    fresh baseline is recorded, the baseline is re-classified by it
    before the prediction is recorded, or, once the prediction is
    recorded, ignored for this item.
  - PP-1034 probes macOS runner labels and sizes; if it lands before the
    design note, the note re-checks that the re-run's macOS figures
    match the runners `test-integration` uses.
  - PP-1024 also moves checks to a schedule plus `main`; if this design
    schedules release-guard, the scheduled workflow file and the ledger's
    "Baseline checks moved" destinations are shared with it.
  - PP-1030 cuts per-run job demand; a design that adds a job per run
    states its effect on the per-run job count.
  - PP-1019 changes the prerelease's asset set; if it merges between
    the two compared prereleases, its assets still count as shipped and
    the difference is attributed to it.
  - PP-1050 decides which `main` runs qualify, from the prerelease's
    `needs` closure; a design that adds to that closure keeps its rule
    valid, and the design note says which qualifying set each side of
    the merge-to-prerelease comparison uses.
  - PP-1023, PP-1035 and PP-1030 reshape `main`'s path to the
    prerelease; a design that puts a guarded property on `main` keeps
    its check in the prerelease's `needs` under their changes.
  - PP-1041 and its siblings may shorten the macOS unit tests below the
    integration job; the critical-path criterion then decides whether
    the integration job's length matters again.
  - PP-961 keeps `default` mirroring CI.
  - PP-1096 makes the prerelease scan name each asset it checks and
    cover the attached visualiser servers, raised on the user's
    acceptance of the asset-scan criterion's stand-in evidence.
- Preconditions outside the tracker: hosted macOS runner capacity,
  which left 8 of E1's last 9 macOS repetitions unrun; the experiment
  gate's macOS budget and the organisation's Actions budget; enough cache
  headroom that `main`'s warm entries are not evicted; the GitHub token
  the harness pushes with; and the user, as repository admin, updating
  the required checks in branch protection or the ruleset for any check
  the design adds, renames or moves, in step with the merge. The macOS
  experiment may span several UTC days.

## Assumptions

- The three post-#335 runs show the shape the fresh baseline will:
  release-guard well short of the critical path on both OSes. If the
  baseline shows otherwise, the design note says so and the critical
  path returns as a figure the user weighs.
- Release-guard's lane figure overstates the runner time removing it
  saves, since it runs beside the other integration tasks; the job's
  duration, not the lane's, is the runner cost.
- ubuntu is judged within PP-1063's calibrated classes, provided the
  design note finds `speed-calibration-ubuntu-2` still classifies
  post-#335 runs. macOS has no calibration, so it is judged as one class
  covering every figure, unless a macOS calibration lands first.
- PP-1063's probe is on `main.yml` long enough before merge that the 8
  qualifying pre-merge runs carry probe figures; where they do not, the
  post-merge rule of Requirement 5 keeps the iteration open.
- A pull request's first push restores `main`'s cache entries, as an
  experiment does, so the warm restore E1 measured is what most pull
  requests see.

## Drafting Notes

- Re-scoped on 2026-12-25 after PR #335, on the user's decision: macOS
  runner allowance and run duration are the bottleneck, release-guard
  brings limited value for its cost, and the item still makes sense. Its
  success measure moved from the pull request's critical path to runner
  cost per OS, with job duration and the critical path as secondary
  figures.
- E1's thin-LTO saving estimates (500–700 s for (b), 200–280 s for (d))
  and the research's pre-E1 8–16 min are superseded; the prediction
  comes from E1's re-run and the fresh baseline.
- Fixture tests are required only for checks that newly carry a guarded
  property, so the item rewrites the guard without also hardening
  checks it leaves alone.
- Candidates keep E1's letters (b) and (d); (e) and (f) are this item's
  labels for the two options E1 did not letter.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
  (Gate-change decisions, qualifying runs, Decision rule, Guardrails)
- E1: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`
  (the re-run's findings, once recorded)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md` (the
  `e1-release-guard-ubuntu` and `e1-release-guard-macos` iterations,
  and, once recorded, `e1-release-guard-ubuntu-2` and
  `e1-release-guard-macos-3`; the Gate change template)
- Decision rule: `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Coverage check: `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
- Merge-to-prerelease figures: `meta/work/PP-1046-estimate-the-release-time-from-prerelease-runs.md`
- Landed repetitions: `meta/work/PP-1062-count-a-repetition-as-landed-only-when-its-job-ran.md`
- Coverage across workflows: `meta/work/PP-1058-judge-runs-of-the-workflows-an-experiment-moves-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (release-guard in the integration job; cost against value)
- Candidate research: `meta/research/codebase/2026-12-25-PP-1022-release-guard-redesign-candidates.md`
  (post-#335 timings, the seam, fidelity inputs, harness limits,
  property 4, calibration)
- Timing experiment findings (E1): `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "After PR #335" (where the lane's time goes, what it costs
  each pull request in runner time, and the job's distance from the
  critical path, which bear on options (b) and (d)), and "Thin LTO,
  before PR #335 (history)", "PP-1022's options (a)–(d)"
