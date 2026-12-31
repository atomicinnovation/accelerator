---
type: "plan-review"
id: "2026-12-30-PP-1135-attest-only-the-files-that-a-release-publishes-review-1"
title: "Plan Review: Attest Only the Files That a Release Publishes Implementation Plan"
date: "2026-12-30T20:19:36+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2026-12-30-PP-1135-attest-only-the-files-that-a-release-publishes"
target: "plan:2026-12-30-PP-1135-attest-only-the-files-that-a-release-publishes"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["security", "correctness", "test-coverage", "safety"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T20:21:06+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Attest Only the Files That a Release Publishes Implementation Plan

**Verdict:** COMMENT

The design is sound. In all three cuts the check runs after signing and before
the first step that commits, tags, pushes or uploads, so a refusal leaves
nothing half done. The published list equals what the upload sends, and the
attest action supports the checksums file at the pinned commit. The weak part
was the text on what to do after a refusal: it called a re-run of a stable
release safe without conditions, which is wrong.

The coordinator chose the four lenses. Four reviewers read the plan and the
code; the review's author checked each finding in the code, read the source of
the attest action at its pinned commit, and ran the plan's proof commands on
`v1.24.0-pre.139`. Below, findings that name the same fault are merged.

### Cross-Cutting Themes

- **Tasks and workflow of one job come from different commits** (flagged by:
  safety, correctness). Prepare runs the tasks of the run's own commit; every
  later step runs those of the newest `main`. Three statements about recovery
  did not follow from that.
- **The workflow rules stopped at the attest step** (flagged by: security, test
  coverage). Nothing covered the steps between attest and finalise, or a
  condition on the finalise step.

### Tradeoff Analysis

- **Strict workflow rules vs ordinary later changes**: an exact shape stops
  weakenings that nobody listed, but refuses harmless edits as well. The plan
  now names what stays free (step names, ids, action commits, time limits, new
  platforms) and what does not (`env`, conditions, extra steps after the check).
- **Refusing extra files vs a simpler task**: a checksums file made from the
  list would by itself keep every other file out of the attestation, with no
  exception for the four programs and no harmless refusals. The work item asks
  for the refusal, because an unexpected file is a sign that a person should
  see. It is kept, and the plan now states its price.

### Findings

#### Critical

None.

#### Major

- 🟡 **Safety, Correctness**: A re-run of a refused stable release is not always
  safe **Location**: If the Check Refuses, "Stable release" row The re-run
  finalises whatever version `main` holds then, without a new approval. If
  another stable release came first, it would publish the next minor version,
  which nobody approved. The reviewers rated this minor; it is raised because a
  maintainer would follow the text during a fault.

#### Minor

- 🔵 **Safety, Correctness**: The harmless refusal is wider than stated, and no
  re-run clears it for a stable release
  **Location**: If the Check Refuses, "One harmless refusal is possible"
  It follows from any change to the published set, added or removed, that merged
  between the run's commit and the job's pull.
- 🔵 **Safety, Correctness**: The row for the prerelease after a stable release
  lacks the correction and a warning
  **Location**: If the Check Refuses, last row
  The cause must be corrected first. Until the next prerelease, `main` holds the
  released version, so no waiting run should be approved.
- 🔵 **Safety**: A refused prerelease does not hold back runs that already wait
  **Location**: If the Check Refuses, "Prerelease" row
  Each approval needs only the prerelease of its own run.
- 🔵 **Security, Test Coverage**: Steps after attest, and conditions on sign and
  finalise steps, are not covered
  **Location**: Phase 2, The workflow rules
  A finalise step with `if: always()` would publish what the check refused.
- 🔵 **Security**: Nothing compares the uploaded files with the attested digests
  **Location**: Decisions; Desired End State
  The notices file and the debug archives are uploaded without a later check.
- 🔵 **Test Coverage**: `defaults` on the workflow or a job is outside the shape
  **Location**: Phase 2, The workflow rules
- 🔵 **Test Coverage**: No test for a manifest that lists only one of the two
  runtime archives
  **Location**: Phase 1, The check
- 🔵 **Test Coverage**: The output's name and the checksums format are not pinned
  **Location**: Phase 1, The check; Phase 2, The workflow rules
- 🔵 **Correctness**: The manifest rule must not read a folder or a link
  **Location**: Phase 1, The check
- 🔵 **Test Coverage, Correctness**: Phase 1's commands skip two changed test
  files
  **Location**: Phase 1, Success Criteria
- 🔵 **Test Coverage**: The text search misses two listed comments that wrap
  **Location**: Phase 2, Success Criteria
- 🔵 **Correctness**: A checksums path that does not exist does not fail the
  attest action
  **Location**: Key Discoveries
  Found in the action's source: it reads the path itself as checksums text and
  finds no subject. Only an empty input fails.
- 🔵 **Correctness**: The proof's step list has no start time
  **Location**: Proof with the first prerelease
  The text asks for the tag published while a step ran, but the command printed
  only the end.

#### Suggestions

- 🔵 **Safety**: Say what a cut that fails at or after attest leaves behind
  **Location**: Desired End State
- 🔵 **Security**: The recovery of a preserved draft can upload files that were
  never attested
  **Location**: Phase 2, The documents
- 🔵 **Test Coverage**: The order of the rule tests does not show each rule
  failing first
  **Location**: Phase 2, The workflow rules

### Strengths

- ✅ The check, the attest step and finalise are in an order that fails closed in
  all three cuts.
- ✅ Digests are fixed at check time, with no glob and no second read of files.
- ✅ The task names that waiting runs call all stay, and finalise does not
  require the check, so none of the 36 waiting runs breaks.
- ✅ The signing lists are compared with the published list in both directions.
- ✅ The proof only reads, and one person can do it. On `v1.24.0-pre.139` it gave
  139 attested and 135 released files, and the four known programs as the only
  difference.
- ✅ The undo advice, restore the workflow but keep the task, is right.

### Recommended Changes

1. **Correct the recovery table and its notes** (addresses: the four findings on
   "If the Check Refuses", and the first suggestion)
2. **Extend the workflow rules to finalise, and name what stays free**
   (addresses: steps after attest, `defaults`, the output's name, the order of
   tests)
3. **Complete the check's tests** (addresses: partial manifest, format, folder
   or link in place of the manifest)
