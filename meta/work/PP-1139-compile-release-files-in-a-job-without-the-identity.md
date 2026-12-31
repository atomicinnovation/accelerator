---
type: "work-item"
id: "PP-1139"
external_id: "PP-1139"
aliases: ["draft-s01qmb"]
title: "Compile release files in a job without the identity permission"
date: "2026-12-30T23:23:36+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1138", "work-item:PP-1026", "work-item:PP-1127"]
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T23:23:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1139: Compile release files in a job without the identity permission

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Release files are compiled in the same job that signs and attests them. This
task moves the compilation to a job that has no identity permission and no
release secret. The release job then only signs, checks and attests.

**Deferred.** On 2026-12-30 the user, the maintainer Toby Clemson, decided not
to do this now. It starts only when he says so.

## Context

"Release jobs" are `prerelease` and `release` in `.github/workflows/main.yml`.
They hold the permission `id-token: write`, with which a job proves to others
which workflow it is. They also compile Rust code and install npm packages, and
both can run code from outside packages.

PP-1138 stops those programs from being handed the means to use the permission.
That closes the direct way only. It is not full isolation. GitHub gives a
permission to a whole job, so only a job of its own separates the two fully.

`assemble-runtime` already works this way: it has no permissions, and the
release jobs check its files against `pins.toml` before they sign them. Compiled
files have no checksum known in advance, so that check cannot be copied as it is.

## Requirements

1. The files that we ship are compiled in a job without `id-token: write`,
   without write access to the repository and without the release secrets.
2. The release job runs no build script, procedural macro or npm install script.
   It takes the files, checks them, signs them and attests them.
3. The release job refuses files that did not come from that build job of the
   same run and the same commit.
4. Both places that build are covered: `prerelease`, and `release` with its two
   builds.
5. Today's checks of the compiled files stay.

## Acceptance Criteria

These are a first version. They are completed when the open questions are
answered.

- [ ] Given `main.yml`, when its jobs are read, then no job with
      `id-token: write` compiles code or installs packages, and a test fails if
      one does.
- [ ] Given a file that was changed or swapped between the two jobs, when the
      release job checks it, then the job fails before it signs or attests
      anything.
- [ ] Given a release, when its attestation is verified, then it names the same
      workflow, repository and commit as before.
- [ ] Given `prerelease` runs before and after the change, when their times are
      compared, then the difference is within what the user accepted.

## Open Questions

1. How do the files pass safely from one job to the other? The release job must
   know that they are the ones the build job made. GitHub's workflow artifacts
   are the obvious way. It must be settled who can write them, and what the
   release job compares them with.
2. What does it cost in time? The files must be uploaded and downloaded, and a
   second job needs its own runner and its own setup.
3. The release job sets the version before it compiles, and both happen under
   one lock. Where does that step go, so that two releases cannot take the same
   version?
4. `release` builds twice, and nothing may come between the two. How is that
   kept with separate jobs?
5. Is a compiled file still worth attesting if the attesting job did not build
   it? What should the attestation then say?

## Dependencies

- Blocked by: the user's decision to start.
- PP-1026 may split the prerelease build into one job for each platform. That
  needs the same passing of files, so the two should be designed together.
- PP-1127 settles which jobs may write to the caches. The new build job needs a
  place in that design.

## Assumptions

- GitHub still grants the permission to whole jobs and not to single steps.

## Technical Notes

- `RELEASE_BUILDING_JOB_KEYS` in `tasks/shared/release_fidelity.py` must list
  the new job.

## Drafting Notes

- Priority is medium because PP-1138 closes the direct way first.
- The status stays `draft` because the user deferred the item and its questions
  are open.

## References

- Related: PP-1138, PP-1026, PP-1127
