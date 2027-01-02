---
type: "work-item"
id: "PP-1014"
external_id: "PP-1014"
aliases: ["draft-teqvg2"]
title: "Get fast, trustworthy CI feedback across the whole pipeline"
date: "2026-12-16T19:11:15+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "in-progress"
kind: "epic"
priority: "high"
relates_to: ["work-item:PP-953", "work-item:PP-955", "work-item:PP-961", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-953"
tags: ["build-system", "performance", "ci"]
last_updated: "2027-01-02T13:21:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1014: Get fast, trustworthy CI feedback across the whole pipeline

**Kind**: Epic
**Status**: In Progress
**Priority**: High
**Author**: Toby Clemson

## Summary

As a contributor, I want CI to tell me quickly and reliably whether a
change is good, from the push of a pull request through to a published
prerelease and release, so that I can act on the result in the same
sitting. This epic covers the whole pipeline: pull requests, pushes to
`main`, prerelease and release. It sets staged, measurable targets, builds
the measurement and experiment tooling to judge changes against them, and
defines an improvement loop that long-running agents can run within the
repository's own skills and workflows. Any lever is open, including
splitting jobs, changing caching and changing the build system, provided
confidence is kept.

## Context

PP-953 met its local build target but not its CI target, which moved here.
The codebase research for this epic,
`meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`, measured
the whole pipeline in mid-December. Its key facts:

- **Pull requests.** A pull request alone waits about 37 minutes for `CI
  passed`; the median, including runs started together, is 48.5 minutes.
  These and the merge-to-prerelease figure below are wall-clock times that
  include queueing, unlike the targets.
  The macOS integration job finishes last in most runs. Inside both
  integration jobs, `test:integration:release-guard`, with its two LTO
  release builds, sets the job's length.
- **macOS runners.** `macos-latest` comes with 3 or 5 CPUs. macOS
  integration takes a median of 30.7 minutes on 3 CPUs and 12.1 on 5. The
  free plan allows 5 concurrent macOS jobs and 20 jobs in all across the
  organisation, and each pull-request run asks for 3 macOS jobs and 15 in
  all. Queueing often
  costs more than execution.
- **Caching.** The rust-cache key does not hash `cli/Cargo.toml`'s
  `[profile.*]` sections, and an exact hit is never re-saved. Since a
  profile change on 12 December, every pull request based on `main`
  restores a full match and then recompiles 120–670 third-party crates per
  Rust lane (proven). Cache storage is 270.7 GB against a 250 GB limit, so
  eviction is active.
- **Merge to prerelease** takes a median of about 2h19m:
  - about 28 minutes re-running every test and check on `main`
  - about 95 minutes cross-compiling the whole `cli` workspace for four
    targets one after another on a single macOS runner
  - 7–9 minutes uploading about 1.2 GB of release assets

  7 of 29 recent prereleases failed at the push after about 90 minutes,
  because `main` had moved.
- **Release.** No release has run on the current pipeline. Its job runs
  the prerelease's full build and cross-compile (`prerelease:prepare`)
  twice, so it would take an estimated 3–4 hours.
- **Value against cost.** `release-guard` caught nothing in three months.
  Most macOS-only failures were flakes. Time-driven policy checks (npm
  audit, RUSTSEC, review-by dates) alone failed 196 jobs unrelated to the
  change, across pull-request and `main` runs, and flakes failed more.
- **Measurement.** No tool pulls CI timings today; PP-953 and this epic's
  first draft took their figures by hand.

Two conditions limit how freely agents can experiment:

- **Release secrets.** The releaser App key and the signing key were
  repository-level, so any same-repository branch run could read them. PR
  #301, merged, moved them to a `publish` environment that only `main` may
  deploy to, and the repository-level copies are deleted. Prerelease
  v1.24.0-pre.125 succeeded through `publish` on 17 December 2026; one
  more prerelease after the deletion confirms that nothing still reads
  the old copies.
- **Actions budget.** Runner minutes are free for this public repository,
  but cache storage beyond the free allowance is billed. The organisation's
  Actions budget is $50 a month with further usage prevented, and it is
  shared with a private repository. At the current rate it runs out between
  22 and 28 December, after which the GitHub Actions cache becomes
  read-only. The user will raise the organisation's budget when it is
  needed. The cache plan below should cut cache storage from about $17 to
  about $6 a month, a saving of about $11.

## Requirements

### Goals and targets

Every target is judged on execution time: from each job's start to its
end, excluding time queued for a runner or for the release lock (the
`accelerator-release` concurrency group). Where jobs run in sequence,
their execution times add along the critical path. Targets are judged on
runs whose macOS jobs got the guaranteed 3-CPU runner; runs on 5-CPU
runners are recorded separately as bonus data.

A **qualifying run** is one whose required jobs all completed, whose macOS
jobs all ran on 3-CPU runners, and which ended green. For pull-request
targets it is a pull-request run; for the merge target it is a `main` run
with its prerelease. Other runs are left out rather than breaking a streak
of consecutive qualifying runs. A change's prediction is checked against
qualifying runs of the pipeline the change affects.

A **full-suite run** is a qualifying pull-request run in which every suite
runs; a **skipping run** is one in which at least one suite is skipped
because its result is already known. Stages 1 and 2 are judged on
full-suite runs only. Stage 3 is reported as two figures, one for each
kind of run, each with its own target. Each kind's streak is counted over
that kind's runs only. A pull-request label disables skipping, so a
full-suite run can always be forced.

A stage's targets **hold** when its acceptance criterion is met: the
median of 8 consecutive full-suite runs is under the stage's threshold
for stages 1 and 2, and both of stage 3's medians meet their thresholds.
The user may instead **close a stage below its target**, for example after
declining a gate change it needed or when it plateaus; the shortfall is
recorded in the experiment ledger, and the stage's criterion then counts
as met. The same applies to the merge-to-prerelease target. A stage's
**window** runs from the user starting its loop until the stage closes.

The ranges below are aims; the thresholds in the acceptance criteria are
binding, except the release time, which is a recorded estimate.

- **Pull-request feedback.** The time until every required check is green,
  in three stages:
  1. about 12 minutes, from tuning what exists
  2. about 8 minutes, from restructuring jobs, builds and caches
  3. 3–5 minutes on skipping runs, from not running work whose result is
     already known, for example result reuse or path-based suite skipping,
     while full-suite runs keep stage 2's 8 minutes
- **Merge to prerelease.** From the merge push to the published
  prerelease, ideally under 15–20 minutes.
- **Release.** From approval to the published release, 10–15 minutes, best
  effort. A release cannot be run on demand, so its time is estimated from
  the prerelease measurements and confirmed when one runs.
- **Trustworthy results.** A red run means the change is wrong: no
  prerelease is lost to a race with `main`, and flakes and time-driven
  failures stop failing unrelated pull requests.
- **Measurable progress.** Every change is judged with a CI timing tool and
  targeted experiments, not by hand. The two urgent fixes, the cargo cache
  fix [1] and the prerelease race fix [2], are the only exceptions: they
  may merge before the tool exists, judged against the runs listed in the
  research's "Reference runs" appendix.
- **Autonomous improvement.** Long-running agents can run the improvement
  loop below without supervision, short of merging.

### Confidence principles

The principles below say which gate changes may be proposed. The user's
decisions on the candidate gate changes follow them.

- Cross-platform confidence is kept. macOS is the primary platform and its
  coverage stays, except where the user approves a gate change.
- A platform-sensitive subset of macOS tests on pull requests is
  acceptable when it comes from pushing tests down from integration to unit
  level, which is preferred, with the rest still running on macOS
  elsewhere.
- Path-based suite skipping on pull requests is acceptable, provided the
  full set still runs on `main`.
- Time-driven checks may move to a schedule where that makes sense.
- `release-guard` may be changed or removed.
- Extremely expensive, low-value suites may be put forward for replacement
  by a different approach or granularity.
- Every gate change is proposed for the user's decision, with its evidence,
  and never made unilaterally. A gate change is anything that removes,
  moves, skips or weakens a test or check.
- A **lane** is one `mise run test:*` leaf on one OS. Splitting or merging
  CI jobs without changing which leaves run on which OS is not a gate
  change.
- Per-lane test counts do not fall except through an approved gate change.
  Coverage is judged against the **baseline inventory**: every test and
  check by identity, with the platforms it runs on, and per-lane test
  counts, recorded
  from named pull-request and `main` runs before any improvement other
  than [1] and [2] merges. Moving a test to another lane or level is a gate
  change like any other. Each approved gate change that moves or rewrites
  tests records which baseline tests its replacements cover, so a test
  that moves lane or level still counts, and lane counts are compared
  after applying those mappings.
- A baseline test that a later change that is not a CI change removes or
  renames counts as accounted for when the commit that removed or renamed
  it is named and is not a CI change (the user's decision, 21 December
  2026). Coverage against the baseline is checked with the coverage check
  built from the CI timing tool's records, never by hand mapping.

### Gate-change decisions

The user decided which candidate gate changes go ahead:

- **Approved to propose and proceed:**
  - redesigning or removing `release-guard` [3], once the release-guard
    timing experiment (E1) has run
  - moving time-driven policy checks to a schedule plus `main` [10]

  The concrete change is still recorded in the ledger with what replaces
  it and the baseline tests its replacements cover.
- **Needs a persuasive evidence case first:** path-based suite skipping
  [16] and the platform-sensitive macOS subset on pull requests [19]. No
  implementation starts until the case has been presented to the user and
  accepted. The case gives:
  - the measured saving on the critical path, from experiments under the
    decision rule
  - a mapping from every baseline test to where it still runs, showing no
    coverage is lost on `main`
  - an analysis of past failures: which failures the narrower pull-request
    set would have missed, and how late `main` would have caught them
- **Not proposed now:** coverage on ubuntu only [9] could work in future
  and stays a noted option. It conflicts with PP-955, which requires
  coverage on both platforms, so taking it up would revisit PP-955 too.

### Constraints and non-goals

- No paid or self-hosted runners. Paid caching is in scope if cheap; extra
  GitHub Actions cache storage is already paid for. sccache on Cloudflare
  R2, at about $2–6 a month, is adopted only if sccache's free GitHub
  Actions backend reaches its limits (see the cache plan).
- Merge commits stay. There is no merge queue and pull requests need not be
  up to date with `main`, so `main` cannot reuse a pull request's results
  by tree equality alone.
- Only the Apple SDK requires macOS for cross-compiling; the other targets
  may build elsewhere.
- Queue time is outside the targets, because it depends on GitHub's runner
  supply. Reducing the macOS and total job demand per run still counts as
  progress, and queue time is reported alongside execution time.
- The local warm no-op `default` target, which PP-953 met, is not a goal.
  `default` keeps mirroring CI (ADR-0050), so CI-only restructuring stays
  coherent with it.

### Measurement approach

- **CI timing tool.** An offline tool that reads a run through the GitHub
  API and records:
  - per job: queue and execution time, steps, runner OS and CPU count
  - per task: durations and third-party crate compile counts
  - per lane: the identities and count of the tests run
  - per failed job: the failing task or test, and its cause matched against
    named signatures, such as a rejected push or a policy check
  - rust-cache key and hit state
  - the critical path to `CI passed`, and from merge to prerelease

  It compares a baseline set of runs with a candidate set. It reuses the
  local build-measurement code where it fits (the log timeline parsers and
  comparison logic) and costs no CI minutes. Its one workflow change is
  that every job reports its CPU count, so records can be stratified; that
  change merges before the baseline inventory is recorded.
- **Stratification.** Comparisons are made within one OS and runner-size
  stratum and, within it, one runner speed class, set by a speed probe
  that every experiment repetition and every measured `main.yml` job
  runs, against a checked-in calibration (PP-1063). Per-task timings and
  compile counts, which are less noisy than job wall time, are preferred
  where they show the effect.
- **Experiment harness.** A branch-only workflow, triggered by pushes to
  `ci-experiment/**`, that runs only the jobs under test, with a
  repetitions matrix and paired arms from the same base commit. Experiment
  caches restore from `main` but never write to its entries. A test pins
  that no experiment workflow contains release jobs, declares a
  secret-holding environment or references a release secret. A separate
  check pins that experiment workflows save caches only under their own
  key prefix.
- **Decision rule.** Each speed class in which both arms have at least 5
  runs is judged on its own; a class with fewer in either arm is reported
  as too thin and never pooled. A candidate is accepted when at least one
  class is judged, in every judged class its median is below the
  baseline's minimum in that class, no lane's test count falls, no task
  fails in any of its runs, and it causes no regression in any judged
  class. A regression is noise-aware, mirroring the acceptance rule: for
  a job, the candidate's median more than 2 s above the baseline's
  maximum in the class; for a per-task timing, a rise in its median in the
  class of both more than 5% and more than 2 s; for a third-party crate
  compile count, a rise of more than 5% in its median in the class.
  Before merge, a regression rejects the candidate. After a change
  merges, the next 8 qualifying runs are compared with its prediction and
  with the 8 qualifying runs before the merge, judged within class in the
  same way; a regression against those earlier runs is recorded in the
  ledger as a post-merge shortfall, and a revert is proposed to the user.
  PP-1017 alone is judged within the stratum by the pooled rule from
  before PP-1063, with no 2 s floor, as PP-1063's calibration may depend
  on it; its ledger entry says so. A repetition job the harness set
  aside for its one re-run, because it failed in a baseline run only on
  tests outside the slug's measured lanes, in its task step, with a
  failing test named for each failing task and each measured lane shown
  to have passed, is not one of an arm's repetitions. At most 3
  repetitions of a slug are set aside; every candidate failure, timeout,
  set-up or probe failure, failing measured lane, unreadable failing task
  or test, and a re-run's failure still rules the slug out. A set-aside
  job's figures are used in no figure the harness or
  `measure:compare-ci` reports. The README's **Failed repetitions**
  states the full rule.
- **Experiment ledger.** One document under `meta/` records every
  iteration of the improvement loop: the hypothesis, predicted saving and
  falsifier, the experiment run IDs, the decision and measured saving, and,
  for a merged change, the post-merge comparison. An iteration is complete
  once its decision is recorded and, if merged, its post-merge comparison.

### Cache plan

Confirmed by the user:

1. Delete the stale `main` rust-cache entries once, now.
2. Save the Rust cache only on `main`; pull requests restore only.
3. Experiments save under their own key prefix, within a 20 GB quota.
4. Do not adopt sccache on Cloudflare R2 yet. First try sccache's free
   GitHub Actions backend as an experiment, and move to R2, at about $2–6
   a month, only if that backend reaches its limits.

The plan should cut cache storage from about $17 to about $6 a month.

### The improvement loop

Long-running agents improve CI in a repeating loop, using the repository's
own skills and workflows: research, plan, review, implement and validate,
then raise a pull request that the user merges.

1. **Measure.** Pull recent pull-request and `main` runs with the CI timing
   tool. Find the critical paths, the largest contributors by task, OS and
   runner size, queue against execution time, cache health and the flake
   rate.
2. **Pick.** Choose the change with the largest expected saving on a
   critical path per unit of effort, from the candidate workstreams or new
   evidence. Record a hypothesis in the experiment ledger, with its
   predicted saving and the result that would falsify it.
3. **Test.** Push a `ci-experiment/<slug>` branch that runs the smallest set
   of jobs that shows the effect, with enough repetitions for the decision
   rule. Use ubuntu as a proxy when the mechanism does not depend on the
   platform.
4. **Decide.** If the decision rule passes, carry the change through the
   normal research, plan, review, implement and validate skills to a pull
   request that states the measured effect. If it fails, record the result
   and move on.
5. **Re-measure.** After the user merges, compare the next 8 qualifying
   runs with the prediction and record the outcome in the ledger.

The loop then starts again from the new measurements. It runs one stage
at a time: each stage has its own bounded loop, done when that stage's
targets hold or the user closes the stage below its target, and the user
starts each new stage's loop. Merge to release has a bounded loop of its
own, done when the merge-to-prerelease and prerelease race criteria hold
over 8 qualifying merges or the user closes it below target; the release
estimate is recorded but does not hold the loop open.

**Guardrails.**

- Agents may push branches, trigger runs, open pull requests, change
  workflows and delete experiment caches; other caches only as the cache
  plan allows. They never merge, push to `main`, approve an
  environment or run a release job.
- A gate change is proposed, with its evidence, in the ledger and a pull
  request for the user's decision; an agent never makes one on its own
  judgement.
- `mise run` is green locally before any pull request is raised.
- Experiments yield to real work. A real run is any run in this
  repository that is not an experiment. An agent pauses new experiments
  while any real run has a job queued for more than 3 minutes, while a real
  run has a macOS job queued or running, or while 3 or more real runs are
  in progress.

**Budget** (confirmed by the user):

- at most 1 macOS experiment job at a time, or 2 off-peak. Off-peak is
  judged by the live queue, not the clock: no real run has been queued or
  in progress for the last 30 minutes.
- at most 5 concurrent experiment jobs in all
- at most 60 experiment runs a day, and at most 2 in flight. Each macOS
  attempt is one run, so a 10-per-arm macOS experiment needs about 20;
  runner minutes are free for a public repository, and the other gate
  rules keep runners for pull requests and real `main` runs
- no limit on macOS job-hours: the repository is public, so its runner
  minutes are free, and the rules above and the pause rule already keep
  macOS runners for pull requests and real `main` runs
- experiment caches restore only from `main`; experiments that save use
  their own key prefix, within a 20 GB quota
- at most 1,000 GitHub API requests an hour

**Stopping rules.** An agent stops and reports when:

- the current loop's targets hold; that loop is then done, and the next
  loop begins only once the user acknowledges the report
- three consecutive hypotheses fall within noise, that is, each
  candidate's median was not below the baseline's minimum
- the next candidate needs a gate change, paid capacity or an ADR-level
  design decision, until the user decides
- the day's budget is spent, until the next day
- a precondition lapses, for example the Actions cache becomes read-only

### Preconditions for free agent iteration

- The release secrets are read only from the `publish` environment, and
  the repository-level copies are deleted. Met: PR #301 merged and the
  copies are deleted; one prerelease after the deletion remains to
  confirm it.
- The organisation's Actions budget keeps the cache writable. The user
  will raise it when it is needed.
- The CI timing tool and the experiment harness, with its guard test and
  cache-prefix check, exist.

### Candidate workstreams

Each workstream is a skeleton child, named by its ID, to be detailed with
`/refine-work-item`. The children are grouped by the target they serve.
Each child closes on its own deliverable and measured effect; each group's
loop child closes against the group's target. Every acceptance criterion
below maps to at least one child. Numbers in brackets refer to the
research's ranked list; "after" names the candidates each one depends on,
from the research's "Depends on" column. Gate changes are marked; every
one is proposed for the user's decision.

External preconditions, tracked under Dependencies rather than as
children:
- Scope the release secrets to the main-only `publish` environment and
  delete the repository-level copies. Met (PR #301 merged); one prerelease
  after the deletion remains to confirm it.
- Keep the organisation's Actions budget high enough that the cache stays
  writable; the user will raise it when it is needed.

**Tooling and preconditions.** Closes against the criteria for the CI
timing tool, the experiment harness, the baseline inventory and coverage
against it. Every improvement except [1] and [2] waits for this group's
tool, inventory and harness. The harness in turn needs a writable cache.
- PP-1045: Make every CI job report its CPU count and every test
  lane name its tests, before the tool and the baseline inventory.
- PP-1020: Build the CI timing tool. Refinement: it includes the accuracy
  check, and maps each reference figure to a tool output.
- PP-1046: Estimate the release time from prerelease runs, with the
  tool, before the release items that are judged on it.
- PP-1029: Read the reference runs' logs into tool records, or
  archive them under `meta/`, before the earliest expires in mid-February
  2027.
- PP-1050: Qualify a `main` run on its prerelease, not on its release
  approval, before the baseline inventory gathers its `main` runs.
- PP-1051: Build the baseline inventory model and generator: the shared
  module that writes and reads the inventory and the offline `measure:`
  task that regenerates it. After the CI timing tool; before the baseline
  inventory and the coverage check.
- PP-1027: Record the baseline inventory with it before any
  improvement other than [1] and [2] merges.
- PP-1049: Check coverage against the baseline inventory: given the
  inventory, the ledger's gate-change mappings and a set of runs' records,
  list every baseline test and check no longer running on its platforms,
  on pull requests or on `main`. After the baseline inventory and the CI
  timing tool; before the first gate change merges ([3], [10]) and the
  evidence cases for [16] and [19].
- PP-1015: Build the experiment harness, its guard test and its
  cache-prefix check, following the cache plan, and create the experiment
  ledger. Refinement: the guard derives its secrets and
  environments from the real workflows, and each check is shown failing on
  a violating fixture.
- PP-1063: Judge experiment arms within a measured runner speed class:
  a speed probe in every experiment repetition and measured `main.yml`
  job, a checked-in calibration, per-class comparison and per-class
  top-up. Before PP-1022's option comparisons, the improvement loops and
  every improvement but PP-1017 are decided by the rule; PP-1017 is not
  blocked, as PP-1063's calibration may need it to restore warm caches.
- PP-1075: Classify runner speed on what job time actually depends
  on, so that arms judged within one class ran on runners of matching
  multi-core speed. Its offline search over measures the record already
  holds found none that qualifies, so the ubuntu calibration stays as
  PP-1063 committed it.
- PP-1076: Make the runner-speed probe separate multi-core speed
  differences of a few percent, taking PP-1075's search over, free
  to change the probe, the record or the grouping. Until it lands, ubuntu
  speed classes cannot reliably judge differences under about 10%. It does
  not block PP-1022, whose expected saving is far larger.

**Stage 1: tuning what exists.** Closes when stage 1's target holds or the
user closes it below target.
- PP-1039: Make the cargo cache self-correcting: key it on the
  profile sections, purge the stale `main` entries, and flag a full match
  that recompiles third-party crates. The stale entries are deleted now,
  as the cache plan's first step. Urgent; may merge before the CI timing
  tool. [1]
- PP-1043: Run the research's release-guard timing experiment (E1),
  which confirms where release-guard's time goes before [3] is designed.
- PP-1022: Redesign or remove `release-guard` so pull requests do not
  pay for two LTO release builds, for example a minimal canary crate plus
  per-package release checks (gate change, approved to propose and
  proceed). Its low risk relies on the prerelease's real marker scan
  staying. [3], after [1] and the research's release-guard timing
  experiment (E1). Superseded premise (2026-12-28): after #335 the cost
  is not LTO but the two builds' recompile of the workspace crates the
  seamed binaries depend on, which E1's re-run measured; the chosen
  canary design removes that recompile.
- PP-1021: Shard the integration job within the runner budget. [7],
  after [1], [3] and [10]
- PP-1041: Parallelise the serial suites that become critical. [8],
  after [3]
- PP-1024: Fix the recurring flakes, and move time-driven policy
  checks to a schedule plus `main` (gate change, approved to propose and
  proceed). [10] To be split at refinement into the flake fixes and the
  gate change.
- PP-1017: Cache hygiene, following the cache plan: save the Rust cache
  only on `main`, with pull requests restoring only; share keys where
  builds coincide; drop redundant entries. [11], after [1]
- PP-1028: Cache what every run downloads: Playwright browsers, npm,
  uv, the Rust toolchain, and the mise cache keyed on tool pins. [12]
  Refinement: consider ordering it after [11], as it adds entries to an
  over-full store.
- PP-1030: Consolidate the short check jobs to cut per-run job
  demand. [14]
- PP-1034: Probe how macOS runner labels and sizes are assigned. [15]
  Abandoned by the user's decision on 2 January 2027, without the probe.
- PP-1038: Run the stage 1 improvement loop until stage 1's targets
  hold.

**Stage 2: restructuring jobs, builds and caches.** Closes when stage 2's
target holds or the user closes it below target.
- PP-1040: Cut the unit lane's instrumented build: fewer test
  binaries, a faster linker, the frontend tests not waiting for the Rust
  lanes. [9], after [1]. Coverage on ubuntu only, a gate change that
  conflicts with PP-955, is not proposed now and stays a future option.
- PP-1016: Build once and fan out, or share compiles through sccache,
  trying its free GitHub Actions backend first and R2 only if that
  backend reaches its limits. [17], after [1] and [7]
- PP-1031: Run a platform-sensitive macOS subset on pull requests,
  pushing tests down from integration to unit level, with the full macOS
  set on `main` (gate change, needing a persuasive evidence case before
  any implementation). [19], after [3]
- PP-1025: Run the stage 2 improvement loop until stage 2's targets
  hold.

**Stage 3: reusing known results.** Closes when both of stage 3's targets
hold or the user closes it below target.
- PP-1018: Skip suites whose inputs a pull request did not change, by
  path or input hash, with the full set on `main` and a pull-request label
  that disables skipping (gate change, needing a persuasive evidence case
  before any implementation; L effort and ADR-level). [16],
  after [7], the CI timing tool and an ADR on input-hash result reuse.
  Refinement: may become a child epic; its criteria include that the label
  makes every suite run.
- PP-1037: Write the ADR on input-hash result reuse, which gates [16]
  and the input-hash variant of [6].
- PP-1032: Run the stage 3 improvement loop until stage 3's targets
  hold.

**Merge to release.** Closes against the merge-to-prerelease, release
estimate and prerelease race criteria, or when the user closes it below
target.
- PP-1033: Make prerelease finalise survive `main` moving during the
  build. Urgent; may merge before the CI timing tool. [2]
- PP-1026: Split the prerelease cross-compile into parallel
  per-target jobs, musl on ubuntu and darwin on macOS, building only the
  shipped binaries. The artefact gates (marker scan, magic bytes, static
  ELF, pins) run unchanged on the gathered set. [4]
- PP-1023: Start the release compile at merge, overlapped with the
  test gate. [5], after [4] and [13]
- PP-1035: Stop re-running every suite on `main` after a merge: since
  merge commits are kept and pull requests need not be up to date, use
  per-suite input hashing against the pull request's green run, or overlap
  the gate with the release compile, rather than a merge queue or tree
  equality. The input-hash variant shares [16]'s mechanism; the overlap
  variant is [5]. [6], after [16] for the input-hash variant or [5] for
  the overlap variant, so the merge-to-prerelease target may wait on stage
  3's mechanism or on [13]'s design. Refinement: decide whether [6] keeps
  only the input-hash variant, leaving the overlap to [5], and whether the
  merge-to-prerelease target should then wait on [16].
- PP-1042: Decouple the version stamp from compilation, so a version
  bump does not recompile the workspace and the release reuses the
  prerelease build. The version goes into one small leaf crate, so only
  it and the link step rebuild, keeping the launcher's compile-time
  version and commit assertions; the post-stable prerelease can reuse the
  stable build when only the version crate changes. It first measures the
  saving of this design. [13] Refinement: may become a child epic.
- PP-1019: Upload less at finalise: parallel uploads, and the runtime
  tarballs published once per pin, as a separate release per pin that
  each prerelease points at. It first finds every reader of the release
  asset layout, and keeps the old layout readable until all of them have
  moved. [18]
- PP-1036: Run the merge-to-release improvement loop until its
  targets hold over 8 qualifying merges. Refinement: whether it runs
  alongside a stage loop, and how the two share the budget.

## Acceptance Criteria

- [ ] Every child work item is done, or abandoned by the user's decision
      with its reason recorded in the ledger.
- [ ] Given 8 consecutive full-suite runs, then the median time until
      every required check is green, by execution time excluding queue, is
      under 12 minutes (stage 1), then under 8 minutes (stage 2). Each
      stage is recorded with the CI timing tool when it is met.
- [ ] Given 8 consecutive skipping runs, at least half of which change
      Rust or frontend sources, and 8 consecutive full-suite runs after
      stage 2 is met, then the median time until every required check is
      green is at most 5 minutes for the skipping runs and stays under 8
      minutes for the full-suite runs (stage 3). Both figures, and the
      share of pull requests in stage 3's window that skip a suite, are
      recorded with the CI timing tool when they are met.
- [ ] Given 8 consecutive qualifying merges to `main`, then the median
      time from the merge push to the published prerelease, by execution
      time excluding queue for runners and the release lock, is under 20
      minutes.
- [ ] The stage 1, stage 2, stage 3 and merge-to-prerelease criteria above
      are each met, except where the user
      declined the gate change that would meet it or closed its stage or
      loop below target, with the shortfall recorded in the ledger.
- [ ] Given the release job's steps and the prerelease's measured step
      times, then the estimated release time from approval to publication
      is recorded and compared with the 10–15 minute aim; the release is
      best effort, so the estimate does not have to meet the aim. The CI
      timing tool estimates it by summing,
      along the release job's critical path, the median execution time of
      each matching prerelease step over those 8 qualifying merges, and
      lists any release-only step with its allowance. A release step
      matches a prerelease step when both invoke the same task, and each
      allowance cites its evidence, such as the measured time of the same
      command in another job. If a release runs during the epic, its
      measured time is recorded alongside the estimate.
- [ ] Over every prerelease run between the first and the last of those 8
      qualifying merges, whatever its outcome, none fails because `main`
      moved during it, and an automated test shows finalise still
      publishes when the target branch advances between build and push.
- [ ] Given any run in the stage 1, 2 and 3 windows or the 8 qualifying
      merges whose cargo cache restores with a full match, then each task
      compiles no more third-party crates than in the fresh-key run of the
      research's "Reference runs" appendix.
- [ ] Over the 30 days before the epic closes, no pull-request job fails
      because of a time-driven policy check, and none of the recurring
      flakes the research names fails a pull-request job, except where the
      user declined the gate change that would prevent it.
- [ ] The baseline inventory is recorded with the CI timing tool, from
      named pull-request and `main` runs, before any improvement other
      than [1] and [2] merges.
- [ ] Every test and check in the baseline inventory still runs, on the
      same platforms, except where the user approved a gate change. Each
      approved gate change is recorded in the ledger with what replaces it
      and the baseline tests its replacements cover, and no lane's test
      count falls otherwise, once those mappings are applied. Unless such a
      gate change removes it, every test macOS runs in the baseline still
      runs on macOS, on pull requests or on `main`. A baseline test that
      a change that is not a CI change removed or renamed is accounted for
      when that commit is named. Coverage is shown by the coverage check
      (PP-1049) from the CI timing tool's records.
- [ ] The CI timing tool produces a record from a run's ID and compares a
      baseline set of runs with a candidate set within an OS and
      runner-size stratum, and every figure in these criteria comes from
      it.
- [ ] Given the reference figures and their run IDs listed in the
      research's "Reference runs" appendix, then the CI timing tool
      reproduces each duration within 5% and each count exactly.
- [ ] The experiment harness runs a chosen subset of jobs with repetitions
      from a `ci-experiment/**` branch, and a test fails if any experiment
      workflow contains a release job, declares a secret-holding
      environment or references a release secret.
- [ ] A check fails if any experiment workflow saves a cache under a key
      outside the experiments' own prefix.
- [ ] The improvement loop, its guardrails, budget and stopping rules are
      documented where agents read them, and its ledger records at least
      three completed iterations across the stage loops, each with the
      predicted and the measured saving.

## Open Questions

- Deferred to refinement of the stage loop children: the tolerance within
  which a post-merge comparison confirms a prediction, where the loop is
  documented for agents, and how unsupervised running, the guardrails and
  the budget are verified.
- Deferred to refinement of [10]: the procedure that attributes a failure
  to a flake or a time-driven check, and the minimum number of
  pull-request runs the 30-day window needs.
- Deferred to refinement of the stage loop children: which run of 8 a
  stage is judged on, and whether stages 1 and 2 must still hold when the
  epic closes.

## Dependencies

- Risk: the organisation's Actions budget, which at the current rate runs
  out between 22 and 28 December and then makes the cache read-only. That
  would block every workstream that writes the cache ([1], [4], [11],
  [12], [17] and the harness's own cache), not only agent iteration. The
  user will raise the organisation's budget when it is needed, and the
  cache plan should cut its cost by about $11 a month.
- The release-secrets precondition is met: PR #301 merged, the secrets
  live only in the main-only `publish` environment, and the
  repository-level copies are deleted. Prerelease v1.24.0-pre.125
  succeeded through `publish` on 17 December 2026; one more prerelease
  after the deletion is the final confirmation. Restructuring the
  prerelease and release jobs ([4], [5], [13], [18]) builds on the merged
  workflows.
- The CI timing tool and the agents need a GitHub token that can read
  runs, push branches, trigger workflows and delete caches; the user
  provisions it, scoped no wider than the guardrails allow. Moving
  sccache to R2, if its GitHub Actions backend reaches its limits, needs
  a Cloudflare account, an owner for its bill and CI secrets.
- Coverage ordering: the coverage check (PP-1049) follows the baseline
  inventory (PP-1027), its model and generator (PP-1051) and the CI
  timing tool (PP-1020), and precedes the
  first gate changes to merge, [3] (PP-1022) and [10] (PP-1024), and the
  evidence cases for [16] (PP-1018) and [19] (PP-1031).
- Blocks: none
- Related: PP-953, whose CI criterion this epic took over; PP-961, which
  adds CI-only tasks to `default`. Every child that restructures CI keeps
  `default` mirroring it and coordinates with PP-961. PP-955 requires
  coverage on both platforms, so [9]'s ubuntu-only coverage option, not
  proposed now, would revisit its requirement if it is ever taken up.

## Assumptions

- GitHub's free-plan limits of 5 concurrent macOS jobs and 20 jobs in all
  stay in place.
- `macos-latest` keeps assigning 3-CPU or 5-CPU runners, with 3 CPUs the
  floor.
- Runner minutes stay free for this public repository.
- GitHub keeps the logs of the research's reference runs until about mid
  March 2027, and of the November prerelease failures until about mid
  February (90 days for a public repository; see the research's "Reference
  runs" appendix). Judging [1] and [2], and the CI timing tool's accuracy
  check, need those logs, so the tool reads them, or they are archived
  under `meta/`, before then.
- The mid-December measurements represent current CI; a runner image
  change may shift them.

## Technical Notes

- The research document holds the pipeline map, per-step and per-task
  timings, the cache analysis, the cost-against-value table and the ranked
  candidates, with savings, effort and dependencies.
- The local build-measurement code under `tasks/shared/build_measurement/`
  already parses the prefixed `Finished in` lines that CI logs carry.
- `tests/unit/tasks/test_workflows.py` pins the workflow's gate invariants,
  for example that every blocking job feeds `CI passed`. Restructuring the
  workflow updates them, and new invariants, such as the experiment guard,
  belong there.
- Workflow-level path filters leave the required `CI passed` check pending,
  so path-based skipping belongs in job-level or task-level conditions.
- Rejected before, not to be re-proposed without new evidence: macOS on
  `main` only, macOS only after Linux passes, coverage without a clean
  build, raising mise `jobs`, and per-task target directories.

## Drafting Notes

- Rewrote the epic from a fixed 12-minute job target with three known
  causes into a whole-pipeline epic with staged targets, tooling and an
  agent loop, as the user asked after the research.
- Defined pull-request feedback as the critical path to every required
  check, by execution time, so the target survives jobs being split or
  chained.
- Replaced "keep every gate" with the user's confidence principles: gates
  may change, but only by the user's decision.
- Dropped the merge-queue and up-to-date variants of the research's sixth
  candidate, because the user keeps merge commits and neither feature.
- Recorded the agent budget as a proposal for confirmation.
- Left children uncreated; the candidate workstreams are for refinement.
- After the first review, defined a qualifying run, the baseline inventory
  and the experiment ledger, added criteria for flakes, time-driven checks
  and a forced `main` move during finalise, carried the research's
  dependency edges onto the workstreams, and listed the Actions budget as
  blocking the cache workstreams.
- After the user's decisions on the first review: grouped the workstreams
  by the target they serve, replaced the open-ended loop with one bounded
  loop per stage that the user starts, judged stages 1 and 2 on full-suite
  runs and stage 3 on two figures, let [1] and [2] merge before the CI
  timing tool, defined a regression and its consequence, and added the
  cache-prefix check and the timing tool's accuracy criterion.
- After the second review, defined when a stage's targets hold, measured
  the prerelease race over every prerelease rather than the green ones,
  required moved tests to carry a mapping to the baseline, added a
  criterion for recording the baseline inventory, named E1 as a stage 1
  item, and carried the missing dependency edges ([6], [11], [16], the
  harness, PP-955 and GitHub's log retention).
- After the user's decisions on the second review: let the user close a
  stage or loop below target with the shortfall in the ledger, gave merge
  to release its own bounded loop, required at least half of stage 3's
  skipping runs to change Rust or frontend sources, added a label that
  forces a full-suite run, tied the timing tool's accuracy check to the
  research's new "Reference runs" appendix, made the release time a
  recorded estimate, and deferred the verification of unsupervised running
  and the flake attribution procedure to refinement.
- After the third review, defined a lane and a stage's window, let an
  approved gate change cover macOS tests, had the CI timing tool record
  test identities and failure causes, bounded the full-match recompile
  criterion by the fresh-key reference run, made the ADR on input-hash
  reuse a child, and recorded refinement notes on the workstreams.
- Made the regression rule noise-aware, as the user decided: a job
  regresses when the candidate's median is above the baseline's maximum,
  mirroring the acceptance rule; the 5% threshold, which the research took
  from PP-956, applies only to per-task timings and compile counts.
- Extracted every candidate workstream as a skeleton child, one per
  bullet, with the dependency edges as `blocks`/`blocked_by`. [9] and [10]
  stay single children until refinement splits them, and the external
  preconditions stay under Dependencies.
- Recorded the user's answers to the open questions and carried them into
  the affected children:
  - the agent budget, confirmed as proposed, with off-peak judged by the
    live queue
  - the cache plan, confirmed, with sccache's GitHub Actions backend tried
    before R2
  - the version stamp in a leaf crate, measured first
  - the gate-change decisions: [3] and [10] approved, [16] and [19]
    awaiting an evidence case, [9]'s ubuntu-only coverage deferred
  - the runtime tarballs as a separate release per pin, after finding
    every reader of the layout
  - the Actions budget, which the user will raise when needed, now
    recorded as a risk rather than a blocker

- Stratified the decision rule by runner speed class, as the user
  decided on 23 December 2026 after E1's ubuntu comparison (PP-1043) was
  decided by which arm drew more slow runners. PP-1063 owns the
  amendment and the probe, record and comparison that carry it out.

## References

- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Source: `meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`
- Related: PP-953, PP-955, PP-961, PR #240 (cut CI contention), PR #301
  (release secrets in the `publish` environment, merged)
- Decisions: ADR-0049 (bash 3.2 floor), ADR-0050 (mise and invoke,
  `default` mirrors CI)
