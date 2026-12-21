---
type: "work-item-review"
id: "PP-1027-record-the-ci-baseline-inventory-review-1"
title: "Work Item Review: Record the CI baseline inventory"
date: "2026-12-21T09:03:20+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1027"
work_item_id: "PP-1027"
reviewer: "Toby Clemson"
verdict: "REVISE"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2026-12-21T09:03:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Record the CI baseline inventory

**Verdict:** REVISE

The item is precise, well bounded and well linked. It defines its terms,
names the tool as the source of every figure, and proves that with
byte-for-byte offline regeneration. The lenses found one structural
ambiguity, the shape of a test reference. They also found requirements no
criterion checks, chiefly the per-run lane counts and the machine-readable
file that PP-1049 reads, and an external risk not recorded, the Actions
budget. Checking the item against the code on `main` found a blocker no
lens could see: the CI timing tool never marks a `main` run awaiting its
stable-release approval as qualifying, and every green `main` run waits
there.

### Cross-Cutting Themes

- **Test reference shape** (flagged by: clarity, testability). A test is
  listed once with all its OSes, but its reference contains one OS.
- **Requirements with no criterion** (flagged by: completeness,
  testability). These are the per-run lane counts with commits, the
  per-run CPU and cache state, the machine-readable file, the run fields,
  the API budget and the PP-1033 marking.
- **A PP-1045 contract fix and the window** (flagged by: clarity, scope,
  dependency). The item does not say whether such a fix closes the window
  or moves its start.
- **Lanes only pull-request runs run** (flagged by: completeness,
  testability). Identities come only from the baseline `main` run.

### Findings

#### Critical

- 🔴 **Verification against the code**: no `main` run can qualify while
  its stable release awaits approval
  **Location**: Context (qualifying run); Acceptance Criteria 1
  `tasks/shared/ci_timing/qualification.py` judges the run's conclusion,
  and a run awaiting an environment approval gets the reason
  `AWAITING_APPROVAL`. Every green `main` run since PP-1045's merge
  (50686327383, 50708091811, 50710528049, 50716900970) is `waiting` on
  `Approve release`. Rejecting the approval or letting it time out fails
  the run, so only approving a stable release would let a `main` run
  qualify. The 5 qualifying `main` runs AC 1 requires cannot be gathered
  as the tool stands. Needs a user decision.

#### Major

- 🟡 **Clarity / Testability**: the test reference includes one OS, but
  each test is listed once for all its OSes
  **Location**: Requirements: Tests, References; AC 3
- 🟡 **Completeness / Testability**: several requirements have no
  acceptance criterion
  **Location**: Acceptance Criteria
  These are the lane counts per run with commits, the CPU and cache state
  per run, the run fields, the baseline commit rule, the API budget and
  the PP-1033 marking.
- 🟡 **Testability**: nothing checks the machine-readable test file
  PP-1049 consumes
  **Location**: Requirements: Where and how
- 🟡 **Testability**: only whoever holds the gitignored copies can run the
  regeneration check
  **Location**: AC 7
- 🟡 **Dependency**: the risk that the Actions budget runs out during the
  window is not recorded
  **Location**: Dependencies
  The epic expects the budget to run out between 22 and 28 December,
  which makes the cache read-only.

#### Minor

- 🔵 **Clarity**: "lane" is used inconsistently with its own definition
  (Context; Requirements; AC 2 and 3)
- 🔵 **Clarity**: it is unclear what "bonus data" means for 5-CPU runs
  (Figures; AC 6)
- 🔵 **Clarity / Scope / Dependency**: it is unclear how a PP-1045
  contract fix affects the window (Requirements: The runs)
- 🔵 **Clarity**: the window rule does not cover pull-request runs whose
  branch carries an improvement (Requirements: The runs)
- 🔵 **Clarity**: the critical-path endpoints, and whether waits are
  "reported apart", are imprecise (Figures)
- 🔵 **Clarity**: how `main` re-run attempts count, and what "includes
  the run's prerelease" means (The runs; Context)
- 🔵 **Completeness / Testability**: no rule for the identities of a lane
  that only pull-request runs run (Tests; AC 2 and 4)
- 🔵 **Completeness**: the machine-readable file and the place the
  command is documented are not named (Where and how)
- 🔵 **Dependency**: the request to PP-1029 is recorded only on PP-1027
  (Dependencies)
- 🔵 **Dependency**: PP-1034, PP-1043 and PP-1037 are neither blocked nor
  excluded from the rule that closes the window (The runs)
- 🔵 **Dependency**: a PP-1045 contract bug would be a blocker, but
  Dependencies does not list it (Dependencies)
- 🔵 **Scope**: building the regeneration command is implied but not
  scoped (Where and how)
