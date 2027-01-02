---
type: "plan-review"
id: "2026-12-16-PP-998-set-member-routes-and-view-review-1"
title: "Plan Review: Set Member Routes and View Implementation Plan"
date: "2026-12-16T01:28:33+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-16-PP-998-set-member-routes-and-view"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "compatibility", "security"]
review_number: 1
review_pass: 3
tags: ["visualiser", "frontend", "server", "router", "set-model"]
last_updated: "2026-12-16T01:40:06+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Set Member Routes and View Implementation Plan

**Verdict:** REVISE

The plan is well structured. Pure address logic stays behind the boundary guard, one lookup hook serves both callers, set-ness comes from declared data, and every phase is strict TDD with phases 1–3 truly independent. Four major findings tip it to REVISE: a `$` splat child likely also matches the bare document URL, which would break the `useChildMatches` hand-off; a member's `relPath` is cut from the root by string surgery instead of from the served `set.directory`; making `libraryLink` return a union reaches five untouched `<Link>` call sites; and the member lookup's pending and non-404 set outcomes have no failing test.

### Cross-Cutting Themes

- **Member path derivation** (flagged by: architecture, security, correctness): the suffix swap on the root's path has no stated failure mode and ignores the spec'd `set.directory`. Build `relPath` from `set.directory`, and fail closed on the absolute path.
- **Lookup outcome shape** (flagged by: code-quality, architecture, correctness): `listedEntry` has no consumer, contradicts the `useDocCluster` instruction, and the `found` shape churns between phases 2 and 4.
- **Boundary guard gaps** (flagged by: standards, architecture): the "exempt literal" does not exist, the `LibraryLinkTo` fallback would trip `/library/$type/$`, and new modules are missing from the set-agnostic list.
- **Hand-off idiom** (flagged by: correctness, architecture, standards): `useChildMatches` is a new idiom, is likely wrong under the installed router, and `LibraryDocumentRoute` breaks the routes/ naming.

### Tradeoff Analysis

- **Uniformity vs intent (resolver flag argument)**: code-quality suggests splitting `resolveLibraryDocument` in two, but the work item asks to extend PP-996's resolver. Keep the declaration parameter.

### Findings

#### Major

- 🟡 **Correctness**: The `$` splat child also matches the bare document URL, with an empty `_splat`
  **Location**: Phase 4, Section 4: Router
  The matcher prefers the wildcard frame on a tie, so `useChildMatches().length > 0` would be true on every document URL.
- 🟡 **Architecture**: Member relPath derived by string surgery on the root instead of from the served set directory
  **Location**: Implementation Approach: Member file details; Phase 4 §2
  The spec serves `set.directory` for exactly this purpose.
- 🟡 **Compatibility**: Union `LibraryLink` return type reaches every existing `<Link {...libraryLink(x)}>` call site
  **Location**: Phase 5, Section 1
  Five callers the plan does not touch would receive the union and could fail type inference.
- 🟡 **Test Coverage**: Pending-set and non-404 set-error outcomes have no failing test
  **Location**: Phase 4, Section 3
  A pending set treated as missing would flash not-found, and nothing guards it.

#### Minor

- 🔵 **Correctness**: A failed background refetch of `/api/types` or the set takes down an already-rendered page
  **Location**: Phase 2 §3
- 🔵 **Correctness / Code Quality / Architecture**: `listedEntry` has no consumer, contradicts the cluster input, and churns the `found` shape
  **Location**: Phase 4 §3, §5
- 🔵 **Security / Correctness**: The suffix replacement should fail closed when the root path does not end with its set-relative path, or is null
  **Location**: Phase 4 §2
- 🔵 **Code Quality**: Route-params-to-address parsing is duplicated in two places
  **Location**: Phase 2 §4, Phase 4 §5–6
- 🔵 **Code Quality**: `documentId` silently means the set id when `memberPath` is present
  **Location**: Phase 4 §3
- 🔵 **Code Quality**: `useLibraryDocument` takes on two dependent resolution flows in one hook
  **Location**: Phase 4 §3
- 🔵 **Code Quality**: LibraryDocView keeps growing without being split up
  **Location**: Phase 4 §5
- 🔵 **Architecture**: The new `useChildMatches` swap idiom diverges from the existing parent/child pattern
  **Location**: Phase 4 §4
- 🔵 **Architecture / Standards**: The `LibraryLinkTo` contingency, and the "exempt literal", conflict with how the boundary guard actually works
  **Location**: Phase 4 §4, Phase 5 §1
- 🔵 **Standards**: Prefix key `setsOfType` departs from the `*Prefix` naming
  **Location**: Phase 3 §2
- 🔵 **Standards**: The set-agnostic guard list misses the new route component and the document-being-read module
  **Location**: Phase 2 §5, Phase 4 §4
- 🔵 **Standards**: The Phase 1 red-step filter selects only one of the new tests
  **Location**: Phase 1 Success Criteria
- 🔵 **Test Coverage**: The test-only set type's root-filename not-found criterion is not exercised on that type
  **Location**: Phase 2 §3–4
