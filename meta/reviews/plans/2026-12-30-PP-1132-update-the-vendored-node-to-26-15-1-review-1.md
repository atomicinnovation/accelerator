---
type: "plan-review"
id: "2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1-review-1"
title: "Plan Review: Update the Vendored Node to 26.15.1 Implementation Plan"
date: "2026-12-30T16:44:21+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1"
target: "plan:2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "performance"]
review_number: 1
review_pass: 2
tags: ["security", "node", "design-tools", "ci"]
last_updated: "2026-12-30T16:55:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Update the Vendored Node to 26.15.1 Implementation Plan

**Verdict:** REVISE

The design is sound, and no path was found by which the lane's archives reach a
release. Five major findings remain: two proofs that could not fail, one proof
that left out the other lanes, and two gaps in the instructions for a release and
its revert.

### Cross-Cutting Themes

- **A driver that ends just after the handoff** (flagged by: architecture, test
  coverage, performance): the first design saw only one of the two orders.
- **Claims wider than the proof** (flagged by: security, test coverage,
  correctness): two platforms, cached trees and an old digest with a new version.
- **What people must do and not do** (flagged by: safety): approvals, issue #392
  and a bad release.

### Findings

#### Critical

None.

#### Major

- 🟡 **Safety**: Nothing tells the approver when not to approve a stable release
  **Location**: Phase 3: After the merge
  Every green `main` run opens an approval. The plan names nobody to hold it, so
  the flawed or an unchecked Node could reach stable users.
- 🟡 **Safety**: The revert can fail the lane when main's version has no
  published release
  **Location**: Phase 3: If the prerelease fails
  If the upload failed or somebody deleted the release, the launcher reports a
  missing download and not `digest-mismatch`. The lane then builds nothing.
- 🟡 **Test Coverage**: The log cannot show that kept archives were used
  **Location**: Phase 1: The proof in CI
  The kept path and the launcher print nothing. A silent download looks the same
  as reuse.
- 🟡 **Test Coverage**: No deterministic test covers the changed write in `spawn`
  **Location**: Phase 2, Section 1
  The two tests that reach `spawn` can pass on the old code, so nothing would
  reliably fail if the new mapping were not used.
- 🟡 **Performance**: The CI proof does not test the build beside other lanes
  **Location**: Phase 1: The proof in CI
  The proof runs the lane alone, before the other lanes. Time and memory beside
  them stay unknown until pull request 2.

#### Minor

- 🔵 **Safety**: An older run can fail the pin check and prompt a needless revert
  **Location**: Phase 3: If the prerelease fails
  "Prepare prerelease" takes the newest `main` but its own run's archives.
- 🔵 **Safety**: The close reason for issue #392 is not stated
  **Location**: Phase 3: After the merge
  "Not planned" means an accepted risk to the guard.
- 🔵 **Code Quality**: Only ValueError becomes a lane refusal
  **Location**: Phase 1, Section 3
  A server that is down or a missing `cosign` gives a raw traceback.
- 🔵 **Code Quality**: Refusals always blame the driver
  **Location**: Phase 1, Section 3
  A wrong browser pin prints that the driver is not available.
- 🔵 **Architecture**: The pins field governs the check but not the build
  **Location**: Phase 1, Sections 1 and 3
  The build reads the repository's `pins.toml`, whatever the field says.
- 🔵 **Architecture**: Early exit is detected in only one of two orders
  **Location**: Phase 2, Section 1
  When the driver ends just after the write, the executor still waits 30
  seconds.
- 🔵 **Architecture**: Phase 2's notice also depends on the user's answer
  **Location**: Decisions; Phase 3
  The plan says that only phases 3 and 4 depend on it.
- 🔵 **Test Coverage**: No case for a rejected publisher signature
  **Location**: Phase 1, Section 3
  The stand-in's check always succeeds.
- 🔵 **Test Coverage**: After phase 4, a suite can return to the runner's Node
  unnoticed
  **Location**: Phase 1, Section 2
  `resolveNode` has a default, and both versions are then equal.
- 🔵 **Test Coverage**: The loader tests can take 30 seconds against a 35-second
  limit
  **Location**: Phase 2, Section 1
  A busy runner could fail them.
- 🔵 **Test Coverage**: Three acceptance criteria have no verification step
  **Location**: Success Criteria
  The README's section, the pull request's text and the diff of `pins.toml`.
- 🔵 **Security**: A new node.version with old digests passes the lane but the
  release refuses it
  **Location**: Phase 1, Overview
  The launcher accepts the old driver, and the `ping` test compares the driver
  only with itself.
- 🔵 **Security**: Wrong pins for macOS x64 and Linux arm64 are not caught before
  the merge
  **Location**: Phase 1: Why a pull request cannot misuse this
  The lane runs on neither, although the table says that such a pin fails.
- 🔵 **Security**: The same cache entry still holds unpacked launcher trees that
  are not rehashed
  **Location**: Phase 1: Why a pull request cannot misuse this
  The table says that only archives are kept.
- 🔵 **Security**: On main, the lane builds and runs the driver with an actions:
  write token present
  **Location**: Phase 1, Section 3
  `assemble-runtime` does the same work without one.
- 🔵 **Performance**: Two new tests can each wait 30 seconds, uncounted
  **Location**: Phase 2, Section 1
  Each can hold a test slot on macOS.
- 🔵 **Performance**: Cancelled runs also repeat the cold build
  **Location**: Performance Considerations
  Only a green job saves its cache.
