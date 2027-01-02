---
type: "pr-description"
id: "293"
title: "[PP-999] Commit and approve the topic-research set page reference design"
date: "2026-12-12T10:55:30+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-999"
parent: "work-item:PP-999"
relates_to: ["work-item:PP-1001", "work-item:PP-1000", "work-item:PP-1002", "work-item:PP-875"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/293"
pr_number: 293
tags: ["design", "visualiser"]
revision: "248646903ecd16b91ed857577e1264508786eb0a"
repository: "accelerator"
last_updated: "2026-12-12T10:56:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-999] Commit and approve the topic-research set page reference design

## Summary

Commits the reference design for the topic-research set page and its Sources
component, verifies it, and records its approval on PP-999, so that PP-1001
(set page) and PP-1000 (Sources rendering) can be planned against an agreed
design. Alongside it come design inventories of the export and of the running
visualiser, and a gap analysis between them to feed that planning. The PR
changes no code: everything is under `meta/`.

## Changes

- **Prototype prompt**: `meta/prompts/PP-999-prototype-update.md`, the brief
  that extended the prototype with the set page, the Sources component and an
  index of fourteen fixed renderings.
- **Reference design export**:
  `meta/prototypes/2026-12-10-224350-claude-design-prototype/`, holding the
  self-contained `prototype-standalone.html` and, beside it, the source form
  (`prototype-full/`: entry page, `src/*.jsx`, `app.css`, tokens, fonts,
  logos).
- **Design inventories (sequence 4)**:
  - the prototype export:
    `meta/research/design-inventories/2026-12-10-225206-claude-design-prototype/`
    (31 captures, with the renderings index and all fourteen renderings);
  - the running visualiser, release `v1.24.0-pre.122`:
    `meta/research/design-inventories/2026-12-11-012924-current-app/`;
  - the two sequence 3 inventories are marked `superseded`.
- **Design gap analysis**:
  `meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`
  covers token, component and screen drift, net-new features, removed features
  to confirm, and a suggested order. It also takes in the prototype author's
  changelog of shell-wide changes (lifecycle chip ramp, set-aware and
  truncating breadcrumbs, link system, tab title, scrollbar gutter).
- **Level-note lineage**: PP-1001 and PP-1002 now order level notes level first
  (`1`, `2-1`, `2-2`, `3-1-1`). The old example used `2-10`, a tree `conduct`
  cannot write. View 6a follows the new order.
- **PP-875 corrected**: the daemon spawn now calls `env_clear` with an
  allowlist. The operator can no longer work around the missing screenshot
  output root, so the screenshots in both inventories were taken by a
  standalone script.
- **PP-999 closed**: Drafting Notes record the offline verification, the
  author's confirmation of the drafting agent's calls, the label table
  accepted with its sample figures, and the approval line. The Open
  Question is removed, every acceptance criterion is ticked, and the status
  is `done`. PP-1001's body status line now matches its frontmatter.

## Context

- Work item: `meta/work/PP-999-reference-design-for-the-topic-research-set-page.md`
  (child of PP-868, under the epic PP-22).
- Unblocks: PP-1001 (set page) and PP-1000 (Sources rendering). Both cite
  renderings by number and take their label wording from this export.
- Previous gap analysis, which still holds for the established views:
  `meta/research/design-gaps/2026-09-10-current-app-vs-claude-design-prototype.md`.

## Testing

- [x] Offline verification of the standalone export (2026-12-11). It was opened
  from `file://` in the vendored headless Chromium, with the context offline
  and every request other than `file:`, `data:`, `blob:` or `about:` logged and
  aborted. Across the library landing, the index and all fourteen renderings
  it made no off-host request and logged no console or page error. The
  expected labels, the set navigation and the number-and-name titles were all
  present, and view 7's unplaced entries are links.
- [x] `accelerator corpus frontmatter validate` passes on every changed work
  item and inventory, and on the gap analysis. The prompt has no frontmatter
  by design: `meta/prompts/` is not a configured doc type, and the prompt is
  pasted verbatim into the design tool.
- [x] `accelerator design audit-cue-phrases` passes on the gap analysis.
- [ ] CI on this PR: still running when this description was written.
- [ ] Layout and visual review of the renderings in a desktop browser. The
  offline check read text, not layout, and ran headless Chromium only; the
  inventory screenshots cover layout. Opening the file from disk in Firefox
  or Safari was not checked.

## Notes for Reviewers

- **Stacked PR.** The base is #271 (PP-994), which sits on #265 (PP-996),
  which sits on #262 (PP-995). Review only this PR's nine commits, and merge
  after the stack beneath it.
- **Keep the approval line's commit IDs valid.** PP-999 approves the export
  at `76103a7692d7`, against PP-1001 at `0603c5b58ce5` and PP-1000 at
  `0fb0a0deb896`, all now pushed in this stack. Merging with merge commits,
  as this repository does, keeps those IDs. Rebasing the stack again before
  it lands would not, and the line would then need the new IDs.
- **Approved after the story's last review.** PP-1001's level-note change
  (2026-12-10) came after its latest APPROVE review (2026-11-23). It is
  recorded as settled at the author's direction, not re-reviewed. The same
  change touched PP-1002, which has no review gate on this design.
- **Size.** `prototype-standalone.html` is about 2.6 MB, on one long line.
  `prototype-full/` carries about 1.9 MB of fonts. The two inventories add 46
  screenshots. This follows the May export's precedent:
  `meta/research/design-inventories/2026-05-21-015231-claude-design-prototype/prototype-standalone.html`.
- **Label table figures.** The renderings index's outline-summary label uses
  sample figures ("5 of 9 pairs researched") that differ from renderings 2
  and 3. The figures were accepted as illustrative; the stories take its
  wording only.
- **Gap analysis scope.** It covers what the PP-999 export adds. Three
  removed features are left as questions for planning, not removals: the
  document aside on set members, the lifecycle cluster page, and the
  document not-found state.
