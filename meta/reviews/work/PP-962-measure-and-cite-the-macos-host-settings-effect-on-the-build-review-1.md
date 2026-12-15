---
type: "work-item-review"
id: "PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build-review-1"
title: "Work Item Review: Measure and cite the macOS host settings' effect on the build"
date: "2026-12-10T19:19:13+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-962"
work_item_id: "PP-962"
reviewer: "Toby Clemson"
verdict: "REVISE"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 5
tags: ["build-system", "performance", "documentation", "macos"]
last_updated: "2026-12-10T21:00:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Measure and cite the macOS host settings' effect on the build

**Verdict:** REVISE

PP-962 is well populated and right-sized. Its commands, condition labels,
session order and the limits of what it measures are precise, and its
Drafting Notes explain most of its decisions. It needs revising because of
its second job as 0361's closing record. The fallback for a changed host
contradicts Requirement 5. The epic has open children that are not
blockers. The edit to 0361's criterion has no owner. And the central
doc-consistency test's matching rule pulls against the prose Requirement 4
asks for.

Checked against `meta/work/` while aggregating: 0366 (PP-958) is now
`done`, so the item's "0366 is PR #292" is stale. 0364 (PP-956), 0365
(PP-957) and 0391 (PP-943) are `done` children of 0361 that the item never
mentions. PP-1011 (frontend build racing the dist assert) and 0371
(PP-942, dev stack teardown) are `draft` children of 0361 that the item
does not account for.

### Cross-Cutting Themes

- **The host-drift fallback contradicts Requirement 5** (flagged by:
  clarity, completeness, dependency, scope, testability). Assumptions add a
  conditional fourth session that re-measures the baseline. But Requirement
  5 and its criterion hard-code the 2026-11-01 baseline and require "no
  differing condition". Nothing says which baseline is used, where the
  session falls in the order, or what 0361 cites.
- **The 0361 closing role is under-specified** (flagged by: dependency,
  completeness, scope, clarity). The edit to 0361's "when all children are
  done" wording has no owner. "Blocks: none" contradicts the next sentence.
  Other children of 0361 are not accounted for.
- **The cited-change test against the required prose** (flagged by:
  testability, clarity). The report renders `within noise` and `×0.847`.
  Requirement 4 asks for "not distinguishable from noise on the reference
  host" and absent or idle changes in words. The test's matching rule is
  undefined.
- **Requirement 4 obligations without a criterion** (flagged by:
  completeness, testability). Nothing checks for the carry-over sentence,
  the idle-median wording, the chip and macOS version, or the assertion of
  the `measure:build` pointer test.

### Findings

#### Major

- 🟡 **Clarity** (also Completeness, Testability, Scope, Dependency): The
  closing comparison's fixed baseline contradicts the Assumptions' fallback
  **Location**: Requirements (5), Acceptance Criteria (5), Assumptions
  If macOS or the mise job limit has changed, the hard-coded baseline must
  fail "no differing condition". The item does not say which record
  replaces it, when the fourth session runs, or what 0361 cites.
- 🟡 **Testability** (also Clarity): The cited-change test's matching rule
  is underspecified and conflicts with the required noise wording
  **Location**: Acceptance Criteria (4)
  The criterion does not say whether "each rendered change" is matched
  verbatim, by value, or through a mapping from verdict to prose. It also
  covers report lines the section need not cite: the task set, unit totals,
  and processes absent from both records.
- 🟡 **Dependency**: Other children of 0361 that change the build are not
  blockers, yet the `devtools` record is 0361's closing record
  **Location**: Dependencies
  The record must measure the build 0361 closes on, but only 0362, 0363,
  0366 and 0367 gate it. Verified: PP-1011 and 0371 are still `draft`
  children of 0361, and 0364, 0365 and 0391 are not mentioned.
- 🟡 **Dependency** (also Completeness, Scope): The edit to 0361's
  "when all children are done" criterion has no owner
  **Location**: Drafting Notes
  As 0361 is worded, its closing record cannot exist until this child is
  done, and the fix is explicitly "not made here".
- 🟡 **Testability**: No criterion checks that the host was in each
  labelled state
  **Location**: Acceptance Criteria (1)
  The label is whatever the operator passes. A `none` session with an
  exemption left over from before a reboot would pass every criterion. The
  TCC check in Technical Notes is advice, not evidence.
