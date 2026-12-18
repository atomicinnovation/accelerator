---
type: "pr-review"
id: "304-review-1"
title: "[PP-1001] Render a topic-research set on its own set page and close its design gaps"
date: "2026-12-18T15:06:16+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:304"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "performance", "compatibility", "standards"]
review_number: 1
pr_number: 304
tags: []
last_updated: "2026-12-18T15:06:16+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #304 - [PP-1001] Render a topic-research set on its own set page and close its design gaps

**Verdict:** COMMENT

This is a well-built PR. The set page is a generic renderer that dispatches on the served declaration alone, and a boundary guard enforces that rule. The hardest rules (the default-member latch, member presence, etag-gated line replacements and the held composition) are pure functions with thorough, behaviour-level tests. The correctness lens traced edits and refetches in both orders, deletes, failed refetches and set switches, and found the core state logic sound. No lens found a critical or major issue. The findings sit at the edges: one error path in the Docker teardown, the retry predicate behind "Back to set", invariants that the code does not state, guards that fail open, and a few accessibility and test-stability gaps.

### Cross-Cutting Themes

- **The retry predicate behind "Back to set"** (flagged by: correctness, code quality, test coverage) — `releaseDefault` builds its set prefix from the URL id, not from the set id that the queries use. The predicate is an inline compound boolean, and no direct test pins it. One extracted, named and tested predicate that uses the resolved set key fixes all three points.
- **The boundary guard fails open for new `api/` modules** (flagged by: code quality, architecture) — the guard covers `routes/library/set-page/` by directory. It covers the set page's `api/` modules only through a filename list kept by hand. Moving those modules into one directory closes the gap, and it also keeps the feature in one place.
- **The indexer test depends on the visual-regression fixtures** (flagged by: architecture, test coverage) — the scan test pins every topic-research title and a total of 139 documents. A future fixture change, for example PP-1000's Sources, will break it for reasons that have nothing to do with the indexer.
- **The five-stage limit lives in three places with no link** (flagged by: architecture, code quality, standards) — Rust `MAX_RAMP_STAGES`, `LIFECYCLE_STAGE_VARIANTS` and the `stage-[1-5]` tolerance regex. A stage beyond five falls back to `neutral` without any error. In the corpus crate, the name `MAX_RAMP_STAGES` also borrows a word from the chip's presentation.
- **Invariants that the code does not state** (flagged by: architecture, code quality, correctness) — `standingOf` trusts `!isStale` only because every query has `staleTime: Infinity`. `useDocumentPanePlace` treats a new `renderedBody` reference as "the content changed". It therefore does not restore the place when only the header above the body changes.

### Tradeoff Analysis

- **Design fidelity vs accessibility**: the navigation pane hides its scrollbar to match the prototype, and the document pane cannot take keyboard focus. We recommend that you make the document pane focusable now. Hiding the scrollbar can stay if the plan's list of accepted differences records it.
- **One source of truth vs simple dependencies**: the topic research vocabulary is written out in three places, with tests that pin them together. One shared const would remove the repetition, but only if the crate graph allows it. The tests already catch drift, so this can wait.

### Strengths

- ✅ `LibraryDocLayout` picks the renderer from the declaration's `presentation`, never from a doc-type name. The test-only `PAGED_NOTES_SET` proves that the dispatch is generic.
- ✅ The boundary guard is a real fitness function. It bans set-type names and served wording in set-page modules.
- ✅ A clear functional core: `openPathOf`, `openDocumentOf`, `sightingOf`, `composeMemberBody` and `statusChipVariant` are pure and have unit tests. The hooks only gather query state.
- ✅ Domain-named discriminated unions (`OpenPath`, `OpenDocument`, `LatchedDefault`, `MemberPresence`, `ComposedBody`, `CacheStanding`), with `switch` statements that cover every case.
- ✅ The latch, presence and held composition converge correctly when the body and the view refetch in either order. Tests that record every render prove that nothing flashes.
- ✅ The status ramp moved from a frontend map and a cross-language drift fixture to a declaration that the server serves. Rust tests pin it to `SetStatus::ALL` and the manifest's `status_vocab`.
- ✅ Every new wire field (`statusRamp`, `latest.status`, search `status`) is additive. The client reads a field that an older server leaves out as `null`. The server contract snapshot now also covers library structure and search.
- ✅ `tolerance.ts` makes unknown tones, pips, spans and stages degrade to neutral or plain, so newer server vocabulary cannot crash the renderer.
- ✅ `set-page-requests.spec.ts` pins a constant request count, whatever the size of the set.
- ✅ The new production code has very few comments. New CSS literals are registered with reasons in the migration gate.
- ✅ Good accessibility practice in many places: `aria-current`, labelled navigation, roles chosen by tone on notices, a text prefix on the warn toast, reduced-motion support, and a cue other than colour on links.