- 🔵 **Performance**: The slack figure comes from one run with a cold cargo cache
  **Location**: Performance Considerations
  Other runs may differ.
- 🔵 **Performance**: Phase 4 macOS job count and cost look wrong
  **Location**: Performance Considerations
  A pull request has three macOS jobs, and saving the cache takes time too.
- 🔵 **Correctness**: The 60 container runs can replay one recorded failure
  **Location**: Phase 2, Success Criteria
  The executor records a failure for the session. The plan does not say to clear
  it between runs.
- 🔵 **Correctness**: A revert may restore the old driver from cache, not build
  it
  **Location**: Phase 3: If the prerelease fails
  The old pins give the old cache name.

#### Suggestions

- 🔵 **Code Quality**: The SpawnError documentation becomes stale
  **Location**: Phase 2, Section 1
  The port's text would name the wrong variant for a broken handoff.
- 🔵 **Code Quality**: The optional directory hides which archive is meant
  **Location**: Phase 1, Section 3
  One name means either a kept or an unchecked archive.
- 🔵 **Security**: The mise.lock check relies on a leftover checksum file
  **Location**: Phase 4
  Somebody may download the list again without its signature check.
- 🔵 **Performance**: A new folder each run may defeat the local compile cache
  **Location**: Phase 1, Section 3
  Node ties its entries to file paths.

### Strengths

- ✅ The lane and the release use the same assembly and the same digest check.
- ✅ Kept archives are compared with their pins at every run.
- ✅ Only the exact cause `digest-mismatch` starts a build.
- ✅ Kept archives come before the launcher, which avoids a download at every run.
- ✅ The plan says which tests can pass on the old code and what only a `main` run
  can prove.
- ✅ Phase 1 comes before the new pin, so a revert is possible.

### Recommended Changes

1. **Let the executor notice that the driver has ended** (addresses: the `spawn`
   test, both 30-second findings and the two orders)
2. **Print where the runtime came from, and assert it** (addresses: the log)
3. **Run the CI proof in the lane's normal place** (addresses: the other lanes)
4. **Compare the daemon's Node with `node.version`** (addresses: old digests)
5. **Say who may approve a release, and describe each state of a revert**
   (addresses: the safety findings)
6. **Narrow the claims, and add the missing checks** (addresses: the remaining
   findings)

## Per-Lens Results

### Architecture

**Summary**: The boundaries are right: one assembly path and one digest check
for the lane and the release.

**Findings**: 3 minor, as listed above.

### Code Quality

**Summary**: No large problem. Some errors were not translated, and one name had
two meanings.

**Findings**: 2 minor, 2 suggestion, as listed above.

### Test Coverage

**Summary**: Nearly every criterion has a proof. One proof could not fail, and
one change had no reliable test.

**Findings**: 2 major, 4 minor, as listed above.

### Correctness

**Summary**: The order exported, kept, launcher, build has no state that tests
an unpinned archive. The cache reasoning is right.

**Findings**: 2 minor, as listed above.

### Security

**Summary**: No path was found by which a pull request, a kept archive or the
proof commit reaches a release. The plan claimed a little more than that.

**Findings**: 4 minor, 1 suggestion, as listed above.

### Safety

**Summary**: The way back is mostly sound. The instructions for people had gaps.

**Findings**: 2 major, 2 minor, as listed above.

### Performance

**Summary**: Normal runs pay nothing, and cold builds are bounded. The evidence
was thin.

**Findings**: 1 major, 4 minor, 1 suggestion, as listed above.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30T16:55:09+00:00

**Verdict:** COMMENT

Three reviewers read the changed plan again through all seven lenses. They found
no critical and no major issue.

### Previously Identified Issues

- 🟡 All 5 major findings — Resolved
- 🔵 20 of the 21 minor findings — Resolved
- 🔵 **Security**: On main, the lane builds and runs the driver with an actions:
  write token present — Partially resolved. The plan now says so. The lane
  already runs the driver there today, and PP-1127 looks at that right.
- 🔵 3 of the 4 suggestions — Resolved
- 🔵 **Performance**: A new folder each run may defeat the local compile cache —
  Still present, and accepted. `playwright-core` loads in 0.1 to 0.2 seconds
  without it.

### New Issues Introduced

7 minor findings and 4 suggestions. The plan was changed for each of them after
this pass, and no third pass read those changes.

- 🔵 **Architecture**: An ended daemon loses the structured launcher envelope
- 🔵 **Code Quality**: `has_ended` answers true only once
- 🔵 **Code Quality**: A `gpg` timeout still escapes as a traceback
- 🔵 **Safety**: A terminated lane can leave large work folders behind
- 🔵 **Test Coverage**: The macOS loader test can also pass on the old code
- 🔵 **Performance**: The README's new download size is wrong again after phase 3
- 🔵 **Performance**: "None, almost always" contradicts the table's last row
- 🔵 **Security** (suggestion): The review list omits files that can also bypass
  the lane
- 🔵 **Security** (suggestion): The plan's own table counts as the independent
  second assembly
- 🔵 **Test Coverage** (suggestion): The saved cold-build log is from an earlier
  form of the code. The cold run was repeated with the final code, and passed.
- 🔵 **Code Quality** (suggestion): The prototype's new launch tests split an
  existing comment. This concerns the scratch copy only.

### Assessment

The plan is ready. Phases 1 and 2 can start. Phase 3 waits for phase 1 and for
the user's answer on macOS 13.5 and `libatomic`.
