---
type: "pr-review"
id: "299-review-1"
title: "[PP-998] Open each set member at its own URL beneath its set"
date: "2026-12-16T17:18:17+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:299"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "compatibility", "usability", "documentation"]
review_number: 1
pr_number: 299
tags: []
last_updated: "2026-12-16T17:18:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #299 - [PP-998] Open each set member at its own URL beneath its set

**Verdict:** COMMENT

This is a well-structured change. One lookup (`useLibraryAddress` → `useLibraryDocument` → `combineLookup`) now turns an address into a page. Its states are exhaustive discriminated unions, and set handling branches only on the server's set declarations. Tests are thorough and run through the real router, and every lens found the core logic sound. The one major concern is new: a `/api/types` failure now blocks every document page, not only set members. The rest are minor: duplicated rules, a not-found page that names the wrong thing in one case, implicit conventions, and small gaps in documents and tests.

### Cross-Cutting Themes

- **`/api/types` is now a hard dependency of every document page** (flagged by: architecture, usability, correctness) — `useListedDocumentStep` returns `unreadable` when the set declarations fail. This holds even for a listed document of a type that declares no set, such as a plan. The external-edit toast also stops, because `useActiveDocRelPath` uses the same lookup. Before this PR, those pages needed only the type's listing. `useLibraryLink` degrades in the same situation (D16), so the two paths disagree. No logged decision (D1–D17) covers this cost.
- **The "404 means gone" rule exists in several places** (flagged by: standards, architecture, code-quality) — `isVanished` in `use-library-document.ts` and `isMissingDocument` in `routes/library/recovery/` have the same body. `LifecycleClusterView` has a third inline copy.
- **The empty crumb is an implicit protocol** (flagged by: code-quality, usability, documentation) — a resolver that returns `""` now means "deliberately crumbless" and silences the DEV warning. No name, type, doc comment or warning text says so.
- **The set-agnostic boundary guard can decay silently** (flagged by: architecture, code-quality, usability) — `SET_AGNOSTIC_MODULE_FILENAMES` and `SET_DOC_TYPE_NAMES` are hand-kept lists. A renamed module drops out of the guard with no failing test. A new set type is not banned until someone edits the list.
- **The "missing" outcome does not carry what the not-found page needs** (flagged by: code-quality, standards, correctness, usability) — `missing` reuses the address variant names, and `missingDocumentId` can now hold a set-relative path. A path beneath an existing non-set document names that existing document as missing.

### Tradeoff Analysis

- **Correctness vs Availability**: The plan makes a types failure `unreadable`, so the page never guesses a resolution rule. Architecture, usability and correctness all prefer this: a `listed-document` address falls back to the non-set cascade, and `unreadable` stays only for member addresses. That trade keeps id-only resolution strict for members. It accepts that a set type's filename URL can resolve again while types are down. We recommend the fallback, or a logged decision with a pinning test.
- **Canonical URLs vs saved links**: Compatibility notes that set-type URLs by slug or stem now show not-found, with no redirect. The PR removes this on purpose. A client-side redirect to the id URL would keep one canonical address and keep saved links working.

### Strengths