- 🟡 **Clarity**: The body uses legacy four-digit IDs that nothing maps to
  the PP keys in the frontmatter
  **Location**: Summary, Context, Dependencies, References
  0361 is never introduced as the parent epic, and nothing says which
  PP key is 0366.

#### Minor

- 🔵 **Dependency** (also Clarity): "Blocks: none" contradicts the gating
  of 0361 stated in the next sentence
  **Location**: Dependencies
- 🔵 **Completeness** (also Testability): Several Requirement 4 obligations
  have no criterion: the carry-over sentence, the idle-median wording, and
  the chip and macOS version
  **Location**: Acceptance Criteria
- 🔵 **Testability**: `test_the_measured_effect_points_at_measure_build` is
  only required to pass
  **Location**: Acceptance Criteria (4)
- 🔵 **Clarity** (also Testability): "The change behind it" is ambiguous,
  and attributing it is a judgement call with no source of truth
  **Location**: Requirements (5), Acceptance Criteria (5)
- 🔵 **Clarity**: "The IDE", "the terminal" and "the project" are not
  named, though the host exempts IntelliJ, PyCharm and RustRover
  **Location**: Requirements (1)
- 🔵 **Clarity**: "Condition" means both a condition record and a
  measurement condition
  **Location**: Context, Requirements (5)
- 🔵 **Clarity**: The Context says "three siblings" where four blockers are
  listed
  **Location**: Context, Drafting Notes
- 🔵 **Clarity**: The item does not say how to cite a process absent from
  both records (e.g. `XprotectService`)
  **Location**: Requirements (4)
- 🔵 **Clarity**: The referent of "carries its label" is unclear
  **Location**: Acceptance Criteria (4)
- 🔵 **Dependency**: The reference host, the operator and the conditional
  re-baseline are not listed as dependencies
  **Location**: Assumptions, Dependencies
- 🔵 **Scope**: The epic's closing comparison is bundled in, but the title
  and Summary do not name that role
  **Location**: Requirements (5)

#### Suggestions

- 🔵 **Clarity**: Define or point to "reference host", "step", "idle
  median", "absent", "discharges its edge" and "cold record"
  **Location**: Summary, Requirements (4), Dependencies
- 🔵 **Dependency**: Say that a fetch failure voids a record and forces a
  retake at the same commit
  **Location**: Dependencies
- 🔵 **Testability**: Give criterion 1 a procedure: the plan's `jq -e`
  check and `git merge-base --is-ancestor` against each sibling's merge
  **Location**: Acceptance Criteria (1)

### Strengths

- ✅ The three condition labels are defined once by the settings state each
  represents, and every later section uses them the same way.
- ✅ Commands and the baseline path are given verbatim. Comparability is a
  definite pass/fail on the first line of `measure:compare-builds`.
- ✅ The records are committed and the tests pin the cited figures, so
  every check can be re-run later.
- ✅ Retakes point to `tasks/README.md` instead of restating it, with
  `commit.matched` kept explicitly.
- ✅ Boundaries are explicit: the order is cumulative rather than a 2×2
  grid, and the 200 s judgement belongs to 0361.
- ✅ Technical Notes give practical operator guidance: `none` first, the
  TCC check, AC power, and the time estimate.
- ✅ Context and Drafting Notes explain the split from 0368 and each
  departure from Phase 10 of the plan.

### Recommended Changes

1. **Make the closing comparison's baseline conditional** (addresses: the
   host-drift fallback contradiction; the re-baseline outside scope; the
   closing criterion with no branch). In Requirement 5 and its criterion,
   compare against "0368's baseline, or the baseline commit re-measured
   under the current conditions if macOS or the job limit changed". Say
   that the fourth session comes before the three condition records, that
   its record is committed, and that 0361 cites whichever baseline was
   used.
2. **Account for every child of 0361** (addresses: other children not
   blockers; stale 0366 status). Mark 0366 as done. Add PP-1011 and 0371 to
   `blocked_by`, or say why neither changes the `default` build. Note that
   0364, 0365 and 0391 are done.
3. **Give the 0361 wording edit an owner** (addresses: the untracked 0361
   edit; "Blocks: none"). Either make the edit part of this item, as a
   requirement, or make it a prerequisite done now. Reword "Blocks" to say
   that 0361 is gated as the parent.
