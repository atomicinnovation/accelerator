---
type: "plan-review"
id: "2026-12-30-PP-1096-name-each-asset-the-prerelease-scan-checks-review-1"
title: "Plan Review: Name Each Asset the Prerelease Scan Checks and Cover the Visualiser Servers Implementation Plan"
date: "2026-12-30T00:20:29+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-30-PP-1096-name-each-asset-the-prerelease-scan-checks"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation", "safety"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T00:23:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Name Each Asset the Prerelease Scan Checks and Cover the Visualiser Servers Implementation Plan

**Verdict:** COMMENT

The design is sound. The server is scanned where the shipped build is made,
the canary proof and the shipped binaries keep one guard, and a refusal stops
the job before anything is staged, signed or published. No lens found a
critical or major defect. The minor findings concern one false prediction,
runbook advice that would mislead during an outage, and regression gaps
beside the lines the plan edits.

### Cross-Cutting Themes

- **Scan and copy are separate steps** (flagged by: architecture,
  code-quality) — a future staging loop can repeat today's omission.
- **The runbook misleads on a server refusal** (flagged by: documentation,
  safety) — wrong cause, placed after advice to re-run and remove the check.
- **The CLI naming test's red state is misstated** (flagged by:
  test-coverage, correctness) — a success criterion depends on it.

### Findings

#### Critical

None.

#### Major

None.

#### Minor

- 🔵 **Architecture, Code Quality**: Scanning and staging are two calls that each loop must pair
  **Location**: Phase 1, Section 3; D1
  The loop that lacked the call is how the server went unscanned. The new shape allows the same omission.
- 🔵 **Test Coverage, Correctness**: The predicted failure of the CLI naming test is wrong for 36 of 48 binaries
  **Location**: Phase 1, Section 2
  From the second triple on, the canary's flushed line precedes each staging.
- 🔵 **Documentation, Safety**: The runbook gives the wrong cause, after advice that contradicts it
  **Location**: Phase 2, Section 4
  The server has no `test-loopback` feature, and the section first says to re-run and then remove the check.
- 🔵 **Test Coverage**: No lasting test stops the server joining the CLI staging list
  **Location**: Phase 2, Success Criteria
  Every planned test would stay green while the second build replaced the shipped server.
- 🔵 **Test Coverage**: Dropping the insecure-bypass check from the edited loop would escape every test
  **Location**: Phase 2, Section 2
  The gap exists today, but the plan edits the adjacent lines.
- 🔵 **Correctness**: "Every binary we build and ship" is untrue of the verify shims
  **Location**: Phase 2, Sections 4 and 5
  The plugin ships the committed copies in `bin/`, not the ones a release scans.
- 🔵 **Code Quality**: The fixture works around a hidden path default
  **Location**: Phase 1, Sections 2 and 3
  Passing `RELEASE_STAGING` explicitly removes the trap.
- 🔵 **Code Quality, Documentation**: Docstrings describe callers and leave a stale summary line
  **Location**: Phase 1, Section 4; Phase 2, Section 3
  The `mise.toml` description and `RELEASING.md` step 5 are stale too.
- 🔵 **Documentation, Test Coverage**: The checklist edit is incomplete and unguarded
  **Location**: Phase 2, Section 5
  Step 8 should say the usual route includes the scan, and `test_registration_docs.py` should hold the reference.
- 🔵 **Architecture**: The plan does not say what survives PP-1026
  **Location**: D1, D2 and D5
  The lasting requirements are not separated from today's layout.

#### Suggestions

- 🔵 **Code Quality**: The `_built` test helper has an unclear name
  **Location**: Phase 1, Section 2
  It reads like a value, and a parameter shadows it.
- 🔵 **Test Coverage**: The recorder discards which file was copied
  **Location**: Phase 1, Section 2
  No test shows that the file staged is the file scanned.
- 🔵 **Correctness**: The coverage test fails a scanned binary that has its own staging task
  **Location**: Phase 3, Section 1
  The checklist should say to run a new task in that test.
- 🔵 **Documentation**: The coverage paragraph does not mention the debug archives
  **Location**: Phase 2, Section 5
  They hold a server binary and are not scanned separately.
