---
type: "work-item"
id: "PP-1014"
external_id: "PP-1014"
aliases: ["draft-teqvg2"]
title: "Bring every pull-request CI job under 12 minutes"
date: "2026-12-16T19:11:15+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "epic"
priority: "high"
relates_to: ["work-item:PP-953"]
source: "work-item:PP-953"
tags: ["build-system", "performance", "ci"]
last_updated: "2026-12-16T19:11:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1014: Bring every pull-request CI job under 12 minutes

**Kind**: Epic
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As a contributor waiting on a pull request, I want every CI job to finish
within 12 minutes, so that feedback arrives quickly enough to act on in the
same sitting. PP-953 met its local target (warm no-op `default` at 189.6 s)
but not its CI target: after its children landed, three pull-request jobs
still routinely run for 18–27 minutes. This epic takes over that target,
without losing any gate CI runs today.

## Context

PP-953 closed with its third criterion, "no job in a pull-request run takes
longer than 12 minutes", unmet. Eight pull-request runs after PP-1011
merged, measured on job execution time with queue time excluded:

| Job | Median (min) | Max (min) | Runs over 12 min |
|---|---|---|---|
| Integration, macOS | 26.6 | 36.1 | 6 of 8 |
| Integration, ubuntu | 19.9 | 22.2 | 8 of 8 |
| Unit, macOS | 18.6 | 23.7 | 7 of 7 |
| Unit, ubuntu | 9.2 | 12.1 | 2 of 8 |
| Every other job | under 8 | under 8 | none |

PP-953's baseline pull-request runs (30 October to 1 November) took, median
and max: integration ubuntu 15.8/24.2, integration macOS 12.7/13.2, unit
macOS 12.6/14.4, unit ubuntu 8.5/10.0. The jobs got slower over the epic
even though the local build got faster: work was added after the baseline,
and the CI cargo cache regressed. macOS runners vary two- to threefold in
speed from run to run, and macOS jobs are sometimes given no runner and
cancelled after 15 minutes.

Three causes, each a candidate workstream:

1. **Release-guard fixture.** `test:integration:release-guard`, added by
   PP-747 (#170, 9 November, after the baseline), takes 1,244 s on ubuntu
   and 673–1,972 s on macOS. Its fixture runs two `cargo build --release`
   passes (thin LTO, debug assertions) even when the cargo cache is a full
   match.
2. **CI cargo cache regression.** Since PP-958 (#292, 12 December),
   rust-cache restores with "full match: true", yet each run recompiles
   about 390 third-party crates in `test:unit:cli`, 270 in
   `test:unit:visualiser` and 260 in `build:cli:dev`; before 9 December it
   recompiled 0–1. `test:unit:cli` takes 859 s on macOS and 558 s on
   ubuntu, of which nextest's own run is 229 s and 120 s. Suspected but
   unproven: `dcf0b606d6` (`[profile.dev.package."*"] debug =
   "line-tables-only"`) and `5b2e77f507` (folding the per-binary debug
   builds into `build:cli:dev`).
3. **Python task suites.** `test:integration:tasks` grew from about
   50–97 s to 300–400 s on ubuntu between 9 and 12 December, probably from
   PP-958 (unconfirmed). `test:unit:tasks` grew from 88–156 s to
   314–392 s as its tests rose from 4,358 to 6,448.

## Requirements

Goals:
- Bring each pull-request CI job's execution time under 12 minutes.
- Keep every gate: every test and check that runs on a pull request today
  still runs, on the same platforms. Children may add tests.
- Make the CI cargo cache effective again, so a full cache match does not
  recompile third-party crates.

Candidate workstreams, to be decomposed into children when refined:
- Stop the release-guard fixture rebuilding release binaries on every run.
- Find and fix the cargo cache regression in the Rust lanes.
- Find what slowed `test:integration:tasks` and shorten the Python task
  suites.

Out of scope:
- Queue time before a job starts, and macOS jobs cancelled because no
  runner was assigned; both depend on GitHub's runner supply, not on the
  build.
- The local warm no-op target, which PP-953 met.

## Acceptance Criteria

- [ ] Every child work item is done or explicitly abandoned.
- [ ] Given the main workflow's pull-request runs, when all children are
      done, then over the next eight pull-request runs that complete every
      job, each job's median execution time (from the job's start to its
      end, excluding time queued for a runner) is under 12 minutes, on
      ubuntu and macOS. Runs cancelled because no runner was assigned are
      not counted.
- [ ] Every test and check that ran in a pull-request run when this epic
      was created still runs in one, on the same platforms. Children may
      add tests.
- [ ] Given a pull-request run whose cargo cache restores with a full
      match, then the Rust lanes recompile no third-party crate.

## Open Questions

- Should the 12-minute target hold for each job's median over several runs,
  as drafted, or for every single run? macOS runner speed varies two- to
  threefold, so a single-run bound may be out of reach without changing
  runners.
- Does the release guard need a release build on every pull request, or
  can its fixture reuse a cached build while still guarding the release?

## Dependencies

- Blocked by: none
- Blocks: none
- Related: PP-953, whose CI criterion this epic takes over.

## Assumptions

- The figures from eight runs in mid-December represent current CI; a
  change of runner image may shift them.

## Technical Notes

Cause 2's crate counts come from the cargo `Compiling` lines in each job's
log, compared across runs before and after 9 December. Cause 3's dates come
from per-task timings in the same logs.

## Drafting Notes

- Kept PP-953's 12-minute target and defined it on execution time per
  job, as the user asked, and chose a median over eight runs to answer
  PP-953's open question about single runs versus medians. A reviewer
  should confirm the median.
- Kept "no gate lost" as its own criterion, mirroring PP-953, because
  dropping or moving a slow check would be the cheapest way to meet the
  target.
- Added the cargo cache criterion because cause 2 is a regression that
  should stay fixed, whatever else brings the jobs under 12 minutes.
- Left children uncreated; the three causes are candidates for refinement.

## References

- Related: PP-953 "Speed up the full build without losing confidence"
- Related: PP-747 (added the release guard), PP-958 (cut Rust compile cost), PP-1011
- Source: `meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`