### General Findings

- 🔵 **Test Coverage**: The open member's own entry leaving the navigation after a delete is pinned only by the 8a screenshot. One `toHaveCount(0)` assertion in `set-page-live.spec.ts` would move this rule into the normal e2e lane.
- 🔵 **Code Quality**: `useDefaultMemberLatch`, `useMemberPresence` and `useMemberBody` each repeat the same pattern: they set state during render to hold a value across renders. Each copy is correct. A small shared `useHeldValue` helper would give the pattern one name and one place to get the identity check right.
- 🔵 **Performance**: `OpenSet` creates new values for `SetMemberLinksProvider` and `SetUrlProvider` on every render. So every refetch of the open document also re-renders the whole navigation. This costs very little at today's scale.
- 🔵 **Standards**: The lifecycle colour tokens still carry topic research's status names (`--ac-lifecycle-briefed` …). The chip model is now positional, so a later rename to `--ac-lifecycle-stage-1…5` would align the two.

### Additional Findings

- 🔵 `cli/visualiser/frontend/src/components/InlineLink/InlineLink.tsx:12` — Root-relative links with a query or fragment, or under `/api/`, go through the client router (correctness)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts:46` — The reading place is restored only when the body's reference changes, and the guards have no tests (correctness, test coverage)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts:29` — The scroll listener does layout and text work on every event, with no throttle (performance)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/MemberBody.tsx:85` — The open member's markdown is parsed again on every set-page render (performance)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/member-body.ts:62` — Each slice around a replacement renders as separate markdown, so reference definitions and footnotes do not resolve across the cut (correctness)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/member-body.ts:62` — No test composes a body that has more than one replacement (test coverage)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/NavigationEntry.tsx:73` — The navigation link takes its accessible name from all of the entry's content (standards)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/NavigationGroup.tsx:15` — The group heading has no heading semantics, and it does not label its list (standards)
- 🔵 `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx:140` — The ramp applies to the whole type, but the server's rule is that it covers only the root's status (architecture)
- 🔵 `cli/visualiser/frontend/src/api/use-set-page.ts:51` — Two `setToRead` functions share one name but apply different rules (code quality)
- 🔵 `cli/visualiser/frontend/src/api/status-variant.ts:54` — The five-stage limit is written in three places, and an unknown status reaches `neutral` only through a `0 → [-1]` sentinel (code quality)
- 🔵 `cli/visualiser/frontend/e2e/set-page-live.spec.ts:253` — The "no toast" assertion can pass before a wrongly raised toast appears (test coverage)
- 🔵 `cli/corpus/src/set.rs:27` — `MAX_RAMP_STAGES` takes a frontend chip word into the corpus crate and copies a frontend count with no link between them (architecture, standards)
- 🔵 `cli/visualiser/frontend/src/components/RootLayout/RootLayout.tsx:139` — A comment that the PR re-indents still names a plan phase, and its continuation lines no longer line up (standards)
- 🔵 `cli/visualiser/frontend/src/api/open-document.ts:14` — The set page's view state lives in `api/`, and types flow between the two layers in both directions (architecture)
- 🔵 `cli/visualiser/frontend/src/api/use-open-document.ts:81` — The narrowing "the lookup has a readable set" is repeated in three functions (code quality)
- 🔵 `cli/visualiser/frontend/src/api/use-active-doc-relpath.ts:7` — The active document now comes from two sources, joined through a publish side channel (architecture)
- 🔵 `cli/visualiser/frontend/src/api/fetch.ts:198` — The set page picks its view by its position in a list sorted by name (compatibility)
- 🔵 `cli/research-declarations/src/topic.rs:34` — Topic research's status vocabulary is now written out in three places (architecture)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts:4` — `RenderedBody = object | undefined` hides a contract that depends on reference identity (code quality)
- 🔵 `cli/visualiser/frontend/e2e/docker-global-teardown.ts:11` — A second recursive directory walker sits next to `filesBeneath` (code quality)
- 🔵 `cli/visualiser/frontend/src/routes/library/set-page/SetPageLayout.module.css:20` — The navigation pane hides its scrollbar completely (standards)