- 🔵 **Safety**: Scan a real cross-compiled server before merging
  **Location**: Phase 4, Section 1
  No pull-request lane does.

### Strengths

- ✅ The server is scanned in the task that produces the shipped bytes, and
  the plan explains why the CLI list is the wrong place.
- ✅ The flush tests read the pipe as each binary is staged, so a later flush
  cannot hide a missing one.
- ✅ The guard keeps its signature, so the canary proof still vouches for it.
- ✅ The documents change in the phase that makes their claims true.
- ✅ Phase 3 is separable and can be dropped cleanly.

### Recommended Changes

1. **Make one helper scan, print and copy** (addresses: scanning and staging
   are two calls; what survives PP-1026)
2. **Correct the predicted failure** (addresses: the CLI naming test)
3. **Put the marker refusal first in the runbook, with the true cause**
   (addresses: the runbook finding)
4. **Add tests for double staging and the insecure-bypass check** (addresses:
   the two test coverage gaps)
5. **Correct the coverage wording, docstrings and checklist** (addresses: the
   shims, debug archives, docstring and checklist findings)

---
*Review generated by /accelerator:review-plan*

## Per-Lens Results

### Architecture

**Summary**: The structure is sound. The scan stays in the task that stages each binary, the canary proof and the shipped binaries keep one guard, and neither the release tasks nor the workflow change. The weaknesses concern later change; neither blocks the plan.

**Strengths**:

- The server is scanned in `server_cross_compile`, where the shipped bytes are produced.
- Reporting stays out of `_assert_no_test_loopback`, so the canary proof stays meaningful.
- A refusal stops the job before that binary is staged and before signing or publishing.
- Phase 3 is separable, and derives its expected set from `_release_uploads`.

**Findings**:

- **Scanning and staging remain two calls that each loop must pair by hand** (minor, high confidence)
  **Location**: Phase 1, Section 3; D1
  The helper takes the destination but does not copy. A staging loop that never calls the scan, the gap this work closes, stays easy to reintroduce. Suggests one helper that scans, prints and copies.

- **The known next change moves the scan to a gathered set, and the plan does not say what survives** (minor, medium confidence)
  **Location**: What We're NOT Doing; D1, D2 and D5
  PP-1026 runs the marker scan on the gathered set. The plan should separate the lasting requirements from today's single-job layout.

### Code Quality

**Summary**: The production change is small and proportionate: one short helper with a single purpose, called from two loops. The findings are small simplifications.

**Strengths**:

- The guard keeps its signature, and the pass line is not printed for callers that ship nothing.
- The refusal keeps the staged name, the built path and the cause.
- Splitting `_piped_stdout` out reuses the existing helper.
- The reason the server stays out of `_CLI_RELEASE_BINARIES` goes in `tasks/README.md`, not in a comment.

**Findings**:

- **The fixture works around a hidden path default that the edited lines could remove** (minor, high confidence)
  **Location**: Phase 1, Sections 2 and 3
  Both path functions accept a staging directory. Passing `RELEASE_STAGING` explicitly in both loops leaves the fixture one patch to make.

- **Scanning and staging stay separate steps that each caller must pair** (minor, medium confidence)
  **Location**: Phase 1, Section 3; Phase 2, Section 2; D1
  The server went unscanned because its loop lacked the call. Suggests one helper that owns both steps.

- **The revised docstrings describe callers and leave a stale summary line** (minor, high confidence)
  **Location**: Phase 1, Section 4; Phase 2, Section 3
  The guard's docstring names its callers, and `cli_cross_compile`'s summary still says it builds the launcher and the shim.

- **The `_built` test helper has an unclear name that is also shadowed** (suggestion, high confidence)
  **Location**: Phase 1, Section 2
  Name it for its effect, make `contents` keyword-only, and reuse one constant for each magic number.

### Test Coverage

**Summary**: The testing strategy is strong and proportionate. By trace, the four new tests in Phases 1 and 2 fail on today's code and pass on the proposed code. The gaps are minor.

**Strengths**:

