---
type: "work-item"
id: "PP-1150"
external_id: "PP-1150"
aliases: ["draft-phyy13"]
title: "Build the visualiser server once per target in the release jobs"
date: "2027-01-01T18:18:56+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1148"]
relates_to: ["work-item:PP-1026", "work-item:PP-1042", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
tags: ["ci", "performance", "release", "build-system"]
last_updated: "2027-01-02T11:06:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1150: Build the visualiser server once per target in the release jobs

**Kind**: Task
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

The jobs "Create prerelease" and "Create release" compile the visualiser server
twice for each of the four targets, and ship only the first of the two. This task
makes them compile it once. That should save most of the six minutes that the
first build takes, as long as the shipped server works as before.

## Context

`prerelease:prepare` and `release:prepare` first build the server alone for each
target. Then they build the whole `cli/` workspace for the same targets, and the
server is a member of it. The second build writes its server to the same path as
the first, after the first was copied for publishing. Nobody uses the second.

Read from run 53150640227, which published `v1.24.0-pre.162`:

| Target | Server alone | Whole workspace |
| --- | --- | --- |
| macOS on ARM | 52 s | 128 s |
| macOS on Intel | 52 s | 124 s |
| Linux on ARM | 120 s | 124 s |
| Linux on x64 | 114 s | 124 s |
| **Sum** | **338 s** | **500 s** |

With the steps between the builds, the first four take about 350 s. The whole
prepare step takes 899 s. The jobs run one at a time, so the time holds up every
later release too. A stable release runs the same code twice: once for itself and
once for the prerelease that follows it.

**Why it is not a pure deletion.** Cargo turns on each optional part of a library,
a "feature", when any selected program asks for it. A build of the whole workspace
therefore gives the server some features that only other programs ask for. The two
servers of today are not the same file. On 2027-01-01 the user decided to build it
once, as a pull request of its own, with the server's tests run on that build, and
to hear the result before the merge.

## Requirements

1. In one prepare, of either kind, the server is compiled once for each target.
2. What changes in the features of a shipped program is listed, with what each
   change means. An option that changes none is taken if it saves at least four
   fifths of what the fastest option saves, measured on one computer with three
   build jobs, as many as the runner has processors.
3. The published files, their names, the signing, the checksums, the manifest, the
   attestation and the order of publishing stay.
4. Every check of today's server file stays: the file format for its target, no
   `dev-frontend` bypass and no test-loopback marker. Each is made before the file
   is copied for publishing.
5. The server holds the frontend that the same job has just built.

Out of scope: building the targets in parallel jobs (PP-1026), building without a
new version stamp (PP-1042), permissions, environments, approval gates and
triggers.

## Acceptance Criteria

Before the merge:

- [x] Given a stand-in for cargo, when either prepare runs, then no two of its
      cargo calls compile the server for the same target, and one does for each of
      the four.
- [x] Given cargo's own list of build units for each of the four targets, when the
      old and the new selection are compared, then every feature that a shipped
      program gains or loses is in the pull request's text, with its meaning.
- [x] Given a server that is for the wrong target, has the `dev-frontend` bypass or
      has a test-loopback marker, when it is built, then prepare fails and the file
      is not copied for publishing.
- [x] Given the old and the new server for this computer, when both serve one copy
      of this repository's `meta/`, then `--version`, `--help`, `start`, `status`
      and `stop` say the same. Every GET route that ends gets the same status,
      headers and body, apart from dates and ports: with every kind of document, a
      sample of the documents, each frontend file, and with and without
      compression. The number of requests is recorded. Where the old server's answer
      varies from run to run, both give the same variants.
- [x] Given the features of the new server, when the server's own tests run with
      them in the release profile, then they pass.
- [x] Given either prepare, when it runs, then the frontend build ends before the
      server's compile starts. Given the new server for this computer, when it is
      asked for each frontend file, then it sends the bytes of the built one.
- [x] Given the feature changes, the comparison and the test results, when the user
      has heard them, then their word on the merge is recorded here.
- [x] Given the change, when `mise run` runs locally, then it exits 0.

After the merge, from an ordinary run on `main`:

- [x] Given the first prerelease that this change is part of, when its log and its
      release are read, then the seconds of prepare are recorded here, the release
      has every file of the published list with none missing, and each server's
      published digest is the one in the manifest and in the attestation.

Whoever does this item records the run id and the times here. Nobody starts,
re-runs or approves a workflow for this proof.

**The user's word.** On 1 January 2027 the user heard the result and decided that
the pull request, #433, merges as early as possible. It merged that day at 20:44
UTC.

**The first prerelease.** Run 53197026059 published `v1.24.0-pre.165` on
1 January 2027. It compiled the server once for each target.

- Prepare took 359 s on 5 processors. `pre.163`, also on 5, took 474 s, so this
  is 115 s less.
- On 3 processors, prepare took 934, 1,077 and 947 s in the next three runs
  (53233789910, 53248647335 and 53248652994). The four runs before the change
  took 1,158, 1,157, 911 and 1,198 s. So the median fell from 1,158 to 947 s.
  The forecast was 340 s less.
- The release has 135 files, with the same names as `pre.163`.
- The published digest of each of the four servers is in the manifest, and the
  attestation gives the same one.
- Each server is about 0.5 MB larger than in `pre.164`.
- `pre.164`, from run 53191115882, already holds this change in its source,
  because that job pulled the newest `main`. But it had started with the older
  build code, and its log shows the server compiled twice for each target. So it
  is not the proof.

## Open Questions

None.

## Dependencies

- Blocked by: PP-1148, because this work stands on its code and merges after it.
- Blocks: nothing.
- PP-1026 would build the targets in parallel jobs. If it is done, this saving is
  made once in each of those jobs. It also wants to build only the shipped
  programs, which changes what decides the features, so it must compare them again.
- PP-1042 would stop a new version from compiling the workspace again. It does not
  remove the second server.

## Assumptions

- The times of the next runs are like those of run 53150640227. Runs of the same
  day took 62 to 147 s for a server alone.
- For the targets that this computer cannot run, the comparison of the build units
  is enough before the merge. The features are the same kind of change on each.

## Technical Notes

**Size**: S.

- `tasks/build.py` holds both builds, and `tasks/release.py` calls them.
- `cargo build --unit-graph` prints the exact units and features of a selection
  without building anything.

- The option chosen ships the server of the workspace build. 24 of its libraries
  gain features, seven are new, and nothing is lost. The option that changes
  nothing saves about half as much computing time here, and about 70 s against
  338 s on the runner.
- The old and the new server were compared with 808 requests, six times each: 801
  answers have the same bytes. The other seven vary in the old server too, mostly
  in the order of a list.
- All four servers pass the staging checks. The two for macOS were run, and the two
  for Linux were not.
- The server's own tests: 512 pass with the features that ship, in the release
  profile.

## Drafting Notes

- The time of the first real prerelease is a fact to record and not a limit to
  pass, because the runner decides much of it.
- A child of PP-1014, because it is part of "Merge to release" there.

## References

- Related: PP-1014, PP-1026, PP-1042 and PP-1148
- Run 53150640227