- ✅ One lookup now serves the page and the external-edit toast, so they cannot disagree about which document is open.
- ✅ `LibraryDocumentLookup` (resolving / missing / unreadable / found) and the step unions use exhaustive switches. TypeScript enforces every combination.
- ✅ A query counts as unreadable only when it has errored **and** holds no data, so a failed background refetch never replaces a rendered page.
- ✅ A set 404 is missing, and any other set failure is unreadable. This keeps an absent set apart from a transient error.
- ✅ Set handling branches only on `/api/types` declarations. The test-only `notes` set type proves this through behaviour, and the boundary guard checks it statically.
- ✅ `DocumentBeingRead` is an anti-corruption layer between `IndexEntry` and `DocumentInSet`. A member's paths come from server data, never from the URL splat. `besideTheRoot` returns null instead of building a wrong path.
- ✅ `LibraryDocView` changes from mutate-and-render to small focused components with guard clauses. `useActiveDocRelPath` shrinks to two lines.
- ✅ The `libraryLink` overload keeps all five one-argument callers unchanged.
- ✅ The server's `title_of` puts the member-title rule in one function. Tests pin it three directories deep, in search, and in `/api/sets`, and prove roots and flat documents keep the cascade.
- ✅ Tests cover many negative paths: an asset, a directory, an unknown member or set, traversal-shaped paths, a path beneath a non-set document, and a root's filename. They also check that `libraryHref` and the router agree on awkward characters.
- ✅ `fetchSet` and `queryKeys.set`/`setPrefix` follow the existing helper and key patterns exactly. No stray comments were added.

### General Findings

- 🔵 **Architecture**: The boundary guard's banned type names are hard-coded. A newly declared set type is not covered until the list is edited. Consider deriving the names from a shared fixture of set declarations.
- 🔵 **Documentation**: The PR description says the guard covers "the link builder's module" among ten set-agnostic modules. `libraryLink` lives in the address module, which the guard handles separately. `use-library-link.ts` and `LibraryLinkTo.tsx` are in the list of ten.
- 🔵 **Documentation**: Neither the `withCrumb` doc comment nor the DEV warning mentions the empty-crumb convention.

### Additional Findings

- 🔵 `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts:41` — Renaming a module silently drops it from the set-agnostic guard; no test asserts each entry matches a scanned path (code-quality, usability)
- 🔵 `cli/visualiser/frontend/src/api/library-document-address.ts:52` — The one-argument `libraryLink` form silently builds a set-level link for a member (usability)
- 🔵 `cli/visualiser/frontend/src/components/LibraryLinkTo/LibraryLinkTo.tsx:12` — Identical ternary branches give no reason for existing; a refactor will collapse them (documentation)
- 🔵 `cli/visualiser/frontend/src/components/RelatedArtifacts/RelatedArtifacts.test.tsx:218` — Waiting on the `fetchTypes` spy call does not wait for declarations to reach the links (test-coverage)
- 🔵 `cli/visualiser/frontend/src/api/use-library-document.ts:99` — `setToRead` is exported only for its tests, and eight cases share one `it` (code-quality, test-coverage)
- 🔵 `cli/visualiser/frontend/src/api/document-being-read.ts:32` — The frontend rebuilds server file-system paths by string surgery; the server could serve `relPath`, `path` and `size` per member (architecture)
- 🔵 `cli/visualiser/frontend/src/api/library-document-address.ts:133` — The router behaviour behind `memberPathOf` is documented only outside the code (documentation)
- 🔵 `cli/visualiser/frontend/src/components/LibraryLinkTo/LibraryLinkTo.tsx:7` — `LibraryLinkTo` accepts only anchor props, hiding router `Link` options (usability)
- 🔵 `cli/visualiser/server/src/indexer.rs:2041` — The member title contract drops the first-heading title for absent frontmatter; state the heading case in the spec (compatibility)
- 🔵 `cli/visualiser/server/src/indexer.rs:2043` — No test for a member with parsed frontmatter but no title (test-coverage)
- 🔵 `cli/visualiser/frontend/src/api/library-document-address.ts:87` — No test for a set-type document that lacks `setId` or `setRelativePath` (test-coverage)
- 🔵 `cli/visualiser/frontend/src/api/document-being-read.ts:46` — The path-segment boundary in `besideTheRoot` is not pinned (test-coverage)

## Inline Comments

### `cli/visualiser/frontend/src/api/use-library-document.ts:81-83` — A `/api/types` failure now blocks every document page (architecture, usability, correctness)
**Severity**: major | **Confidence**: high | **Lens**: architecture, usability, correctness

🟡 **Architecture / Usability / Correctness**

