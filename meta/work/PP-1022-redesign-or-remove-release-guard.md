---
type: "work-item"
id: "PP-1022"
external_id: "PP-1022"
aliases: ["draft-6vrc83"]
title: "Redesign or remove release-guard"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "ready"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1031"]
blocked_by: ["work-item:PP-1039", "work-item:PP-1043", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1049", "work-item:PP-1063", "work-item:PP-1083"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1017", "work-item:PP-961", "work-item:PP-1058", "work-item:PP-1024", "work-item:PP-1030", "work-item:PP-1062", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1046", "work-item:PP-1064", "work-item:PP-1038", "work-item:PP-1065", "work-item:PP-1034", "work-item:PP-1045", "work-item:PP-1036", "work-item:PP-1019", "work-item:PP-1050"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "release-guard", "gate-change"]
last_updated: "2026-12-27T04:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1022: Redesign or remove release-guard

**Kind**: Story
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

As a contributor waiting on a pull request's CI, I want the critical
path that release-guard's two LTO (link-time optimised) release builds
set to get shorter, by taking the builds off it or running them beside
it, so that feedback waits less on them, while every release-safety
property they check is still checked before anything is released.

`test:integration:release-guard` sets the length of both
`test-integration` jobs, ubuntu and macOS, and so the critical path of
every pull request, yet in three months it was never the only failure
in a run, so it caught no defect another check missed. The
release-guard timing experiment, E1 (PP-1043), found that over 99% of
the lane on ubuntu is those two builds of the five loopback-seamed
binaries (the launcher and the sub-binaries that carry a loopback test
seam), from a warm cache, and estimated each redesign's saving. This
item chooses a design from that evidence, proposes it for the user's
decision, implements it and proves it under the epic's decision rule.
Which design is chosen waits on E1's macOS result, still being
collected; the item does not commit to one before then.

**Who decides.** "The user" is the project owner deciding PP-1014's
gate changes; "the agent" is whoever implements this item, and
recommends but does not decide.

**Gate change.** Under the epic, a design that removes, moves, skips
or weakens a check is a gate change; one that only splits jobs without
changing which leaves run on which OS, such as (d) alone, is not. The
user has approved a gate change here to be proposed and prepared once
E1 has run; merging it needs the user's approval of the design as the
pull request shows it. Whichever design is chosen, this item records it in the
ledger's "Gate change" section, so its release-safety record is in one
place, and shows it to the user, with its evidence, for approval before
it merges.

## Context

Child of PP-1014, group "Stage 1: tuning what exists", the research's
ranked candidate [3]. The epic sets the targets, the decision rule, the
definition of a qualifying run and the guardrails this item is judged
by.

**What release-guard checks.** In its own
`CARGO_TARGET_DIR=cli/target/release-guard`, release-guard builds the
five loopback-seamed binaries twice with `cargo build --release` (thin
LTO, strip, debug assertions on), once without features and once with
`test-loopback`; runs `cargo check --release --keep-going` with debug
assertions off; then byte-scans the builds for the test-loopback marker
(a byte string the seam compiles in) and checks the release launcher's
commit and build stamp. Between them these prove four release-safety
properties, here called the **guarded properties**:

1. **Scan sees the marker.** The marker survives strip and thin LTO, so
   the byte scan finds it in a release binary built with
   `test-loopback`. This is what keeps the prerelease's scan from being
   blind, as it was until #170.
2. **Clean build passes the scan.** A release binary built without
   `test-loopback` carries no marker.
3. **The seam cannot ship.** `compile_error!` fires when any of the five
   seamed crates is checked in release with `test-loopback` enabled and
   debug assertions off.
4. **Release stamping.** The release launcher carries its commit and
   build stamp; since #277 release-guard is the only pull-request check
   of this release-only version stamping.

**The real marker scan.** The prerelease runs
`_assert_no_test_loopback` over every shipped artefact. Release-guard is
a meta-guard, a check that the scan itself works: slimming release-guard
is low-risk only because that scan stays, whatever design is chosen.

**What E1 found on ubuntu** (PP-1043's Findings and the ledger's
`e1-release-guard-ubuntu` iteration, 10 repetitions per arm):

- The restore is warm for all 360 third-party crates; no third-party
  unit compiles. Each run recompiles the 24 workspace crates rust-cache
  prunes (106–161 s), and the five binaries' codegen, LTO and link are
  78–96% of each build.
- The runners fell into two speed groups about 25% apart, and the
  perturbation check's apparent slowdown was the arms' different draw of
  slow runners (within each group the arms agree to −3 s and +11 s).
  E1 predates PP-1063's calibrated speed classes, so its figures are
  estimates, not within-class judgements; this item's own experiment is
  judged within class.
- Estimated savings, labelled estimates:
  - **(b) a canary crate** under the same release profile and marker
    mechanism, plus per-package `cargo check --release`: about
    800–1,050 s off the lane, and `test-integration` shorter by roughly
    500–700 s, since the job then ends with its last other task. It gives
    up building the shipped binaries, so the estimate leaves out how
    property 4 is then checked.
  - **(d) its own job**, in parallel: removes the contention with the
    other integration tasks, 170–280 s of the lane, for 40–45 s of job
    set-up; the critical path shortens by roughly 200–280 s, at the price
    of one more ubuntu job per run, and the new job may then set the
    critical path.
  - **(c) sharing one release target dir with `fixture-size`**: about
    0 s. Different debug-assertion settings give every unit a different
    hash, and the two share only three library crates off the longest
    chain.
  - **(a) making the lane visible** is what E1 itself did; it is not a
    saving.

**What is still open on macOS.** E1's first macOS slug,
`e1-release-guard-macos`, landed 1 baseline and 2 candidate repetitions
before hosted macOS runners stopped taking its jobs. Those suggest
ubuntu's shape (builds 98–99% of the lane, warm third-party crates) but
a far larger contention cost, about 510 s, a third of the lane, and (d)
there costs a macOS job per run against the macOS budget that already
limits real CI. Its re-run, `e1-release-guard-macos-2`, whose
repetitions carry the runner speed probe, is still collecting
repetitions. **E1's macOS result** means that re-run's iteration in the
ledger and its findings on PP-1043, with at least 5 landed repetitions
per arm (the arms PP-1043 calls complete); the first slug's figures stay
provisional.

## Requirements

1. **Choose the design from E1, per OS.** Once E1's macOS result is
   recorded, choose for each OS one of these candidate designs, or a
   named combination of them:
   - (b) a canary crate plus per-package `cargo check --release`
   - (d) release-guard in its own parallel job
   - (e) the full release-guard moved to `main` and a nightly schedule,
     with a cheaper pull-request check, such as (b), or none
   - (f) removal, with each guarded property covered by another check
     named in the design

   "(b) plus (d)" means (b)'s checks run in their own parallel job.
   Options (a) and (c) are not candidates: E1 showed (a) saves nothing
   and (c) about 0 s. Keeping any of E1's diagnostics is out of scope
   here; it would be its own follow-up, judged apart from this change.

   E1's macOS result must inform three things, which the design note
   answers with its figures and run IDs:
   - **Shape.** Whether 3-CPU macOS has ubuntu's shape: builds over 95%
     of the lane, warm third-party crates, no third-party compile. If
     not, the note says what takes the time and which candidate
     addresses it.
   - **Contention.** The macOS contention cost, and so how much of
     macOS's critical path (d), or (b) plus (d), removes beyond (b)
     alone, against the cost of a macOS job per run under the free
     plan's 5 concurrent macOS jobs.
   - **A macOS check of its own.** Whether macOS needs its own
     pull-request release-profile check, or can rely on ubuntu's and
     macOS's `main` runs. This decides only the guarded properties'
     check on macOS; PP-1031 takes it as an input for its wider macOS
     subset.

   The agent recommends; whether a macOS job is worth it and whether
   macOS needs its own check are the user's decisions. Both OSes'
   designs are chosen after E1's macOS result or on the fallback, never
   before, since the third question depends on ubuntu's design and the
   macOS figures may change ubuntu's design too. The user decides each
   OS's design on the agent's recommendation. "Taking ubuntu first" is a
   choice of delivery order only: ubuntu then merges before macOS.

   **Fallback.** If PP-1043 records macOS as incomplete under its
   Time-box (the time-box runs out, or E1 stays paused or waits on a
   harness fix for more than five working days), or no macOS repetition
   under `e1-release-guard-macos-2` for five working days, counted from
   when every blocker but PP-1043 is done and restarted by each landing,
   the agent recommends a macOS design from the provisional figures and
   run IDs, the landed repetitions of both macOS slugs, each reported
   separately and not pooled, instead of a complete result, and the
   user decides on that basis. The user's dated decision then also
   names, in advance, the macOS judging figure and threshold of
   Requirement 5. A user decision to extend PP-1043's
   time-box defers the fallback until the extension ends.

   **Split rule.** If the chosen design combines parts that could merge
   separately, such as (b) on pull requests plus (e) on `main` and
   nightly, or if the user takes ubuntu first, the agent raises each
   further part (on the ubuntu-first path, macOS) as a sibling item
   under PP-1014, related to this one, before implementation starts.
   Each carries this item's Acceptance Criteria for its own part, and
   the blockers relevant to it; a consumer this item blocks whose work
   touches that part's OS or pipeline is also blocked by the sibling.
   This item's criteria then cover only the part it keeps, which the
   design note names, and "each OS" in them means each OS this item
   delivers.
2. **Keep release safety.** Each guarded property is still checked, by a
   named check, on every path to a release: as a check required for
   merge on pull requests, or in a `main` job that the prerelease job
   depends on, so that a failing check stops the prerelease publishing.
   The paths to a release include at least `main.yml`'s prerelease and
   release jobs. A nightly run alone is not a path to a release. A
   property may leave pull requests only as part of the approved gate
   change, and is never dropped. The prerelease's
   `_assert_no_test_loopback` scan over every shipped artefact stays
   unchanged in what it scans.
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
      recorded, dated, before the experiment of Requirement 5 is pushed. There
      is one design note, in the Notes of the first ledger iteration
      Requirement 5 records; any other OS's iteration points to it by slug. It
      is written as a list of items, as the ledger's Notes require, each
      decision and reason one item. The design note gives the chosen design
      per OS; the answers to Requirement 1's three macOS questions, or the
      fallback's figures and the user's decision; which guarded properties
      each candidate checks and how the others would be checked, property 4
      under (b) in particular; any predicted change to merge-to-prerelease
      time as a range in seconds (0–0 s for a design that leaves `main`
      untouched), read with PP-1046's figures; how PP-1063's speed
      calibration, which groups repetitions by their
      `test:integration:release-guard` figure (the **calibration figure**),
      keeps an equivalent under the design, and whether that change is in
      scope here or a sibling under the split rule; each check left exactly as
      before, with the task, environment and target dir that show it
      unchanged; and why each other candidate was rejected. It also records,
      with a run ID, the restore state of release-guard's cache (full match or
      not, third-party units compiled) in a recent `main` or pull-request run,
      so E1's warm-restore premise is re-checked before any prediction is
      recorded.
   2. The gate change is recorded in the ledger's "Gate change" section
      using its template. Since the template allows no text outside its
      fields, its **Replaced by** field carries each guarded property's
      check, the pipelines and jobs it runs in, the paths to a release,
      and the design note's iteration slug; the other fields list the
      baseline references and checks it removes, replaces or moves, or
      `none`, as for (d) alone.
   3. The pull request description shows the same design, and the pull
      request is not merged until the user has approved it, by an
      approving review or a dated line in the design note.