- 🔵 **Test Coverage**: Set invalidation should be asserted by query state, not by the exact key passed
  **Location**: Phase 3 §3
- 🔵 **Test Coverage**: The inventory asset/unslotted e2e test passes trivially because the files do not exist
  **Location**: Phase 4 §7
- 🔵 **Test Coverage**: The server-side test-declared type does not admit `a/b/c/*.md`
  **Location**: Phase 1 §1
- 🔵 **Test Coverage**: No test for a trailing slash or empty splat
  **Location**: Phase 4 §4–5
- 🔵 **Test Coverage**: The null-declaration test needs a document that carries set fields
  **Location**: Phase 5 §1
- 🔵 **Compatibility**: The member URL round-trip test omits `%` and `?`
  **Location**: Phase 5 §1

#### Suggestions

- 🔵 **Compatibility**: Record the filename-title rule in the set-member API spec
- 🔵 **Code Quality**: The set declaration acts only as a flag in `resolveLibraryDocument`
- 🔵 **Code Quality**: The defaulted declaration in `libraryLink` silently produces wrong member links
- 🔵 **Standards**: The `LibraryDocumentRoute` name breaks the routes/ naming pattern
- 🔵 **Standards**: `SetMemberAddress` uses a new discriminant name, `names`
- 🔵 **Security**: Pin traversal-shaped member paths to not-found
- 🔵 **Test Coverage**: No knock-on step for other tests rendering the search panel or related items

### Strengths

- ✅ Functional core / imperative shell: the resolution, member-path lookup and link building are pure, and the hooks only compose queries.
- ✅ Set-ness is decided from `/api/types` alone, and the boundary guard is extended to enforce it.
- ✅ A single lookup hook stops the toast's view of the open document drifting from what the page renders.
- ✅ The lookup outcome is an explicit union, replacing the `entries.length > 0` heuristic.
- ✅ The Phase 1 title rule sits at the single point where titles are computed, with its member-only scope pinned by a negative test.
- ✅ The URL splat is matched by strict equality against server-listed members. Paths reaching fetches come from server data.
- ✅ Phases 1–3 touch disjoint files. No new server fields.
- ✅ The toast tests include negative cases checked after invalidations settle.

### Recommended Changes

1. **Hand off on a non-empty splat via `memberPathOf`, with a param-presence `LibraryDocLayout`** (addresses: splat matches bare URL, useChildMatches idiom, route naming, trailing slash)
2. **Build member `relPath` from `set.directory`. Fail closed on the absolute path** (addresses: string surgery, suffix fail-closed, null setRelativePath)
3. **Use overloads for `libraryLink`, plus an `isSetMemberLink` guard and a `LibraryLinkTo` component that names no route literal** (addresses: union return type, LibraryLinkTo contingency, defaulted declaration)
4. **Add the missing lookup tests: pending set, 500 set, refetch failure keeps data** (addresses: pending/non-404 coverage, background-refetch failure)
5. **Introduce `DocumentBeingRead` in Phase 2. Drop `listedEntry`. Make `LibraryAddress` a discriminated union read by one `useLibraryAddress` hook. Compose the lookup hook from steps** (addresses: listedEntry, shape churn, params duplication, documentId meaning, hook complexity)
6. **Fix the guard instructions and list, rename `setPrefix`, fix the Phase 1 filters, add the spec line, and strengthen the fixtures and tests** (addresses: the remaining minors and suggestions)

## Per-Lens Results

### Architecture

**Summary**: Sound structure. The main weakness is the member relPath derivation by string surgery when the spec serves `set.directory`. Smaller issues: lookup-shape churn, the new route-swap idiom, and a guard-colliding contingency.

**Findings**: major – relPath via string surgery (high); minor – nullable listedEntry / shape churn; minor – useChildMatches idiom; minor – LibraryLinkTo contingency trips the guard.

### Code Quality

**Summary**: Simple and well named. The risks are an unused field, duplicated param parsing, an overloaded `documentId`, and growing hook and view complexity.

**Findings**: minor ×5 (listedEntry unused; params parsed twice; documentId meaning; lookup hook complexity; LibraryDocView growth); suggestion ×2 (flag-argument resolver; defaulted declaration in libraryLink).

### Test Coverage

**Summary**: Strict TDD with most criteria mapped. The gaps are the pending/non-404 set outcomes, the test-only root-filename case, weak invalidation assertions, and fixtures that make e2e tests pass trivially.

**Findings**: major – pending/non-404 set outcomes untested; minor ×6 (test-only root filename; state-based invalidation; trivial inventory e2e; NOTEBOOKS shape depth; trailing slash; null-declaration guard); suggestion – knock-on declareNoSets.

### Correctness

**Summary**: The resolution model checks out (root id == setId; the suffix derivation is sound). One central router claim is very likely wrong: the splat child matches the parent URL with an empty `_splat`.

**Findings**: major – empty splat matches the bare document URL; minor – background refetch failure becomes unreadable; minor – conflicting cluster inputs; minor – nullable setRelativePath in the suffix swap.

### Standards

**Summary**: Follows conventions; the task names and filters exist. The gaps: prefix key naming, the guard instructions, the guard list, and the Phase 1 filter.

