---
type: "work-item-review"
id: "PP-1097-local-skills-script-commands-missing-from-their-allowed-review-1"
title: "Work Item Review: Local Skills' Script Commands Missing From Their allowed-tools"
date: "2026-12-28T22:48:12+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1097"
work_item_id: "PP-1097"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-28T22:58:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Local Skills' Script Commands Missing From Their allowed-tools

**Verdict:** REVISE

The item is a coherent, well-evidenced bug with a full reproduction and an inventory of affected skills and command forms. It falls short on verification: the coverage criterion is judged by hand with no stated matching rule, the probes leave the `node` and diagram-kit forms unexercised, and the placeholder notation hides which literal path form each body uses. The scope edges around lint coverage and the cross-query grant limit are also unstated.

### Cross-Cutting Themes

- **Lint coverage of `.claude/skills/` unstated** (flagged by: completeness, scope, dependency, clarity, testability) — the item notes PP-129 covers only `skills/` but never says whether extending it is in scope.
- **Claude Code version not pinned** (flagged by: completeness, dependency, testability) — matcher behaviour has shifted between releases; the probed version is not recorded.
- **Probe coverage too thin** (flagged by: testability) — one form per skill leaves `node` rules and diagram-kit's quoted `node --test` form unverified.

### Findings

#### Major

- 🟡 **Testability**: Coverage criterion can only be checked by hand, with no stated matching rule
  **Location**: Acceptance Criteria
  AC1 needs an enumerated command-form-to-rule checklist.
- 🟡 **Testability**: No runtime check for diagram-kit's forms, including the unprobed quoted `node --test` form
  **Location**: Acceptance Criteria
  Add a diagram-kit probe.
- 🟡 **Testability**: explore-pr probe does not say which of its command forms it must exercise
  **Location**: Acceptance Criteria
  Require one `python3` and one `node` form.
- 🟡 **Clarity**: Mixed placeholder notation obscures the exact path form each body uses
  **Location**: Requirements
  Say what `{skill dir}` and `{kit}` stand for.
- 🟡 **Dependency**: Cross-query grant limit is deferred to PP-916, which does not cover local skill scripts
  **Location**: Assumptions
  PP-916 covers only `accelerator` commands.

#### Minor

- 🔵 **Completeness/Dependency/Testability**: Claude Code version not recorded
  **Location**: Requirements
- 🔵 **Completeness/Scope/Dependency**: Lint coverage of local skills neither in nor out of scope
  **Location**: Context
- 🔵 **Testability**: Changed-invocation criterion rests on judgement instead of a closed list
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: `profile_review.js` forms ambiguous
  **Location**: Requirements
- 🔵 **Clarity**: "Refused" conflates headless denial with interactive prompting
  **Location**: Summary
- 🔵 **Clarity**: Unclear whether `draw-diagram` is among the 22 notation skills
  **Location**: Requirements
- 🔵 **Clarity**: AC1 does not say whether subagent brief commands count
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Completeness**: Open Questions is an empty heading
- 🔵 **Completeness**: References give bare IDs
- 🔵 **Scope**: Body rewrites fix a second defect; name it in the Summary
- 🔵 **Scope**: Subagent brief carve-out loosely bounded
- 🔵 **Dependency**: Upstream subagent-inheritance issues not cited
- 🔵 **Clarity**: Undefined terms (`permission_denials`, marker, auto mode)
- 🔵 **Testability**: Say how probes derive from the real skills

### Strengths

- ✅ Complete bug reproduction with trigger, mode, observed failure and expected result.
- ✅ Closed inventory of affected skills with exact command forms, and the skills that are unaffected.
- ✅ Context states the matching rule the fix depends on, with probe evidence.
- ✅ Scope boundaries for cross-query grants and subagent inheritance are explicit.
- ✅ Technical Notes justify each body change.

### Recommended Changes

