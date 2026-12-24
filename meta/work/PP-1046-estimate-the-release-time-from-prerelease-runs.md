---
type: "work-item"
id: "PP-1046"
external_id: "PP-1046"
aliases: ["draft-rrpnrv"]
title: "Estimate the release time from prerelease runs"
date: "2026-12-20T17:22:30+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1026", "work-item:PP-1023", "work-item:PP-1042", "work-item:PP-1019", "work-item:PP-1036"]
blocked_by: ["work-item:PP-1020"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1029", "work-item:PP-1036"]
source: "work-item:PP-1020"
tags: ["build-system", "ci", "measurement", "release"]
last_updated: "2026-12-24T14:03:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1046: Estimate the release time from prerelease runs

**Kind**: Story
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

As a contributor, or an agent running the merge-to-release improvement
loop (PP-1036), I want the release time from approval to publication
estimated from measured prerelease runs, so that the loop can record it and
compare it with the epic's 10–15 minute release aim even though a release
cannot be run on demand.

The estimate extends the CI timing tool (PP-1020). Along the release path,
it takes the median execution time of each step the prerelease job also
runs, and an allowance for each step it does not, read from a file in the
repository; each allowance either cites a measurement or is explicitly
accepted without one.

## Context

Child of PP-1014, group "Tooling and preconditions", split out of PP-1020
(the coordinator chose to split out the precursor changes and the release
estimate, and keep the reader, record, comparison and accuracy check
together) so that the estimate gates only the items that use it.

A release cannot be run on demand, so the epic's criterion records the
release time as an estimate: "the estimated release time from approval to
publication is recorded and compared with the 10–15 minute aim … The CI
timing tool estimates it by summing, along the release job's critical
path, the median execution time of each matching prerelease step over
those 8 qualifying merges, and lists any release-only step with its
allowance." This item's reference criterion reads recent qualifying `main`
runs whose workflow holds every current release-path step, not the
research's 8 December reference prereleases, which predate six of those
steps. The estimate is recorded but does not hold the improvement loop
open. The research estimates today's release at
about 3–4 hours.

In `.github/workflows/main.yml`, `approve-release` (environment
`release`) is followed by the `release` job, which runs the stable
release's `release:prepare`, `release:sign` and `release:finalise`, then a
post-stable prerelease's `prerelease:prepare`, `prerelease:sign` and
`prerelease:finalise`. The `prerelease` job runs the last three on every
merge; the `release:*` tasks run only in a release.

## Requirements

- **The release path** is every job after `approve-release`'s approval up
  to and including the `release` job, along the workflow's job graph at a
  given commit; `approve-release`'s own time and the docs jobs that follow
  `release` are not part of it. Where the path branches, the branch with
  the larger estimated total counts.
- **Prerelease steps** are the steps of the `prerelease` job as the
  workflow defines it at the given commit. Release-path steps are matched
  against these definitions; their execution times come from a given set
  of PP-1020 run records of `Main` workflow runs.
- A release-path step matches a prerelease step when both invoke the same
  `mise run` task. A step that runs no task matches a prerelease step that
  uses the same action, ignoring its version and inputs, or runs the same
  command. Tasks and commands match on their full text, arguments
  included. Only a prerelease step that runs exactly the matched task, or
  exactly the same tasks, contributes its time. When several prerelease
  steps match, their times are pooled. A
  release step that runs more than one task matches only when every task
  matches, and contributes the sum of their medians. Each occurrence of a
  step on the release path contributes its own time, so a repeated step
  counts every time it occurs.
- **Joining steps across commits.** A step defined at the estimate's
  commit is found in a record built at an older commit by its identity,
  never by its display name:
  - a step whose `run` consists only of `mise run` invocations, separated
    by new lines, `&&` or ` ::: `, is known by its task texts in order;
  - a `uses` step is known by its action without `@` and its version;
  - any other step is known by its stripped command text.
- **A step its own condition skips on every `main` run** counts as zero
  and is named with its condition, such as "Withdraw mise's copy of the
  job token". It qualifies when the release-path step and its prerelease
  match carry the same `if:`, and every recorded occurrence of the step
  did not run, with at least one present.
- **The runner-speed probe step is excluded**, as it is from job execution
  elsewhere in the tool, and named as excluded.
- A matched step contributes the median of its matched execution times
  over the given records; the median of an even count is the mean of the
  two middle values. A matched step with no execution time in any record
  marks the estimate incomplete and is named. This covers a step skipped
  other than by its own condition, and a step added after the records were
  made.
- **A release-only step** is a release-path step that matches no
  prerelease step. It takes its **allowance**, an assumed execution time,
  from an allowances file in the repository. Each allowance either cites
  a measurement, holding the run ID, the job, the step, and the measured
  execution time of that step in that one run; the tool re-reads the run's
  record and checks the allowance is within 5% of it; or is marked
  unevidenced with the name of the person who accepted it and why. The
  stored measured value must equal the re-read one. No release has run on
  the current pipeline, so the first allowances cite the matching
  prerelease steps, and say so.
- The allowance concept is named apart from the timing tool's existing
  reference-figure `Allowance`.
- A release-only step with no allowance marks the estimate incomplete and
  is named; it is never counted as zero. An allowance naming no step on
  the release path is reported as unused.
- The output gives the total, the 10–15 minute aim beside it, and every
  step on the path with its source: the matched prerelease step and its
  median, the allowance and its citation or acceptance, a zero with the
  skipping condition, or the probe's exclusion. It lists the runs read with
  their qualification. It names what the estimate leaves out: job setup,
  post steps, the runner queue and the `accelerator-release` lock wait.
  Recording the
  estimate in the experiment ledger belongs to PP-1036.
- This item writes an allowance for every release-only step on the release
  path in `main.yml` at the commit where this item merges.
- Like the rest of the tool, it runs offline on records PP-1020 built,
  costs no CI minutes, and is not part of `check`, `default` or any
  workflow. A test keeps every `measure:*` task out of every workflow.
- No measured job's work changes.

## Acceptance Criteria

- [ ] Given a fixture workflow, prerelease records with known step times
      and an allowances file, when the tool estimates the release time,
      with no network access, then it gives the expected total with the
      10–15 minute aim beside it and lists every step with its source,
      covering: a step matched by task; a no-task step matched by
      action with different inputs and version; a release step running two
      tasks of which one matches (release-only); one running two that both
      match (the sum of their medians); one matched by command; a step whose
      task appears twice in the prerelease job (pooled); a release step
      repeated twice (counted twice); a release-only step with a cited
      allowance; one with an unevidenced, accepted allowance; one with no
      allowance (incomplete, named); a matched step missing from every
      record (skipped in every record with no condition of its own:
      incomplete, named); a step its own condition skips in every record
      (zero, named with the condition); the runner-speed probe (excluded,
      named); a cited allowance that does not hold (incomplete, named); a
      matched step missing from one of several records (median of the
      rest); an even number of records; and an unused allowance
      (reported). Each step joins its records by task, versionless action
      or command text, and the report names what the estimate leaves out.
- [ ] Given a fixture job graph with two jobs in sequence after
      `approve-release`, two parallel branches, a job after `release` and a
      job `release` needs that does not follow `approve-release`, then the
      total follows the longer branch through both jobs and excludes
      `approve-release`'s own time and the other two jobs.
- [ ] Given the committed allowances file and saved copies of the
      qualifying `main` runs whose workflow holds every current
      release-path step, when the tool estimates the release time offline
      for `main.yml` at the commit where this item merges, then:
      - the estimate is not marked incomplete and no allowance is unused
      - the release job's `prerelease:prepare`, `prerelease:sign` and
        `prerelease:finalise` steps are sourced from the prerelease job,
        and `prerelease:prepare`'s median is the median of "Prepare
        prerelease" over those runs within 5%
      - "Withdraw mise's copy of the job token" counts as zero, named as
        skipped by its condition, and "Probe the runner's speed" is named
        as excluded
      - `release:prepare`, `release:sign` and `release:finalise` are
        release-only, each with an allowance
      - every cited allowance reproduces its cited measurement within 5%,
        and any unevidenced allowance is listed with who accepted it and
        why

      The runs are 51498542558/4 (PR #334's merge) and 51522550007/2
      (PR #333's merge), plus any later qualifying merge read before this
      item merges. Over the two named runs, the `prerelease:prepare`
      median is 72.0 minutes.
- [ ] The estimate command is absent from `check`, `default` and every
      workflow, a test fails if any workflow runs a `measure:*` task, and
      `mise run` exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: PP-1020. The estimate relies on its versioned run record
  holding every step's execution time, and on its reading of the workflow
  file at the run's commit, including each step's `run` command, `uses`
  action and the job graph; PP-1020's record holds each step's `run` and
  `uses`. This item computes step medians itself.
- Blocks: PP-1026, PP-1023, PP-1042, PP-1019 and PP-1036, the items that
  restructure the prerelease and release jobs or run the merge-to-release
  loop, and are judged in part on the release estimate. They also stay
  blocked by PP-1020.
- Keeping the allowances current: an item that changes the release path or
  the prerelease job's steps may turn a matched step into a release-only
  one. The estimate then names the step as missing its allowance, so drift
  shows rather than hides, and the item that caused it adds the allowance.
  PP-1026, PP-1023, PP-1042, PP-1019, PP-1035, PP-1016 and PP-1033 are the
  items expected to do so, and their refinements should record it.
- Saved copies: the third criterion's runs are saved in PP-1020's
  saved-copy layout under
  `~/.local/share/accelerator/pp-1046-release-estimate/`, with checksums,
  and are read offline from there. A run an allowance cites is one of
  them, and the allowances file stores the cited measured value beside
  the citation. This item does not depend on PP-1029's preserved
  December runs.
- PP-1045 and PP-1050 are prerequisites for estimating over qualifying
  merges, since a run qualifies only once every job reports its CPU count
  and is judged on its prerelease. The third criterion's runs postdate
  both and are qualifying.

## Assumptions

- Each release-only step's time can be evidenced by a measured run of the
  same work elsewhere, such as `release:prepare` by `prerelease:prepare`.
  Where no measurement exists, the epic's owner, who decides gate changes,
  accepts an unevidenced allowance.

## Technical Notes

- Commands live under the `measure` namespace with PP-1020's commands.
- The `release` job needs `approve-release`, `assemble-runtime` and
  `smoke-runtime`; only the path from `approve-release` is estimated.

## Drafting Notes

- Moved PP-1020's release-estimate requirements and criteria here, then
  defined the release path, prerelease steps, matching of repeated and
  pooled steps, the median of an even count, and structured evidence.
- Extended the epic's "same task" match to actions and commands for steps
  that run no task, such as checkout and attestation.
- Did not add a check that fails when an allowance is missing: the
  estimate already names a missing allowance, and a new check in `mise
  run` would be a new guardrail beyond this item.
- Kept writing the first allowances in this item, since an estimate whose
  release-only steps all lack allowances is always incomplete.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: PP-1020 (`meta/work/PP-1020-build-the-ci-timing-tool.md`), PP-1029
  (`meta/work/PP-1029-preserve-the-reference-runs-logs.md`), PP-1036
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (sections on the release job and "Appendix: Reference runs")
- Codebase research: `meta/research/codebase/2026-12-24-PP-1046-release-time-estimate.md`
- Plan: `meta/plans/2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs.md`
