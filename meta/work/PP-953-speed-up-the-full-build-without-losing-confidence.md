---
type: "work-item"
id: "PP-953"
title: "Speed up the full build without losing confidence"
date: "2026-10-28T16:18:46+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "epic"
priority: "high"
blocks: ["work-item:PP-961"]
relates_to: ["work-item:PP-961", "work-item:PP-1014"]
source: "codebase-research:2026-10-28-full-build-duration-contention-and-slowness"
tags: ["build-system", "performance", "ci"]
last_updated: "2026-12-16T19:14:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
external_id: "PP-953"
aliases: ["0361"]
---

# PP-953: Speed up the full build without losing confidence

**Kind**: Epic
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

A bare `mise run` takes 317 s warm with no source changes (464 s on a cold
workspace). CI's critical path is a 23-minute integration job. Research traced
both to a handful of long-running test tasks and to redundant Rust
compilation, each with a specific, measured fix. This epic schedules those
fixes without weakening any check the build performs today.

## Context

Codebase research measured the full build in three cache states on one
workstation, isolated each long-running task, and confirmed every root cause
with a reverted experiment. The long poles are:

- **Debug-built verify shim:** in the bootstrap suites, it takes 1.15 s per
  call. On CI's ubuntu runner, skill-invocation alone takes 1,266 s.
- **Coverage lane:** it cleans and recompiles every workspace crate on every
  run, costing about 90 s.
- **Visualiser tests:** the lib tests run three times, and their log-rotation
  tests make about 13 M two-byte `write` syscalls.
- **Serial suites:** Playwright and the dev-task suite run strictly serially.
- **Hooks smoke test:** it downloads the published launcher from GitHub on
  every run.
- **Fixture rebuilds:** VCS fixture matrices are rebuilt in every nextest
  process.

Cold and incremental runs also pay for 15 compile configurations, 2,015 crate
compilations for 456 distinct crates, and rebuilds of unchanged inputs.

Applying five of the quick wins together, as a temporary experiment, cut the
warm no-op `default` from 317 s to 244 s.

The team has decided that `default` mirrors CI as far as possible. Every child
item therefore changes shared task definitions or code, and speeds up CI as
well as local runs.

## Requirements

Goals:
- Reduce the wall-clock of a warm no-op `mise run`.
- Shorten the CI workflow's critical path.
- Keep every gate that exists today, with no lighter local profile. One
  check moves rather than disappears: 0362 drops the hooks smoke test's
  per-pull-request check of the committed public key against a published
  signature, which `prerelease:finalise` and `release:finalise` keep.

Decomposition:
- 0362: Make the bootstrap test suites fast and hermetic (A1, A7)
- 0363: Remove repeated work from the Rust test lanes (A2, A3; A4 shipped
  separately)
- 0364: Parallelise the serial test suites (A5, A6)
- 0365: Build the VCS test fixtures once per test run (B1, plus the
  status-log state set)
- 0366: Cut Rust compile cost (B2, B5)
- 0367: Stop rebuilding unchanged inputs (B3, B4, B6)
- 0368: Build-performance measurement and host guidance (C1, C2)
- 0370: Measure and cite the macOS host settings' effect on the build
  (C2, split from 0368)
- 0371: Dev-stack teardown orphans watcher children
- 0391: Shorten the slowest tests in the CLI unit suite (split from 0365)
- PP-1011: Let compiles run alongside the frontend build (split from 0367)

## Acceptance Criteria

- [x] Every child work item is done or explicitly abandoned.
      Outcome: met. All eleven children are done; PP-962, the last, closes
      with PR #300.
- [x] Given 0368's warm no-op `measure:build` baseline, recorded before
      the first of 0362–0367 merges, once every child's build change has
      landed, then a warm no-op `measure:build --runs 3` record that is
      comparable with
      the baseline under 0368's Requirement 7 has a median wall-clock
      under 200 s.
      Outcome: met. The comparison reports `conditions match` and a median
      of 189.6 s, down from 315.1 s (see "Closing comparison").
- [ ] Given the main workflow's job timings, when all children are done,
      then no job in a pull-request run takes longer than 12 minutes.
      Outcome: not met, and moved to PP-1014. Over eight pull-request runs
      after PP-1011 merged, by job execution time excluding queue time
      (median / max minutes, runs over 12 minutes): integration macOS
      26.6 / 36.1 (6 of 8), integration ubuntu 19.9 / 22.2 (8 of 8), unit
      macOS 18.6 / 23.7 (7 of 7), unit ubuntu 9.2 / 12.1 (2 of 8); every
      other job under 8.
- [x] Every test that runs today still runs, except for the deliberately
      removed third run of the visualiser lib tests. Children may add
      tests.
      Outcome: met. No test task was removed, and every lane's count rose
      or held (for example `test:unit:cli` 6,609 → 8,847,
      `test:unit:tasks` 4,358 → 6,448); the pytest integration lanes keep
      every baseline test by name, apart from renames and moves. `deny`
      fell from 118 to 117 through `1b9bbb5b52` (reqwest 0.13), a
      dependency-policy change outside this epic.
- [x] `default` still depends on everything it depends on today.
      Outcome: met. `default`'s own `depends` is unchanged. Its closure
      lost only `build:cli:{corpus,research,vcs}:dev`, which 0366 (PP-958)
      folded into `build:cli:dev`; that now builds a superset, and every
      former consumer depends on it (see "Closing comparison").