- Reading the pipe at each staging pins the line, its flush and its order before the copy.
- The refusal tests run the real scan on real files, and would catch a print or a copy made before the scan.
- The server refusal covers all four targets.
- Phase 3 classifies uploads by exclusion, so an unknown attachment fails.

**Findings**:

- **The stated red reason for the CLI naming test is wrong after the first triple** (minor, high confidence)
  **Location**: Phase 1, Section 2 and Success Criteria
  The canary's flushed line precedes the other 36 stagings, so they do not see an empty line.

- **No lasting test stops the server joining the CLI staging list** (minor, high confidence)
  **Location**: Phase 2, Success Criteria; Current State Analysis, trap 1
  Adding the server to `_CLI_RELEASE_BINARIES` would replace the shipped server with every test green.

- **Dropping the insecure-bypass check from the edited loop would escape every test** (minor, high confidence)
  **Location**: Phase 2, Section 2
  The check is tested alone and stubbed out in the task tests.

- **The recorder discards which file was copied** (suggestion, high confidence)
  **Location**: Phase 1, Section 2
  No test shows that the file staged is the file scanned.

- **The new checklist obligation is not added to the test that guards the checklist** (suggestion, high confidence)
  **Location**: Phase 2, Section 5
  Add the helper to `_NAMED` and `_RESOLVES` in `test_registration_docs.py`.

### Correctness

**Summary**: The logic is sound. The scan checks the build that ships, the helper keeps the guard the canary proof relies on, and the tests, the set comparison and the log pipeline give the right answers when traced against the code.

**Strengths**:

- It identifies that the CLI build rebuilds the server into the same path.
- A marked binary gets no line and is never staged.
- The Phase 4 pipeline excludes the canary's lines, tolerates timestamps, and cannot pass on an empty file.
- The Phase 3 suffix set classifies every current upload correctly.

**Findings**:

- **The CLI naming test's predicted failure is wrong for 36 of 48 binaries** (minor, high confidence)
  **Location**: Phase 1, Section 2 and Success Criteria
  The same defect as the test coverage finding above.

- **"Every binary we build and ship" is untrue of the verify shims** (minor, high confidence)
  **Location**: Phase 2, Sections 4 and 5
  The shims that ship are the committed copies in `bin/`. A release scans freshly built ones.

- **The coverage test fails a correctly scanned binary that has its own staging task** (suggestion, high confidence)
  **Location**: Phase 3, Section 1; Phase 2, Section 5
  The test collects lines only from the two existing tasks. The checklist should say so.

### Documentation

**Summary**: The plan updates the runbook, the reference and the docstrings in the phase that makes their claims true. No other document outside `meta/` states the scan's coverage. The gaps are minor.

**Strengths**:

- The documents never describe coverage that does not exist.
- The existing overclaim, "every shipped artefact", is corrected.
- The coverage paragraph records why the server is scanned in its own task.
- The runbook shows what a refusal looks like, and the README shows a pass line.

**Findings**:

- **The marker-refusal guidance comes after instructions that contradict it** (minor, high confidence)
  **Location**: Phase 2, Section 4
  The section says to re-run and then remove the refusing check before it reaches "never remove the scan".

- **Step 8 would not say that the standard route already includes the scan** (minor, high confidence)
  **Location**: Phase 2, Section 5, step 8
  A contributor on the usual route could think the scan is an extra duty.

- **The new checklist reference is not added to the documentation guard** (minor, high confidence)
  **Location**: Phase 2, Section 5
  The same point as the test coverage suggestion above.

- **The stated cause of a refusal does not fit the visualiser server** (minor, medium confidence)
  **Location**: Phase 2, Section 4
  The server has no `test-loopback` feature, so it cannot have been built with it.

- **The docstring's summary line would contradict its new second paragraph** (suggestion, high confidence)
  **Location**: Phase 1, Section 4
  The `mise.toml` description and step 5 of `prerelease_prepare` in `RELEASING.md` have the same fault.

- **The coverage paragraph does not mention the debug archives** (suggestion, medium confidence)
  **Location**: Phase 2, Section 5
  They hold a server binary and are not scanned separately.

### Safety

