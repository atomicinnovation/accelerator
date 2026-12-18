---
type: "pr-description"
id: "299"
title: "[PP-998] Open each set member at its own URL beneath its set"
date: "2026-12-16T04:33:50+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-998"
parent: "work-item:PP-998"
relates_to: ["work-item:PP-1001", "work-item:PP-1000", "work-item:PP-134", "work-item:PP-994", "work-item:PP-996"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/299"
pr_number: 299
tags: ["visualiser", "frontend", "server", "router", "set-model", "library-addressing"]
revision: "ab8d8ef873c02ffc0f85c1582de3e40f4898c292"
repository: "accelerator"
last_updated: "2026-12-16T18:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-998] Open each set member at its own URL beneath its set

## Summary

Until now a set member had no URL. A search result for a phrase that
only a member held opened the set's root, and a related-items row for a
member opened nothing. Now every member document of a set, of any set doc
type, opens at its own URL beneath its set:
`/library/<type>/<setId>/<set-relative path>`, for example
`/library/topic-research/prompt-caching-economics/findings/01-cost-model.md`.
It renders through the shared `LibraryDocView`, refreshes live with the
external-edit toast, and opens from its search result and its
related-items row.

In the same change, a set type's URL resolves by its root's `id` alone.
So a URL built from a root's filename, such as
`/library/topic-research/manifest`, which used to open whichever set
listed first, now shows not-found. That is the one behaviour this PR
removes. No redirects are added.

## Changes

- **Server: a member's title.** A set member whose frontmatter is absent
  or malformed is titled by its filename, `.md` included (`doc.md`), on
  every response that carries its title. A member whose frontmatter is
  readable but has no `title`, roots and non-set documents keep the
  cascade: frontmatter `title`, first heading, then a humanised name. A
  root's humanised name is its set directory's, not its filename's. The
  set member API spec (`meta/specs/2026-11-24-set-member-api.md`)
  records the rule.
- **Resolving a set by its root's `id`.** `resolveLibraryDocument` takes
  the type's set declaration. A set type matches by `id` alone. A non-set
  type keeps its `id`, then filename stem, then `slug` fallback.
  `LibraryDocView` and `useActiveDocRelPath` no longer run their own
  queries. They share one lookup:
  - `useLibraryAddress` reads the route params once into a
    `LibraryAddress`, which names either a listed document or a set
    member.
  - `useLibraryDocument` turns the address into `resolving`, `missing`,
    `unreadable` or `found`. It is composed of a listed-document step, a
    set-member step and a pure `combineLookup`.
  - `found` carries a `DocumentBeingRead`.
  - The hooks branch only on the set declarations from `/api/types`
    (`useSetDeclarations`), never on a named doc type.
  - If `/api/types` fails, a listed document still resolves, through the
    non-set cascade. Only a member address reports `unreadable`, because
    it needs the declaration.
- **Fetching a set.** `fetchSet` and `queryKeys.set`/`setPrefix` serve
  `/api/sets/:type/:setId`. Every document event invalidates the cached
  sets of its type. A set is fetched only once its root has resolved by
  `id` in a type that declares a set. A set the server answers 404 for is
  missing, not unreadable.
- **The member route and page.**
  - A splat route `$` sits beneath `/$documentId`. Only a non-empty
    splat counts as a member address, read through `memberPathOf`: in the
    installed router a `$` child also matches its parent's own URL.
  - The root's set-relative path (`manifest.md`) renders the root in
    place and keeps that URL.
  - These show not-found: an asset path, an unslotted path, a directory,
    a missing member, an unknown set, and any path beneath a non-set
    document.
  - The breadcrumb reads Library › type › setId › set-relative path, and
    the setId crumb opens the set. A route whose crumb resolves to
    `NO_CRUMB` shows no crumb on purpose, with no DEV warning.
  - A member's `relPath` is `set.directory` joined with its set-relative
    path. Its absolute path is derived beside its root's. Both come from
    the server's listed paths, never from the URL splat, which is only
    compared against them. If the absolute path cannot be derived, the
    header omits "Open in editor". A member shows no size, because
    `/api/sets` does not serve one.
- **Not-found.** A `missing` lookup carries a `MissingDocument`, which
  names what is missing:
  - an unknown document or set, by its id, with suggestions;
  - a path beneath a non-set document, by the whole path, such as
    `foo/bar`, without suggestions;
  - a member missing from a set, by its set-relative path, without
    suggestions. The page names the set and offers "Back to set".

  A document body that answers 404 shows not-found rather than a load
  error, for any document. So a deleted open member shows the "deleted"
  toast, then not-found, without a reload. The copy reads "We couldn't
  find the document … in this library." for every listed document, and
  "… in the set …" for a member. Suggestions now rank an exact slug match
  first, so a saved design-inventory slug URL suggests its inventory.
- **Member links.** `libraryLink` gains an overload that takes a set
  declaration. It returns a member link when the type declares a set and
  the document's set-relative path is not the declared root. The five
  existing one-argument callers are unchanged. `useLibraryLink` and the
  new `LibraryLinkTo` component carry the link to search rows
  (`SearchResultsPanel`) and related-items rows (`RelatedArtifacts`).
  While `/api/types` is pending or has failed, a member's row links to
  its set.
- **Boundary guard.** The addressing boundary guard now bans set doc type
  names from ten set-agnostic modules, as well as from the address module
  that holds the link builder. Among the ten are `router.ts`,
  `LibraryDocView.tsx`, `use-active-doc-relpath.ts`, `use-library-link.ts`
  and `LibraryLinkTo.tsx`. The banned names come from the set types that
  the server contract fixture declares. A test fails if a listed module
  is renamed and no longer scanned.
- **Fixtures and e2e.**
  - The fixture inventory gains `screenshots/a.png` (an asset) and
    `prototype-full/index.html` (outside its shape).
  - The detail-route e2e addresses the inventory by its `id`,
    `2026-05-26-example`. The `example` slug resolved only through the
    slug fallback that set types have lost.
  - A new `set-member-routes.spec.ts` covers the member page, the root's
    filename and the inventory's asset and unslotted paths. The
    library-links spec opens a member from its search result.
- **Meta.** Research, the plan (status `done`, decisions D1–D17), its
  review and the validation report. PP-998 is marked `done` with all 13
  acceptance criteria ticked. PP-994 and PP-996, whose plans are done and
  whose code sits below this PR in the stack, are marked `done` too.
  PP-134 records the settled member route shape as the one its asset
  route follows, and lists PP-998 as a dependency. Two acceptance
  criteria are restated: related items use `parent` linkage, since
  `relates_to` linkage is PP-1003. The test-only set type is pinned to an
  existing key that a mocked `fetchTypes` declares as a set (ADR-0081
  forbids widening `DocTypeKey`).

## Context

- Work item: `meta/work/PP-998-set-member-routes-and-view.md`
- Research:
  `meta/research/codebase/2026-12-16-PP-998-set-member-routes-and-view.md`
- Plan: `meta/plans/2026-12-16-PP-998-set-member-routes-and-view.md`
  (status `done`; 17 logged decisions, D1–D17)
- Plan review:
  `meta/reviews/plans/2026-12-16-PP-998-set-member-routes-and-view-review-1.md`
- Validation:
  `meta/validations/2026-12-16-PP-998-set-member-routes-and-view-validation.md`
  (result: pass; all 13 acceptance criteria matched to evidence)
- Spec: `meta/specs/2026-11-24-set-member-api.md` ("Members in other
  responses")
- **Stacked on #296** (PP-1002, `PP-1002-topic-view`), which is stacked
  on #293, #271 and #265. Review only the 66 commits in this PR. The base
  is `PP-1002-topic-view`, not `main`.
- Follow-ups: PP-1001 replaces the plain member view for topic research
  with set navigation around the member. PP-1000 renders Sources. PP-134
  gives an asset member a route and serves its bytes.

## Testing

- [x] `mise run` exited 0 end to end on the stack after Phase 5. Its
      earlier first-run failures were two known flaky tests that touch no
      PP-998 code:
      `sse_e2e::a_patch_during_a_member_debounce_emits_each_change_once`
      and
      `design-adapters::spawn_properties::the_child_s_streams_are_redirected_to_the_bootstrap_log`.
- [x] During validation, on the tip before the final comment-only commit:
      - `mise run check` exits 0.
      - `test:unit:frontend` passes (2949 tests).
      - `test:unit:visualiser` and `test:integration:visualiser` pass.
      - `test:e2e:visualiser` passes (366, 1 skipped).
- [x] `mise run check` exits 0 at the PR head.
- [x] After the review response, `test:unit:frontend` passes (2971
      tests), and the new indexer test for a member with readable
      frontmatter but no title passes.
- [x] Each acceptance criterion is pinned by a test through the real
      router. A test-only `notes` set type, an existing key that a mocked
      `fetchTypes` declares as a set, proves the route, links and toast
      branch only on the declaration. On the server,
      `generic_set_model.rs` pins the filename title for a member three
      directories deep.
- [x] Checked in the browser against the e2e fixture server:
      - a member renders, survives a reload and shows its breadcrumb;
      - an edit on disk refreshes it, with the toast;
      - deleting it shows the "deleted" toast, then not-found;
      - no toast appears when another member changes, or when the root
        is open and a member changes;
      - the root's set-relative path renders the root;
      - the root's filename, a directory and an unknown set show
        not-found.
- [ ] "Open in editor" was checked only against a stubbed editor.
      Launching a real editor cannot be observed from the browser.
- [ ] CI on the new head.

## Notes for Reviewers

- **Size.** About 7,300 added lines over 66 commits. Roughly 2,900 are
  meta documents (plan, research, review, validation), and most of the
  rest are tests. The commits follow the plan's five phases in order, so
  reading phase by phase is easiest.
- **Where to look hardest:**
  - `use-library-document.ts` and `combineLookup`. This is where an
    address becomes a page, including which errors mean missing and
    which mean unreadable. A query counts as unreadable only when it has
    errored and holds no data, so a failed background refetch keeps the
    page.
  - `memberPathOf` and the splat route. An empty splat must not count as
    a member.
  - Deriving a member's paths from the set response and its root, never
    from the URL.
- **Behaviour changes beyond members:**
  - A set type's URL no longer resolves by a root's filename or slug.
  - The not-found copy changes for every document.
  - Not-found suggestions rank an exact slug match first, for every type.
  - A body 404 now shows not-found rather than a load error for every
    document.
- **Known, accepted, not fixed here:**
  - `DocumentPage` still treats a failed body refetch as terminal even
    when the body query holds data. This predates PP-998, but differs
    from the rule D3 applies to the other queries.
  - Before `/api/types` answers, or after it fails, a member's search or
    related row links to its set (D16).
  - A member with malformed frontmatter emits `doc-invalid`, so no toast
    fires for it. Every other document behaves the same way today.
- The work item's 13 acceptance criteria are ticked, each against the
  evidence in the validation report.
