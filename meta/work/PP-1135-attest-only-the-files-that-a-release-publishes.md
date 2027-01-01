---
type: "work-item"
id: "PP-1135"
external_id: "PP-1135"
aliases: ["draft-kpy84v"]
title: "Attest only the files that a release publishes"
date: "2026-12-30T19:41:54+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "high"
tags: ["ci", "security", "release", "github-actions"]
last_updated: "2027-01-01T09:42:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocked_by: ["work-item:PP-1126"]
---
# PP-1135: Attest only the files that a release publishes

**Kind**: Task
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

The release jobs give build provenance to every file in `dist/release` whose
name starts with `accelerator-`. That is wider than what a release publishes.
This task makes them attest exactly the published files, from the same list that
the upload uses, and stop before attesting if the folder holds anything else or
lacks something.

## Context

"Build provenance" is GitHub's signed statement that a file came from a given
run of our workflow. "The release jobs" are `prerelease` and `release` in
`.github/workflows/main.yml`. "The user" is the maintainer, Toby Clemson.

**How it works today.** Each release job downloads the four runtime artifacts
that `assemble-runtime` uploaded, one for each platform, into `dist/release`.
It selects them with the pattern `accelerator-runtime-*`, not by name. It then
builds the binaries into the same folder, signs, attests and publishes.
`prerelease` attests once. `release` attests twice: for the stable release and
for the prerelease that follows it.

**The weakness.** The three attest steps select files with
`dist/release/accelerator-*`. If another job of the same `main` run were
compromised, a file that it produced could reach that folder and get genuine
provenance from us, although no release contains it.

**How limited the risk is.**

- It needs a job of a `main` run that is already compromised. A pull request's
  run cannot do it: its artifacts belong to its own run.
- Such a file would not be signed with our release key and would not be
  uploaded to the release. Both steps use fixed lists.
- The launcher does not rely on provenance. It trusts the signed manifest.
  Provenance is an extra check that a person can make with
  `gh attestation verify`.
- What would be harmed is the meaning of that check: somebody could show a file
  that we never released, with provenance that names our workflow.
- There is no sign that this has happened.

**It is already inexact without an attacker.** The build also puts four
`accelerator-verify-<platform>` programs into `dist/release`. They ship inside
the plugin, not as release files, so they are neither signed nor uploaded. The
pattern attests them all the same. The attestation of `v1.24.0-pre.139` names
139 files, and that release has 135. The other four are these programs.

**The decision.** The review of pull request 396 (PP-1126) found the weakness,
which is older than that pull request. On 2026-12-30 the user decided to fix it
now, in the current programme of CI work. The number of this decision in that
programme is D58.

## Requirements

1. All three attest steps attest exactly the files that the release publishes,
   and no other file. No attest step selects files with a wildcard.
2. The list has one source, which the upload also uses. `_release_uploads` in
   `tasks/github.py` is that list today. The signing code builds its own lists
   from the same constants. A test requires that every file that is signed, and
   its signature, is on the published list.
3. After signing and before each attest step, a check compares the files with
   the list. The job stops, before anything is attested or published by that
   cut, if:
   - `dist/release` holds an entry that is neither on the list nor one of the
     four `accelerator-verify-<platform>` programs. This includes folders, links
     and hidden files
   - a file on the list is missing, or is not a regular file. This includes the
     four debug archives, which are in `skills/visualisation/visualise/bin`
   - the signed manifest lists no runtime archives. The upload would then leave
     them out. In these jobs a release always has them, so the check always
     expects them

   The message names every such path, and says so if the manifest lists no
   runtime archives. The rule about extra entries covers
   `dist/release` only. In the debug archives' folder, only listed files are
   attested.
4. The four `accelerator-verify-<platform>` programs are not attested. If they
   stay in `dist/release`, the check knows them by their four exact names, not
   by a pattern.
5. Both release jobs download the four runtime artifacts by exact name. A
   missing artifact stops the job. The names agree with those that
   `assemble-runtime` uploads and with the four release platforms.