4. **Define the cited-change test's matching rule** (addresses: the
   matching rule; unclear handling of processes absent from both records).
   Restrict it to wall-clock and tracked-process changes. Match the seconds
   and ratio in the report's number format. Map `within` to "not
   distinguishable from noise on the reference host", and say what
   `beyond` and `unjudged` require. Assert that no ratio appears beside a
   presence change or an idle change. Say whether processes absent from
   both records are named or omitted.
5. **Require evidence of host state per condition** (addresses: no check
   of the labelled state). Capture the `kTCCServiceDeveloperTool` rows and
   the IDE's excluded folders before each session, in the PR or the notes.
   Optionally require the IDE process to be `measured` in all three
   records.
6. **Cover every Requirement 4 bullet in the criteria** (addresses: the
   obligations with no criterion; the pointer test that only passes).
   Name the carry-over sentence, the idle wording, the chip and macOS
   version, and the pointer test's assertion.
7. **Tighten naming** (addresses: legacy IDs; unnamed IDE and terminal;
   overloaded "condition" and "change"; "three siblings"; "carries its
   label"). Give the PP key on first use of each legacy ID. Name the IDE
   and the terminal, and say what happens to the other exempt IDEs in
   `none`. Say "condition record" and "measurement condition". Make "the
   change behind it" mean the work item and merge commit. Make "its label"
   mean the record's `host_settings`.

---
*Review generated by /accelerator:review-work-item*

## Per-Lens Results

### Clarity

**Summary**: PP-962 is precise about its commands, condition labels and
the order of the steps, and its Drafting Notes explain most of the
non-obvious decisions. The weak points are internal consistency and naming.
Requirement 5 and its criterion pin a fixed baseline and a "no differing
condition" verdict that the Assumptions' fallback contradicts. One test's
matching rule pulls against the prose Requirement 4 asks for. Every
cross-reference uses legacy four-digit IDs that nothing maps to the PP keys.

**Strengths**:
- The condition labels are defined once by settings state and used the
  same way throughout.
- Commands are given verbatim, so each has only one reading.
- The design is stated as cumulative rather than a 2×2 grid, which explains
  "on top of the exemption".
- Retakes defer to `tasks/README.md`, with the reason given.
- Drafting Notes say where responsibility stops.

**Findings**:
- 🟡 major, high: the closing comparison's fixed baseline contradicts the
  Assumptions' fallback (Requirements 5, Acceptance Criteria 5,
  Assumptions).
- 🟡 major, medium: it is unclear what "finds each rendered change … noise
  wording" must match, given Requirement 4's prose (Acceptance Criteria 4).
- 🟡 major, high: the body uses legacy IDs with no mapping to the PP keys
  (Summary, Context, Dependencies, References).
- 🔵 minor, medium: the IDE, terminal and project are not named
  (Requirements 1).
- 🔵 minor, medium: "condition" is overloaded (Context, Requirements 5).
- 🔵 minor, medium: "the change behind it" is ambiguous (Requirements 5,
  Acceptance Criteria 5).
- 🔵 minor, high: "Blocks: none" contradicts the gating (Dependencies).
- 🔵 minor, medium: "three siblings" against four blockers (Context).
- 🔵 minor, medium: no rule for a process absent from both records
  (Requirements 4).
- 🔵 minor, low: "carries its label" has an unclear referent (Acceptance
  Criteria 4).
- 🔵 suggestion, medium: harness terms are used before they are defined.

### Completeness

**Summary**: Every expected section is present and has real content, and
the frontmatter is complete. The Requirements carry over Phase 10 of the
plan faithfully. The gaps are small: a fourth session that appears only in
Assumptions, a deferred edit with no tracking, and some Requirement 4
deliverables without a criterion.

**Strengths**:
- The Context gives both the motivation and the current state.
- The Requirements can be acted on without asking questions.
- Technical Notes capture practical operator knowledge.
- Drafting Notes record each departure from the plan.
- The frontmatter is complete.

**Findings**:
- 🔵 minor, medium: re-measuring the baseline appears only as an
  assumption (Assumptions).
- 🔵 minor, medium: the deferred 0361 edit is not tracked (Drafting Notes).
- 🔵 minor, low: some Requirement 4 deliverables have no criterion
  (Acceptance Criteria).

