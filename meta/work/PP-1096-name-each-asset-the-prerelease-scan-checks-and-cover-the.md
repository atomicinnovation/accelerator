---
type: "work-item"
id: "PP-1096"
external_id: "PP-1096"
aliases: ["draft-n4t03m"]
title: "Name each asset the prerelease scan checks and cover the visualiser servers"
date: "2026-12-28T18:29:58+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1022"]
tags: ["build-system", "ci", "release-guard"]
last_updated: "2026-12-28T18:29:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1096: Name each asset the prerelease scan checks and cover the visualiser servers

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As the project owner relying on the prerelease's `_assert_no_test_loopback`
scan, I want the scan to name each asset it checks when it passes, and to
cover the visualiser servers attached to the release, so that a release's
log shows which shipped binaries were proved free of the test-loopback
marker, and no attached binary is left unscanned.

## Context

PP-1022's criterion that the scan covers the same set before and after PR
#358 could not be shown from the logs: the step prints nothing when it
passes, and it scans the 48 staged CLI binaries (`_CLI_RELEASE_BINARIES` on
the four triples, `accelerator-verify` among them though attached to no
release), not every attached asset. The 4 visualiser servers attached to
each release have never been scanned by it. On 2026-12-28 the user accepted
stand-in evidence for PP-1022 (the same 135 asset names on
`v1.24.0-pre.145` and `v1.24.0-pre.146`, the scan's code path unchanged by
#358, and a manual `gh release download` search of each release's 48
attached binaries, the 44 CLI binaries and the 4 visualiser servers, finding no `TEST_LOOPBACK_MARKER`), and asked for this
item so the evidence comes from the scan itself next time.

## Requirements

1. When the scan passes, it prints one line per asset it checked, naming
   the asset and its triple, flushed so its timestamp is exact.
2. The scan also covers each visualiser server binary attached to a
   prerelease and release, on every platform it ships for, before anything
   is signed or published.
3. A visualiser server carrying the marker fails the prerelease and the
   release, as a CLI binary does.

## Acceptance Criteria

- [ ] Given a prerelease whose binaries are clean, when
      `prerelease:prepare` runs, then its log names every scanned asset,
      the visualiser servers included (a unit test shows the lines).
- [ ] Given a visualiser server built with the test-loopback marker, when
      the scan runs over the staged assets, then it fails naming that
      server (a test shows it).
- [ ] Given the first prerelease after merge, its log names each attached
      binary asset, and the named set matches the release's attached
      binaries, or each difference is explained.
- [ ] `mise run` exits 0.

## Open Questions

- Does the visualiser server build share the CLI's test-loopback seam, or
  does the scan need a marker of its own for it?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The scan stays in `cli_cross_compile` (or the staging step) run by
  `prerelease:prepare` and `release:prepare`; no new job is added.

## Technical Notes

- The scan is `_assert_no_test_loopback` in `tasks/build.py`, called from
  `cli_cross_compile` over `_CLI_RELEASE_BINARIES`; the visualiser server's
  release cross-compile, which stages
  `dist/release/accelerator-visualiser-{platform}`, is in the same file and
  does not call it.

## Drafting Notes

- Raised on 2026-12-28 on the user's decision (option A) accepting
  PP-1022's stand-in evidence for its asset-scan criterion.
- Until this item lands, any crate that adopts the test-loopback seam must
  first be in the scan's set, so no marker-bearing binary ships unscanned.
- Only binary assets are in scope; checksums, signatures and archives that
  wrap scanned binaries are not scanned separately.

## References

- Raised by: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Evidence: `meta/measurements/PP-1014-experiment-ledger.md`,
  `release-guard-canary-ubuntu`'s notes ("Post-merge, the prerelease's
  `_assert_no_test_loopback` set")
- Related: PP-1014, PP-1022
