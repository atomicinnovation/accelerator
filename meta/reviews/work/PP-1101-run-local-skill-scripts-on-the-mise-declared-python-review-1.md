---
type: "work-item-review"
id: "PP-1101-run-local-skill-scripts-on-the-mise-declared-python-review-1"
title: "Work Item Review: Run Local Skill Scripts on the mise-Declared Python"
date: "2026-12-29T10:13:12+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1101"
work_item_id: "PP-1101"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T10:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Run Local Skill Scripts on the mise-Declared Python

**Verdict:** REVISE

A short, specific task with concrete evidence and explicit scope. Four major
findings across three lenses push it to REVISE: the conflicting unmerged
PP-1098 gate is not in Dependencies, the probe criterion cannot be reproduced
as written, the scope of the `cd` rule is undefined, and the "always inside
the repository" assumption reads against the drift evidence.

### Cross-Cutting Themes

- **Criteria with no matching requirement** (flagged by: scope, completeness,
  testability) — the ruff `target-version` and probe criteria check things no
  requirement asks for, and the probe lacks a reproducible recipe.
- **Unrecorded coupling to unmerged work** (flagged by: dependency, scope,
  clarity) — PP-1098 and the orchestration skills still assume a 3.9 floor but
  Dependencies says none.
- **The `cd` rule's scope** (flagged by: testability, clarity) — "before a
  script" has several readings.

### Findings

#### Major

- 🟡 **Dependency**: Conflicting unmerged PP-1098 gate not captured, and merge order undefined
  **Location**: Dependencies
  PP-1098 still plans a 3.9 floor; nothing records which merges first.
- 🟡 **Testability**: Probe criterion lacks the invocation, version and evidence needed to reproduce it
  **Location**: Acceptance Criteria
  The command, Claude Code version, pin and the observable (`permission_denials`) are missing.
- 🟡 **Testability**: The 'cd before a script' rule has no defined scope
  **Location**: Acceptance Criteria
  Same line, same block or anywhere earlier is unstated.
- 🟡 **Clarity**: Assumption that skills 'always' run inside the repository conflicts with the Context evidence
  **Location**: Assumptions
  The motivating probe drifted mid-session; the assumption seems to rule that out.

#### Minor

- 🔵 **Scope / Completeness**: Two acceptance criteria have no matching requirement
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: Open Questions section absent
  **Location**: Open Questions
- 🔵 **Completeness**: References are bare IDs and disagree with frontmatter
  **Location**: References
- 🔵 **Dependency**: Orchestration-skills stream not tracked; Claude Code matcher and mise PATH order not listed as external dependencies
  **Location**: Dependencies
- 🔵 **Testability**: The closing gate does not run the new tests, and the test command is not named
  **Location**: Acceptance Criteria
- 🔵 **Testability**: CLAUDE.md criterion checks less than its Requirement demands
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Summary allows shebang invocation, which the explore-pr tests forbid
  **Location**: Summary
- 🔵 **Clarity**: ruff target-version rule is relative in one place and absolute in the other
  **Location**: Requirements / Acceptance Criteria
- 🔵 **Clarity**: Probe criterion says 'a mise project'; 'shipped documents' misleads
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Scope**: The `python3` prefix test partly re-pins PP-1097's permission form
- 🔵 **Scope**: Reporting to the unmerged streams has no deliverable
- 🔵 **Completeness / Clarity**: Summary describes the target state as if already true
- 🔵 **Clarity**: Undefined referents ('the user', 'streams', 'line cap', 'floor')
- 🔵 **Testability**: target-version criterion is hardcoded and checked only once
- 🔵 **Dependency**: Node equivalent left as an untracked follow-up

### Strengths

- ✅ Concrete evidence: the `which -a python3` order and the 3.15.0/3.14.4 probe results.
- ✅ Requirements name exact files and sections.
- ✅ Explicit, reasoned out-of-scope list (Node, orchestration skills, PP-1098).
- ✅ AC3 is falsifiable: the tests must fail on a non-compliant document.
- ✅ Atomic task; kind fits the size.

### Recommended Changes

1. **Record PP-1098 and the orchestration skills in Dependencies with the merge order** (addresses: dependency findings)
2. **Give the probe criterion a full recipe and observable** (addresses: probe findings)
3. **Define the `cd` rule as "no line runs `cd`"** (addresses: cd scope findings)
4. **Split the assumption into started-outside (out) and drift (in scope)** (addresses: assumption finding)
5. **Name the test command; enumerate AC1's elements; phrase the target rule relative to the root `pyproject.toml`; add Open Questions; annotate References** (addresses: minor findings)

## Per-Lens Results

### Clarity

**Summary**: Short and specific; main issues are internal tensions (always-inside assumption vs drift evidence, shebang vs tests, relative vs absolute target rule) and loose terms.

### Completeness

**Summary**: Well populated; no Open Questions section, thin References, two criteria without requirements.

### Dependency

**Summary**: Dependencies says none while Context names PP-1098 and the orchestration skills as conflicting unmerged work; external tool couplings unlisted.

### Scope

**Summary**: Tightly bounded and atomic; two criteria re-check existing state; the `python3` prefix check partly serves PP-1097.

### Testability

**Summary**: Most criteria binary; probe criterion not reproducible, `cd` scope undefined, `mise run check` does not run the tests.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Dependency**: Conflicting unmerged PP-1098 gate — Resolved
- 🟡 **Testability**: Probe criterion not reproducible — Resolved
- 🟡 **Testability**: `cd` rule scope undefined — Resolved
- 🟡 **Clarity**: "Always inside the repository" vs drift evidence — Resolved
- 🔵 **Scope**: Criteria without requirements — Resolved after pass 2 (probe requirement added)
- 🔵 **Completeness**: Open Questions absent — Resolved
- 🔵 **Completeness**: References bare — Partially resolved (PP-1098 is not on `main`, so `relates_to` cannot name it)
- 🔵 **Testability / Clarity**: remaining minors — Resolved
- 🔵 **Scope**: Reporting to unmerged streams has no deliverable — Still present (reported to the coordinator outside the item)
- 🔵 **Dependency**: Node follow-up untracked — Still present (out of scope by decision)

### New Issues Introduced
- 🔵 **Dependency**: PP-1098 under "Blocks" though either order works — fixed ("Coordinates with")
- 🔵 **Testability**: `cd` rule undefined for prose — fixed (token rule written down)
- 🔵 **Testability**: Drift declared in scope but not exercised by a criterion
- 🔵 **Clarity**: `uv run` rejected yet used for tests — fixed (rejection scoped to invoking scripts)

### Assessment
All major findings resolved; the item is ready for implementation.
