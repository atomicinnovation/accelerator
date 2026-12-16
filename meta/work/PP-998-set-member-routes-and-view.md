---
type: "work-item"
id: "PP-998"
external_id: "PP-998"
aliases: ["draft-ka9f8n"]
title: "Set Member Routes and View"
date: "2026-11-23T19:08:53+00:00"
author: "Toby Clemson"
producer: "refine-work-item"
status: "ready"
kind: "story"
priority: "high"
parent: "work-item:PP-868"
blocks: ["work-item:PP-1001", "work-item:PP-1000"]
blocked_by: ["work-item:PP-994", "work-item:PP-996"]
tags: ["research", "visualiser"]
last_updated: "2026-12-16T01:15:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
relates_to: ["work-item:PP-134"]
---
# PP-998: Set Member Routes and View

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As someone reading a multi-document set in the visualiser, I want each
member document to open at its own URL, so that a search result or a shared
link takes me to that document and not to the set's root.

A reader sees five changes. A member document opens at its own URL as a
plain document. A search result and a related-items row for a member each
open that member. An open member refreshes, with the
external-edit toast, when it changes on disk. And a URL built from a root's
filename, such as `/library/topic-research/manifest`, stops resolving: the
one behaviour this story removes.

## Context

Child of PP-868 — Topic-Research Set Detail Page. This story was split from
the set model (PP-994) at the member API: that story indexes a set's members
and serves them, and this one gives them routes and a view.

Routes today are `/library/<type>` and `/library/<type>/<slug>`, where the
slug names a set by its directory. Nothing deeper exists, so a member cannot
be addressed. A URL built from a root's filename, such as
`/library/topic-research/manifest`, also resolves today, to whichever set
lists first; PP-996 stops the visualiser producing such links, and this
story stops the URL resolving.

Terms follow the set model: a set's **root** is its entry document, a
**member** is any other file that fits a slot in the set's **shape**, a
member is a **document** or an **asset** as its slot says, and a doc type's
**set declaration** marks it as a set and declares its shape. A file outside
the shape is not a member. PP-996 makes a library URL name a document by its
frontmatter `id`, so a set is named by its root's `id`.

The view here is deliberately plain. Four things remain after the
topic-research set page (PP-1001) lands: the route, the member lookup, the
member links, and the plain view as the fallback for any other set doc
type. For topic research the view itself is interim: PP-1001 replaces it
with set navigation around the member. A design inventory's shape has no
document slot, so it has no member document, and a markdown file placed in
one is ignored. Topic research is therefore the plain view's only
production use, so the view is kept to what the route and the links need.

## Requirements

- Give every member document of a set, of any set doc type, its own URL
  under one route shape, so a link to a member document survives a reload.
- Resolve a set's URL, `/library/<type>/<id>`, by its root's frontmatter
  `id` alone. For topic research the `id` is the set directory's slug, so
  its URLs are unchanged; for a design inventory it is the full directory
  name, such as `2026-05-06-135214-current-app`. A root's filename stops
  resolving: `/library/topic-research/manifest`, which today opens
  whichever set lists first, shows not-found. Add no redirects.
- Address a member beneath its set's URL by its set-relative path, not by
  its `id`: a member's `id`, such as `brief`, is unique only within its
  set.
- Render the root when it is addressed through the member route. The root
  is not a member, but its set-relative path is a valid path on the member
  route, and the page renders the root in place at that URL, with no
  redirect. The rule that a root's filename stops resolving concerns the
  set position alone.
- Render a member document whose frontmatter is malformed or absent: its
  body, with the filename as its title.
- Show not-found for a member path under a set that does not exist, and
  for a path naming a directory.
- Give an asset member no URL. PP-134 adds its route together with serving
  its bytes; until then the member route with an asset's set-relative path
  in place of a document's shows not-found.
- Render a member document at its URL through the shared `LibraryDocView`:
  its title, frontmatter, and body, with a breadcrumb back to its set and
  no other set navigation. Show the not-found state for a member that does
  not exist.
- Have the frontend resolve the document being read from a member URL, so
  the external-edit toast and content refresh work for a member as they do
  for any document. When the open member is removed, the outcome is the
  one any document has today: the toast says it was deleted, and the page
  shows the not-found state without a reload.
- Open a member's own URL from every surface that names a member: its
  search result and a related-items row. The activity feed and lifecycle
  views name only sets, and a wiki link names an ADR or a work item, never
  a member.
- Build member links by extending PP-996's link builder, `libraryLink`,
  and resolve a member URL by extending PP-996's resolver, so a set link
  and a member link share one form and one lookup. The route parameter is
  `$documentId`, as PP-996 renames it.
- Branch on a doc type's set declaration only, never on a named doc type,
  in the router, the member view (`LibraryDocView`), the resolver, which
  `LibraryDocView` and the hook `useActiveDocRelPath` share, and the link
  builder.

