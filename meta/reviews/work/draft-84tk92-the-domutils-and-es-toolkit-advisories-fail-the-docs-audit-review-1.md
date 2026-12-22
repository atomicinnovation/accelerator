---
type: "work-item-review"
id: "draft-84tk92-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit-review-1"
title: "Work Item Review: The domutils and es-toolkit advisories fail the docs audit"
date: "2026-12-22T21:21:07+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:draft-84tk92"
work_item_id: "draft-84tk92"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-22T21:29:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: The domutils and es-toolkit advisories fail the docs audit

**Verdict:** REVISE

A well-researched, tightly bounded bug. The reproduction is complete, the
locked dependency chains and advisory ranges are exact, and the item says
why `es-toolkit` can be fixed lock-only while `domutils` needs an override.
The weaknesses lie in the fallback path and the verification detail. The
`package.json` and lock criteria do not fit the shape the `css-select`
fallback needs. "Pinned" names two different npm versions. The page
comparison strips the SVG markup where an svgo or mermaid regression would
show, so it cannot answer the item's own open question.

### Cross-Cutting Themes

- **The css-select fallback does not fit the criteria** (flagged by:
  clarity, testability) — the fallback rewrites the existing `svgo`
  override rather than adding an entry, and changes `css-select` itself,
  so a correct fallback fails the `package.json` and lock-diff criteria as
  written.
- **The comparison script's source is missing** (flagged by: completeness,
  dependency) — the item points to PP-1053's plan for `compare_sites.py`,
  but the script was never committed; its source is in PP-1053's research
  document.
- **The re-scope path does not separate the two halves** (flagged by:
  scope, clarity) — "either move" covers `es-toolkit`, which the
  `css-select` fallback cannot cure, and the item does not say whether the
  `es-toolkit` half may land alone.

### Findings

#### Critical

None.

#### Major

- 🟡 **Testability**: The page comparison cannot detect svgo or mermaid
  regressions and can always pass
  **Location**: Acceptance Criteria
  Every tag is replaced by a space, so SVG markup is ignored, and any
  other difference passes once listed.
- 🟡 **Testability + Clarity**: The package.json criterion cannot pass on
  the permitted css-select fallback
  **Location**: Acceptance Criteria
  The fallback rewrites the flat `svgo` override into its nested form,
  which is not "adding a single entry".
- 🟡 **Clarity**: "Pinned" refers to two different npm versions
  **Location**: Requirements
  The lock is written with npm 11.21.3, but `npm ci` runs with the npm
  10.9.9 bundled with the mise-pinned Node.

#### Minor

- 🔵 **Testability + Clarity**: The lock-diff criterion is looser than the
  requirement and omits `css-select` under the fallback
  **Location**: Acceptance Criteria
  It accepts any entry "reached only through `domutils`" rather than
  naming the expected nested entries, and does not say which tree
  `npm ls` runs in for removed entries.
- 🔵 **Testability**: The npm ls checks do not require a clean tree
  **Location**: Acceptance Criteria
  `invalid` or `missing` entries are not ruled out.
- 🔵 **Testability**: The baseline for the build comparison is not fixed
  **Location**: Acceptance Criteria
- 🔵 **Scope + Clarity**: The re-scope trigger does not separate the two
  halves
  **Location**: Assumptions
- 🔵 **Clarity**: "Unchanged from main" conflicts with the criterion that
  allows listed differences
  **Location**: Requirements
- 🔵 **Completeness + Dependency**: The source of the page-comparison
  script is not referenced
  **Location**: References, Technical Notes
- 🔵 **Dependency**: Follow-up for open Dependabot and blocked pull
  requests is not captured
  **Location**: Dependencies
- 🔵 **Dependency**: Ordering relative to the draft PP-1055 is not stated
  **Location**: Dependencies
- 🔵 **Dependency**: No follow-up to remove the `domutils` override once
  upstream moves
  **Location**: Requirements

#### Suggestions

- 🔵 **Completeness**: Blocked PP-1027 missing from `relates_to`
  **Location**: Frontmatter: relates_to
- 🔵 **Dependency**: The Node engine floor of `domutils` 4 is not tied to
  the pinned toolchain
  **Location**: Context
- 🔵 **Clarity**: "Expressive Code blocks" is defined only by reference
  **Location**: Acceptance Criteria

### Strengths

