---
type: "work-item"
id: "PP-1116"
external_id: "PP-1116"
aliases: ["draft-yrrbgt"]
title: "Merge in-range dev dependency updates automatically"
date: "2026-12-30T06:51:44+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
blocked_by: ["work-item:PP-1111"]
relates_to: ["plan:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"]
tags: ["build-system", "dependencies"]
last_updated: "2026-12-30T06:51:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1116: Merge in-range dev dependency updates automatically

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

PP-1111 makes Dependabot propose one update to `pyproject.toml` and `uv.lock`
at a time, and a person merges every one. This task lets an update that
touches only the `dev` group, and stays inside its declared range, merge on
green CI without a person. Every other update still waits for one.

**Deferred.** On 2026-12-30 (UTC) the user split this work out of PP-1111 and
deferred it. It is not to be started until the trigger under Dependencies is
met.

## Context

Rule 5 of the pinning convention (`tasks/README.md`, "Python build-dependency
pins") says that an in-range `dev` update may merge on green CI. PP-1111
writes that rule down and sets up Dependabot, but builds nothing that merges.

Automatic merging has little to do. After PP-1111, `pyproject.toml` declares
20 packages. The 13 in `build` always need a person, because the unattended
prerelease job installs that group and has a step that holds the release
signing key. The exact pins `ruff` and `pyrefly` always need one too. That
leaves 5 of the 20 that can ever merge alone, and only inside their range:
`pytest`, `pytest-mock`, `pytest-xdist`, `types-pyyaml` and `jsonschema`.
Dependabot keeps one version update open at a time, so an update that waits
for a person also holds back those five.

Against that small gain, this was the largest phase of PP-1111's plan: a model
of an update and its verdict, a task that classifies a pull request, and a
workflow of three jobs. It also makes the first open question below matter
more. The user therefore chose to see first how much work merging by hand is.

The design was planned and reviewed as Phase 5 of PP-1111's plan. The plan
linked under References keeps its full text.

## Requirements

- Classify each Dependabot pull request that updates `pyproject.toml` and
  `uv.lock`, and merge automatically only an update to the `dev` group inside
  its declared range. The check judges by group, and leaves for a person any
  update it cannot place in the `dev` group alone.
- Classify without a token that can write. Withdraw automatic merging on every
  push to such a pull request, and enable it again only for the exact commit
  that was judged.
- Document in `tasks/README.md` which updates merge without a person, the
  repository settings this relies on, how to recover from a failed run, and
  how to switch automatic merging off.
- Document the accepted risk that an automatic merge starts no push run on
  `main`, so it reaches the push pipeline with the next push. Update the
  section's text on two pull requests merged against the same `main`, which
  PP-1111 documents, to cover a merge nobody watched.
- Hold by a test the reason `dev` updates may merge alone: no job with the
  release secrets installs the `dev` group.

## Acceptance Criteria

- [ ] Given an update pull request, when it is classified, then automatic
  merging is allowed only if every package it changes belongs to the `dev`
  group alone, directly or transitively, and every declared requirement stays
  inside its range. An update that changes any package the `build` group
  installs, a security update included, one that moves only the lock, and one
  that cannot be classified each wait for a person.
- [ ] Given a pull request with automatic merging enabled, when anyone pushes
  to it, then automatic merging is withdrawn, and only a new verdict on the
  new head enables it again.
- [ ] Given each repository setting the documentation names ("Allow
  auto-merge" and the required checks), when automatic merging is switched on,
  then the setting has already been confirmed applied, with its observed value
  recorded in the pull request description.
- [ ] Given the documentation, when a maintainer looks up how to stop
  automatic merging, then one section gives the commands that stop it at once
  and withdraw it from open pull requests.
- [ ] Given a job that holds the release secrets, when a change makes it
  install the `dev` group, then a unit test fails.
- [ ] Given the change, when `mise run` runs, then it exits 0.

## Open Questions

Both must be answered before planning resumes.

1. **How should the signing jobs be protected from `dev` packages that run on
   `main`?** The signing jobs never install the `dev` group, but jobs that do
   can still influence them. After a merge, `test-unit`, `test-integration`,
   `check-cli` and `check-architecture` run `dev` packages on `main` with a
   token that has `actions: write`, which can delete cache entries.
   `check-build-system`, `check-docs` and `check-measure-harness` declare no
   permissions, and the repository's default is `write`, so their token can
   write repository contents too. `prerelease` waits for most of these jobs,
   then restores the mise and cargo caches from the same `main` cache scope
   before it signs; `release` restores them as well. A malicious `dev` release
   could replace a cache entry that the signing job then runs or signs. This
   is a known technique that nobody has tested here. The route exists today
   for any `dev` update a person merges; automatic merging removes the person
   who might notice.
   - (a) `prerelease` and `release` restore no Actions cache, every job that
     runs `dev` packages without declared permissions gets `contents: read`,
     and a workflow test holds both. Each release build then compiles from
     cold; how much longer that takes has not been measured.
   - (b) Only declare the permissions, and drop `actions: write` where a job
     can do without it. This removes the token that can write contents but
     leaves the cache route open, because the runner's own cache credentials
     remain.
   - (c) Accept the risk and list it in the README.

   Recommendation: (a). Its `contents: read` part is worth doing whether or
   not this item is taken up, as a small item of its own.
2. **Does an update need a person when it moves a very new indirect package?**
   Dependabot's seven-day cooldown delays the package it proposes. The relock
   can move an indirect package with it, and whether Dependabot applies the
   cooldown to that one is unconfirmed. An indirect `dev` package published
   hours earlier could then merge with nobody involved.
   - (a) The classifier leaves an update for a person when an indirect package
     it moves was uploaded less than seven days ago, or has no upload time in
     `uv.lock`. A `dev` security update that moves such a package then waits
     too.
   - (b) Document the gap as an accepted risk.

   Recommendation: (a). It is one rule, and it fails closed.

## Dependencies

- Blocked by: PP-1111, whose last phase switches on Dependabot's proposals.
- Trigger: some weeks of Dependabot updates, merged by hand, have shown how
  much work that is, and the user judges it worth automating. If the five
  packages cost little to merge by hand, abandon this item instead.
- External: automatic merging relies on repository settings that only an
  administrator can change ("Allow auto-merge" and the `main` ruleset's
  required checks). Both were in place on 2026-12-29; confirm them again.

## Assumptions

- The user's earlier decisions stand: only in-range `dev` updates merge
  without a person, one version update is open at a time, and new releases
  wait seven days. Raising the one-update limit would make automatic merging
  more useful, but reopens that decision.
- The design was reviewed against the repository as it was on 2026-12-30.
  Workflow names, job permissions and line references may have moved by the
  time this is taken up, so the plan needs checking first.

## Technical Notes

- The plan builds on the requirement and lock model that PP-1111 adds in
  `tasks/shared/python_requirements.py`, and on Dependabot's first pull
  requests, which supply its fixtures and committer identity.
- The plan's entry conditions include a trial on a temporary protected branch.
  It checks that GitHub refuses to merge a head pushed after automatic merging
  was enabled, which the workflow relies on if its disabling job fails.

## Drafting Notes

- Priority is low because the user deferred the item.
- "Some weeks" is the user's wording; no number of weeks or updates was set.
- The two criteria on classification and repository settings come from PP-1111
  unchanged in meaning. Those on withdrawal, switching off and the release
  jobs state what the reviewed plan already promised.
- The risk that two pull requests merged against the same `main` land an
  untested combination stays documented in PP-1111, because it also holds for
  merges by hand.
- The item has not been through a work-item review. It needs one, and answers
  to its open questions, before it is ready.

## References

- Split from: PP-1111,
  `meta/work/PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Plan, holding the reviewed design:
  `meta/plans/2026-12-30-merge-in-range-dev-dependency-updates-automatically.md`
- PP-1111's plan:
  `meta/plans/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Reviews of the design:
  `meta/reviews/plans/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-review-1.md`
  and
  `meta/reviews/plans/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-review-2.md`
- Codebase research:
  `meta/research/codebase/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