## Acceptance Criteria

- [ ] Given the URL of a member document three directories deep in a set,
      when it is loaded directly, then the page renders that member's title,
      frontmatter, and body, with a breadcrumb that opens its set; given the
      URL of a member that does not exist, then the page shows the not-found
      state.
- [ ] Given a topic-research set whose root's `id` is `x`, and no set whose
      root's `id` is `manifest`, then `/library/topic-research/x` renders
      the root's title, frontmatter, and body, and
      `/library/topic-research/manifest` shows the not-found state; the same
      holds for a design inventory whose root's `id` is
      `2026-05-06-135214-current-app`, no inventory's `id` being
      `inventory`, and `/library/design-inventories/inventory`. Given a
      topic-research set whose root's `id` is `manifest`, then
      `/library/topic-research/manifest` renders that set's root.
- [ ] Given a plan at `meta/plans/foo.md` whose `id` is `foo`, then any
      deeper path beneath `/library/plans/foo` shows the not-found state.
- [ ] Given a document of a doc type that is not a set, then its
      `/library/<type>/<id>` URL renders its title, frontmatter, and body.
- [ ] Given a design inventory with `screenshots/a.png` and
      `prototype-full/index.html`, when each is loaded through the member
      route, then the page shows the not-found state: the first is an asset
      member, which has no URL here, and the second is outside the set's
      shape and is not a member.
- [ ] Given a phrase that appears only in one member document, when it is
      searched for, then the result's link opens that member's own URL.
- [ ] Given a member document whose `parent` names a work item, when the
      work item's related items are shown, then the member appears there
      and its row opens the member's own URL.
- [ ] Given a member document open at its URL, when it changes on disk, then
      its new content appears without a reload and the "External edit
      detected" toast names its project-relative path; given a different
      member of the same set changes, then once the queries that change
      event invalidates have refetched no toast has appeared; given the set's root is open and a
      member changes, then likewise none has.
- [ ] Given a member document open at its URL, when it is deleted on disk,
      then the toast names its path and says it was deleted, and without a
      reload the page shows the not-found state.
- [ ] Given a member document whose body and frontmatter reference no other
      member, open at its URL, then the page shows a breadcrumb to its set
      and no link to any other member of the set.
- [ ] Given a set whose root's `id` is `x`, of a test-only set doc type
      (in frontend tests, an existing doc type key that a mocked
      `fetchTypes` declares as a set; server-side, the test-declared set
      types of `generic_set_model.rs`) whose shape admits `a/b/c/*.md`,
      with a member at `a/b/c/doc.md`: the
      root addressed through the member route renders the root, and the
      address bar still shows that URL; a member at `a/b/c/doc.md` with
      unclosed frontmatter, and one with no frontmatter, each render their
      body with the title `doc.md`; a member path under a set `id` that
      does not exist shows not-found; the path `a/b` shows not-found.
- [ ] Given an existing doc type key that a mocked `fetchTypes` declares as
      a set in frontend tests, with no `DocTypeKey` widened and no change
      outside that declaration, then its member documents render at member URLs
      with a breadcrumb to their set, its search results open member URLs,
      the toast fires for an open member, and the URL built from its root's
      filename shows not-found.
- [ ] Outside tests, `router.ts`, `LibraryDocView.tsx`,
      `use-active-doc-relpath.ts`, and the link builder's module contain
      neither the identifiers `TopicResearch` and `DesignInventories` nor
      the strings `topic-research` and `design-inventories`.

## Dependencies

- Blocked by: PP-994, the set model, for member index records, the
  member API, and change events carrying a member's path.
- Blocked by: PP-996, the link fix, for the `id`-based link builder and
  resolver this story extends to members, and for the corrected set
  links. Until PP-996 lands, the activity feed, related items, and
  lifecycle views still build the filename URL this story makes not-found.
- Blocks: PP-1001, the topic-research set page, which builds on the
  member route and the lookup of the member being read; and PP-1000,
  Sources rendering, which needs member documents rendered at their own
  URLs.
- Planning order: the set model's member API shape is settled and its ADR
  accepted before this story is planned; this story's route shape is then
  settled before PP-1001 and PP-134 are planned.
- Needs from the set model, each now a criterion there: a member's body by
  path from the document endpoint; the set declaration exposed to the
  frontend; the member's set-relative path on the search row; and the set's
  `id` on every response naming a root or member, which covers the related
  item naming a member.
- PP-134 is not blocked by this story's landing, but its planning waits
  on the route shape settled here, as PP-1001's does. It adds the asset
  member route under that shape and replaces this story's not-found for
  an asset URL. PP-134 and PP-868 record PP-994 as its only blocker and
  do not yet mention this planning gate.
- Existing consumers of change events: the external-edit toast and the
  frontend's query invalidation. Query invalidation receives member events
  from the set model onward; the toast can first fire for a member here.