- ✅ The reproduction is complete: a named revision, exact commands, the
  actual error text and an expected outcome that rules out passing by
  suppression.
- ✅ The dependency chains and declared ranges at each level show why
  `es-toolkit` is lock-only and `domutils` needs an override.
- ✅ Bundling the two advisories is justified: neither fix alone makes the
  gate pass.
- ✅ The exclusions, the conditional fallback and the re-scope triggers stop
  the fix from widening; the moderate advisories are out of scope on
  purpose.
- ✅ Most criteria are command-level checks with binary outcomes, and the
  visible-text normalisation is spelled out.
- ✅ Dependencies name the published patched releases, the blocked lanes
  and pull requests, the live advisory feed and a merge order.

### Recommended Changes

1. **Give each path its own `package.json` and lock-diff expectation**
   (addresses: package.json criterion, lock-diff criterion) — preferred:
   one added `domutils` override and the named nested entries; fallback:
   the `svgo` override rewritten to the exact nested form, with
   `css-select` allowed.
2. **Make the SVG output a strict check** (addresses: page comparison) —
   `*.svg` files and inline `<svg>` byte-identical after hash
   normalisation, except for nondeterminism also seen between two builds
   of `main`; fix the baseline revision.
3. **Use "pinned" for one npm only** (addresses: pinned npm) — the lock
   is written with the explicitly versioned npm 11.21.3, and `npm ci` is
   checked with the mise-pinned Node 22.23.4 and npm 10.9.9.
4. **Split the re-scope triggers by package** (addresses: re-scope
   trigger) and let `es-toolkit` land alone.
5. **Capture the downstream and upstream couplings** (addresses: the
   dependency findings, the references gap) — rebasing or recreating pull
   requests, PP-1055 ordering, override removal, the Node floor, the
   research document, and PP-1027 in `relates_to`.

## Per-Lens Results

### Clarity

**Summary**: Precise and consistent across sections. The problems are in
the fallback and tooling details: "pinned" names two npm versions, the
criteria do not match the fallback's shape, and "either move" is
ambiguous.

**Findings**: major — "pinned" means two npm versions (Requirements);
major — the package.json criterion contradicts the fallback shape
(Acceptance Criteria); minor — the lock allow-list omits `css-select`
under the fallback; minor — "either move" is ambiguous (Assumptions);
minor — "unchanged from main" conflicts with listed differences
(Requirements); suggestion — "Expressive Code blocks" is defined only by
reference.

### Completeness

**Summary**: Complete for a bug. It has a full reproduction, rich context,
populated Dependencies, Assumptions and Technical Notes. Two small gaps
remain.

**Findings**: minor — the source of the page-comparison script is not
referenced (References); suggestion — PP-1027 is missing from
`relates_to`.

### Dependency

**Summary**: A thorough Dependencies section. The gaps are second-order:
downstream pull requests, PP-1055 ordering, removing the override, the
Node floor, and the uncommitted script.

**Findings**: minor — follow-up for Dependabot and blocked pull requests;
minor — ordering relative to PP-1055; minor — no override-removal
follow-up; suggestion — Node engine floor; suggestion — the comparison
script is uncommitted.

### Scope

**Summary**: One well-bounded unit of work. The bundling is justified and
the exclusions are explicit.

**Findings**: minor — the re-scope trigger does not say what happens to
the ready `es-toolkit` fix (Assumptions).

### Testability

**Summary**: Unusually testable, with command-level criteria. Three gaps:
the comparison blind to SVG, the fallback-incompatible `package.json`
criterion, and a loose lock-diff criterion.

**Findings**: major — the page comparison cannot detect svgo or mermaid
regressions; major — the package.json criterion cannot pass on the
fallback; minor — the lock-diff criterion is looser than the requirement;
minor — npm ls does not require a clean tree; minor — the baseline is not
fixed.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-22

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability**: Page comparison blind to SVG — Resolved (SVG files
  and inline `<svg>` must now be byte-identical, with a fixed baseline)
- 🟡 **Testability + Clarity**: package.json criterion fails on the
  fallback — Resolved (each path has its own exact expected diff)
- 🟡 **Clarity**: "Pinned" names two npm versions — Resolved
- 🔵 **Testability + Clarity**: Lock-diff criterion loose, omits
  `css-select` — Resolved
