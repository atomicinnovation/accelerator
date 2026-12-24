---
type: "codebase-research"
id: "2026-12-16-PP-998-set-member-routes-and-view"
title: "Set Member Routes and View (PP-998): current code, patterns, tests and prior decisions"
date: "2026-12-16T00:55:16+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-998"
parent: "work-item:PP-998"
relates_to: ["codebase-research:2026-11-24-PP-994-generic-set-model-indexing-and-api", "codebase-research:2026-11-24-PP-996-library-links-to-sets-and-inventories-resolve-wrong"]
topic: "Set Member Routes and View (PP-998)"
tags: ["research", "codebase", "visualiser", "frontend", "router", "set-model", "library-addressing", "search", "related-artifacts", "external-edit-toast"]
revision: "fa47ff3ff2e04c6ad4ab1f12941e2845b50f02c2"
repository: "accelerator"
last_updated: "2026-12-16T00:55:16+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Set Member Routes and View (PP-998): current code, patterns, tests and prior decisions

**Date**: 2026-12-16T00:55:16+00:00
**Author**: Toby Clemson
**Git Commit**: fa47ff3ff2e04c6ad4ab1f12941e2845b50f02c2
**Branch**: PP-1002-topic-view (jj workspace `visualisation-system`)
**Repository**: accelerator

## Research Question

Research the codebase for the work item
`meta/work/PP-998-set-member-routes-and-view.md` (document type: work item,
PP-998). Cover everything a plan for this work item will need: the current
code that the work item touches, the existing patterns to follow, the tests
that exist around it, and any related plans, research or ADRs under `meta/`.

## Summary

Both blockers have landed in code. PP-994's set model is built and validated;
its plan is `done`, though the work item still says `in-progress`. PP-996's
id-based addressing shipped in PR #265; its plan is `done`, though the work
item still says `ready`. PP-998 is therefore almost entirely frontend work, in
`cli/visualiser/frontend`. The server already supplies everything the story
lists as a need from the set model:

- `GET /api/types` exposes each type's set declaration as
  `DocType.set: { root, documentSlots, assetSlots, presentation } | null`.
- `GET /api/sets/:type/:setId` lists a set's root and members (documents and
  assets) with their `setRelativePath`, `title`, `frontmatterState` and
  `etag`, but not their bodies.
- `GET /api/docs/<set directory>/<setRelativePath>` serves a member's body.
  It returns 404 for an asset, an unslotted file and a directory.
- Search rows and related items carry `setId` and `setRelativePath`.
- SSE `doc-changed` carries the member's own project-relative path.

The frontend side is the gap:

- The router has no splat route.
- The resolver `resolveLibraryDocument` reads only the type listing
  `/api/docs?type=`, which holds **roots only**. So neither `LibraryDocView`
  nor `useActiveDocRelPath` can find a member.
- No `/api/sets` fetcher or query key exists. The types are declared but
  unused.