6. A workflow test covers both jobs and all three attest steps. It fails, and
   names the job and step, for each of these changes:

   | Change | On |
   | --- | --- |
   | An attest step selects files with a wildcard | Each of the three |
   | An attest step takes its files from anything but the checked list | Each of the three |
   | The check is missing, or is not between the sign step and the attest step | Each of the three |
   | The check step runs anything but the one expected command, or has an `if` or `continue-on-error` | Each of the three |
   | The attest step has an `if` or `continue-on-error` | Each of the three |
   | A download selects artifacts by pattern, or names no artifact | Both jobs |
   | An artifact name is missing or is not one that `assemble-runtime` uploads | Both jobs |
7. The tests and text that describe the wildcard are corrected:
   - `test_attest_globs_cover_every_published_asset` and
     `test_registration_docs.py`, which require it today
   - `tasks/README.md`, point 9 of the checklist for a new sub-binary
   - `RELEASING.md`, the release flow and the tables of both jobs' steps
   - comments in `tasks/build.py`, `tasks/github.py` and `tasks/shared/paths.py`
     that name the glob

Out of scope:

- Which caches other jobs may write. PP-1127 covers that.
- Where `cosign` comes from. PP-1128 covers that.
- The fresh install of the release jobs' tools. PP-1126 covers that.
- What the files on the list contain. The checks that exist stay as they are:
  pinned checksums for the runtime archives and signatures.
- Attestations that already exist. They stay as they are.

## Acceptance Criteria

Before the merge:

- [x] Given the published files in their two folders, and the four
      `accelerator-verify-<platform>` programs in `dist/release`, when the check
      runs, then it passes and gives the attest step the published files only:
      135 paths, if the set of published files has not changed by then.
- [x] Given that state with one more entry in `dist/release`, when the check runs, then it fails
      and names the entry. Tests cover a file whose name starts with
      `accelerator-`, a file with another name, a hidden file, a folder and a
      link.
- [x] Given that state without one listed file, when the check runs, then it
      fails and names the file. Tests cover a binary, a signature, the manifest,
      a runtime archive and a debug archive.
- [x] Given that state with a link, and then a folder, in place of a listed file,
      when the check runs, then it fails and names the path.
- [x] Given that state with two extra entries and one listed file missing, when
      the check runs, then the message names all three.
- [x] Given no runtime archives and a signed manifest that lists none, when the
      check runs, then it fails and names the missing archives.
- [x] Given every listed file, but a signed manifest that lists no runtime
      archives, when the check runs, then it fails and says so.
- [x] Given a file that a test adds to the source of the published list, when
      the upload list and the attest list are read, then both contain it.
- [x] Given the lists of files to sign, when a test compares them with the
      published list, then each signed file and its signature are on it.
- [x] Given `main.yml`, when the workflow test runs, then it passes. Given each
      change in requirement 6's table, then it fails and names the job and the
      step.
- [x] Given the tests and text in requirement 7, when they are read, then none
      says that a wildcard selects the attested files.
- [x] Given the change, when `mise run` runs locally, then it exits 0.

After the merge, from ordinary runs on `main`:

- [x] Given the first prerelease that this change is part of, when its
      attestation and its release are read, then the names and SHA-256 digests
      of the attested files equal those of the release's files, with none extra
      and none missing.
      *Evidence (2026-12-31):* `v1.24.0-pre.156`, run 53029346555, attempt 2, job
      164217897274. The release has 135 files, and attestation 89548255 names the
      same 135, with equal names and digests. None is extra and none is missing.

Whoever does this item records the run id and both counts here. If the check
stops a release job, they find the cause, correct it and tell the user. Nobody
starts, re-runs or approves a workflow for this proof.

## Open Questions

None.

## Dependencies

- Blocked by: PP-1126, in pull request 396. It changes the same two jobs and the
  same workflow tests. Work can start when it has merged.
