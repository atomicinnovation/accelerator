---
type: "plan-review"
id: "2026-12-19-PP-1000-sources-rendering-in-the-visualiser-review-1"
title: "Plan Review: Sources Rendering in the Visualiser Implementation Plan"
date: "2026-12-19T01:09:27+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-19-PP-1000-sources-rendering-in-the-visualiser"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "standards", "performance"]
review_number: 1
review_pass: 3
tags: ["visualiser", "sources"]
last_updated: "2026-12-19T01:55:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Sources Rendering in the Visualiser Implementation Plan

**Verdict:** REVISE

The plan is well-layered. It keeps ADR-0081's fence, puts the URL rule
in a type, applies the state table once on the server, and maps almost
every acceptance criterion to a named failing test. Its span arithmetic
is correct for LF, CRLF and end of file. The problems are concrete
defects that would surface during implementation:

- the chosen `javascript:` fixture never parses as an entry;
- the `"unrecognised"` discriminant trips the boundary guard;
- a TypeScript sketch does not type-check;
- the e2e and resolved-styles tests name fixture content that does not
  exist;
- the spec's tolerance rule and the tier meaning's accessibility have
  gaps.

### Cross-Cutting Themes

- **Unknown tier kind tolerance** (flagged by: architecture, standards,
  test-coverage). If an entry has an unknown tier kind, the plan renders
  nothing for its tier. That drops content the block has already
  replaced. It also has no spec tolerance bullet, no contract enumeration
  check and no test.
- **Tier vocabulary drift** (flagged by: architecture, code-quality).
  The plan uses "rejected" and "unrecognised" interchangeably, and the
  `"unrecognised"` discriminant collides with served wording.
- **Replacement ordering and overlap** (flagged by: architecture,
  code-quality, correctness, test-coverage). D9 has no named home, no
  inclusive-intersection definition, no partial-overlap rule and no
  boundary tests.
- **Test helper duplicating the presenter** (flagged by: architecture,
  code-quality, correctness). `page_of` re-implements how
  `MemberSources` is built, and `Bodies` has no public iteration.
- **Sketches that do not compile** (flagged by: code-quality,
  correctness). These are `partsOf`, the `Mark` literal and the
  `TierText`/`TierReading` dispatch.
- **Tier labels taken from research's `Display`** (flagged by:
  code-quality, standards).

### Findings

#### Major

- 🟡 **Correctness**: The `javascript:alert(1)` entry is not parsed as
  an entry, so the scheme rule is never exercised.
  **Location**: D11; Phase 2
  `CitedSource::parse` splits at the first `)`, so the line becomes an
  unread line and never reaches `WebAddress::parse`.
- 🟡 **Architecture**: The `"unrecognised"` tier discriminant collides
  with a served label that the boundary guard forbids.
  **Location**: D1; Phase 3 `SourceTierMarks`
  `UNRECOGNISED_MARK` is already served, so `case "unrecognised"` in a
  set-page module fails the guard.
- 🟡 **Code Quality**: `{ kind: block.kind, block }` will not
  type-check, and `ChecklistReplacement` keeps a stale name.
  **Location**: Phase 4 §1
- 🟡 **Code Quality**: `body_of` gathers four interacting rules with no
  named structure.
  **Location**: Phase 2 §3
- 🟡 **Standards**: No tolerance fallback is specified for the new open
  `tier.kind` enumeration.
  **Location**: Phase 1 §4 Spec
- 🟡 **Standards**: The tier meaning appears only in a `title`
  attribute on a non-focusable span.
  **Location**: D4; Phase 3 §2
- 🟡 **Test Coverage**: A resolved-styles test asserts the empty
  state's border on a member that has no empty state.
  **Location**: Phase 4 resolved-styles
- 🟡 **Test Coverage**: E2E tests name fixture content and helpers that
  do not exist.
  **Location**: Phase 4 e2e
- 🟡 **Test Coverage**: The replacement ordering and overlap rule have
  no boundary cases.
  **Location**: Phase 2 `an_outline_orders_its_checklist_and_sources`

#### Minor

- 🔵 **Security**: The frontend uses the served URL as an `href`
  without a scheme check of its own.
- 🔵 **Security**: The `WebAddress` tests do not cover classic
  scheme-bypass inputs.
- 🔵 **Performance**: The performance note understates how often the
  read of every body is paid.
