---
type: "work-item"
id: "PP-1148"
external_id: "PP-1148"
aliases: ["draft-jd8608"]
title: "Publish a release's files faster without weakening its checks"
date: "2027-01-01T16:11:37+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "high"
relates_to: ["work-item:PP-1033", "work-item:PP-1135", "work-item:PP-1019"]
tags: ["ci", "performance", "release", "github-actions"]
last_updated: "2027-01-02T11:06:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1148: Publish a release's files faster without weakening its checks

**Kind**: Task
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

The job "Create prerelease" spends about eleven of its 29 minutes on sending
135 files to GitHub one by one, reading back the signed ones one by one, and
fetching branches it does not need. This task does the first two in parallel and
drops the third. Every check and the order of publishing stay.

## Context

The job runs for each push to `main`, one run at a time. A stable release runs
the same code twice. So slow publishing holds up every later release.

Read from run 53150640227, which published `v1.24.0-pre.162`:

| Step | Today | Cause |
| --- | --- | --- |
| Upload | 543 s | One `gh release upload` process for each of 135 files |
| Read back and check | 122 s | 78 downloads for 65 checks, one after another |
| `git pull` in prepare | about 16 s | It fetches every branch, also all `ci-experiment/*` |

Two other runs on the same day took 539 s and 527 s for the upload.

On 2027-01-01 the user decided to take these three measures in one pull request.
Building the visualiser server once is a fourth measure, with its own pull
request later.

## Requirements

1. Finalise sends all files with one `gh release upload`. If that fails, or the
   draft then lacks a file or holds one with another size or digest, it sends
   only those files again. It tries four times in all, and waits 10, 30 and 90
   seconds between them, or 60, 120 and 240 seconds after a rate limit. After
   the fourth try the job fails.
2. Finalise runs its checks of the uploaded files several at a time, between 5
   and 8. It waits for every result. Each failed file is named in the log.
3. Prepare pulls only the branch that it is on.
4. These guarantees stay, for the prerelease and for the stable release:
   - a release is a draft until all its files are there and every check has
     passed, and publishing it is the last step
   - each hash and signature check of today is made
   - the attested files are the published files (PP-1135)
   - push, then draft, then upload, then checks, then publish
   - no failure deletes a tag or a draft
5. A cancelled job publishes nothing. Its draft stays. The upload step run again
   for the same version, with the same signed files, completes it. A CI job keeps
   those files only while it runs, so a draft that it leaves is abandoned, as
   today. Re-running the job cuts the next version, as PP-1033 says.

Out of scope: what is built, the signing, permissions, environments, approval
gates and triggers.

## Acceptance Criteria

Before the merge:

- [x] Given a stand-in for gh, when finalise runs, then one upload call carries
      every published file, and the last call publishes the release.
- [x] Given an upload that breaks off and leaves half a file, when finalise runs,
      then the second call carries only the missing and the half file, and the
      published release holds every file whole.
- [x] Given an upload that reports success but lost a file, when finalise runs,
      then that file is sent again. This also holds for a debug archive, which no
      later check downloads.
- [x] Given an upload that keeps failing, when finalise has tried four times,
      then it fails with gh's reason, each wait was longer than the one before,
      the release is still a draft, and no call deleted anything.
- [x] Given a rate limit in gh's error, when finalise retries, then it has first
      waited 60 seconds or more without any request.
- [x] Given checks that wait for each other, when finalise runs them, then six
      run at once and never more.
- [x] Given a whole draft, when finalise runs, then it makes the same checks as
      before, 65 for 78 downloads, and all end before the release is published.
- [x] Given a finalise of either kind, when it succeeds, then it pushed first,
      then created the draft, then uploaded.
- [x] Given several uploaded files that fail their check, when finalise runs,
      then every check ends, the log names each failed file, and the release is
      still a draft.
- [x] Given an interrupt during the upload or during the checks, when finalise
      ends, then the release is still a draft. Given the upload step run again for
      that version, with the same signed files still on disk, then every file is
      there and it is published.
- [x] Given a shallow clone with the workflow's fetch settings and a `main` that
      has moved, when prepare pulls, then the clone is at the newest `main` and
      holds no other branch.
- [x] Given a release prepared from that clone, when `main` moves again before
      the push, then finalise merges and publishes, for both kinds of release.
- [x] Given the change, when `mise run` runs locally, then it exits 0.

After the merge, from an ordinary run on `main`:

- [x] Given the first prerelease that this change is part of, when its log, its
      release and its attestation are read, then the seconds of the upload, of the
      checks and of the pull are recorded here, the release has every file of
      the published list (135 today) with none missing, and the attested names and
      digests equal the published ones.

Whoever does this item records the run id, the times and the counts here. Nobody
starts, re-runs or approves a workflow for this proof.

Measured on 1 January 2027. Run 53191115882, attempt 2, published
`v1.24.0-pre.164`, the first prerelease with this change. Run 53197026059
published the next one:

| What | `pre.163`, before | `pre.164` | `pre.165` |
| --- | --- | --- | --- |
| Processors of the runner | 5 | 3 | 5 |
| Pull, with the start of its task | not read | 18 s | 1 s |
| Upload of 135 files | not read | 103 s | 76 s |
| 65 checks | not read | 25 s | 22 s |
| Whole finalise step | 731 s | 135 s | 104 s |

- Each log shows one upload call and no second try. The pull fetched `main`
  only.
- Each release has 135 files, all whole, with the same names as `pre.163`.
- Each attestation names 135 files. Their names and digests equal the published
  ones.

## Open Questions

None.

## Dependencies

- Blocked by: nothing.
- Blocks: nothing.
- PP-1019 also asks for a parallel upload, and then for publishing the runtime
  archives once for each pin. This task does the first part only. PP-1019 is a
  draft and keeps the second part.
- Outside system: GitHub's release service and its rate limits.
- The user decides whether PP-1019 then loses its first part. This task does not
  change it.

## Assumptions

- gh 2.89.0, the version that `mise.toml` pins and the release jobs put first on
  their `PATH`, sends up to five files at once. Its source says so. A later gh may
  choose another number.
- GitHub says that it allows in general no more than 80 requests a minute that
  create content. 135 uploads in about 100 seconds are near that. If GitHub
  refuses some, requirement 1's wait and retry finish the upload a minute or more
  later.
- GitHub also allows in general no more than 500 such requests an hour. Runs that
  follow each other without a gap upload up to about 400 files an hour once this
  is in place, and a stable release among them could bring more. If that limit
  holds longer than the waits, the job fails and the draft is abandoned.

## Technical Notes

**Size**: S.

- Expected from the logs: 80 to 115 s for the upload, 25 to 40 s for the checks
  and about 2 s for the pull. That is about 9 minutes less for each prerelease.
- gh stops at the first file that it cannot upload, and can leave a file whose
  state is `starter`. `gh release view --json assets` gives each file's name,
  size, state and digest.
- The version comes from `plugin.json`, so no tag is needed in the clone.

## Drafting Notes

- The time of the first real prerelease is a fact to record and not a limit to
  pass, because GitHub's service and the runner decide much of it.
- The checks that compare the draft with the local files also cover 57 files that
  are not read back today. That is a gain, not a replacement of a check.

## References

- Related: PP-1033, PP-1135 and PP-1019
- Run 53150640227, and runs 53142740328 and 53136567324 for comparison
- The source of gh 2.89.0:
  <https://github.com/cli/cli/blob/v2.89.0/pkg/cmd/release/shared/upload.go>
- GitHub's rate limits:
  <https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api>