## Assumptions

- A set's own URL keeps rendering its root through `LibraryDocView` until
  the set page lands. Between this story and that one, a member opens as a
  plain document. A source's tier text reads as literal `— tier-3 —` until
  PP-1000 lands, which is after the set page. A member is
  reached by search, related items, or a direct link.
- The toast fires only for the document being read, so a member's change
  raises none for a reader on the set's root. A research `conduct` run that
  rewrites the root itself raises one there, as for any document.

## Technical Notes

**Size**: M — the router's first splat route, a member lookup in two
places, and member links on two surfaces.

- Routes are code-based TanStack Router
  (`cli/visualiser/frontend/src/router.ts:104-120`). A member path with
  slashes needs a splat segment; none exists today.
- `LibraryDocView` (`frontend/src/routes/library/LibraryDocView.tsx:62-85`)
  and `useActiveDocRelPath`
  (`frontend/src/api/use-active-doc-relpath.ts:18-36`) resolve a document
  from the type listing by `type` and `fileSlug` today; PP-996 moves both
  onto one resolver keyed by `$documentId`, which this story extends with
  a member lookup.
- The toast fires when a change event's path equals the active document's
  (`frontend/src/api/use-external-edit-toast.ts:32-55`).
- The link builder and the corrected call sites come from PP-996.
- Search results link by `slug` today
  (`frontend/src/components/Sidebar/SearchResultsPanel.tsx:69-70`); PP-996
  moves them onto the builder and the row's `id`, and the set model adds a
  member locator to the search row.
- Test helpers hardcode the route shape: `frontend/src/test/router-helpers.tsx:34`
  and `frontend/tests/lib/detail-route-slugs.ts`.

## Drafting Notes

- Split from the set model on 2026-11-23 at the author's direction, at the
  member API, so PP-134 and the planning of later stories wait on the
  server work alone.
- The corrected set links moved to their own bug, PP-996, on 2026-11-23,
  at the author's direction: the defect exists today and needs neither the
  set model nor member routes. This story keeps only one part of it:
  stopping the filename-built URL resolving.
- Wiki links were dropped as a surface on 2026-11-23, at the author's
  direction: a wiki link names an ADR or a work item, and no syntax names a
  set member.
- A re-review on 2026-11-23 found the removal of PP-996's activity-feed
  lookup stated here only as a dependency. The author then settled that
  the lookup is never removed, so that work is gone from this story.
- A second review on 2026-11-23 recorded PP-996 as a blocker, widened the
  Summary to all five reader-visible changes, stated how the root resolves
  on the member route, and tightened the criteria on member links, titles,
  and the root-filename URL.
- The member view was assigned ahead of the set page after review, so
  routes, search, and related have something to observe.
- A link to a member opens the member on every surface that names one,
  decided on 2026-11-23.
- Set URLs are unchanged and no redirects are added, decided on 2026-11-23.
- Decisions on 2026-11-24, at the author's direction: a library URL names a
  document by its frontmatter `id`, so a set resolves by its root's `id`
  and a design inventory's URL becomes its full directory name; members
  are addressed by set-relative path beneath it; links and lookups extend
  PP-996's `libraryLink` and resolver, with the route parameter
  `$documentId`; a set's members are the files that fit its declared
  shape, and other files in its directory are ignored.
- Route shape settled on 2026-12-16, at the author's direction: a member's
  URL is its set-relative path verbatim beneath its set's URL, `.md` kept
  and no kind prefix, so `a/b/c/doc.md` under set `x` is
  `/library/<type>/x/a/b/c/doc.md`. Keeping the extension tells apart
  members whose extensions differ only in case. A document and an asset
  never share a path, so PP-134's asset route can sit under the same shape.
- The related-items criterion was restated on 2026-12-16, at the author's
  direction, to use `parent` linkage to a work item in place of
  `relates_to` naming a plan. The server does not read `relates_to` until
  PP-1003, so no member can reach a plan's related items before then. This
  records the interim related-item gap PP-994's plan asked this story to
  hold.
- The test-only set doc type criteria were restated on 2026-12-16, at the
  author's direction. Frontend tests declare an existing `DocTypeKey` as a
  set through a mocked `fetchTypes` rather than widening `DocTypeKey`,
  which ADR-0081 keeps closed. The server half is already covered by the
  test-declared set types in `generic_set_model.rs`.
- Decided on 2026-12-16, at the author's direction: the server titles a set
  member whose frontmatter is malformed or absent by its filename (e.g.
  `doc.md`). Its title therefore changes in search, related items and
  `/api/sets` too. Roots and non-set documents keep the title cascade.

## References

- Parent: PP-868, under the epic PP-22
- Blocked by: PP-994 (set model), PP-996 (set links open the wrong set)
- Related: PP-1001 (set page), PP-1000 (Sources rendering), PP-134