5. **Prove the saving under the decision rule.** Run the change through
   the experiment harness and judge it with the PP-1063 decision rule,
   within speed class with the 2 s regression floor. The jobs under test
   are `test-integration` and every pull-request job the design adds or
   changes. A job the design adds or changes on `main` is judged instead
   by a named run and the **merge-to-prerelease comparison**: the
   elapsed time from a merge commit's push to its prerelease publishing,
   measured as PP-1046 measures it, over the 8 qualifying `main` runs
   after merge against the 8 before. It is a regression if the median
   after exceeds the median before by more than the design note's
   predicted change, at its upper bound, plus 2 s, unless a change
   outside this item explains it. A nightly job is judged by a named run
   only. The iteration also records each run's pull-request critical
   path, its slowest required job, on both sides, and names any job
   outside the jobs under test that is longer than the candidate side's
   figure.
   Before the experiment is pushed, record the iteration per OS in the
   ledger with:
   - **the saving figure**: within a class, on the baseline side
     (the experiment's baseline arm, or the 8 qualifying runs before
     merge), `test-integration`'s median; on the candidate side (the
     candidate arm, or the 8 after merge), the largest median among the
     jobs under test. The saving is the baseline side's value less the
     candidate side's. The iteration also records which job is expected
     to be largest after the change.
   - **the prediction**: the saving, as a range. For (b) or (d)
     where E1 gives a job-level estimate for that OS, that range (on
     ubuntu, 500–700 s for (b), from `test-integration`'s shortening,
     and 200–280 s for (d), from the critical path's), not the lane
     estimate. Otherwise, including macOS where E1 gives only lane
     figures, a range derived in the design note from E1's per-phase
     figures and approved by the user.
   - **the falsifier**: within any judged class, the saving, in the
     experiment or in the pull-request comparison, falling below the
     prediction's lower bound, the same bound in every class unless the
     design note derives one per class from E1's figures within speed
     groups.

   Each job the design adds restores, during the experiment, a warm
   cache entry that matches what it will restore after merge; the design
   note names it; if it has its own cache key with no `main` entry,
   its experiment needs a saving push, which waits on cache headroom
   (PP-1017 or another tidy-up). A new or renamed task is judged against
   the baseline task the design note maps it from.

   There are two post-merge comparisons: the **pull-request
   comparison**, of the saving figure over the next 8 qualifying
   full-suite
   pull-request runs against the 8 before merge, and, if the design puts
   a check on `main`, the merge-to-prerelease comparison. For each
   comparison separately, if no class is judged, the iteration records
   each side's runs per class and takes further qualifying runs; after
   ten working days from merge without a judged class, the counts and
   run IDs go to the user, whose dated decision closes or extends that
   comparison. If, after five working days in which hosted macOS runners
   take jobs (the **experiment clock**), a macOS arm of the experiment
   still lacks 5 runs in every class, the per-class counts and run IDs
   go to the user, whose dated decision names the figure and threshold
   macOS is judged by (the **macOS judging figure**). A day counts when
   the harness's run records show a hosted macOS runner took one of its
   jobs; the clock starts when the experiment is pushed.
6. **Keep `default` mirroring CI.** If the design adds, moves or
   schedules a job, `mise run` (the bare default task) still runs every
   check CI runs, coordinated with PP-961.

## Acceptance Criteria

- [ ] Before the experiment was pushed, the design note existed with
      every item Requirement 4 lists, including either the answers to
      Requirement 1's three macOS questions with E1's macOS figures and
      run IDs, or, on the fallback, the provisional figures and run IDs
      and the user's dated macOS decision; and the user's dated
      decisions on it were recorded. If the split rule applied, the
      sibling items exist and are named in the design note.
- [ ] The gate change entry's **Replaced by** field names each guarded
      property's check with its pipelines and jobs, the paths to a
      release, and the design note's iteration slug. The pull request
      description shows the same design, and the user's approval is
      recorded, as an approving review or a dated line in the design
      note, before the merge commit.
- [ ] For each check the gate change entry maps a guarded property to,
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
      environment unchanged, or changes only which job runs them.
- [ ] If a canary stands in for the shipped binaries, tests show the
      fidelity check of Requirement 3 failing on each canary that
      differs in one attribute: opt-level, LTO, strip or codegen units
      from the prerelease reference; debug assertions, or one part of
      the marker mechanism, from the guard reference. It also fails on a
      canary that carries the marker by a path other than the shared
      seam code, when only the prerelease's `CARGO_PROFILE_RELEASE_*`
      overrides change and the canary's build does not pick the change
      up, and when only the seamed crates' own release settings change
      in a way the canary does not inherit. It passes on a canary that
      matches in every attribute, and when a shared workspace release
      profile, or the prerelease's overrides, change for both. A named
      post-change run shows the fidelity check running and passing in
      the same lane as the canary, on each OS the canary runs on.
- [ ] For each guarded property, in every path to a release the gate
      change entry lists, which include `main.yml`'s prerelease and
      release jobs, either a failing check stops the job: it reaches the
      check through `needs`, directly or transitively, with no `if:` on
      that chain that lets it run after a failure, or a test or named run
      shows it skipped when the check fails; or the check is required for
      merge on
      pull requests, shown by the required-checks list from the branch
      protection or ruleset, recorded in the ledger iteration with a
      date no later than the merge commit's.
- [ ] The prerelease's `_assert_no_test_loopback` step scans the same
      set as before: the last prerelease run before merge and the first
      after, both named by run ID in the ledger, show the scan over each
      asset attached to their prerelease, and the two asset lists match
      or each difference is explained by a change outside this item.
- [ ] Before the experiment was pushed, the ledger iteration per OS
      recorded the saving figure, the prediction and the falsifier of
      Requirement 5 and the design note, shown by a pushed commit
      holding all of them, timestamped before the experiment's first
      run.
- [ ] Under the PP-1063 decision rule, the experiment's candidate is
      accepted on each OS: in every judged speed class, the median of
      each job under test is below the baseline `test-integration`
      job's minimum in that class; no regression (a job more than 2 s
      above its baseline's maximum, an added job's baseline being
      `test-integration`; a task more than 5% and more than 2 s up; a
      crate count more than 5% up); no task failing; and no lane's test
      count falling once the gate change entry's mappings are applied.
      Each job the design adds restored a full-match warm entry in every
      repetition, shown by its `measure:ci-run` record, or the iteration
      records the cold restore and the user's approved way to judge it.
      A macOS arm that reaches 5 runs per class is judged by this rule;
      only one that stays below them, once the experiment clock runs
      out, is judged by the macOS judging figure, the one the user named
      on the fallback if any, unless the user's experiment-clock
      decision replaces it. In each judged class the experiment's
      saving is recorded against the falsifier; if it falls below the
      lower bound, the iteration's Decision records the shortfall and
      the pull request waits on the user's dated decision.
