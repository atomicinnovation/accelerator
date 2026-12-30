---
type: "plan-review"
id: "2026-12-30-PP-1126-install-the-release-jobs-tools-fresh-review-1"
title: "Plan Review: Install the Release Jobs' Tools Fresh Implementation Plan"
date: "2026-12-30T14:18:01+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2026-12-30-PP-1126-install-the-release-jobs-tools-fresh"
target: "plan:2026-12-30-PP-1126-install-the-release-jobs-tools-fresh"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality", "security", "safety", "documentation"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T14:22:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Install the Release Jobs' Tools Fresh Implementation Plan

**Verdict:** REVISE

The design is sound. The rules match the work item, every listed breakage has a
case, and a failure before the last step publishes nothing. The plan needs a
revision because of its response to a failure, which could lead someone to remove
a check or to pin a wrong checksum, and because one check still fails open.

The six reviewers returned 41 findings: none critical, 7 major, 28 minor and 6
suggestions. Several name the same fault. Architecture, standards, usability,
performance, database, compatibility and portability were left out: no component
boundary, interface, screen, data or deployment target changes.

### Cross-Cutting Themes

- **The response to a failure** (flagged by: correctness, security, safety,
  documentation) — wrong or missing rows, a revert that hides a mismatch, and
  revert notes that leave false text.
- **Checks that can be passed by** (flagged by: correctness, security, code
  quality, test coverage) — an old lock entry, another letter case, another input,
  and a broken map.

### Tradeoff Analysis

- **Speed of recovery vs safety**: safety wants a named default revert when the
  cause is unclear. Security wants no revert that removes a check. Recommended:
  check the two downloads against the recorded values first, then revert the whole
  pull request.

### Findings

#### Critical

None.

#### Major

- 🟡 **Correctness**: Reverting commit 2 does not restore the old `mise.toml` or the old cache key
  **Location**: How to Go Back: The reverts
  Commit 3 also edits `mise.toml`, so a revert of commit 2 alone gives a third version and a cold cache. Commit 3's text would also stay and be false.
- 🟡 **Security**: Mismatch guidance can lead a maintainer to pin an attacker's checksum
  **Location**: How to Go Back: the two mismatch rows
  The release's own checksum list can be changed by whoever changes the file. Compare with the recorded value instead.
- 🟡 **Security**: The mise checksum expression fails open when it could fail closed
  **Location**: Phase 2: The workflows
  A runner outside the map gives an empty value, and the action then checks nothing. Add a text that never matches.
- 🟡 **Safety**: Runs that straddle the merge switch the `minisign` source in mid-job
  **Location**: How to Go Back
  The prepare step pulls `main`, so the sign step may meet a pin that the job never installed.
- 🟡 **Safety**: Failures between install and sign are missing, or sent to "Not this change"
  **Location**: If the first prerelease fails
  "Prepare prerelease" runs on the freshly installed tools.
- 🟡 **Safety**: A mismatch on any other tool has no row, and one row hides it
  **Location**: How to Go Back: the two tables
  A revert of the fresh install would take the tool from a cache that nothing checks.
- 🟡 **Documentation**: The upgrade steps omit that mise cannot go past 2026.11.14
  **Location**: Phase 3: The README section
  A maintainer would follow every step and then see every install fail.

#### Minor

- 🔵 **Correctness**: Reverting commit 5 as instructed removes an import that commit 6's test needs
  **Location**: How to Go Back: The reverts
  `repository_workflows` must stay when the reverted test goes.
- 🔵 **Correctness**: The "Later: not this change" row is false for a fresh install
  **Location**: If the first prerelease fails
  Later steps run the freshly installed tools.
- 🔵 **Correctness**: A source change in `mise.toml` can escape through a stale lock entry
  **Location**: Phase 1: The test
  A move back to `ubi` passes while the `github` entry stays in the lock.
- 🔵 **Correctness**: Action names in another case slip past rows e, f and h
  **Location**: Phases 2 and 3: action matching
  GitHub ignores case in action names; the rules did not.
- 🔵 **Correctness**: An empty or broken map crashes and names no file or job
  **Location**: Phase 2: `_as_the_runner_evaluates`
  `json.loads` fails on an empty or null value.
- 🔵 **Correctness**: The proofs after the merge omit parts of the last three criteria
  **Location**: Proofs
  The 60-second limit, the duty to tell the user, and the record of failures are missing.
- 🔵 **Test Coverage**: The failing state is described only for the real files
  **Location**: Implementation Approach
  Most cases would first fail for a reason that does not show the rule works.