- 🔵 **Scope**: the inventory and the figures are bundled under the
  longest wait (What the inventory holds)
- 🔵 **Testability**: nothing checks that identities match across OSes
  (Assumptions)
- 🔵 **Testability**: the scheduled-workflow criterion is looser than the
  `main.yml` one (AC 5)
- 🔵 **Verification against the code**: `measure:compare-ci` compares two
  arms and refuses a run given in both, and it compares a critical path
  only in a `macos` stratum. The Technical Notes describe it as giving
  one set's spreads directly.

#### Suggestions

- 🔵 **Scope**: the Summary omits deliverables the Requirements add
- 🔵 **Clarity**: the Summary leaves [1] and [2] undefined, and its last
  sentence has an ambiguous actor
- 🔵 **Clarity**: "steps by workflow command" and "latest run" have no
  fixed reference point
- 🔵 **Dependency**: the GitHub login used to read the runs is not named
- 🔵 **Testability**: AC 8's "no gate changed" has no defined check

### Strengths

- ✅ Terms are defined before they carry weight: lane, qualifying run,
  baseline commit, and the identity rule.
- ✅ The tool is named as the source of every figure, and byte-for-byte
  offline regeneration proves the inventory came from it.
- ✅ The window has concrete bounds: a named merge commit and a closed
  list of children that are not improvements.
- ✅ Out of scope and the settled Open Questions send related work to
  PP-1049, the ledger items and PP-1029.
- ✅ The blocks and blocked_by entries in the frontmatter match the body.
- ✅ A lane that breaks PP-1045's contract is a bug to fix, never
  something to record around.

### Recommended Changes

1. **Resolve how a `main` run qualifies** (addresses: the critical
   finding). This needs a user decision.
2. **Fix the shape of a reference** (addresses: the test reference
   shape). Use one entry per leaf and identity, listing its OSes, with
   one reference per OS.
3. **Extend the criteria** (addresses: the requirements with no
   criterion, the machine-readable file, the scheduled-workflow
   criterion, the identity match, and the lanes only pull-request runs
   run).
4. **Make AC 7 verifiable by a reviewer** by re-fetching the named runs
   within GitHub's retention (addresses: the regeneration check).
5. **Record the Actions budget, a PP-1045 contract fix, and the children
   outside the window rule** (addresses: the dependency findings).
6. **Tighten the terms** (addresses: lane, bonus data, critical path,
   re-run attempts, the Summary, and the Technical Notes on
   `compare-ci`).

## Per-Lens Results

### Clarity

**Summary**: Precise and carefully worded. The main problem is that the
test reference contains one OS, while each test is listed once for all
its OSes. Smaller problems are the loose use of "lane", the "bonus data"
for 5-CPU runs, and how a PP-1045 fix affects the window.

**Findings**: the reference shape (major, high); lane usage (minor,
high); bonus data (minor, high); a PP-1045 fix and the window (minor,
medium); pull-request runs of improvement branches (minor, medium); the
critical-path endpoints (minor, medium); `main` re-runs and the meaning
of "includes the run's prerelease" (minor, medium); the Summary's [1],
[2] and actor (suggestion); step attribute and "latest run"
(suggestion).

### Completeness

**Summary**: A complete task. The gaps are requirements with no
criterion and artefacts named less precisely than the index document.

**Findings**: requirements with no criterion (minor, medium); the file
and command are not named (minor, medium); lanes only pull-request runs
run (minor, low).

### Dependency

**Summary**: Dependencies are mapped thoroughly, and the frontmatter and
body match. Four couplings are not recorded.

**Findings**: the Actions budget (major, medium); PP-1029's side of the
request (minor, medium); PP-1034, PP-1043 and PP-1037 (minor, medium); a
PP-1045 contract bug as a blocker (minor, medium); the GitHub login
(suggestion).

### Scope

**Summary**: Mostly one coherent unit with firm boundaries. Building the
regeneration command is implied, the inventory and the figures are
bundled, and a PP-1045 fix's effect on the window is undefined.

**Findings**: the implied tool (minor, medium); the bundled baselines
(minor, medium); a PP-1045 fix and the window (suggestion); the Summary
omits deliverables (suggestion).

### Testability

**Summary**: Unusually verifiable criteria, each with a named oracle. The
gaps are the reference shape, who can run AC 7, the requirements with no
criterion, and the machine-readable file.

**Findings**: the reference shape (major, high); AC 7 can only be run by
whoever holds the copies (major, medium); requirements with no criterion
(major, high); the machine-readable file is unchecked (major, medium);
the identity match across OSes (minor, medium); lanes only pull-request
runs run (minor, medium); AC 5 is loose (minor, medium); AC 8 has no
defined check (suggestion).

---
*Review generated by /accelerator:review-work-item*
