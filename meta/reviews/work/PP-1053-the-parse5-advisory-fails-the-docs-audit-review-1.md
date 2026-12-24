---
type: "work-item-review"
id: "PP-1053-the-parse5-advisory-fails-the-docs-audit-review-1"
title: "Work Item Review: The parse5 advisory fails the docs audit"
date: "2026-12-22T00:28:08+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1053"
work_item_id: "PP-1053"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-22T00:33:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: The parse5 advisory fails the docs audit

**Verdict:** REVISE

A well-researched, tightly scoped bug: the reproduction is complete, the
locked dependency tree and advisory ranges are precise, and the rejected
`npm audit fix` remedy is recorded. The weaknesses sit where sections meet:
whether `@astrojs/markdown-remark` may move is left contradictory, the
lock-diff and rendering criteria rely on judgement words, and the audit
criteria can fail for reasons unrelated to parse5.

### Cross-Cutting Themes

- **Possible `@astrojs/markdown-remark` bump vs the lock-diff criterion**
  (flagged by: clarity, completeness, dependency, scope, testability) — the
  Open Question allows a direct-dependency move that the lock-diff criterion
  forbids, with no rule for which wins.
- **"Rendering as it does today" is unverifiable** (flagged by: clarity,
  testability) — only one page is checked, with no observable marker.

### Findings

#### Major

- 🟡 **Clarity**: Conflicting signals on whether @astrojs/markdown-remark may move
  **Location**: Context / Open Questions / Acceptance Criteria
  Context cites the latest markdown-remark's range rather than the locked
  7.3.1's, while the Open Question and lock-diff criterion disagree.
- 🟡 **Testability**: Gate criteria can fail for reasons unrelated to the fix
  **Location**: Acceptance Criteria
  AC1 says "no high or critical advisory" though picomatch is already
  ignored, and that ignore's review-by date (2027-01-03) is 12 days away.
- 🟡 **Testability**: Lock-diff minimality criterion depends on "strictly requires"
  **Location**: Acceptance Criteria
  No checkable allowed set; conflicts with the Open Question.
- 🟡 **Testability**: "Keep the docs site rendering as it does today" has no site-wide verification
  **Location**: Requirements
  A parse5 major move can change output silently without failing the build.

#### Minor

- 🔵 **Clarity**: The overrides fallback may not satisfy the audit criterion
  **Location**: Requirements / Technical Notes
- 🔵 **Clarity**: Ban on "npm update" clashes with a candidate fix that uses npm update
  **Location**: Requirements
- 🔵 **Clarity**: "Rendering as it does today" is a vague outcome
  **Location**: Requirements
- 🔵 **Completeness**: Open Question outcome not reflected in Acceptance Criteria
  **Location**: Open Questions
- 🔵 **Dependency**: A possible @astrojs/markdown-remark 7.4.0 bump is not recorded as a dependency
  **Location**: Open Questions
- 🔵 **Dependency**: A possible upstream rehype-expressive-code fix is not recorded
  **Location**: Assumptions
- 🔵 **Scope**: Possible @astrojs/markdown-remark bump conflicts with the strict lock-diff boundary
  **Location**: Open Questions
- 🔵 **Testability**: "Rendered by Expressive Code" has no observable marker
  **Location**: Acceptance Criteria
- 🔵 **Testability**: No criterion bounds the change to docs-site/package.json
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Completeness**: Rejected-remedy evidence not captured in reproducible form
  **Location**: Context
- 🔵 **Dependency**: External systems the bug depends on are not named
  **Location**: Dependencies
- 🔵 **Scope**: Full default-task criterion ties completion to unrelated lanes
  **Location**: Acceptance Criteria

### Strengths

- ✅ Complete bug reproduction: precondition, exact commands, actual output
  and an expected outcome that rules out passing by suppression.
- ✅ Precise dependency tree and advisory ranges, plus the upstream releases
  that already moved to parse5 8.
- ✅ The rejected `npm audit fix` remedy and its failure are recorded.
- ✅ Explicit exclusions (no ignore, no blanket fix) and a re-scope trigger.
- ✅ Most criteria are mechanical: exit codes, version listings, unchanged file.

### Recommended Changes

1. **Resolve the markdown-remark question from the lock** (addresses: the
   markdown-remark findings across all lenses) — state the locked 7.3.1's
   `hast-util-from-html ^2.0.3` range, close the Open Question, and make any
   move outside the allowed set a re-scope trigger.
2. **Make the lock-diff criterion a checkable allowed set** and bound the
   `package.json` diff (addresses: lock-diff minimality; package.json bound).
3. **Narrow the audit criterion to this advisory** and record the picomatch
   expiry and live advisory feed as separate, non-blocking dependencies
   (addresses: gate criteria fail for unrelated reasons; external systems).
4. **Replace "renders as today" with a main-vs-fix comparison** of pages and
   Expressive Code block counts, including the respond-to-pr page
   (addresses: rendering verification; Expressive Code marker; vague outcome).
5. **Clarify the overrides fallback and the scoped `npm update`**
   (addresses: overrides fallback; npm update ban).

## Per-Lens Results

### Clarity

**Summary**: Clear overall; the problems sit where sections meet
(markdown-remark range, overrides fallback, `npm update` wording).

**Findings**: 1 major (markdown-remark signals), 3 minor (overrides
fallback, `npm update` ban, vague rendering outcome).

### Completeness

**Summary**: Thoroughly complete bug item; every section has real content.

**Findings**: 1 minor (Open Question outcome not in the criteria),
1 suggestion (rejected-remedy evidence not kept).

### Dependency

**Summary**: Main coupling well mapped; conditional upstream couplings live
only in Open Questions and Assumptions.

