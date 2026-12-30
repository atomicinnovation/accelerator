---
type: "pr-description"
id: "381"
title: "[PP-1096] Name every binary the release marker scan checks, servers included"
date: "2026-12-30T07:34:43+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1096"
parent: "work-item:PP-1096"
relates_to: ["work-item:PP-1022", "work-item:PP-1026"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/381"
pr_number: 381
tags: ["build-system", "ci", "release-guard", "test-loopback", "visualiser"]
revision: "576dd9e56831f881fe8ad9d3d0c6bd210a1b01a8"
repository: "accelerator"
last_updated: "2026-12-30T07:34:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1096] Name every binary the release marker scan checks, servers included

## Summary

Each release build scans its binaries for the marker of the test-only `test-loopback` feature, which must never ship. The scan printed nothing when it passed, and it never read the 4 visualiser servers a release attaches. It now covers those servers too, and prints one line for each binary that passes, so a release's log shows which binaries were checked.

## Changes

- **One step scans, names and stages.** `_stage_release_binary` in `tasks/build.py` scans a built file, prints its line and copies it into `dist/release/`. Both cross-compile tasks stage through it. A line looks like this:

  ```text
  test-loopback scan: accelerator-visualiser-darwin-arm64 (aarch64-apple-darwin) carries no marker
  ```

- **The visualiser servers are scanned.** `server_cross_compile` scans each server before staging it, on all 4 platforms. A marked server now stops a prerelease or a release, as a marked CLI binary already did.
- **A refusal names the staged file.** The error begins with the staged name, such as `accelerator-visualiser-darwin-arm64`, followed by the built path. Before, it gave only the built path.
- **The static-linking check runs before the scan.** Nothing can now refuse a binary after its line is printed.
- **A test ties the scan to the release's attachments.** `test_every_attached_binary_is_scanned` fails, and names the binary, when a release would attach an unarchived binary that no cross-compile task scans.
- **Documents.** `RELEASING.md` tells a maintainer what to do when the marker scan refuses: find the cause, and do not re-run the job or remove the scan. `tasks/README.md` says which binaries are scanned and which are not, and its checklist for a new sub-binary asks for the scan.

The remaining files are the work item, research, plan, reviews, validation report and Linear sync record.

## Context

- Work item: `meta/work/PP-1096-name-each-asset-the-prerelease-scan-checks-and-cover-the.md`
- Plan: `meta/plans/2026-12-30-PP-1096-name-each-asset-the-prerelease-scan-checks.md`
- Validation: `meta/validations/2026-12-30-PP-1096-name-each-asset-the-prerelease-scan-checks-validation.md`

PP-1022 could not show from the logs which binaries the scan had covered, which is why this item was raised. PP-1026 will split the same cross-compile into one job per platform. Whichever lands second keeps the servers in the scan and the named lines.

## Testing

After the rebase onto `main`:

- [x] The bare `mise run` exits 0
- [x] `mise run build-system:check` exits 0
- [x] Seven deliberate breaks each fail at least one of the new tests. They include removing the flush, staging the server without the scan, and dropping a CLI binary from the list
- [ ] On the first prerelease after the merge, the prepare log names every attached binary: 52 names at today's counts, which are the 48 attached binaries and the 4 `accelerator-verify` shims, which are not attached

## Notes for Reviewers

- **The third acceptance criterion stays open after the merge.** It is checked on the first prerelease after the merge that publishes. Nobody should trigger one for it. Until then the work item stays in progress, and the validation report's result is `partial` for this reason alone.
- **The scan first reads a real server in that prerelease.** No pull-request lane runs the release cross-compile, so the tests here use small stand-in files. A false refusal is unlikely: the server has no `test-loopback` feature, and a manual search of the servers in two earlier prereleases found no marker.
- **The server is scanned in its own task on purpose.** The CLI cross-compile builds the server a second time, into the same path, after the shipped copy is staged. A scan there would read a build that does not ship.
- **This PR carries PP-1096's own Linear sync record.** In `.accelerator/state/integrations/linear/last-sync.json`, only the PP-1096 entry changes. The file is a single line, so it conflicts with any other open PR that changes it.