## Open Questions

- Resolved by 0368: the reference for the 200 s target is the research
  workstation, comparing records that are comparable under 0368's
  Requirement 7. The closing comparison lists the `default` task-set
  difference from the baseline and names the change behind each task
  added or removed. That machine idled at 22–30% background CPU load.
- Should the CI target be measured on a single pull-request run, or as a
  median over several?

## Dependencies

- Blocked by: none
- Blocks: 0369, which merges only after this epic's closing comparison,
  because it changes the `default` build the 200 s target measures.
- Related: 0369 "Make `default` mirror CI" (adds work to a local run;
  tracked separately)

## Assumptions

- Ratios from one Apple M4 Max carry over to other developer machines, even
  though the absolute figures will not.

## Technical Notes

The research document holds the measurement workflow, the harness scripts
and per-finding evidence. The combined what-if result is what the 200 s
target was set from: 244 s with five quick wins, and 170–190 s projected
once the log-rotation tests are fixed.

The 200 s criterion compares against 0368's warm no-op baseline,
`meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`
(median 315.1 s over three runs at `007b2dd6`, `devtools` host
settings). The closing comparison runs
`mise run measure:compare-builds -- <baseline> <final>`, whose first line
must report no differing condition. The final record is 0370's `devtools`
condition record; "Closing comparison" below holds the comparison.

### Closing comparison

Run by 0370 on 2026-12-16 with `mise run measure:compare-builds --
<baseline> <devtools>`:

- baseline: `meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`
- `devtools`: `meta/measurements/build_2026-12-16T130914Z_engywook_warm-no-op_devtools.json`,
  at `commit.id` `f693fb1e65320fc817b8054fb77f5368acbd80f8`

The report's first line is `conditions match`. The `devtools` record's
median wall-clock is 189.6 s, and the report's median wall-clock change is
`315.1 s → 189.6 s, -125.4 s (×0.602), beyond noise`.

Each task the report lists as added to or removed from the `default` task
set, with the work item and the merge on `main` behind it. The candidates
are the commits in `007b2dd6..f693fb1e65` whose changed lines in
`mise.toml` or `tasks/` name the task (`diff_lines`); each merge is
`roots(<commit>:: & first_ancestors(main))`.

- Added `lint:corpus-identity:check`: 0319 (PP-905), commit `1211c7b51e`
  adds it to `cli:check` and `lint:check`; merge `f4a4acb5db` (#178). No
  other candidate.
- Added `test:integration:design-automation`: 0365 (PP-957), commit
  `851da91e3f` adds it to `test:integration`; merge `ef01bc7bcd` (#253).
  Other candidate: `72064185f4` (PP-957) names the task in its `--filter`
  report.
- Added `test:integration:eval-fixtures`: 0281 (PP-865), commit
  `a9a7a1fd0f` defines it and adds it to `test:integration`; merge
  `1ed15f8980` (#176). Other candidate: `eee70078b9` (PP-865) names the
  task in its `--filter` lane.
- Added `test:integration:evals`: 0319 (PP-905), commit `ec7e9f872f`
  defines it and adds it to `test:integration`; merge `f4a4acb5db` (#178).
  Other candidate: `a2564215df` (PP-957) names the task in its `--filter`
  lane.
- Added `test:integration:release-guard`: 0218 (PP-747), commit
  `bf058acf84` defines it and adds it to `test:integration`; merge
  `c30aae5164` (#170). No other candidate.
- Removed `build:cli:corpus:dev`, `build:cli:research:dev` and
  `build:cli:vcs:dev`: 0366 (PP-958), commit `5b2e77f507` deletes them and
  builds every debug cli binary in `build:cli:dev`; merge `4c04de11e6`
  (#292). Other candidates, each adding the tasks to an `eval:*` task's
  `depends`, which no `default` roll-up runs: `89c3ed28c4` and
  `149a7cfe36` (corpus and research), and `6f58687569` (vcs), all 0281
  (PP-865); `a9a7a1fd0f` (corpus and research) adds them to the new
  `test:integration:eval-fixtures`, which `5b2e77f507` later moves to
  `build:cli:dev`.

## Drafting Notes

- Grouped the research's A/B/C recommendations into seven children, as
  agreed in conversation. Minor observations without a recommendation
  were dropped. The RUSTSEC-2026-0414 fix was deliberately kept out of
  this batch; it has since landed on `main` separately (`56cba4e8de`,
  pulldown-cmark 0.13.5), so `deny:check` passes and a bare `mise run` no
  longer stops there.
- Set priority to high because the research was prompted by the build
  becoming very long, and the CI critical path is 23 minutes. The source
  does not state a priority.
- Turned the research's projections into targets: under 200 s locally and
  under 12 minutes per CI job. The research projects 170–190 s and roughly
  11.5 minutes. Treat these as proposals, not commitments.
- Kept 0369 "Make `default` mirror CI" outside this epic as a related item,
  because it adds work rather than removing it.

> Extracted from source documents without interactive enrichment.
> Acceptance criteria, dependencies, and kind may need refinement before
> promoting from `draft` to `ready`.

## References

- Source: `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Related: 0362, 0363, 0364, 0365, 0366, 0367, 0368, 0369, 0370, 0391
