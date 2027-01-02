---
type: "plan-validation"
id: "2026-12-16-PP-998-set-member-routes-and-view-validation"
title: "Validation Report: Set Member Routes and View Implementation Plan"
date: "2026-12-16T04:27:52+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "work-item:PP-998"
target: "plan:2026-12-16-PP-998-set-member-routes-and-view"
tags: ["visualiser", "frontend", "server", "router", "set-model", "library-addressing"]
last_updated: "2026-12-16T04:27:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Set Member Routes and View Implementation Plan

Validated the stack `PP-1002-topic-view..vyyxnpnn` (tip
`106d3ddc`) against the plan
`meta/plans/2026-12-16-PP-998-set-member-routes-and-view.md` and the
acceptance criteria of `meta/work/PP-998-set-member-routes-and-view.md`.

### Implementation Status

✓ Phase 1: Title a set member with unreadable frontmatter by its filename - Fully implemented
✓ Phase 2: Resolve a set type's URL by its root's `id` alone, through one shared lookup - Fully implemented
✓ Phase 3: Fetch a set's members and keep them fresh - Fully implemented
✓ Phase 4: Member route and member page - Fully implemented
✓ Phase 5: Member links from search and related items - Fully implemented

Every success criterion in the plan is ticked, and the code matches each
claim.

### Automated Verification Results

Run during this validation, on the tip of the stack:

✓ `mise run check` exits 0 (format, lint, types, cargo-pup, public-api)
✓ `mise run test:unit:frontend`: 138 files, 2949 tests passed
✓ `mise run test:unit:visualiser`: passed, 0 failures
✓ `mise run test:integration:visualiser`: 27 binaries, 0 failures
✓ `mise run test:e2e:visualiser`: 366 passed, 1 skipped

The bare `mise run` exited 0 on the full stack after Phase 5, as recorded
in the plan. It was not rerun here. Its earlier first-run failures were
the known flaky `sse_e2e::a_patch_during_a_member_debounce_emits_each_change_once`
and `design-adapters::spawn_properties::the_child_s_streams_are_redirected_to_the_bootstrap_log`.
Neither touches PP-998 code.

### Acceptance Criteria

| # | Criterion | Result | Evidence |
|---|-----------|--------|----------|
| 1 | A member three directories deep renders its title, frontmatter and body, with a breadcrumb that opens its set; a missing member is not-found | Pass | `LibraryDocView.test.tsx` member tests through the real router; e2e `a member opens at its own URL`; manual check |
| 2 | Set URL by root `id`; `/library/topic-research/manifest` and `/library/design-inventories/inventory` not-found; a root whose `id` is `manifest` renders | Pass | `library-document-address.test.tsx`, `use-library-document.test.tsx`, `LibraryDocView.test.tsx::renders a set root by its id`; e2e `a set root's filename does not resolve`; inventory opens by `2026-05-26-example` in the detail-route e2e |
| 3 | Any deeper path beneath a non-set plan is not-found | Pass | `shows not-found for a path beneath a non-set document`; `reports any member path beneath a non-set document as missing`; e2e; manual |
| 4 | A non-set document renders at `/library/<type>/<id>` | Pass | existing `LibraryDocView` suites, unchanged and green |
| 5 | An inventory's asset `screenshots/a.png` and unslotted `prototype-full/index.html` are not-found on the member route | Pass | e2e `an inventory's unslotted and asset paths are not found` (also checks `/api/sets` lists the png as an asset and omits the html) |
| 6 | A search result for a phrase only a member holds opens the member's URL | Pass | e2e `a search result for a phrase found only in a member opens the member`; `SearchResultsPanel.test.tsx` |
| 7 | A member whose `parent` names a work item appears in its related items and opens the member's URL | Pass | `LibraryDocView.test.tsx::a work item's related items open a member whose parent names it`; `RelatedArtifacts.test.tsx`; manual check in Phase 5 |
| 8 | An open member refreshes on disk change with a toast naming its path; no toast for another member's change or with the root open | Pass | `RootLayout.externalEdit.test.tsx` (four member tests, waiting for invalidated queries to settle); smoke test; manual check in the browser |
| 9 | Deleting an open member: "deleted" toast, then not-found without a reload | Pass | `shows not-found without a reload once an open member is deleted`; manual check in the browser |
| 10 | A member referencing no other member shows a breadcrumb to its set and no link to another member | Pass | `shows no link to any other member`; manual breadcrumb `Library › topic-research › prompt-caching-economics › findings/99-scratch.md` |
| 11 | Test-only set type: root through member route keeps its URL; unclosed and absent frontmatter titled `doc.md`; unknown set id and `a/b` not-found | Pass | frontend `declareSet("notes", …)` tests; server `generic_set_model.rs::members_three_directories_deep_without_readable_frontmatter_are_titled_by_their_filename` |
| 12 | An existing key declared a set by mocked `fetchTypes`, with no `DocTypeKey` widened: member URLs, breadcrumb, search, toast, root filename not-found | Pass | `notes` tests across `LibraryDocView`, `SearchResultsPanel`, `RootLayout.externalEdit`, `use-library-document`; `DocTypeKey` unchanged |
| 13 | `router.ts`, `LibraryDocView.tsx`, `use-active-doc-relpath.ts` and the link builder's module name neither set doc type | Pass | grep finds nothing; the boundary guard enforces it over ten set-agnostic modules |