- 🔵 **Performance**: Bodies are read one after another (accepted
  pending measurement).
- 🔵 **Code Quality / Architecture**: One concept has two names:
  "rejected" and "unrecognised" tier.
- 🔵 **Code Quality / Architecture / Correctness**: The test helper
  should reuse the presenter's `MemberSources` constructor, and
  `Bodies` cannot be iterated.
- 🔵 **Code Quality**: The field name `empty` reads as a boolean but
  holds wording.
- 🔵 **Architecture**: Research grammar enters the generic page
  vocabulary.
- 🔵 **Architecture**: The no-overlap invariant is enforced only by one
  presenter's code.
- 🔵 **Standards**: The open-enumeration contract check does not cover
  the new tier kinds.
- 🔵 **Standards**: `SPEC_EXAMPLE` is extended but the spec's JSON
  example is not.
- 🔵 **Standards**: Opening titles in a new tab departs from the app's
  link convention.
- 🔵 **Standards**: The plan does not say that each unread line's span
  ends with its newline.
- 🔵 **Standards**: Free-text fields are plain strings where the
  vocabulary uses `Text`.
- 🔵 **Standards / Code Quality**: `wording::tier` and `also_tier` take
  their text from research's `Display`.
- 🔵 **Standards**: The tiered tier has different names in corpus and
  TypeScript.
- 🔵 **Standards**: `EXCEPTIONS` reasons would cite prototype line
  numbers, not selectors.
- 🔵 **Standards**: `test:integration:pup` does not check this
  workspace's crate edges.
- 🔵 **Test Coverage**: The untrusted-scheme check and the 6a block's
  contents are verified only by hand.
- 🔵 **Test Coverage**: No test asserts the order of the empty state,
  the entries and the notice.
- 🔵 **Test Coverage**: No composition test covers a CRLF body or a
  section ending on the body's last line.
- 🔵 **Test Coverage**: The screenshot tolerance may hide regressions in
  the small 6b/6c regions.
- 🔵 **Correctness**: D9 covers only containment, not a partial
  overlap.
- 🔵 **Correctness**: A second exhaustive `Block` match
  (`checklist_items`) is not listed.
- 🔵 **Correctness**: The response cannot tell "declared empty" from a
  bare heading.

#### Suggestions

- 🔵 **Security**: Pin literal rendering of hostile title, venue and
  metadata text.
- 🔵 **Performance**: Key `MemberSources` by path in a map.
- 🔵 **Performance**: Every member's block ships on each refetch.
- 🔵 **Code Quality**: Keep the `detailShown` branch shallow.
- 🔵 **Correctness**: Fix the `Mark` literal and the
  `TierText`/`TierReading` sketch.
- 🔵 **Test Coverage**: Make 6c's scroll unconditional.

### Strengths

- ✅ The block is modelled in `corpus::set::page`. No crate edge is
  added, and ADR-0081's fence stays intact.
- ✅ `WebAddress` makes the http/https rule a type, checked against an
  allow-list.
- ✅ The state table is applied once, on the server, and every row
  gives the right output.
- ✅ The span mapping and line counting agree across the parser, the
  outline and the frontend, for LF, CRLF and a missing final newline.
- ✅ Each phase is independently mergeable, and the unknown-block
  fallback hides Phase 2.
- ✅ Wording lives in `wording.rs` with `labels.tsv` rows. The four
  vocabulary sites move together.
- ✅ Almost every acceptance criterion maps to a named test at the
  right level.

### Recommended Changes

1. Replace the `javascript:` fixture and test entries with URLs that
   parse, and assert that each was parsed as an entry first.
2. Rename the rejected tier to `rejected` across the page model, wire,
   types and components.
3. Make an unknown tier kind fall the whole block back to its lines. Add
   a spec tolerance bullet, a contract enumeration check and tests.
4. Build parts per kind in `member-body.ts` and rename
   `ChecklistReplacement`.
5. Give the D9 rule a named function, an inclusive intersection and a
   partial-overlap rule, and add boundary tests.
6. Build `MemberSources` from the needed paths, shared by the presenter
   and the test helper.
7. Correct the e2e and resolved-styles fixtures. Assert the 6a contents
   and the untrusted URL automatically.
8. Give the tier meaning an accessible description.
9. Make the remaining mechanical fixes: `emptyState`, the tier label
   `const fn`, `TieredSource`, the spec example, selectors in
   `EXCEPTIONS`, `pup:check`, newlines in the `pre`, the snippets and
   the performance note.

