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
tags: ["visualiser", "frontend", "server", "set-page", "topic-research", "sources", "visual-regression"]
revision: "8c7864cb507c9634759b39a67fe98f8af59df1e0"
repository: "accelerator"
last_updated: "2026-12-19T20:52:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1000] Render a topic document's Sources as structured entries on the set page

## Summary

On the set page, a topic-research document's `## Sources` section used to
render as literal markdown, so a reader had to decode text such as
`— tier-3 (retracted; also tier-1) —` by eye. Now every topic-research
document (the manifest, the brief, the outline, findings, level notes,
the synthesis, reports and unrecognised members) shows its Sources as
structured entries. Each entry shows its title as a link, its tier, any
retracted, withdrawn or `also` marks, its venue and its metadata, each as
its own element, drawn as view 6 of the approved design draws it.

The topic-research presenter parses each body with the existing Sources
parser and serves a new `sources` block over the section's lines. The
server serves every word the block shows. The frontend parses no entry
text and names no doc type.

## Changes

- **A `sources` block in the set page vocabulary** (`corpus::set::page`,
  `set_page_wire.rs`, `api/types.ts`, the set member API spec). The four
  layers widen together. The block is
  `{ kind: "sources", heading, entries, emptyState, unread }`:
  - Each entry is `{ title, url, tier, venue, metadata }`.
  - `tier` is either `tiered`, with a base mark, `retracted` and
    `withdrawn` marks that are `null` when unmarked, and a list of `also`
    marks, or `rejected`, with the served label "unrecognised tier" and
    the tier text as written.
  - `emptyState` and `unread` are set only when they are shown, so the
    renderer draws whatever is non-null.
  - `SourceTier::Tiered` is boxed, which clippy's `large_enum_variant`
    requires.
  - The spec's stale "Extension points" passage, which proposed a
    `sources` field on a document, is replaced. The spec also gains a
    tolerance bullet and the mark's hover placement.
- **Only `http` and `https` addresses become links.** `WebAddress` can
  only be built from a literal, case-insensitive `http://` or `https://`
  prefix on the untrimmed input. `SourceEntry::url` is
  `Option<WebAddress>`, so no presenter can serve another scheme. As
  defence in depth, the frontend's `isWebAddress` applies the same rule
  before it draws a link. Any other title renders as plain text. A source
  title opens in a new tab with `rel="noopener noreferrer"`, as the
  export draws it.
- **The topic presenter serves Sources** (`research-views`).
  - `bodies_needed` now asks for the body of every document of the set
    (`documents_of`), not just the outline. `MemberSources::read_from`
    parses each readable body with `SourcesSection::parse`. The
    `research` crate is unchanged, and no crate edge is added, so
    ADR-0081's fence holds.
  - The section-state table is applied once, on the server. An absent
    section gets no block. A section that is declared empty, or that has
    neither entries nor unread lines, gets the empty state. Unread lines
    get the notice.
  - The replacement covers `span.start()..=span.end() - 1` of the raw
    body, so the structured Sources sit where the literal section did,
    with CRLF bodies included.
  - `without_overlaps` lets an outline's checklist win over a Sources
    section whose lines overlap it.
  - Tiers reuse existing mark looks: tier-1 `accent`/`filled`, tier-2
    `strong`/`hollow`, tier-3 `quiet`/`faded`. Retracted and withdrawn
    are `red`, and `also` is `quiet`. A tier's meaning is served as the
    base mark's `detail`.
  - Every label lives in `wording.rs`, with a row for each in
    `labels.tsv`.
- **A member's body etag is served only with its replacements**
  (`SetPageDocumentResponse::of`). Without this, reading every body would
  give every member an etag, and the frontend's settle-and-hold path
  would engage for members it never rewrites.
- **Frontend.**
  - `SourcesBlock` is a new component, with `SourceEntry`,
    `SourceTierMarks`, `RejectedTier` and the unread-lines disclosure. It
    holds no label literal.
  - `member-body.ts` composes `sources` parts in place, and `MemberBody`
    renders them.
  - `knownSourcesBlockOf` falls a block whose tier kind is unknown back
    to the lines it replaces, as an unknown block already falls back.
  - `Mark` gains `detailShown: "split" | "hover"`. In hover mode the
    meaning is the mark's `title`, plus a visually hidden sibling so that
    screen readers read it in order.
  - A `--size-135` (13.5px) type-scale step is added for the entry text.
- **Boundary guard and contract fixture.** The contract's `topicPage` and
  `untrustedTopicPage` now serve Sources. The untrusted case includes
  `javascript:` and `data:` URLs. The boundary guard reads the served
  Sources wording from that fixture and fails any set-page module that
  writes it.
- **Baselines.** Views 6a (the masked baseline from PP-1001, now
  unmasked), 6b (none found) and 6c (unread lines expanded) are taken in
  light and dark. Views 4a, 4b, 4c and 5 are re-baselined because their
  documents now show structured Sources. View 8a's file restore moves to
  its own `restoresRecoveryFinding` flag, so that 6c's `arrange` no
  longer rewrites the mutable finding.