## Inline Comments

### `cli/visualiser/frontend/e2e/docker-global-teardown.ts:24-28` — Ownership hand-back is skipped if restoring the mutable set throws
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**

`releaseMutableSet` calls `releaseFixtures` first, and only then hands each path back to `E2E_HOST_UID`/`E2E_HOST_GID`. `restoreFixtures` throws for an unrecognised snapshot entry, and `mkdirSync`, `writeFileSync` or `rmSync` can also fail. In any of those cases the `chown` loop never runs. The container runs as root, and the spec's `finally` has already rewritten the deleted finding as root.

**Impact**: After a failed teardown, the host's tracked fixture set holds files that root owns. The host user cannot then edit or delete them without `sudo`. Later host-lane runs and checkouts can then fail in ways that are hard to trace.

**Suggestion**: Hand ownership back in a `finally`:
```ts
try {
  releaseFixtures(set, snapshotFile);
} finally {
  for (const path of pathsWithin(set.directory)) changeOwner(path, uid, gid);
}
```
If the snapshot file still exists, possibly hand it back too.

---

### `cli/visualiser/frontend/src/api/use-open-document.ts:58-70` — Back-to-set retry predicate: wrong set key, unnamed, and untested (correctness, code quality, test coverage)
**Severity**: minor | **Confidence**: medium | **Lens**: correctness, code-quality, test-coverage

🔵 **Correctness**

The prefix comes from `queryKeys.set(address.type, listedDocumentIdOf(address))`, which is the id in the URL. But the set and view queries use the key `root.setId` from the resolved index entry. `settle_set_ids` can make a set give way to its directory name when two roots share an id. In that case the predicate matches nothing. "Back to set" from the unreadable state then releases the latch, but it never requests the failed set or view again. Build the prefix from the resolved set (for example, `lookup.set.set.id` when the lookup is `listing` or `presented`), or let `useSetPage` expose its `SetKey`.

🔵 **Code Quality**

This compound predicate decides which failed caches "Back to set" retries. It is the only part of `useOpenDocument` that is not a named, pure step. Extract it, for example as `isFailedQueryOfOpenSet(query, setKey, openMember)`, next to `startsWith`.

🔵 **Test Coverage**

`use-open-document.ts` has no direct test. The SetPage cache test covers the view-error branch only. Nothing pins the `docContent` branch, or that successful or unrelated failed queries stay untouched. A test that a failed body is requested again after the way back would pin it. It should also check that a cached, successful sibling body is not requested again.

---

### `cli/visualiser/frontend/e2e/fixture-snapshot.ts:72-79` — The path-traversal guard in fixture restore has no test
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

For a set scope, `isRestorable` refuses absolute paths and paths that contain `..`. For the meta-root scope, it allows only paths under a committed topic set. The new tests give `restoreFixtures` only snapshots with legitimate paths. If you delete the `..` check, the suite still passes.

**Impact**: This guard stops a stale or damaged snapshot from writing outside the mounted set. In the Docker lane that write runs as root.

**Suggestion**: Add a test that `restoreFixtures({ fixtures: "set", directory }, { "../escaped.md": "x" })` throws and writes nothing outside the directory. Add a second test with an absolute-path key.

---

### `cli/visualiser/server/src/indexer.rs:4166-4210` — The indexer test now depends on the visual-regression fixture sets (architecture, test coverage)
**Severity**: minor | **Confidence**: high | **Lens**: architecture, test-coverage

