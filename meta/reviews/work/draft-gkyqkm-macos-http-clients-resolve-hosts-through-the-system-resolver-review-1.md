---
type: "work-item-review"
id: "draft-gkyqkm-macos-http-clients-resolve-hosts-through-the-system-resolver-review-1"
title: "Work Item Review: macOS HTTP Clients Resolve Hosts Through the System Resolver"
date: "2026-12-28T00:10:00+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-860"
target: "work-item:PP-1084"
work_item_id: "PP-1084"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-28T01:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: macOS HTTP Clients Resolve Hosts Through the System Resolver

**Verdict:** REVISE

The item is well grounded: every affected client is enumerated with its
builder, the web page fetcher exception is consistent throughout, and the
probe evidence reproduces the defect. It needs revision because its two
core criteria rest on an unresolved way of observing the resolver, the
timeout requirement is both unverified and worded as if the lookup itself
were bounded, the non-macOS criterion does not reach the musl builds it is
meant to protect, and nothing ties its release to PP-1081, the change that
introduces the regression.

### Cross-Cutting Themes

- **What "bounded" means** (flagged by: clarity, testability) — the
  timeout requirement reads as bounding the system lookup, which the
  Assumptions and Technical Notes say cannot be done, and no criterion
  checks the caller-facing bound.
- **Release coupling with PP-1081** (flagged by: dependency, scope,
  clarity) — PP-1081 introduces the regression; the item neither orders
  itself against PP-1081's release nor says which hickory version the
  reproduction evidence must be captured on.
- **Requirements without criteria** (flagged by: completeness,
  testability) — the single-idiom rule and the timeout requirement have no
  acceptance criterion.
- **Linux coverage** (flagged by: testability, clarity) — "Linux build"
  versus the musl builds the requirement names.

### Findings

#### Major

- 🟡 **Testability**: Core criteria rest on an unresolved way of observing the resolver
  **Location**: Acceptance Criteria
  A domain-type check would pass even if a builder never applied it; a
  behavioural test needs an unspecified mechanism on the macOS runner.
- 🟡 **Testability**: Timeout-bounding requirement has no acceptance criterion
  **Location**: Requirements
  A switch that left callers blocked on a slow lookup would meet every
  listed criterion.
- 🟡 **Testability**: Non-macOS check covers ubuntu-latest only, not the musl builds the requirement names
  **Location**: Acceptance Criteria
  A test that passes before and after does not show hickory is in use.
- 🟡 **Dependency**: No release-order coupling with PP-1081
  **Location**: Dependencies
  If PP-1081 is released alone, affected macOS users lose tracker,
  scholarly and launcher connectivity until this item ships.
- 🟡 **Clarity**: Timeout requirement says the system lookup is bounded; other sections say it cannot be
  **Location**: Requirements
  "Bound" means the caller's wait in one place and the lookup itself in
  others.

#### Minor

- 🔵 **Completeness**: Two Requirements have no corresponding acceptance criterion
  **Location**: Acceptance Criteria
  The single-idiom rule and the timeout requirement.
- 🔵 **Scope**: Shared-helper option risks pulling TLS-setup consolidation into scope
  **Location**: Open Questions
  Consolidating `install_crypto_provider`/`bundled_trust_roots` is a
  separate refactor.
- 🔵 **Scope**: Decomposition from PP-1081 allows the regression to ship on its own
  **Location**: Dependencies
- 🔵 **Dependency**: Third criterion only shows anything once PP-1081 is in the branch
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: The macOS CI runner is assumed but not listed as a dependency
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Live Linear access for the verification run is not captured
  **Location**: Dependencies
- 🔵 **Testability**: End-to-end check covers one client, lacks a baseline, and relies on a negative assertion
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The "one place or one idiom" requirement is not verifiable as written
  **Location**: Requirements
- 🔵 **Testability**: Existing page-fetcher tests may not show that the fetcher's client is unaffected
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Unclear whether PP-1081 has merged
  **Location**: Dependencies
