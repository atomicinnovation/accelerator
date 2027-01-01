---
type: "pr-description"
id: "425"
title: "[PP-1148] Publish a release's files faster without weakening its checks"
date: "2027-01-01T17:02:34+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1148"
parent: "work-item:PP-1148"
relates_to: ["work-item:PP-1033", "work-item:PP-1135"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/425"
pr_number: 425
tags: ["ci", "performance", "release", "github-actions"]
revision: "ed0319cd0728bd38aed6f39e4f5b7a9cb81c227a"
repository: "accelerator"
last_updated: "2027-01-01T17:02:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1148] Publish a release's files faster without weakening its checks

## Summary

"Create prerelease" spends about eleven of its 29 minutes on sending 135 files to
GitHub one by one, reading back the signed ones one by one, and fetching
branches that it does not need. This pull request uploads and checks in
parallel, and fetches one branch. A release stays a draft until every file is
there and every check has passed. Publishing it is still the last step.

| Step | Today (run 53150640227) | Expected |
| --- | --- | --- |
| Upload of 135 files | 543 s | 80 to 115 s, an estimate from the time of each file |
| 65 checks, 78 downloads | 122 s | 25 to 45 s |
| `git pull` in prepare | about 16 s | about 2 s, an estimate |

The stable release runs the same code twice, so it gains twice.

## Changes

- **One upload.** `upload_and_verify_release` sends all files with one
  `gh release upload`. gh 2.89.0 sends five at a time. That is the pinned version,
  and the log of the release job shows it first on the `PATH`.
- **The draft is compared with the local files** after each upload, by name,
  size and digest. Finalise sends only missing or different files again. It tries
  four times in all, with waits of 10, 30 and 90 seconds, or of 60, 120 and 240
  seconds after a rate limit.
- **Six checks at once.** They are the same checks. All end before anything is
  published, and the log names each file that failed.
- **Prepare pulls one branch**, the one that it is on, by its full ref, and no
  tags. A short name would let a tag called `main` stand in for the branch.
- **The alert names the error** that stopped the release. Until now it said
  `AssetVerificationError` for every failure.
- `RELEASING.md` describes an upload that breaks off.

## Which guarantee each change touches

| Guarantee | How it stays | Test |
| --- | --- | --- |
| An incomplete release is never visible | The draft is published only after the comparison and every check | `test_an_upload_that_keeps_failing_leaves_a_draft`, `test_a_file_that_never_arrives_leaves_a_draft_and_is_named`, `test_every_check_is_over_before_the_release_is_published` |
| Every hash and signature check is made | The list of checks is unchanged, and no result is lost | `test_every_file_that_fails_its_check_is_named`, `test_a_check_that_ends_its_thread_fails_the_run` |
| The attested files are the published files | Both still come from `published_files()` | `test_every_published_file_goes_up_in_one_call`, `test_a_file_added_to_the_published_list_is_uploaded_and_attested` |
| Push, draft, upload, checks, publish | The order is unchanged | `test_finalise_onto_a_moving_main.py`, `test_publishing_once_is_the_last_call` |
| A moved `main` is merged, for both kinds of release | The clone needs neither other branches nor tags | `test_pulling_the_released_branch.py` |
| An existing version is refused | The push is atomic and fails on the tag | `test_a_release_of_an_existing_version_is_refused_without_its_tag_locally` |

This comparison also covers 57 files that no check reads back, such as the debug
archives and the notices. Until now nothing looked at them after the upload.

## When something goes wrong

- **A cancelled job** stops the upload and publishes nothing. gh now runs as a
  direct child, because invoke answers an interrupt by passing it on and
  continuing.
- **A job that dies** leaves a draft, maybe with half a file. Nothing else can
  publish it.
- **The upload step run again for the same version**, with the same signed files,
  replaces every file and then checks and publishes, as today.
- **A re-run of the job** pulls `main` and cuts the next version, as today. The
  signed files of a CI job go with its runner, so a draft that it leaves cannot be
  completed later. `RELEASING.md` now says so.
- **A finished file with other content** is replaced and raises a warning. A file
  without a digest is compared by size, and the log names it.

## Context

- Work item:
  `meta/work/PP-1148-publish-a-release-s-files-faster-without-weakening-its.md`
- Related: PP-1033 and PP-1135. PP-1019 also asks for a parallel upload.

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0.
- [x] The new checks ran against the published `v1.24.0-pre.162`, reading only: 49
      checks, without the runtime archives, passed with the real signatures. They
      took 86 s one at a time and 29 s six at a time.
- [x] The comparison read that release: 135 files, all whole, each with a
      digest.
- [x] Removing the checks, the cancelling, the retry of only what is due, or the
      alert on an interrupt fails a test each.
- [ ] The first prerelease after the merge: the times of both steps, 135 files
      attested and published, none missing.

## Notes for Reviewers

- **Only a real prerelease can prove** the upload time, and that GitHub accepts
  135 uploads in under two minutes. GitHub says that it allows about 80 such
  requests a minute. If it refuses some, finalise waits a minute and sends the
  rest.
- **GitHub also names about 500 an hour.** Runs that follow each other without a
  gap could upload about 400 files an hour. If that limit holds longer than the
  waits, the job fails and the draft is abandoned.
- **A download that fails still fails the release**, as today. The downloads have
  no retry, and they now follow the uploads more closely.
- **How to undo it:** revert this pull request. Each measure is one commit and can
  be reverted alone, except that the checks' commit follows the upload's.
