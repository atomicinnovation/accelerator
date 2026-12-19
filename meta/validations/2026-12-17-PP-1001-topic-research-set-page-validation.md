---
type: "plan-validation"
id: "2026-12-17-PP-1001-topic-research-set-page-validation"
title: "Validation Report: Topic-Research Set Page Implementation Plan"
date: "2026-12-18T00:26:33+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "work-item:PP-1001"
target: "plan:2026-12-17-PP-1001-topic-research-set-page"
relates_to: ["design-gap:2026-12-11-current-app-vs-claude-design-prototype"]
tags: ["visualiser", "frontend", "server", "set-page", "topic-research", "design-gaps"]
last_updated: "2026-12-18T00:26:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Topic-Research Set Page Implementation Plan

Validated the stack `PP-998-set-member-routes-and-view..trtqyvzq` (tip
`c207e4c0`) against the plan
`meta/plans/2026-12-17-PP-1001-topic-research-set-page.md`, the acceptance
criteria of `meta/work/PP-1001-topic-research-set-page.md`, and every
non-Sources gap of
`meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`,
against the approved export
`meta/prototypes/2026-12-10-224350-claude-design-prototype/`.

### Implementation Status

✓ Phase 1: Declared Lifecycle Status Ramp and Blended Chip - Fully implemented
✓ Phase 2: Status on the Library Landing Card and in Search Results - Fully implemented
✓ Phase 3: Shell Chrome — Breadcrumbs, Tab Title, Zero Count, Deletion Toast - Fully implemented
✓ Phase 4: One Link System and the Design-System Links Demo - Fully implemented
✓ Phase 5: Set Page Document Primitives - Fully implemented
✓ Phase 6: The Set Page - Fully implemented
✓ Phase 7: Line Replacements and the Outline Checklist - Fully implemented
✓ Phase 8: Live Change on the Set Page - Fully implemented
✓ Phase 9: Request Count and Whole-Suite Verification - Fully implemented
✓ Phase 10: Visual-Regression Baselines and Acceptance - Fully implemented

Every success criterion in the plan was ticked except Phase 10's bare
`mise run`, which this validation ran and has now ticked. The author
accepted the twelve views, light and dark, on 2026-12-18 against the
export's commit `76103a7692d7`, as the work item's Drafting Notes record.

### Automated Verification Results

Run during this validation, on the tip of the stack, with
`E2E_HEALTH_PORT=19687`:

✓ `mise run` (the bare default task) exits 0 on the second run, in 517s,
  reformatting no file:
  - `test:unit:frontend`: 160 files, 3571 tests passed
  - `test:unit:cli`: 9361 passed, 2 skipped
  - `test:e2e:visualiser`: 423 passed, 1 skipped
    (`e2e/legacy-schema.spec.ts`, a bug that predates PP-1001 on main)
  - every lint, type, format, docs, deny, pup and public-api lane green
✗ The first run exited 1: `test:integration:research`
  (`test_lexer_differential.py::test_no_string_the_guard_passes_smuggles_anything`)
  raised `FileNotFoundError` for `cli/target/debug/accelerator-research`
  while `test:unit:cli` was recompiling that binary in parallel. The binary
  was present once the run ended, and the lane passed (5 passed) on the
  rerun. This race lies in the build system and has nothing to do with
  PP-1001.
✓ `mise run test:e2e:visualiser:docker` (outside the default task): 249
  passed at Phase 10, recorded in the plan; not rerun here.

### Design Gap Closure (2026-12-11 analysis, Sources excluded)

| Gap | Verdict | Evidence |
|---|---|---|
| Token: lifecycle blend, fill/edge mix tokens | Closed | `global.css` light 32%/90%, dark 36%/74%; `Chip.module.css` oklab blend; `lifecycle-chip.test.ts` |
| Token: set-page mark colours | Closed | `--ac-mark-green/amber/red` with the gap's values in both themes; `global.test.ts` |
| Token: source tiers | Out of scope | PP-1000 |
| StatusBadge reach, keyed by declared `statusRamp` | Closed | `use-status-ramp.ts` reads `/api/types`; no per-type scale map left; table, facets, document header, set header |
| Landing card status | Closed | `latest.status` in `api/library.rs`; `RampStatusBadge` only for a declared ramp |
| Search result status | Closed | `status` in `api/search.rs`; `SearchResultsPanel` chip |
| Breadcrumb: set-aware crumbs, truncation | Closed | crumbs Library › type › set id › splat path; `title` on every crumb; earlier crumbs cap at 240px; topbar children `flex: none`. The last crumb is `flex: 1 1 0`, not `flex-shrink: 100`, a recorded deviation that gives way first all the same |
| Link system | Closed | `a:hover` reset; `InlineLink` for frontmatter and markdown body links; `.wiki-link` carries the same look in mono (D15); the lifecycle eyebrow link no longer underlines |
| Design-system Links demo | Closed | inline, wikilink, row and command links in `DevDesignSystem.tsx` |
| Sidebar zero count | Closed | count rendered at 0; `Sidebar.test.tsx` |
| Dispatch by set declaration | Closed | `LibraryDocLayout.tsx` picks `SetPage` on `presentation === "set-page"`; entry-point keeps the viewer |
| Member routes, rows link to the set | Closed | PP-998, plus `LibraryTypeView` linking a set to its id |
| Tab title on every route change | Closed | `use-tab-title.ts` on `onResolved`; `RootLayout.test.tsx` |
| Set page scrolling | Closed | `.main:has(> [data-set-page]) { overflow: hidden }`; nav and document panes scroll, the document pane reserves its gutter |
| Set Navigation | Closed | 304px nav (336px at ≥1536px, as the export); named "Set navigation" (DL46); sections, counts, empty cards; `aria-current` |
| Set Header | Closed | eyebrow, title, chip, `reopened`, meta; set-error mark, id title and no meta |
| Findings Navigation | Closed | Q-tag, rounds, profile, depth, round, `unassigned profile`, `not yet researched`, unmatched with its note |
| Level-Note List | Closed | revealed under the open finding only, lineage order, `level N`, follow-ups or italic none; list named by its finding (DL46) |
| Report Marks | Closed | coverage, `stale \| covers N of M rounds`, reopened note, synthesis stale, marks repeated in the open header, Gaps rendered |
| Outline View | Closed | summary, `Round N`, `aria-hidden` tick span, ticked/unticked, also-asked, linked pair chips |
| Set State Panels | Closed | removed state with "Document deleted" toast, not-found, `role=alert` manifest notice with members listed |
| Unplaced (now Unrecognised) Document View | Closed | filename title, split mark with six reasons, raw `<pre>` with frontmatter |
| Sources | Out of scope | PP-1000; shown as literal markdown, view 6a masked |
| Renderings index and `?state=` tooling | Closed (not built) | router holds no design route; no `?state=` in `src/` |
| Removed: aside on set members | Closed | set page renders no aside; `SetPage.test.tsx` |
| Removed: lifecycle cluster page | Closed (kept) | `/lifecycle/$slug` route stays |
| Removed: document not-found | Closed (kept) | `NotFoundSurface` stays beside the set page's member not-found |