🔵 **Architecture / Test Coverage**

The scan test now pins every topic-research title, including four repeated "Research Topic: LLM Agent Planning" entries. It also pins `documents_including_members().len() == 139`. These values exist only because the PR added eight sets that copy the prototype for screenshots. They say nothing about what the indexer does.

**Impact**: Every future visual or e2e fixture forces an edit to this unrelated test. PP-1000's Sources is one such change, and it is already planned. Count changes of this kind teach reviewers to approve them without checking. The visual fixtures also become more expensive to keep true to the design.

**Suggestion**: Either give the visual sets their own meta root, or scope this test to the original small sets by id. Assert their titles and member counts, or a lower bound and the presence of specific sets, not one exact total across the whole corpus.

---

### `cli/visualiser/frontend/src/styles/migration.test.ts:2569` — The AC5_FLOOR comment grows into a changelog with work-item and phase references
**Severity**: minor | **Confidence**: high | **Lens**: standards

🔵 **Standards**

This PR adds two more history entries to the trailing comment: `1622→1852` and `1533→1622`. The comment is now a running changelog of floor bumps, several hundred columns wide. It still carries `0083: P11`, a work-item and plan-phase reference. CLAUDE.md says that comments must not carry such references.

**Suggestion**: Reduce the line to `const AC5_FLOOR = 1852;`. The block comment above already explains the ratchet, and the commit messages can hold the bump history.

---

### `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts:64-77` — The boundary guard covers set-page api/ modules only through a filename list kept by hand (code quality, architecture)
**Severity**: minor | **Confidence**: medium | **Lens**: code-quality, architecture

🔵 **Code Quality / Architecture**

The guard covers `routes/library/set-page/` by directory. But it covers the ten new set-agnostic `api/` modules (`open-document.ts`, `use-open-document.ts`, `use-set-page.ts`, `use-member-presence.ts` …) only by their filenames. The test file repeats the same list.

**Impact**: A new set-page hook in `api/` is not checked for doc-type names or served wording until someone adds it to two lists. The fitness function fails open in exactly the place where drift is most likely.

**Suggestion**: Move the set page's data-layer modules into a directory such as `api/set-page/`, and guard it by path, like `SET_AGNOSTIC_DIRECTORY`. Another option is to invert the rule, so that `api/` modules are set-agnostic unless they are exempt.

---

### `cli/visualiser/frontend/src/api/cache-standing.ts:11-13` — Cache trust depends on staleTime: Infinity, and the code does not say so
**Severity**: minor | **Confidence**: medium | **Lens**: architecture

🔵 **Architecture**

`standingOf` treats `!isStale` as "current". That means "not invalidated" only because the global `QueryClient` sets `staleTime: Infinity` and SSE does the invalidation. `createQueryClient` now accepts overrides, including `staleTime`. The latch, member presence and the held composition all branch on this standing.

**Impact**: A finite `staleTime`, global or on one query, would quietly turn "current" into "awaiting" over time. The set page would then stop latching defaults or hold stale compositions, and nothing would point to the cause.

**Suggestion**: Derive the standing from the invalidation state directly (`query.state.isInvalidated`). Or add a test that fails when a set-page query has a finite `staleTime`.

---

### `cli/visualiser/frontend/src/routes/library/set-page/SetPageLayout.tsx:15` — The scrollable document pane cannot take keyboard focus
**Severity**: minor | **Confidence**: medium | **Lens**: standards

🔵 **Standards**

The set page moves scrolling from the focusable `<main tabIndex={-1}>` into two inner panes with `overflow-y: auto`. The document pane is a plain `<div>` with no `tabIndex`. So a member body with no focusable content (prose, a checklist) cannot be scrolled from the keyboard.

**Impact**: This fails WCAG 2.1.1, which axe reports as `scrollable-region-focusable`. A keyboard-only user may not be able to read a long member past the first screen.

**Suggestion**: Make the scroller focusable and give it a name, for example `<div tabIndex={0} role="region" aria-label="Document" …>`. Or point `data-app-focus-anchor` at the document pane while a set page is mounted.

---