### Dependency

**Summary**: The upstream blockers are mapped well, with their status and
a rule for discharging them. The weak spot is the coupling with the parent
epic 0361. Other build-changing children are not captured, and the edit to
0361's criterion is deferred with no owner. "Blocks: none" contradicts the
gating stated in the next sentence.

**Strengths**:
- Each blocker is given with its state and a discharge rule.
- `blocked_by` matches the body, and the reason 0366 was added is
  explained.
- External services are named.
- The order within the session and how to check it are captured.
- The dependency on 0368's tooling is named.

**Findings**:
- 🟡 major, medium: other build-changing children of 0361 are not blockers
  (Dependencies).
- 🟡 major, high: the circular ordering with 0361's criterion is deferred
  to an untracked edit (Drafting Notes).
- 🔵 minor, high: "Blocks: none" contradicts the gating of 0361
  (Dependencies).
- 🔵 minor, medium: the conditional re-measure and the reference host's
  availability are not captured as blockers (Assumptions).
- 🔵 suggestion, low: the effect of an external service outage is not
  stated (Dependencies).

### Scope

**Summary**: The item is a well-bounded task, split cleanly from 0368. The
main seam is Requirement 5, which is epic-closure accounting written into
another item. A conditional re-baselining session sits outside the stated
scope.

**Strengths**:
- Every deliverable serves one purpose.
- The split from 0368 is explained.
- The boundaries are explicit.
- The Summary, Requirements and Criteria all describe the same scope.
- The kind, task, fits.

**Findings**:
- 🔵 minor, medium: the epic's closing comparison is bundled with the
  measurement (Requirements).
- 🔵 minor, medium: a conditional fourth session sits outside the stated
  scope (Assumptions).

### Testability

**Summary**: Most of the item can be verified mechanically and re-checked
later. The weak points are the matching rule of the doc-consistency test,
the lack of proof that the host matched each label, and a few obligations
without a criterion.

**Strengths**:
- Comparability is a definite pass/fail on the report's first line.
- The committed records and the tests make every check re-runnable.
- Retakes defer to a single list, plus `commit.matched`.
- The 200 s judgement is left to 0361.
- The cumulative design is stated openly.

**Findings**:
- 🟡 major, high: the cited-change test's matching rule is underspecified
  and conflicts with the noise wording (Acceptance Criteria).
- 🟡 major, medium: no criterion verifies the labelled host state
  (Acceptance Criteria).
- 🔵 minor, high: the pointer test is only required to pass (Acceptance
  Criteria).
- 🔵 minor, high: several Requirement 4 obligations have no criterion
  (Acceptance Criteria).
- 🔵 minor, medium: the closing criterion has no branch for a re-measured
  baseline (Assumptions).
- 🔵 suggestion, medium: give the first criterion a concrete procedure.
- 🔵 suggestion, low: attributing task-set changes is a judgement call.

## Re-Review (Pass 2) — 2026-12-10T19:42:57+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: The closing comparison's fixed baseline contradicts the
  fallback — Resolved. Follow-ups are listed below as new minor issues.
- 🟡 **Testability**: The cited-change test's matching rule is
  underspecified — Partially resolved. The format and noise mapping are now
  defined, but figures are matched anywhere in the section.
- 🟡 **Dependency**: Other children of 0361 that change the build are not
  blockers — Resolved.
- 🟡 **Dependency**: The edit to 0361's criterion has no owner — Resolved.
  0361 already read "once every child's build change has landed".
- 🟡 **Testability**: Nothing proves the host matched each label —
  Partially resolved. TCC rows show what is stored, not what the running
  apps picked up.
- 🟡 **Clarity**: Legacy IDs are not mapped to PP keys — Resolved. 0366
  appears once before its mapping, and the body never says this item is
  0370.
- 🔵 **Dependency**: "Blocks: none" contradicts the gating — Resolved.
- 🔵 **Completeness**: Requirement 4 obligations have no criterion —
  Partially resolved. "Absent from both records" is still not covered.
- 🔵 **Testability**: The pointer test is only required to pass — Resolved.
- 🔵 **Clarity**: "The change behind it" is ambiguous — Resolved.
- 🔵 **Clarity**: The IDE and terminal are not named — Partially resolved.
  "The IDE's exclusions" in `none` is still singular and unnamed.