**Summary**: The plan is safe for the release path. The server scan fails closed before staging, signing, tagging or publishing, and a revert restores today's behaviour. The remaining risk is a refusal that blocks every release.

**Strengths**:

- Both prepare tasks run the cross-compiles before signing, so a refusal leaves nothing committed, tagged or published.
- The pass line is printed only after the scan succeeds.
- The check after merge only reads, and forbids triggering a release.

**Findings**:

- **The new runbook text misdiagnoses a refused visualiser server** (minor, high confidence)
  **Location**: Phase 2, Section 4
  The same defect as the documentation finding above. A re-run is also wasted, because a marker match is not transient.

- **Scan a real cross-compiled server before merging** (suggestion, medium confidence)
  **Location**: Phase 4, Section 1
  The scan first meets a real server in the first prerelease after merge.

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** COMMENT

This pass ran the correctness, test-coverage and documentation lenses, whose
subjects the edits changed most. The architecture, code-quality and safety
findings were checked against the edited plan and the prototype, not by a
fresh reviewer.

### Previously Identified Issues

- ✅ **Architecture, Code Quality**: Scanning and staging are two calls that
  each loop must pair — Resolved: `_stage_release_binary` does both
- ✅ **Architecture**: The plan does not say what survives PP-1026 — Resolved
  in D1
- ✅ **Test Coverage, Correctness**: The predicted failure of the CLI naming
  test is wrong — Resolved
- 🔵 **Documentation, Safety**: The runbook gives the wrong cause, after
  advice that contradicts it — Partially resolved: the closing paragraph still
  said to remove the refusing check
- ✅ **Test Coverage**: No lasting test stops the server joining the CLI
  staging list — Resolved
- ✅ **Test Coverage**: Dropping the insecure-bypass check would escape every
  test — Resolved
- ✅ **Correctness**: "Every binary we build and ship" is untrue of the verify
  shims — Resolved
- ✅ **Code Quality**: The fixture works around a hidden path default —
  Resolved
- ✅ **Code Quality, Documentation**: Docstrings describe callers and leave a
  stale summary line — Resolved
- ✅ **Documentation, Test Coverage**: The checklist edit is incomplete and
  unguarded — Resolved
- ✅ **Code Quality**: The `_built` test helper has an unclear name — Resolved,
  except that the magic bytes stay literal, so the tests do not depend on the
  constants under test
- ✅ **Correctness**: The coverage test fails a scanned binary that has its own
  staging task — Resolved in Phase 3
- ✅ **Documentation**: The coverage paragraph does not mention the debug
  archives — Resolved
- 🔵 **Test Coverage**: The recorder discards which file was copied — Not
  taken: one helper now uses one path for the scan and the copy
- 🔵 **Safety**: Scan a real cross-compiled server before merging — Not taken:
  Phase 2 checks instead that no source the server builds in holds the
  marker's text

### New Issues Introduced

All were fixed in the plan after this pass.

- 🔵 **Correctness, Test Coverage**: The refusal tests' red runs copy stubs
  into the real `dist/release/`, or fail for another reason when it is absent
  (minor) — naming the staging directory is now the first refactor step
- 🔵 **Test Coverage**: Dropping or misplacing the CLI loop's static-linking
  check would escape every test (minor) — a test now pins it
- 🔵 **Documentation**: The post-stable paragraph still tells the maintainer to
  remove the refusing check (minor) — the advice is limited to the three checks
- 🔵 **Documentation**: The marker paragraph does not say where to look or how
  to unblock releases (minor) — it now does both
- 🔵 **Test Coverage**: A success criterion asks for a red state that two tests
  cannot have (suggestion) — it now names the tests it covers
- 🔵 **Documentation**: A second "shipped artefacts" claim survives
  (suggestion) — corrected
- 🔵 **Correctness**: D1 relies on Phase 3, which may be dropped (suggestion) —
  the claim is now conditional

### Assessment

The plan is acceptable and has no critical or major finding. After the last
edits its code was run again as a prototype, phase by phase: the predicted red
and green states and the static-linking mutants behaved as the plan says. The
prototype was then removed. Phase 3 still waits for the answer to Q3.
