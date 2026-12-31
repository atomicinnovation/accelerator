---
type: "pr-description"
id: "401"
title: "[PP-1135] Attest only the files that a release publishes"
date: "2026-12-30T22:13:03+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1135"
parent: "work-item:PP-1135"
relates_to: ["work-item:PP-1126"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/401"
pr_number: 401
tags: ["ci", "security", "release", "github-actions"]
revision: "85a3e76a2b71fecd9ffa03d9bab3e81d4fafc61a"
repository: "accelerator"
last_updated: "2026-12-31T15:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1135] Attest only the files that a release publishes

## Summary

The release jobs gave build provenance to every file in `dist/release` whose
name starts with `accelerator-`. That is wider than what a release publishes,
so our provenance could name a file that no release contains. Each attest step
now attests exactly the published files, from the list that the upload uses. If
the folder holds anything else, or lacks something, the job stops before it
attests or publishes.

The risk was limited. It needed a job of a `main` run that was already
compromised, such a file would have been neither signed nor uploaded, and the
launcher trusts the signed manifest, not provenance. Nothing suggests that it
happened.

**This pull request merges as part of one stack of seven.** From the bottom up
it is #401, #397, #398, #399, #400, #403, #404. They merge together through
#404, the top one. #397 and #398 must never merge alone.

## Changes

- **The list**: `published_files()` in `tasks/github.py`, formerly
  `_release_uploads`. It holds 135 files, the runtime archives included.
- **The check**: `attestation:check-published-files`, a new task. It names
  every unlisted entry in `dist/release`, every listed file that is missing or
  is a link or folder, and a manifest that omits a runtime archive. If all is
  well, it writes a checksums file and hands its path to the attest step.
- **`main.yml`**: the check stands between sign and attest in all three cuts.
  The attest steps take its checksums, not paths. Both release jobs download
  the four runtime artifacts by exact name.
- **The four `accelerator-verify-<platform>` programs** are no longer attested.
  They ship inside the plugin and are not release files. The check knows them
  by exact name.
- **Tests**: rules for `main.yml` that list what each of these steps may have
  and hold the exact sign and finalise commands. A rule for every workflow file
  allows attesting only in the two release jobs. More tests keep the signing
  lists, the staged binaries and the assembled runtimes in step with the
  published list.
- **Documents**: `RELEASING.md` says what to do after a refusal. The checklist
  for a new sub-binary now points to the list.
- **`meta/` and the Linear sync record**: the work item, plan, reviews and
  validation.

## Context

- Work item:
  `meta/work/PP-1135-attest-only-the-files-that-a-release-publishes.md`
- Plan:
  `meta/plans/2026-12-30-PP-1135-attest-only-the-files-that-a-release-publishes.md`
- Found by the review of #396

## Testing

- [x] The bare `mise run`, `mise run fix` and `mise run check` exit 0
- [x] The check passes with the 135 real names and refuses an extra, missing,
      linked or folder entry by name
- [x] Six breakages of the real `main.yml` each fail its test, which names the
      job and the step. Each rule, switched off, fails a test of its own
- [ ] The CI of #404, which holds this change
- [ ] The first prerelease after the merge, as described below

## Notes for Reviewers

**What this pull request cannot prove.** Its CI runs neither release job. Only
the first prerelease after the merge proves the change on a real release: its
attestation must name the same files, with the same digests, as the release.
The plan's section "Proof with the first prerelease" has the commands, which
only read. The two attest steps in `release` run first with the next stable
release. Until then the evidence is that all three cuts have the same steps,
and that a test holds them to it.

**What a refusal does.** The check runs before the first step that commits,
tags, pushes or creates a release, so the refused cut leaves nothing behind.

| Refused cut | What users have | What to do |
| --- | --- | --- |
| Prerelease | The previous prerelease. This run's stable release cannot start | Correct the cause and merge. That push cuts the same version. Approve no waiting run until the cause is known: older runs do not depend on this job |
| Stable release | The previous stable release. The post-stable prerelease and the docs deployment are skipped | Correct the cause, merge, wait for that push's prerelease, and approve that newer run |
| Prerelease after a stable release | The new stable release, complete | Do not re-run the job. Correct the cause and merge. That push cuts the prerelease. Approve no waiting run before it has succeeded. The docs site waits for the next stable release |

One refusal is harmless: a change to the published files that merges after a
run started and before its job pulls `main`. A newer run succeeds.

**Runs that already wait for approval.** On 2026-12-30, 37 `main` runs were
waiting for a stable release. Each keeps its old workflow, so it still
downloads by pattern and attests by wildcard. To release with the check,
approve a run that started after the merge.

**How to undo it.** Restore the attest and download steps in `main.yml`, their
workflow tests and the text about them, but keep the task. Runs that wait for
approval keep the new workflow and use the newest tasks, so their check step
would fail without it. Remove the task when no such run is waiting.
