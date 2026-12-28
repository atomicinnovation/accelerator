---
type: "work-item-review"
id: "draft-pve89h-group-runner-speed-calibration-on-a-compile-heavy-figure-review-1"
title: "Work Item Review: Group runner speed calibration on a compile-heavy figure"
date: "2026-12-26T21:04:35+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:draft-pve89h"
work_item_id: "draft-pve89h"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-26T21:45:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Group runner speed calibration on a compile-heavy figure

**Verdict:** REVISE

The item states its problem and its cut from PP-1022 clearly, and its
tooling criteria are decisive. Its purpose is weakly verified: the
calibration run its criteria require is absent from the Summary and
Requirements, is not tied to a post-PP-1022 base, has no qualifying
inputs and always has a pass route, and "compile-heavy" has no bar. The
PP-1065 overlap has no ordering rule.

### Cross-Cutting Themes

- **The calibration run is under-specified and out of the stated scope**
  (flagged by: clarity, completeness, dependency, scope, testability).
- **Requirements 4 and 5 are constraints, not deliverables** (flagged by:
  clarity, completeness, scope, testability).
- **PP-1065 coordination has no observable outcome** (flagged by:
  clarity, dependency, scope).

### Findings

#### Major

- 🟡 **Clarity**: Preamble cites a figure "the design note names", but the design note names none
  **Location**: Acceptance Criteria
- 🟡 **Clarity**: How a new calibration relates to the committed ubuntu entry is unstated
  **Location**: Acceptance Criteria
- 🟡 **Scope**: Acceptance Criteria add a new calibration experiment that the Summary and Requirements do not include
  **Location**: Acceptance Criteria
- 🟡 **Testability**: 'Compile-heavy' and the figure's ability to separate runners have no measurable bar
  **Location**: Requirements
- 🟡 **Testability**: The calibration-run criterion does not say what run qualifies, and always has a pass route
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Validation run is not required to include PP-1022's gate change
  **Location**: Acceptance Criteria
- 🟡 **Dependency**: PP-1065 coordination has no ordering or conflict rule
  **Location**: Dependencies
- 🟡 **Dependency**: The named calibration run is implicitly ordered after PP-1022's merge
  **Location**: Acceptance Criteria

#### Minor

- 🔵 **Completeness**: Requirements 4 and 5 state constraints, not work or deliverables
  **Location**: Requirements
- 🔵 **Scope**: Unclear whether Requirement 4 is a code change or a process rule
  **Location**: Requirements
- 🔵 **Scope**: Boundary with PP-1065 described only as 'coordinate'
  **Location**: Requirements
- 🔵 **Clarity**: "Blocks: none" contradicts "any new calibration ... waits on it"
  **Location**: Dependencies
- 🔵 **Clarity**: Requirement 4 names no actor or mechanism
  **Location**: Requirements
- 🔵 **Clarity**: "Run" and "calibration run" carry several meanings
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "The calibrated stratum" does not say which stratum or strata
  **Location**: Requirements
- 🔵 **Testability**: Requirements 2 (wording and written field), 4 and 5 have no verifying criterion
  **Location**: Requirements
- 🔵 **Testability**: 'Existing tests pass unchanged' may not exercise a legacy `grouping_task` entry
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Carried criterion relies on a figure the design note does not yet name
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Blocks entry says calibrations wait on this item but names none
  **Location**: Dependencies
- 🔵 **Dependency**: Carrying PP-1022's calibration criterion is not recorded as a closure link
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Completeness**: Figure-choice question omits ledger evidence the reader needs
  **Location**: Open Questions
- 🔵 **Completeness**: Open question on a new A/A experiment leaves the item's effort unbounded
  **Location**: Open Questions
- 🔵 **Scope**: Choosing the figure is an unbounded investigation inside the task
  **Location**: Open Questions
- 🔵 **Clarity**: Requirement 5 leaves "do not conflict" undefined
  **Location**: Requirements
- 🔵 **Clarity**: Measurement terms used without definition or link
  **Location**: Context

### Strengths

- ✅ The Summary states problem and cause in one chain.
- ✅ Context explains why the item does not block PP-1022.
- ✅ Requirement 3 states the backward-compatibility outcome concretely.
- ✅ The differing-order unit test cannot pass by accident.
- ✅ Technical Notes bound the change to three modules.

### Recommended Changes

1. **Bring the calibration experiment into the Summary and Requirements, with its inputs, base and outcomes** (addresses: the scope, run-qualification, base and closure findings)
2. **Give the figure choice an objective bar on post-PP-1022 runs** (addresses: compile-heavy bar, unbounded investigation, ledger evidence)
3. **State that a holding calibration replaces the ubuntu entry and that the design note is amended to name the figure** (addresses: clarity majors, carried criterion)
4. **Turn requirements 4 and 5 into Dependencies entries with an ordering rule for PP-1065, and add criteria for requirement 2** (addresses: requirements 4 and 5, PP-1065 findings)
5. **Name the partial blocker on PP-1022, the possible consumers and the closure link; define the measurement terms** (addresses: remaining dependency and clarity findings)

## Per-Lens Results

### Clarity

**Summary**: Problem stated clearly; the calibration outcome, the figure's naming, "run" and several terms are ambiguous.

**Findings**: two major, four minor, two suggestions.

### Completeness

**Summary**: Complete for a task; requirements 4 and 5 are constraints, and the Open Questions omit evidence and leave effort unbounded.

**Findings**: one minor, two suggestions.

### Dependency