The running visualiser matches the export for each gap as the author's
acceptance of the twelve views records, with the remaining differences
Phase 10 lists (shell chrome outside this scope, the existing document
view's frontmatter and body, PP-1002's ordering and counting, PP-1000's
Sources, and the plan's wording of "unrecognised" and the removed state).

### Acceptance Criteria

Every criterion of the work item is met. Criteria naming files or
frontmatter are pinned end to end in `e2e/set-page.spec.ts`,
`e2e/set-page-live.spec.ts`, `e2e/set-page-requests.spec.ts` and
`e2e/set-member-routes.spec.ts`; criteria naming a document are pinned
with supplied documents in the `set-page/` Vitest suites
(`SetPage.test.tsx`, `every-element.test.tsx`, `tolerance.test.ts`,
`member-body.test.ts`, `ChecklistBlock.test.tsx`); the renderer's
genericity by `library-addressing-boundary.test.ts` and the test-only
`PAGED_NOTES_SET`; the twelve views by
`tests/visual-regression/set-page.spec.ts` with 24 baselines, view 6a
masked from its Sources heading on.

### Code Review Findings

#### Matches Plan:

- The renderer under `routes/library/set-page/` names no doc type, status
  or label, and the boundary guard enforces it.
- The topic page document is the server's (`cli/research-views`); the
  renderer derives nothing.
- Line replacements apply only to the body whose etag the view counted
  (DL60), and a held composition prevents flashes during refetch (DL63).
- The reading place is kept by content (DL72), pinned end to end.

#### Deviations from Plan:

None unrecorded. The deviations the plan records were confirmed in code:
the last crumb's `flex: 1 1 0`, generic accessible names (DL46),
wikilinks keeping their own `.wiki-link` class with the shared look
(D15), and the Phase 10 design fixes (DL101–DL104).

#### Potential Issues:

- Doc-type tokens still sit in identity tables outside the renderer
  (`api/types.ts`, glyph tables, `empty-descriptions.ts`,
  `template-tier.ts`, the `--ac-doc-*-topic-research` tokens), and the
  lifecycle stage tokens are named after topic research's statuses. None
  gates routing, chips or the set page, so the genericity criterion
  holds.
- The lifecycle cluster view's eyebrow link keeps its own
  `.eyebrowLink` style rather than the inline-link look. It no longer
  underlines, which is what the gap asked; it is an eyebrow, not a text
  link.
- A few rules are pinned only below end to end: the deleted open member
  leaving the navigation (the 8a baseline alone), the outline summary's
  `N of M pairs researched` and `also asked in round N` (Vitest and Rust),
  and the set-error header's id title and dropped meta (Rust).

### Manual Testing Required:

1. Set page in the running app:
  - [ ] Open Library → Topic research → `llm-agent-planning`; compare the
        navigation, header and synthesis with export view 4a
  - [ ] Open a finding with level notes, then a note; the notes show only
        under that finding
  - [ ] Open the outline; compare the checklist with export view 3
2. Live change:
  - [ ] Edit and then delete the open member on disk; check both toasts
        and the removed state
3. Shell:
  - [ ] Narrow the window on a deep member URL; the crumbs truncate and
        the toggles stay on screen

### Recommendations:

- Make `test:integration:research` wait on, or not race, `test:unit:cli`'s
  rebuild of `cli/target/debug/accelerator-research`, so the default task
  does not fail intermittently.
- Assert end to end that a deleted open member's entry leaves the set
  navigation.
- Tick the work item's acceptance criteria and mark PP-1001 done, as
  PP-998 was.
- PP-1000 replaces view 6a's baseline and renders Sources on this page.