1. **Enumerate command forms and their rules in AC1; close the AC3 list** (addresses: coverage criterion, changed-invocation criterion)
2. **Widen AC4 to one probe per interpreter and path form, plus a diagram-kit probe** (addresses: probe coverage findings)
3. **Define `{skill dir}` and `{kit}`; split `profile_review.js` forms; exclude `draw-diagram` explicitly** (addresses: clarity findings)
4. **State lint coverage of `.claude/skills/` out of scope, record the Claude Code version, and record that the cross-query limit for local scripts is untracked** (addresses: lint, version, PP-916 findings)

## Per-Lens Results

### Clarity

**Summary**: Mostly clear; the main risk is mixed placeholder notation where exact path form matters.

**Findings**: one major (placeholder notation), four minor (`profile_review.js` forms, refused vs prompted, `draw-diagram`, brief commands in AC1), two suggestions (lint paragraph purpose, undefined terms).

### Completeness

**Summary**: Well populated bug report; small gaps in environment, Open Questions and lint scope.

**Findings**: two minor (version, lint scope), two suggestions (empty Open Questions, bare references).

### Dependency

**Summary**: Self-contained; the cross-query limit is handed to PP-916, which does not cover local scripts.

**Findings**: one major (PP-916 coverage), two minor (version, lint follow-up), one suggestion (upstream issues).

### Scope

**Summary**: One coherent bug fix; lint boundary and body-rewrite edges need stating.

**Findings**: one minor (lint boundary), two suggestions (body rewrites, brief carve-out).

### Testability

**Summary**: Strong reproduction; verification criteria are judgement-based and probes too thin.

**Findings**: three major (AC1 matching rule, diagram-kit probe, explore-pr forms), two minor (AC3 closed list, version), one suggestion (probe derivation).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-28T22:56:53+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Coverage criterion by hand with no matching rule — Resolved (rule table)
- 🟡 **Testability**: No runtime check for diagram-kit — Resolved (third probe)
- 🟡 **Testability**: explore-pr probe forms unspecified — Resolved
- 🟡 **Clarity**: Mixed placeholder notation — Resolved
- 🟡 **Dependency**: Cross-query limit for local scripts — Still present (now stated as untracked)
- 🔵 **Completeness/Dependency/Testability**: Version not recorded — Resolved

### New Issues Introduced
- 🟡 **Clarity/Testability**: Conditional `node --test` branch contradicts the fixed table and the "exactly three" wording
- 🟡 **Testability**: Where markers are observed is unspecified (the model's reply can echo or omit them)
- 🔵 **Completeness/Scope**: `tests-pass-brief.md` correction absent from the corrections table
- 🔵 **Clarity**: Unbalanced quote in the `node --test` rule unexplained
- 🔵 **Testability**: Probe bodies not tied to the real command forms; body sweep has no procedure

### Assessment
Four major findings remain. The `node --test` contingency is settled by running its probe; markers move to a file the scripts write.

## Re-Review (Pass 3) — 2026-12-28T22:58:43+00:00

**Verdict:** COMMENT

Lenses re-run: clarity, dependency, testability (the lenses with major findings in pass 2).

### Previously Identified Issues
- 🟡 **Clarity/Testability**: Conditional `node --test` branch — Resolved (probe run; the open-quoted rule matches)
- 🟡 **Testability**: Marker observation point — Resolved (markers written to a file)
- 🟡 **Dependency**: Cross-query limit for local scripts — Resolved as a recorded untracked dependency
- 🔵 **Completeness/Scope**: `tests-pass-brief.md` row — Resolved
- 🔵 **Clarity**: Unbalanced quote unexplained — Resolved

### New Issues Introduced
- 🟡 **Testability**: No criterion confirms the corrections table lists every broken form — addressed after this pass with a search criterion for cwd-relative and interpreter-less script paths
- 🔵 **Clarity**: "turn" and "query" used interchangeably — addressed in the Summary and Expected line
- 🔵 **Clarity**: Summary said "bodies" though one correction is a brief — addressed
- 🔵 **Dependency**: `draw-*` rules coupled to `diagram-kit`'s sibling layout; no follow-up item for the cross-query gap
- 🔵 **Testability**: probe token-definition line, run count, and `node --test` marker unspecified

### Assessment
One major finding at most remains, below the revise threshold, and it was addressed. The item is ready for implementation.