- 🔵 **Test Coverage**: The claim that any other expression fails has no test
  **Location**: Phase 2: The test
  A looser comparison later would pass unseen.
- 🔵 **Test Coverage**: The SHA-256 format is never tried with a bad value
  **Location**: Phase 1: The test
  Only a missing checksum is tried.
- 🔵 **Test Coverage**: Local signing checks can pass by skipping
  **Location**: Phase 1: Success Criteria
  Outside CI, both signing lanes skip when `minisign` is not on the path.
- 🔵 **Code Quality**: A fourth definition of the release jobs
  **Location**: Phase 3: The test
  `RELEASE_BUILDING_JOB_KEYS` in `release_fidelity.py` has the closest meaning.
- 🔵 **Code Quality**: Cache-name constants are defined again
  **Location**: Phase 3: The test
  `EXPERIMENT_CACHE_PREFIX` and `CACHE_PINS_OUTPUT` exist.
- 🔵 **Code Quality**: Commit 1 adds a helper that nothing uses until commit 5
  **Location**: Implementation Approach; Phase 1
  `workflow_copies.py` belongs to phase 2.
- 🔵 **Code Quality**: The version check breaks the plan's own module split
  **Location**: Phase 1: The test
  It asserts on the real files, with no rule function and no breakage case.
- 🔵 **Code Quality**: A broken checksum map gives a traceback
  **Location**: Phase 2: The test
  As under Correctness.
- 🔵 **Security**: The tests do not tie the source in `mise.toml` to the lock entry
  **Location**: Phase 1: The test
  As under Correctness.
- 🔵 **Security**: Other `mise-action` inputs can switch off the locked install
  **Location**: Phase 3: The test
  `mise_toml` and `tool_versions` do so in a release job.
- 🔵 **Security**: A step in another case, or in a local action, escapes the rule
  **Location**: Phase 2: The test
  As under Correctness. Local actions are not read.
- 🔵 **Security**: Two claims of protection are too wide
  **Location**: Overview; the README section
  The cargo cache can still change the tools, and a restored mise runs once before it is checked.
- 🔵 **Security**: Unexplained failures lead straight to a revert that removes a check
  **Location**: How to Go Back
  Check the download against the record first.
- 🔵 **Security**: The signature check has no pinned key
  **Location**: Phase 1: The tool; The instructions
  Record the key, and use a `minisign` that is already trusted.
- 🔵 **Safety**: "Revert first" does not say what to revert
  **Location**: How to Go Back
  Name the whole pull request as the default.
- 🔵 **Safety**: The first stable release has no response, and a re-run does not pick up a correction
  **Location**: How to Go Back; the README section
  That job signs twice, and the stable release is public before the second time.
- 🔵 **Safety**: Reverting commit 2 leaves wrong text and an unchecked signer
  **Location**: How to Go Back: The reverts
  The user must know that when merging the revert.
- 🔵 **Documentation**: "Run `mise install` once" fails with a newer mise
  **Location**: Migration Notes
  `cosign` still needs the `ubi` source.
- 🔵 **Documentation**: The `minisign` procedure is tied to 0.12 and lacks details
  **Location**: Phase 1: The instructions
  It does not name the key, or which archive serves which platform.
- 🔵 **Documentation**: The revert notes leave the README and a comment wrong
  **Location**: How to Go Back: The reverts
  As under Correctness and Safety.
- 🔵 **Documentation**: The token audit step does not say what to audit
  **Location**: Phase 3: The README section
  Someone could add the version without the check.

#### Suggestions

- 🔵 **Correctness**: The count of 34 cases is wrong
  **Location**: Phase 3: The test
  The table and the prototype give 31.
- 🔵 **Test Coverage**: The count of 34 cases is wrong
  **Location**: Phase 3: The test
  As under Correctness.
- 🔵 **Code Quality**: `ToolPlatform` does not say whose names it holds
  **Location**: Phase 1: Test helpers
  `MisePlatform` would.
- 🔵 **Code Quality**: One function holds three rules
  **Location**: Phase 3: The test
  Extract the check of saved keys.
- 🔵 **Documentation**: The lock instructions are hard to find
  **Location**: Phases 1 and 3: The README
  They sit in the nightly lane's text.
- 🔵 **Documentation**: Some terms need the item or the author
  **Location**: Decisions; Key Discoveries
  "The harness", "the gate job", "Coordinator" and the rows.

### Strengths

