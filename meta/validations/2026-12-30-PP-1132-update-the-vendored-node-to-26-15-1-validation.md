---
type: "plan-validation"
id: "2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1-validation"
title: "Validation Report: Update the Vendored Node to 26.15.1 Implementation Plan"
date: "2026-12-31T17:50:54+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1"
tags: ["security", "node", "design-tools", "ci"]
last_updated: "2026-12-31T17:50:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Update the Vendored Node to 26.15.1, Phases 2 and 3

The result is "partial" for two reasons only: one automated criterion of phase
3 needs CI, and phase 4 has not started. The same agent implemented phase 3 and
wrote this report.

### Implementation Status

- ✓ Phase 1: merged with pull request #400, not validated here
- ✓ Phase 2: Report a driver that ends as it starts - fully implemented
- ⚠️ Phase 3: Ship Node 26.15.1 - implemented; the CI criterion is open
- Phase 4: Move development and CI - not started

### Automated Verification Results

All on macOS arm64, on 31 December 2026. "At this version" means after the
rebase onto `main` at `e40fca6b`.

- ✓ `design`, `design-adapters` and `accelerator-design`: 361 tests passed, at
  this version
- ✓ Pins, manifest and trust anchors: 265 passed, at this version
- ✓ `mise run test:integration:design-automation`: 39 of 39, none skipped, at
  this version, with the archives that an earlier run built. That earlier run
  got `digest-mismatch` from the launcher and built both archives itself
- ✓ `mise run fix` and `mise run check` exit 0 at this version
- ✓ The bare `mise run` exited 0 before the rebase, which changed only texts
  under `meta/` and the sync record. After it, two comments were wrapped. An
  earlier bare run failed in one test,
  `test_the_build_stamps_lines_in_arrival_order`, at a machine load of 178
- ✓ Two assemblies gave equal digests, equal to `pins.toml`
- ✓ `keys/`, `mise.toml` and `mise.lock` do not change
- ✓ `mise run vendor:guard-pins` reports nothing for Node, which proves little:
  see below
- ✗ In CI, both `test-integration` jobs pass: open. Linux runs on the pull
  request, macOS only on `main`

### Code Review Findings

#### Matches Plan:

- The executor asks for the record, then the child's end, then the clock. It
  does not signal a child that has ended, and it releases the lock in each case
- A broken pipe at the handoff is no failure. Every other write error still is
- Only the two causes that the Linux loader names become a downgrade. Anything
  else gives `daemon-ended-at-start` with the log's name
- `pins.toml` changes only in `node.version`, `node.bumped` and the four driver
  digests
- Every active Decision Log entry has its anchor on exactly one line

#### Deviations from Plan:

- The notice names `libatomic` since phase 2 (D15)
- "Getting Started" and "Design Convergence" also state the limits (D17). The
  second still asked for a Node of the user's own
- The changelog has an entry for the limits and one for the advisories

#### Potential Issues:

- **The guard is blind for Node now.** The feed's owners reverted their update
  on 30 December. The guard finds nothing for 22.23.4 either, so its daily run
  after the merge cannot confirm the update. Node's announcements can
- Both assemblies ran on one Mac, and so did the plan's. For macOS x64 and
  Linux arm64 no other machine has built the driver yet
- Nobody has started Node 26 on macOS 13.0 to 13.4
- The lane failed once on `main` on 31 December, on hosted macOS with the old
  Node: a cold start of Chromium took longer than 32 seconds (run 53002326841).
  The same can stop the first prerelease with Node 26, and would not be a fault
  of this change

### Manual Testing Required:

1. On the day of the merge:
   - [ ] Read Node's release list and announcements again. On 31 December the
         newest were 26.15.1 and CVE-2026-143945, which 26.15.1 corrects
   - [ ] Compare the digests for macOS x64 and Linux arm64 with an independent
         assembly
2. After the merge:
   - [ ] The seven checks of the plan, "After the merge"
   - [ ] Close issue #392 as completed

### Recommendations:

- Approve no stable release until the first prerelease with Node 26 has passed
  the plan's checks 1 to 6
- Look for the restored feed before anyone reads a clean guard run as proof
