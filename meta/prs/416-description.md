---
type: "pr-description"
id: "416"
title: "Bring the work items up to date after v1.24.0-pre.158"
date: "2027-01-01T09:58:41+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1033", "work-item:PP-1111", "work-item:PP-1114", "work-item:PP-1121", "work-item:PP-1125", "work-item:PP-1126", "work-item:PP-1132", "work-item:PP-1135", "work-item:PP-1138", "work-item:PP-1141"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/416"
pr_number: 416
tags: ["work-management"]
revision: "0e054d63e802e98bee1e3525fd518bad86d43de3"
repository: "accelerator"
last_updated: "2027-01-01T09:58:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Bring the work items up to date after v1.24.0-pre.158

## Summary

The commits of this pull request hold records only: criteria that `main` and the last prereleases have now proved, five items closed, and what the others still need.

**It is the top of a stack of two, and it also brings in #414.** That one closes the trial of two test workers and steadies a few tests. Both merge together through this pull request, so its base is `main` and its CI runs on the whole stack.

## Changes

| Item | Status | Recorded | Still open |
|---|---|---|---|
| PP-1033 | in progress → done | 19 prereleases counted from 24 December, one on the merge path, none failed because `main` moved | Nothing |
| PP-1111 | ready → done | The Dependabot tab lists `uv.lock` alone, without a configuration error | In its plan only: the first update inside its range |
| PP-1126 | ready → done | The fresh tools took 20, 20 and 25 s to install | Nothing |
| PP-1135 | ready → done | `v1.24.0-pre.156` published 135 files and attested the same 135 | In its validation only: the next stable release |
| PP-1138 | ready → done | Each criterion checked against #404; Prepare and Attest passed in the first prerelease after it | Nothing |
| PP-1141 | done | The lane's median fell by 563 s on Ubuntu and 772 s on macOS | Nothing |
| PP-1121 | done | No false warning on `main`, and the new evidence explained two failures | Nothing |
| PP-1132 | ready | `v1.24.0-pre.156` ships the new Node on four systems; issue #392 is closed | Node's announcements read by a person on the day of the merge, the scheduled guard run, and the third pull request |
| PP-1114 | ready | What is known about the hung browser starts | The cause, and 19 more clean macOS jobs |

It also adds:

- **PP-1125's plan:** the user read the question after a lapse and found it clear.
- **The review of #409.** Its findings were fixed before the merge.
- **The Linear sync record** of these items and of PP-1108.

## Context

| Run | What it is | Proves |
|---|---|---|
| 52631415021 | `main`, published `v1.24.0-pre.149` | PP-1033's merge path |
| 53029346555, attempt 2 | `main`, published `v1.24.0-pre.156` | PP-1135; PP-1138; PP-1132; PP-1126's second time |
| 53045320918 | `main`, published `v1.24.0-pre.157` | PP-1126's third time; PP-1121; PP-1132's kept archives |
| 53053643987, 53057749249, 53060002326 | the first three runs of `main` after #413 | PP-1141 |

## Testing

- [x] The figures were read again from GitHub's runs, job logs, release and attestation
- [x] `mise run fix` changes nothing, and `mise run check` and the bare `mise run` exit 0
- [x] The sync was previewed first. It showed ten updates and nothing else, and then did exactly that
- [x] The sync record differs from `main` in those ten entries only
- [ ] This pull request's CI

## Notes for Reviewers

- **PP-1033:** merges were mostly held back by the merge watch during the count. So the merge path has run once in practice, not often. One counted prerelease failed for another reason: GitHub did not serve an uploaded file.
- **PP-1114:** the hosted macOS machine seems to stall once, about five minutes into a job. 13 of 26 jobs whose browser lane ran then were hit, and none of the other 18.
- **PP-1132:** the user tried the driver with `v1.24.0-pre.157`, which has the same pins as `v1.24.0-pre.156`.