- 🔵 **Testability**: npm ls does not require a clean tree — Resolved
- 🔵 **Testability**: Baseline not fixed — Resolved
- 🔵 **Scope + Clarity**: Re-scope trigger does not separate the halves —
  Partially resolved (split by package, but the new partial-landing path
  has no criteria)
- 🔵 **Clarity**: "Unchanged from main" conflicts with listed differences
  — Partially resolved (Requirements and criterion still differ on SVG)
- 🔵 **Completeness + Dependency**: Comparison script source not
  referenced — Resolved
- 🔵 **Dependency**: Dependabot and blocked pull requests, PP-1055
  ordering, override removal — Resolved; override-removal follow-up
  still has no tracking trigger
- 🔵 **Completeness / Dependency / Clarity** suggestions (PP-1027 in
  `relates_to`, Node floor, Expressive Code definition) — Resolved

### New Issues Introduced

- 🟡 **Testability**: The build may never exercise svgo's `css-select`
  path, so identical output does not show the override is safe.
- 🟡 **Testability**: The partial-landing path (land `es-toolkit` alone)
  has no criteria that could pass, because the gate stays red.
- 🔵 **Scope / Dependency**: The partial landing leaves Blocks and the
  item's status unclear.
- 🔵 **Testability**: "Every other difference is listed" can always pass.
- 🔵 **Dependency**: A Dependabot `es-toolkit` security pull request is
  not anticipated.
- 🔵 **Clarity**: The PP-1055 exception is not reflected in the
  Requirements or criteria; "nested under it" has two referents; the
  fallback's "moves domhandler" conflicts with the top-level-unchanged
  criterion; the Drafting Notes state the svgo premise as fact.
- 🔵 **Testability**: The expected lock shape for the fallback is not
  stated.
- 🔵 **Completeness** (suggestion): the reproduction sits inside the
  Requirements.

### Assessment

Two new major findings keep this at REVISE. Fixes applied: an svgo
`optimize()` check on an SVG with a `<style>` block in both trees; two
`main` builds as a nondeterminism control, with other differences
excused only if the `main` builds share them or a release note explains
them; the partial landing dropped (a `domutils` failure re-scopes the
whole item); the PP-1055 exception carried into the Requirements and the
`npm ci` criterion; explicit lock locations for both paths; the svgo
premise worded as an assumption throughout; a Dependabot `es-toolkit`
rule and an override-removal trigger. The reproduction stays in the
Requirements, as in PP-1053.

## Re-Review (Pass 3) — 2026-12-22

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability**: The build may not exercise svgo's `css-select` path
  — Resolved (svgo `optimize()` check in both trees); its strength is
  refined below
- 🟡 **Testability**: The partial landing has no criteria — Resolved (the
  partial landing is dropped; a `domutils` failure re-scopes the whole
  item)
- 🔵 **Scope / Dependency**: Blocks and status under a split — Resolved
- 🔵 **Testability**: "Every other difference is listed" — Resolved
  (two `main` builds as a control, or a named release-note entry)
- 🔵 **Dependency**: Dependabot `es-toolkit` security pull request —
  Resolved
- 🔵 **Clarity**: The PP-1055 exception, "nested under it", the svgo
  premise stated as fact — Resolved; "moves domhandler" — superseded by
  the fallback lock-shape finding below
- 🔵 **Testability**: The fallback lock shape — Superseded (see below)
- 🔵 **Completeness** (suggestion): the reproduction sits inside the
  Requirements — Still present (kept, as in PP-1053)

### New Issues Introduced

- 🟡 **Clarity**: The sections define inconsistently which checks count as
  the `domutils` override failing.