### `cli/visualiser/frontend/e2e/set-page-requests.spec.ts:198-210` — The request-count equality depends on time-based idle checks
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

🔵 **Test Coverage**

The test asserts that `largeRequests.urls.length === minimalRequests.urls.length`. It does so after a 1s quiet activity feed and a 500ms network idle. Both pages stay open, and the large page's listener keeps recording while the minimal page opens. A late invalidation from SSE would add requests to one page only. For example, the indexer can still be settling after `beforeAll` wrote about 670 files. Strict equality would then fail for a reason that has nothing to do with N+1 behaviour.

**Impact**: The test can fail at random in CI, in a lane that already takes 90–120s.

**Suggestion**: Read the length of `largeRequests.urls` as soon as the large page is idle, or close the large page before you open the minimal page. Possibly also assert the kinds of request, for example no `/api/docs/` body beyond the open member's.

---

### `cli/visualiser/frontend/src/api/use-library-document.ts:37-43` — `enabled: false` makes useLibraryDocument report a misleading 'missing' lookup
**Severity**: minor | **Confidence**: medium | **Lens**: code-quality

🔵 **Code Quality**

With `enabled: false`, both query steps are skipped, but `combineLookup` still runs on the real `address`. `useListedDocumentStep(undefined)` gives `{ status: "listed", entry: undefined }`, so a listed-document address comes back as `{ status: "missing" }`. The hook gives a definite answer about a document that it never looked up. `useActiveDocRelPath` is safe today only because it ignores the result while a set page is mounted.

**Impact**: The next caller that passes `enabled: false` and reads `lookup.status` will show, or act on, "not found" for a document that exists.

**Suggestion**: Make the disabled state explicit in the return type, for example `{ status: "idle" }`. Or let `useActiveDocRelPath` call the step hooks directly, so that `useLibraryDocument` keeps one meaning.

---

## Per-Lens Results

### Architecture

**Summary**: Structurally the PR is sound. The set page is a generic renderer that the served declaration and set page document drive, and the boundary guard enforces this. The pure state functions are kept apart from the React Query hooks. The risks are small and mostly latent: the root-only scope of the status ramp is not modelled, some invariants are implicit, and the indexer test depends on the visual fixtures.

**Strengths**:
- Dispatch on `presentation`, proven generic by `PAGED_NOTES_SET`.
- The boundary guard is a real fitness function.
- A functional core and an imperative shell.
- The status ramp is served from the server, as the single source of truth, and open to new types.
- `library-document-steps.ts` shares the resolution steps between the two hooks.
- The new wire fields tolerate older servers.
- Graceful degradation when `/api/types` or a refetch fails.

**Comments**:
- `cli/visualiser/frontend/src/routes/library/LibraryDocView.tsx:140-149` (RIGHT) — minor, medium — The ramp applies to the whole type, but the server's rule is that it covers only the root's status. (The line range was narrowed from 143-150 to fit the hunk.)
- `cli/corpus/src/set.rs:27` — suggestion, medium — `MAX_RAMP_STAGES` copies the frontend's token count, with no link between them.
- `cli/visualiser/frontend/src/api/cache-standing.ts:11-13` — minor, medium — Cache trust depends on `staleTime: Infinity`, and the code does not say so.
- `cli/visualiser/server/src/indexer.rs:4210` — minor, high — The indexer test depends on the visual-regression fixture sets.
- `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts:64-76` — suggestion, medium — Set-page `api/` modules are guarded only through a list kept by hand.
- `cli/visualiser/frontend/src/api/open-document.ts:14-20` — suggestion, medium — The set page's view state lives in `api/`, and types flow in both directions.
- `cli/research-declarations/src/topic.rs:34-40` — suggestion, low — The status vocabulary is written out in three places.
- `cli/visualiser/frontend/src/api/use-active-doc-relpath.ts:7-12` — suggestion, low — The active document comes from two sources, joined through a publish side channel.

**General Findings**: none.

### Code Quality

**Summary**: The design is good. Discriminated unions model every state, and pure decision functions are kept apart from thin hooks. The issues are minor: a flag argument that gives a misleading result, small duplications, and a guard that relies on registration by hand.