- Search rows link a member to its **set** (the row's `id` and `slug` are the
  set's).
- Related rows link a member by its own `id` or stem, which opens neither the
  set nor the member.
- The resolver still falls back from `id` to the filename stem and then the
  slug. That fallback is what makes `/library/topic-research/manifest`
  resolve. PP-996 left this deliberately for PP-998.

Before planning, three points from the work item need a human decision:

- **The literal route form** is a planning-time open question in the work
  item.
- **The related-items criterion** (a member whose `relates_to` names a plan)
  cannot be met today. The server does not read `relates_to`; that is
  PP-1003, still a draft.
- **The "test-only set doc type" criterion** conflicts with the frontend's
  closed `DocTypeKey` union and the router's `parseParams` redirect.

A smaller mismatch is the title rule for malformed or absent frontmatter. The
criterion wants the filename (`doc.md`); the server serves an H1 or a
humanised stem.

## Detailed Findings

### 1. Routing today (`cli/visualiser/frontend/src/router.ts`)

- Routes are code-based TanStack Router routes. Each is wrapped by
  `withCrumb` (`router.ts:28-45`), which attaches a loader returning
  `{ crumb }` for the breadcrumbs.
- `libraryTypeRoute` is `/$type` (`router.ts:104-114`). Its `parseParams`
  narrows to `DocTypeKey` with `isDocTypeKey` and **redirects an unknown type
  to `/library`**.
- `libraryDocRoute` is the child `/$documentId` (`router.ts:116-120`). Its
  crumb is `params.documentId` and its component is `LibraryDocView`.
- There is no deeper route. A URL like `/library/plans/foo/bar` falls through
  to `routerOptions.defaultNotFoundComponent = CatchAllNotFound`
  (`router.ts:183-186`), which shows "Page not found".
- A member route nested under `libraryDocRoute` would inherit the crumbs
  Library › type › setId automatically, with the set crumb linking to
  `/library/<type>/<setId>`.
  - Breadcrumbs come from `useMatches()` loader crumbs
    (`components/Breadcrumbs/Breadcrumbs.tsx:16-73`).
  - In DEV, it warns for any successful match without a crumb (lines 20-29),
    so the new route must use `withCrumb`.
  - `LibraryDocView` renders no `<Outlet/>`. The existing pattern for a parent
    that hands off to a child route is `LibraryTypeView.tsx:168`
    (`if (params.documentId) return <Outlet />`).
  - A sibling route (not nested) is the alternative, but it would need its
    own parent crumb.
- Templates show the precedence pattern: literal routes are registered
  before the `$type` param route (`router.ts:85-99, 169-172`).

### 2. The addressing module (PP-996) — `src/api/library-document-address.ts`

| Function | Lines | What it does |
|---|---|---|
| `LibraryLink` type | 6-9 | `{ to: "/library/$type/$documentId", params: { type, documentId } }` |
| `documentIdOf` | 15-17 | Returns `id ?? filenameStemOf(relPath)` |
| `libraryLink` | 25-30 | Builds a `LibraryLink` from a document |
| `libraryHref` | 32-35 | Builds a string through the router package's `interpolatePath`, to avoid an import cycle with `router.ts` |
| `displayedIdentifierOf` | 19-23 | Label only |
| `descriptiveSlugOf` | 37-41 | Label only |
| `resolveLibraryDocument(entries, documentId)` | 43-52 | Three passes: `id`, then filename stem, then `slug` |

The resolver order differs from the PP-996 plan text (`id`, slug, stem).
PR #265 changed it so that every link `documentIdOf` emits resolves back to
itself. **Trust the code.**

Why the fallbacks stay:

- They keep slug and stem bookmarks working for non-set types.
- They let documents with no published `id` remain reachable. A non-set `id`
  is withdrawn (set to `null`) while another document of the same type shares
  it (`server/src/indexer.rs:2039-2063`).

A set root, though, always publishes `id == setId`, so a set never needs the
stem or slug pass. **Skipping them for a set type is what makes
`/library/topic-research/manifest` and `/library/design-inventories/inventory`
not-found.** The work item asks for that, keyed on `DocType.set`, not on the
type name.

Callers:

- `LibraryDocView.tsx:75-86` resolves from `useQuery(queryKeys.docs(type))`.
- `use-active-doc-relpath.ts:14-30` does the same, and returns the resolved
  entry's `relPath`, or `undefined` when nothing resolves.
- Neither has access to `/api/types` today. Branching on `DocType.set`
  requires reading `fetchTypes` (`queryKeys.types()`). It is already cached
  app-wide because `RootLayout` queries it.

### 3. The addressing boundary guard

The rules are in `src/api/testing/library-addressing-boundary.ts:12-45`. The
production scan is `src/api/library-addressing-boundary.test.ts:7-32`. It
globs `src/**/*.{ts,tsx}`, excluding tests, `src/test/**`, `**/testing/**`
and `test-fixtures.ts`.

In every module **except** `library-document-address.ts`, it forbids:

- the literal `/library/$type/$`, or a template literal interpolating both
  segments after `/library/`;
- declaring `filenameStemOf` or `fileSlugFromRelPath`;
- `=== documentId` or `documentId ===`, and `.slug === params.x`.

Consequences for the plan:

- **The member link target (e.g. `"/library/$type/$documentId/$"`) and any
  comparison of a URL segment against an entry must live in
  `library-document-address.ts`.**
- `router.ts` may still declare a relative child path such as `path: "/$"`.
- The address module itself must not name `TopicResearch`,
  `DesignInventories`, `topic-research` or `design-inventories` (lines 34-45).
- PP-998's last criterion extends that ban to `router.ts`,
  `LibraryDocView.tsx` and `use-active-doc-relpath.ts`. Extending the guard's
  rule set is the natural way to enforce it.
- None of those three files names a set type today. Every non-test mention of
  the set types is a per-`DocTypeKey` presentation map: labels, glyphs,
  `status-variant.ts:87-88`, tokens, `empty-descriptions.ts` and
  `template-tier.ts`.

### 4. `LibraryDocView` (`src/routes/library/LibraryDocView.tsx`)

- **Props and params (55-73):** takes `type` and `documentId` as props or
  route params, and narrows `type` with `isDocTypeKey`.
- **Data (86-102):**
  - Resolves the entry.
  - `useDocPageData(entry?.relPath)` fetches content and related items.
  - `useDocCluster(entry)` fetches the cluster.
  - `useWikiLinkResolver()`.
- **States (104-131), checked in this order:**
  1. unknown type → alert;
  2. missing id → alert;
  3. list error → `LoadErrorSurface`;
  4. content error → `LoadErrorSurface`;
  5. `!entry && entries.length > 0` → `NotFoundSurface missingDocumentId`.
- **Resolved render (137-254):**
  - title is `entry.title`, with `FrontmatterChips` as the subtitle;
  - aside sections: Related artifacts, File (relPath, etag, size), Cluster;
  - body column: a malformed-header banner when `frontmatterState ===
    "malformed"`, a `FrontmatterTable` when `parsed`, then the markdown body
    with frontmatter stripped (`FRONTMATTER_RE`, 35-38);
  - header actions: Open in editor and Copy path.
- **Reuse for a member.** A member view can reuse this component if the
  resolved "entry" carries what the render uses: `title`, `frontmatter`,
  `frontmatterState`, `relPath`, `path` (absolute, for Open in editor),
  `etag`, `size`.
  - `/api/sets` members carry `title`, `frontmatter`, `frontmatterState`,
    `mtimeMs` and `etag`, but **not `size`, `relPath` or absolute `path`**.
  - `relPath` derives from `set.directory + "/" + setRelativePath`.
  - The absolute path is not served for a member by `/api/sets`. Another
    source: `/api/related/<relPath>` resolves members, and the body fetch
    returns an `ETag`. The plan must decide how Open in editor gets its
    path, or whether the member view omits size and the absolute path.
- **The cluster section** (`useDocCluster`) keys off `clusterKey`, which
  members do not have in the listing. It should settle to "no cluster" for a
  member.
- **Title rule mismatch.** The criterion says a member with malformed or
  absent frontmatter renders "with the filename as its title" (`doc.md`).
  The server's title cascade (`server/src/frontmatter.rs:204-230`,
  `indexer.rs:1981-1986`) is:
  1. a non-blank frontmatter `title`;
  2. the first body `# ` H1 (the body is empty when the closing fence is
     missing);
  3. `humanise_slug(stem)`, e.g. `Doc`.

  So the frontend must override the title when `frontmatterState !==
  "parsed"`, or the server must change. The criterion's fixtures both use
  `a/b/c/doc.md`.