- 🔵 **Clarity**: "Condition" is overloaded — Resolved.
- 🔵 **Clarity**: "Three siblings" against four blockers — Partially
  resolved. "Two more were added later" should be three.
- 🔵 **Clarity**: Processes absent from both records — Resolved in the
  Requirements, but not in the criteria.
- 🔵 **Clarity**: "Carries its label" — Resolved.
- 🔵 **Dependency**: The reference host and operator are not dependencies —
  Resolved.
- 🔵 **Scope**: The closing comparison is bundled in — Still present, by
  choice. The Summary now names the role.
- 🔵 **Clarity**: Undefined terms — Partially resolved. TCC,
  `commit.matched`, `presence.standing`, fetch failure and "idle median"
  remain.
- 🔵 **Dependency**: The effect of an outage — Resolved.
- 🔵 **Testability**: Criterion 1 has no procedure — Resolved.

### New Issues Introduced
- 🟡 **Testability**: Nothing checks that each setting was in effect on the
  running apps. A `devtools` session before the apps restart, or a `none`
  session with the exemption still active, passes every criterion. A check
  read from the record itself is possible: `tasks/README.md` expects
  `XprotectService` not to run under the exemption.
- 🟡 **Testability**: The citation test does not tie each figure to its step
  and process. Repeated values (`×1.000`, `+0.0 s`) or a noise phrase that
  appears once would let a misattributed figure pass.
- 🔵 **Clarity**, Completeness, Testability: Requirement 1 points at
  Requirement 6 instead of 7. The re-measured baseline has no criterion. The
  trigger (OS or job limit) is narrower than Requirement 7's "no differing
  condition" bar.
- 🔵 **Dependency**: Re-measuring `007b2dd6` relies on its launcher release
  still being published. `deny:check` there may now fail on
  RUSTSEC-2026-0414, which a retake cannot fix.
- 🔵 **Dependency**: PP-958, PP-1011 and PP-942 do not list PP-962 in
  `blocks`. The blocker list is a snapshot, with no standing rule for
  children added to 0361 later.
- 🔵 **Completeness**: Requirement 2 omits the `measure:build -- --runs 3
  --keep --host-settings <label>` invocation.
- 🔵 **Completeness**: No criterion says the new tests pass or that
  `mise run` exits 0.
- 🔵 **Scope**: The three tests appear in the criteria but in no
  requirement.
- 🔵 **Testability**: Presence and idle cases are checked only by the
  absence of `×`, so a dropped process passes.
- 🔵 **Testability**: The host, chip, OS and commit in the section are not
  checked against the records' fields.
- 🔵 **Clarity**, Testability: "Each app present" could mean installed or
  listed. "The three captures" does not account for retakes or a
  re-measured baseline.
- 🔵 **Clarity**: "Idle median" is undefined. Requirement 6 says "in seconds
  and in words", but the criterion says only "in seconds".
- 🔵 **Dependency** (suggestion): The host is needed exclusively across
  workspaces. Reading the TCC database needs Full Disk Access or sudo.
- 🔵 **Completeness** (suggestion): There is no capture method for the TCC
  rows or the IDE's excluded folders.

### Assessment
The first pass's structural problems are fixed. The blockers are complete,
the closing comparison has a defined baseline in both cases, the old IDs
are mapped and the 0361 gate is consistent. Two new majors, both
testability, keep the verdict at REVISE under the two-major threshold. Both
come from the same weak point: evidence that is present but loosely tied to
the claim it supports. Each has a small fix: an `XprotectService` presence
check per condition, and a table with one row per step and subject for the
citation test. The minors are mostly precision fixes that can be done in
the same edit.

## Re-Review (Pass 3) — 2026-12-10T20:00:27+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Nothing checks that each setting was in effect on the
  running apps — Partially resolved. A start-time check was added. But a
  removed TCC row leaves no `last_modified`, so the `none` case has no
  removal time. And "the rows that changed" is empty for
  `devtools+ide-exclusion` and for a re-measured baseline.
- 🟡 **Testability**: The citation test does not tie each figure to its row
  — Resolved, through the table and a lookup by row. The row format (step
  labels, subject names, short-id length) is not yet pinned.
- 🔵 **Clarity**: Requirement 1's cross-reference, criterion and trigger —
  Resolved. Its new stop branch has no criterion (see below).