- [ ] The experiment iteration and the pull-request comparison record,
      with run IDs, the median pull-request critical path per class on
      both sides. If a job outside the jobs under test caps the
      critical path's fall below the prediction's lower bound, the
      iteration's Decision records the gap and the pull request, or
      after merge the iteration, waits on the user's dated decision.
- [ ] For each OS this item delivers, a named post-change run shows each
      check the design note assigns to that OS running and passing on
      that OS's runner, or the design note records the user's decision
      that the OS relies on another OS's or `main`'s runs.
- [ ] `measure:check-coverage` (PP-1049) over named post-change
      pull-request and `main` runs reports no baseline reference or
      check lost that the gate change entry does not account for. If
      release-guard moves to `main` and nightly, a named `main` run and
      a named nightly run show it running and passing there.
- [ ] If the design changes what PP-1063's calibration reads, a named
      run shows `measure:calibrate-speed` grouping repetitions by the
      calibration figure the design note names, with its Runner speed
      calibration entry's Result `holds`, or the user's dated decision
      accepting the result it has. The design note names the
      calibration's classifying part.
- [ ] After merge, the next 8 qualifying full-suite pull-request runs
      are compared within speed class with the prediction and with the 8
      qualifying full-suite
      runs before merge, and the result is recorded in the ledger's
      iteration, which stays open until a class is judged. If the design
      puts a check on `main`, the merge-to-prerelease comparison of
      Requirement 5 is recorded in the iteration, and any regression in
      it counts as a shortfall. Each comparison is judged, or closed or
      extended by the user's dated decision under Requirement 5. On a
      shortfall, by the falsifier or by a
      regression, a revert is proposed and the item stays open until the
      user's dated decision on it is recorded in the iteration.