- **Test-only fixes for flakes under macOS's first-execution malware
  check.** macOS holds the first exec of a never-run executable until its
  assessment finishes, and a busy host queues these assessments one after
  another. Each fix makes the test run an executable that has already
  been assessed, or gives the test room to wait:
  - Vendor smoke checks (`assemble.py` gains a `version_probe` seam whose
    default behaviour is unchanged, and its tests inject a fake probe or
    symlink the running interpreter).
  - Dev supervisor fake launchers, which are now written once and read
    their arguments from the workspace.
  - The committed gpg keyring listing, which now waits up to 300s.
  - The launcher's `getent` fallback stubs and the design executor's stub
    `node`. Each is now one settled script, and every test links to it.
  - e2e: live set-page edits wait until the server has indexed them
    (`writeIndexedSetFile` and `deleteIndexedSetFile`). The `/dev`
    scroll-spy specs allow time for frame-driven work. The set-page
    request test compares the resources each page requests instead of
    the number of requests.
- **Meta.** The research, the plan (status `done`, with a Decision Log),
  the plan review (COMMENT), the validation, the spec update, and the
  work item's dated performance measurement and baseline acceptance.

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
- Design: `meta/prototypes/2026-12-10-224350-claude-design-prototype/`
  (view 6), approved export commit `76103a7692d7`
- Spec: `meta/specs/2026-11-24-set-member-api.md`
- **Stacked on #304** (PP-1001, `PP-1001-topic-research-set-page`).
  Review only the 31 commits in this PR. The lockfile bump to
  `1.24.0-pre.127` sits at the tip of the base branch, not here.

## Testing

- [x] The bare `mise run` exited 0 end to end on this branch.
- [x] Lane runs during implementation and validation:
      - `corpus` and `research-views` unit tests (439 passed);
      - the frontend Vitest suites;
      - `api_topic_page` (served spans checked against `/api/docs`, for
        LF and CRLF bodies, and etag agreement);
      - `frontend_contract`;
      - e2e `set page`;
      - the Docker visual-regression lane against the new baselines.
- [x] Each acceptance criterion is pinned by a test. Criteria about what
      the response holds are pinned in `research-views/tests/topic_page.rs`
      and `api_topic_page.rs`. Criteria about rendering are pinned in
      `SourcesBlock.test.tsx`, `member-body.test.ts` and
      `SetPage.test.tsx`; the last includes a non-topic set's block,
      which goes through the same component. End-to-end criteria are
      pinned in `set-page.spec.ts`: structured entries at a member URL,
      the notice opening on request, and a non-topic document's Sources
      staying a markdown list.
- [x] The author accepted views 6a, 6b and 6c, light and dark, on
      2026-12-19 against the export at commit `76103a7692d7`. The one
      remaining difference is tier-2's border tone, which is
      `--ac-stroke-strong` where the export uses `--ac-stroke` (plan D6).
- [x] The author did the plan's manual steps in the running app on
      2026-12-19, against the committed fixtures:
      - compared finding 01 with 6a;
      - expanded the notice and compared it with 6c;
      - compared finding 06 with 6b;
      - checked that the synthesis and a report show structured Sources;
      - toggled the notice from the keyboard.
- [ ] CI on the new head.

## Notes for Reviewers

- **Size.** About 6,900 added lines. Roughly 2,700 are meta documents,
  and much of the rest is tests and the contract fixture.
- **Where to look hardest:**
  - `research-views/src/topic_page.rs`: the state table
    (`sources_block`), how spans map to replacement lines, and
    `without_overlaps`.
  - `set_page_wire.rs`: the etag is now served only with replacements,
    which changes what every set page member receives.
  - `member-body.ts`, `tolerance.ts` and `SourcesBlock.tsx`: composition
    in place, and the fallback for an unknown tier kind.
  - `corpus::set::page::WebAddress` and `isWebAddress`: the scheme rule
    applied to untrusted bodies.
- **Deliberate departures from the work item:**
  - The server words every label, including retracted and withdrawn,
    instead of serving booleans for the frontend to word (S1). The set
    member API's wording convention and PP-1001's boundary guard both
    require this.
  - No separate `state` field is served: an absent section is no block,
    and a declared-empty section is a block with its empty state set
    (D2).
- **Known limitations, accepted:**
  - Each topic view request reads, hashes and parses every body of the
    set. This measured about 11 ms warm for 150 members, with a response
    of 684 KB uncompressed and 24 KB gzipped.
  - A `## Sources` line inside a code fence still starts a section and
    cuts the fence. A test pins this (D18).
  - The boundary guard bans only the Sources wording that the fixture
    serves, so the two-line form of the notice is not banned.
- The macOS flake fixes touch only tests, apart from the `version_probe`
  seam in `tasks/shared/vendor/assemble.py`. They can be reviewed
  separately from the feature.
- The work item's acceptance criteria are still unticked. The validation
  report matches each one to its evidence.