- **Naming.** PP-1002's D12 reserves the word "view" for the served set view
  (`/api/sets/{type}/{setId}/views/{name}`). Code names for PP-998's "member
  view" should avoid that collision.

### 5. Server surface PP-998 consumes (no server change strictly required)

- **Declarations**
  - topic-research (`cli/research-declarations/src/topic.rs:20-33`):
    - root `manifest.md`;
    - document slots `brief.md`, `outline.md`, `synthesis.md`,
      `findings/*.md`, `findings/*.levels/*.md`, `reports/*.md`;
    - presentation `set-page`.
  - design-inventories (`cli/design-declarations/src/inventory.rs:12-21`):
    - root `inventory.md`;
    - asset slot `screenshots/*.png`;
    - **no document slot**;
    - presentation `entry-point`.
  - Matching rules (`cli/corpus/src/set/shape.rs`):
    - `*` matches within one segment and never matches a dot-name;
    - the extension matches case-insensitively in the final segment only;
    - `classify` returns `Root`, `Member(kind)` or `None` (211-220).
- **`/api/types`** (`server/src/doc_type_view.rs:10-103`):
  - `set` is always present, `null` for non-set types.
  - Frontend type: `DocType.set: DocTypeSet | null`
    (`frontend/src/api/types.ts:112-133`). `fetchTypes` turns a missing
    field into `null` (`fetch.ts:109-117`).