- 🟡 **Clarity**: The fallback lock shape is described in conflicting
  ways ("nested under svgo, top-level left in place" against "no other
  dependents") and clashes with "no domutils 3.x".
- 🔵 **Clarity + Testability**: No way to attribute a combined failure to
  one change.
- 🔵 **Testability**: The svgo check could pass trivially if no selector
  matches.
- 🔵 **Clarity**: The command that writes the lock for the override is
  not named; it is unclear when "PP-1055 has landed" is judged.
- 🔵 **Scope**: The fallback is specified almost as a second solution; the
  post-merge duties sit outside the acceptance boundary.
- 🔵 **Dependency**: The override-removal follow-up is not yet tracked;
  its trigger names only svgo.
- 🔵 Suggestions: `npm ci` byte-identical cannot fail; the release-note
  excuse is open-ended; `main@origin` is jj notation; PP-1027 appears only
  in `relates_to`.

### Assessment

Pass 3 still meets the REVISE threshold (two major clarity findings), so
the review stopped here at the pass limit and the item stays `draft`.
After pass 3 the two major findings and the related minor findings were
fixed, but these fixes have not been re-reviewed:
- one definition of the override "failing" (the build, the svgo check or
  the page comparison), with attribution by re-running each change on its
  own;
- the fallback described once, replacing the `domutils` override and
  bounded by the lock-diff criterion rather than a predicted shape;
- exact lock-writing commands;
- the PP-1055 condition judged when the lock is written, with a rewrite
  if PP-1055 lands before merge;
- svgo-check selectors that each match exactly one element, so styles
  are inlined.

A further pass should confirm these fixes before the item moves to
`ready`.

## Re-Review (Pass 4) — 2026-12-22

**Verdict:** COMMENT

All five lenses were re-run on the item as it stood after the post-pass-3
fixes, with attention on consistency across sections.

### Previously Identified Issues

- 🟡 **Clarity**: Inconsistent definition of the `domutils` override
  failing — Resolved (one definition, which pass 4 refined below)
- 🟡 **Clarity**: Conflicting fallback lock shape — Resolved (the fallback
  is described once and bounded by the lock-diff criterion)
- 🔵 **Clarity + Testability**: No attribution of a combined failure —
  Resolved
- 🔵 **Testability**: The svgo check could pass trivially — Partially
  resolved (its control was made observable in pass 4, below)
- 🔵 **Clarity**: The lock-writing command and the timing of the PP-1055
  check — Resolved
- 🔵 **Dependency**: The override-removal follow-up — Resolved (created
  at the end of implementation; trigger refined below)
- 🔵 **Completeness** (suggestion): the reproduction sits inside the
  Requirements — Still present (kept deliberately)

### New Issues Introduced

No critical or major findings. Thirteen findings remain after merging
duplicates: eight minor and five suggestions.

- 🔵 **Clarity + Completeness**: The "override fails" rule left out a
  lock-diff or `npm ls` violation, so it was unclear whether that leads to
  the fallback or a re-scope.
- 🔵 **Clarity + Scope**: Attribution did not say that a failure caused by
  `es-toolkit` alone, or seen only with both changes together, is not an
  override failure, and no stop rule covered the combined-only case.
- 🔵 **Clarity**: A test SVG whose `main` control fails would count as an
  override failure.
- 🔵 **Clarity**: The Requirements bounded the fallback's lock changes
  more narrowly than the lock-diff criterion does.
- 🔵 **Testability**: The svgo control "differs because styles were
  inlined" was not observable, since minification alone changes the
  output.
- 🔵 **Scope + Completeness**: The re-run duties after a PP-1055 rebase
  differed between Requirements, Dependencies and the page comparison,
  and Technical Notes hard-coded npm 11.21.3.
- 🔵 **Dependency**: The merge order conflicted with PP-1055 landing
  first.
- 🔵 **Dependency**: The PP-1055 condition covered its npm but not a
  possible Node pin change.
- 🔵 Suggestions: the override-removal trigger relied on a Dependabot
  notice that will not come for a transitive `svgo`, and the follow-up
  item's creation was not recorded anywhere; the post-merge duties on
  other pull requests were not marked as outside the definition of done;
  "the pinned npm" was ambiguous; nothing said how to find out whether the
  build runs svgo.

### Assessment

Pass 4 is below the REVISE threshold. All thirteen findings were then
fixed with minimal edits. The override now fails on any of the build, the
svgo check, the page comparison, the lock-diff criterion or an `npm ls`
violation, with that change applied on its own. A failure from
`es-toolkit` alone, or one seen only with both changes together, is a
re-scope. A failed svgo control means the SVG must be fixed. The fallback
bound now matches the criterion, and the fallback cures the failure when
the same checks pass. The svgo control is now observable: each target is
inlined, and no selector is left in a `<style>` element. A PP-1055 rebase
re-runs every criterion with the Node and npm it pins. PP-1055 is the
exception to the merge order. The follow-up item is created at the end of
implementation, with its ID recorded in the pull request description, and
it is triggered by a periodic `npm view svgo dependencies` check. The
post-merge duties are marked as outside the definition of done. The npm
naming is consistent, and Technical Notes say how to detect whether the
build uses svgo. The work item moves to `ready`.