**Summary**: PP-1022 relationship clear; PP-1065 ordering, the post-PP-1022 run, consumers and the closure link are implicit.

**Findings**: two major, two minor.

### Scope

**Summary**: Coherent; the criteria quietly add a calibration experiment, Requirement 4 is a policy, and the PP-1065 boundary is vague.

**Findings**: one major, two minor, one suggestion.

### Testability

**Summary**: Tooling half verifiable; the purpose rests on a prose rationale and a calibration criterion that cannot fail.

**Findings**: three major, three minor.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-26

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Preamble cites a figure the design note names — Resolved
- 🟡 **Clarity**: Relation of a new calibration to the committed ubuntu entry — Resolved
- 🟡 **Scope**: Calibration experiment absent from Summary and Requirements — Resolved
- 🟡 **Testability**: No measurable bar for the figure — Partially resolved (median-ratio bar, not the calibration's neighbour-gap rule)
- 🟡 **Testability**: Calibration-run criterion did not say what run qualifies — Resolved
- 🟡 **Testability**: Run not required to include PP-1022's gate change — Resolved
- 🟡 **Dependency**: PP-1065 coordination had no ordering rule — Resolved (mirror on PP-1065 missing)
- 🟡 **Dependency**: Run implicitly ordered after PP-1022 — Resolved
- 🔵 the minor findings and suggestions of pass 1 — Resolved, except the unbounded effort (partially)

### New Issues Introduced
- 🟡 **Clarity / Testability**: the median-ratio bar is named after `SPEED_GROUP_GAP`, a neighbour-gap rule, and does not show the figure groups as the calibration needs
- 🟡 **Clarity / Dependency**: Requirement 2 said not to wait on PP-1022 though it uses the figure chosen after it
- 🟡 **Scope**: no exit if no candidate clears the bar
- 🟡 **Testability**: the backward-compatibility test over the real file breaks once the entry is replaced
- 🔵 runs qualified by time, not tested commit; Result values undefined; ledger template still names the release-guard figure; too-cold retries unlimited and their couplings (PP-1017, cache budget) uncaptured; PP-1065 not mirrored; two-stage delivery implicit

### Assessment
Fixed after this pass: the bar is stated in the calibration's grouping
rule, with an exit to the user's dated decision; requirement 2 splits
into a figure-agnostic mechanism that does not wait and the constant set
after requirement 1; runs are qualified by tested commit; the Result
values and grouping rule are defined; the template rename and the
PP-1065 mirror are requirements with criteria; too-cold attempts are
capped at two with the PP-1017 or cache-budget wait; the
backward-compatibility test uses a fixture copy of today's entry; the
two-stage delivery is stated. A further pass checks these.

## Re-Review (Pass 3) — 2026-12-26

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity / Testability**: bar named after a neighbour-gap rule — Resolved
- 🟡 **Clarity / Dependency**: Requirement 2 said not to wait — Partially resolved (stage-one criteria still worded against the chosen figure)
- 🟡 **Scope**: no exit if no candidate clears the bar — Resolved
- 🟡 **Testability**: backward-compatibility test over the real file — Resolved
- 🔵 tested commit, Result values, template rename, retry limit and couplings, PP-1065 mirror, two-stage delivery — Resolved

### New Issues Introduced
- 🟡 **Clarity**: the candidate figure's job and the calibration experiment's job are unspecified
- 🟡 **Testability**: requirement 1's bar admits cold runs and runs from different commits
- 🔵 **Clarity**: unflagged departure from PP-1063 on `one group observed`
- 🔵 **Testability**: stage-one unit-test criteria worded against the chosen figure
- 🔵 **Dependency**: PP-1022's calibration criterion not amended to point here; requirement 1 depends on the probe workload staying unchanged
- 🔵 suggestions: References, retry trigger, PP-1065 edit timing

### Assessment
Fixed after this pass: candidates and the calibration experiment are the
`test-integration` job's, and placement reads that job's probe; qualifying
jobs must be warm with their tested commits recorded; `one group observed`
is not written, and why; stage-one criteria use a stand-in task, with a
stage-two check of the constant; PP-1022's criterion citing this item is a
requirement; the probe-checksum constraint and the retry trigger are
stated; References name PP-1017 and the calibration file. The PP-1065
edit stays a deliverable of this item rather than being made now, since
PP-1065 is synced to Linear and Linear is unreachable.

## Re-Review (Pass 4) — 2026-12-26

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: the candidate figure's job and the calibration experiment's job — Resolved
- 🟡 **Testability**: requirement 1's bar admitted cold runs and mixed commits — Resolved
- 🔵 `one group observed` departure, stage-one criteria, PP-1022 criterion, probe-workload dependency — Resolved
- 🔵 suggestions (References, retry trigger, PP-1065 edit timing) — Partially resolved

### New Issues Introduced
- 🔵 **Clarity**: retry trigger does not say whose run record is read
- 🔵 **Completeness / Testability**: the figure-choice criterion drops the warm and tested-commit conditions and the candidates examined; a hold after a retry need not record the first attempt
- 🔵 **Dependency**: the PP-1065 edit is not tied to stage one; `draft-g3rqsw` is not linked; no bound on gathering 4 slow jobs
- 🔵 suggestions: open candidate set; a `fails` result and PP-1063's second experiment

### Assessment
No critical or major findings remain. All the minor findings and
suggestions were fixed after this pass, except linking `draft-g3rqsw` in
`relates_to`: that draft is not in this workspace, so References names it
instead. The work item is ready for implementation.
