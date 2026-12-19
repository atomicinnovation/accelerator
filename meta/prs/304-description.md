---
type: "pr-description"
id: "304"
title: "[PP-1001] Render a topic-research set on its own set page and close its design gaps"
date: "2026-12-18T00:48:45+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1001"
parent: "work-item:PP-1001"
relates_to: ["work-item:PP-1000", "work-item:PP-1002", "work-item:PP-998", "work-item:PP-999", "work-item:PP-995"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/304"
pr_number: 304
tags: ["visualiser", "frontend", "server", "set-page", "topic-research", "design-gaps", "visual-regression"]
revision: "acac98183663c57abfa1ef3291691db7740ac1b0"
repository: "accelerator"
last_updated: "2026-12-18T00:48:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1001] Render a topic-research set on its own set page and close its design gaps

## Summary

Until now a topic-research set opened as its `manifest.md` alone, and its
members opened as plain documents through `LibraryDocView`. Now any doc
type whose set declaration presents as `set-page` opens on a **set page**.
The page shows the set's navigation beside one open member, at that
member's URL. It is a generic renderer of the set page document
(ADR-0081) served at `GET /api/sets/{type}/{setId}/views/{name}`. It
derives nothing, and no renderer code names a doc type, a research status
or a research label. Topic research's `topic` view (PP-1002) is the first
document it renders.

The same PR closes every gap in the 2026-12-11 design gap analysis except
Sources (PP-1000). Those gaps are the status chip, status on landing cards
and search rows, breadcrumbs, the tab title, the sidebar zero count, the
deletion toast and links. Twelve views, each in light and dark, are
pinned as visual-regression baselines against the approved export.

## Changes

- **A declared status ramp (server and corpus).** A `SetDeclaration`
  gains `status_ramp: Option<StatusRamp>`, at most five statuses,
  enforced at compile time. Topic research declares `briefed`, `outlined`,
  `researching`, `synthesised` and `complete`, pinned against the
  manifest's status vocabulary. `/api/types` serves it as `statusRamp`.
  The frontend's per-type scale map and the
  `topic-research-status-vocab.json` fixture and its guard are retired.
  A chip's colour now comes from the status's position on the declared
  ramp, blended in oklab with per-theme mix tokens as the prototype does.
- **Status on landing cards and search rows.** `/api/library/structure`'s
  `latest` carries its root's `status`, and every `/api/search` row
  carries `status`, always `null` for a set member. A chip shows only for
  a type that declares a ramp. Clients treat an absent field from an older
  server as `null`. The set member API spec records all three fields.
- **Shell chrome.**
  - Breadcrumbs truncate, so a long member path never pushes the top
    bar's controls off screen.
  - The tab title reads "Accelerator · Visualiser" on every route change.
  - The sidebar shows a zero count.
  - A new `warn` toast kind reads "Document deleted" when the open
    document is deleted, across the whole app.
- **One link system.** A new `InlineLink` routes in-app targets through
  the router. Markdown body links and frontmatter value links use it, and
  resolved wikilinks share its look in monospace. No link underlines on
  hover. The design-system page gains a Links demo.
- **The set page** (`routes/library/set-page/`).
  - `LibraryDocLayout` picks `SetPage` for a type whose declaration
    presents as `set-page`, for the set URL and every member URL alike.
    Entry-point types keep the existing viewer. A set-page type with no
    view renders a plain member listing.
  - The primitives cover the whole vocabulary of the spec's "Set views"
    section: header, banner, sections, groups, entries with `while-open`
    children, note cards, marks with tones, pips, details and links,
    notices, and text spans. Unknown values follow the spec's Tolerance
    convention (`tolerance.ts`).
  - The set URL opens the document's default member. That member is
    latched from the first current view, so a refetched view never swaps
    the document being read.
  - The page has states for loading, unreadable, member not found and
    member removed (with "Back to set"), plus the set-level error banner
    above whichever member is open.
  - A set member shows no document aside. Only the navigation and
    document panes scroll.
- **Line replacements and the outline checklist.** A member's line
  replacements are applied to the body fetched from `/api/docs`, only when
  the body's etag is the one the view counted. A replacement whose lines
  the body no longer holds is dropped. The outline's replacement renders
  as a checklist block of ticked and unticked items with their pair
  chips. While the body or view refetches, the member keeps its last
  composition that agreed, so nothing flashes.
- **Live change.**
  - The navigation follows added and removed members without a toast.
  - Marks and checkbox states follow the re-requested view.
  - An edit to the open member shows the new content with the
    external-edit toast, and keeps the reader's place by content (the
    topmost visible block), not by scroll offset.
  - Deleting the open member shows the removed state, with the toast.
  - A mounted set page publishes the member it shows, so
    `useActiveDocRelPath` and the toasts defer to it.
- **Cache standing.** A cached query is trusted unless it has been
  invalidated (`cache-standing.ts`). A failed refetch keeps cached data,
  and a failing view degrades to the unreadable state.
- **Boundary guard.** Every module of the set page directory, and the
  status ramp's, is banned from naming a set type or writing served
  wording. A test-only `PAGED_NOTES_SET` type proves the page dispatches
  on the declaration alone.
- **Fixtures.** Eight static topic-research sets under
  `cli/visualiser/server/tests/fixtures/meta/research/topics/` mirror the
  prototype's renderings (134 files). The indexer's fixture count moves
  from 6 to 139. e2e specs write their own `e2e-runtime-*` sets, which are
  gitignored, and restore the committed sets afterwards.
- **Docker visual lane** (`tasks/test/e2e.py`). The container mounts
  exactly one fixture set, `llm-agent-planning`, read-write, because view
  8a deletes a member from it. Teardown restores the set and hands it back
  to the host's uid and gid. The fixture guard takes a scope: the meta
  root, or one set directory.