**Strengths**:
- Domain-named discriminated unions with `switch` statements that cover every case.
- Pure decision logic that can be tested without rendering.
- Shared query steps, and lifted `DocumentMissing`, `DocumentLoading` and `stripFrontmatter`.
- `cache-standing.ts` names one domain concept.
- `IndexEntry::status()`, a const-asserted `StatusRamp::of`, and no more `CHIP_SCALE`.
- A `FixtureScope` union and an injectable `ChangeOwner`.

**Comments**:
- `cli/visualiser/frontend/src/api/use-library-document.ts:37-43` — minor, medium — With `enabled: false`, the hook reports a misleading "missing" lookup.
- `cli/visualiser/frontend/src/api/use-set-page.ts:51-59` — minor, medium — Two `setToRead` functions share one name but apply different rules.
- `cli/visualiser/frontend/src/api/use-open-document.ts:81-106` — suggestion, medium — The narrowing "the lookup has a readable set" is repeated in three places.
- `cli/visualiser/frontend/src/api/use-open-document.ts:58-70` — suggestion, medium — `releaseDefault` hides its retry policy in an inline predicate.
- `cli/visualiser/frontend/src/api/status-variant.ts:54-81` — minor, medium — The five-stage limit is in three places, and an unknown status relies on a sentinel chain.
- `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts:64-77` — minor, medium — Set-agnostic `api/` modules are registered by filename.
- `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts:4` — suggestion, low — `RenderedBody = object | undefined` hides a contract that depends on reference identity.
- `cli/visualiser/frontend/e2e/docker-global-teardown.ts:11-19` — suggestion, low — A second recursive directory walker.

**General Findings**:
- suggestion — Three hooks repeat the idiom of holding state during render, with no shared name.

### Test Coverage

**Summary**: The coverage is strong and fits the risk. Every risky state machine has focused tests at the behaviour level, often under StrictMode as well. Integration, e2e and Rust API tests support them. The gaps are narrow.

**Strengths**:
- Table-driven tests for `sightingOf`, `useMemberPresence`, `useDefaultMemberLatch` and `standingOf`.
- `composeMemberBody` boundary tests: CRLF, no final newline, etag disagreement, unknown kind.
- `useMemberBody` records every render to prove that nothing flashes.
- Better guards replace the retired cross-language fixture.
- `PAGED_NOTES_SET` and the boundary-guard tests.
- `status` is tested on both the server and the client.
- The Docker guard and teardown are tested with an injected `changeOwner`.

**Comments** (patch-file positions converted to source lines):
- `cli/visualiser/frontend/src/routes/library/set-page/member-body.ts:62-75` — minor, medium — No test composes a body with more than one replacement.
- `cli/visualiser/frontend/e2e/fixture-snapshot.ts:72-79` — minor, high — The path-traversal guard has no test.
- `cli/visualiser/frontend/e2e/set-page-requests.spec.ts:198-210` — minor, medium — The request-count equality depends on time-based idle checks.
- `cli/visualiser/frontend/e2e/set-page-live.spec.ts:253-257` — minor, medium — The "no toast" assertion can pass too early.
- `cli/visualiser/server/src/indexer.rs:4166-4210` — minor, medium — The indexer test depends on the size of the fixture corpus.
- `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts:46-54` — suggestion, low — The restore guards for a missing or unchanged body have no test.
- `cli/visualiser/frontend/src/api/use-open-document.ts:58-70` — suggestion, low — The retry predicate is covered only indirectly.

**General Findings**:
- minor — The open member leaving the navigation after a delete is pinned only by a screenshot.

### Correctness

**Summary**: The core state logic is sound under every scenario traced: edits and refetches in either order, deletes, failed refetches, and set switches. The issues are at the edges: the error path of the Docker teardown, the restore trigger, the retry key, markdown split across a replacement, and `InlineLink` targets.

**Strengths**:
- The latch is keyed by set, so a set switch never opens the previous set's default.
- Presence separates "absent" from "removed", and a restored member goes back to "present".
- The held composition covers both refetch orders.
- `sightingOf` gives a current body priority over a failed set refetch.
- `useSetMemberStep` checks "gone from server" before it checks "has data".
- An off-ramp status falls back to neutral.