### Code Review Findings

#### Matches Plan:

- `title_of` in `server/src/indexer.rs` gives a `SetMember` with absent or
  malformed frontmatter its filename. Roots and flat documents keep the
  cascade. The spec records the rule.
- `resolveLibraryDocument` returns the `id` match alone when a set is
  declared. Non-set types keep the id, then stem, then slug fallback.
- `useSetDeclarations`, `useLibraryAddress`, `useLibraryDocument` (listed
  step, set-member step, pure `combineLookup`) and `DocumentBeingRead` are
  built as the plan describes. A query counts as unreadable only when it
  has errored and holds no data.
- `fetchSet`, `queryKeys.set`/`setPrefix` and the `setPrefix` invalidation
  on every document event are in place.
- The splat route `$` sits beneath `/$documentId`. `LibraryDocLayout`
  hands off by `memberPathOf`, and `Breadcrumbs` treats an empty crumb as
  deliberately crumbless.
- A member's `relPath` and absolute path come from the set response and
  its root (`besideTheRoot`), never from the splat. The splat is only
  compared against listed paths.
- `libraryLink` has the set-aware overload. `useLibraryLink` and
  `LibraryLinkTo` carry it to search and related rows. The five
  one-argument callers are unchanged.

#### Deviations from Plan:

All are recorded in the plan's progress notes and decision log, and none
weakens a criterion:

- `LibraryAddress` lives in the address module beside
  `listedDocumentIdOf`, `resolveSetMemberAddress` and `memberPathOf`.
- A `missing` lookup names which part is missing (D13). An unknown set is
  named by its id, with suggestions. An unknown member is named by its
  set-relative path, without suggestions.
- A body 404 shows not-found for any document, not only a member (D14).
- The not-found copy now reads "We couldn't find the document … in this
  library." for every document (D17). Listed documents' copy changes too.
- `LibraryLinkTo` passes through anchor attributes, so rows keep their
  class, role and accessible name.

#### Potential Issues:

- Low: `DocumentPage` still treats `content.isError` as terminal even
  when the body query holds data. So a transient failure while refetching
  a body replaces a readable page with a load error. This was already the
  behaviour before PP-998, but it does not follow the rule D3 applies to
  the listing, types and set queries. A deleted document still has to
  reach not-found, so a fix would treat a 404 as missing and keep the data
  shown for any other failure.
- Low: before `/api/types` answers, or after it fails, a member's search
  or related row links to its set (D16, accepted).
- Cosmetic: the two branches of `LibraryLinkTo` are textually identical.
  They exist only so TypeScript narrows the link union. A reader may take
  them for a mistake.
- Cosmetic: the doc comment on `useActiveDocRelPath` was reworded rather
  than removed. It mostly restates the code, which goes against the
  repository's comment policy.

### Manual Testing Required:

These were run during this validation, in a throwaway Playwright spec
against the e2e fixture server:

1. Member page:
  - [x] `/library/topic-research/prompt-caching-economics/findings/99-scratch.md` renders and survives a reload. The breadcrumb reads Library › topic-research › prompt-caching-economics › findings/99-scratch.md
  - [x] An on-disk edit refreshes the body and shows "External edit detected" naming its project-relative path
  - [x] Deleting it shows "was deleted while you were looking at it" and then "Document not found" at the same URL
2. Toast scope:
  - [x] Editing another member while one member is open raises no toast
  - [x] Editing a member while the set's root is open raises no toast
3. Addressing:
  - [x] `…/prompt-caching-economics/manifest.md` renders the root and keeps that URL
  - [x] `/library/topic-research/manifest`, `…/prompt-caching-economics/findings` (a directory) and `/library/topic-research/nope/findings/01-cost-model.md` show "Document not found"

The implementer covered "Open in editor" against a stubbed editor in
Phase 4. Launching a real editor cannot be observed from the browser.

### Recommendations:

- Optional follow-up: let `DocumentPage` keep showing the data it has
  when a body refetch fails for any reason other than a 404, so it
  matches D3.
- Optional: drop or shorten the reworded doc comment on
  `useActiveDocRelPath`.
- Nothing blocks the merge.