- 🔵 **Dependency**: The external coupling at `007b2dd6` — Mostly
  resolved. Pinned toolchain and package downloads are not named.
- 🔵 **Dependency**: Reverse `blocks` edges and the blocker snapshot —
  Resolved. Nothing in the procedure re-reads 0361's children.
- 🔵 **Completeness**: The `measure:build` invocation in Requirement 2 —
  Resolved.
- 🔵 **Completeness**: No criterion for tests passing or `mise run` —
  Resolved.
- 🔵 **Scope**: The tests appear in no requirement — Resolved.
- 🔵 **Testability**: Presence and idle cases are checked only by the
  absence of `×` — Partially resolved. Seconds are checked for a change
  from idle, but the words and the absent-from-both rows are not.
- 🔵 **Testability**: Host, chip, OS and commit are not checked — Resolved.
  The short-id length is open.
- 🔵 **Clarity**: "Each app present" and "the three captures" — Partially
  resolved. The captures are fixed. "Installed" now conflicts with
  Requirement 2 (see below).
- 🔵 **Clarity**: "Idle median" is undefined — Resolved.
- 🔵 **Dependency**: Exclusive use of the host, and Full Disk Access —
  Resolved.
- 🔵 **Completeness**: No capture method — Resolved.

### New Issues Introduced
- 🟡 **Completeness**, Testability, Clarity, Scope: Requirement 1's stop
  branch has no criterion and no end state. It is unclear whether
  Requirements 2–7 still apply. The closing-comparison criterion cannot pass
  on that path. "Clean" is not tied to the `jq` bar.
- 🟡 **Scope**: The epic's closing comparison is bundled with the
  host-settings citation. Raised from minor: the stop branch now lets the
  baseline retake block guidance that does not depend on it. The item can
  either be split into a sibling task that consumes the `devtools` record,
  or say that Requirements 2–7 can be merged on their own.
- 🟡 **Clarity**: "The same entries added back" (Requirement 2) and "one row
  per installed listed app" (the criterion) can describe different
  Developer Tools sets. Phase 8 found rows only for Ghostty, IntelliJ IDEA,
  PyCharm and RustRover, and `CONTRIBUTING.md` adds tmux and zellij only
  "if used". "Installed" is undefined for a command-line tool.
- 🔵 **Testability**: A row counts toward `devtools` whatever its
  `auth_value`, and the expected `client` for each app is not named.
- 🔵 **Testability**: No negative noise check, so a beyond-noise row could
  say "not distinguishable". The words for presence and idle changes and the
  absent-from-both rows are untested.
- 🔵 **Testability**: A re-measured baseline is not required to be warm
  no-op (`cache_state == "warm-no-op"`, `mode == "full"`).
- 🔵 **Clarity**: "Listed app" has two possible referents. "Change to or
  from absent" and "change in presence" are both used, and flagged
  standings are not covered.
- 🔵 **Clarity**: "Within noise" is undefined. The Technical Notes example
  (`315.1 s → 267.7 s … within noise`) contradicts the rule, since the
  baseline's range is 303.3–317.0 s.
- 🔵 **Clarity**: The item does not say why 0364, 0365 and 0391 are not
  blockers, and gives no test for "build-changing".
- 🔵 **Dependency**: 0369 waits on this item's closing comparison but is
  recorded only through 0361. 0369 is `blocked_by` 0361, not its child.
- 🔵 **Dependency**: No step re-reads 0361's children before the session.
- 🔵 **Dependency**: The old commit may need pinned toolchains and packages
  that can no longer be fetched.
- 🔵 **Dependency** (suggestion): The tests couple `CONTRIBUTING.md` to the
  report's format and the record schema.
- 🔵 **Dependency** (suggestion): The item is medium priority but gates a
  high-priority epic.
- 🔵 **Scope** (suggestion): The title understates the closing role.

### Assessment
The pass-2 majors are mostly addressed, but each fix added mechanism, and
the new majors come from that added mechanism. The stop branch in
Requirement 1 has no defined end. The host-state proof now has a removal
time that is never captured, and a set of changed rows that is empty for
two conditions. And two definitions of the `devtools` Developer Tools set
disagree. Two decisions would close most of this. First, what the stop
branch delivers, or whether to split the closing comparison out. Second, a
simpler proof of host state: rebooting after each settings change makes the
capture taken after boot a description of what is in force, so no removal
time is needed.