4. **Record the accepted limits** (addresses: upload comparison, attestation of
   a failed cut)
5. **Correct the commands** (addresses: Phase 1 commands, text search, proof)

## Per-Lens Results

### Security

**Summary**: The plan closes the stated weakness and the hand-off fails closed.
The gaps are at the edges: nothing ties the later upload to the attested
digests, and the rules leave the sign and finalise steps free.

**Strengths**: digests fixed at check time; separate step ids; the four programs
known by exact name, and users get the committed copies in `bin/`; limiting the
extra-entry rule to `dist/release` is sound, because no download writes to the
debug archives' folder and prepare rewrites them.

**Findings**: upload not compared (minor, high confidence); sign and finalise
unconstrained (minor, high); draft recovery (suggestion, medium).

### Correctness

**Summary**: The core logic is sound. The default list equals the upload, 135
paths, and both sides use absolute paths. The recovery text is the weaker part.

**Strengths**: 4 debug archives, 8 launcher files, 2 manifest files, 1 notice,
88 sub-binary files and 32 runtime files make 135; the four programs are the
only other staged names; the line numbers and test names that were checked are
right.

**Findings**: harmless refusal too narrow (minor, high); last row lacks the
correction (minor, medium); manifest rule and folders (minor, medium); Phase 1
filters (minor, medium). From the author's own check: a missing checksums path
(minor, high); no start time in the proof (minor, high).

### Test Coverage

**Summary**: Every criterion before the merge has a named test, and removing the
four old tests loses nothing. The gaps are small.

**Strengths**: the removed tests have better replacements; the exact shape does
not block ordinary edits; the literal in `test_registration_docs.py` is rightly
replaced.

**Findings**: partial manifest (minor, high); contract not pinned (minor,
medium); step between attest and finalise (minor, high); `defaults` (minor,
medium); Phase 1 commands (minor, high); text search (minor, high); order of
tests (suggestion, medium).

### Safety

**Summary**: The step order is sound and no waiting run breaks. The recovery
text calls a stable re-run safe without conditions, overstates what a refusal
blocks, and omits an attestation left by a cut that fails later.

**Strengths**: check before finalise in every cut; old task names stay; undo
advice right; proof read-only.

**Findings**: conditional re-run (minor, high; raised to major above); approvals
while the following prerelease is missing (minor, medium); refused prerelease
and waiting runs (minor, high); harmless refusal and stable runs (minor,
medium); failure at or after attest (suggestion, high).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** APPROVE

The same four reviewers read the changed plan again.

### Previously Identified Issues

- 🟡 **Safety, Correctness**: A re-run of a refused stable release is not always
  safe — Resolved: two conditions, and a newer run is preferred
- 🔵 **Safety, Correctness**: The harmless refusal is wider than stated —
  Resolved
- 🔵 **Safety, Correctness**: The row for the prerelease after a stable release —
  Resolved
- 🔵 **Safety**: A refused prerelease does not hold back waiting runs — Resolved
- 🔵 **Security, Test Coverage**: Steps after attest, and conditions on sign and
  finalise steps — Resolved
- 🔵 **Security**: The upload is not compared with the attested digests —
  Recorded as an accepted limit. A comparison in finalise would have to be
  optional, because of the waiting runs, and an optional check fails open
- 🔵 **Test Coverage**: `defaults`, the partial manifest, the pinned output and
  format, the text search — Resolved
- 🔵 **Test Coverage, Correctness**: Phase 1's commands — Resolved
- 🔵 **Correctness**: A folder or link in place of the manifest, the missing
  checksums path, the start time in the proof — Resolved
- 🔵 **Suggestions**: What a later failure leaves behind, the recovery of a
  draft, the order of the rule tests — Resolved

### New Issues Introduced

The author of the review corrected each of these in the plan and read the
changed text again. The reviewers did not read this last change.

- 🟡 **Test Coverage, Correctness**: The tests could replace `in_checkout`
  without ever running the real one — the replacement now calls it, and test 12
  covers it
- 🔵 **Test Coverage**: Some rules had no changed workflow — cases added
- 🔵 **Correctness**: The list of files that finalise does not verify was
  incomplete — completed with the `.minisig` files
- 🔵 **Safety, Correctness**: The table did not fit a passing failure of the
  attest step — it has its own paragraph
- 🔵 **Security, Test Coverage**: The reason for allowing a step between sign and
  check claimed too much — corrected

### Assessment

The plan is ready. Neither an open finding nor an open question blocks the
implementation. The two attest steps in `release` stay without a real run until
the next stable release, as the plan says.
