---
type: "pr-description"
id: "359"
title: "[PP-1022] Record the release guard's post-merge evidence and flush its success lines"
date: "2026-12-28T17:56:03+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1022"
parent: "work-item:PP-1022"
relates_to: ["work-item:PP-1014", "work-item:PP-1049"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/359"
pr_number: 359
tags: ["build-system", "ci", "release-guard", "gate-change"]
revision: "1f84b4dd913fe6ca4e3214b2de863d51bf776621"
repository: "accelerator"
last_updated: "2026-12-28T17:56:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1022] Record the release guard's post-merge evidence and flush its success lines

## Summary

PR #358 merged the test-loopback canary in place of release-guard's
release builds. This PR records the evidence gathered since the merge
that did not need further prereleases: prerelease 1 of 3, the asset
scan comparison, the named post-change run per OS, and
`measure:check-coverage` over post-change runs. It also makes the
release path's three new success lines flush when printed, so their
log timestamps in prereleases 2 and 3 are exact.

## Changes

- **`tasks/build.py`**: the cross-compiled canary scan's line
  (`test-loopback scan: sees the canary's marker on <triple>`) and the
  two build-stamp lines (`build stamp: <launcher> reports <time>` and
  `build stamp: all 4 staged launchers in window`) print with
  `flush=True`. On a pipe Python block-buffers stdout, so in
  `v1.24.0-pre.146`'s log these lines only appeared when the next cargo
  build flushed stdout. Each scan line's timestamp therefore included
  the next build's start-up, and the two launcher lines had the same
  timestamp as the last scan line.
- **`tests/unit/tasks/test_build.py`**: one test per line. It runs the
  check with stdout redirected to a block-buffered `TextIOWrapper` over
  a `BytesIO` and asserts the line has reached the bytes underneath it
  before the check returns. All three tests failed before the change
  and pass after it.
- **Ledger, `release-guard-canary-ubuntu`'s notes**:
  - **Prerelease 1** (`v1.24.0-pre.146`, run 52295065038/3, job
    161770384775): the scan saw the canary's marker on all four triples
    and both build-stamp checks passed. The separately timed work, read
    as defined, took 15.6 s, under the 22 s bound.
  - **Asset scan**: `v1.24.0-pre.145` (run 52238986961/2) and
    `v1.24.0-pre.146` attach the same 135 assets by name. Both scan
    `_CLI_RELEASE_BINARIES`, which #358 did not change, on all four
    triples. A read-only download of each release's 48 attached
    binaries found no `TEST_LOOPBACK_MARKER` in either release.
  - **Named post-change run per OS**: the merge's own `main` run
    52295065038 on `d66ee540` passed the lane's 13 tests on ubuntu (job
    161727773824) and on macOS (job 161739139097). These include the
    canary builds and the fidelity check. Because this run already
    covers both OSes, no experiment run was pushed.
  - **`measure:check-coverage`** over 52288254054/1, 52295065038/3 and
    52339719958/1 reports `Coverage: lost`, with 320 missing
    references. See Notes for Reviewers.
- **Ledger fields**: PR #358 is now recorded as merged at 12:28:43 UTC
  on 2026-12-28 as `d66ee540` in all four release-guard iterations. The
  `release-guard-canary-ubuntu` and `-macos-3` iterations now show the
  post-merge comparison as pending. The two ruled-out macOS slugs now
  point to `-macos-3`.
- **Work item PP-1022**: two criteria ticked: the canary fidelity
  criterion's named run, and the named post-change run per OS. The
  asset-scan criterion stays open with its evidence recorded: the scan
  prints nothing when it passes and covers the staged CLI binaries
  rather than every attached asset, so the manual download search that
  stands in for its log evidence waits on the user's acceptance. The
  coverage criterion, the critical-path comparison and the 8-run
  comparison stay open. The plan's Step 5
  progress and the validation's after-merge checklist are updated to
  match.

## Context

- Work item: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Plan: `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`
  (Phase 7, Step 5)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Gate change: PR #358, merged as `d66ee540`

## Testing

- [x] Red first: the three `..._reaches_a_piped_stdout_at_once` tests
      failed without `flush=True` (each delivered nothing) and pass with
      it; `test_build.py`'s 161 tests pass.
- [x] `mise run fix && mise run check` exit 0.
- [x] Bare `mise run` exits 0 (772 s; `test:unit:tasks` 13015 passed,
      1 skipped).
- [x] `measure:check-coverage` was run as described in the ledger. Its
      result is recorded rather than asserted.

## Notes for Reviewers

- **Coverage is not yet clean, and this needs a decision.** Every
  reference the gate change entry replaces is accounted for. However,
  8 of the 320 missing references are renames made by PR #358 itself
  that the gate change entry does not list, 4 on each OS:
  - `test_release.py`'s
    `TestPrereleasePrepare`/`TestReleasePrepare::test_asserts_the_staged_launchers_were_built_from_head`
    became `test_verifies_the_staged_launchers_after_the_cross_compile`.
  - `test_build.py`'s
    `TestCompilingBuilds::test_each_cross_compile_prints_cargos_messages_through_a_pty[cli]`
    and `[server]` were split into the cli and server cross-compile
    tests.

  The tool will not accept these 8 as ordinary renames at `d66ee540`,
  because that commit is a CI change. It asks for a gate change
  instead. With the 8 added to a scratch copy of the gate change entry,
  312 missing references remain. None of the 312 is in this item's lane
  or renamed by #358: ordinary commits since the inventory's baseline
  commit (`5682cc35`) removed or renamed them. This PR does **not**
  amend the merged gate change entry. That is left for the user to
  decide.
- **The asset-scan criterion is evidenced but left unticked.** Its
  wording asks the logs to show the scan over each attached asset, which
  a silent scan over the CLI binaries cannot. The user should decide
  whether the matching asset lists, the unchanged code path and the
  manual marker search meet it.
- No pull-request run of `main.yml` has started on a post-merge base
  yet. The pull-request run counted is #358's last one, on `9be8eda1`,
  whose tree is identical to the merge's.
- Still open: prereleases 2 and 3 against the 22 s falsifier, the
  pull-request comparison over the next 8 qualifying runs, and the
  merge-to-prerelease comparison.