- **`/api/docs?type=`** (`server/src/api/docs.rs:29-43`) lists **roots
  only**. Members are filtered by `listed()` (`indexer.rs:288-292,
  1093-1098`). A root carries `id == setId` and `setRelativePath:
  "manifest.md"`.
- **`/api/docs/*path`** (`server/src/api/docs.rs:45-113`) serves an indexed
  member's raw body with an `ETag`.
  - 404 for an asset, an unslotted file, a dot-file, a rootless directory or
    a directory.
  - 403 for any path containing `..`.
  - `fetchDocContent` already encodes each segment (`fetch.ts:167-180`).
- **`/api/sets/:type/:set_id`** (`server/src/api/sets.rs:127-165`).
  Response: `{ set: { type, id, directory, presentation, views[] }, root,
  members[] }`.
  - A member is either a document (`kind: "document"`, `setRelativePath`,
    `title`, `frontmatter`, `frontmatterState`, `mtimeMs`, `etag`) or an
    asset (`kind: "asset"`, `setRelativePath`, `size`, `mtimeMs`).
  - Members are sorted by path. There are no bodies.
  - 400 for an unknown type; 404 for a non-set type or an unknown id.
  - `setId` is percent-decoded exactly once.
  - Frontend types `SetResponse`, `SetSummary` and `SetMember` exist
    (`types.ts:190-216, 402-419`). They are used only by
    `api/testing/server-contract.test.ts`. **No fetcher and no query key
    exist.**
- **Set id rule** (`server/src/indexer/set.rs:132-142, 181-251`):
  - the root's non-empty string frontmatter `id`, else the directory name;
  - when two sets of a type collide, each takes its directory name;
  - a set with an `id` is **not** found by its directory name.
- **Member entries** have `slug: null` and their own frontmatter `id`, unique
  only within the set (`indexer.rs:1954-1956`). This is why the criterion
  addresses members by path.
- **Search** (`server/src/api/search.rs:27-39, 91-104`): a member row has the
  **set's** `id` and `slug` (`link_keys_of`, `indexer.rs:275-286`), but its
  own `relPath` and `setRelativePath`. A member row is dropped when the root
  has no slug.
- **Related** (`server/src/api/related.rs:30-69`, `server/src/related.rs`):
  - full `IndexEntry` rows, so `setId` and `setRelativePath` are present;
  - members appear only through declared linkage;
  - declared linkage is `parent`, `related`, `work_item_id` and a
    `work-item:` target, **all naming work items**;
  - `relates_to` is not read (PP-1003, draft).
- **SSE** (`server/src/sse_hub.rs:15-42`, `change_broadcast.rs:105-237`):
  - `doc-changed { action, docType, path, etag?, timestamp }`, where `path`
    is the member's own project-relative path;
  - an asset event has no `etag`;
  - a member whose frontmatter is **malformed** emits `doc-invalid`, not
    `doc-changed`, so the toast (which listens to `doc-changed` only) will
    not fire for it;
  - there is no `setId` on events.

### 6. Search and related surfaces

- **`SearchResultsPanel.tsx:69-74`** links with
  `libraryLink({ type: r.docType, id: r.id, relPath: r.relPath })`, so a
  member row opens the set.
  - The row key is `${docType}:${relPath||slug}:${mtimeMs}`.
  - `SearchResult` has `setId` and `setRelativePath` (`fetch.ts:257-289`).
  - The fix is to build a member link from `setId` + `setRelativePath` when
    the row is a member. A row is a member when `setRelativePath` is
    non-null and is not the root's filename; `DocType.set.root` gives that
    filename, or compare `relPath` to the set root. This must be done
    through the address module.
- **`RelatedArtifacts.tsx:84, 97`** links with `libraryLink(entry)`.
  - For a member that resolves to the member's own `id` or stem, which
    opens nothing useful. PP-994's plan (line 457) asked for this interim
    gap to be recorded in PP-998; it has not been.
  - Rows are full `IndexEntry` objects with `setId` and `setRelativePath`.
- **Out of scope by the work item:**
  - the activity feed (`use-activity-row-documents.ts`, a permanent
    `relPath` join);
  - lifecycle (sets only);
  - wiki links (never name a member);
  - not-found suggestions (roots only).

### 7. External-edit toast and live refresh