## Re-Review (Pass 4) — 2026-12-10T20:54:44+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Completeness**, Testability, Clarity: The stop branch has no end
  state — Resolved. The item stays open and the closing criterion stays
  unmet. The decision's owner and the edge it creates are still missing
  (see below).
- 🟡 **Scope**: The closing comparison is bundled in — Resolved as a
  documented choice by the operator, and downgraded to minor.
- 🟡 **Testability**, Clarity: The none-case capture has no removal time —
  Resolved by rebooting for each condition. The captures are not yet tied
  to their sessions in time (see below).
- 🟡 **Clarity**: The two definitions of the `devtools` set conflict —
  Resolved by the exempt set. The set defines itself (see below).
- 🔵 `auth_value`, the negative noise check, warm no-op in the bar,
  "listed app", "within noise", the example verdict, why 0364, 0365 and
  0391 are not blockers, the edge to 0369, re-reading 0361's children,
  pinned fetches, the format-coupling note, and the priority rationale —
  Resolved.
- 🔵 **Clarity**: Terms for change kinds — Partially resolved. "Measured
  change" is undefined, and the kinds overlap at 0.0 CPU-seconds.

### New Issues Introduced
- 🟡 **Dependency**: The stop branch makes the item wait on a decision by
  0361 that is not recorded as a dependency, with no owner. 0361, this item
  and 0369 would then all wait on each other.
- 🟡 **Testability**: The captures are checked against the boot, but not
  against their session. Nothing shows that a capture came before its
  record's `started_at`, or after the previous session.
- 🟡 **Testability**: The exempt set defines itself. If Ghostty or IntelliJ
  IDEA were never in it, `devtools` exempts nothing and every check still
  passes.
- 🟡 **Testability**, Clarity: Requirement 2's check on 0361's children has
  no criterion. "`blocked_by` at the time" is circular. Read literally,
  Requirement 2 would also add 0364, 0365 and 0391.
- 🔵 **Clarity**: Requirement 1 points at Requirement 8. It should point at
  9, the closing comparison. This was a renumbering slip in the last
  revision.
- 🔵 **Clarity**: The stop branch does not say what counts as a permanent
  failure, and "branch" can be read as a VCS branch.
- 🔵 **Testability**: The row test does not handle every result
  `compare_records` can return (`TrackedDifferently`, `unjudged`, a
  process flagged in both records). Presence rows are checked only for what
  they must not contain.
- 🔵 **Testability**: The test re-derives the report's number format
  instead of taking it from `comparison_report`.
- 🔵 **Testability**: The capture method for excluded folders, and how
  automatic exclusions count, are not stated.
- 🔵 **Dependency**: Build-changing work from outside 0361, other than 0369,
  is not checked before the measurement commit.
- 🔵 **Completeness**: No criterion checks that the stop branch's reason is
  recorded. Open Questions says "None".
- 🔵 **Scope**: The bundling holds a finished citation open on the stop
  branch. There is no freeze point for the epic's children.
- 🔵 Suggestions: Requirement 1 compares only the four host conditions; the
  session order when the baseline is re-measured; "allowed" against
  "present" in the exempt set; tests for the two framing sentences.

### Assessment
Every major from pass 3 is resolved. The four new majors are narrower:
three concern evidence for a one-off operator session, and one is a
missing edge on a contingency. Each needs a sentence or two:
- name the decision owner and record a conditional blocker;
- check the capture time against the record's `started_at`;
- require Ghostty and IntelliJ IDEA in the exempt set;
- list 0361's children in the pull request.

The testability lens keeps finding new ways a check could pass without
proving its intent, and the item has grown with each pass. After these
fixes, the remaining minors (variants of the comparison result, how the
format is derived, automatic exclusions) are better settled while
planning, against the code.

## Re-Review (Pass 5) — 2026-12-10T21:00:08+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Dependency**: Circular wait in the stop case — Resolved. A
  conditional blocker names 0361's owner, and covers 0369.
- 🟡 **Testability**: Captures not tied to their sessions — Partially
  resolved. Times are now ordered, but the exempt-set capture has no
  timestamp and the baseline has no reboot (see below).