**Findings**: minor ×4 (setsOfType naming; nonexistent exempt literal / LibraryLinkTo; guard list gaps; Phase 1 filter); suggestion ×2 (route component name; `names` discriminant).

### Compatibility

**Summary**: Wire contracts respected. The risks are the union return type at existing call sites, round-trip encoding cases, and an unrecorded title rule.

**Findings**: major – union return type reaches seven sites; minor – `%`/`?` round-trip; suggestion – record the title rule in the spec.

### Security

**Summary**: Little new attack surface. The splat is equality-matched, and derived paths come from server data behind layered server checks.

**Findings**: minor – suffix replacement should fail closed; suggestion – pin traversal-shaped paths to not-found.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-16

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness**: The `$` splat child matches the bare document URL — Resolved (`memberPathOf` and a param-presence `LibraryDocLayout`)
- 🟡 **Architecture**: Member relPath built by string surgery — Resolved (`set.directory` + `setRelativePath`)
- 🟡 **Compatibility**: Union `LibraryLink` reaches existing call sites — Resolved (overloads, `isSetMemberLink`, `LibraryLinkTo`)
- 🟡 **Test Coverage**: Pending and non-404 set outcomes untested — Resolved
- 🔵 All pass-1 minors and suggestions — Resolved, apart from the resolver flag argument, which was kept by decision (the work item says to extend PP-996's resolver)

### New Issues Introduced

- 🔵 **Architecture / Code Quality / Correctness**: The `type`/`documentId` props overlay does not fit the union address, and `undefined` drops the raw type the alerts need
- 🔵 **Architecture**: A display-only derivation (the absolute path) decides whether a member renders
- 🔵 **Code Quality**: The lookup steps and the combiner have no defined interfaces
- 🔵 **Code Quality**: The set-agnostic list is an opt-in list that grows per module
- 🔵 **Correctness / Test Coverage**: The empty-splat match raises the DEV breadcrumb warning on every document page
- 🔵 **Correctness**: `NotFoundSurface` input is unspecified for a member
- 🔵 **Standards**: `LibraryLinkTo.tsx` is placed in `src/api/`
- 🔵 **Standards**: The red-step Vitest filters miss many new tests
- 🔵 **Standards**: Listing the address module as set-agnostic risks applying the route-literal rule to it
- 🔵 **Standards**: Discriminant values contain spaces
- 🔵 **Test Coverage**: No test for a failed set refetch, the listed size line, the fail-closed hook branches, or a `manifest`-id root at the hook and view level

### Assessment

No critical or major findings remain. Every new minor was then addressed in the plan: an `address` prop plus a `LibraryAddressReading`; a nullable member `path`; step and `combineLookup` signatures; a table-driven guard test, with the address module kept off the set-agnostic list; a Breadcrumbs DEV check for a crumbless `withCrumb`; `NotFoundSurface` given the member path; `LibraryLinkTo` moved to `src/components/`; filter instructions built from the exact test names; kebab-case discriminants; and the extra tests.

## Re-Review (Pass 3) — 2026-12-16

Lenses re-run: architecture, code-quality, test-coverage, correctness, standards (security and compatibility were clean at pass 2).

**Verdict:** COMMENT

### Previously Identified Issues

- 🔵 Every pass-2 finding — Resolved, except the printed red-step regexes (Standards), which were Partially resolved

### New Issues Introduced

- 🔵 **Code Quality**: `LibraryDocLayout` parses params outside `useLibraryAddress`
- 🔵 **Code Quality**: How the listed step reads a set-member address was unspecified
- 🔵 **Code Quality / Correctness**: The set-member step's gating was split between its caller and `combineLookup`, and `not-addressed` had no rule
- 🔵 **Architecture / Correctness**: `useDocCluster` and `formatBytes` do not accept `DocumentBeingRead`'s nullable fields, and Phase 2 would not type-check
- 🔵 **Architecture**: Copy path was gated on an absolute path it never uses
- 🔵 **Correctness**: The Breadcrumbs key-presence check hides a resolver that returns `undefined`
- 🔵 **Correctness**: A member path cannot produce a not-found suggestion, and the surface names the member when the set is unknown
- 🔵 **Test Coverage**: No view tests for the member header actions or for the reading-driven alerts
- 🔵 **Standards**: The printed filter regexes contradict the "built from exact names" instruction

### Assessment

The plan is ready to implement. All pass-3 minors were then fixed in the plan: `LibraryDocLayout` reads `useLibraryAddress`; `listedDocumentIdOf` and a pure `setToRead` gate the set step; `not-addressed` reads as `resolving`; `DocumentFileDetails` and the `useDocCluster` signature move to Phase 2, so Phase 2 type-checks; only Open in editor is gated on the path; the DEV check warns for a non-string crumb; `NotFoundSurface` names the set id for an unknown set, and the member path with suggestions off for an unknown member; header-action view tests were added; the unreachable unknown-type and missing-id alerts are removed, with `useLibraryAddress` back to `LibraryAddress | undefined`; and the printed regexes are replaced by the instruction alone.