- **`use-external-edit-toast.ts:32-55`** shows a toast when
  `event.type === "doc-changed"`, `event.path === useActiveDocRelPath()`,
  and the event is not self-caused.
  - The message is `` `relPath` was <verb> while you were looking at it. ``
  - So PP-998 only has to make `useActiveDocRelPath` return the member's
    `relPath` on a member URL. When the root is open on the set URL, it
    returns the root's path, so a member's change raises nothing.
- **Invalidation** (`use-doc-events.ts:89-116`): on `doc-changed` and
  `doc-invalid` it invalidates:
  - `types()`;
  - `docs(event.docType)`;
  - `docContent(event.path)`;
  - `lifecycle()`;
  - `lifecycleClusterPrefix()`;
  - `relatedPrefix()`.

  These keys are batched over 50 ms. The member's body refresh works
  through `docContent(relPath)` with no change. **A new `sets` query key
  must be added to this list** (e.g. invalidate by type prefix on every
  event of that `docType`). Otherwise a deleted member never leaves the set
  lookup and the page never reaches not-found.
- **Deletion today.**
  - The `docs(type)` refetch drops the entry, and `content` is gated on
    `entry?.relPath`, so the page reaches `NotFoundSurface`.
  - The content invalidation also refetches a now-404 body. `content.isError`
    is checked *before* not-found (`LibraryDocView.tsx:119-131`).
  - The plan should pin, by test, that a deleted member reaches not-found
    and not the load-error surface.

### 8. Tests that exist around this

All frontend paths are under `cli/visualiser/frontend/`.

**Shared helpers**

- `src/test/router-fixtures.ts`: `setupRouterFixtures()` (spies
  `fetchTypes` → `[]`, plus structure and templates), `buildRouter(url)`
  with the real `routerOptions`, and `waitForPath`.
  - Member tests will need `fetchTypes` to return a set declaration.
- `src/test/router-helpers.tsx:13-55`: a stand-in router with flat routes
  including `/library/$type/$documentId`.
  - **It has no member or splat route.** One must be added so member
    `<Link>`s get real hrefs.
  - The work item names it at line 34.
- `src/api/test-fixtures.ts`: `makeIndexEntry` (set fields `null`).
- There is no MSW. Tests use `vi.spyOn(fetchModule, …)` or
  `vi.stubGlobal("fetch")`.

**Unit test files to extend**

| File | Covers today | What PP-998 needs |
|---|---|---|
| `src/router.test.tsx` | Catch-all "Page not found" at 87-106; loader crumbs at 173-302 | The crumb test at line 222 finds the doc match with `routeId.includes("$documentId")`, which a nested member route id would also match |
| `src/routes/library/LibraryDocView.test.tsx` | Open by id/slug/stem, reserved-char ids, not-found at 166, load errors, malformed banner, related rows | — |
| `src/routes/library/LibraryDocView.smoke.test.tsx` | SSE refetch | — |
| `src/api/use-active-doc-relpath.test.tsx` | Inline router at 44-76 | Its inline router needs the member route |
| `src/components/RootLayout/RootLayout.externalEdit.test.tsx` | Toast; inline router at 111-121; seeds `queryKeys.docs("work-items")` | Its inline router needs the member route |
| `src/api/use-external-edit-toast.test.tsx` | Toast hook | — |
| `src/components/Sidebar/SearchResultsPanel.test.tsx` | Members as rows at 99-131 | Assert member hrefs (none asserted today) |
| `src/components/RelatedArtifacts/RelatedArtifacts.test.tsx` | Set roots by id at 167-220 | Member rows |
| `src/api/library-document-address.test.tsx` | Resolver precedence; `libraryHref` matches a rendered router href at 179-185 | — |
| `src/api/testing/library-addressing-boundary.test.ts` and `src/api/library-addressing-boundary.test.ts` | The boundary guard | — |
| `src/routes/library/recovery/NotFoundSurface.test.tsx` | Not-found surface | — |
| `src/api/use-doc-events.test.ts` | Invalidation per key | The new sets key |
| `src/api/fetch.test.ts` | Set field defaults at 146-155 and 665-700 | The new set fetcher |

**Playwright**

- Config: `playwright.config.ts`. Specs in `e2e/` and `tests/`.
- The server serves `cli/visualiser/server/tests/fixtures/meta`
  (`e2e/start-server.mjs:27,74`).