`useListedDocumentStep` returns `unreadable` whenever `useSetDeclarations()` is unreadable. This holds for a `listed-document` address of a type that declares no set (for example `/library/plans/foo`), even after its listing has arrived. Before this PR, that page needed only `/api/docs/plans` and its body. `useActiveDocRelPath` uses the same lookup, so the external-edit toast also stops for every document.

Elsewhere the app degrades when types fail: `RootLayout` defaults `docTypes` to `[]`, and `useLibraryLink` falls back to the set link (D16). The plan tests that a types failure is unreadable, but none of D1–D17 records the cost to non-set types.

**Impact**: A failure of one auxiliary endpoint replaces every document page with a load error about `/api/types`, which the user never asked for. It also silences the toast.

**Suggestion**: For a `listed-document` address, degrade when the declarations are unreadable: resolve with `setDeclaration = null`, or by `id` only. Keep `unreadable` for `set-member` addresses, which need the declaration. If the current behaviour is deliberate, log it as a decision with its cost and pin it with a test for a non-set type.

---

### `cli/visualiser/frontend/src/api/use-library-document.ts:130-132` — The "404 means gone" rule is written out more than once (standards, architecture, code-quality)
**Severity**: minor | **Confidence**: high | **Lens**: standards, architecture, code-quality

🔵 **Standards / Architecture / Code Quality**

`isVanished` here and `isMissingDocument` in `routes/library/recovery/is-missing-document.ts` have the same body: `error instanceof FetchError && error.status === 404`. `LifecycleClusterView.tsx` writes the same check inline. One domain rule has two names in two layers, and the route-level copy reaches back into `api/fetch` for `FetchError`.

**Impact**: If the server's "gone" contract changes (for example a 410), the set step and the body step can quietly disagree about missing versus unreadable.

**Suggestion**: Give the rule one home next to `FetchError` in `api/fetch.ts` (for example `isGoneFromServer(error)`). Use it from `useSetMemberStep`, `DocumentPage` and `LifecycleClusterView`, and delete `recovery/is-missing-document.ts`.

---

### `cli/visualiser/frontend/src/api/use-library-document.ts:146` — A path beneath an existing non-set document names that document as missing; the guard duplicates `setToRead` (correctness, code-quality)
**Severity**: minor | **Confidence**: high | **Lens**: correctness, code-quality

🔵 **Correctness**

Take `/library/plans/foo/bar`, where `foo` exists. This guard returns `LISTED_DOCUMENT_MISSING`. `DocumentMissing` then passes `listedDocumentIdOf(address)`, which is `foo`, with suggestions on. The page reads "We couldn't find the document foo in this library" about a document that exists, and the suggestions probably offer `foo` itself. The test `shows not-found for a path beneath a non-set document` checks only that not-found appears, not what it names.

🔵 **Code Quality**

This guard is the same condition `setToRead` uses, so the `case "not-addressed":` branch below can never run. Two functions now decide whether a set is read. If one changes and the other does not, a member page could show "Loading…" forever.

**Suggestion**: When `entry` exists but the type declares no set, or the entry has no `setId`, return `SET_MEMBER_MISSING`, so the surface names the member path. Let one function own the "should a set be read" decision. For example, map `not-addressed` on a member address to missing and drop this guard. Extend the test to assert what not-found names.

---

### `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx:151` — Body 404 → not-found is tested only for set members, not listed documents
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

The PR says a body 404 now shows not-found for every document. Only the set-member tests reach this branch. No test renders a listed document (for example a plan) whose `fetchDocContent` rejects with `FetchError(404)`. For a listed document, this branch passes `missing = "listed-document"`, so the surface should name the id *with* nearby suggestions. That combination is not verified.

**Impact**: A regression that sends listed-document body 404s back to the load-error surface would pass the suite.