**Comments**:
- `cli/visualiser/frontend/e2e/docker-global-teardown.ts:24-28` — minor, medium — Ownership is not handed back if the restore throws.
- `cli/visualiser/frontend/src/api/use-open-document.ts:58-70` — minor, low — `releaseDefault` invalidates by the URL id, not by the settled set id.
- `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts:46-54` — minor, low — The place is restored only when the body's reference changes.
- `cli/visualiser/frontend/src/routes/library/set-page/member-body.ts:62-75` — minor, low — Each slice renders as separate markdown, so reference definitions and footnotes break across the cut.
- `cli/visualiser/frontend/src/components/InlineLink/InlineLink.tsx:12-19` — minor, low — Every root-relative href goes through the router, including any query, fragment or `/api/` path.

**General Findings**: none.

### Performance

**Summary**: The server changes cost little. A spec pins the set page's request pattern. Two client hot paths need attention: the scroll listener, and the markdown parse that runs again on every render.

**Strengths**:
- The request count is pinned for any set size.
- The view query key sits under the set key.
- The composition is memoised.
- The status accessor borrows.
- `staleTime: Infinity` is kept.

**Comments**:
- `cli/visualiser/frontend/src/routes/library/set-page/use-document-pane-place.ts:29-35` — minor, medium — The scroll listener does layout and text work on every event, with no throttle.
- `cli/visualiser/frontend/src/routes/library/set-page/MemberBody.tsx:85-98` — minor, medium — The markdown is parsed again on every render.

**General Findings**:
- suggestion — The set-page context values are created again on every render.

### Compatibility

**Summary**: Every wire change only adds a field, and the client tolerates older servers. The contract snapshot pins the shapes. The only point: the set page always renders `views[0]`.

**Strengths**:
- Absent fields read as `null`.
- The server always sends the keys.
- The contract snapshot is extended.
- One served ramp replaces the cross-language fixture.
- `tolerance.ts` degrades gracefully.
- `MAX_RAMP_STAGES` is enforced at compile time, with a neutral fallback.
- `public-api.txt` is updated.
- Deep links still resolve.

**Comments**:
- `cli/visualiser/frontend/src/api/fetch.ts:198-200` — suggestion, medium — The set page picks its view by its position in a list sorted by name.

**General Findings**: none.

### Standards

**Summary**: The PR follows the conventions closely. The new code has very few comments, the names come from the domain, and the CSS literals are registered. The issues: two comments that still name work items or phases, one presentation word in the corpus crate, and some WCAG gaps on the set page.

**Strengths**:
- Very few comments, each one explaining why.
- Domain names throughout.
- Additive API changes in camelCase.
- The file layout follows the existing conventions.
- CSS literals are registered with reasons.
- Accessibility practice in many places.

**Comments**:
- `cli/visualiser/frontend/src/styles/migration.test.ts:2569` — minor, high — The `AC5_FLOOR` comment has grown into a changelog that names work items and phases.
- `cli/visualiser/frontend/src/components/RootLayout/RootLayout.tsx:139-142` — suggestion, medium — A re-indented comment still names a phase, and its lines no longer line up.
- `cli/corpus/src/set.rs:27` — suggestion, medium — `MAX_RAMP_STAGES` uses a chip word for a limit on statuses.
- `cli/visualiser/frontend/src/routes/library/set-page/NavigationEntry.tsx:73-87` — minor, medium — The link's accessible name is all of the entry's content.
- `cli/visualiser/frontend/src/routes/library/set-page/NavigationGroup.tsx:15-23` — minor, medium — The group heading has no heading semantics.
- `cli/visualiser/frontend/src/routes/library/set-page/SetPageLayout.tsx:15` — minor, medium — The document pane cannot take keyboard focus.
- `cli/visualiser/frontend/src/routes/library/set-page/SetPageLayout.module.css:20-25` — suggestion, low — The navigation pane hides its scrollbar.

**General Findings**:
- suggestion — The lifecycle colour tokens carry topic research's status names.

---
*Review generated by /accelerator:review-pr*