- ✅ Row b refuses a missing input, `true`, a quoted `'false'` and an expression.
- ✅ Row h reads the real runner labels and fails on any unknown expression.
- ✅ A missing release job gives a finding and does not pass by accident.
- ✅ Cases change copies of the real files and compare the whole list of findings.
- ✅ The rules are pure functions; the tests need no network.
- ✅ The two `minisign` rows without a test are stated openly.
- ✅ Each rule module has one entry function over loaded data.
- ✅ Reuse is refused only where it would be wrong, and the plan says why.
- ✅ The risky diffs are easy to read.
- ✅ The checksums land before `cache: false`.
- ✅ The list of allowed actions refuses anything unknown.
- ✅ The README says openly that a name is no barrier.
- ✅ Only the finalise step commits, tags, pushes and publishes.
- ✅ A failure on the two late platforms blocks publishing.
- ✅ A named person watches the first run.
- ✅ Every fact of the item's README text is kept.
- ✅ The upgrade list goes beyond the item.
- ✅ The plan says what was tried and what was not.

### Recommended Changes

1. **Rewrite "How to Go Back"** (addresses: all safety findings, the first
   security finding, the three revert findings)
   Put two rules first: a mismatch is never a reason to revert, and look at the
   run's own commit. Compare with recorded values. Add the missing steps, the
   first stable release and the default revert. Try the case of a run that
   straddles the merge.
2. **Make the expression fail closed** (addresses: the second security finding)
3. **Close the gaps in the rules** (addresses: source and lock, letter case, other
   inputs, broken map, and the missing cases)
4. **Say in the README what stops an upgrade of mise** (addresses: the major
   documentation finding)
5. **Use the names that exist, and move the helpers** (addresses: code quality)
6. **Describe the failing state of each case** (addresses: test coverage)

## Per-Lens Results

### Correctness

**Summary**: The rule code matches rows a to i, and every listed breakage has a case. The commit order is sound. The rollback section is the weak part. A few narrow breakages can pass, or fail without naming the place.

**Strengths**:

- Row b refuses a missing input, `true`, a quoted `'false'` and an expression.
- Row h reads the real runner labels and fails on any unknown expression.
- A missing release job gives a finding and does not pass by accident.

**Findings**:

- 🟡 **Reverting commit 2 does not restore the old `mise.toml` or the old cache key** (major, high confidence)
  **Location**: How to Go Back: The reverts
  Commit 3 also edits `mise.toml`, so a revert of commit 2 alone gives a third version and a cold cache. Commit 3's text would also stay and be false.
- 🔵 **Reverting commit 5 as instructed removes an import that commit 6's test needs** (minor, high confidence)
  **Location**: How to Go Back: The reverts
  `repository_workflows` must stay when the reverted test goes.
- 🔵 **The "Later: not this change" row is false for a fresh install** (minor, high confidence)
  **Location**: If the first prerelease fails
  Later steps run the freshly installed tools.
- 🔵 **A source change in `mise.toml` can escape through a stale lock entry** (minor, medium confidence)
  **Location**: Phase 1: The test
  A move back to `ubi` passes while the `github` entry stays in the lock.
- 🔵 **Action names in another case slip past rows e, f and h** (minor, medium confidence)
  **Location**: Phases 2 and 3: action matching
  GitHub ignores case in action names; the rules did not.
- 🔵 **An empty or broken map crashes and names no file or job** (minor, high confidence)
  **Location**: Phase 2: `_as_the_runner_evaluates`
  `json.loads` fails on an empty or null value.
- 🔵 **The proofs after the merge omit parts of the last three criteria** (minor, high confidence)
  **Location**: Proofs
  The 60-second limit, the duty to tell the user, and the record of failures are missing.
- 🔵 **The count of 34 cases is wrong** (suggestion, high confidence)
  **Location**: Phase 3: The test
  The table and the prototype give 31.

### Test Coverage

**Summary**: Coverage is strong and fits the risk. Every case the item lists is present, and the upgrade table is complete for mise. The gaps are small.

**Strengths**:

- Cases change copies of the real files and compare the whole list of findings.
- The rules are pure functions; the tests need no network.
- The two `minisign` rows without a test are stated openly.

**Findings**:

- 🔵 **The failing state is described only for the real files** (minor, high confidence)
  **Location**: Implementation Approach
  Most cases would first fail for a reason that does not show the rule works.
- 🔵 **The claim that any other expression fails has no test** (minor, high confidence)
  **Location**: Phase 2: The test
  A looser comparison later would pass unseen.
- 🔵 **The SHA-256 format is never tried with a bad value** (minor, high confidence)
  **Location**: Phase 1: The test
  Only a missing checksum is tried.
- 🔵 **Local signing checks can pass by skipping** (minor, medium confidence)
  **Location**: Phase 1: Success Criteria
  Outside CI, both signing lanes skip when `minisign` is not on the path.