**Suggestion**: Render `listedDocument("plans", "2026-01-01-foo")` with `fetchDocContent` rejecting `new FetchError(404, …)`. Assert the "Document not found" heading, and assert that the body names `2026-01-01-foo`.

---

### `meta/specs/2026-11-24-set-member-api.md:114-116` — The spec's title cascade is wrong for set roots
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

The new "Titles" rule says roots keep a cascade that ends in "the humanised filename stem". For a set root, `build_entry` takes the fallback stem from `slug_filename`, which is the set *directory's* name. The new indexer test confirms this: `topics/broken-set/manifest.md` with malformed frontmatter is titled `Broken Set`, not `Manifest`.

**Suggestion**: Split the sentence. Non-set documents fall back to the humanised filename stem. A set root falls back to its humanised set directory name.

---

### `meta/work/PP-996-links-to-a-research-set-or-design-inventory-open-the-wrong.md:24` — PP-996 is marked Done with every acceptance criterion unticked
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

PP-996 changes to **Done**, but all 12 of its acceptance criteria are still `- [ ]`. In the same PR, PP-998 and PP-994 are marked done with their criteria ticked.

**Impact**: A reader cannot tell whether the criteria were met and left unticked, or are still outstanding.

**Suggestion**: Tick the criteria that PP-996's validation evidenced. Alternatively, add a dated drafting note that says the item closed on its plan's validation, and name any criteria left open on purpose.

---

### `cli/visualiser/frontend/src/api/library-document-address.ts:106-107` — Saved set-type URLs by slug or filename stem now show not-found, with no redirect
**Severity**: minor | **Confidence**: high | **Lens**: compatibility

🔵 **Compatibility**

For a type that declares a set, `resolveLibraryDocument` now matches by id only. `/library/topic-research/manifest` and `/library/design-inventories/example` now show not-found. Links built inside the app already use the id. But such URLs may sit in bookmarks, browser history, or markdown and PR descriptions written before PP-996.

**Suggestion**: If saved links matter, redirect an unambiguous slug or stem match to the canonical id URL on the client, rather than rendering it. At minimum, check that the not-found suggestions surface the intended set for its old slug, and mention the change in release notes.

---

### `cli/visualiser/frontend/src/api/use-set-declarations.test.tsx:12-17` — Test fixtures are redefined beside the new shared helpers
**Severity**: minor | **Confidence**: high | **Lens**: standards

🔵 **Standards**

This PR adds shared fixtures in `src/test/notes-set.ts` (`NOTES_SET`, `documentInSet`) and `src/test/doc-types.ts`. This file still redefines an identical `NOTES_SET`, and `library-document-address.test.tsx` defines its own `documentInSet`. A `manifest.md` / `findings/*.md` declaration is also written out separately in five test files.

**Suggestion**: Import `NOTES_SET` and `documentInSet` from `src/test/notes-set.ts`. Consider exporting one topic-research declaration from `src/test/doc-types.ts` for the files that need a `manifest.md` root.

---

### `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx:103-111` — The "missing" outcome should carry what the not-found page needs (code-quality, standards, usability)
**Severity**: minor | **Confidence**: medium | **Lens**: code-quality, standards, usability

🔵 **Code Quality**

The lookup's `missing` is typed `LibraryAddress["names"]`, so "what is missing" reuses "which kind of address this is". `DocumentMissing` therefore needs `missing === "set-member" && address.names === "set-member"` to narrow. A set 404 on a member address reports `listed-document`, and the body-404 path passes `missing={address.names}`.

🔵 **Standards**

For a missing member, `missingDocumentId` now receives `address.memberPath`, a set-relative path, not a document id. The prop name no longer matches its value.

🔵 **Usability**

The member not-found page never names the set that was searched, and its recovery link goes to the whole type list. A user who follows a stale member link must find the set by hand.

**Suggestion**: Have `combineLookup` build what the page renders, for example `{ status: "missing"; missingDocument: string; suggestNearby: boolean; set?: string }`, and rename the prop to match. For a missing member, name the set in the copy and offer a "Back to set" link.

