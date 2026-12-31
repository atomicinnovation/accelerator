---
type: "work-item"
id: "PP-1096"
external_id: "PP-1096"
aliases: ["draft-n4t03m"]
title: "Name each asset the prerelease scan checks and cover the visualiser servers"
date: "2026-12-28T18:29:58+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1022", "work-item:PP-1026", "codebase-research:2026-12-29-PP-1096-naming-each-asset-the-prerelease-scan-checks"]
tags: ["build-system", "ci", "release-guard"]
last_updated: "2026-12-31T15:59:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1096: Name each asset the prerelease scan checks and cover the visualiser servers

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As the project owner relying on the prerelease's `_assert_no_test_loopback`
scan, I want the scan to name each asset it checks when it passes, and to
cover the visualiser servers attached to the release, so that a release's
log shows which shipped binaries were proved free of the test-loopback
marker, and no unarchived binary attached to it is left unscanned.

## Context

The test-only `test-loopback` feature lets a binary trust a local mock
server. A binary built with it takes a `*_TEST_LOOPBACK_MARKER` string from
the shared seam, `cli/test-loopback-seam`; the scan searches release binaries
for that marker, so the feature cannot leak into a release.

PP-1022's criterion that the scan covers the same set before and after PR
#358 could not be shown from the logs: the step prints nothing when it
passes, and it scans the 48 staged CLI binaries (`_CLI_RELEASE_BINARIES` on
the four triples, `accelerator-verify` among them though attached to no
release), not every attached asset. The 4 visualiser servers attached to
each release have never been scanned by it. On 2026-12-28 the user accepted
stand-in evidence for PP-1022 (the same 135 asset names on
`v1.24.0-pre.145` and `v1.24.0-pre.146`, the scan's code path unchanged by
#358, and a manual `gh release download` search of each release's 48
attached binaries, the 44 CLI binaries and the 4 visualiser servers,
finding no `TEST_LOOPBACK_MARKER`), and asked for this item so the evidence
comes from the scan itself next time.

The two sets of 48 differ. The scanned set is 44 attached CLI binaries and 4
`accelerator-verify` shims; the attached set is the same 44 and 4 visualiser
servers. Once the servers are scanned, the scan covers 52 binaries.

## Requirements

1. When a release binary passes the scan, the task prints one line, giving
   the binary's staged file name, which is also its attached name where it
   is attached, and its triple, flushed so its timestamp is exact.
2. The scan also covers each visualiser server binary attached to a
   prerelease and release, on every platform it ships for, before anything
   is signed or published. It checks the build that ships, not the second
   one `cli_cross_compile` makes.
3. A visualiser server carrying the marker fails the prerelease and the
   release, as a CLI binary does.

## Acceptance Criteria

- [x] Given a prerelease whose binaries are clean, when `prerelease:prepare`
      runs, then its log has one line for each binary scanned, 52 at today's
      counts (48 CLI binaries and 4 visualiser servers), giving the staged file
      name, such as `accelerator-visualiser-darwin-arm64`, and its triple. Unit
      tests show the lines from both cross-compile tasks, and that each is
      flushed when printed.
      - 2026-12-30: met by the two `names_each` tests in
        `tests/unit/tasks/test_build.py`, which run both tasks over all 52 names.
        A real prepare log is read under the third criterion.
- [x] Given a visualiser server file that carries the test-loopback marker, when
      `server_cross_compile` runs over it, then the task fails with an error
      that names that server, and the file is not staged. A unit test shows it.
      - 2026-12-29: the user decided (D7, option A, on the research's open
        question 1) that this unit test is the proof. No real marked server can
        be built, because the server has no `test-loopback` feature.
- [x] Given the first prerelease after merge, its prepare log names every binary
      asset attached to the release in the scan's lines, and every other name in
      those lines is one of the 4 `accelerator-verify` shims. At today's counts
      that is 52 names for 48 attached binaries.
      - 2026-12-29: the user decided (D8, option A, on the research's open
        question 2) that "attached binary asset" means the 48 unarchived
        binaries: 44 CLI binaries and 4 visualiser servers. The 8 `driver` and
        `browser` archives are out of scope, because they hold third-party
        binaries that are pinned by digest. The 4 `accelerator-verify` shims
        ship inside the plugin, not as release assets.
      - 2026-12-31: met by `v1.24.0-pre.155`, run 52837570202, job 163593124711.
        Its prepare log has 52 "test-loopback scan: … carries no marker" lines.
        They name all 48 unarchived binaries attached to the release, and the
        other 4 names are the `accelerator-verify` shims.