- 🟡 **Testability**: The exempt set defines itself — Resolved. It must
  include Ghostty and IntelliJ IDEA, with `auth_value` 2.
- 🟡 **Testability**, Clarity: Requirement 2 has no criterion — Partially
  resolved. The list is now in the pull request, but its version and scope
  are unclear (see below).
- 🔵 The Requirement 1 → 9 slip, the stop-case trigger and its name,
  `TrackedDifferently` and `unjudged`, the format taken from
  `comparison_report`, the method for excluded folders, outside build
  changes, the stop-case criterion, Open Questions, the freeze point,
  "measured change" and the order of kinds, the host conditions, the
  session order, allowed rows against present rows, the framing-sentence
  tests — Resolved.

### New Issues Introduced
- 🟡 **Clarity**, Dependency: Requirement 2 reverses the `blocks`
  direction ("a `blocks` edge to this item"). The criterion and 0369's
  edge read the other way. This is a wording slip from the pass-4 edit.
- 🟡 **Clarity**, Testability: Requirement 2's list is unclear. The freeze
  fixes the set of children, but the pull request needs their final
  statuses. The list has no time it was taken, and "open work outside
  0361" has no bounded query.
- 🟡 **Clarity**, Testability: The capture-ordering criterion needs a
  timestamp on the exempt-set capture and a reboot before a re-measured
  baseline. The Requirements ask for neither.
- 🟡 **Testability**: `cli/target` is one of the three folders, and
  IntelliJ IDEA excludes it itself when the Cargo project is attached. The
  Technical Note allows the IDE's own exclusions, which contradicts "none of
  the three folders excluded" for `none` and `devtools`.
- 🔵 **Clarity**: The run id cannot be known before the session, so the
  capture's contents are unclear. This was introduced in pass 4.
- 🔵 **Clarity**: "The record does not capture it", about power, is wrong:
  `host.power.source` is recorded, but the record bar does not check it.
  This text predates the review.
- 🔵 **Clarity**, Testability: "Noise words" is undefined, and it is
  unclear which seconds fragment a row repeats.
- 🔵 **Clarity**: "Absent with the same absence" should mean both
  `absent`. The stop case is worded more broadly in Terms than in
  Requirement 1. The plan's Phase 10 is not marked as superseded, and its
  "Requirement 9" means 0368's. "The previous criterion" depends on the
  criteria's order. The three folders are not named.
- 🔵 **Testability**: The test for a change in presence does not check
  which side the process ran on. The tests do not check that each row is
  unique or that exactly three labels appear.
- 🔵 **Dependency**: Outside work marked "deliberately included" is not in
  `blocked_by`. A child added after the freeze has no owner. A blocker
  marked not build-changing (possibly 0371) has no rule. Ghostty is not in
  Resources. The launcher release at `007b2dd6` must stay published until
  0361 closes.
- 🔵 **Scope**: The stop case holds the citation back, and the audit of
  outside work has no limit.
- 🔵 Suggestions: add `tasks/README.md` and `CONTRIBUTING.md` to
  References; Apple background updates during the sessions; a method for
  attributing tasks.

### Assessment
Scope and completeness now have no majors. The four majors are concrete,
and each needs a sentence or two. Three of them, and two minors, are slips
introduced by the pass-4 rewrite: the `blocks` direction, the baseline
reboot and exempt-set timestamp, the run id, and the contradiction with the
IDE's own exclusions. The majors have gone 6 → 2 → 4 → 4 → 4. That does not
converge: every rewrite adds machinery, and the reviewers then explore it.
Targeted edits, not rewrites, are more likely to settle the item.

### After Pass 5 (not re-reviewed)
The operator chose to apply the pass-5 findings as targeted edits and stop
reviewing:
- Requirement 2 is now a list in two parts. Each part records when it was
  taken and its query. Outside work is bounded to `build-system` issues
  and pull requests that touch `mise.toml` or `tasks/`. The `blocks`
  direction is corrected.
- The exempt-set capture is timestamped. A re-measured baseline follows a
  reboot and a capture. The run id is added after the session.
- The Cargo project is detached for `none` and `devtools`, so `cli/target`
  is not excluded. The criteria judge only the three folders.
- The minors are applied, and the remaining detail is left for
  `/create-plan`.

The verdict above stays REVISE, because these edits were not re-reviewed.
