---
type: "pr-description"
id: "265"
title: "[PP-996] Link each library document by its id so sets and inventories open the right page"
date: "2026-11-24T18:58:45+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-996"
parent: "work-item:PP-996"
relates_to: ["work-item:PP-994", "work-item:PP-998", "work-item:PP-1003", "work-item:PP-1004"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/265"
pr_number: 265
tags: ["visualiser", "frontend", "server", "library-links", "topic-research", "design-inventories"]
revision: "6ef38f001f02e19e81c71db521b62928c28a17cf"
repository: "accelerator"
last_updated: "2027-01-01T18:23:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-996] Link each library document by its id so sets and inventories open the right page

## Summary

Every visualiser link to a library document now carries a **document id** that
no other document of its type has. The server decides it: the document's own
frontmatter `id` while no other document lays claim to it, otherwise the name
its path gives it. One frontend module builds every library link and resolves
every library URL. Before this PR, links to topic-research sets and design
inventories pointed at `/library/<type>/manifest` or `/library/<type>/inventory`
and opened whichever entry sorted first by path. Links to documents sharing a
slug, such as two reviews of one plan, had the same problem.

## Changes

- **Server, document id:** `IndexEntry.document_id` (`documentId` on the wire)
  is never null. An `id` is withheld when another document of the type has it,
  or would be given that name by its path. The path names a set or inventory by
  its directory, a draft work item as `drafts/<stem>`, and any other document by
  its filename stem. `publish_document_ids` recomputes the ids on `rescan` and
  on every `refresh_one` edit or removal. `frontmatter_id` keeps the file's own
  `id`, served as `frontmatterId`.
- **Server, search rows:** `SearchResultRow` gains `documentId`, `workItemId`
  and `relPath`.
- **Server, activity rows:** `/api/activity` gives each row the `documentId` of
  the document now at its path, or `null` when none is. It is found as the feed
  is read, so every row of a deleted document is unlinked and a changed id is
  followed.
- **Server, paths:** `served_path` is the one forward-slash rule for listings,
  search rows, events and the two sort keys.
- **Address module:** `frontend/src/api/library-document-address.ts` owns
  library addressing. It exports `libraryLink`, `libraryHref` (via the router's
  `interpolatePath`), `resolveLibraryDocument`, `documentsClaiming`,
  `displayedIdentifierOf`, `descriptiveSlugOf` and `legacyDocumentIdOf`, which
  names a document for a server that predates document ids. The resolver tries
  the document id, then the stem, then the slug, in separate passes.
- **Route:** `/library/$type/$fileSlug` becomes `/library/$type/$documentId`.
  `LibraryDocView` and `useActiveDocRelPath` share the resolver.
- **Call sites:** related items, lifecycle cards, wiki links, the type listing,
  search results, kanban cards, activity rows and not-found suggestions all link
  through `libraryLink`. Related items render a router `<Link>`.
- **Labels:** related items, lifecycle cards, search results and suggestions all
  name a document by its work item ID, otherwise by its document id.
- **Shared ids:** a URL holding an `id` that several documents share says so and
  links each of them.
- **Not-found page:** suggestions match a document id as well as a slug, and a
  slug that the missing id wraps in a date, a number or a suffix. The copy and
  the code no longer call the value a slug.
- **Activity feed:** it fetches only its own five rows, and refetches them on
  each change. A change that lands during the first load restarts that load.
- **Search cache:** a document change marks past search results stale.
- **Boundary test:** `api/library-addressing-boundary.test.ts` scans production
  modules. It fails if any module but the address module builds a
  `/library/<type>/<document>` target, defines a stem helper, or compares a URL
  segment with an entry. `api/path-utils.ts` is deleted.
- **Fixtures and e2e:** the four topic-research manifests and two design
  inventories get a quoted `id` equal to their directory name. The new
  `e2e/library-links.spec.ts` covers listings, search, shared-slug reviews and
  activity rows after on-disk edits. Snapshot logic moves to
  `e2e/fixture-snapshot.ts`, which refuses a snapshot naming an unknown file
  before writing anything.
- **Template:** `templates/design-inventory.md` now asks for `{directory-name}`
  as the `id`, matching what `inventory-design` writes.
- **Records:** PP-1004 is abandoned, since this PR does its work. The plan gains
  a section on what the reviews changed.

## Context

- Work item:
  `meta/work/PP-996-links-to-a-research-set-or-design-inventory-open-the-wrong.md`
- Research:
  `meta/research/codebase/2026-11-24-PP-996-library-links-to-sets-and-inventories-resolve-wrong.md`
- Plan: `meta/plans/2026-11-24-PP-996-library-links-by-document-id.md`
- Validation:
  `meta/validations/2026-11-24-PP-996-library-links-by-document-id-validation.md`
  (result: pass; it describes the first version, before the review changes)
- Review: `meta/reviews/prs/265-review-1.md`. A second review, by the author,
  led to the changes from document ids on the server onwards.
- This PR is the bottom of a stack: #271, #293, #296, #299, #304 and #311 build
  on it.

## Testing

- [x] On this branch, rebased onto `main`: `mise run check`, `pup:check`,
      `public-api:check`, 2,810 frontend unit tests, and the visualiser unit and
      integration lanes all pass. `mise run` exits 0 end to end at the top of
      the stack (#311), which contains this branch. It also exited 0 on this
      branch itself before the last rebases onto `main`.
- [x] Each code change in the second review was test-first. The three tests
      added for existing behaviour (an id beating a stem, the first-load race,
      and a document page leaving its type unseen) were each seen to fail with
      the code they cover broken.
- [x] Edge cases covered by unit tests:
  - ids shared within a type (withheld), shared across types (kept), and
    restored after an edit or delete
  - an `id` equal to another set's directory name or another document's stem
    (withheld)
  - a work item and its copy in `drafts/` with the same filename and `id`
  - unquoted numeric and malformed frontmatter ids (the path names the document)
  - an id beating another entry's stem or slug, and a stem beating a slug
  - a document whose id holds space, `?`, `#`, `/` and `%` opening at its
    `libraryHref`
  - listings, search rows and activity rows from a server that predates document
    ids
- [x] Recomputing every document id takes 2.0 ms for this repository's 2,172
      documents and 8.0 ms for 10,000, in a release build
- [ ] Hover and focus feel of linked and unlinked activity rows in a real
      browser under `mise run dev`

## Notes for Reviewers

- **Old URLs mostly keep working.** Slug and stem URLs resolve through the later
  passes. A slug or stem that equals another document's id opens that other
  document, and a slug that equals another document's stem opens the document
  with that stem.
- **Documents whose `id` differs from their stem change canonical URL**
  (`ADR-0001`, `0042`). An unquoted numeric `id` is not used, so that document
  is named by its stem without warning.
- **Copying a file withholds its `id` from both copies.** A page open at that id
  then shows the shared-id page until one of them gets its own `id`.
- **A set's own `id` still comes before its directory name.** ADR-0077, which
  lands with #271, records the same order.
- **`/library/topic-research/manifest`** still opens the first set by path.
  Making it not-found, and set member routes, are PP-998.
- **Three e2e URL expectations changed** because the listing and kanban now link
  by document id: `navigation.spec.ts` expects
  `/library/root-cause-analyses/2026-06-10-example-rca` and
  `/library/plans/2026-01-01-first-plan`, and `kanban-click-vs-drag.spec.ts`
  expects `/library/work-items/0001`.
- **The boundary test is textual.** A stem helper declared as a class member, or
  a route param destructured under another name, would pass.
- **`relates_to` draws no related item.** That gap is PP-1003, not this PR.