- 🔵 **The count of 34 cases is wrong** (suggestion, high confidence)
  **Location**: Phase 3: The test
  As under Correctness.

### Code Quality

**Summary**: The design is sound and in proportion. The main weakness is that `release_cache_rules.py` defines names again that the repository already has.

**Strengths**:

- Each rule module has one entry function over loaded data.
- Reuse is refused only where it would be wrong, and the plan says why.
- The risky diffs are easy to read.

**Findings**:

- 🔵 **A fourth definition of the release jobs** (minor, high confidence)
  **Location**: Phase 3: The test
  `RELEASE_BUILDING_JOB_KEYS` in `release_fidelity.py` has the closest meaning.
- 🔵 **Cache-name constants are defined again** (minor, high confidence)
  **Location**: Phase 3: The test
  `EXPERIMENT_CACHE_PREFIX` and `CACHE_PINS_OUTPUT` exist.
- 🔵 **Commit 1 adds a helper that nothing uses until commit 5** (minor, high confidence)
  **Location**: Implementation Approach; Phase 1
  `workflow_copies.py` belongs to phase 2.
- 🔵 **The version check breaks the plan's own module split** (minor, high confidence)
  **Location**: Phase 1: The test
  It asserts on the real files, with no rule function and no breakage case.
- 🔵 **A broken checksum map gives a traceback** (minor, medium confidence)
  **Location**: Phase 2: The test
  As under Correctness.
- 🔵 **`ToolPlatform` does not say whose names it holds** (suggestion, medium confidence)
  **Location**: Phase 1: Test helpers
  `MisePlatform` would.
- 🔵 **One function holds three rules** (suggestion, medium confidence)
  **Location**: Phase 3: The test
  Extract the check of saved keys.

### Security

**Summary**: The core controls are sound: `cache: false` skips the restore and the save, and a fresh mise is hashed before it runs. The weak points are a check that still fails open at run time, and advice on a mismatch that could lead someone to pin an attacker's checksum.

**Strengths**:

- The checksums land before `cache: false`.
- The list of allowed actions refuses anything unknown.
- The README says openly that a name is no barrier.

**Findings**:

- 🟡 **Mismatch guidance can lead a maintainer to pin an attacker's checksum** (major, high confidence)
  **Location**: How to Go Back: the two mismatch rows
  The release's own checksum list can be changed by whoever changes the file. Compare with the recorded value instead.
- 🟡 **The mise checksum expression fails open when it could fail closed** (major, high confidence)
  **Location**: Phase 2: The workflows
  A runner outside the map gives an empty value, and the action then checks nothing. Add a text that never matches.
- 🔵 **The tests do not tie the source in `mise.toml` to the lock entry** (minor, medium confidence)
  **Location**: Phase 1: The test
  As under Correctness.
- 🔵 **Other `mise-action` inputs can switch off the locked install** (minor, high confidence)
  **Location**: Phase 3: The test
  `mise_toml` and `tool_versions` do so in a release job.
- 🔵 **A step in another case, or in a local action, escapes the rule** (minor, medium confidence)
  **Location**: Phase 2: The test
  As under Correctness. Local actions are not read.
- 🔵 **Two claims of protection are too wide** (minor, high confidence)
  **Location**: Overview; the README section
  The cargo cache can still change the tools, and a restored mise runs once before it is checked.
- 🔵 **Unexplained failures lead straight to a revert that removes a check** (minor, medium confidence)
  **Location**: How to Go Back
  Check the download against the record first.
- 🔵 **The signature check has no pinned key** (minor, medium confidence)
  **Location**: Phase 1: The tool; The instructions
  Record the key, and use a `minisign` that is already trusted.

### Safety

**Summary**: The change fails closed, and the claim that nothing is published at a failed install or sign step holds. The written response has gaps.

**Strengths**:

- Only the finalise step commits, tags, pushes and publishes.
- A failure on the two late platforms blocks publishing.
- A named person watches the first run.

**Findings**:

- 🟡 **Runs that straddle the merge switch the `minisign` source in mid-job** (major, medium confidence)
  **Location**: How to Go Back
  The prepare step pulls `main`, so the sign step may meet a pin that the job never installed.
- 🟡 **Failures between install and sign are missing, or sent to "Not this change"** (major, high confidence)
  **Location**: If the first prerelease fails
  "Prepare prerelease" runs on the freshly installed tools.
- 🟡 **A mismatch on any other tool has no row, and one row hides it** (major, high confidence)
  **Location**: How to Go Back: the two tables
  A revert of the fresh install would take the tool from a cache that nothing checks.