---

### `cli/visualiser/frontend/src/components/Breadcrumbs/Breadcrumbs.tsx:15-22` — An empty crumb meaning "deliberately crumbless" is an implicit protocol (code-quality, usability, documentation)
**Severity**: minor | **Confidence**: medium | **Lens**: code-quality, usability, documentation

🔵 **Code Quality / Usability / Documentation**

`declaresCrumb` and `hasCrumb` now differ only by `crumb.length > 0`. The member route relies on this, because its resolver returns `""` for an empty splat. Nothing in the names, the types, the `withCrumb` doc comment or the DEV warning ("Did you forget to use withCrumb()?") says that `""` is a deliberate opt-out.

**Impact**: A tidy-up of these two predicates, or a resolver that returns `""` by mistake, changes behaviour silently. The warning exists to catch missing crumbs, and it no longer fires for an empty one.

**Suggestion**: Name the intent, for example `export const NO_CRUMB = ""` or a `withoutCrumb` helper, and use it in `setMemberRoute` (`params._splat || NO_CRUMB`). Extend the DEV warning to mention the opt-out.

---

## Per-Lens Results

### Architecture

**Summary**: Architecturally the PR holds up. Resolving an address is now one place, and the view, the active-document hook and the link builders branch only on server-declared set metadata. Most tradeoffs are logged (D1–D17). The main structural concern is a new dependency that is not logged: a `/api/types` failure now fails every document page.

**Strengths**:
- Every caller resolves an address the same way, so the page and the toast cannot disagree.
- The lookup is a discriminated union, and the missing part is named in the address's own vocabulary.
- Set handling is driven by `/api/types` declarations, and the extended boundary guard enforces it.
- `DocumentBeingRead` is an anti-corruption layer between two wire shapes.
- The server's title rule is a single placement-aware function.
- Member paths flow the right way: the splat is only compared, never used to build paths.

**Comments**:
- `use-library-document.ts:78-83` RIGHT — major / medium — A `/api/types` failure now takes down every document page. Degrade for listed-document addresses, or log the decision.
- `use-library-document.ts:130-131` RIGHT — minor / high — The server's "gone" rule is defined twice, in two layers. Keep one predicate next to `FetchError`.
- `document-being-read.ts:32-51` RIGHT — suggestion / medium — The frontend rebuilds server file-system paths by string surgery. As a follow-up, the server could include `relPath`, `path` and `size` on each `DocumentInSet`.

**General Findings**:
- suggestion — The boundary guard's set-agnostic list is opt-in, and its type names are hard-coded. Mark modules by directory or a marker, and derive banned names from set declarations.

### Code Quality

**Summary**: The code is well decomposed into small, well-named modules with discriminated unions. Remaining issues: the 404 rule appears three times, `combineLookup` repeats `setToRead`'s guard, `missing` reuses the address variant names, and two implicit conventions are easy to break.

**Strengths**:
- The lookup splits into a listed step, a member step and a pure `combineLookup`, each exhaustively switched.
- `DocumentBeingRead` is a shared domain projection.
- `LibraryDocView` moves to focused components with guard clauses.
- `useActiveDocRelPath` shrinks to two lines.
- The `libraryLink` overload keeps existing callers typed as `ListedDocumentLink`.
- `title_of` isolates the server's member-title rule.

**Comments**:
- `recovery/is-missing-document.ts:3-5` RIGHT — minor / high — The 404-means-missing rule is written out three times.
- `use-library-document.ts:146-150` RIGHT — minor / high — `combineLookup` repeats `setToRead`'s guard, so `not-addressed` is unreachable.
- `use-library-document.ts:99-109` RIGHT — suggestion / medium — `setToRead` is exported only for its tests, and its parameter type is private.
- `LibraryDocView.tsx:103` RIGHT — minor / medium — "What is missing" reuses the address variant names, which forces a double check.
- `Breadcrumbs.tsx:15-22` RIGHT — minor / medium — An empty crumb meaning "deliberately crumbless" is an implicit protocol.
- `library-addressing-boundary.ts:41-52` RIGHT — minor / medium — Renaming a module silently drops it from the guard. Assert that every entry matches a scanned path.