**Findings**: 2 minor (markdown-remark bump, rehype-expressive-code
upstream fix), 1 suggestion (external advisory feed and upstreams).

### Scope

**Summary**: One coherent, atomic unit of work with explicit exclusions
and a re-scope trigger.

**Findings**: 1 minor (markdown-remark vs lock-diff boundary),
1 suggestion (bare `mise run` criterion ties completion to unrelated lanes).

### Testability

**Summary**: Well specified; weak spots are the lock-diff minimality wording,
the site-wide rendering requirement and audit criteria exposed to unrelated
advisories.

**Findings**: 3 major (gate criteria, lock-diff minimality, site-wide
rendering), 2 minor (Expressive Code marker, package.json bound).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-22

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: Conflicting signals on whether @astrojs/markdown-remark may move — Resolved
- 🟡 **Testability**: Gate criteria can fail for reasons unrelated to the fix — Partially resolved (audit criterion narrowed to this advisory; exit-0 qualification still open)
- 🟡 **Testability**: Lock-diff minimality criterion depends on "strictly requires" — Resolved
- 🟡 **Testability**: "Keep the docs site rendering as it does today" has no site-wide verification — Partially resolved (page and block counts only)
- 🔵 **Clarity**: The overrides fallback may not satisfy the audit criterion — Partially resolved
- 🔵 **Clarity**: Ban on "npm update" clashes with a candidate fix — Resolved
- 🔵 **Clarity**: "Rendering as it does today" is a vague outcome — Partially resolved
- 🔵 **Completeness**: Open Question outcome not reflected in Acceptance Criteria — Resolved
- 🔵 **Completeness**: Rejected-remedy evidence not captured — Resolved (recorded as not kept)
- 🔵 **Dependency**: markdown-remark bump not recorded — Resolved
- 🔵 **Dependency**: rehype-expressive-code upstream fix not recorded — Resolved (re-scope trigger)
- 🔵 **Dependency**: External systems not named — Resolved
- 🔵 **Scope**: markdown-remark vs lock-diff boundary — Resolved
- 🔵 **Testability**: Expressive Code marker — Resolved
- 🔵 **Testability**: package.json bound — Resolved

### New Issues Introduced
- 🟡 **Testability**: Page comparison counts blocks but cannot detect changed rendered content
- 🔵 **Testability**: Lock-file criterion lets the unaffected `entities@4.5.0` move
- 🔵 **Testability**: Criterion does not say which tree `npm ls` runs against
- 🔵 **Testability**: Fallback-ordering rule has no criterion
- 🔵 **Clarity**: Trigger for the override fallback is ambiguous
- 🔵 **Clarity**: "As they are on main" broader than the comparison
- 🔵 **Clarity**: Lock-file criterion does not say which `entities` copy may move
- 🔵 **Dependency**: Picomatch ignore expiry labelled "not blocking"
- 🔵 **Dependency**: Bare `mise run` criterion ties closure to every lane
- 🔵 **Scope**: Done depends on gates outside this item's scope

### Assessment
Completeness found nothing. One major finding remains (below the threshold
of two), so the item is acceptable. The remaining findings were addressed
anyway: a visible-text and code-block comparison, the lock path for
`entities`, which tree `npm ls` runs against, the fallback trigger, the
picomatch conditional blocker and merge order.

## Re-Review (Pass 3) — 2026-12-22

**Verdict:** COMMENT

Lenses re-run: clarity, dependency, scope, testability.

### Previously Identified Issues
- 🟡 **Testability**: Page comparison cannot detect changed content — Resolved
- 🔵 **Testability**: `entities@4.5.0` may move — Resolved
- 🔵 **Testability**: `npm ls` tree unspecified — Resolved
- 🔵 **Testability**: Fallback ordering unverifiable — Resolved
- 🔵 **Clarity**: Override fallback trigger ambiguous — Resolved
- 🔵 **Clarity**: "As on main" broader than the comparison — Resolved
- 🔵 **Clarity**: Which `entities` copy — Resolved
- 🔵 **Dependency**: Picomatch expiry labelled not blocking — Resolved
- 🔵 **Dependency**: Bare `mise run` ties closure to every lane — Partially resolved
- 🔵 **Scope**: Done depends on gates outside scope — Still present

### New Issues Introduced
- 🟡 **Clarity + Testability** (merged, same concern): The visible-text
  comparison does not say whether HTML entities are decoded, though the
  Requirements allow entity-encoding differences
- 🔵 **Clarity**: Outcome undefined when the override fallback also fails the audit
- 🔵 **Clarity**: Three terms for the bounding version ranges
- 🔵 **Clarity**: "hast" and Expressive Code not introduced (suggestion)
- 🔵 **Testability**: Comparison covers only `index.html`
- 🔵 **Testability**: Exit-0 criteria have no verdict for out-of-scope failures
- 🔵 **Dependency**: Picomatch re-check has no tracking work item
- 🔵 **Dependency**: Re-scope path does not say what it would depend on
- 🔵 **Scope**: Whole-site comparison is heavy for a transitive bump (suggestion)

### Assessment
After the merge, one major finding remains, so the verdict is COMMENT and
the item is ready. After this pass, the work item was edited to: decode
entities and drop script/style before comparing text; compare every
`*.html` file and each Expressive Code block's visible text; make "neither
shape clears the audit" a re-scope trigger; use one term for the ranges;
and add a criterion saying how unrelated audit or lane failures are judged.
Left open: no work item tracks the picomatch re-check (due 2027-01-03), the
interim unblock path if a re-scope trigger fires, and the cost of the
whole-site comparison.
