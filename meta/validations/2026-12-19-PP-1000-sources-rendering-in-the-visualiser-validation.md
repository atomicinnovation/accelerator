---
type: "plan-validation"
id: "2026-12-19-PP-1000-sources-rendering-in-the-visualiser-validation"
title: "Validation Report: Sources Rendering in the Visualiser Implementation Plan"
date: "2026-12-19T09:55:48+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
parent: "work-item:PP-1000"
target: "plan:2026-12-19-PP-1000-sources-rendering-in-the-visualiser"
tags: ["visualiser", "frontend", "server", "set-page", "topic-research", "sources"]
last_updated: "2026-12-19T09:55:48+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Sources Rendering in the Visualiser Implementation Plan

### Implementation Status

✓ Phase 1: A Sources Block in the Set Page Vocabulary - Fully implemented
✓ Phase 2: The Topic Presenter Serves Sources - Fully implemented
✓ Phase 3: The Sources Component - Fully implemented
⚠️ Phase 4: Sources on the Set Page, and Their Baselines - Implemented;
two closing criteria pending (see below)

The result is `partial` only because two criteria cannot yet be ticked:
the full `mise run`, and the author's acceptance of views 6a–6c against
the export. No implementation gap was found.

### Automated Verification Results

✓ `mise run check` exits 0 (run during this validation)
✓ `mise run test:unit:cli --filter 'package(corpus) | package(research-views)'`:
  439 passed
✓ `mise run test:unit:frontend --filter 'SourcesBlock|Mark|member-body|tolerance|server contract|boundary|SetPage|isWebAddress'`:
  22 files, 259 tests passed
✓ `cargo test -p accelerator-visualiser --test api_topic_page`: 11 passed
✓ Phase 1–4 lane criteria (public-api, pup, visualiser unit and
  integration, e2e `set page`, docker visual regression against the new
  baselines) are ticked in the plan from the implementation runs
⏳ `mise run` (full default task): pending. Five full runs since a
  machine reboot each failed in a different timing-sensitive lane under
  very high load (10–34); each failing test passed when re-run alone,
  most recently two DevDesignSystem scroll-spy e2e tests, unrelated to
  this change. Needs one green run at normal load.

### Code Review Findings

#### Matches Plan:

- `corpus::set::page` gains `Block::Sources` with `Sources`,
  `SourceEntry`, `SourceTier::{Tiered, Rejected}`, `TieredSource`,
  `RejectedTier`, `SourceMetadataPair`, `UnreadLines` and `WebAddress`
  (literal case-insensitive `http://`/`https://` prefix on the untrimmed
  input); public-API snapshot updated.
- The wire, `types.ts` (`PAGE_BLOCK_KINDS`, `PAGE_SOURCE_TIER_KINDS`,
  `isWebAddress`), the contract fixture and the set member API spec widen
  together; the spec's stale "Extension points" passage is replaced and
  its example matches `SPEC_EXAMPLE`.
- `research-views`: `member_sources::documents_of` feeds both
  `bodies_needed` and `MemberSources::read_from`; `topic_page` applies the
  state table once (`sources_block`), maps tiers to the planned looks,
  places the replacement at `span.start()..=span.end() - 1`, and runs
  checklist-then-Sources candidates through `without_overlaps`. Every
  label is in `wording.rs` with rows in `labels.tsv`.
- The member etag is served only with replacements (D19), pinned at the
  wire and through the API.
- Frontend: `knownSourcesBlockOf` falls a block with an unknown tier kind
  back to its lines; `member-body.ts` composes `sources` parts in place;
  `MemberBody` switches on the part kind; `SourcesBlock` holds no label
  literal; `Mark` gains `detailShown="hover"` with a visually hidden copy
  of the tier's meaning.
- Tests exist for every acceptance criterion: `topic_page.rs` (all kinds,
  tiers, marks, `also`, composite source, rejected tiers, venue,
  duplicates, metadata, URL scheme, state table, unread lines, spans with
  CRLF, outline ordering, fence, unreadable body), `api_topic_page.rs`
  (spans against `/api/docs` LF and CRLF, etag, rejected tier and unread
  JSON, the 6a finding), e2e (`renders a member's Sources as structured
  entries`, `the unread lines open on request`, `a non-topic document's
  Sources stay a markdown list`), `SetPage.test.tsx` (a non-topic set's
  block through the same component), resolved-style and visual specs.
- Views 6a (unmasked), 6b and 6c are baselined light and dark; 4a, 4b,
  4c and 5 are re-baselined; 8a carries `restoresRecoveryFinding`.
- The performance measurement is recorded in the work item's Drafting
  Notes.

#### Deviations from Plan:

All are recorded in the plan's Deviations and Decision Log:

- `SourceTier::Tiered` boxes its `TieredSource` in `corpus` and on the
  wire, to satisfy clippy's `large_enum_variant` (benign).
- The spec example gives `synthesis.md` a `sources` replacement and an
  illustrative etag (benign).
- `Showcase` serves its sources blocks on invented members (benign).
- A new `--size-135` (13.5px) token is added for the entry text, rather
  than rounding (benign; parity-tested).
- `without_overlaps`'s unit tests are three named tests (benign).
- Server and frontend both enforce the web-address rule (deliberate
  defence in depth, D13).

Against the design prototype, which is definitive, a comparison found
no significant difference. Cosmetic differences only: tier marks use the
shared `Mark`'s fixed 22px height, `letter-spacing: 0.02em` and
`nowrap` rather than the prototype's `padding: 2px 8px; line-height:
1.5`; tier-2's border is `--ac-stroke-strong` (D6, left for the
author's acceptance); the section is named by `aria-labelledby` rather
than `aria-label` (same name); a title with a non-web URL is plain text
where the prototype always draws a link (by design, S2).

#### Potential Issues:

- Each topic view request reads, hashes and parses every body of the
  set (accepted; measured at about 11 ms for 150 members).
- A `## Sources` line inside a code fence cuts the fence (accepted
  limitation, pinned by a test).
- The boundary guard bans only the Sources wording the contract fixture
  serves; the two-line notice form is not banned (accepted, D11).

### Manual Testing Required:

1. Author acceptance (pending):
  - [ ] Compare views 6a, 6b and 6c, light and dark, against the export
        at the approved commit, and add a dated line to the work item's
        Drafting Notes naming the views and the export commit.

2. Full run (pending):
  - [ ] `mise run` exits 0 end to end at normal machine load.

### Recommendations:

- Run `mise run` once the machine is quiet; if a timing-sensitive lane
  fails again alone, treat it as its own flake rather than this change.
- On acceptance, tick the plan's two remaining criteria, record the
  acceptance in the work item, and set the plan's status to `done`.