**General Findings**: none.

### Test Coverage

**Summary**: Coverage is strong and proportionate. Every new module has behaviour-named tests, the real router drives the member route, server title rules are pinned at three levels, and e2e covers the main journeys. Gaps are narrow.

**Strengths**:
- The lookup's subtle error rules (404 missing, other unreadable, refetch keeps data) each have their own test.
- The test-only `notes` set type proves the code branches on the declaration.
- `LibraryDocView` tests render through production `routerOptions`.
- `libraryHref` and the router are checked to agree on awkward characters.
- Negative paths are checked in the pure resolver and in the rendered page.
- The toast is tested in both directions.
- The server's title rule is tested from both sides of its boundary.

**Comments**:
- `LibraryDocView.tsx:151` RIGHT — minor / high — Body 404 → not-found is tested only for set members.
- `RelatedArtifacts.test.tsx:218` RIGHT — minor / medium — Waiting on the `fetchTypes` spy call does not wait for declarations to reach the links.
- `use-library-document.test.tsx:430` RIGHT — suggestion / medium — `setToRead` is exported only to be tested, and eight cases share one test.
- `library-document-address.ts:87` RIGHT — suggestion / medium — No test for a set-type document that lacks `setId` or `setRelativePath`.
- `document-being-read.ts:46` RIGHT — suggestion / low — The path-segment boundary in `besideTheRoot` is not pinned.
- `indexer.rs:2043` RIGHT — suggestion / medium — No test for a member with parsed frontmatter but no title.

**General Findings**: none.

### Correctness

**Summary**: The address-to-page pipeline is logically sound. Its states are exhaustive, refetch failures keep data, and member paths come from the server. A set root's `id` stays equal to its `setId`, including under collision. Two problems: a path beneath an existing non-set document names that document as missing, and a types failure makes every document unreadable and turns off the toast.

**Strengths**:
- Exhaustive switches over discriminated unions.
- Unreadable only when errored with no data.
- Set 404 is missing, and other failures are unreadable.
- `besideTheRoot` checks the suffix before it slices.
- `memberPathOf` and the crumb treat an empty splat the same way.
- `title_of` applies the filename only to members with absent or malformed frontmatter.
- A member link compares against the declared root.

**Comments**:
- `use-library-document.ts:146` RIGHT — minor / high — A path beneath an existing non-set document says that document is missing.
- `use-library-document.ts:81-83` RIGHT — minor / medium — A `/api/types` failure now makes every document unreadable and turns off the toast.

**General Findings**: none.

### Standards

**Summary**: The PR follows the visualiser's conventions closely in naming, layout, fetch helpers, query keys and suppressions. Three minor consistency points remain.

**Strengths**:
- `fetchSet` matches the existing fetch helpers exactly.
- Domain names are used throughout.
- `queryKeys.set`/`setPrefix` follows the existing pattern.
- New `biome-ignore` suppressions follow the existing wording.
- The boundary guard covers the new modules.
- Rust test names follow the server's style.

**Comments**:
- `use-library-document.ts:130-132` RIGHT — minor / high — Two names for the same "server says it's gone" predicate.
- `LibraryDocView.tsx:105-109` RIGHT — minor / medium — `missingDocumentId` now carries a set-relative path.
- `use-set-declarations.test.tsx:12-17` RIGHT — minor / high — Test fixtures are redefined beside the new shared helpers.

**General Findings**: none.

### Compatibility