- 🔵 **Clarity**: "The same test" must assert opposite outcomes on macOS and Linux
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Linux build" could mean glibc or musl
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Scope**: Kind "task" sits awkwardly with the regression-fix framing
  **Location**: Frontmatter: kind
- 🔵 **Testability**: "The change is test-driven" is a process statement
  **Location**: Requirements
- 🔵 **Clarity**: "Bounded lookup" is used before it is explained
  **Location**: Summary
- 🔵 **Clarity**: Unclear whether "the feature" means the Cargo feature or the per-client switch
  **Location**: Technical Notes
- 🔵 **Clarity**: "They do not" is followed at once by a case where they do
  **Location**: Context

### Strengths

- ✅ The Context table names every affected client with its builder path,
  and the excluded clients are named with reasons.
- ✅ The probe output and the hickory 0.26.3 / 0.26.4 contrast make the
  defect reproducible without the author.
- ✅ Every criterion names its evidence and runner, and the first requires
  a test that fails before the change.
- ✅ Open Questions state the hard verification problem openly.
- ✅ The verification environment is recorded with an owner.

### Recommended Changes

1. **Make the resolver evidence behavioural** (addresses: core criteria
   observation; "the same test")
   Require each production builder to be exercised against a host name
   only the system resolver answers, with a per-target expectation.
2. **Separate the caller's bound from the lookup's** (addresses: timeout
   wording; timeout criterion)
   Reword the requirement and add a criterion, or state it is accepted
   without a dedicated test.
3. **Tie Linux evidence to the musl builds** (addresses: musl coverage;
   "Linux build")
   Assert hickory positively and name the target relation.
4. **Order the item against PP-1081's release and fix the evidence
   baseline** (addresses: release coupling; third criterion baseline;
   merged status)
5. **Make the single-idiom rule checkable and bound the shared crate's
   scope** (addresses: single-idiom requirement; TLS consolidation)
6. **Strengthen the end-to-end evidence** (addresses: one client,
   baseline, negative assertion; Linear access)
7. **Tidy wording** (addresses: suggestions)

## Per-Lens Results

### Clarity

**Summary**: Clear overall; the main problem is the word "bounded", plus
PP-1081 merge status, "the same test", glibc versus musl and a few loose
referents.

**Findings**: one major (bounded wording), three minor (PP-1081 status,
same test, Linux build), three suggestions (bounded gloss, "the feature",
"they do not").

### Completeness

**Summary**: Every section present and substantive; two requirements lack
criteria.

**Findings**: one minor (requirements without criteria).

### Dependency

**Summary**: Well above average; gaps around PP-1081 release order, the
macOS CI runner and live Linear access.

**Findings**: one major (release order), three minor (evidence baseline,
macOS runner, Linear access).

### Scope

**Summary**: One coherent, right-sized unit; small risks from a shared
crate absorbing TLS consolidation, PP-1081 shipping alone, and the kind
label.

**Findings**: two minor (TLS consolidation, decomposition), one suggestion
(kind).

### Testability

**Summary**: Verification-aware, but the core criteria rest on an
unresolved observation mechanism and several requirements lack criteria.

**Findings**: three major (observation mechanism, timeout criterion, musl
coverage), three minor (end-to-end check, single idiom, page-fetcher
tests), one suggestion (test-driven requirement).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-28

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability**: Core criteria rest on an unresolved way of observing the resolver — Partially resolved (behavioural test required; host name and listener address still open)
- 🟡 **Testability**: Timeout-bounding requirement has no acceptance criterion — Partially resolved (moved to Assumptions; per-client caps not stated)
- 🟡 **Testability**: Non-macOS check covers ubuntu-latest only — Partially resolved (musl branch explained; Linux observable could not tell the resolvers apart)
- 🟡 **Dependency**: No release-order coupling with PP-1081 — Resolved
- 🟡 **Clarity**: Timeout requirement wording — Resolved
- 🔵 **Completeness**: Requirements without criteria — Partially resolved
- 🔵 **Scope**: TLS consolidation risk — Resolved
- 🔵 **Scope**: Decomposition from PP-1081 — Resolved
- 🔵 **Dependency**: Evidence baseline, macOS runner, Linear access — Resolved
- 🔵 **Testability**: End-to-end baseline and positive signal — Resolved
- 🔵 **Clarity**: PP-1081 status, same test, Linux build — Resolved

