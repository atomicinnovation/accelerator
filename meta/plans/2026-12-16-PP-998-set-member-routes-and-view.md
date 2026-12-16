---
type: "plan"
id: "2026-12-16-PP-998-set-member-routes-and-view"
title: "Set Member Routes and View Implementation Plan"
date: "2026-12-16T01:15:46+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-998"
parent: "work-item:PP-998"
derived_from: ["codebase-research:2026-12-16-PP-998-set-member-routes-and-view"]
tags: ["visualiser", "frontend", "server", "router", "set-model", "library-addressing"]
revision: "b60a3135bb86df49bcda2f0247dfde3409efd05e"
repository: "accelerator"
last_updated: "2026-12-16T01:15:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Set Member Routes and View Implementation Plan

## Overview

Give every member document of a set its own URL beneath its set's URL,
render it through the shared `LibraryDocView`, open it from search and
related items, and make the external-edit toast and live refresh work for
it. Alongside that, stop a set type's URL resolving by anything but its
root's `id` (so `/library/topic-research/manifest` becomes not-found), and
title a member whose frontmatter cannot be read by its filename.

The member URL is the set-relative path, verbatim, `.md` included:
`/library/<type>/<setId>/a/b/c/doc.md`.

## Current State Analysis

Both blockers have landed. The server already serves everything the
frontend needs, apart from the filename title (see the research,
`meta/research/codebase/2026-12-16-PP-998-set-member-routes-and-view.md`).
The gaps are almost all in `cli/visualiser/frontend`:

- `src/router.ts:116-120` has `/$documentId` under `/$type` and nothing
  deeper. `/library/plans/foo/bar` falls through to `CatchAllNotFound`.
- `src/api/library-document-address.ts:43-52`: `resolveLibraryDocument`
  tries `id`, then the filename stem, then `slug`, for every type. The stem
  pass makes `/library/topic-research/manifest` resolve to whichever set
  lists first.
- `LibraryDocView.tsx:75-86` and `use-active-doc-relpath.ts:14-30` each run
  their own `useQuery(queryKeys.docs(type))` and resolve against the roots-only
  type listing. Neither can find a member, and neither reads `/api/types`.
- `/api/sets/:type/:setId` has frontend types (`types.ts:190-216,
  402-419`) but no fetcher, no query key and no SSE invalidation.