- [x] Given the release's upload set and the names in the scan's lines from both
      cross-compile tasks, when any unarchived binary in the upload set is
      missing from the scanned set, then a unit test fails and names that binary.
      - 2026-12-30: the user decided (D17, option A, on Q3 from this item's first
        review) to add this criterion and its test, so that a binary attached
        later cannot go unscanned unnoticed.
- [x] `mise run` exits 0.

## Open Questions

None. The question raised at drafting, whether the server needs a marker of
its own, is answered in Technical Notes: it does not.

## Dependencies

- Blocked by: none
- Blocks: none
- Coupled with: PP-1026, which splits the same cross-compile into per-target
  jobs and runs the marker scan on the gathered set. Either may land first.
  Whichever lands second keeps the visualiser servers in the scan and the named,
  flushed lines.
- Ordering: any crate that adopts the test-loopback seam must first be in the
  scan's set, so no marker-bearing binary ships unscanned. Until this item
  lands, that rules out the visualiser server.
- Closing needs: a prerelease from `main` after merge that publishes its assets,
  for the third criterion.

## Assumptions

- Once this item lands, each binary is scanned in the task that stages it,
  `cli_cross_compile` or `server_cross_compile`, before it is copied into
  `dist/release/`. Both `prerelease:prepare` and `release:prepare` already run
  both tasks before signing; no new job is added.

## Technical Notes

- The scan is `_assert_no_test_loopback` in `tasks/build.py`, called from
  `cli_cross_compile` over `_CLI_RELEASE_BINARIES`; the visualiser server's
  release cross-compile, which stages
  `dist/release/accelerator-visualiser-{platform}`, is in the same file and does
  not call it.
- The scan reads cargo's output, `cli/target/<triple>/release/<name>`, before
  the copy into `dist/release/`, so a refused binary is never staged
  (`tasks/build.py:519-524`). Its error names that path, not the asset.
- `server_cross_compile` (`tasks/build.py:446`) builds, checks and stages the
  server. It checks the magic bytes and searches for a different marker,
  `ACCELERATOR_VISUALISER_E2E_INSECURE`, also silently.
- The server is built twice. `cli_cross_compile`'s workspace build includes it
  again and writes to the same target path after the shipped copy was staged.
  Scanning that path from `cli_cross_compile` would prove nothing about the
  shipped copy, and adding the server to `_CLI_RELEASE_BINARIES` would overwrite
  that copy.
- The server needs no marker of its own. It has no `test-loopback` feature and
  does not depend on `cli/test-loopback-seam`; the scan matches the suffix every
  seamed binary's marker shares, so it would catch the server if it ever took
  the seam.
- `_assert_no_test_loopback` also runs on the canary, a never-shipped binary
  built with the marker to prove the scan sees it, so a line printed inside it
  would name binaries that do not ship.
- `RELEASING.md` ("the scan of every shipped artefact"), `tasks/README.md` ("The
  test-loopback release guard") and the docstrings of the scan and both
  cross-compile tasks describe the scan's coverage, and change with it.

## Drafting Notes

- Raised on 2026-12-28 on the user's decision to accept PP-1022's stand-in
  evidence for its asset-scan criterion.
- Only unarchived binaries are in scope. Checksums, signatures and the debug
  archives, which wrap the staged servers, are not scanned separately, and the
  third-party `driver` and `browser` archives are not scanned at all.
- The server's existing `E2E_INSECURE` scan is unchanged and stays silent.
- Corrected on 2026-12-29 from the codebase research: where the scan runs, which
  task stages the server, and that the server is built twice.

## References

- Raised by: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Evidence: `meta/measurements/PP-1014-experiment-ledger.md`,
  `release-guard-canary-ubuntu`'s notes ("Post-merge, the prerelease's
  `_assert_no_test_loopback` set")
- Codebase research:
  `meta/research/codebase/2026-12-29-PP-1096-naming-each-asset-the-prerelease-scan-checks.md`
- Related: PP-1014, PP-1022, PP-1026