- **Fixture sets.** `research/topics/prompt-caching-economics/` is the only
  set with document members: `findings/01-cost-model.md` and
  `reports/summary.md`.
  - No member is three directories deep.
  - The design inventories (`2026-05-26-example`, `2026-05-26-ac2-coverage`)
    have no `screenshots/*.png` or `prototype-full/`.
  - The criteria on depth, assets and unslotted paths need new fixtures, or
    must be met at unit level with spied fetches.
- **`e2e/fixture-snapshot.ts:23-33`** restores only work items, `manifest.md`
  and `inventory.md`. A member edit or delete e2e needs member files added
  to the snapshot.
- **`tests/lib/detail-route-slugs.ts:33`** uses `"design-inventories":
  "example"`, a **slug**. It resolves today only through the slug fallback.
  - Once set types resolve by `id` alone, it becomes not-found and must
    change to `2026-05-26-example`.
  - It is consumed by `tests/resolved-styles/fixture-coverage.spec.ts`,
    `eyebrow-unification-resolved.spec.ts` and
    `detail-eyebrow-resolved-colours.spec.ts`.
  - topic-research `prompt-caching-economics` equals its `id`, so it is
    unaffected.
- **`e2e/library-links.spec.ts`**:
  - 14-38: each research set has one listing link;
  - 40-50: the inventory search href is
    `/library/design-inventories/2026-05-26-example`;
  - 119-150: activity rows link to set roots.

**Server tests for the consumed API (pin behaviour, no change expected)**

All under `cli/visualiser/server/`:

- `tests/api_sets.rs`;
- `tests/api_docs.rs:362-500` (member body; asset, unslotted and directory
  404s);
- `tests/api_types.rs:99-152`;
- `tests/api_related.rs:1003-1145`;
- `tests/generic_set_model.rs:141-376` (test-declared `NOTEBOOKS` set end to
  end);
- `tests/sse_e2e.rs:134-290`;
- `tests/frontend_contract.rs:343-415`, which pins `server-contract.json`
  (refresh with `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1`).

Test-only set types exist server-side:

- `DOSSIERS` in `src/test_support.rs:171-192`;
- `JOURNALS` in `tests/common/mod.rs:149-173`;
- `NOTEBOOKS` and `SCRAPBOOKS`.

### 9. The "test-only set doc type" criterion versus the frontend type list

- The frontend's `DocTypeKey` is a closed union with a runtime list
  `DOC_TYPE_KEYS` (`types.ts:4-46`).
- The router's `parseParams` redirects any other type to `/library`.
- ADR-0078 and ADR-0081 keep that static list and say it is **not widened**
  (limited to glyphs and status chips).
- So a frontend test cannot route a brand-new type key "with no change
  outside that declaration".
- **The workable reading:** in frontend tests, spy `fetchTypes` so an
  existing non-set key (e.g. `notes`) is declared as a set with shape
  `a/b/c/*.md`, then assert that the generic behaviour follows. That needs
  no code change outside that declaration.
- **The server-side half** (a declared type indexes and serves members) is
  already covered by `tests/generic_set_model.rs`.

## Code References

Frontend paths are under `cli/visualiser/frontend/`; server paths are under
`cli/visualiser/server/`.

**Frontend: routing and addressing**

- `src/router.ts:28-45` — `withCrumb`
- `src/router.ts:104-120` — `$type` route (with redirect) and
  `$documentId` route
- `src/router.ts:183-186` — catch-all not-found
- `src/api/library-document-address.ts:6-52` — `LibraryLink`,
  `libraryLink`, `libraryHref`, `resolveLibraryDocument` (`id` → stem →
  slug)
- `src/api/use-active-doc-relpath.ts:14-30` — active document `relPath`
  from the URL
- `src/api/use-external-edit-toast.ts:32-55` — toast on matching
  `doc-changed`
- `src/api/testing/library-addressing-boundary.ts:12-45` — boundary rules

**Frontend: view and surfaces**

- `src/routes/library/LibraryDocView.tsx:55-256` — the plain document view
- `src/routes/library/LibraryTypeView.tsx:168` — the `<Outlet/>` hand-off
  pattern
- `src/components/Breadcrumbs/Breadcrumbs.tsx:16-73` — loader-crumb
  breadcrumbs
- `src/routes/library/recovery/NotFoundSurface.tsx:23-103` — not-found
  surface
- `src/routes/library/recovery/CatchAllNotFound.tsx` — router-level
  not-found