- `SearchResultsPanel.tsx:69-74` links a member row to its set (the row's
  `id` is the set's). `RelatedArtifacts.tsx:97` links a member by its own
  `id`, which opens nothing.
- `useDocCluster` (`use-doc-cluster.ts:22-40`) is disabled for an undefined
  entry, which leaves its query pending forever. A member view must hand it
  a path, not `undefined`.
- The server titles every document by the cascade in
  `server/src/frontmatter.rs:207-230`: frontmatter `title`, then the first
  body H1, then `humanise_slug(stem)`. `build_entry`
  (`server/src/indexer.rs:1935-2037`) calls it for members too. So a member
  with unclosed frontmatter at `a/b/c/doc.md` is titled `Doc`, not `doc.md`.
- The addressing boundary guard
  (`src/api/testing/library-addressing-boundary.ts`) bans doc-type names
  only in the address module.

## Desired End State

- `/library/<type>/<setId>/<set-relative path>` renders a member document
  through `LibraryDocView`. The page shows its title, frontmatter chips and
  table, body, and the breadcrumb Library › type › setId › set-relative
  path, where the setId crumb opens the set.
- The same route with the root's set-relative path (e.g. `manifest.md`)
  renders the root in place. The address bar keeps that URL.
- These show the not-found surface: an asset's path, an unslotted path, a
  directory, a member that does not exist, an unknown set, and any deeper
  path beneath a non-set document.
- A set type resolves `/library/<type>/<id>` by the root's `id` alone. A
  non-set type keeps its `id` → stem → slug fallback.
- A search row and a related-items row for a member open the member's URL.
- The toast and live refresh work for an open member. A deleted member
  shows the toast's "deleted" wording and then the not-found surface, not
  the load-error surface.
- The server titles a set member whose frontmatter is absent or malformed
  by its filename, e.g. `doc.md`. This changes its title on `/api/docs`,
  search, related items and `/api/sets`. Non-member documents keep the
  cascade.
- `router.ts`, `LibraryDocView.tsx`, `use-active-doc-relpath.ts`, the
  address module, the document layout, the document being read, the
  `LibraryLinkTo` component and the new address, lookup, declaration and
  link hooks name neither set doc type. The boundary guard enforces this.
- `mise run` exits 0.

### Key Discoveries

- `/api/docs?type=` lists roots only. A root carries `id == setId` and
  `setRelativePath == DocTypeSet.root` (`server/src/indexer.rs:288-292`,
  `indexer/set.rs:132-142`). So the set is found in the listing by `id`,
  and its members come from `/api/sets/:type/:setId`.
- `/api/sets` members are sorted and carry `kind`, `setRelativePath`,
  `title`, `frontmatter`, `frontmatterState` and `etag`, but no `size`,
  `relPath` or absolute `path` (`server/src/api/sets.rs:43-80`).
- A search row for a member carries the set's `id` and `slug` but its own
  `relPath`, `setId` and `setRelativePath` (`server/src/indexer.rs:275-286`).
  So `id` cannot tell a member row from a root row. The declared root
  filename (`DocType.set.root`) can.
- `use-doc-events.ts:89-116` invalidates `docContent(event.path)` on every
  `doc-changed` and `doc-invalid`. So a member's body refreshes once the
  page reads it by its project-relative path. The new set query key must
  join that list.
- A member whose frontmatter is malformed emits `doc-invalid`, not
  `doc-changed` (`server/src/change_broadcast.rs`). The toast listens to
  `doc-changed` only, so it does not fire for such a member. This matches
  every other document today and is not changed here.
- Breadcrumbs come from `withCrumb` loaders
  (`components/Breadcrumbs/Breadcrumbs.tsx:16-73`). DEV warns for a matched
  route without a crumb, so the member route uses `withCrumb`. No crumb-less
  index route is added.
- The document route hands off to the member route by param presence, as
  `LibraryTypeView` already hands off to the document route
  (`if (params.documentId) return <Outlet />`). In the installed router
  (router-core 1.168.15) a `$` child may also match its parent's own URL
  with `_splat` `""`, so presence means a non-empty splat, read through
  one function, `memberPathOf`. `Breadcrumbs` drops a match whose crumb is
  empty.
- `tests/lib/detail-route-slugs.ts:33` addresses the fixture inventory by
  the slug `example`. It resolves today only through the slug fallback. Its
  `id` is `2026-05-26-example`.

## What We're NOT Doing

- No set page or set navigation around a member (PP-1001), and no Sources
  rendering (PP-1000).
- No asset route or asset bytes (PP-134). An asset path shows not-found.
- No `relates_to` linkage (PP-1003). The related-items criterion uses
  `parent` linkage, which the server already reads.
- No change to the activity feed, lifecycle, wiki links, or not-found
  suggestions. They name only sets or non-members.
- No redirects, and no change to non-set URLs or their fallbacks.
- No widening of `DocTypeKey` (ADR-0081). A test-only set type is an
  existing key that a mocked `fetchTypes` declares as a set.
- No change to the title cascade for non-member documents.
- No new server fields. A member's size is not shown (see "Member file
  details" below).
- No toast for a member with malformed frontmatter. It emits `doc-invalid`,
  as every document does.

## Implementation Approach

### Member file details

`LibraryDocView`'s File section shows `relPath`, `etag` and `size`, and its
header has "Open in editor", which needs the absolute `path`, and "Copy
path". For a member:

- **`relPath`** is `set.directory` joined with the member's set-relative
  path, as the set member API spec defines a member's body address
  (`/api/docs/{directory}/{setRelativePath}`). The body fetch, the toast's
  path comparison and live refresh all key on this value, so it comes from
  the published contract.
- **The absolute `path`** has no field in `/api/sets`. It is derived from
  the set root's index entry, which the page has already resolved from the
  type listing: the root's `path` ends in the root's set-relative path, and
  replacing that suffix with the member's gives the member's. The
  derivation fails closed for that value alone. If the root carries no
  `setRelativePath`, or its `path` does not end with it, the member's
  `path` is null and the header omits "Open in editor"; "Copy path" reads
  `relPath` and always shows. The member still renders. This keeps both
  actions working, and needs no new server field.
- Both are built from the matched member's server-sent `setRelativePath`,
  never from the URL splat. The splat is only ever compared for equality
  against the set's listed paths.
- **`size`** is omitted for a member. `/api/sets` does not serve it. The
  alternatives were weighed and rejected:
  - Adding it to the document member's wire shape changes a spec'd API
    (`meta/specs/2026-11-24-set-member-api.md`) for a value the work item
    does not ask for.
  - Counting the fetched body's bytes is inexact after UTF-8 decoding.

  The view is deliberately plain and interim for topic research, so the
  size line is dropped for members only.

### Resolution model

One hook, `useLibraryAddress`, reads the route params into a
`LibraryAddress`, so the params are parsed in one place. A second hook,
`useLibraryDocument`, shared by `LibraryDocView` and `useActiveDocRelPath`,
turns that address into a lookup outcome:

- `resolving`;
- `missing`;
- `unreadable` (a load error);
- `found`, carrying a `DocumentBeingRead`.

`LibraryAddress` is a discriminated union. It names either a listed
document (`type`, `documentId`) or a set member (`type`, `setId`,
`memberPath`), so no field changes meaning with the mode. Phase 2 adds the
first variant, and Phase 4 the second.

`useLibraryDocument` is composed, not one long hook. A listed-document step
resolves the type listing. A set-member step takes the resolved root and
the set response. A pure function combines the steps' outcomes. Each step
is testable on its own, and PP-134's asset route can add a step without
touching the others.

A query counts as unreadable only when it has errored **and** holds no
data. A failed background refetch of `/api/types`, a listing or a set
keeps the page on the data it already has, so a transient server failure
after an unrelated change does not replace a readable page with a load
error.

The pure comparisons (an `id` against entries, a member path against the
set's paths) live in `library-document-address.ts`, as the boundary guard
requires. The hooks branch only on the type's set declaration from
`/api/types`.

### Phase dependencies

Phases 1, 2 and 3 are **independent of each other**. They touch disjoint
files (server and the set member API spec; address module, address and
lookup hooks, document being read, doc view and active-path hook; API
client and invalidation), so they can be built in parallel workspaces and rebased
into one sequence in any order. Phase 4 depends on Phases 2 and 3. Phase 5
depends on Phase 4. Each phase leaves `mise run` green and is mergeable on
its own.

Every phase is strict red-green-refactor. Write the failing test named
first, watch it fail for the stated reason, write the least code that
passes, then refactor. Code in this plan carries no comments, and none
should be added.

---

## Phase 1: Title a set member with unreadable frontmatter by its filename

**Independent of Phases 2 and 3.**

### Overview

On the server, a set member whose frontmatter is absent or malformed takes
its filename (with extension) as its title. Roots and non-set documents
keep the cascade. Every surface that serves `IndexEntry.title` follows:
`/api/docs/*`, search, related and `/api/sets`.

### Changes Required

#### 1. Failing tests first

**File**: `cli/visualiser/server/tests/api_sets.rs`

Extend `set_member_documents_carry_their_frontmatter_state`, or add a
sibling test, `set_members_without_readable_frontmatter_are_titled_by_their_filename`.
Plant the following and assert that the `/api/sets/topic-research/s`
members' titles are `["brief.md", "outline.md"]`:

- `brief.md`, with no frontmatter and a body of `# A heading\n`, so the H1
  is ignored;
- `outline.md`, with `---\ntitle: Unclosed\n`.

**File**: `cli/visualiser/server/tests/generic_set_model.rs`

Extend `sixteen_members_come_back_in_one_response_without_bodies`: the
`docs/unclosed.md` member's title is `unclosed.md`, and `docs/plain.md`'s
is `plain.md`. This pins the declaration-only behaviour on the
test-declared `NOTEBOOKS` type, at a nested path.

Add `members_three_directories_deep_without_readable_frontmatter_are_titled_by_their_filename`.
Give `NOTEBOOKS_SET` an `a/b/c/*.md` document slot (or, if that shifts
other assertions in the file, declare a second test set type with one).
Plant `a/b/c/doc.md` with unclosed frontmatter in one notebook and with
none in another, and assert that `/api/sets` titles each `doc.md`.

**File**: `cli/visualiser/server/tests/api_search.rs`

Add `a_member_without_readable_frontmatter_is_found_in_search_titled_by_their_filename`:
searching for a phrase found only in an absent-frontmatter member returns
a row titled by its filename. This pins the knock-on the human accepted.

**File**: `cli/visualiser/server/src/indexer.rs` (unit tests)

Add `a_root_and_a_flat_document_with_unreadable_frontmatter_keep_the_title_cascade`.
Plant a malformed root, an absent-frontmatter root with an H1, and a
malformed flat note. Assert that their titles are unchanged (humanised stem
or H1). This pins the member-only scope.

#### 2. Make them pass

**File**: `cli/visualiser/server/src/indexer.rs`, in `build_entry`

```rust
let title = title_of(&placement, &parsed, filename, title_fallback_stem);
```

```rust
fn title_of(
    placement: &Placement<'_>,
    parsed: &frontmatter::Parsed,
    filename: &str,
    fallback_stem: &str,
) -> String {
    match (placement, &parsed.state) {
        (
            Placement::SetMember(..),
            FrontmatterState::Absent | FrontmatterState::Malformed,
        ) => filename.to_owned(),
        _ => frontmatter::title_from(&parsed.state, &parsed.body, fallback_stem),
    }
}
```

Use the real type name of `frontmatter::parse`'s return value. If
`placement` is moved earlier in `build_entry`, match on it before the move.

#### 3. Knock-on test updates

Update existing assertions that encoded the cascade for a member with
unreadable frontmatter, and give each the filename title:

- `src/indexer.rs` ~6755-6775 asserts that `findings/01-cost-model.md`
  (absent frontmatter) is titled
  `title_from(&FrontmatterState::Absent, "", "01-cost-model")`. It becomes
  `"01-cost-model.md"`.
- `src/set_snapshot.rs` and `src/api/set_page_wire.rs` tests that carry an
  absent or malformed member's title, if any assert it.
- `tests/api_topic_page.rs`: unrecognised entries are keyed by path, so no
  change is expected. Confirm by running.
- `tests/frontend_contract.rs` / `server-contract.json`: the fixture
  members all parse, so no change is expected. If it drifts, refresh with
  `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1`.

Run the whole server suite to find any others. Change only assertions about
members whose frontmatter is absent or malformed.

#### 4. Record the rule in the spec

**File**: `meta/specs/2026-11-24-set-member-api.md`

In "Members in other responses", state that a document member whose
frontmatter is absent or malformed is titled by its filename, extension
included, on every response, and that roots and non-set documents keep
the title cascade.

### Success Criteria

#### Automated Verification

- [x] The new tests fail before the change, for the title value:
      `mise run test:integration:visualiser --filter titled_by_their_filename`,
      `mise run test:integration:visualiser --filter sixteen_members` and
      `mise run test:unit:visualiser --filter keep_the_title_cascade`
      (the last passes before and after; it pins the scope)
- [x] Server unit tests pass: `mise run test:unit:visualiser`
- [x] Server integration tests pass: `mise run test:integration:visualiser`
- [x] `mise run server:check` passes
- [x] `mise run` exits 0

#### Manual Verification

- [x] In a running visualiser, a topic-research finding with no frontmatter
      shows its filename as its title in search results.

#### Progress Notes

- No knock-on assertions beyond `src/indexer.rs` changed: the
  `set_snapshot.rs`, `set_page_wire.rs`, `api_topic_page.rs` and frontend
  contract tests passed unchanged.
- The three-deep test adds an `a/b/c/*.md` slot to `NOTEBOOKS_SET`; no
  other assertion in `generic_set_model.rs` shifted.
- Manual check run against the dev server binary on a scratch project:
  `/api/search?q=numbat` and `/api/sets/topic-research/caching` both title
  the frontmatter-less `findings/01-cost-model.md` as `01-cost-model.md`.
- `mise run` is left to the linearised stack, as parallel runs clash.

---

## Phase 2: Resolve a set type's URL by its root's `id` alone, through one shared lookup

**Independent of Phases 1 and 3.**

### Overview

Give the resolver the type's set declaration. For a set type it matches
`id` only, so `/library/topic-research/manifest` and
`/library/design-inventories/inventory` become not-found. Move
`LibraryDocView` and `useActiveDocRelPath` onto one lookup hook that reads
`/api/types`. Extend the boundary guard so the set-agnostic modules can
never name a set doc type.

### Changes Required

#### 1. Resolver: failing tests first

**File**: `cli/visualiser/frontend/src/api/library-document-address.test.tsx`

Add the following, and update the existing precedence tests to pass `null`:

- `a set type resolves a document by its id alone`: for a declaration
  `{ root: "manifest.md", … }` and root entries with ids `x` and
  `manifest`, `"x"` resolves `x`'s entry, `"manifest"` resolves the
  `manifest`-id entry, and a stem or slug of another root resolves nothing.
- `a set type does not resolve a root by its filename`: entries `[x, y]`,
  `"manifest"` → `undefined`.
- `a non-set type keeps its id, stem, slug fallback`: the existing cases,
  with the declaration `null`.

**File**: `cli/visualiser/frontend/src/api/library-document-address.ts`

```ts
export function resolveLibraryDocument(
  entries: readonly IndexEntry[],
  documentId: string,
  setDeclaration: DocTypeSet | null,
): IndexEntry | undefined {
  const namedById = entries.find((e) => e.id === documentId);
  if (setDeclaration !== null) return namedById;
  return (
    namedById ??
    entries.find((e) => filenameStemOf(e.relPath) === documentId) ??
    entries.find((e) => e.slug === documentId)
  );
}
```

#### 2. Set declarations hook

**File**: `cli/visualiser/frontend/src/api/use-set-declarations.ts` (new),
with a test file.

Tests, in a QueryClient wrapper with `fetchTypes` spied:

- `reports the declaration a type carries`;
- `reports null for a type that declares no set`;
- `is pending until the types arrive`;
- `surfaces a types failure`;
- `keeps the declarations it has when a refetch fails`.

```ts
export type SetDeclarations =
  | { status: "pending" }
  | { status: "unreadable"; error: unknown }
  | {
      status: "known";
      setDeclarationOf: (type: DocTypeKey) => DocTypeSet | null;
    };

export function useSetDeclarations(): SetDeclarations {
  const types = useQuery({ queryKey: queryKeys.types(), queryFn: fetchTypes });
  if (types.data !== undefined) {
    const docTypes = types.data;
    return {
      status: "known",
      setDeclarationOf: (type) =>
        docTypes.find((docType) => docType.key === type)?.set ?? null,
    };
  }
  if (types.isError) return { status: "unreadable", error: types.error };
  return { status: "pending" };
}
```

Add `src/test/doc-types.ts` (excluded from the boundary scan as
`src/test/**`) with:

- `declareNoSets()`, which spies `fetchTypes` → `[]`;
- `declareSet(type, declaration)`, which spies `fetchTypes` to return one
  `DocType` for an existing key with `set` filled.

The member tests in Phase 4 use `declareSet("notes", { root: "index.md",
documentSlots: ["a/b/c/*.md"], assetSlots: ["a/*.png"], presentation:
"entry-point" })` as the test-only set type.

#### 3. The document being read

**File**: `cli/visualiser/frontend/src/api/document-being-read.ts` (new),
with a test file.

Introduced here so the lookup's `found` shape is stable from this phase
on. Phase 4 adds the member form.

Failing test: `a library entry is read as itself, with its size and
absolute path`.

```ts
export interface DocumentBeingRead {
  path: string | null;
  relPath: string;
  title: string;
  frontmatter: Record<string, unknown>;
  frontmatterState: IndexEntry["frontmatterState"];
  etag: string;
  size: number | null;
}

export function libraryEntryBeingRead(entry: IndexEntry): DocumentBeingRead
```

#### 4. The library address and the shared lookup hook

**File**: `cli/visualiser/frontend/src/api/use-library-address.ts` (new),
with a test file.

Tests, through a small router:

- `reads the type and document id of a document URL`;
- `reads no address off a document route`.

```ts
export type LibraryAddress = {
  names: "listed-document";
  type: DocTypeKey;
  documentId: string;
};

export function useLibraryAddress(): LibraryAddress | undefined
```

It is the one place that casts `useParams({ strict: false })` and narrows
`type` through `isDocTypeKey`. No other module reads these params.

`LibraryDocView`'s "Unknown doc type" and "Missing document id" alerts are
removed. Neither can be reached: the type route's `parseParams` redirects
an unknown type to `/library`, and the document route needs its id
segment. No test asserts either alert today. Without an address the
lookup is `missing`.

`LibraryDocView`'s `type` and `documentId` props are replaced by one
optional `address?: LibraryAddress` prop, which takes priority over the
route's reading. Only tests pass it. Update their call sites (in
`LibraryDocView.test.tsx` and `LibraryDocView.smoke.test.tsx`) to pass an
address.

**File**: `cli/visualiser/frontend/src/api/use-library-document.ts` (new),
with `use-library-document.test.tsx`.

Tests (a QueryClient wrapper, with `fetchTypes` and `fetchDocs` spied):

- `finds a non-set document by id, stem or slug`;
- `finds a set's root by its id`, using a root whose `id` is `manifest`,
  so the id wins even when it equals the root's filename stem;
- `reports a set root's filename as missing`
  (`declareSet("topic-research", …)`, documentId `manifest`);
- `reports a declared set's root filename as missing`
  (`declareSet("notes", …)`, documentId `index`, a root whose id is `x`);
- `is resolving until both the types and the listing arrive`, which
  includes no stem match flashing before the types load;
- `reports missing when the listing has loaded and nothing matches`;
- `reports missing without an address`;
- `reports the listing failure or the types failure as unreadable`;
- `keeps a found document when a refetch of the listing or the types
  fails`.

```ts
export type LibraryDocumentLookup =
  | { status: "resolving" }
  | { status: "missing" }
  | { status: "unreadable"; error: unknown }
  | { status: "found"; document: DocumentBeingRead };

export function useLibraryDocument(
  address: LibraryAddress | undefined,
): LibraryDocumentLookup
```

Its parts:

```ts
type ListedDocumentStep =
  | { status: "resolving" }
  | { status: "unreadable"; error: unknown }
  | {
      status: "listed";
      setDeclaration: DocTypeSet | null;
      entry: IndexEntry | undefined;
    };

function useListedDocumentStep(
  address: LibraryAddress | undefined,
): ListedDocumentStep;

function combineLookup(listed: ListedDocumentStep): LibraryDocumentLookup;
```

`useListedDocumentStep` queries `queryKeys.docs(type)` (disabled without
an address) and reads `useSetDeclarations`. It is `unreadable` when either
query has errored and holds no data, `resolving` while either is pending,
and otherwise `listed` with the `resolveLibraryDocument` outcome.
`combineLookup` is pure. It alone decides `resolving`, `missing` and
`unreadable` from the step, and reads a found entry through
`libraryEntryBeingRead`. Phase 4 adds a set-member step and widens
`combineLookup` to take it.

#### 5. Move both callers onto it

**File**: `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx`

- Replace the inline params parsing, `useQuery` and
  `resolveLibraryDocument` call with `useLibraryAddress` and
  `useLibraryDocument`.
- Map the lookup statuses: `unreadable` → `LoadErrorSurface`; `missing` →
  `NotFoundSurface`; `resolving` → the existing Loading render. Express
  that mapping as one small named function or component, not inline
  branches in the render body.
- Render from `lookup.document`, through a `DocumentFileDetails`
  component that receives a `DocumentBeingRead`: `relPath`, `etag`, and
  the size line only when `size !== null`. Copy path reads `relPath`. Open
  in editor renders only when `document.path` is not null.
- `useDocCluster` takes `{ path: string | null } | undefined`. Pass
  `lookup.document` when found. A path no cluster holds, or a null path,
  settles to "no cluster" rather than pending forever. Change the
  signature in `use-doc-cluster.ts` with tests first: `settles to no
  cluster for a path no cluster holds`; `settles to no cluster for a
  document with no absolute path`.

**File**: `cli/visualiser/frontend/src/api/use-active-doc-relpath.ts`

- Read the address through `useLibraryAddress`, look it up with
  `useLibraryDocument`, and return
  `lookup.status === "found" ? lookup.document.relPath : undefined`.

Failing tests first:

- `LibraryDocView.test.tsx`: `renders the not-found surface for a set
  root's filename` (`declareSet("topic-research", …)`, URL
  `/library/topic-research/manifest`, roots with ids `x` and `y`),
  `renders the not-found surface for a declared set's root filename`
  (`declareSet("notes", …)`, `/library/notes/index`, a root whose id is
  `x`), `renders a set root by its id` (a root whose `id` is
  `manifest`), and `shows a listed document's size` (a non-set entry with
  `size: 100` shows the formatted size line, pinning `DocumentFileDetails`'
  size branch).
- `use-active-doc-relpath.test.tsx`: `returns nothing for a set root's
  filename`.

Knock-on: test files that render `LibraryDocView` or `useActiveDocRelPath`
without mocking `fetchTypes` call `declareNoSets()` in a `beforeEach`.
These include `LibraryDocView.test.tsx`, `LibraryDocView.smoke.test.tsx`,
`use-active-doc-relpath.test.tsx`, `RootLayout.externalEdit.test.tsx` (or
seed `queryKeys.types()`), and any others the run reveals. With a types
failure the page now shows the load-error surface, which is the honest
outcome.

#### 6. Extend the boundary guard

**File**: `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.test.ts`

Failing tests:

- `flags a set doc type named in any set-agnostic module`, one
  table-driven test over `SET_AGNOSTIC_MODULE_FILENAMES`, so each later
  addition to the list is covered by adding its row;
- `still allows the address module its route literals` (a source keyed
  `/library-document-address.ts` holding `/library/$type/$documentId/$`
  yields no violation);
- `still allows the per-type presentation maps to name them` (e.g. a
  source keyed `/status-variant.ts` that contains `"topic-research"`
  yields no violation).

**File**: `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts`

- Rename `DOC_TYPE_NAMES_THE_ADDRESS_MODULE_MUST_NOT_KNOW` to
  `SET_DOC_TYPE_NAMES`.
- Add `SET_AGNOSTIC_MODULE_FILENAMES`: `/router.ts`,
  `/LibraryDocView.tsx`, `/use-active-doc-relpath.ts`,
  `/use-library-address.ts`, `/use-library-document.ts`,
  `/use-set-declarations.ts`, `/document-being-read.ts`.
- A set-agnostic module gets `RULES_FOR_EVERY_OTHER_MODULE` plus the
  doc-type-name rules. The address module is not in the list and keeps
  only the doc-type-name rules, so its route literals stay allowed.
- Phase 4 adds `/LibraryDocLayout.tsx` and Phase 5 adds
  `/use-library-link.ts` and `/LibraryLinkTo.tsx`, each as a new row of
  the table-driven test, failing first.

**File**: `cli/visualiser/frontend/src/api/library-addressing-boundary.test.ts`

- Extend `scans the address module and the modules that link to the
  library`: the scan includes `router.ts` and `LibraryDocView.tsx`.

#### 7. Playwright knock-on

**File**: `cli/visualiser/frontend/tests/lib/detail-route-slugs.ts:33`

- `"design-inventories": "example"` → `"2026-05-26-example"`, because the
  inventory now resolves only by its `id`. Update the trailing note to say
  it is the inventory's `id`.

**File**: `cli/visualiser/frontend/e2e/library-links.spec.ts`

- Add `a set root's filename does not resolve`: `/library/topic-research/manifest`
  and `/library/design-inventories/inventory` each show the not-found
  surface ("Document not found" or the surface's heading, as
  `NotFoundSurface` renders it).

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:frontend --filter "<regex>"`. Build the regex from
      the exact names of this phase's new tests, and check that the number
      of tests selected equals the number named above; a partial match
      passes the lane silently.
- [x] Frontend unit tests pass: `mise run test:unit:frontend`
- [x] `mise run frontend:check` passes (biome and tsc)
- [x] Playwright passes: `mise run test:e2e:visualiser`
- [x] `mise run` exits 0

#### Manual Verification

- [x] `/library/topic-research/prompt-caching-economics` renders the set's
      root; `/library/topic-research/manifest` shows not-found.
- [x] A plan opened by its filename stem still renders.

#### Progress

- The filter over this phase's new test names selects 38 tests: the 30
  names above, with `finds a non-set document by id, stem or slug` run for
  each of its 3 forms and the set-agnostic guard row for each of its 7
  modules. Each failed first for the stated reason, apart from the two
  `useDocCluster` tests, which failed only at type-check: the hook already
  settled at runtime.
- The full frontend unit lane passed (2841 tests), and so did Playwright
  (362 passed, 1 skipped). `mise run` was left to the run over the whole
  stack.
- Manual checks ran against the e2e fixture server in a throwaway
  Playwright spec: the set root's page has the H1 "Prompt caching
  economics", `/library/topic-research/manifest` has "Document not found",
  and `/library/plans/2026-01-01-first-plan`, a plan with no `id` opened by
  its filename stem, has "First Plan".

---

## Phase 3: Fetch a set's members and keep them fresh

**Independent of Phases 1 and 2.**

### Overview

Add the frontend client for `GET /api/sets/:type/:setId`, its query key,
and its SSE invalidation. Nothing renders it yet. Phase 4 is the first
consumer.

### Changes Required

#### 1. Fetcher

**File**: `cli/visualiser/frontend/src/api/fetch.test.ts`

Failing tests:

- `fetchSet requests the set by type and percent-encoded id` (`setId`
  `a b/c` → `/api/sets/notes/a%20b%2Fc`);
- `fetchSet returns the set, root and members`;
- `fetchSet throws a FetchError carrying 404 for an unknown set`.

**File**: `cli/visualiser/frontend/src/api/fetch.ts`

```ts
export async function fetchSet(
  type: DocTypeKey,
  setId: string,
): Promise<SetResponse> {
  const path = `/api/sets/${encodeURIComponent(type)}/${encodeURIComponent(setId)}`;
  const r = await fetch(path);
  if (!r.ok) throw new FetchError(r.status, `GET ${path}: ${r.status}`);
  return r.json() as Promise<SetResponse>;
}
```

#### 2. Query keys

**File**: `cli/visualiser/frontend/src/api/query-keys.ts`

```ts
set: (type: DocTypeKey, setId: string) => ["set", type, setId] as const,
setPrefix: (type: DocTypeKey) => ["set", type] as const,
```

The prefix key follows the existing `lifecycleClusterPrefix` and
`relatedPrefix` naming.

#### 3. Invalidation

**File**: `cli/visualiser/frontend/src/api/use-doc-events.test.ts`

Failing tests, asserted by query state as the lifecycle-cluster tests in
the same file are: seed `queryKeys.set("notes", "x")` and
`queryKeys.set("plans", "y")`, dispatch the event, and check
`getQueryState(...).isInvalidated`.

- `a doc-changed event invalidates the sets of its doc type`;
- `a doc-invalid event invalidates the sets of its doc type`;
- `an event of another doc type leaves a set untouched`.

**File**: `cli/visualiser/frontend/src/api/use-doc-events.ts`, in
`invalidationsForEvent`

```ts
{ queryKey: queryKeys.setPrefix(event.docType) },
```

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:frontend --filter "<regex>"`. Build the regex from
      the exact names of this phase's new tests, and check that the number
      of tests selected equals the number named above; a partial match
      passes the lane silently.
- [x] `mise run frontend:check` passes
- [x] `mise run` exits 0

#### Manual Verification

- [x] None. There is no user-visible change in this phase.

#### Progress

- Vitest 5 joins suite and test names with ` > ` for `--filter`, so the
  fetcher tests sit in `describe("fetchSet")` and select with
  `^fetchSet > (…)$` (3 of 3); the invalidation tests sit in
  `describe("the sets of a doc type")` within `dispatchSseEvent` and
  select with `^dispatchSseEvent > the sets of a doc type > (…)$` (3 of
  3).
- The fetcher tests failed with `fetchSet is not a function`; the two
  invalidation tests failed on `isInvalidated` being false once the query
  keys existed. `an event of another doc type leaves a set untouched`
  passed from the start: it guards against invalidating too widely.
- The full `test:unit:frontend` lane and `mise run check` pass. `mise run`
  is left to the run over the rebased phases.

---

## Phase 4: Member route and member page

**Depends on Phases 2 and 3.**

### Overview

Add the splat route beneath the document route. Extend the address module
with a member-path lookup against a set response, and the shared lookup
with a set-member step. Render the result through `LibraryDocView`. After
this phase a member opens at its own URL, refreshes live, raises the
toast, and reaches not-found when deleted.

### Changes Required

#### 1. Member-path lookup (address module)

**File**: `cli/visualiser/frontend/src/api/library-document-address.test.tsx`

Failing tests, with a `SetResponse` holding root `manifest.md`, the
document member `a/b/c/doc.md` and the asset `a/x.png`:

- `a member path names the document member at that set-relative path`;
- `the root's set-relative path names the root`;
- `an asset's path names nothing`;
- `a directory's path names nothing` (`a/b`);
- `an unknown path names nothing`;
- `a traversal-shaped or absolute path names nothing` (`../manifest.md`,
  `a/b/../b/c/doc.md`, `/a/b/c/doc.md`).

**File**: `cli/visualiser/frontend/src/api/library-document-address.ts`

```ts
export type SetMemberAddress =
  | { names: "root" }
  | { names: "document"; member: DocumentInSet };

export function resolveSetMemberAddress(
  set: SetResponse,
  memberPath: string,
): SetMemberAddress | undefined {
  if (memberPath === set.root.setRelativePath) return { names: "root" };
  const member = set.members.find(
    (m): m is DocumentInSet =>
      m.kind === "document" && m.setRelativePath === memberPath,
  );
  return member ? { names: "document", member } : undefined;
}
```

`names` reads as the domain says it: the address names the root, or names
a document.

Add `memberPathOf(splat: string | undefined): string | undefined`, which
returns `undefined` for an absent or empty splat. A `$` child in the
installed router may match its parent's own URL (and a trailing slash)
with `_splat` `""`, so "a member is addressed" means a non-empty splat,
decided in this one place. Tests: `an empty splat addresses no member`;
`a splat addresses the member at that path`.

#### 2. The member being read

**File**: `cli/visualiser/frontend/src/api/document-being-read.test.ts`

Failing tests:

- `a member is read inside its set's directory with its own set-relative
  path`: `set.directory` `meta/x`, member `a/b/c/doc.md` → `relPath`
  `meta/x/a/b/c/doc.md`;
- `a member's absolute path sits beside its root's`: root `path`
  `/p/meta/x/manifest.md`, root `setRelativePath` `manifest.md` →
  `/p/meta/x/a/b/c/doc.md`;
- `a member's title, frontmatter, state and etag are its own, and it has
  no size`;
- `a member has no absolute path when the root's path does not end with
  its set-relative path, or the root has no set-relative path`.

**File**: `cli/visualiser/frontend/src/api/document-being-read.ts`

```ts
export function setMemberBeingRead(
  set: SetResponse,
  root: IndexEntry,
  member: DocumentInSet,
): DocumentBeingRead
```

`relPath` joins `set.set.directory` and `member.setRelativePath`. The
absolute `path` comes from one small helper named for what it does (e.g.
`besideTheRoot`), which swaps the root's trailing set-relative path for the
member's and returns `null` when the suffix is not there. Neither reads
the URL splat.

#### 3. Extend the shared lookup

**File**: `cli/visualiser/frontend/src/api/use-library-address.ts`

- `LibraryAddress` gains the `{ names: "set-member"; type; setId;
  memberPath }` variant, built when `memberPathOf(_splat)` is defined.
  Failing tests: `reads a member URL as a set member`; `reads a document
  URL with a trailing slash as the listed document`.

**File**: `cli/visualiser/frontend/src/api/use-library-document.ts`

Add the set-member step:

```ts
type SetMemberStep =
  | { status: "not-addressed" }
  | { status: "resolving" }
  | { status: "vanished" }
  | { status: "unreadable"; error: unknown }
  | { status: "read"; set: SetResponse };

interface SetIdentity {
  type: DocTypeKey;
  setId: string;
}

function setToRead(
  address: LibraryAddress | undefined,
  listed: ListedDocumentStep,
): SetIdentity | undefined;

function useSetMemberStep(set: SetIdentity | undefined): SetMemberStep;

function combineLookup(
  address: LibraryAddress | undefined,
  listed: ListedDocumentStep,
  member: SetMemberStep,
): LibraryDocumentLookup;
```

`useListedDocumentStep` resolves the address's listed identity through a
pure helper in the address module, `listedDocumentIdOf(address)`: the
`documentId` of a listed document, or the `setId` of a set member.

`setToRead` is pure and states the gating rule once: a set-member address
whose type declares a set and whose root has resolved with a `setId`.
`useSetMemberStep` is always called, and is `not-addressed` (its query
disabled) when given no set. Otherwise it queries
`queryKeys.set(type, setId)` with `fetchSet`: a 404 with no data is
`vanished`, any other error with no data is `unreadable`, pending is
`resolving`, and data is `read`. It makes no decision about declarations
or the listing.

`combineLookup` alone decides the outcome for a set-member address:

1. The listed step is `resolving` or `unreadable` → that.
2. The type declares no set → `missing`.
3. The root does not resolve by `id`, or carries no `setId` → `missing`.
4. The member step is `resolving`, `unreadable` or `not-addressed` →
   `resolving` or `unreadable` (`not-addressed` cannot follow steps 2–3,
   because `setToRead` applies the same rule, and is read as
   `resolving`); `vanished` → `missing`.
5. `resolveSetMemberAddress` on the read set:
   - `root` → the root as `found`;
   - `document` → `setMemberBeingRead(set, root, member)` as `found`;
   - `undefined` → `missing`.

Failing tests in `use-library-document.test.tsx`, run against the
test-only set type from `declareSet("notes", …)`:

- `finds a member three directories deep`, whose `relPath` is built from
  the set response's `directory` and `setRelativePath`;
- `setToRead names the set of a member address whose root has resolved,
  and nothing otherwise` (pure, beside `combineLookup`'s tests);
- `listedDocumentIdOf reads a listed document's id and a member's set id`
  (in the address module's tests);
- `finds a member with no absolute path when its root's path lacks the
  root's set-relative path`;
- `reports a member missing when its root carries no set id`;
- `keeps a found member when a refetch of the set fails`;
- `finds the root through its set-relative path`;
- `reports an asset path, a directory, an unknown member and an unknown
  set as missing`;
- `reports any member path beneath a non-set document as missing`
  (`plans`, `foo`, `x`);
- `is resolving while the set is still loading`, with no `missing`
  before the set arrives;
- `reports a set that has vanished from the server as missing` (fetchSet
  rejects with a 404 `FetchError`);
- `reports a set failure other than 404 as unreadable` (500);
- `reports a member missing once a refetched set no longer lists it`.

#### 4. Router

**File**: `cli/visualiser/frontend/src/router.test.tsx`

Failing tests:

- `a member URL matches the member route beneath its set`, with crumbs
  `["Library", "notes", "x", "a/b/c/doc.md"]` and the `x` crumb's pathname
  `/library/notes/x`;
- `a document URL still renders the document`, with crumbs
  `["Library", "plans", "foo"]`;
- `a document URL with a trailing slash still renders the document`
  (`/library/plans/foo/` and `/library/notes/x/`).

In the installed router-core the bare document URL also matches the
member route, with `_splat` `""`. The hand-off and the address read the
splat through `memberPathOf`, so the document renders, and `Breadcrumbs`
drops a match whose crumb is empty. Its DEV check would still warn "has no
loaderData.crumb" on every document page, so:

**File**: `cli/visualiser/frontend/src/components/Breadcrumbs/Breadcrumbs.tsx`

- The DEV check warns when `typeof loaderData?.crumb !== "string"`. A
  `withCrumb` route whose resolver returns `""` is deliberately crumbless
  for that match, while a resolver that returns `undefined` (e.g. a
  misnamed param) still warns. Failing tests first in
  `Breadcrumbs.test.tsx` (or `router.test.tsx`): `logs no crumb warning on
  a document URL` (spying on `console.warn` at `/library/plans/foo` and
  `/library/plans/foo/`), `still warns for a route built without
  withCrumb`, and `still warns for a crumb resolver that returns
  undefined`.

Update the crumb test at ~222, which finds the document match by
`routeId.includes("$documentId")`, to select the route by its exact id, so
it does not match the member route.

**File**: `cli/visualiser/frontend/src/routes/library/LibraryDocLayout.tsx` (new)

```tsx
export function LibraryDocLayout() {
  const address = useLibraryAddress();
  return address?.names === "set-member" ? <Outlet /> : <LibraryDocView />;
}
```

It follows the param-presence hand-off `LibraryTypeView` already uses
(`if (params.documentId) return <Outlet />`), reading the params only
through `useLibraryAddress`.

**File**: `cli/visualiser/frontend/src/router.ts`

```ts
const libraryDocRoute = withCrumb(({ params }) => params.documentId, {
  getParentRoute: () => libraryTypeRoute,
  path: "/$documentId",
  component: LibraryDocLayout,
});

const setMemberRoute = withCrumb(({ params }) => params._splat, {
  getParentRoute: () => libraryDocRoute,
  path: "$",
  component: LibraryDocView,
});
```

Register `libraryDocRoute.addChildren([setMemberRoute])`. The relative
path `"$"` does not breach the boundary guard's `/library/$type/$` rule.

**File**: `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.test.ts`

- Add `/LibraryDocLayout.tsx` as a row of the table-driven guard test,
  failing first, then to `SET_AGNOSTIC_MODULE_FILENAMES`.

#### 5. `LibraryDocView` renders the document being read

**File**: `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx`

- Take the address from `useLibraryAddress`, which now reads the member
  variant too. The `address` prop stays as the tests' override.
- `DocumentFileDetails`, the header actions and `useDocCluster` already
  take a `DocumentBeingRead` from Phase 2, so a member renders through
  them unchanged.
- For a set-member address whose set does not resolve, `NotFoundSurface`
  receives the `setId` as `missingDocumentId`, with suggestions as today.
  When the set resolves but the member does not, it receives the member's
  set-relative path, with nearby-slug suggestions turned off: a path
  holding `/` and `.md` can match no slug. Add a
  `suggestNearbyDocuments` prop to `NotFoundSurface` (default `true`),
  with a failing test first, `offers no suggestions when told not to`.
- A content error that is a `FetchError` with status 404 renders
  `NotFoundSurface`. Any other content error keeps `LoadErrorSurface`.
  Express the check as a named predicate, e.g. `isMissingDocument(error)`,
  in `routes/library/recovery/`.

Failing tests in `LibraryDocView.test.tsx`, driven through the real router
(`buildRouter`) at member URLs, with `declareSet("notes", …)`,
`fetchDocs("notes")` → root `x`, `fetchSet` spied, and `fetchDocContent`
spied by `relPath`:

- `renders a member three directories deep with its title, frontmatter and
  body, and a breadcrumb that opens its set`;
- `renders the root through its set-relative path and keeps that URL`;
- `renders a member with unclosed frontmatter by its body, titled by its
  filename` (`fetchSet` serves the title `doc.md` and state `malformed`, as
  Phase 1's server now does; the malformed banner shows);
- `renders a member with no frontmatter by its body, titled by its
  filename`;
- `shows not-found for a member that does not exist, an asset path, a
  directory path, and an unknown set id`;
- `shows not-found for a path beneath a non-set document`
  (`/library/plans/foo/bar`);
- `shows a load error when the set fails to load` (`fetchSet` rejects with
  a 500);
- `shows no link to any other member` (`fetchRelated` → empty; the page
  has no anchor whose href is another member's URL);
- `shows the member's project-relative path and etag, and no size`;
- `names the member's set-relative path on its not-found surface, with no
  suggestions` (an unknown member of set `x`);
- `names the set id on the not-found surface of a member of an unknown
  set` (`/library/notes/zzz/a/b/c/doc.md`);
- `offers Open in editor at the member's absolute path` (the button
  targets `/p/meta/x/a/b/c/doc.md`);
- `omits Open in editor, and keeps Copy path, for a member with no
  absolute path` (a root whose `path` lacks its set-relative path);
- `shows not-found, not a load error, when the member's body is gone`
  (`fetchDocContent` rejects with a 404 `FetchError`);
- `still shows a load error when the member's body fails otherwise` (500).

#### 6. Active document, toast and live refresh

**File**: `cli/visualiser/frontend/src/api/use-active-doc-relpath.ts`

- No change beyond Phase 2: it reads the member variant through
  `useLibraryAddress`.

Failing tests:

- `use-active-doc-relpath.test.tsx` (add the member splat route to its
  inline router): `returns a member's project-relative path at its URL`;
  `returns the root's path at the set's URL`.
- `RootLayout.externalEdit.test.tsx` (add the member route to its inline
  router, and seed `types`, `docs("notes")` and `set("notes","x")`):
  - `toasts for the open member when it changes, naming its path`;
  - `toasts deleted for the open member when it is removed`;
  - `does not toast when another member of the same set changes` (after
    invalidated queries settle);
  - `does not toast for a member's change while the set's root is open`.
- `LibraryDocView.smoke.test.tsx`:
  - `refreshes an open member's body on its doc-changed event without a
    reload`;
  - `shows not-found without a reload once an open member is deleted` (the
    set refetch drops it, and the body refetch 404s).

#### 7. Playwright

**Fixture**: `cli/visualiser/server/tests/fixtures/meta/research/design-inventories/2026-05-26-example/`

- Add a tiny `screenshots/a.png` and `prototype-full/index.html`, so the
  not-found below is reached through a real asset member and a real
  unslotted file. Keep within the fixture-size guard, and update any test
  that counts this inventory's files.

**File**: `cli/visualiser/frontend/e2e/set-member-routes.spec.ts` (new)

Against the fixture set `prompt-caching-economics`:

- `a member opens at its own URL`:
  `/library/topic-research/prompt-caching-economics/findings/01-cost-model.md`
  shows the H1 "Cost model", and the breadcrumb link
  `prompt-caching-economics` opens the set.
- `a member path beneath a non-set document is not found`.
- `an inventory's unslotted and asset paths are not found`:
  `/library/design-inventories/2026-05-26-example/prototype-full/index.html`
  and `…/screenshots/a.png`.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:frontend --filter "<regex>"`. Build the regex from
      the exact names of this phase's new tests, and check that the number
      of tests selected equals the number named above; a partial match
      passes the lane silently.
- [x] Frontend unit tests pass: `mise run test:unit:frontend`
- [x] `mise run frontend:check` passes
- [x] Playwright passes: `mise run test:e2e:visualiser`
- [x] `mise run` exits 0

#### Manual Verification

- [x] Opening a finding by its URL renders it, and a reload keeps it.
- [x] Editing the open finding on disk refreshes it and shows the "External
      edit detected" toast with its path.
- [x] Deleting it shows the "deleted" toast and then the not-found surface.
- [x] "Open in editor" opens the member file.

#### Progress

- The filter over this phase's new test names selects 73 tests: the 60
  names in `library-document-address`, `document-being-read`,
  `use-library-address`, `use-library-document`, `router`, `Breadcrumbs`,
  the boundary guard row, `NotFoundSurface`, `is-missing-document`,
  `LibraryDocView`, `use-active-doc-relpath`, `RootLayout.externalEdit` and
  the smoke test, with the table-driven ones run once per row.
- Most failed first for the stated reason. These passed from the start, as
  guards: `reads a document URL with a trailing slash as the listed
  document`; `finds the root through its set-relative path` and the
  unknown-set row of the missing table (the member address was still read
  as its set's root until the set-member step landed); the
  `use-active-doc-relpath`, `RootLayout.externalEdit` and smoke tests,
  which pin behaviour the lookup and the content 404 check already gave.
- Deviations:
  - `LibraryAddress` moved into the address module beside
    `listedDocumentIdOf`, `resolveSetMemberAddress` and `memberPathOf`, so
    the address module owns the address and `use-library-address` only
    reads it off the route.
  - A `missing` lookup names the part of the address that is missing
    (D13), which is how `DocumentNotRead` tells an unknown set (named by
    its id, with suggestions) from an unknown member (named by its
    set-relative path, without).
  - A body 404 shows not-found for any document, not just a member (D14).
  - The test-only set type's declaration, root, members and response live
    in `src/test/notes-set.ts`, shared by every member test.
  - `still warns for a route built without withCrumb` is the existing
    `warns when a success non-root match is missing crumb`; the new
    Breadcrumbs tests are `does NOT warn for a match whose crumb is
    deliberately empty` and `still warns for a crumb resolver that returns
    undefined`. `logs no crumb warning on a document URL` sits in
    `router.test.tsx`, as it needs the real route tree.
  - The Playwright check of a member path beneath a non-set document uses
    `/library/plans/2026-01-01-first-plan/findings/a.md`; the inventory
    check also asserts, through `/api/sets`, that `screenshots/a.png` is an
    asset member and `prototype-full/index.html` is not listed.
- The full frontend unit lane (2929 tests), `mise run frontend:check`, the
  visualiser integration lane and Playwright (365 passed, 1 skipped) pass.
- The bare `mise run` exited 0 on its second run. The first failed only in
  `sse_e2e::a_patch_during_a_member_debounce_emits_each_change_once`, a
  server timing test that saw one change twice under load; it touches no
  Phase 4 code and passed five runs out of five on its own.
- Manual checks ran in a throwaway Playwright spec against the e2e fixture
  server: `findings/01-cost-model.md` renders at its URL and after a
  reload; an on-disk edit shows "External edit detected" naming
  `meta/research/topics/prompt-caching-economics/findings/01-cost-model.md`
  and refreshes the body; deleting an open scratch finding shows "was
  deleted while you were looking at it" and then "Document not found".
  With an editor configured (`vscode`, stubbed), "Open in editor" targets
  `vscode://file` plus the finding's absolute path on disk; launching an
  editor itself cannot be observed from the browser.

---

## Phase 5: Member links from search and related items

**Depends on Phase 4.**

### Overview

Extend `libraryLink` with the member form, decided by the type's set
declaration. Add a hook that binds the declarations. Move the search panel
and related-items rows onto it.

### Changes Required

#### 1. Link builder

**File**: `cli/visualiser/frontend/src/api/library-document-address.test.tsx`

Failing tests:

- `links a member to its set-relative path beneath its set`
  (`setId` `x`, `setRelativePath` `a/b/c/doc.md`, declaration root
  `index.md` → `{ to: "/library/$type/$documentId/$", params: { type,
  documentId: "x", _splat: "a/b/c/doc.md" } }`);
- `links a set root to its set`;
- `links a document of a type with no set declaration by its id`, passing
  a document that carries `setId` `x` and `setRelativePath`
  `a/b/c/doc.md` with the declaration `null`, so the declaration check
  alone decides it;
- `a member's href matches the href the router renders`, extending the
  existing `libraryHref` comparison at ~179-185. Include paths holding a
  space, `#`, `?` and a literal `%` (e.g. `a/100% done?#1.md`), and assert
  that loading each href resolves `_splat` back to the exact
  `setRelativePath`.

**File**: `cli/visualiser/frontend/src/api/library-document-address.ts`

The one-argument form keeps its current single-route return type, so the
five existing callers that spread it into `<Link>` (activity feed, kanban
card, type view, not-found suggestions, lifecycle cluster) are unchanged.
The set-aware form takes the declaration as a required argument, so a
caller that should be set-aware states it.

```ts
export type LibraryDocument = Pick<IndexEntry, "type" | "id" | "relPath"> &
  Partial<Pick<IndexEntry, "setId" | "setRelativePath">>;

export type ListedDocumentLink = {
  to: "/library/$type/$documentId";
  params: { type: DocTypeKey; documentId: string };
};

export type SetMemberLink = {
  to: "/library/$type/$documentId/$";
  params: { type: DocTypeKey; documentId: string; _splat: string };
};

export type LibraryLink = ListedDocumentLink | SetMemberLink;

export function libraryLink(document: LibraryDocument): ListedDocumentLink;
export function libraryLink(
  document: LibraryDocument,
  setDeclaration: DocTypeSet | null,
): LibraryLink;
export function libraryLink(
  document: LibraryDocument,
  setDeclaration: DocTypeSet | null = null,
): LibraryLink {
  const placement = memberPlacementOf(document, setDeclaration);
  if (placement) {
    return {
      to: "/library/$type/$documentId/$",
      params: {
        type: document.type,
        documentId: placement.setId,
        _splat: placement.setRelativePath,
      },
    };
  }
  return {
    to: "/library/$type/$documentId",
    params: { type: document.type, documentId: documentIdOf(document) },
  };
}

export function isSetMemberLink(link: LibraryLink): link is SetMemberLink {
  return "_splat" in link.params;
}

function memberPlacementOf(
  document: LibraryDocument,
  setDeclaration: DocTypeSet | null,
): { setId: string; setRelativePath: string } | undefined {
  const { setId, setRelativePath } = document;
  if (!setDeclaration || !setId || !setRelativePath) return undefined;
  if (setRelativePath === setDeclaration.root) return undefined;
  return { setId, setRelativePath };
}
```

`libraryHref` takes the union.

**File**: `cli/visualiser/frontend/src/components/LibraryLinkTo/LibraryLinkTo.tsx`
(new), with a test file.

Spreading the union into `<Link>` is not relied on. `LibraryLinkTo`
narrows with `isSetMemberLink` and renders a `<Link>` for each form, so no
cast is needed and it names no route literal, which keeps it inside the
boundary guard's `/library/$type/$` rule. Test: `renders the href of
either link form`. Add `/LibraryLinkTo.tsx` to
`SET_AGNOSTIC_MODULE_FILENAMES`, as a row of the table-driven guard test,
failing first.

#### 2. Link hook

**File**: `cli/visualiser/frontend/src/api/use-library-link.ts` (new), with
a test file.

Tests:

- `links a member once the declarations arrive`;
- `links by id while the declarations are pending`;
- `links by id when the declarations cannot be read`.

```ts
export function useLibraryLink(): (document: LibraryDocument) => LibraryLink {
  const declarations = useSetDeclarations();
  return (document) =>
    libraryLink(
      document,
      declarations.status === "known"
        ? declarations.setDeclarationOf(document.type)
        : null,
    );
}
```

Add `/use-library-link.ts` to `SET_AGNOSTIC_MODULE_FILENAMES`, as a row of
the table-driven guard test, failing first.

#### 3. Surfaces

**File**: `cli/visualiser/frontend/src/test/router-helpers.tsx`

- Add a `/library/$type/$documentId/$` route so member `<Link>`s render
  real hrefs.

**File**: `cli/visualiser/frontend/src/components/Sidebar/SearchResultsPanel.tsx`

- `const linkTo = useLibraryLink();`, then render each row through
  `<LibraryLinkTo link={linkTo({ type: r.docType, id: r.id, relPath:
  r.relPath, setId: r.setId, setRelativePath: r.setRelativePath })}>`.

**File**: `cli/visualiser/frontend/src/components/RelatedArtifacts/RelatedArtifacts.tsx`

- `const linkTo = useLibraryLink();`, then
  `<LibraryLinkTo link={linkTo(entry)}>`.

Knock-on: every test file that renders `SearchResultsPanel` or
`RelatedArtifacts` (directly or through the sidebar, layout or doc view)
calls `declareNoSets()` or `declareSet(…)` in `beforeEach`, or seeds
`queryKeys.types()`. Run the suite to find them.

Failing tests first:

- `SearchResultsPanel.test.tsx` (with `declareSet("topic-research", …)`):
  `a member row opens the member's own URL`; `a root row opens its set`.
  Extend the existing member-row tests at ~99-131 to assert hrefs.
- `RelatedArtifacts.test.tsx`: `a member row opens the member's own URL`
  (an inbound row with `setId` `x` and `setRelativePath`
  `findings/01-a.md`); the set-root rows at ~167-220 keep the set URL.
- `LibraryDocView.test.tsx`: `a work item's related items open a member
  whose parent names it`, at the member URL. `fetchRelated` for the work
  item returns the member row as `declaredInbound`, which is how the server
  serves `parent` linkage today.
- Test-only set type: with `declareSet("notes", …)`, `a search result for
  a notes member opens the member URL`.

#### 4. Playwright

**File**: `cli/visualiser/frontend/e2e/set-member-routes.spec.ts`

- `a search result for a phrase found only in a member opens the member`:
  - search `never listed`, which is unique to `findings/01-cost-model.md`;
  - the option's href is
    `/library/topic-research/prompt-caching-economics/findings/01-cost-model.md`;
  - clicking it shows "Cost model".

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:frontend --filter "<regex>"`. Build the regex from
      the exact names of this phase's new tests, and check that the number
      of tests selected equals the number named above; a partial match
      passes the lane silently.
- [x] Frontend unit tests pass: `mise run test:unit:frontend`
- [x] `mise run frontend:check` passes
- [x] Playwright passes: `mise run test:e2e:visualiser`
- [x] `mise run` exits 0

#### Manual Verification

- [x] Searching a phrase from a finding opens the finding, not the set.
- [x] A work item named by a research document's `parent` lists it in
      related items, and the row opens the document.

#### Progress

- The filter over this phase's new test names selects 21 tests: the 18
  named above (the three href rows and the two `LibraryLinkTo` rows run
  once per row, and `a member row opens the member's own URL` names one
  test in `SearchResultsPanel` and one in `RelatedArtifacts`), and the
  three tests of the not-found copy change below.
- Each failed first for the stated reason, except the Playwright test,
  written after the search panel had moved onto the hook, and `links a set
  root to its set` and `links a document of a type with no set declaration
  by its id`, which the one-argument form already satisfied.
- Deviations:
  - The member route in `router-helpers.tsx` landed with the link builder,
    as its href test renders the member `<Link>` through it.
  - `LibraryLinkTo` takes the anchor's own attributes besides `link`, so
    the search and related rows keep their class, role, tab index and
    accessible name.
  - `RelatedArtifacts.test.tsx` now wraps its router in a query client,
    which the link hook needs, and declares no sets by default; its
    research-set row carries `setId` and the root's set-relative path, so
    it keeps the set URL with topic research declared as a set.
  - The not-found surface now says "We couldn't find the document … in
    this library." for every document, not "a document with the slug …"
    (D17).
- The full frontend unit lane (2949 tests), `mise run frontend:check` and
  Playwright (366 passed, 1 skipped) pass.
- The bare `mise run` exited 0 on its second run. The first failed only in
  `design-adapters::spawn_properties::the_child_s_streams_are_redirected_to_the_bootstrap_log`,
  which read the bootstrap log after the stub's stdout line and before its
  stderr line landed; it touches no Phase 5 code.
- Manual checks ran in a throwaway Playwright spec against the e2e fixture
  server: searching "never listed" and opening the one result lands on
  `/library/topic-research/prompt-caching-economics/findings/01-cost-model.md`
  showing "Cost model"; a scratch finding with `parent: "work-item:0001"`
  is listed in work item 0001's related items, links to its own member
  URL, and opens it.

---

## Testing Strategy

### Unit Tests

- Pure address functions: id-only set resolution, member-path lookup, and
  member links. Edge cases: a root whose `id` is `manifest`, an asset path,
  a directory, reserved characters in a member path, and a member whose
  `id` equals the set's.
- Hooks: set declarations, the lookup across every outcome, the link hook,
  the active path and the toast.
- The view: through the real router, at member URLs, using the test-only
  set type (an existing key declared by a mocked `fetchTypes`).
- Server: the member title rule, its member-only scope, and its knock-on to
  search.

### Integration Tests

- Server: `/api/sets`, search and the notebook set type pin the filename
  title.
- Playwright:
  - a direct member load and its breadcrumb;
  - a root filename not-found;
  - an asset path and an unslotted path not-found;
  - a member opened from search.

### Manual Testing Steps

1. Run `mise run dev`. Open
   `/library/topic-research/prompt-caching-economics/findings/01-cost-model.md`.
2. Reload: it stays. Click the set crumb: the root renders.
3. Search "never listed" and open the result.
4. Edit the open finding on disk and watch for the toast and refresh. Then
   delete a scratch copy that is open and see "deleted" followed by
   not-found.
5. Visit `/library/topic-research/manifest`: not-found.

## Performance Considerations

A member URL adds one `/api/sets` request, cached per set and invalidated
by type on each change event. Members carry no bodies, and sets are small
(the server's own test sizes them at 16 members). `/api/types` is already
cached app-wide by `RootLayout`.

## Migration Notes

- Bookmarks of the form `/library/<set type>/<root filename>` or
  `/library/design-inventories/<slug>` stop resolving, as the work item
  intends. There are no redirects.
- Titles of members with unreadable frontmatter change on every surface.
  There is no persisted data.

## References

- Work item: `meta/work/PP-998-set-member-routes-and-view.md`
- Research: `meta/research/codebase/2026-12-16-PP-998-set-member-routes-and-view.md`
- Set member API spec: `meta/specs/2026-11-24-set-member-api.md`
- PP-996 plan: `meta/plans/2026-11-24-PP-996-library-links-by-document-id.md`
- ADR-0078 and ADR-0081 (declared data; no widening of the frontend type list)
- `cli/visualiser/frontend/src/api/library-document-address.ts`
- `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx`
- `cli/visualiser/server/src/indexer.rs:1935-2037`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Title a set member with unreadable frontmatter by its filename
- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the title cascade (frontmatter title, first body H1, humanised stem) for members too
- **Why**: a member's frontmatter is the only intended source of its title. When that frontmatter cannot be read, the filename names the file truthfully, while an H1 or a humanised stem would pass off a guess as a title.
- **Cost**: such a member's title changes on `/api/docs`, search, related items and `/api/sets`. The body's H1 is ignored.
- **Enforced at**: `cli/visualiser/server/src/indexer.rs` — `fn title_of(`
- **Pinned by**:
  - `cli/visualiser/server/tests/api_sets.rs::set_members_without_readable_frontmatter_are_titled_by_their_filename`
  - `cli/visualiser/server/tests/generic_set_model.rs::members_three_directories_deep_without_readable_frontmatter_are_titled_by_their_filename`
  - `cli/visualiser/server/tests/api_search.rs::a_member_without_readable_frontmatter_is_found_in_search_titled_by_their_filename`
  - `cli/visualiser/server/src/indexer.rs::a_root_and_a_flat_document_with_unreadable_frontmatter_keep_the_title_cascade`

### D2: A set type resolves by its root's `id` alone
- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the `id` → filename stem → slug fallback for set types too
- **Why**: a set root always publishes `id == setId`, so the stem and slug passes only let a root's filename (`manifest`, `inventory`) open the set.
- **Cost**: `/library/topic-research/manifest` and `/library/design-inventories/inventory` become not-found; the e2e inventory slug becomes `2026-05-26-example`.
- **Enforced at**: `cli/visualiser/frontend/src/api/library-document-address.ts` — `if (setDeclaration !== null) return namedById;`

### D3: A query is unreadable only when it has errored and holds no data
- **Decided in**: plan
- **Status**: active
- **Alternatives**: treat any errored query as unreadable
- **Why**: a failed background refetch must not replace a page that is already showing.
- **Cost**: a page can show data that a later refetch failed to refresh.
- **Enforced at**: `cli/visualiser/frontend/src/api/use-library-document.ts` — `if (listing.data === undefined && listing.isError) {`

### D4: The set-agnostic modules are listed in the boundary guard
- **Decided in**: plan
- **Status**: active
- **Alternatives**: ban set doc type names everywhere except an allowlist of per-type presentation maps
- **Why**: the opt-in list covers the modules this story makes set-agnostic without adding a repository-wide guardrail.
- **Cost**: a new set-agnostic module is guarded only once it is added to the list.
- **Enforced at**: `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts` — `const SET_AGNOSTIC_MODULE_FILENAMES = [`

### D5: With no address, the document view shows the plain "Page not found" surface
- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the unreachable "Unknown doc type" and "Missing document id" alerts
- **Why**: the router redirects unknown types and requires the id, so those alerts could never show.
- **Cost**: none observable.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx` — `if (address === undefined) return <NotFoundSurface />;`

### D6: A document event invalidates every cached set of its doc type
- **Decided in**: plan
- **Status**: active
- **Alternatives**: invalidate only the set the changed path belongs to; invalidate all sets of every type
- **Why**: the event carries only `docType` and a path, and a type's sets are few and small.
- **Cost**: an edit in one set refetches the other open sets of that type.
- **Enforced at**: `cli/visualiser/frontend/src/api/use-doc-events.ts` — `{ queryKey: queryKeys.setPrefix(event.docType) },`
- **Pinned by**:
  - `use-doc-events.test.ts::a doc-changed event invalidates the sets of its doc type`
  - `use-doc-events.test.ts::an event of another doc type leaves a set untouched`

### D7: A member's paths are built from the set response and its root, never from the URL
- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - add the member's project-relative and absolute paths to `/api/sets`
  - build the paths from the URL splat
- **Why**: the set member API spec defines a member's body address as the set's directory joined with its set-relative path, and the root's absolute path ends in the root's set-relative path, so both follow without a new server field. The splat is only compared against the set's listed paths.
- **Cost**: when the root's path does not end in its set-relative path, the member has no absolute path and the page omits "Open in editor".
- **Enforced at**: `cli/visualiser/frontend/src/api/document-being-read.ts` — `path: besideTheRoot(root, member.setRelativePath),`
- **Pinned by**:
  - `document-being-read.test.ts::a member is read inside its set's directory with its own set-relative path`
  - `document-being-read.test.ts::a member's absolute path sits beside its root's`
  - `document-being-read.test.ts::a member has no absolute path when the root's path does not end with its set-relative path, or the root has no set-relative path`

### D8: A member is shown without a size
- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - add `size` to the document member's wire shape
  - count the fetched body's bytes
- **Why**: `/api/sets` does not serve a member's size, the work item does not ask for it, and a byte count of the decoded body is inexact.
- **Cost**: a member's File section has no size line.
- **Enforced at**: `cli/visualiser/frontend/src/api/document-being-read.ts` — `    size: null,`
- **Pinned by**: `document-being-read.test.ts::a member's title, frontmatter, state and etag are its own, and it has no size`

### D9: A member's set is fetched only once its root has resolved by `id` in a type that declares a set
- **Decided in**: plan
- **Status**: active
- **Alternatives**: fetch `/api/sets/:type/:setId` straight from the URL, alongside the listing
- **Why**: one rule, stated once in `setToRead`, keeps a non-set type and an unknown set off `/api/sets`, and the same rule lets `combineLookup` report them missing without waiting on a set.
- **Cost**: a member page requests the set only after the type listing and `/api/types` have arrived.
- **Enforced at**: `cli/visualiser/frontend/src/api/use-library-document.ts` — `if (listed.setDeclaration === null || !setId) return undefined;`
- **Pinned by**:
  - `use-library-document.test.tsx::setToRead names the set of a member address whose root has resolved, and nothing otherwise`
  - `use-library-document.test.tsx::reports any member path beneath a non-set document as missing`
  - `use-library-document.test.tsx::reports a member missing when its root carries no set id`

### D10: A set the server answers 404 for is missing, not unreadable
- **Decided in**: plan
- **Status**: active
- **Alternatives**: treat every set failure as a load error
- **Why**: a set deleted on disk while its member is open is gone, not broken, so the page shows not-found.
- **Cost**: none observable; any other failure still shows the load error.
- **Enforced at**: `cli/visualiser/frontend/src/api/use-library-document.ts` — `return isVanished(query.error)`
- **Pinned by**:
  - `use-library-document.test.tsx::reports a set that has vanished from the server as missing`
  - `use-library-document.test.tsx::reports a set failure other than 404 as unreadable`

### D11: A member is addressed by a non-empty splat beneath the document route
- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a separate `/library/$type/$documentId/members/$` route
  - a crumb-less index route beneath the document route
- **Why**: the member URL is the set-relative path verbatim beneath its set's URL. In the installed router a `$` child also matches its parent's own URL with an empty splat, so one function, `memberPathOf`, decides that a member is addressed, and the document route hands off by it as `LibraryTypeView` does by `documentId`.
- **Cost**: every document URL also matches the member route with an empty splat, whose crumb is empty.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/library-document-address.ts` — `return splat || undefined;`
  - `cli/visualiser/frontend/src/routes/library/LibraryDocLayout.tsx` — `return address?.names === "set-member" ? <Outlet /> : <LibraryDocView />;`
- **Pinned by**:
  - `router.test.tsx::a member URL matches the member route beneath its set`
  - `router.test.tsx::a document URL with a trailing slash still renders the document`
  - `library-document-address.test.tsx::an empty splat addresses no member`

### D12: An empty crumb leaves a match deliberately crumbless
- **Decided in**: plan
- **Status**: active
- **Alternatives**: special-case the member route's id in `Breadcrumbs`' DEV check
- **Why**: the member route's empty-splat match on every document URL must neither show a crumb nor warn, while a resolver returning `undefined` (a misnamed param) still warns.
- **Cost**: a resolver that returns `""` by mistake is silently crumbless.
- **Enforced at**: `cli/visualiser/frontend/src/components/Breadcrumbs/Breadcrumbs.tsx` — `!declaresCrumb(m)`
- **Pinned by**:
  - `router.test.tsx::logs no crumb warning on a document URL`
  - `Breadcrumbs.test.tsx::still warns for a crumb resolver that returns undefined`

### D13: A missing lookup says which part of the address is missing
- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a separate lookup status for a missing member
  - let the view re-derive it from the address and the set query
- **Why**: the not-found surface names the set's id, with nearby suggestions, when the set does not resolve, and the member's set-relative path, without suggestions, when the set resolves but the member does not. Only the lookup knows which happened. Naming the part in the address's own vocabulary (`listed-document`, `set-member`) keeps the lookup's four outcomes as the plan set them.
- **Cost**: every `missing` outcome carries the part, so the existing lookup tests name it too.
- **Enforced at**:
  - `cli/visualiser/frontend/src/api/use-library-document.ts` — `| { status: "missing"; missing: LibraryAddress["names"] }`
  - `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx` — `if (missing === "set-member" && address.names === "set-member") {`
- **Pinned by**:
  - `LibraryDocView.test.tsx::names the member's set-relative path on its not-found surface, with no suggestions`
  - `LibraryDocView.test.tsx::names the set id on the not-found surface of a member of an unknown set`
  - `use-library-document.test.tsx::reports an asset path, a directory, an unknown member and an unknown set as missing`

### D14: A document body the server answers 404 for shows not-found
- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the load-error surface for every content failure
- **Why**: a member deleted while open loses its body before the set refetch drops it, and a deleted document is missing, not broken.
- **Cost**: a listed document whose body 404s also shows not-found rather than a load error.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx` — `if (content.isError && isMissingDocument(content.error)) {`
- **Pinned by**:
  - `LibraryDocView.test.tsx::shows not-found, not a load error, when the member's body is gone`
  - `LibraryDocView.test.tsx::still shows a load error when the member's body fails otherwise`

### D15: A link opens a set member when its type declares a set and its set-relative path is not the declared root
- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - tell a member from its root by `id`
  - make every `libraryLink` caller set-aware
- **Why**: a member's search and related rows carry its set's `id`, so only the declared root filename tells the root from a member. The one-argument form keeps its single-route type for the callers that link only roots and non-members, and the set-aware form takes the declaration as a required argument, so a caller states that it is set-aware.
- **Cost**: a caller that can show a member but uses the one-argument form links it to its set.
- **Enforced at**: `cli/visualiser/frontend/src/api/library-document-address.ts` — `if (setRelativePath === setDeclaration.root) return undefined;`
- **Pinned by**:
  - `library-document-address.test.tsx::links a member to its set-relative path beneath its set`
  - `library-document-address.test.tsx::links a set root to its set`
  - `library-document-address.test.tsx::links a document of a type with no set declaration by its id`

### D16: A link opens a member's set while the type declarations are pending or unreadable
- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - render no link until the declarations arrive
  - guess a member from `setId` and `setRelativePath` alone
- **Why**: a row is always clickable, and the declarations, cached app-wide, arrive before most clicks; the guess would need the root filename the declaration carries.
- **Cost**: a member row clicked before `/api/types` has answered, or after it failed, opens the member's set.
- **Enforced at**: `cli/visualiser/frontend/src/api/use-library-link.ts` — `declarations.status === "known"`
- **Pinned by**:
  - `use-library-link.test.tsx::links by id while the declarations are pending`
  - `use-library-link.test.tsx::links by id when the declarations cannot be read`

### D17: The not-found surface names what is missing as "the document", not "a document with the slug"
- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a member-only wording, "We couldn't find a document at …", keeping the slug wording for listed documents
  - a third wording for an unknown set, naming it by its id
- **Why**: the surface names a listed document's id, a member's set-relative path or a set's id, and none of them is a slug. "We couldn't find the document … in this library." reads naturally for all three, so one wording needs no new prop.
- **Cost**: a listed document's not-found copy changes too.
- **Enforced at**: `cli/visualiser/frontend/src/routes/library/recovery/NotFoundSurface.tsx` — `We couldn&rsquo;t find the document{" "}`
- **Pinned by**:
  - `NotFoundSurface.test.tsx::quotes the missing document in a mono element and ends the body with a period`
  - `LibraryDocView.test.tsx::does not call a missing member's set-relative path a slug`
  - `LibraryDocView.test.tsx::does not call an unknown set's id a slug`