**Summary**: The change is mostly additive. Two contracts change on purpose: set-type URLs no longer resolve by stem or slug, and members without readable frontmatter are titled by filename. Server and frontend ship as one binary, so no version skew is possible. The remaining risk is to URLs saved outside the app.

**Strengths**:
- The one-argument `libraryLink` signature is unchanged.
- Set roots always get their set id as `IndexEntry.id`, so in-app links are unaffected.
- `LibraryDocLayout` works whether or not a router release matches a `$` child on its parent's URL.
- The member href is round-tripped through the router for special characters.
- The SPA fallback serves `index.html` for `.md` paths, so reloads work.
- The title rule change is recorded in the spec and pinned by tests.

**Comments**:
- `library-document-address.ts:106-107` RIGHT — minor / high — Set-type URLs by slug or filename stem now show not-found, with no redirect.
- `indexer.rs:2041-2045` RIGHT — suggestion / medium — The member title contract changes on every response, including dropping the first-heading title.

**General Findings**: none.

### Usability

**Summary**: Member URLs are readable, and the lookup types and link helpers are well named and easy to use. The biggest problem is that a types failure blocks every document page. Smaller problems: a missing member's not-found loses its set context, the one-argument `libraryLink` silently builds a set link for a member, the empty-crumb convention is undocumented, and the boundary guard depends on a hand-kept file list.

**Strengths**:
- Member URLs follow a readable pattern, and the root's set-relative path renders the root.
- `useLibraryLink` and `LibraryLinkTo` give components one call for the right link.
- `LibraryDocumentLookup` is a small four-state union.
- A deleted member moves from the toast to not-found without a reload.
- The not-found copy no longer says "slug".
- Suggestions are turned off for a missing member.
- "Open in editor" and size are omitted rather than faked.

**Comments**:
- `use-library-document.ts:81-83` RIGHT — major / high — A `/api/types` failure blocks every document page, including types with no sets.
- `LibraryDocView.tsx:103-111` RIGHT — minor / medium — A missing member's not-found loses its set context and offers no way back to the set.
- `library-document-address.ts:52-56` RIGHT — minor / medium — The one-argument `libraryLink` form silently builds a set-level link for a member.
- `Breadcrumbs.tsx:30-37` RIGHT — suggestion / medium — The DEV warning does not mention the empty-crumb opt-out.
- `library-addressing-boundary.ts:41-56` RIGHT — suggestion / medium — The guard needs each module registered by filename, and its message gives no fix.
- `LibraryLinkTo.tsx:7-9` RIGHT — suggestion / low — `LibraryLinkTo` accepts only anchor props, which hides router `Link` options.

**General Findings**: none.

### Documentation

**Summary**: Production code follows the low-comment norm well. The problems are in the documents that travel with the change: the spec's root title fallback is wrong, PP-996 is Done with unticked criteria, and two library behaviours are written down only in the PR description.

**Strengths**:
- The new lookup speaks the domain's language and needs no comments.
- The spec records the member title rule.
- PP-998 and PP-134 record the settled route shape with dated reasons.
- The removed `useActiveDocRelPath` comment only restated the code.
- The PR description is thorough about removed behaviour and accepted limits.

**Comments**:
- `meta/specs/2026-11-24-set-member-api.md:114-116` RIGHT — minor / high — The spec's title cascade is wrong for set roots.
- `meta/work/PP-996-…:24` RIGHT — minor / high — PP-996 is marked Done with every acceptance criterion unticked.
- `LibraryLinkTo.tsx:12-17` RIGHT — minor / medium — Identical ternary branches give no reason for existing.
- `library-document-address.ts:133-135` RIGHT — suggestion / medium — The router behaviour behind `memberPathOf` is documented only outside the code.

**General Findings**:
- suggestion — The PR description miscounts which module the boundary guard covers.
- suggestion — The empty-crumb convention lives only in `Breadcrumbs` internals and tests.

---
*Review generated by /accelerator:review-pr*