- Blocks: no item.
- PP-1127 and PP-1128 can go before or after this item.
- The last criterion waits for the first prerelease after the merge. It does not
  wait for a stable release. The next one is read in the same way when it
  happens, and a difference then is a new bug.
- Outside systems: GitHub's artifact and attestation services, as today.

## Assumptions

- Nobody relies on provenance for the four `accelerator-verify-<platform>`
  programs. No document tells users to check it, and they are not release files.
  If somebody does, they must be published or attested on purpose.
- A release from this workflow always contains the runtime archives. The code
  also allows a release without them, but `assemble-runtime` must succeed first,
  and it fails if it has nothing to upload.

## Technical Notes

**Size**: S to M — one check, two download steps and three attest steps, and
their tests. The workflow tests are the larger part.

Line numbers are those of `main` at `b781dad0`. Pull request 396 moves them.

- The downloads are at lines 1236 and 1427 of `main.yml`. The attest steps are
  at lines 1259, 1453 and 1490. A fourth pattern there,
  `skills/visualisation/visualise/bin/accelerator-visualiser-*`, selects the
  debug archives. No download writes to that folder.
- `upload_and_verify_release` in `tasks/github.py` reads from the signed
  manifest whether the release has runtime archives, and passes that to
  `_release_uploads`. The check asks the same function for the full list, with
  the runtime archives, whatever the manifest says.
- `sign_staged_binaries` and `sign_tree_artifacts` in `tasks/signing.py` have
  their own lists. `_CLI_RELEASE_BINARIES` in `tasks/build.py` is why the
  `accelerator-verify` programs are in the folder. `build:vendor-verify-shims`
  copies them from there into `bin/`.
- The attest action treats each `subject-path` line as a glob and ignores one
  that matches nothing, as long as another line matches. So a list of exact
  paths does not by itself notice a missing file. The check has to.
- The action accepts at most 1,024 files, and takes either paths or a file of
  checksums. The plan chooses.
- `download-artifact` takes one exact `name` for each step. With `name`, it
  fails if the artifact does not exist.
- Exact artifact names and the check are both wanted. A name says nothing about
  the files inside the artifact.
- `dist/release` is not cleaned between the two cuts of `release`. The file
  names carry no version, so the second cut replaces the first one's files and
  the same list fits both.
- The local `mise run prerelease` and `mise run release` do not attest. The
  check belongs to the workflow's path, so that old files in a developer's
  folder do not start to block them.

To read what was attested, take the
digest of a release's `manifest.json`, and ask GitHub's API for
`repos/atomicinnovation/accelerator/attestations/<digest>`. The payload names
every attested file.

## Drafting Notes

- This is a task and not a bug, because it hardens a process that works. The
  priority is high because the user decided to do it now, not because the risk
  is high.
- The user's wish was that a job stops for any file that is not on the list.
  Taken literally, that would stop every release, because of the four
  `accelerator-verify` programs. Requirement 4 is this draft's answer: known by
  exact name, and not attested.
- No parent is set, as in PP-1126, PP-1127 and PP-1128.
- PP-1126, PP-1127 and PP-1128 are named in the text but not linked in the
  frontmatter, because their files are not on `main` yet. Add the `blocked_by`
  link when pull request 396 has merged.
- The rule that signed files must be on the published list goes a little beyond
  the user's text. It is what keeps the separate signing lists from drifting.
- The first prerelease proves one of the three attest steps. The workflow test is
  the proof for the two in `release` until a stable release runs them. Waiting
  for one would keep the item open for an unknown time.

## References

- Related: PP-1126, whose review found this; PP-1127 and PP-1128
- Pull request 396: <https://github.com/atomicinnovation/accelerator/pull/396>
- The `v1.24.0-pre.139` release, read on 2026-12-30
- `RELEASING.md`, "Out-of-band provenance verification"
- The attest action's inputs:
  <https://github.com/actions/attest-build-provenance>
