---
type: "pr-description"
id: "311"
title: "[PP-1000] Render a topic document's Sources as structured entries on the set page"
date: "2026-12-19T20:52:27+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1000"
parent: "work-item:PP-1000"
relates_to: ["work-item:PP-1001", "work-item:PP-1002", "work-item:PP-995", "work-item:PP-999", "work-item:PP-868"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/311"
pr_number: 311
tags: ["visualiser", "frontend", "server", "set-page", "topic-research", "sources", "visual-regression", "accessibility"]
revision: "91a35b7b5fc76b4df454ce9e1fe6c40d8362d872"
repository: "accelerator"
last_updated: "2026-12-20T21:53:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1000] Render a topic document's Sources as structured entries on the set page

## Summary

On the set page, a topic-research document's `## Sources` section used to
render as literal markdown, so a reader had to decode text such as
`— tier-3 (retracted; also tier-1) —` by eye. Now every topic-research
document shows its Sources as structured entries: the manifest, the brief,
the outline, findings, level notes, the synthesis, reports and
unrecognised members. Each entry shows these as separate elements, as
view 6 of the approved design draws them:
- its title, as a link;
- its tier;
- any retracted, withdrawn or `also` marks;
- its venue;
- its metadata.

The topic-research presenter parses each body with the Sources parser,
and serves a new `sources` block over the section's lines. The server
serves every word the block shows. The frontend parses no entry text and
names no doc type.

## Changes

- **A `sources` block in the set page vocabulary** (`corpus::set::page`,
  `set_page_wire.rs`, `api/types.ts`, the set member API spec). The four
  layers widen together. The block is
  `{ kind: "sources", heading, entries, emptyState, unread, linkOpensInNewTab }`:
  - Each entry is `{ title, url, tier, venue, metadata }`.
  - `tier` is one of two kinds:
    - `tiered`, with a base mark, a list of `also` marks, and `retracted`
      and `withdrawn` marks that are `null` when unmarked;
    - `rejected`, with the served label "unrecognised tier" and the tier
      text as written.
  - `emptyState` and `unread` are set only when they are shown, so the
    renderer draws whatever is non-null.
  - `linkOpensInNewTab` is the served text that tells a reader a source
    link opens a new tab.
  - `SourceTier::Tiered` is boxed, which clippy's `large_enum_variant`
    requires.
  - The spec's stale "Extension points" passage is replaced. It proposed a
    `sources` field on a document. The spec also gains a tolerance bullet
    and the mark's hover placement.
- **Only `http` and `https` addresses become links.**
  - `WebAddress` can only be built from a literal, case-insensitive
    `http://` or `https://` prefix on the untrimmed input.
  - `SourceEntry::url` is `Option<WebAddress>`, so no presenter can serve
    another scheme.
  - As defence in depth, the frontend's `isWebAddress` applies the same
    rule before it draws a link. Any other title renders as plain text.
  - A source title opens in a new tab, with `rel="noopener noreferrer"`,
    as the export draws it. Each link carries `linkOpensInNewTab` as
    visually hidden text, so a screen reader announces the change of
    context.
- **The topic presenter serves Sources** (`research-views`).
  - `bodies_needed` now asks for the body of every document of the set
    (`SetSnapshot::document_paths`), not just the outline. The server
    reads those bodies 16 at a time (`read_bodies`, with `buffered`).
  - `MemberSources::read_from` parses each readable body with
    `SourcesSection::parse`. No crate edge is added, so ADR-0081's fence
    holds.
  - The section-state table is applied once, on the server:
    - an absent section gets no block;
    - a section that is declared empty, or that has neither entries nor
      unread lines, gets the empty state;
    - unread lines get the notice.
  - The replacement covers the section's span of the raw body, so the
    structured Sources sit where the literal section did. CRLF bodies are
    included.
  - `without_overlaps` lets an outline's checklist win over a Sources
    section whose lines overlap it.
  - Tiers reuse existing mark looks:

    | Mark | Look |
    |---|---|
    | tier-1 | `accent`/`filled` |
    | tier-2 | `strong`/`hollow` |
    | tier-3 | `quiet`/`faded` |
    | retracted, withdrawn | `red` |
    | `also` | `quiet` |

    A tier's meaning is served as the base mark's `detail`.
  - Every label lives in `wording.rs`, with a row for each in
    `labels.tsv`.
- **A Sources section ends at its last source line** (`research`
  `SourcesSection`). A source line is an entry, a metadata line,
  `None found.`, or a list item that could not be read.
  - Before, the section ran on to the next `#`/`##` heading. A `###`
    subsection, prose or footnote definitions after the list were hidden
    in the "could not be read" notice.
  - Now they render as the body's own markdown. Prose between source lines
    is still reported as unread.
- **A member's body etag is served only with its replacements.** The rule
  is `MemberBody::etag_vouched_for` in the page model, and the wire layer
  calls it.
  - Without this, reading every body would give every member an etag, and
    the frontend's settle-and-hold path would engage for members it never
    rewrites.
  - The spec records three things: that this narrowing is deliberate, when
    `etag` is `null`, and the short flash of raw lines that we accept when
    a member loses its last replacement.
- **Frontend.**
  - `SourcesBlock` is a new component, with `SourceEntry`,
    `SourceTierMarks`, `RejectedTier` and the unread-lines disclosure. It
    holds no label literal.
  - `member-body.ts` composes `sources` parts in place, and `MemberBody`
    renders them.
  - `knownSourcesBlockOf` falls back to the replaced lines when a block
    has an unknown tier kind, as an unknown block already does.
  - `Mark` gains `detailShown: "split" | "hover"`. In hover mode the
    detail is a `role="tooltip"` element just after the mark:
    - it is visually hidden but read in order;
    - it shows as a bubble on hover, focus or tap;
    - it stays open while the pointer is over it;
    - Escape dismisses it (WCAG 1.4.13).

    A mark without its own link takes focus, and is described by its
    detail. A linked mark lends the description to its link.
  - A `--size-135` (13.5px) type-scale step is added for the entry text.
- **Boundary guard and contract fixture.**
  - The contract's `topicPage` and `untrustedTopicPage` now serve Sources.
    The untrusted case includes `javascript:` and `data:` URLs.
  - The boundary guard reads the served wording from that fixture, and
    fails any set-page module that writes it.
  - The guard reads labels through an exhaustive switch over
    `PAGE_BLOCK_KINDS`. So it covers the checklist's summary and group
    headings too, and a new block kind fails to compile until the guard
    reads it.
- **Baselines.**
  - New: views 6a, 6b and 6c, in light and dark. 6a is the masked
    baseline from PP-1001, now unmasked; 6b shows "none found"; 6c shows
    the unread lines expanded.
  - Re-baselined: views 4a, 4b, 4c and 5, because their documents now
    show structured Sources.
  - View 8a's file restore moves to its own `restoresRecoveryFinding`
    flag, so 6c's `arrange` no longer rewrites the mutable finding.
- **Test-only fixes for flakes under macOS's first-execution malware
  check.** macOS holds the first exec of a never-run executable until its
  assessment finishes, and a busy host queues these assessments one after
  another. Each fix makes the test run an executable that has already
  been assessed, or gives the test room to wait:
  - Vendor smoke checks: `assemble.py` gains a `version_probe` seam whose
    default behaviour is unchanged. Its tests inject a fake probe, or
    symlink the running interpreter.
  - Dev supervisor fake launchers are now written once, and read their
    arguments from the workspace.
  - The committed gpg keyring listing now waits up to 300 s.
  - The launcher's `getent` fallback stubs and the design executor's stub
    `node` now come from one shared helper,
    `cli_test_support::settled_executable`. It names each file by a
    SHA-256 of its content, and reuses a file only while it still holds
    that content.
  - e2e: live set-page edits wait until the server has indexed them
    (`writeIndexedSetFile` and `deleteIndexedSetFile`). The `/dev`
    scroll-spy specs allow time for frame-driven work.
  - e2e: the set-page request test compares the resources each page
    requests. It also fails when the large set requests any resource more
    than twice beyond the minimal set's count, so a fetch per member still
    fails it.
- **Review response.** All 11 items of the first review are addressed,
  and every thread is resolved. Besides the items above, the review led to
  these changes:
  - a binding fix in `unreadable_outline`;
  - a named `Fakes` dataclass in the dev integration driver;
  - an e2e check that the tier tooltip shows on hover and on focus, and
    hides after Escape.
- **Lockfile.** The branch's tip brings six lockfile entries up to the
  manifest's `1.24.0-pre.131`.
- **Meta.**
  - the research;
  - the plan (status `done`, with a Decision Log);
  - the plan review (COMMENT);
  - the validation;
  - the spec update;
  - the work item's dated performance measurement and baseline
    acceptance;
  - the first PR review.

## Context

- Work item: `meta/work/PP-1000-sources-rendering-in-the-visualiser.md`
- Research:
  `meta/research/codebase/2026-12-19-PP-1000-sources-rendering-in-the-visualiser.md`
- Plan: `meta/plans/2026-12-19-PP-1000-sources-rendering-in-the-visualiser.md`.
  Its Settled Decisions (S1–S4, D1–D19) and Decision Log explain the
  design.
- Plan review:
  `meta/reviews/plans/2026-12-19-PP-1000-sources-rendering-in-the-visualiser-review-1.md`
- Validation:
  `meta/validations/2026-12-19-PP-1000-sources-rendering-in-the-visualiser-validation.md`
- PR review: `meta/reviews/prs/311-review-1.md`
- Design: `meta/prototypes/2026-12-10-224350-claude-design-prototype/`
  (view 6), approved export commit `76103a7692d7`
- Spec: `meta/specs/2026-11-24-set-member-api.md`
- **Stacked on #304** (PP-1001, `PP-1001-topic-research-set-page`).
  Review only the 50 commits in this PR, this description included. The
  stack is rebased onto the latest `main`, at `1.24.0-pre.131`.

## Testing

- [x] Before the rebase onto the latest `main`, with every
      review-response commit in place, the bare `mise run` exited 0 end to
      end.
- [x] Lane runs during the review response:
      - `mise run check`;
      - all CLI unit tests (9,391);
      - the visualiser unit and integration lanes;
      - the frontend Vitest suites (3,650);
      - the full e2e lane;
      - the Docker visual-regression lane (253), with no baseline changes.
- [x] Each acceptance criterion is pinned by a test.
      - What the response holds: `research-views/tests/topic_page.rs` and
        `api_topic_page.rs`.
      - Rendering: `SourcesBlock.test.tsx`, `member-body.test.ts` and
        `SetPage.test.tsx`. The last includes a non-topic set's block,
        which goes through the same component.
      - End to end: `set-page.spec.ts`. It covers structured entries at a
        member URL, the notice opening on request, the tier tooltip, and
        a non-topic document's Sources staying a markdown list.
- [x] The author accepted views 6a, 6b and 6c, light and dark, on
      2026-12-19, against the export at commit `76103a7692d7`. The one
      remaining difference is tier-2's border tone, which is
      `--ac-stroke-strong` where the export uses `--ac-stroke` (plan D6).
- [x] The author did the plan's manual steps in the running app on
      2026-12-19, against the committed fixtures:
      - compared finding 01 with 6a;
      - expanded the notice and compared it with 6c;
      - compared finding 06 with 6b;
      - checked that the synthesis and a report show structured Sources;
      - toggled the notice from the keyboard.
- [ ] `mise run` or CI on the rebased head. Nothing has run since the
      rebase onto `1.24.0-pre.131`. The rebase conflicted only in
      `.accelerator/state/integrations/linear/last-sync.json`, and was
      resolved key by key.

## Notes for Reviewers

- **Size.** About 8,200 added lines. Roughly 3,200 are meta documents,
  and much of the rest is tests and the contract fixture.
- **Where to look hardest:**
  - `research-views/src/topic_page.rs`: the state table
    (`sources_block`), how spans map to replacement lines, and
    `without_overlaps`.
  - `research/src/topic/sources_section.rs`: where a section now ends.
  - `corpus::set::page::MemberBody::etag_vouched_for` and its use in
    `set_page_wire.rs`. It changes what every set page member receives.
  - `member-body.ts`, `tolerance.ts` and `SourcesBlock.tsx`: composition
    in place, and the fallback for an unknown tier kind.
  - `Mark.tsx`: the tooltip's focus, description and dismissal.
  - `corpus::set::page::WebAddress` and `isWebAddress`: the scheme rule
    applied to untrusted bodies.
- **Deliberate departures from the work item:**
  - The server words every label, including retracted, withdrawn and the
    new-tab text, instead of serving booleans for the frontend to word
    (S1). The set member API's wording convention and PP-1001's boundary
    guard both require this.
  - No separate `state` field is served. An absent section is no block,
    and a declared-empty section is a block with its empty state set
    (D2).
- **Known limitations, accepted:**
  - Each topic view request reads, hashes and parses every body of the
    set, now 16 at a time. Before that change, this measured about 11 ms
    warm for 150 members. The response is 684 KB uncompressed and 24 KB
    gzipped.
  - A footnote reference before a Sources block does not resolve to a
    definition after it. The page renders each markdown part around a
    replacement on its own, as it already did for the checklist. No topic
    template or outputter writes footnotes.
  - When a change removes a member's last replacement, the page can
    briefly show the old body's lines as markdown. The spec records this.
  - A `## Sources` line inside a code fence still starts a section and
    cuts the fence. A test pins this (D18).
- The macOS flake fixes touch only tests, apart from the `version_probe`
  seam in `tasks/shared/vendor/assemble.py`. They can be reviewed
  separately from the feature.
- The work item's acceptance criteria are still unticked. The validation
  report matches each one to its evidence.