### New Issues Introduced

- 🟡 **Testability**: First criterion's host name unresolved and listener address unstated
- 🟡 **Testability**: Linux-side check used `localhost`, which both resolvers answer
- 🟡 **Testability**: Guard only detects builders; builder-less constructors escape it
- 🟡 **Clarity**: "The guard" and what "applies the policy" means are undefined
- 🔵 **Clarity**: "Before the change" and "pre-change build of the same commit" unclear
- 🔵 **Clarity / Testability / Completeness**: Timeout requirement presupposes every client sets one; shared-crate limits lack criteria; guard placement unstated
- 🔵 **Dependency**: "Blocked by: none" conflicts with the fourth criterion; macOS image mDNS behaviour not named; no #3713 follow-up trigger
- 🔵 **Scope**: Summary omits the shared policy and the guard

### Assessment

Revised again: the policy is now an observable value with one apply
function; the guard's lane, recognised constructor forms, meaning of
"applies" and exemption are specified; the Linux criterion asserts the
policy's selection instead of `localhost`; "red" is defined once; the
per-client request caps are stated in Assumptions; a diff-review criterion
covers the scope limits; out-of-scope items are gathered; Blocked by,
the runner image and the #3713 trigger are recorded; and a fallback is
given if no mDNS-only name resolves on the runner. A further pass follows.

## Re-Review (Pass 3) — 2026-12-28

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: First criterion's host name and listener address — Partially resolved (listener now wildcard; fallback check left unwritten)
- 🟡 **Testability**: Linux-side `localhost` observable — Resolved
- 🟡 **Testability**: Guard only detects builders — Resolved
- 🟡 **Clarity**: Guard and "applies the policy" undefined — Resolved
- 🔵 **Clarity**: "Before the change" wording — Resolved
- 🔵 **Clarity / Testability / Completeness**: Timeout presupposition, scope-limit criteria, guard placement — Resolved
- 🔵 **Dependency**: Blocked by, runner image, #3713 trigger — Resolved
- 🔵 **Scope**: Summary omits policy and guard — Resolved

### New Issues Introduced

- 🟡 **Testability**: The Open Questions fallback replaced the first criterion with an unwritten implementation-level check
- 🔵 **Testability**: Fourth criterion's baseline did not say it must carry hickory 0.26.4
- 🔵 **Testability**: Platform-value criterion mirrored the implementation's `cfg`
- 🔵 **Testability**: Guard analysis boundary for variables and renamed imports unstated
- 🔵 **Clarity**: "DNS-affecting builder call" and "production code" undefined; builder-less forms not stated as banned
- 🔵 **Clarity**: Garbled sentence on the regression window
- 🔵 **Completeness**: The macOS resolver premise is not an assumption
- 🔵 **Dependency**: Release order not visible from PP-1081 — not addressed here; this item must not edit PP-1081, so the reciprocal note belongs on PR #355
- 🔵 **Scope / Dependency**: Guard split decision deferred; guard's effect on in-flight branches — accepted as recorded

### Assessment

One major finding, below the revise threshold, so the item is acceptable.
It was addressed anyway: the fallback is now written as the replacement
criterion planning adopts, with its own red condition; the fourth
criterion's baseline is the PP-1081 tip; the platform criterion takes its
expectation from the CI leg; the guard's production-code boundary,
DNS-affecting calls, rejected builder-less forms and analysis boundary are
listed, with fixtures for local bindings and renamed imports; the macOS
resolver premise is an assumption with an early check; "request deadline"
and "bounded lookup" now name the two bounds; and the Drafting Notes
sentence is rewritten. The item is fit to merge as a draft;
its status stays `draft`.