- **Tests.**
  - e2e: `set-page.spec.ts`, `set-page-live.spec.ts` and
    `set-page-requests.spec.ts`. The last pins that a set of 60 findings,
    600 level notes and 10 reports makes as many requests on open as a
    set of one finding and one level note.
  - Visual regression: `tests/visual-regression/set-page.spec.ts` with 24
    new baselines. View 6a is masked from its Sources heading on. The
    library landing and code-syntax diff baselines are refreshed.
  - Vitest suites for every primitive and for the page.
- **Meta.** Research, the plan (status `done`, Decision Log DL1–DL108),
  its review (APPROVE) and the validation (pass). PP-1001 is marked
  `done`. The spec gains the `statusRamp` and `status` fields.
- **Unrelated commit at the base.** `wmwppxuy`, "Mark PP-995 done with
  every acceptance criterion ticked", edits only
  `meta/work/PP-995-sources-parser-in-the-research-crate.md`. It touches
  no code.

## Context

- Work item: `meta/work/PP-1001-topic-research-set-page.md`
- Research:
  `meta/research/codebase/2026-12-17-PP-1001-topic-research-set-page.md`
- Plan: `meta/plans/2026-12-17-PP-1001-topic-research-set-page.md`
  (status `done`; Decision Log at its end)
- Plan review:
  `meta/reviews/plans/2026-12-17-PP-1001-topic-research-set-page-review-1.md`
  (APPROVE)
- Validation:
  `meta/validations/2026-12-17-PP-1001-topic-research-set-page-validation.md`
  (result: pass)
- Design gaps:
  `meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`,
  against the approved export
  `meta/prototypes/2026-12-10-224350-claude-design-prototype/`
- Spec: `meta/specs/2026-11-24-set-member-api.md` ("Set views")
- **Stacked on #299** (PP-998, `PP-998-set-member-routes-and-view`).
  Review only the 106 commits in this PR. The base is
  `PP-998-set-member-routes-and-view`, not `main`.
- Follow-up: PP-1000 renders Sources on this page and replaces view 6a's
  baseline. Until then a member's Sources read as literal markdown.

## Testing

- [x] The bare `mise run` exited 0 end to end on the tip during
      validation, on its **second** run (517s, no file reformatted):
      - `test:unit:frontend`: 3571 tests passed
      - `test:unit:cli`: 9361 passed, 2 skipped
      - `test:e2e:visualiser`: 423 passed, 1 skipped
      - every lint, type, format, docs, deny, pup and public-api lane
        green

      The first run failed in `test:integration:research`
      (`test_lexer_differential.py`), with `FileNotFoundError` for
      `cli/target/debug/accelerator-research`. `test:unit:cli` was
      rebuilding that binary in parallel at the time. This race is in the
      build system and unrelated to this PR, and the lane passed on the
      rerun.
- [x] `mise run test:e2e:visualiser:docker` passed (249) at Phase 10.
- [x] `mise run check` exits 0 at the PR head.
- [x] Criteria whose Given names a document are pinned with supplied set
      page documents in the `set-page/` Vitest suites. Criteria whose
      Given names files or frontmatter are pinned end to end against
      fixture sets through the real server.
- [x] The author accepted the twelve visual-regression views, light and
      dark, on 2026-12-18 against the export's commit `76103a7692d7`.
      Before the baselines were taken, four differences from the design
      were fixed (DL101–DL104). The plan's Phase 10 notes list the
      differences that remain and were judged acceptable: shell chrome
      outside scope, the existing document view, PP-1002's ordering,
      PP-1000's Sources, and the plan's own wording.
- [ ] The validation's manual checks in the running app:
      - compare views 3 and 4a with the export;
      - check that level notes show only under the open finding;
      - edit, then delete, the open member;
      - narrow the window on a deep member URL.
- [ ] CI on the new head.

## Notes for Reviewers

- **Size.** About 23,400 added lines over 106 commits. Roughly 5,500 are
  meta documents, and much of the rest is fixture sets, baselines and
  tests. The commits follow the plan's ten phases in order. Phases 1–4
  are shell-wide gaps. Phases 5–8 build the renderer. Phases 9–10 are
  verification.
- **Where to look hardest:**
  - `use-default-member-latch.ts`, `use-open-document.ts` and
    `open-document.ts`: which member the set URL opens, and what the
    document area shows.
  - `member-body.ts` and `use-member-body.ts`: composing line
    replacements against the etag, and holding the last composition.
  - `use-member-presence.ts` and `use-document-pane-place.ts`: the
    removed state, and keeping the reader's place by content.
  - `cache-standing.ts`, which changes how every cached query judges
    trust.
- **Behaviour changes beyond the set page:** chip colours come from the
  declared ramp for every type. "Document deleted" is a warning toast
  app-wide. Links no longer underline on hover. Search rows and landing
  cards show status.
- **Known, not fixed here:**
  - `e2e/legacy-schema.spec.ts:46` always skips itself because of a stale
    fixture path. This bug is already on `main`.
  - The `test:integration:research` / `test:unit:cli` race described
    above.
  - Doc-type tokens still sit in identity tables outside the renderer
    (`api/types.ts`, glyph tables, `--ac-doc-*-topic-research`), and the
    lifecycle stage tokens are named after topic research's statuses.
    None of them gates routing, chips or the set page.
  - A few rules are pinned only below end to end: the deleted open member
    leaving the navigation (pinned only by the 8a baseline), and the
    outline summary's counts (Vitest and Rust).
  - PP-1001 is marked `done`, but its 44 acceptance criteria are still
    unticked in the work item. The validation report matches each one to
    its evidence.