- [ ] `mise run` exits 0. If the design adds, moves or schedules a job
      or a `mise run` task, the pull request description lists each such
      task with the task under `default` that runs it.

## Open Questions

Each is settled in the design note, after E1's macOS result or on the
fallback, and before the experiment is pushed:

- Which design for each OS (the user's decision, on the agent's
  recommendation).
- Whether a macOS job per run is worth its cost (the user's decision).
- Whether macOS needs its own pull-request release-profile check (the
  user's decision).
- Whether ubuntu merges first (the user's decision).

## Dependencies

- Blocked by:
  - PP-1043 (E1, in progress), whose macOS result the choice waits on.
  - PP-1063 (judging within speed class, in progress; its first ubuntu
    calibration failed and its second held), the decision rule every
    timing claim here is judged by. Any job the design adds carries
    PP-1063's runner speed probe and PP-1045's CPU-count step.
  - PP-1049 (the coverage check, done).
  - PP-1015 (the experiment harness and ledger, done).
  - PP-1083 (re-running a failure outside the measured lane), which
    its next macOS slug waits on.
  - PP-1039 (the self-correcting cargo cache), PP-1020 (the CI timing
    tool) and PP-1027 (the baseline inventory), all done. Per PP-1039,
    any new per-package `cargo check` call goes through its helper, and
    any new rust-cache job joins its guarded job list.
- Conditionally blocked by:
  - PP-1058, if the design moves release-guard into a workflow other
    than `main.yml` on pull requests or `main` pushes, since the
    coverage check reads only `main.yml` until then.
  - A harness item, if the harness cannot judge more than one job under
    test; this is confirmed while the design note is written, and the
    change goes into PP-1064 if it is in flight, or a new item;
    whichever carries it blocks this item and merges to `main` before
    the experiment is pushed.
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
    re-checks E1's warm-restore premise.
  - PP-1064 restructures the experiment harness; any harness change this
    item needs is coordinated with it.
  - PP-1038 runs the stage 1 loop, to which this item's iteration
    belongs.
  - PP-1036 runs the merge-to-release loop; a design that lengthens
    `main`'s path to the prerelease reports the change to it.
  - PP-1065 restructures the calibration code; any change to what
    calibration groups by is coordinated with it.
  - PP-1034 probes macOS runner labels and sizes; if it lands before the
    design note, the note re-checks that E1's macOS figures match the
    runners `test-integration` uses.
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
  - PP-961 keeps `default` mirroring CI.
- Preconditions outside the tracker: hosted macOS runner capacity,
  which left 8 of E1's last 9 macOS repetitions unrun; the experiment
  gate's macOS budget and the organisation's Actions budget; enough cache
  headroom that `main`'s warm entries are not evicted; the GitHub token
  the harness pushes with; and the user, as repository admin, updating
  the required checks in branch protection or the ruleset for any check
  the design adds, renames or moves, in step with the merge. The macOS
  experiment may span several UTC days.

## Assumptions

- E1's ubuntu estimates rest on 10 repetitions per arm read across
  speed groups; the item's own experiment, judged within class, is what
  decides the saving.
- ubuntu is judged within PP-1063's calibrated classes. macOS has no
  calibration, so it is judged as one class covering every figure,
  unless a macOS calibration lands first.
- The experiment harness can push and judge an experiment with more than
  one job under test, including a job the candidate adds. If not, the
  conditional blocker in Dependencies applies, since the harness
  refuses a candidate that changes it.
- PP-1063's probe is on `main.yml` long enough before merge that the 8
  qualifying pre-merge runs carry probe figures; where they do not, the
  post-merge rule of Requirement 5 keeps the iteration open.
- A pull request's first push restores `main`'s cache entries, as an
  experiment does, so the warm restore E1 measured is what most pull
  requests see.

## Drafting Notes

- Expected saving from the research, before E1: 8–11 min ubuntu, 8–16 min
  macOS on the integration critical path. E1's ubuntu estimates above
  supersede it for ubuntu.
- Fixture tests are required only for checks that newly carry a guarded
  property, so the item rewrites the guard without also hardening
  checks it leaves alone.
- Candidates keep E1's letters (b) and (d); (e) and (f) are this item's
  labels for the two options E1 did not letter.
- (d)'s critical-path saving (200–280 s) is E1's estimate for the pull
  request as a whole: the lane's contention goes, and the new job's
  40–45 s of set-up runs in parallel with `test-integration`'s.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
  (Gate-change decisions, qualifying runs, Decision rule, Guardrails)
- E1: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`
  (Findings, PP-1022's options (a)–(d), Time-box)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md` (the
  `e1-release-guard-ubuntu`, `e1-release-guard-macos` and, once
  recorded, `e1-release-guard-macos-2` iterations; the Gate change
  template)
- Decision rule: `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Coverage check: `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
- Merge-to-prerelease figures: `meta/work/PP-1046-estimate-the-release-time-from-prerelease-runs.md`
- Landed repetitions: `meta/work/PP-1062-count-a-repetition-as-landed-only-when-its-job-ran.md`
- Coverage across workflows: `meta/work/PP-1058-judge-runs-of-the-workflows-an-experiment-moves-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (release-guard in the integration job; cost against value)
- Timing experiment findings (E1): `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "After PR #335" (where the lane's time goes, what it costs
  each pull request in runner time, and the job's distance from the
  critical path, which bear on options (b) and (d)), and "Thin LTO,
  before PR #335 (history)", "PP-1022's options (a)–(d)"