- `src/components/Sidebar/SearchResultsPanel.tsx:69-74` — search row link
- `src/components/RelatedArtifacts/RelatedArtifacts.tsx:84,97` — related
  row link

**Frontend: API layer**

- `src/api/types.ts:4-46` — `DocTypeKey`, `DOC_TYPE_KEYS`, `isDocTypeKey`
- `src/api/types.ts:112-216, 402-419` — `DocType.set`, `IndexEntry` set
  fields, `SetResponse` and `SetMember`
- `src/api/types.ts:461-503` — SSE event types
- `src/api/fetch.ts:109-180, 257-315` — `fetchTypes`, `fetchDocs`,
  `fetchDocContent`, `SearchResult`, `fetchRelated`
- `src/api/query-keys.ts:44-74` — query keys (no `sets` key)
- `src/api/use-doc-events.ts:89-116` — SSE-driven invalidation

**Frontend: test helpers and fixtures**

- `src/test/router-helpers.tsx:13-55` — stand-in test router (no splat)
- `tests/lib/detail-route-slugs.ts:33` — inventory slug that breaks under
  id-only set resolution
- `e2e/fixture-snapshot.ts:23-33` — fixture restore scope

**Server and declarations**

- `server/src/api/sets.rs:104-169` — set lookup and response
- `server/src/api/docs.rs:29-113` — listing and body fetch
- `server/src/api/search.rs:27-104` — search rows with set link keys
- `server/src/indexer.rs:275-292, 1954-1986, 2039-2063` — link keys,
  `listed()`, member keys and title, published ids
- `server/src/indexer/set.rs:132-251` — set id and collision settling
- `server/src/change_broadcast.rs:105-237` — SSE payloads (members, assets,
  `doc-invalid`)
- `cli/corpus/src/set/shape.rs:62-229` — slot patterns and `classify`
- `cli/research-declarations/src/topic.rs:20-33` and
  `cli/design-declarations/src/inventory.rs:12-21` — the two set
  declarations

## Architecture Insights

- **Declared data, never type names.** ADR-0078 and ADR-0081 require code
  to branch on what a doc type declares. On the frontend, the one signal is
  `DocType.set` from `/api/types`. PP-998 should read it through
  `queryKeys.types()` wherever it branches: the router or the member
  component, the resolver, `useActiveDocRelPath` and the link builder.
- **One address module.** PP-996 centralised link targets, URL-segment
  comparisons and stems in `library-document-address.ts`, guarded by a
  source-scanning boundary test. Member links and member lookup belong
  there, as extensions of `libraryLink` and `resolveLibraryDocument`; the
  work item asks for exactly this.
- **Two lookups are needed for a member URL:**
  - the set, by its root `id`, from the roots-only type listing, with the
    stem and slug fallback disabled for set types;
  - the member, by `setRelativePath`, from `/api/sets/:type/:setId`. It
    returns 404 for an unknown set, and lists members with their `kind` so
    the frontend can tell an asset from a document.

  The member's `relPath` is `set.directory + "/" + setRelativePath`, which
  is the key the toast, `docContent` and `related` all use. Classifying the
  path against the declaration's slot patterns on the frontend is possible,
  but it would duplicate the server's matcher, including case-insensitive
  extensions. The set response is the authoritative source.
- **The route shape should map mechanically from a set-relative path.**
  PP-1001's set page document uses `href` and `path` values that are
  set-relative paths, never percent-encoded (spec
  `meta/specs/2026-11-24-set-member-api.md:301-305`). PP-134 must be able
  to add an asset route under the same shape.
- **About dropping `.md` from member URLs.** Because slot extensions match
  case-insensitively (ADR-0078, ADR-0082), `x.md` and `x.MD` can both be
  members on a case-sensitive volume. A URL that dropped `.md` could not
  tell them apart.
- **Root on the member route.** The set response includes
  `root.setRelativePath` (e.g. `manifest.md`), so recognising the root's
  path on the member route and rendering the root in place is a lookup, not
  a redirect.

## Historical Context

- `meta/work/PP-994-generic-set-model-indexing-and-api.md`,
  `meta/plans/2026-11-24-PP-994-generic-set-model-indexing-and-api.md` and
  `meta/specs/2026-11-24-set-member-api.md` cover the set model and member
  API as built. The spec is authoritative.
  - Plan line 420 assigns member routes and the member view to PP-998.
  - Plan line 457 asks PP-998 to record the interim related-item gap.
  - Plan line 3362 expected PP-1001 to add the `/api/sets` fetcher; PP-998
    is now the first consumer.