- 🔵 **"Revert first" does not say what to revert** (minor, high confidence)
  **Location**: How to Go Back
  Name the whole pull request as the default.
- 🔵 **The first stable release has no response, and a re-run does not pick up a correction** (minor, high confidence)
  **Location**: How to Go Back; the README section
  That job signs twice, and the stable release is public before the second time.
- 🔵 **Reverting commit 2 leaves wrong text and an unchecked signer** (minor, high confidence)
  **Location**: How to Go Back: The reverts
  The user must know that when merging the revert.

### Documentation

**Summary**: The new README section keeps every fact of the item, compared one by one. The main gap is that the upgrade steps do not say that mise cannot go past 2026.11.14 today.

**Strengths**:

- Every fact of the item's README text is kept.
- The upgrade list goes beyond the item.
- The plan says what was tried and what was not.

**Findings**:

- 🟡 **The upgrade steps omit that mise cannot go past 2026.11.14** (major, high confidence)
  **Location**: Phase 3: The README section
  A maintainer would follow every step and then see every install fail.
- 🔵 **"Run `mise install` once" fails with a newer mise** (minor, high confidence)
  **Location**: Migration Notes
  `cosign` still needs the `ubi` source.
- 🔵 **The `minisign` procedure is tied to 0.12 and lacks details** (minor, medium confidence)
  **Location**: Phase 1: The instructions
  It does not name the key, or which archive serves which platform.
- 🔵 **The revert notes leave the README and a comment wrong** (minor, high confidence)
  **Location**: How to Go Back: The reverts
  As under Correctness and Safety.
- 🔵 **The token audit step does not say what to audit** (minor, medium confidence)
  **Location**: Phase 3: The README section
  Someone could add the version without the check.
- 🔵 **The lock instructions are hard to find** (suggestion, medium confidence)
  **Location**: Phases 1 and 3: The README
  They sit in the nightly lane's text.
- 🔵 **Some terms need the item or the author** (suggestion, medium confidence)
  **Location**: Decisions; Key Discoveries
  "The harness", "the gate job", "Coordinator" and the rows.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** COMMENT

Three reviewers read the revised plan: correctness with test coverage and code
quality, security with safety, and documentation. They returned 14 new findings:
none critical, 1 major, 9 minor and 4 suggestions.

### Previously Identified Issues

- 🟡 **Correctness**: the revert of commit 2 and the old cache key — Resolved
- 🟡 **Security**: mismatch guidance — Resolved
- 🟡 **Security**: the expression fails open — Resolved. It now hands the action a
  text that never matches
- 🟡 **Safety**: runs that straddle the merge — Partially resolved. The case was
  tried and is safe, but one of the two first rules contradicted it
- 🟡 **Safety**: failures between install and sign — Resolved
- 🟡 **Safety**: a mismatch on any other tool — Partially resolved. The rule named
  a record that covers only two tools
- 🟡 **Documentation**: the limit on a mise upgrade — Resolved
- 🔵 **Security**: a step inside a local action — Partially resolved. The README
  states it as a limit
- 🔵 **Security**: reverts without evidence — Partially resolved
- 🔵 **Safety**: the first stable release — Partially resolved
- 🔵 The other 31 findings — Resolved

### New Issues Introduced

- 🟡 **Safety**: a failure after the stable release is public was sent to a
  procedure that starts by deleting a release — fixed. The row is split, and says
  to delete nothing
- 🔵 **Safety**: the rule on the run's own commit was wrong for a job that has
  pulled `main` — fixed
- 🔵 **Security**: no record was named for the other tools — fixed
- 🔵 **Security**: two rows removed the check of `minisign` for faults that a
  revert cannot fix — fixed
- 🔵 **Security**: a tool that behaves differently when fresh may mean that the
  cached one was changed — fixed. That row now says not to revert
- 🔵 **Safety**: one failure could match two reverts — fixed
- 🔵 **Test Coverage**: the first step could not fail for the reason given — fixed
- 🔵 **Correctness, Documentation** (one finding from each): a revert of the fresh
  install also removes the upgrade text — fixed. It says which paragraphs to keep
- 🔵 **Documentation**: the look at `bin_path` was in a list that may be skipped —
  fixed
- 🔵 **Documentation**: the finalise rows pointed to the less exact text — fixed
- 🔵 Suggestions: how to check mise by hand, which reverts were tried, a message
  missing in the tried code, and the upgrade text after a revert — fixed

### Assessment

The plan is acceptable. No critical finding was made, and the one major finding of
this pass is fixed. The fixes of this pass were not read by a reviewer again. They
are text in "How to Go Back", in the order of the test-first steps and in one
README paragraph, and change no rule code.