## Per-Lens Results

The full per-lens JSON was returned by the seven reviewer agents. Their
findings are summarised above with severity and location. Summaries:

- **Architecture**: follows ADR-0081 closely. The main risk is the
  `"unrecognised"` discriminant colliding with the boundary guard.
- **Code Quality**: follows the existing patterns. The `partsOf` typing,
  the structure of `body_of`, vocabulary drift and the duplicated test
  helper need care.
- **Test Coverage**: almost every acceptance criterion is mapped. The
  gaps are fixture mismatches, D9 boundaries, automated untrusted-scheme
  checks and the tier-kind enumeration.
- **Correctness**: the span arithmetic and state table are correct. The
  `javascript:` fixture never parses, D9 covers only containment, and
  `Bodies` cannot be iterated.
- **Security**: sound. The scheme rule is a type and an allow-list.
  Defence in depth and the bypass inputs remain.
- **Standards**: conventions are followed. The tolerance bullet, the
  spec example, the accessibility of the tier meaning and some naming
  remain.
- **Performance**: acceptable at realistic sizes. The note understates
  how often the cost is paid.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-19

**Verdict:** COMMENT

### Previously Identified Issues

All nine majors from pass 1 are resolved: the `javascript:` fixture, the
`"rejected"` discriminant, the `partOf` typing, the structure of
`body_of`, the tier-kind tolerance, the fixtures, the resolved-styles
member and the D9 boundaries. The tier meaning's accessibility is only
partly resolved. Every minor and suggestion is resolved or recorded as
a deliberate tradeoff, except the screenshot tolerance, which is partly
resolved by assertions in `arrange`.

### New Issues Introduced

- 🟡 **Test Coverage**: the boundary guard never saw the empty-state
  wording, because no `topicPage` member served one. Fixed: a report
  now serves `None found.`, and the guard test asserts on it.
- 🔵 **Standards**: `aria-describedby` on a generic span is unreliable.
  Fixed: a visually hidden sibling now carries the meaning in reading
  order.
- 🔵 **Code Quality / Correctness**: the frontend scheme check was
  unnamed, possibly case-sensitive, and wrongly claimed to match
  `MarkdownRenderer`. Fixed: added `isWebAddress`, case-insensitive,
  tested with `HTTP://`.
- 🔵 **Code Quality / Architecture**: the unknown-tier check did not
  narrow the type. Fixed: added `knownSourcesBlockOf` in `tolerance.ts`
  returning `KnownSourcesBlock`.
- 🔵 **Code Quality**: `SourceMetadata` clashed with research's type.
  Renamed `SourceMetadataPair`.
- 🔵 **Code Quality**: `documents_of` and `outline_path` had no home.
  Both are now placed.
- 🔵 **Test Coverage**: unrecognised members were not in the
  every-document test. Fixed: added them.
- 🔵 **Test Coverage**: the non-topic e2e test did not create its file
  robustly. Fixed: it now polls the index and removes the file in a
  `finally`.
- 🔵 **Correctness**: a `## Sources` line inside a code fence cuts the
  fence. Recorded as a known limitation (D18) with a pinning test.
- 🔵 **Architecture**: the no-overlap rule stays presenter-local.
  Recorded in D17.
- 🔵 **Standards**: no new-tab cue. Recorded as a deliberate choice in
  D16.

### Assessment

The plan is implementation-ready. All findings from pass 2 have been
applied.

## Re-Review (Pass 3) — 2026-12-19

**Verdict:** COMMENT

### Previously Identified Issues

Every pass-2 fix was verified as consistent across the plan, with no
stale names left. Claims about `tolerance.ts`, the boundary guard,
`writeTopicSet` polling and the 6a fixture were checked against the
code.

### New Issues Introduced

- 🟡 **Correctness / Test Coverage**: once `bodies_needed` is widened,
  every member is given a non-null etag. The plan did not state this,
  and existing `api_topic_page.rs` tests pin `etag: null`. Fixed by D19:
  the etag is served only with a member's replacements. A new test is
  added, and the existing expectations that change are named.
- 🔵 **Test Coverage**: the `e2e-runtime-` prefix implied a cleanup
  that does not happen. Fixed: the prefix is dropped, and the `finally`
  is stated to be the only cleanup.

### Assessment

The plan is implementation-ready.
