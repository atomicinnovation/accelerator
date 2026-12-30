---
type: "work-item-review"
id: "PP-1110-read-every-lane-s-test-layout-in-the-changes-the-test-file-review-1"
title: "Work Item Review: Read every lane's test layout in the changes-the-test-file rule"
date: "2026-12-29T22:15:35+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1110"
work_item_id: "PP-1110"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-29T22:20:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Read every lane's test layout in the changes-the-test-file rule

**Verdict:** REVISE

The item is a coherent, well-sized bug with a concrete reproduction and
criteria that test each layout both ways. Four major findings block it: the
nextest id-to-file derivation was left open (one file or a candidate set),
the per-lane layout decisions were deferred so the lane-coverage criterion
had no expected set, and PR #370 was named as a foundation but not as a
blocker.

### Cross-Cutting Themes

- **Nextest derivation left open** (flagged by: clarity, testability, scope,
  dependency) — the Assumption offered candidate-set matching or reading the
  source tree without choosing, so the accept/reject boundary for Rust
  records could not be checked.
- **Per-lane decisions deferred** (flagged by: testability, scope, clarity,
  dependency) — the Open Question left which lanes get a layout to
  planning, so the last criterion could be met by any assignment.
- **Renames not exercised** (flagged by: clarity, testability) — the
  Summary covers renames but every criterion covered only removals.

### Findings

#### Major

- 🟡 **Clarity**: Unclear whether a nextest reference resolves to one file
  or to a set of candidates
  **Location**: Assumptions
  The criteria were worded both ways and the Assumption did not choose.
- 🟡 **Testability**: Rust rejection boundary depends on an undefined set of
  candidate files
  **Location**: Acceptance Criteria
  No rule mapped a binary to a crate or a module path to files, and no
  negative case was given.
- 🟡 **Testability**: Lane-coverage criterion has no fixed expected set
  **Location**: Acceptance Criteria
  "Deliberately left unknown" was not observable.
- 🟡 **Dependency**: PR #370 named as a foundation but not as a blocker
  **Location**: Dependencies
  "Blocked by: none" while the rule exists only on the unmerged PR.

#### Minor

- 🔵 **Clarity**: "Deliberately left unknown" versus "no layout"
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Lane and leaf used interchangeably
  **Location**: Requirements
- 🔵 **Clarity**: Which lanes count as nextest or Playwright lanes
  **Location**: Requirements
- 🔵 **Clarity / Testability**: Renames in scope but not exercised
  **Location**: Summary, Acceptance Criteria
- 🔵 **Testability**: Playwright spec-file root and id shape unspecified
  **Location**: Acceptance Criteria
- 🔵 **Scope**: Set of lanes left unbounded until planning
  **Location**: Open Questions
- 🔵 **Scope**: Nextest derivation may expand into reading the source tree
  **Location**: Assumptions
- 🔵 **Dependency**: Coupling to the inventory's lane set not captured
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Open question waits on unnamed research
  **Location**: Open Questions
- 🔵 **Completeness**: No repository-level "done" criterion
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Scope**: Summary omits the exhaustiveness guard
- 🔵 **Completeness**: No statement on documentation
- 🔵 **Completeness**: PP-1049 cited without a path
- 🔵 **Dependency**: Future gate changes are unnamed consumers
- 🔵 **Dependency**: Possible dependence on the source tree
- 🔵 **Testability**: Regression criterion could name its evidence
- 🔵 **Testability**: Unknown-layout criterion needs a lane to exercise it
- 🔵 **Clarity**: "The research" is not referenced

### Strengths

- ✅ The reproduction names a lane, an example id, the action, and the
  expected and actual verdicts.
- ✅ Each layout is tested both ways, so an implementation cannot pass by
  accepting everything.
- ✅ "Unknown test layout" is a rejection by the existing rule, keeping the
  report's rule names unchanged.
- ✅ The work sits inside one component and needs no coordination.

### Recommended Changes

1. **Settle the nextest derivation** (addresses: the nextest findings) —
   choose candidate-set matching over the module path, define binary to
   crate, give a worked example and a sibling-file negative case.
2. **Write the per-lane table into the item** (addresses: lane-coverage,
   scope, clarity) — every inventory lane with a layout or "unknown", and a
   guard test.
3. **List PR #370 as the blocker** (addresses: dependency).
4. **Cover renames, give Playwright examples and roots, add `mise run`**
   (addresses: the minor findings).

## Per-Lens Results

### Clarity

**Summary**: Mostly clear; the nextest one-file-or-set question and the
"unknown" versus "no layout" distinction were the main risks.

**Findings**: one major, four minor, one suggestion, as above.

### Completeness

**Summary**: Structurally complete for a bug; small gaps in the definition
of done and documentation.

**Findings**: one minor, two suggestions, as above.

### Dependency

**Summary**: Upstream items named, but PR #370's status and the coupling to
the inventory's lane set were not captured.

**Findings**: one major, two minor, two suggestions, as above.

### Scope

**Summary**: One coherent unit of work; two boundaries left open.

**Findings**: two minor, one suggestion, as above.

### Testability

**Summary**: Mostly verifiable; the nextest boundary and the lane set had
no fixed expectation.

**Findings**: two major, two minor, two suggestions, as above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: One file or a candidate set — Resolved (candidate set chosen, worked example)
- 🟡 **Testability**: Rust rejection boundary undefined — Partially resolved (bin and integration-test targets not exercised)
- 🟡 **Testability**: Lane-coverage criterion has no expected set — Partially resolved (pytest row not enumerated)
- 🟡 **Dependency**: PR #370 not a blocker — Resolved
- 🔵 Renames, Playwright root, `mise run`, PP-1049 path — Resolved

### New Issues Introduced
- 🟡 **Clarity**: Guard keyed on lanes in one place and lane runners in another
- 🟡 **Clarity**: Pytest row open-ended and overlapping the unknown row
- 🟡 **Testability**: Nextest criteria do not exercise each candidate kind or target kind
- 🟡 **Testability**: Table-match and guard criterion has no definitive pass/fail
- 🔵 Package-to-directory mapping undefined; lane redefined against PP-1049; `--removed`/`--renamed` scope; blocker absent from frontmatter; consumers unnamed; crate-layout coupling; README update conditional; duplicate heading; malformed ids; exact reason contents

### Assessment
Needs one more iteration: enumerate the table, name the guard's source,
define all three nextest target kinds and test each.

## Re-Review (Pass 3) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: Guard keyed on lanes and lane runners — Resolved (`LANE_RUNNERS` named, both directions guarded)
- 🟡 **Clarity**: Pytest row open-ended — Resolved (every lane listed)
- 🟡 **Testability**: Nextest target and candidate kinds unexercised — Resolved (criteria per target kind and candidate kind)
- 🟡 **Testability**: Table-match criterion without pass/fail — Resolved
- 🔵 Remaining pass-2 minors — Resolved

### New Issues Introduced
- 🔵 **Clarity**: Empty module path for integration tests; bin-target module directories; Requirement 7's reach; "the repository's lanes" two sets — fixed after the pass
- 🔵 **Testability**: No-binary case, fixed text for the does-not-fit reason, bin negative case, concrete rename fixture, README criterion breadth — fixed after the pass

### Assessment
Ready for planning. The one decision left, whether the visualiser's
`cargo test` lanes get a layout, is raised with the user during planning.