- `meta/plans/2026-11-24-PP-996-library-links-by-document-id.md` and
  `meta/prs/265-description.md` cover `libraryLink`, the resolver and the
  boundary guard. PR #265 reordered the resolver to `id`, stem, slug, and
  left the root-filename URL resolving for PP-998 (PR line 148).
- `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`
  covers the set view endpoint. D12 reserves "view"; D88 percent-encodes
  `setId` in API hrefs.
- **Downstream items:**
  - `meta/work/PP-1001-topic-research-set-page.md` (blocked by PP-998)
    needs the route shape, the member lookup and the plain view as a
    fallback. It replaces not-found with a "removed" state on member
    deletion, but only for set-page types.
  - `meta/work/PP-134-captured-screenshots-section-design-inventories.md`
    adds the asset route under PP-998's shape. Its text does not yet record
    that gate.
  - `meta/work/PP-1000-sources-rendering-in-the-visualiser.md` and
    `meta/work/PP-868-topic-research-set-detail-page.md` are related
    downstream work.
- **ADRs (all accepted):**
  - `ADR-0077` — generic set model;
  - `ADR-0078` — doc types as declared data; case-insensitive extensions;
    the static frontend list stays;
  - `ADR-0079` — doc roots may not overlap;
  - `ADR-0080` — domain declarations crates;
  - `ADR-0081` — a set's owner presents it as a set page document; the
    frontend's type list is not widened;
  - `ADR-0082` — research documents only at exact names.

  No ADR covers library URL shapes or frontend routing.
- `meta/work/PP-1003-related-items-ignore-relates-to.md` (draft) is the
  missing `relates_to` linkage.
- `meta/work/PP-1006` and `meta/work/PP-1007` (drafts) move declarations
  into domain crates, with no wire or frontend effect.

## Related Research

- `meta/research/codebase/2026-11-24-PP-994-generic-set-model-indexing-and-api.md`
- `meta/research/codebase/2026-11-24-PP-996-library-links-to-sets-and-inventories-resolve-wrong.md`
- `meta/research/codebase/2026-12-12-PP-1002-derived-set-response-for-topic-research.md`

## Open Questions

1. **The literal member route form** (the work item's own planning-time
   question). The candidates are:
   - (a) the verbatim set-relative path, e.g. `/library/<type>/x/a/b/c/doc.md`;
   - (b) a kind prefix, e.g. `/library/<type>/x/documents/a/b/c/doc.md`, so
     that PP-134 can add `/assets/...`;
   - (c) with `.md` dropped.

   Evidence favours keeping `.md` (case-insensitive extensions, 1:1 mapping
   with set page `href`s). Under (a), a document and an asset never share a
   path, so one splat could serve both kinds. The answer must be recorded as
   a dated Drafting Notes line in PP-998 before PP-1001 and PP-134 are
   planned.
2. **The related-items criterion cannot be met.** No member can reach a
   plan's related items until `relates_to` is read (PP-1003). The criterion
   could be restated (e.g. a member whose `parent` names a work item, shown
   on that work item's related items), or wait for PP-1003.
3. **The test-only set doc type on the frontend.** The suggested reading is
   to declare an existing `DocTypeKey` as a set through a spied
   `fetchTypes`, because the static key list must not be widened (ADR-0081).
4. **The title for a malformed or absent member.** The criterion wants the
   filename (`doc.md`); the server serves an H1 or a humanised stem. Is the
   override done in the frontend (when `frontmatterState !== "parsed"`), or
   in the server, which would change titles on search, related and
   `/api/sets` too?
5. **Member header metadata.** `/api/sets` members lack `size` and the
   absolute `path` that `LibraryDocView`'s File section and "Open in
   editor" use. The plan must choose a source or drop them for members.
6. **Malformed members and the toast.** A member with malformed frontmatter
   emits `doc-invalid`, so the toast does not fire for it. This matches
   documents today, but it is worth stating in the plan.
7. **Bookkeeping, not decisions:**
   - PP-994's work item status (`in-progress`) and PP-996's (`ready`) lag
     their landed plans;
   - PP-998 should record PP-994's interim related-item gap;
   - PP-134 should record the planning gate on PP-998's route shape.
